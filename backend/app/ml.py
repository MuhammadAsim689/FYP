import logging
import math
import warnings
from pathlib import Path
import joblib
import numpy as np
import pandas as pd
import xgboost as xgb

from .config import MODEL_FILES, RISK_THRESHOLD

logger = logging.getLogger("app.ml")

# Input columns, in the exact order the pipeline was trained on.
FEATURES = [
    "age", "gender", "department", "semester", "course_name", "has_lab",
    "previous_cgpa", "previous_backlogs", "attendance_percentage",
    "assignment_average", "quiz_average", "midterm_marks",
    "lab_assignment_average", "lab_mid_average", "study_hours_per_day",
    "lms_logins_per_week", "sleep_hours", "social_media_hours",
    "family_support", "parent_education", "internet_access",
]
CATEGORICAL = ["gender", "department", "course_name", "family_support", "parent_education", "internet_access"]

LABELS = {
    "age": "Age", "gender": "Gender", "department": "Department", "semester": "Semester",
    "course_name": "Course", "has_lab": "Course has a lab", "previous_cgpa": "Previous CGPA",
    "previous_backlogs": "Previous backlogs", "attendance_percentage": "Attendance",
    "assignment_average": "Assignment average", "quiz_average": "Quiz average",
    "midterm_marks": "Midterm marks", "lab_assignment_average": "Lab assignment average",
    "lab_mid_average": "Lab mid marks", "study_hours_per_day": "Study hours per day",
    "lms_logins_per_week": "LMS logins per week", "sleep_hours": "Sleep hours",
    "social_media_hours": "Social media hours", "family_support": "Family support",
    "parent_education": "Parent education", "internet_access": "Internet access",
}

# Advice attached to a factor that the *model* identified as raising risk.
ADVICE = {
    "attendance_percentage": "Attendance is pulling the prediction towards risk - aim to attend every upcoming class.",
    "assignment_average": "Assignment results are a risk driver - review feedback and submit remaining work on time.",
    "quiz_average": "Quiz performance is a risk driver - revise regularly and practise past quizzes.",
    "midterm_marks": "Midterm marks are a risk driver - go through the midterm paper and fill the gaps before the final.",
    "lab_assignment_average": "Lab assignments are a risk driver - book extra lab practice time.",
    "lab_mid_average": "Lab mid marks are a risk driver - repeat the lab exercises it covered.",
    "previous_cgpa": "A low previous CGPA is a risk driver - consider academic advising and a structured study plan.",
    "previous_backlogs": "Previous backlogs are a risk driver - plan time to clear them alongside current courses.",
    "study_hours_per_day": "Few study hours are a risk driver - build a consistent daily study routine.",
    "lms_logins_per_week": "Low LMS activity is a risk driver - check the course portal several times a week.",
    "sleep_hours": "Sleep pattern is a risk driver - aim for a regular 7-8 hours.",
    "social_media_hours": "High social-media time is a risk driver - set limits during study hours.",
    "family_support": "Limited family support is a risk driver - involve the student counsellor.",
    "internet_access": "Internet access is a risk driver - arrange campus lab or library access.",
}
GENERIC_ADVICE = "Discuss the contributing factors with the course teacher and agree on an improvement plan."


def _is_missing(v) -> bool:
    return v is None or (isinstance(v, float) and math.isnan(v))


MODEL_XGBOOST = "xgboost"
MODEL_RANDOM_FOREST = "random_forest"
MODEL_LABELS = {MODEL_XGBOOST: "XGBoost", MODEL_RANDOM_FOREST: "Random Forest"}
DEFAULT_MODEL = MODEL_XGBOOST


class RiskModel:
    def __init__(self, key: str):
        self.key = key
        self.label = MODEL_LABELS[key]
        self.pipeline = None
        self.path = None
        self.load_error: str | None = None
        self._importance = None  # cached model-level importance (SHAP fallback)

    def load(self):
        """Load the pipeline. Raises RuntimeError when no file is found, so the caller decides how serious that is."""
        candidates = MODEL_FILES[self.key]
        for candidate in candidates:
            path = Path(candidate)
            if path.exists():
                with warnings.catch_warnings():
                    warnings.simplefilter("ignore")
                    pipeline = joblib.load(path)
                self.pipeline, self.path = pipeline, path
                self._pre = pipeline.named_steps["preprocessing"]
                self._clf = pipeline.named_steps["model"]
                self._out_names = list(self._pre.get_feature_names_out())
                self.load_error = None
                logger.info("Loaded %s model from %s", self.label, path)
                return
        raise RuntimeError(
            f"No {self.label} model file found. Looked in: " + ", ".join(str(c) for c in candidates)
        )

    @property
    def algorithm(self) -> str:
        """Class name of the final estimator, e.g. XGBClassifier / RandomForestClassifier."""
        return type(self._clf).__name__ if self.pipeline is not None else "-"

    @property
    def supports_contributions(self) -> bool:
        """Per-student TreeSHAP (XGBoost pred_contribs) exists only for the boosted model."""
        return self.key == MODEL_XGBOOST

    @property
    def ready(self) -> bool:
        return self.pipeline is not None

    def _frame(self, rows: list[dict]) -> pd.DataFrame:
        df = pd.DataFrame(
            [{f: (np.nan if _is_missing(r.get(f)) else r.get(f)) for f in FEATURES} for r in rows],
            columns=FEATURES,
        )
        # object dtype keeps strings and NaN together for the categorical imputer
        for c in CATEGORICAL:
            df[c] = df[c].astype(object).where(df[c].notna(), np.nan)
        for c in set(FEATURES) - set(CATEGORICAL):
            df[c] = pd.to_numeric(df[c], errors="coerce")
        return df

    def probabilities(self, rows: list[dict]) -> list[float]:
        """P(at risk) for each row."""
        if not rows:
            return []
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            return [float(p) for p in self.pipeline.predict_proba(self._frame(rows))[:, 1]]

    # ---- explainability: decoupled from prediction, so it may fail without affecting the result ----
    def _fold(self, values) -> dict[str, float]:
        """Sum one-hot columns back onto the feature they came from."""
        per_feature: dict[str, float] = {}
        for name, value in zip(self._out_names, values):
            _, _, rest = name.partition("__")
            source = next((c for c in CATEGORICAL if rest.startswith(c + "_")), rest)
            per_feature[source] = per_feature.get(source, 0.0) + float(value)
        return per_feature

    def _shap_contributions(self, df: pd.DataFrame):
        """TreeSHAP values (XGBoost pred_contribs) on the transformed matrix; last column is the bias."""
        transformed = self._pre.transform(df)
        return self._clf.get_booster().predict(xgb.DMatrix(transformed), pred_contribs=True)

    def feature_importance(self) -> dict[str, float]:
        """Static model-level importance per source feature, normalised to sum to 1 (cached)."""
        if self._importance is None:
            folded = self._fold(self._clf.feature_importances_)
            total = sum(folded.values()) or 1.0
            self._importance = {f: v / total for f, v in folded.items()}
        return self._importance

    def _shap_factors(self, row: dict, contrib, top_n: int) -> list[dict]:
        per_feature = self._fold(contrib[:-1])
        factors = []
        for feature, impact in sorted(per_feature.items(), key=lambda kv: abs(kv[1]), reverse=True):
            if abs(impact) < 0.02:
                continue
            value = row.get(feature)
            factors.append({
                "feature": feature,
                "label": LABELS[feature],
                "value": None if _is_missing(value) else value,
                "impact": round(impact, 3),
                "direction": "increases_risk" if impact > 0 else "reduces_risk",
            })
            if len(factors) == top_n:
                break
        return factors

    def _importance_factors(self, row: dict, top_n: int) -> tuple[list[dict], str]:
        """Fallback: the model's overall importance, limited to the features this student actually has."""
        try:
            importance = self.feature_importance()
        except Exception:
            logger.warning("Feature importance unavailable too; returning no explanation", exc_info=True)
            return [], "unavailable"
        factors = []
        for feature, share in sorted(importance.items(), key=lambda kv: kv[1], reverse=True):
            value = row.get(feature)
            if _is_missing(value) or share < 0.005:
                continue
            factors.append({"feature": feature, "label": LABELS[feature], "value": value,
                            "impact": round(share, 3), "direction": "model_importance"})
            if len(factors) == top_n:
                break
        return factors, "feature_importance"

    def explain_many(self, rows: list[dict], top_n: int = 5) -> list[tuple[float, list[dict], str]]:
        """(probability, factors, method) per row.

        The probability comes from the pipeline and never depends on the explanation. Factors normally
        come from TreeSHAP ("shap": a positive impact pushes towards "at risk"). If SHAP fails for any
        reason (missing dependency, version mismatch, ...) the same call degrades to static model-level
        feature importance ("feature_importance") instead of raising.
        """
        if not rows:
            return []
        df = self._frame(rows)
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            probs = self.pipeline.predict_proba(df)[:, 1]
            if self.supports_contributions:
                try:
                    contribs = self._shap_contributions(df)
                    return [(float(p), self._shap_factors(r, c, top_n), "shap")
                            for r, p, c in zip(rows, probs, contribs)]
                except Exception:
                    logger.warning("SHAP explanation failed - falling back to model feature importance",
                                   exc_info=True)

        out = []
        for row, prob in zip(rows, probs):
            factors, method = self._importance_factors(row, top_n)
            out.append((float(prob), factors, method))
        return out

    def explain(self, row: dict, top_n: int = 5) -> tuple[float, list[dict], str]:
        return self.explain_many([row], top_n)[0]


# Binary label of the model: 0 = On Track, 1 = At Risk.
STATUS_LABELS = {
    "At Risk": "At Risk — Early Intervention Recommended",  # the wording shown to users
    "On Track": "On Track",
}


def status_for(probability: float) -> str:
    return "At Risk" if probability >= RISK_THRESHOLD else "On Track"


def class_label(status: str) -> int:
    return 1 if status == "At Risk" else 0


def _num(value) -> str:
    """12.0 -> '12', 47.54 -> '47.5'"""
    return f"{float(value):.1f}".rstrip("0").rstrip(".")


def action_items_for(status: str, factors: list[dict], row: dict) -> list[dict]:
    """Factor-specific advice for an At Risk student.

    The five rules look at the recorded values in `row`. Assessments that have not happened yet are
    None (never estimated), so a rule simply does not fire for them. Self-reported habits are used as given.
    Returns [{"factor": ..., "message": ...}].
    """
    if status != "At Risk":
        drivers = [f for f in factors if f["direction"] == "increases_risk"][:3]
        text = (
            "Currently on track. Keep an eye on: " + ", ".join(f["label"].lower() for f in drivers) + "."
            if drivers
            else "Currently on track. Keep up the current study routine and attendance."
        )
        return [{"factor": "overall", "message": text}]

    def held(feature):
        value = row.get(feature)
        return None if _is_missing(value) else float(value)

    items: list[dict] = []

    attendance = held("attendance_percentage")
    if attendance is not None and attendance < 75:
        items.append({"factor": "attendance_percentage", "message": (
            f"Attendance is {_num(attendance)}%. Missing classes increases academic risk. "
            "Raise attendance above 75% immediately.")})

    low = [v for v in (held("quiz_average"), held("assignment_average")) if v is not None and v < 50]
    if low:
        items.append({"factor": "continuous_assessment", "message": (
            f"Low continuous assessment scores ({_num(min(low))}%). "
            "Review fundamental concepts or attend TA tutoring sessions.")})

    backlogs = held("previous_backlogs")
    if backlogs is not None and backlogs > 0:
        items.append({"factor": "previous_backlogs", "message": (
            f"Carrying {_num(backlogs)} active backlog(s). "
            "Allocate extra weekly study time for prerequisite clearing.")})

    study = held("study_hours_per_day")
    if study is not None and study < 2.0:
        items.append({"factor": "study_hours_per_day", "message": (
            f"Daily self-study time is low ({_num(study)} hrs/day). "
            "Increase self-study to at least 3 hours daily.")})

    social = held("social_media_hours")
    if social is not None and social > 4.0:
        items.append({"factor": "social_media_hours", "message": (
            f"High screen time ({_num(social)} hrs/day). "
            "Reduce social media usage to under 2 hours daily to improve academic focus.")})

    if not items:  # at risk, but none of the five rules apply: fall back to what the model weighed most
        # only drivers the student can act on (e.g. not "course has a lab"), at most three
        drivers = [f for f in factors if f["direction"] == "increases_risk" and f["feature"] in ADVICE]
        for f in drivers[:3]:
            items.append({"factor": f["feature"], "message": ADVICE[f["feature"]]})
    return items or [{"factor": "overall", "message": GENERIC_ADVICE}]


class ModelRegistry:
    """Every model the app knows. XGBoost is required (the app refuses to start without it); the Random Forest
    is optional - if its file is missing or cannot be loaded it is listed as unavailable and cannot be selected."""

    def __init__(self):
        self.models = {key: RiskModel(key) for key in MODEL_LABELS}

    def load_all(self):
        self.models[DEFAULT_MODEL].load()  # fail fast, as before
        for key, model in self.models.items():
            if key == DEFAULT_MODEL:
                continue
            try:
                model.load()
            except Exception as exc:  # missing file, or a pickle written by an incompatible library version
                model.load_error = str(exc)
                logger.warning("%s model unavailable: %s", model.label, exc)

    def get(self, key: str) -> RiskModel:
        return self.models[key]

    @property
    def ready(self) -> bool:
        return self.models[DEFAULT_MODEL].ready

    def available_keys(self) -> list[str]:
        return [k for k, m in self.models.items() if m.ready]


registry = ModelRegistry()
