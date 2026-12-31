"""Admin: model evaluation and selection. The active model is stored in the database and used by every
prediction endpoint; this router is the only place that changes it."""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from .. import evaluation, model_service
from ..config import RISK_THRESHOLD
from ..database import get_db
from ..ml import MODEL_LABELS, registry
from ..models import User
from ..schemas import ActiveModelBody, EvaluateBody
from ..security import require_roles

router = APIRouter(prefix="/api/models", tags=["models"])

admin_only = require_roles("admin")


def _overview(db: Session) -> dict:
    active = model_service.get_active_key(db)
    latest = evaluation.latest_evaluations(db)
    return {
        "activeModel": active,
        "threshold": RISK_THRESHOLD,
        "evaluationDataset": evaluation.dataset_info(),
        "models": [
            {
                "key": key,
                "label": MODEL_LABELS[key],
                "algorithm": model.algorithm,
                "available": model.ready,
                "isActive": key == active,
                "loadError": model.load_error,
                "supportsPerStudentExplanation": model.supports_contributions,
                "metrics": evaluation.evaluation_dict(latest.get(key)),
            }
            for key, model in registry.models.items()
        ],
    }


@router.get("")
def list_models(_: User = Depends(admin_only), db: Session = Depends(get_db)):
    return _overview(db)


@router.put("/active")
def select_model(body: ActiveModelBody, user: User = Depends(admin_only), db: Session = Depends(get_db)):
    """Make `model` the one that scores every future prediction (saved in the database)."""
    if body.model not in registry.models:
        raise HTTPException(400, f"Unknown model. Choose one of: {', '.join(registry.models)}.")
    if not registry.get(body.model).ready:
        raise HTTPException(409, f"The {MODEL_LABELS[body.model]} model is not available on the server.")
    model_service.set_active_key(db, body.model, user.id)
    return _overview(db)


@router.post("/evaluate")
def evaluate_models(body: EvaluateBody | None = None, user: User = Depends(admin_only), db: Session = Depends(get_db)):
    """Run the real evaluation (one model, or every available model) on the hold-out dataset and store it."""
    wanted = body.model if body and body.model else None
    if wanted is not None and wanted not in registry.models:
        raise HTTPException(400, f"Unknown model. Choose one of: {', '.join(registry.models)}.")
    keys = [wanted] if wanted else registry.available_keys()
    for key in keys:
        if not registry.get(key).ready:
            raise HTTPException(409, f"The {MODEL_LABELS[key]} model is not available on the server.")
    try:
        for key in keys:
            evaluation.run_evaluation(db, registry.get(key), user.id)
    except evaluation.EvaluationUnavailable as exc:
        raise HTTPException(409, str(exc)) from exc
    return _overview(db)
