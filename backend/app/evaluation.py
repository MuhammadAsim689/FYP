"""Model evaluation on a labelled hold-out set. Nothing here is hard-coded: the numbers come from running the
loaded model on the dataset file and are stored in `model_evaluations`.

Dataset format (CSV): the 21 model feature columns (see ml.FEATURES) plus `at_risk` (1 = At Risk, 0 = On Track).
Extra columns (e.g. student_id) are ignored. An optional `<file>.meta.json` next to it may carry a "description"
that is shown to the admin (where the rows came from).
"""

import json
from pathlib import Path

import pandas as pd
from sklearn.metrics import accuracy_score, confusion_matrix, f1_score, precision_score, recall_score
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from . import config
from .config import RISK_THRESHOLD
from .ml import FEATURES, RiskModel
from .models import ModelEvaluation

TARGET = "at_risk"


class EvaluationUnavailable(Exception):
    """The evaluation dataset is missing or unusable - the message is shown to the admin."""


def dataset_path() -> Path:
    return Path(config.EVAL_DATASET_PATH)


def load_dataset() -> pd.DataFrame:
    path = dataset_path()
    if not path.exists():
        raise EvaluationUnavailable(
            f"No evaluation dataset found. Provide a labelled hold-out CSV at {path} with the columns "
            f"{', '.join(FEATURES)} and {TARGET} (1 = At Risk, 0 = On Track), or set EVAL_DATASET_PATH."
        )
    try:
        df = pd.read_csv(path)
    except Exception as exc:
        raise EvaluationUnavailable(f"The evaluation dataset could not be read: {exc}") from exc

    missing = [c for c in FEATURES + [TARGET] if c not in df.columns]
    if missing:
        raise EvaluationUnavailable(f"The evaluation dataset is missing column(s): {', '.join(missing)}.")
    if df[TARGET].isna().any() or not set(df[TARGET].unique()) <= {0, 1}:
        raise EvaluationUnavailable(f"Column {TARGET} must contain only 0 (On Track) and 1 (At Risk).")
    if len(df) == 0:
        raise EvaluationUnavailable("The evaluation dataset has no rows.")
    return df


def dataset_info() -> dict:
    """What the admin page shows about the evaluation data (never raises)."""
    path = dataset_path()
    info = {"available": False, "name": path.name, "rows": None, "atRisk": None, "description": None, "problem": None}
    try:
        df = load_dataset()
    except EvaluationUnavailable as exc:
        info["problem"] = str(exc)
        return info
    info.update(available=True, rows=int(len(df)), atRisk=int((df[TARGET] == 1).sum()))
    meta = path.with_suffix(".meta.json")
    if meta.exists():
        try:
            info["description"] = json.loads(meta.read_text(encoding="utf-8")).get("description")
        except (OSError, ValueError):
            pass
    return info


def compute_metrics(model: RiskModel, df: pd.DataFrame) -> dict:
    """Score every row through the same inference path production uses, then compare with the labels."""
    y_true = df[TARGET].astype(int).tolist()
    probs = model.probabilities(df[FEATURES].to_dict("records"))
    y_pred = [1 if p >= RISK_THRESHOLD else 0 for p in probs]
    tn, fp, fn, tp = confusion_matrix(y_true, y_pred, labels=[0, 1]).ravel()
    return {
        "n_samples": len(y_true),
        "threshold": RISK_THRESHOLD,
        # binary classification: precision / recall / F1 are for the positive class (1 = At Risk)
        "accuracy": float(accuracy_score(y_true, y_pred)),
        "precision": float(precision_score(y_true, y_pred, pos_label=1, zero_division=0)),
        "recall": float(recall_score(y_true, y_pred, pos_label=1, zero_division=0)),
        "f1": float(f1_score(y_true, y_pred, pos_label=1, zero_division=0)),
        "true_negatives": int(tn), "false_positives": int(fp), "false_negatives": int(fn), "true_positives": int(tp),
    }


def run_evaluation(db: Session, model: RiskModel, user_id: int | None) -> ModelEvaluation:
    df = load_dataset()
    record = ModelEvaluation(
        model_key=model.key, dataset_name=dataset_path().name, evaluated_by=user_id, **compute_metrics(model, df)
    )
    db.add(record)
    db.commit()
    return record


def latest_evaluations(db: Session) -> dict[str, ModelEvaluation]:
    newest = select(func.max(ModelEvaluation.id)).group_by(ModelEvaluation.model_key)
    return {e.model_key: e for e in db.scalars(select(ModelEvaluation).where(ModelEvaluation.id.in_(newest)))}


def evaluation_dict(e: ModelEvaluation | None) -> dict | None:
    if e is None:
        return None
    return {
        "accuracy": e.accuracy, "precision": e.precision, "recall": e.recall, "f1": e.f1,
        "nSamples": e.n_samples, "threshold": e.threshold, "datasetName": e.dataset_name,
        "evaluatedAt": e.evaluated_at.isoformat(),
        "confusion": {"tn": e.true_negatives, "fp": e.false_positives, "fn": e.false_negatives,
                      "tp": e.true_positives},
    }
