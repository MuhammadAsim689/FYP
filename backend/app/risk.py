"""Turns database rows into model feature vectors and model output into API results.

Multi-stage evaluation. A course is evaluated at the stage its recorded data supports, and the model only
ever sees values that really exist - an assessment that has not happened yet is passed as None, never
estimated or replaced by a median (the trained pipeline's own imputer handles the gap):

  Stage 1  pre-semester / onboarding     prior CGPA, prior backlogs, department, semester, behavioural survey
                                         (+ the other profile and course attributes)
  Stage 2  mid-quarter / formative       Stage 1 + attendance, quiz and assignment averages
  Stage 3  post-midterm / comprehensive  Stage 2 + midterm (and lab midterm) marks - every assessment

Self-reported behaviour (study / sleep / social media hours) is used exactly as entered; the app does not try
to second-guess it.
"""

from sqlalchemy import select
from sqlalchemy.orm import Session

from .config import RISK_THRESHOLD
from .ml import FEATURES, LABELS, MODEL_LABELS, STATUS_LABELS, RiskModel, action_items_for, class_label, status_for
from .model_service import active_model
from .models import Assessment, Attendance, Course, Enrollment, Prediction, StudentProfile, User

# The app lets admins type free-text departments; the model knows four labels.
DEPARTMENT_TO_MODEL = {
    "computer science": "BSCS", "cs": "BSCS", "bscs": "BSCS",
    "software engineering": "BSSE", "se": "BSSE", "bsse": "BSSE",
    "data science": "BS Data Science", "bs data science": "BS Data Science",
    "cyber security": "BS Cyber Security", "bs cyber security": "BS Cyber Security",
}

# Lab assignments are continuous work like ordinary assignments, so they count as formative; the exams
# (midterm, lab midterm) are what move a course to Stage 3.
FORMATIVE = ("attendance_percentage", "quiz_average", "assignment_average", "lab_assignment_average")
SUMMATIVE = ("midterm_marks", "lab_mid_average")
LABS = ("lab_assignment_average", "lab_mid_average")
STATIC = tuple(f for f in FEATURES if f not in FORMATIVE + SUMMATIVE)         # known before the semester starts

STAGE_FEATURES = {1: STATIC, 2: STATIC + FORMATIVE, 3: STATIC + FORMATIVE + SUMMATIVE}
STAGE_NAMES = {
    1: "Stage 1 - Pre-semester (onboarding)",
    2: "Stage 2 - Mid-quarter (formative)",
    3: "Stage 3 - Post-midterm (comprehensive)",
}


def model_department(value: str | None) -> str | None:
    return DEPARTMENT_TO_MODEL.get((value or "").strip().lower())  # unknown -> imputed by the model


def attendance_percentage(attendance: Attendance | None) -> float | None:
    if attendance is None or not attendance.total_classes:
        return None
    return round(attendance.attended_classes / attendance.total_classes * 100, 1)


def _mean(values) -> float | None:
    values = [v for v in values if v is not None]
    return sum(values) / len(values) if values else None


def total_percentage(row: dict) -> float | None:
    """Overall mark over the assessments that have actually been held."""
    return _round1(_mean([row.get("quiz_average"), row.get("assignment_average"), row.get("midterm_marks"),
                          _mean([row.get(f) for f in LABS])]))


def _round1(value):
    return None if value is None else round(value, 1)


# ---------------------------------------------------------------- multi-stage evaluation
def stage_for(row: dict) -> int:
    """The latest stage whose data has started to exist for this row."""
    if any(row.get(f) is not None for f in SUMMATIVE):
        return 3
    if any(row.get(f) is not None for f in FORMATIVE):
        return 2
    return 1


def pending_assessments(row: dict) -> list[dict]:
    """Assessments the course will still produce (labs only if the course has a lab)."""
    has_lab = row.get("has_lab") == 1
    return [
        {"feature": f, "label": LABELS[f]}
        for f in FORMATIVE + SUMMATIVE
        if row.get(f) is None and (f not in LABS or has_lab)
    ]


def finalize(row: dict) -> dict:
    """Give a raw feature row its stage-based representation. Idempotent; returns the same dict.

    Features that belong to a later stage are explicitly None. Nothing is estimated.
    """
    if "_finalized" in row:
        return row

    stage = stage_for(row)
    allowed = set(STAGE_FEATURES[stage])
    for feature in FEATURES:
        if feature not in allowed:
            row[feature] = None
    row["_total"] = total_percentage(row)
    row["_stage"] = stage
    row["_pending"] = pending_assessments(row)
    row["_finalized"] = True
    return row


# ---------------------------------------------------------------- building rows
def build_row(
    user: User,
    profile: StudentProfile | None,
    course: Course | None,
    assessment: Assessment | None,
    attendance: Attendance | None,
) -> dict:
    p = profile
    return {
        "age": p.age if p else None,
        "gender": p.gender if p else None,
        "department": model_department((p.department if p else None) or (course.department if course else None)),
        "semester": (p.semester if p and p.semester is not None else (course.semester if course else None)),
        "course_name": course.name if course else None,
        "has_lab": int(bool(course.has_lab)) if course else None,
        "previous_cgpa": p.previous_cgpa if p else None,
        "previous_backlogs": p.previous_backlogs if p else None,
        "attendance_percentage": attendance_percentage(attendance),
        "assignment_average": assessment.assignment_avg if assessment else None,
        "quiz_average": assessment.quiz_avg if assessment else None,
        "midterm_marks": assessment.midterm_marks if assessment else None,
        "lab_assignment_average": assessment.lab_assignment_avg if assessment else None,
        "lab_mid_average": assessment.lab_mid_avg if assessment else None,
        "study_hours_per_day": p.study_hours_per_day if p else None,
        "lms_logins_per_week": p.lms_logins_per_week if p else None,
        "sleep_hours": p.sleep_hours if p else None,
        "social_media_hours": p.social_media_hours if p else None,
        "family_support": p.family_support if p else None,
        "parent_education": p.parent_education if p else None,
        "internet_access": p.internet_access if p else None,
    }


def _has_basis(row: dict) -> bool:
    """Is there anything to predict from? A Stage 1 forecast needs the prior academic record."""
    return any(row.get(f) is not None for f in ("previous_cgpa", "previous_backlogs") + FORMATIVE + SUMMATIVE)


def collect_rows(
    db: Session, student_ids: list[int] | None = None, course_ids: list[int] | None = None
) -> list[tuple[int, int, dict]]:
    """One finalized feature row per (student, enrolled course) that has something to predict from."""
    stmt = select(Enrollment.student_id, Enrollment.course_id)
    if student_ids is not None:
        stmt = stmt.where(Enrollment.student_id.in_(student_ids))
    if course_ids is not None:
        stmt = stmt.where(Enrollment.course_id.in_(course_ids))
    pairs = db.execute(stmt).all()
    if not pairs:
        return []

    sids = {s for s, _ in pairs}
    cids = {c for _, c in pairs}
    users = {u.id: u for u in db.scalars(select(User).where(User.id.in_(sids)))}
    profiles = {p.user_id: p for p in db.scalars(select(StudentProfile).where(StudentProfile.user_id.in_(sids)))}
    courses = {c.id: c for c in db.scalars(select(Course).where(Course.id.in_(cids)))}
    assessments = {
        (a.student_id, a.course_id): a
        for a in db.scalars(select(Assessment).where(Assessment.student_id.in_(sids), Assessment.course_id.in_(cids)))
    }
    attendance = {
        (a.student_id, a.course_id): a
        for a in db.scalars(select(Attendance).where(Attendance.student_id.in_(sids), Attendance.course_id.in_(cids)))
    }

    rows = []
    for sid, cid in pairs:
        row = build_row(users[sid], profiles.get(sid), courses[cid], assessments.get((sid, cid)),
                        attendance.get((sid, cid)))
        if _has_basis(row):
            rows.append((sid, cid, finalize(row)))
    return rows


def single_row(db: Session, student_id: int, course_id: int | None) -> dict:
    """RAW feature row for one student (and optionally one course), even if data is sparse.
    Assessments that have not happened stay None; call finalize() before scoring."""
    user = db.get(User, student_id)
    profile = db.get(StudentProfile, student_id)
    course = db.get(Course, course_id) if course_id else None
    assessment = attendance = None
    if course:
        assessment = db.scalar(
            select(Assessment).where(Assessment.student_id == student_id, Assessment.course_id == course_id)
        )
        attendance = db.scalar(
            select(Attendance).where(Attendance.student_id == student_id, Attendance.course_id == course_id)
        )
    return build_row(user, profile, course, assessment, attendance)


def risk_summary(
    db: Session, student_ids: list[int] | None, course_ids: list[int] | None = None, model: RiskModel | None = None
) -> dict[int, dict]:
    """Worst-course risk per student, scored in a single batch by the active model."""
    model = model or active_model(db)
    triples = collect_rows(db, student_ids, course_ids)
    probs = model.probabilities([row for _, _, row in triples])
    best: dict[int, dict] = {}
    for (sid, cid, row), p in zip(triples, probs):
        if sid not in best or p > best[sid]["risk_probability"]:
            best[sid] = {
                "risk_probability": round(p, 4),
                "risk_status": status_for(p),
                "stage": row["_stage"],
                "course_id": cid,
                "course": row["course_name"],
            }
    return best


# ---------------------------------------------------------------- results
def predict_course(db: Session, model: RiskModel, student_id: int, course_id: int, overrides: dict | None = None) -> dict:
    """Score one (student, course) from the database (typed-in values in `overrides` win) and shape the result."""
    row = {**single_row(db, student_id, course_id), **(overrides or {})}
    finalize(row)
    prob, factors, method = model.explain(row)
    return make_result(row, prob, factors, method, model.key)


def make_result(row: dict, probability: float, factors: list[dict], explanation_method: str = "shap",
                model_key: str = "xgboost") -> dict:
    """Shape one model result for the API."""
    finalize(row)
    status = status_for(probability)
    actions = action_items_for(status, factors, row)
    notes = {
        "feature_importance": "A per-student explanation is not available from this model right now; "
                              "showing the model's overall feature importance.",
        "unavailable": "Explanation is temporarily unavailable.",
    }
    return {
        "model": model_key,                        # which model produced this result
        "model_label": MODEL_LABELS[model_key],
        "status": status,                          # "At Risk" | "On Track"
        "status_label": STATUS_LABELS[status],     # text for banners and badges
        "label": class_label(status),              # model classes: 0 = On Track, 1 = At Risk
        "risk_probability": round(probability, 4),
        "threshold": RISK_THRESHOLD,
        "stage": row["_stage"],
        "stage_name": STAGE_NAMES[row["_stage"]],
        "pending_assessments": row["_pending"],
        "explanation_method": explanation_method,  # "shap" | "feature_importance" | "unavailable"
        "explanation_note": notes.get(explanation_method),
        "top_contributing_factors": factors,
        "recommendations": [a["message"] for a in actions],
        "action_items": actions,
        "total_percentage": row["_total"],
        "features_used": {f: row.get(f) for f in FEATURES},
    }


# ---------------------------------------------------------------- prediction history
# The history records changes: a result identical to the latest stored one for the same student + course is not
# stored again, so opening or re-running a prediction never piles up copies (and a teacher's feedback keeps
# pointing at one record).
def latest_predictions(db: Session, student_ids: list[int]) -> dict[tuple[int, int | None], Prediction]:
    """The newest stored prediction of every (student, course) of these students."""
    if not student_ids:
        return {}
    stmt = (
        select(Prediction)
        .where(Prediction.student_id.in_(student_ids))
        .order_by(Prediction.created_at, Prediction.id)
    )
    return {(p.student_id, p.course_id): p for p in db.scalars(stmt)}  # later rows overwrite earlier ones


def same_prediction(stored: Prediction | None, result: dict) -> bool:
    return stored is not None and (
        stored.model_key, stored.risk_status, stored.stage, stored.risk_probability, stored.contributing_factors
    ) == (
        result["model"], result["status"], result["stage"], result["risk_probability"],
        result["top_contributing_factors"],
    )


def matching_prediction(db: Session, student_id: int, course_id: int | None, result: dict) -> Prediction | None:
    """The stored record of exactly this result, if it is still the newest one. Reads only."""
    latest = db.scalar(
        select(Prediction)
        .where(Prediction.student_id == student_id, Prediction.course_id == course_id)
        .order_by(Prediction.created_at.desc(), Prediction.id.desc())
        .limit(1)
    )
    return latest if same_prediction(latest, result) else None


def new_prediction(student_id: int, course_id: int | None, result: dict) -> Prediction:
    return Prediction(
        student_id=student_id,
        course_id=course_id,
        risk_status=result["status"],
        risk_probability=result["risk_probability"],
        stage=result["stage"],
        model_key=result["model"],
        contributing_factors=result["top_contributing_factors"],
    )


def save_prediction(db: Session, student_id: int, course_id: int | None, result: dict) -> Prediction:
    """Store the result, or hand back the existing record when nothing has changed since it was stored."""
    existing = matching_prediction(db, student_id, course_id, result)
    if existing is not None:
        return existing
    prediction = new_prediction(student_id, course_id, result)
    db.add(prediction)
    return prediction
