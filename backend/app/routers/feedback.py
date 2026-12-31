"""Prediction feedback: teachers judge stored predictions, admins review the collected judgements.

This is model *monitoring* data. Nothing here retrains or changes a model; "feedback by model" shows how often
teachers agreed with each model's predictions, which is not the same thing as accuracy on a labelled test set.
"""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .. import access, model_service, risk
from ..database import get_db
from ..ml import MODEL_LABELS, registry
from ..models import Course, Prediction, PredictionFeedback, StudentProfile, User
from ..schemas import FeedbackCreate
from ..security import get_current_user, require_roles

router = APIRouter(prefix="/api/feedback", tags=["feedback"])

teacher_only = require_roles("teacher")
admin_only = require_roles("admin")

OUTCOME_OF_STATUS = {"At Risk": "at_risk", "On Track": "on_track"}


def _feedback_dict(db: Session, fb: PredictionFeedback) -> dict:
    prediction = db.get(Prediction, fb.prediction_id)
    student, teacher = db.get(User, fb.student_id), db.get(User, fb.teacher_id)
    profile = db.get(StudentProfile, fb.student_id)
    course = db.get(Course, fb.course_id) if fb.course_id else None
    return {
        "id": fb.id,
        "predictionId": fb.prediction_id,
        "studentId": fb.student_id,
        "studentName": student.name if student else "—",
        "studentCode": profile.student_code if profile else None,
        "courseId": fb.course_id,
        "course": course.name if course else None,
        "teacherId": fb.teacher_id,
        "teacher": teacher.name if teacher else "—",
        "model": fb.model_key,
        "modelLabel": MODEL_LABELS.get(fb.model_key or ""),
        "predictedStatus": prediction.risk_status if prediction else None,
        "predictedProbability": prediction.risk_probability if prediction else None,
        "stage": prediction.stage if prediction else None,
        "verdict": fb.verdict,
        "observedOutcome": fb.observed_outcome,
        "comment": fb.comment,
        "createdAt": fb.created_at.isoformat(),
    }


@router.post("", status_code=201)
def submit_feedback(body: FeedbackCreate, user: User = Depends(teacher_only), db: Session = Depends(get_db)):
    """Record (or update) this teacher's verdict on a prediction. Scope rules are the same as for predictions:
    only students enrolled in the teacher's own courses, otherwise HTTP 403."""
    access.ensure_can_view_student(db, user, body.studentId)
    access.ensure_course_for_student(db, user, body.studentId, body.courseId)

    if body.predictionId is not None:
        prediction = db.get(Prediction, body.predictionId)
        if prediction is None or (prediction.student_id, prediction.course_id) != (body.studentId, body.courseId):
            raise HTTPException(400, "That prediction does not belong to this student and course.")
    else:
        # No id supplied: the teacher is judging what the model says now. This is the moment it is stored
        # (viewing it wrote nothing); an identical stored record is reused.
        if not registry.ready:
            raise HTTPException(503, "The prediction model is not loaded.")
        model = model_service.active_model(db)
        result = risk.predict_course(db, model, body.studentId, body.courseId)
        prediction = risk.save_prediction(db, body.studentId, body.courseId, result)
        db.flush()

    predicted_outcome = OUTCOME_OF_STATUS.get(prediction.risk_status)
    if body.observedOutcome and body.verdict != "other":
        agrees = body.observedOutcome == predicted_outcome
        if (body.verdict == "correct") != agrees:
            raise HTTPException(
                422, "The observed outcome contradicts the verdict: the prediction was "
                     f"'{prediction.risk_status}', so '{body.verdict}' does not match '{body.observedOutcome}'."
            )

    existing = db.scalar(
        select(PredictionFeedback).where(
            PredictionFeedback.prediction_id == prediction.id, PredictionFeedback.teacher_id == user.id
        )
    )
    fb = existing or PredictionFeedback(
        prediction_id=prediction.id, teacher_id=user.id, student_id=body.studentId, course_id=body.courseId,
        model_key=prediction.model_key,
    )
    fb.verdict = body.verdict
    fb.observed_outcome = body.observedOutcome
    fb.comment = (body.comment or "").strip() or None
    if existing is None:
        db.add(fb)
    db.commit()
    return {**_feedback_dict(db, fb), "updated": existing is not None}


@router.get("")
def list_feedback(
    studentId: int | None = None,
    courseId: int | None = None,
    model: str | None = None,
    verdict: str | None = None,
    limit: int = 100,
    user: User = Depends(require_roles("admin", "teacher")),
    db: Session = Depends(get_db),
):
    """Admin: everything. Teacher: only their own feedback."""
    stmt = select(PredictionFeedback)
    if user.role == "teacher":
        stmt = stmt.where(PredictionFeedback.teacher_id == user.id)
    for column, value in ((PredictionFeedback.student_id, studentId), (PredictionFeedback.course_id, courseId),
                          (PredictionFeedback.model_key, model), (PredictionFeedback.verdict, verdict)):
        if value is not None:
            stmt = stmt.where(column == value)
    rows = db.scalars(
        stmt.order_by(PredictionFeedback.created_at.desc(), PredictionFeedback.id.desc()).limit(max(1, min(limit, 500)))
    )
    return [_feedback_dict(db, fb) for fb in rows]


@router.get("/summary")
def feedback_summary(_: User = Depends(admin_only), db: Session = Depends(get_db)):
    verdicts = ("correct", "incorrect", "other")
    counts = {v: n for v, n in db.execute(
        select(PredictionFeedback.verdict, func.count()).group_by(PredictionFeedback.verdict))}

    by_model = {}
    for model_key, verdict, n in db.execute(
        select(PredictionFeedback.model_key, PredictionFeedback.verdict, func.count())
        .group_by(PredictionFeedback.model_key, PredictionFeedback.verdict)
    ):
        entry = by_model.setdefault(model_key or "unknown", dict.fromkeys(verdicts, 0))
        entry[verdict] = n

    models = []
    for key in list(MODEL_LABELS) + [k for k in by_model if k not in MODEL_LABELS]:
        entry = by_model.get(key, dict.fromkeys(verdicts, 0))
        judged = entry["correct"] + entry["incorrect"]
        models.append({
            "model": key, "label": MODEL_LABELS.get(key, key), **entry, "total": sum(entry.values()),
            # share of "correct" among the correct/incorrect judgements; None until there are any
            "agreementRate": round(entry["correct"] / judged, 4) if judged else None,
        })

    recent = db.scalars(
        select(PredictionFeedback)
        .where(PredictionFeedback.comment.is_not(None))
        .order_by(PredictionFeedback.created_at.desc(), PredictionFeedback.id.desc())
        .limit(10)
    )
    return {
        "total": sum(counts.values()),
        "byVerdict": {v: counts.get(v, 0) for v in verdicts},
        "byModel": models,
        "recentComments": [_feedback_dict(db, fb) for fb in recent],
    }


@router.get("/mine/{prediction_id}")
def my_feedback_for_prediction(prediction_id: int, user: User = Depends(teacher_only), db: Session = Depends(get_db)):
    """The calling teacher's existing feedback on one prediction (null when none), so the form can show it."""
    fb = db.scalar(
        select(PredictionFeedback).where(
            PredictionFeedback.prediction_id == prediction_id, PredictionFeedback.teacher_id == user.id
        )
    )
    return _feedback_dict(db, fb) if fb else None
