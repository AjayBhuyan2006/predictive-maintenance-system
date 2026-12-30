"""
nested.py
---------
Nested cross-validation: an honest way to measure how good a TUNED model is.

  outer loop (5 folds)  : holds out 1,600 rows that tuning never sees
  inner loop (3 folds)  : tunes hyper-parameters using only the outer training rows (6,400)

If we simply tuned on all 8,000 rows and reported the best cross-validated score, that score would be
optimistic (we picked the winner of many tries on the same data). The outer folds measure what tuning
really delivers on data it has never touched. The outer folds are identical to the folds of Phases 3 and 4
(first repeat), so tuned and baseline models are compared on exactly the same rows.

Each (model, outer fold) result is cached as a small file in artifacts/experiments/optimization/cache so
the notebook does not have to repeat ~25 minutes of computation. Delete the cache folder to recompute.
Only RESULTS are cached (scores, settings, importances); no fitted model is ever stored.
"""

import time
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score
from sklearn.model_selection import GridSearchCV, RandomizedSearchCV, RepeatedStratifiedKFold, StratifiedKFold

from explainability import (builtin_importance, permutation_processed, permutation_raw,
                            processed_feature_names, processed_matrix, tree_shap)
from preprocessing.config import RANDOM_STATE

from .scoring import REFIT_METRIC, SEARCH_SCORING
from .search_spaces import N_ITER, build_search_pipeline, prefixed, search_space, unprefixed

CACHE_DIR = Path(__file__).resolve().parents[2] / "artifacts" / "experiments" / "optimization" / "cache"

OUTER_CV = RepeatedStratifiedKFold(n_splits=5, n_repeats=1, random_state=RANDOM_STATE)   # = first repeat of Phases 3/4
INNER_CV = StratifiedKFold(n_splits=3, shuffle=True, random_state=RANDOM_STATE)
SHAP_ROWS_PER_FOLD = 800            # a random half of each held-out fold keeps SHAP fast; prevalence is preserved
PERMUTATION_REPEATS = 10


def slug(name):
    return name.lower().replace(" ", "_")


def outer_splits(X, y):
    return list(OUTER_CV.split(X, y))


def make_search(name, class_ratio, n_iter=None):
    """RandomizedSearchCV (Random Forest, XGBoost) or GridSearchCV (Logistic Regression)."""
    space, use_grid = search_space(name, class_ratio)
    pipeline = build_search_pipeline(name)
    common = dict(scoring=SEARCH_SCORING, refit=REFIT_METRIC, cv=INNER_CV,
                  n_jobs=1 if name == "Random Forest" else -1, error_score="raise")
    if use_grid:
        return GridSearchCV(pipeline, prefixed(name, {k: v for k, v in space.items()}), **common)
    return RandomizedSearchCV(pipeline, prefixed(name, space), n_iter=n_iter or N_ITER[name],
                              random_state=RANDOM_STATE, **common)


def search_table(search):
    """Tidy table of every setting tried in a search."""
    r = pd.DataFrame(search.cv_results_)
    keep = [c for c in r.columns if c.startswith("param_")] + [
        "mean_test_average_precision", "std_test_average_precision", "rank_test_average_precision",
        "mean_test_recall_at_fpr_budget", "mean_fit_time"]
    out = r[keep].copy()
    out.columns = [c.replace("param_model__xgb__", "").replace("param_model__", "") for c in out.columns]
    return out.sort_values("rank_test_average_precision").reset_index(drop=True)


def run_outer_fold(name, fold, X, y, use_cache=True, verbose=True, save=True):
    """Tune on the outer-training rows of one fold, then evaluate on the held-out rows."""
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    path = CACHE_DIR / f"{slug(name)}_fold{fold}.joblib"
    if use_cache and path.exists():
        return joblib.load(path)

    train_idx, val_idx = outer_splits(X, y)[fold]
    X_tr, y_tr, X_val, y_val = X.iloc[train_idx], y.iloc[train_idx], X.iloc[val_idx], y.iloc[val_idx]
    ratio = float((y_tr == 0).sum() / (y_tr == 1).sum())

    t0 = time.perf_counter()
    search = make_search(name, ratio)
    search.fit(X_tr, y_tr)                                    # tuning sees ONLY the outer-training rows
    search_seconds = time.perf_counter() - t0
    best = search.best_estimator_

    t1 = time.perf_counter()
    proba = best.predict_proba(X_val)[:, 1]
    predict_seconds_per_1000 = (time.perf_counter() - t1) / len(X_val) * 1000

    names = processed_feature_names(best, X_tr)
    result = {
        "model": name, "fold": fold, "val_index": X_val.index.to_numpy(), "val_proba": proba,
        "best_params": unprefixed(name, search.best_params_),
        "inner_ap": float(search.best_score_),
        "inner_recall_at_budget": float(search.cv_results_["mean_test_recall_at_fpr_budget"][search.best_index_]),
        "outer_ap": float(average_precision_score(y_val, proba)),
        "train_ap": float(average_precision_score(y_tr, best.predict_proba(X_tr)[:, 1])),
        "refit_seconds": float(search.refit_time_), "search_seconds": float(search_seconds),
        "predict_seconds_per_1000": float(predict_seconds_per_1000),
        "search_table": search_table(search), "feature_names": names,
        "builtin": builtin_importance(best, names, name),
        "perm_processed": permutation_processed(best, X_val, y_val, PERMUTATION_REPEATS),
        "perm_raw": permutation_raw(best, X_val, y_val, PERMUTATION_REPEATS),
    }

    if name in ("Random Forest", "XGBoost"):                 # SHAP on a random half of the held-out rows
        rng = np.random.default_rng(RANDOM_STATE + fold)
        pick = np.sort(rng.choice(len(X_val), size=min(SHAP_ROWS_PER_FOLD, len(X_val)), replace=False))
        Xp = processed_matrix(best, X_val.iloc[pick])
        values, base, unit = tree_shap(best, Xp, name)
        result.update({"shap_values": values, "shap_features": Xp, "shap_base": base, "shap_unit": unit,
                       "shap_y": y_val.iloc[pick].to_numpy()})

    if save:
        joblib.dump(result, path)
    if verbose:
        print(f"  {name} fold {fold}: outer AP {result['outer_ap']:.3f} | inner AP {result['inner_ap']:.3f} | "
              f"search {search_seconds:.0f}s | best {result['best_params']}")
    return result


def run_final_search(name, X, y, use_cache=True, verbose=True):
    """The same tuning procedure on ALL training rows: this chooses the hyper-parameters of the final model."""
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    path = CACHE_DIR / f"{slug(name)}_final.joblib"
    if use_cache and path.exists():
        return joblib.load(path)
    ratio = float((y == 0).sum() / (y == 1).sum())
    t0 = time.perf_counter()
    search = make_search(name, ratio)
    search.fit(X, y)
    result = {"model": name, "best_params": unprefixed(name, search.best_params_),
              "best_inner_ap": float(search.best_score_),
              "best_inner_recall_at_budget": float(search.cv_results_["mean_test_recall_at_fpr_budget"][search.best_index_]),
              "search_seconds": time.perf_counter() - t0, "search_table": search_table(search),
              "n_settings_tried": int(len(search.cv_results_["params"]))}
    joblib.dump(result, path)
    if verbose:
        print(f"  {name} FINAL search on all training rows: inner AP {result['best_inner_ap']:.3f} | "
              f"{result['search_seconds']:.0f}s | best {result['best_params']}")
    return result


# ----------------------------------------------------------------- helpers for the notebook
def nested_scores(fold_results, X):
    """Stitch the 5 held-out folds into one out-of-fold score per training row (aligned with X)."""
    scores = np.full(len(X), np.nan)
    for r in fold_results:
        scores[X.index.get_indexer(r["val_index"])] = r["val_proba"]
    assert not np.isnan(scores).any()
    return scores


BASELINE_CONFIG = {"Random Forest": "none", "XGBoost": "oversample",
                   "Logistic Regression": "none", "Decision Tree": "none"}   # the Phase 4 candidate settings


def baseline_results(X, y, use_cache=True, verbose=True):
    """
    Out-of-fold scores (same 5 outer folds) and timings of the UNTUNED Phase 4 models. Cached together with the
    tuned results so that baseline and tuned numbers always come from the same computer / library versions.
    """
    from evaluation import collect_oof_scores
    from models import build_pipeline

    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    path = CACHE_DIR / "baseline_models.joblib"
    if use_cache and path.exists():
        return joblib.load(path)

    train_idx, val_idx = outer_splits(X, y)[0]
    out = {}
    for name, imbalance in BASELINE_CONFIG.items():
        pipeline = build_pipeline(name, imbalance, y)
        scores = collect_oof_scores(pipeline, X, y, n_splits=5, n_repeats=1)[0]
        t0 = time.perf_counter()
        pipeline.fit(X.iloc[train_idx], y.iloc[train_idx])
        fit_seconds = time.perf_counter() - t0
        t1 = time.perf_counter()
        pipeline.predict_proba(X.iloc[val_idx])
        predict_seconds_per_1000 = (time.perf_counter() - t1) / len(val_idx) * 1000
        train_ap = average_precision_score(y.iloc[train_idx], pipeline.predict_proba(X.iloc[train_idx])[:, 1])
        out[name] = {"scores": scores, "refit_seconds": fit_seconds, "predict_seconds_per_1000": predict_seconds_per_1000,
                     "train_ap_fold0": float(train_ap), "imbalance": imbalance}
        if verbose:
            print(f"  baseline {name}: scored")
    joblib.dump(out, path)
    return out
