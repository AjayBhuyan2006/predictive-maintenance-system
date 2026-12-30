"""
metrics.py
----------
Confusion-matrix based metrics, threshold sweeps, cost analysis and
objective-based threshold selection.

Vocabulary (failure = positive class):
    TP failure predicted, failure real      FN failure missed
    FP alarm, but machine was fine          TN quiet, machine fine
"""

import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score, roc_auc_score

# 0.005 steps between 0.005 and 0.995, plus the default 0.5
DEFAULT_THRESHOLDS = np.round(np.arange(0.005, 1.0, 0.005), 3)


def confusion_counts(y_true, y_pred):
    y_true = np.asarray(y_true)
    y_pred = np.asarray(y_pred)
    return {
        "tp": int(((y_pred == 1) & (y_true == 1)).sum()),
        "fp": int(((y_pred == 1) & (y_true == 0)).sum()),
        "fn": int(((y_pred == 0) & (y_true == 1)).sum()),
        "tn": int(((y_pred == 0) & (y_true == 0)).sum()),
    }


def rates_from_counts(tp, fp, fn, tn):
    """All threshold-dependent metrics from the four counts (NaN where undefined)."""
    n_pos, n_neg = tp + fn, fp + tn
    precision = tp / (tp + fp) if (tp + fp) > 0 else np.nan
    recall = tp / n_pos if n_pos > 0 else np.nan
    f1 = 2 * tp / (2 * tp + fp + fn) if (2 * tp + fp + fn) > 0 else np.nan
    return {
        "precision": precision,
        "recall": recall,
        "f1": f1,
        "fpr": fp / n_neg if n_neg > 0 else np.nan,       # false alarms / all healthy
        "fnr": fn / n_pos if n_pos > 0 else np.nan,       # missed failures / all failures (= 1 - recall)
        "accuracy": (tp + tn) / (tp + fp + fn + tn),
    }


def threshold_table(y_true, score_matrix, thresholds=DEFAULT_THRESHOLDS):
    """
    Sweep decision thresholds. `score_matrix` has one row per CV repeat; counts
    and rates are computed per repeat and then averaged, so the table reflects
    typical behaviour (std columns show how much it moves between repeats).
    """
    y_true = np.asarray(y_true)
    score_matrix = np.atleast_2d(score_matrix)
    rows = []
    for t in thresholds:
        per_repeat = []
        for scores in score_matrix:
            counts = confusion_counts(y_true, (scores >= t).astype(int))
            per_repeat.append({**counts, **rates_from_counts(**counts)})
        frame = pd.DataFrame(per_repeat)
        row = {"threshold": float(t)}
        for col in ["tp", "fp", "fn", "tn", "precision", "recall", "f1", "fpr", "fnr", "accuracy"]:
            row[col] = frame[col].mean()
        row["recall_std"] = frame["recall"].std(ddof=0)
        row["precision_std"] = frame["precision"].std(ddof=0)
        rows.append(row)
    return pd.DataFrame(rows)


def wilson_interval(successes, trials, z=1.96):
    """95 % Wilson confidence interval for a proportion (good for small samples)."""
    if trials == 0:
        return (np.nan, np.nan)
    p = successes / trials
    denom = 1 + z ** 2 / trials
    centre = (p + z ** 2 / (2 * trials)) / denom
    half = z * np.sqrt(p * (1 - p) / trials + z ** 2 / (4 * trials ** 2)) / denom
    return (centre - half, centre + half)


def ranking_scores(y_true, score_matrix):
    """ROC-AUC and PR-AUC (average precision) per repeat -> mean and std."""
    score_matrix = np.atleast_2d(score_matrix)
    roc = [roc_auc_score(y_true, s) for s in score_matrix]
    pr = [average_precision_score(y_true, s) for s in score_matrix]
    return {"roc_auc": np.mean(roc), "roc_auc_std": np.std(roc, ddof=0),
            "pr_auc": np.mean(pr), "pr_auc_std": np.std(pr, ddof=0)}


# ------------------------------------------------------------ cost analysis
def cost_table(table, cost_ratios=(1, 5, 10, 20, 50)):
    """
    Expected cost per 1,000 machine-runs, in units of ONE unnecessary
    inspection:   cost = ratio * (missed failures) + (false alarms).
    The ratio is an ASSUMPTION about the business (how many times worse a missed
    failure is than a needless inspection) - it is not learned from the data.
    """
    n = table.loc[0, ["tp", "fp", "fn", "tn"]].sum()
    out = []
    for ratio in cost_ratios:
        cost = (ratio * table["fn"] + table["fp"]) / n * 1000
        best = int(cost.idxmin())
        out.append({"cost_ratio_FN_to_FP": ratio, "best_threshold": table.loc[best, "threshold"],
                    "cost_per_1000_runs": cost.iloc[best],
                    "recall": table.loc[best, "recall"], "precision": table.loc[best, "precision"],
                    "fn": table.loc[best, "fn"], "fp": table.loc[best, "fp"]})
    return pd.DataFrame(out)


# ------------------------------------------------------ threshold selection
def _prefer_central(candidates):
    """Tie-break: among equally good thresholds, take the one closest to 0.5."""
    return candidates.iloc[(candidates["threshold"] - 0.5).abs().argsort().iloc[0]]


def pick_max_precision_at_recall(table, min_recall):
    """Objective A: catch at least `min_recall` of failures, with the fewest false alarms."""
    ok = table[table["recall"] >= min_recall].dropna(subset=["precision"])
    if ok.empty:
        return None
    best = ok[ok["precision"] >= ok["precision"].max() - 1e-12]
    return _prefer_central(best)


def pick_max_f1(table):
    """Objective B: best balance of precision and recall."""
    ok = table.dropna(subset=["f1"])
    best = ok[ok["f1"] >= ok["f1"].max() - 1e-12]
    return _prefer_central(best)


def pick_max_recall_at_precision(table, min_precision):
    """Objective C: alarms must be trustworthy (>= min_precision); catch as many failures as possible."""
    ok = table[table["precision"] >= min_precision].dropna(subset=["recall"])
    if ok.empty:
        return None
    best = ok[ok["recall"] >= ok["recall"].max() - 1e-12]
    return _prefer_central(best)


# ------------------------------------------------------ fast / bootstrap tools
def fast_threshold_table(y_true, scores, thresholds=DEFAULT_THRESHOLDS):
    """Vectorised threshold sweep for ONE score vector (used for bootstrapping)."""
    y_true = np.asarray(y_true)
    scores = np.asarray(scores)
    pos = np.sort(scores[y_true == 1])
    neg = np.sort(scores[y_true == 0])
    thresholds = np.asarray(thresholds)
    tp = len(pos) - np.searchsorted(pos, thresholds, side="left")      # scores >= threshold
    fp = len(neg) - np.searchsorted(neg, thresholds, side="left")
    fn, tn = len(pos) - tp, len(neg) - fp
    with np.errstate(divide="ignore", invalid="ignore"):
        precision = np.where(tp + fp > 0, tp / (tp + fp), np.nan)
        recall = tp / len(pos)
        f1 = np.where(2 * tp + fp + fn > 0, 2 * tp / (2 * tp + fp + fn), np.nan)
    return pd.DataFrame({"threshold": thresholds, "tp": tp, "fp": fp, "fn": fn, "tn": tn,
                         "precision": precision, "recall": recall, "f1": f1,
                         "fpr": fp / len(neg), "fnr": fn / len(pos)})


def stratified_bootstrap_indices(y_true, rng):
    """Resample failures and healthy rows separately, so every resample keeps the class counts."""
    y_true = np.asarray(y_true)
    pos, neg = np.where(y_true == 1)[0], np.where(y_true == 0)[0]
    return np.concatenate([rng.choice(pos, len(pos)), rng.choice(neg, len(neg))])


def bootstrap_metric_differences(y_true, scores_by_model, metric_fn, reference, n_boot=1000, seed=42):
    """
    Paired bootstrap: for each resample, compute `metric_fn` for every model on the SAME
    rows, and return the differences (model - reference) so models can be compared fairly.
    """
    rng = np.random.default_rng(seed)
    y_true = np.asarray(y_true)
    values = {name: [] for name in scores_by_model}
    for _ in range(n_boot):
        idx = stratified_bootstrap_indices(y_true, rng)
        for name, s in scores_by_model.items():
            values[name].append(metric_fn(y_true[idx], np.asarray(s)[idx]))
    values = {k: np.array(v) for k, v in values.items()}
    diffs = {k: v - values[reference] for k, v in values.items() if k != reference}
    return values, diffs


def bootstrap_chosen_thresholds(y_true, scores, picker, n_boot=500, seed=42,
                                thresholds=DEFAULT_THRESHOLDS):
    """How much does the chosen threshold move if the data were slightly different?"""
    rng = np.random.default_rng(seed)
    y_true, scores = np.asarray(y_true), np.asarray(scores)
    chosen = []
    for _ in range(n_boot):
        idx = stratified_bootstrap_indices(y_true, rng)
        table = fast_threshold_table(y_true[idx], scores[idx], thresholds)
        row = picker(table)
        chosen.append(np.nan if row is None else row["threshold"])
    return np.array(chosen)


def pick_max_recall_at_fpr(table, max_fpr):
    """
    Objective A: a false-alarm BUDGET. Allow at most `max_fpr` of healthy runs to raise an
    alarm, then catch as many failures as possible. Tie-break: highest threshold (fewest alarms).
    """
    ok = table[table["fpr"] <= max_fpr].dropna(subset=["recall"])
    if ok.empty:
        return None
    best = ok[ok["recall"] >= ok["recall"].max() - 1e-12]
    return best.loc[best["threshold"].idxmax()]
