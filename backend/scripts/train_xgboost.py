"""Train the XGBoost risk model with domain (monotonic) constraints.

    python scripts/train_xgboost.py "<path to AI_Student_Performance_Dataset (1).xlsx or .csv>"

Writes backend/ml/xgboost_model.joblib. The app loads that file BEFORE the notebook export in the project root, so
the original model is left untouched; delete the new file to go back to it. Afterwards run
scripts/refresh_predictions.py so the stored history and the Model Evaluation page use the new model.

Why: the notebook model was an unconstrained gradient-boosted tree. On this data that let raising social-media
hours, LMS logins or sleep LOWER the predicted risk, made small habit changes jump the probability, and (because the
pipeline gave XGBoost a sparse matrix) read every real 0 as a missing value. See _training.py for what is done instead.
"""

import argparse
from pathlib import Path

from sklearn.pipeline import Pipeline
from xgboost import XGBClassifier

import _training as t

OUT = t.ML_DIR / "xgboost_model.joblib"

PARAMS = dict(n_estimators=400, max_depth=3, learning_rate=0.05, subsample=0.8, colsample_bytree=0.8,
              min_child_weight=20, reg_lambda=10, objective="binary:logistic", eval_metric="logloss",
              random_state=42, n_jobs=-1, enable_categorical=True)


def build(X) -> Pipeline:
    return Pipeline([("preprocessing", t.preprocessing()),
                     ("model", XGBClassifier(monotone_constraints=tuple(t.constraint_vector(X)), **PARAMS))])


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("dataset")
    ap.add_argument("--label-column", default="performance_status", help="1 = At Risk, 0 = On Track")
    args = ap.parse_args()
    t.run(args.dataset, args.label_column, build, OUT, PARAMS)
