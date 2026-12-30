"""
scoring.py
----------
Scoring functions used to TUNE the models.

Why these scores?  The maintenance objective chosen in Phase 4 is an
"inspection budget": warn about as many failures as possible while at most
~0.5 % of healthy machine-runs raise a false alarm. Two scores follow from that:

  * average_precision (PR-AUC)  - how well failures are ranked above healthy
    machines, with extra weight on the top of the ranking (where few false
    alarms are allowed). Smooth and stable -> used to PICK the best settings.
  * recall at a 0.5 % false-alarm rate - exactly the budget objective, but each
    validation fold has only ~7 permitted false alarms, so it is noisy.
    -> recorded as a CHECK, not used to pick settings.
"""

import numpy as np
from sklearn.metrics import make_scorer, roc_curve

FPR_BUDGET = 0.005       # objective A of Phase 4


def recall_at_fpr(y_true, y_score, max_fpr=FPR_BUDGET):
    """Highest recall achievable while at most `max_fpr` of healthy runs raise an alarm."""
    fpr, tpr, _ = roc_curve(y_true, y_score)
    return float(tpr[fpr <= max_fpr].max())


# scikit-learn will call predict_proba and hand the failure probability to the function
recall_at_budget_scorer = make_scorer(recall_at_fpr, response_method="predict_proba")

SEARCH_SCORING = {"average_precision": "average_precision", "recall_at_fpr_budget": recall_at_budget_scorer}
REFIT_METRIC = "average_precision"
