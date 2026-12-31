"""Which model is active. The database is the source of truth: the choice survives page reloads and restarts, and
the frontend never decides which model scores a student."""

import logging

from sqlalchemy.orm import Session

from .ml import DEFAULT_MODEL, RiskModel, registry
from .models import SystemSetting

logger = logging.getLogger("app.model_service")

ACTIVE_MODEL_SETTING = "active_model"


def get_active_key(db: Session) -> str:
    row = db.get(SystemSetting, ACTIVE_MODEL_SETTING)
    key = row.value if row else DEFAULT_MODEL
    if key not in registry.models or not registry.get(key).ready:
        # e.g. the Random Forest file was removed after it was selected: keep the app working
        logger.warning("Active model %r is not available - using %s", key, DEFAULT_MODEL)
        return DEFAULT_MODEL
    return key


def active_model(db: Session) -> RiskModel:
    return registry.get(get_active_key(db))


def set_active_key(db: Session, key: str, user_id: int | None) -> None:
    row = db.get(SystemSetting, ACTIVE_MODEL_SETTING)
    if row is None:
        db.add(SystemSetting(key=ACTIVE_MODEL_SETTING, value=key, updated_by=user_id))
    else:
        row.value, row.updated_by = key, user_id
    db.commit()
