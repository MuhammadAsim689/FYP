"""Teacher notification history.

Alerts are written by a teacher's `POST /api/predict/batch` when PERSIST_ALERTS is on; these endpoints read the
history and flip the read / unread state. A teacher only ever sees their own alerts.
"""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from .. import access, model_service, risk
from ..database import get_db
from ..ml import STATUS_LABELS, registry, status_for
from ..models import Alert, Course, StudentProfile, User
from ..schemas import AlertState
from ..security import require_roles

router = APIRouter(prefix="/api/alerts", tags=["alerts"])

teacher_only = require_roles("teacher")


def _alert_dict(a: Alert) -> dict:
    return {"alertId": a.alert_id, "message": a.message, "isRead": a.is_read, "createdAt": a.created_at.isoformat()}


def _unread_count(db: Session, user: User) -> int:
    return db.scalar(select(func.count()).select_from(Alert).where(Alert.user_id == user.id, Alert.is_read.is_(False)))


@router.get("/current")
def current_alerts(user: User = Depends(require_roles("teacher", "student")), db: Session = Depends(get_db)):
    """What needs attention right now, computed live by the active model so it always matches the latest marks.

    * teacher: every At Risk student in the teacher's own courses (one alert per student + course)
    * student: only the student's own At Risk courses
    Nothing is stored; the persistent notification history below is a separate (opt-in) feature.
    """
    if not registry.ready:
        raise HTTPException(503, "The prediction model is not loaded.")
    model = model_service.active_model(db)

    if user.role == "teacher":
        triples = risk.collect_rows(db, None, access.teacher_course_ids(db, user.id))
    else:
        triples = risk.collect_rows(db, [user.id], None)
    probs = model.probabilities([row for _, _, row in triples])
    flagged = [t for t, p in zip(triples, probs) if status_for(p) == "At Risk"]
    scored = model.explain_many([row for _, _, row in flagged])  # explanations only for the students who need them

    sids = {sid for sid, _, _ in flagged}
    cids = {cid for _, cid, _ in flagged}
    names = {u.id: u.name for u in db.scalars(select(User).where(User.id.in_(sids)))} if sids else {}
    codes = {p.user_id: p.student_code for p in
             db.scalars(select(StudentProfile).where(StudentProfile.user_id.in_(sids)))} if sids else {}
    courses = {c.id: c for c in db.scalars(select(Course).where(Course.id.in_(cids)))} if cids else {}
    teachers = {u.id: u.name for u in db.scalars(
        select(User).where(User.id.in_({c.teacher_id for c in courses.values() if c.teacher_id})))} if courses else {}

    alerts = []
    for (sid, cid, row), (prob, factors, method) in zip(flagged, scored):
        result = risk.make_result(row, prob, factors, method, model.key)
        course = courses[cid]
        label = STATUS_LABELS["At Risk"]
        alerts.append({
            "studentId": sid,
            "studentName": names.get(sid),
            "studentCode": codes.get(sid),
            "courseId": cid,
            "course": course.name,
            "courseCode": course.code,
            "teacher": teachers.get(course.teacher_id),
            "risk_probability": result["risk_probability"],
            "status_label": label,
            "stage": result["stage"],
            "stage_name": result["stage_name"],
            "message": (f"{names.get(sid)} is At Risk in {course.name} \u2014 Early Intervention Recommended."
                        if user.role == "teacher"
                        else f"You are At Risk in {course.name} \u2014 Early Intervention Recommended."),
            "recommendations": result["recommendations"],
        })
    alerts.sort(key=lambda a: -a["risk_probability"])
    return {"role": user.role, "count": len(alerts), "model": model.key, "model_label": model.label, "alerts": alerts}


@router.get("")
def alert_history(unreadOnly: bool = False, limit: int = 50, user: User = Depends(teacher_only),
                  db: Session = Depends(get_db)):
    """Newest first. `unread` is always the total number of unread alerts, regardless of the filter."""
    stmt = select(Alert).where(Alert.user_id == user.id)
    if unreadOnly:
        stmt = stmt.where(Alert.is_read.is_(False))
    rows = db.scalars(stmt.order_by(Alert.created_at.desc(), Alert.alert_id.desc()).limit(max(1, min(limit, 200))))
    return {"unread": _unread_count(db, user), "alerts": [_alert_dict(a) for a in rows]}


@router.patch("/{alert_id}")
def set_alert_state(alert_id: int, body: AlertState, user: User = Depends(teacher_only), db: Session = Depends(get_db)):
    """Mark one alert read or unread."""
    alert = db.scalar(select(Alert).where(Alert.alert_id == alert_id, Alert.user_id == user.id))
    if alert is None:
        raise HTTPException(404, "Alert not found.")
    alert.is_read = body.isRead
    db.commit()
    return {**_alert_dict(alert), "unread": _unread_count(db, user)}


@router.post("/read-all")
def mark_all_read(user: User = Depends(teacher_only), db: Session = Depends(get_db)):
    db.execute(update(Alert).where(Alert.user_id == user.id, Alert.is_read.is_(False)).values(is_read=True))
    db.commit()
    return {"unread": 0}
