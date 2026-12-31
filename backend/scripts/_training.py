"""Shared pieces of the model training scripts (train_xgboost.py, train_random_forest.py).

Both models are trained the same way so they behave the same way in the what-if simulator:
  * monotone constraints from domain knowledge - more marks / attendance / study / LMS activity / sleep / CGPA never
    raises the risk, more backlogs / social-media hours never lowers it;
  * a DENSE preprocessing output (XGBoost reads the zeros of a sparse matrix as missing values, so a real 0 - no
    backlogs, 0 LMS logins, no lab - would be treated as unknown);
  * quality judged with student-grouped cross-validation (a student is never in both train and validation), because
    the 5 course rows of one student share the same habit values and trees can memorise them as a fingerprint;
  * trained on the same rows as the shipped models (everything except ml/evaluation/test_set.csv), so the Model
    Evaluation page still compares like with like.
"""

import json
import sys
import warnings
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.metrics import accuracy_score, f1_score, log_loss, precision_score, recall_score, roc_auc_score
from sklearn.model_selection import GroupKFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.config import EVAL_DATASET_PATH, RISK_THRESHOLD  # noqa: E402
from app.ml import CATEGORICAL, FEATURES  # noqa: E402

warnings.simplefilter("ignore")

ML_DIR = Path(__file__).resolve().parent.parent / "ml"
NUMERIC = [f for f in FEATURES if f not in CATEGORICAL]

# More of these never raises the risk / more of these never lowers it.
LOWERS_RISK = ["previous_cgpa", "attendance_percentage", "assignment_average", "quiz_average", "midterm_marks",
               "lab_assignment_average", "lab_mid_average", "study_hours_per_day", "lms_logins_per_week", "sleep_hours"]
RAISES_RISK = ["previous_backlogs", "social_media_hours"]

# End-to-end guard rail: (values to try, expected direction of the risk).
GUARD_GRIDS = {"social_media_hours": ([0, 2, 4, 6, 8], +1), "study_hours_per_day": ([0, 1, 2, 3, 4, 6], -1),
               "sleep_hours": ([4, 6, 7, 8, 9, 10], -1), "lms_logins_per_week": ([0, 2, 5, 8, 12], -1),
               "attendance_percentage": ([40, 60, 80, 100], -1), "quiz_average": ([20, 50, 80, 100], -1),
               "previous_backlogs": ([0, 1, 2, 3, 4], +1)}


def preprocessing() -> ColumnTransformer:
    return ColumnTransformer(
        [
            ("numeric", Pipeline([("imputer", SimpleImputer(strategy="median"))]), NUMERIC),
            ("categorical", Pipeline([("imputer", SimpleImputer(strategy="most_frequent")),
                                      ("encoder", OneHotEncoder(handle_unknown="ignore"))]), CATEGORICAL),
        ],
        sparse_threshold=0,  # dense output
    )


def constraint_vector(X: pd.DataFrame) -> list[int]:
    """-1 / +1 / 0 for every column the preprocessing produces (one-hot columns are 0)."""
    names = preprocessing().fit(X).get_feature_names_out()
    source = [n.split("__", 1)[1] for n in names]
    return [-1 if s in LOWERS_RISK else 1 if s in RAISES_RISK else 0 for s in source]


def scores(y, p, threshold=RISK_THRESHOLD) -> dict:
    pred = (p >= threshold).astype(int)
    return {"auc": round(float(roc_auc_score(y, p)), 4), "logloss": round(float(log_loss(y, p)), 4),
            "accuracy": round(float(accuracy_score(y, pred)), 4), "precision": round(float(precision_score(y, pred)), 4),
            "recall": round(float(recall_score(y, pred)), 4), "f1": round(float(f1_score(y, pred)), 4)}


def check_monotonic(pipe: Pipeline, X: pd.DataFrame) -> None:
    probe = X.sample(500, random_state=1)
    for feature, (values, direction) in GUARD_GRIDS.items():
        p = np.column_stack([pipe.predict_proba(probe.assign(**{feature: v}))[:, 1] for v in values])
        wrong = (np.diff(p, axis=1) * direction < -1e-9).any(axis=1).mean()
        assert wrong == 0, f"{feature}: {wrong:.1%} of rows move the wrong way"
    print("monotonic guard rail: OK for", ", ".join(GUARD_GRIDS))


def run(dataset: str, label_column: str, build, out: Path, params: dict) -> None:
    """build(X) -> an unfitted Pipeline. Reports grouped-CV and hold-out quality, checks the constraints, saves."""
    path = Path(dataset)
    df = pd.read_excel(path) if path.suffix.lower() in (".xlsx", ".xls") else pd.read_csv(path)
    y = df[label_column].astype(int)
    X = df[FEATURES]

    oof = np.zeros(len(df))
    for train, valid in GroupKFold(n_splits=5).split(X, y, df["student_id"]):
        oof[valid] = build(X.iloc[train]).fit(X.iloc[train], y.iloc[train]).predict_proba(X.iloc[valid])[:, 1]
    cv = scores(y, oof)
    print(f"student-grouped 5-fold CV @ threshold {RISK_THRESHOLD:g}: {cv}")

    hold = pd.read_csv(EVAL_DATASET_PATH)
    held = hold[["student_id", "course_name"]].assign(_held=1)
    merged = df[["student_id", "course_name"]].merge(held, how="left", on=["student_id", "course_name"])
    is_held = merged["_held"].eq(1).to_numpy()
    pipe = build(X[~is_held]).fit(X[~is_held], y[~is_held])
    hold_scores = scores(hold["at_risk"], pipe.predict_proba(hold[FEATURES])[:, 1])
    print(f"trained on {int((~is_held).sum())} rows; evaluation hold-out ({len(hold)} rows): {hold_scores}")

    check_monotonic(pipe, X)

    out.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(pipe, out)
    report = {"params": {k: v for k, v in params.items() if k != "n_jobs"}, "threshold": RISK_THRESHOLD,
              "grouped_cv": cv, "evaluation_holdout": hold_scores, "rows": int(len(df)),
              "monotone": {"lowers_risk": LOWERS_RISK, "raises_risk": RAISES_RISK}}
    out.with_suffix(".report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print("saved", out)
