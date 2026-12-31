import logging
import os
import secrets
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent  # backend/
PROJECT_ROOT = BASE_DIR.parent

load_dotenv(BASE_DIR / ".env")

logger = logging.getLogger("app")


def _database_url() -> str:
    url = os.getenv("DATABASE_URL", "").strip()
    if not url:
        return f"sqlite:///{(BASE_DIR / 'app.db').as_posix()}"
    # Heroku-style URLs -> SQLAlchemy + psycopg 3 driver
    if url.startswith("postgres://"):
        url = "postgresql://" + url[len("postgres://"):]
    if url.startswith("postgresql://"):
        url = "postgresql+psycopg://" + url[len("postgresql://"):]
    return url


DATABASE_URL = _database_url()

# Secrets that appear in this repository's history: anyone could sign a login token with them.
PUBLIC_SECRETS = {"dev-only-secret-change-me"}
JWT_SECRET_FILE = BASE_DIR / ".jwt_secret"  # git-ignored


def _jwt_secret(secret_file: Path = JWT_SECRET_FILE) -> str:
    """JWT_SECRET from the environment, otherwise a random secret generated once and kept in `secret_file`.

    There is deliberately no built-in default. Keeping the generated value on disk means logins survive restarts."""
    configured = os.getenv("JWT_SECRET", "").strip()
    if configured and configured not in PUBLIC_SECRETS:
        return configured
    try:
        saved = secret_file.read_text(encoding="utf-8").strip() if secret_file.exists() else ""
        if len(saved) < 32:
            secret_file.write_text(secrets.token_urlsafe(48), encoding="utf-8")
            saved = secret_file.read_text(encoding="utf-8").strip()
            logger.warning("JWT_SECRET is not set - generated a random secret in %s.", secret_file)
        return saved
    except OSError:
        logger.warning("JWT_SECRET is not set and %s cannot be written - logins will end when the server restarts.",
                       secret_file)
        return secrets.token_urlsafe(48)


JWT_SECRET = _jwt_secret()
JWT_ALGORITHM = "HS256"
JWT_EXPIRE_HOURS = int(os.getenv("JWT_EXPIRE_HOURS", "12"))

CORS_ORIGINS = [
    o.strip()
    for o in os.getenv(
        "CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"
    ).split(",")
    if o.strip()
]

# Development convenience: any localhost port may call the API, so the app still works if Vite starts on 5174 because
# 5173 is taken. Set CORS_ALLOW_LOCALHOST=false in a real deployment and list the real origin in CORS_ORIGINS.
CORS_LOCALHOST_REGEX = (
    r"https?://(localhost|127\.0\.0\.1)(:\d+)?"
    if os.getenv("CORS_ALLOW_LOCALHOST", "true").strip().lower() not in ("0", "false", "no")
    else None
)

FRONTEND_URL = os.getenv("FRONTEND_URL", "http://localhost:5173")

# Trained models, by registry key. The notebook export is called xgboost_student_performance_model.joblib (the
# shorter xgboost_model.joblib is also accepted); MODEL_PATH / RANDOM_FOREST_MODEL_PATH override them.
MODEL_FILES = {
    "xgboost": [
        p
        for p in (
            os.getenv("MODEL_PATH"),
            BASE_DIR / "ml" / "xgboost_model.joblib",
            PROJECT_ROOT / "xgboost_model.joblib",
            PROJECT_ROOT / "xgboost_student_performance_model.joblib",
        )
        if p
    ],
    "random_forest": [
        p
        for p in (
            os.getenv("RANDOM_FOREST_MODEL_PATH"),
            BASE_DIR / "ml" / "random_forest_model.joblib",
            PROJECT_ROOT / "random_forest_model.joblib",
            PROJECT_ROOT / "random_forest_student_performance_model.joblib",
        )
        if p
    ],
}

# Labelled hold-out set used by Model Evaluation: the 21 model feature columns plus `at_risk` (1 = At Risk,
# 0 = On Track). No evaluation numbers exist until this file is provided.
EVAL_DATASET_PATH = Path(os.getenv("EVAL_DATASET_PATH") or BASE_DIR / "ml" / "evaluation" / "test_set.csv")

# Operational baseline, NOT a scientifically definitive failure boundary: the initial classification
# threshold is 0.6 for early warnings and will be dynamically tuned/optimized based on Precision-Recall
# trade-offs and early-intervention priorities (a lower value catches more students at the cost of more
# false alarms). P(at risk) at or above it is class 1 = "At Risk"; below it, class 0 = "On Track".
RISK_THRESHOLD = float(os.getenv("RISK_THRESHOLD", "0.6"))
THRESHOLD_NOTE = (
    f"The initial classification threshold is set to {RISK_THRESHOLD:g} for early warnings and will be "
    "dynamically tuned/optimized based on Precision-Recall trade-offs and early intervention priorities."
)

# Alerts are built in memory by default (batch response + UI banner). Set PERSIST_ALERTS=true to
# also store them in the `alerts` table so teachers get a notification history.
PERSIST_ALERTS = os.getenv("PERSIST_ALERTS", "false").strip().lower() in ("1", "true", "yes", "on")
