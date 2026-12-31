from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import access, config, model_service, risk
from ..database import get_db
from ..ml import FEATURES, LABELS, MODEL_LABELS, STATUS_LABELS, registry, status_for
from ..models import Alert, Course, Prediction, StudentProfile, User
from ..schemas import BatchPredictBody, PredictBody
from ..security import get_current_user, require_roles

router = APIRouter(prefix="/api", tags=["prediction"])


def _overrides(body: PredictBody) -> dict:
    """Feature values the caller typed in (everything else comes from the database)."""
    return {f: getattr(body, f) for f in FEATURES if f in body.model_fields_set and getattr(body, f) is not None}


def _resolve_student(db: Session, user: User, student_id: int | None) -> int | None:
    if user.role == "student":
        own = access.own_student_id(db, user)
        if own is None:
            raise HTTPException(404, "No student is linked to this account yet.")
        if student_id is not None and student_id != own:
            raise HTTPException(403, access.FORBIDDEN)
        return own
    if student_id is not None:
        access.ensure_can_view_student(db, user, student_id)  # teachers: enrolled students only
    return student_id


def _history_record(db: Session, user: User, student_id: int, course_id: int, result: dict, save: bool):
    """The history record that belongs to this result. Only `save` writes; otherwise a teacher is told about an
    already stored identical record (so earlier feedback can be shown)."""
    if save:
        record = risk.save_prediction(db, student_id, course_id, result)
        db.commit()
        return record
    return risk.matching_prediction(db, student_id, course_id, result) if user.role == "teacher" else None


@router.post("/predict")
def predict(body: PredictBody, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Run the XGBoost model.

    * studentId + courseId  -> that student in that course (database values, overridable)
    * studentId only        -> worst course across the courses the caller may see
    * neither (staff only)  -> a what-if on exactly the values supplied

    The result carries the evaluation stage (1 pre-semester, 2 mid-quarter, 3 post-midterm). Assessments that
    have not happened yet are withheld from the model, never passed as 0 or estimated (see risk.finalize).
    """
    if not registry.ready:
        raise HTTPException(503, "The prediction model is not loaded.")
    model = model_service.active_model(db)  # chosen by the admin, stored in the database
    if body.save and user.role not in ("admin", "teacher"):
        raise HTTPException(403, "Only teachers and admins can save predictions.")

    student_id = _resolve_student(db, user, body.studentId)
    overrides = _overrides(body)

    # ----- what-if -----
    if student_id is None:
        if body.courseId is not None:
            raise HTTPException(422, "courseId requires studentId.")
        if not overrides:
            raise HTTPException(422, "Provide a studentId or at least one feature value.")
        row = risk.finalize(dict(overrides))
        prob, factors, method = model.explain(row)
        return {**risk.make_result(row, prob, factors, method, model.key), "scope": "what_if", "student_id": None,
                "course_id": None, "course": None, "saved": False}

    # ----- one course -----
    if body.courseId is not None:
        course = access.ensure_course_for_student(db, user, student_id, body.courseId)
        result = risk.predict_course(db, model, student_id, course.id, overrides)
        record = _history_record(db, user, student_id, course.id, result, body.save)
        return {**result, "scope": "course", "student_id": student_id, "course_id": course.id,
                "course": course.name, "saved": body.save, "prediction_id": record.id if record else None}

    # ----- overall (worst course in the caller's scope) -----
    course_ids = access.teacher_course_ids(db, user.id) if user.role == "teacher" else None
    triples = risk.collect_rows(db, [student_id], course_ids)
    if not triples:
        return {"model": model.key, "model_label": model.label, "status": None, "status_label": None, "label": None, "risk_probability": None,
                "threshold": config.RISK_THRESHOLD, "stage": None, "stage_name": None, "pending_assessments": [],
                "explanation_method": None, "explanation_note": None, "top_contributing_factors": [],
                "recommendations": [], "action_items": [], "total_percentage": None, "features_used": None,
                "scope": "overall", "student_id": student_id, "course_id": None, "course": None, "courses": [],
                "saved": False,
                "message": "This student is not enrolled in a course with enough data to predict from yet."}

    probs = model.probabilities([row for _, _, row in triples])
    worst = max(range(len(triples)), key=lambda i: probs[i])
    _, worst_course_id, worst_row = triples[worst]
    prob, factors, method = model.explain(worst_row)
    result = risk.make_result(worst_row, prob, factors, method, model.key)
    record = _history_record(db, user, student_id, worst_course_id, result, body.save)

    breakdown = sorted(
        (
            {"courseId": cid, "course": row["course_name"], "status": risk.status_for(p),
             "stage": row["_stage"], "risk_probability": round(p, 4)}
            for (_, cid, row), p in zip(triples, probs)
        ),
        key=lambda c: -c["risk_probability"],
    )
    return {**result, "scope": "overall", "student_id": student_id, "course_id": worst_course_id,
            "course": worst_row["course_name"], "courses": breakdown, "saved": body.save,
            "prediction_id": record.id if record else None}


def _alert_messages(db: Session, at_risk: list[tuple[int, str]]) -> list[dict]:
    """in-memory alerts for At Risk results: [{studentId, course, message}]."""
    ids = {sid for sid, _ in at_risk}
    names = {u.id: u.name for u in db.scalars(select(User).where(User.id.in_(ids)))} if ids else {}
    codes = {p.user_id: p.student_code for p in
             db.scalars(select(StudentProfile).where(StudentProfile.user_id.in_(ids)))} if ids else {}
    out = []
    for sid, course in at_risk:
        who = names.get(sid, f"Student {sid}") + (f" ({codes[sid]})" if codes.get(sid) else "")
        out.append({"studentId": sid, "course": course,
                    "message": f"{who} - {course}: {STATUS_LABELS['At Risk']}."})
    return out


def _persist_alerts(db: Session, teacher: User, alerts: list[dict]) -> int:
    """Store alerts in the notification history (skips ones the teacher has not read yet)."""
    unread = set(db.scalars(select(Alert.message).where(Alert.user_id == teacher.id, Alert.is_read.is_(False))))
    fresh = [a["message"] for a in alerts if a["message"] not in unread]
    db.add_all([Alert(user_id=teacher.id, message=m) for m in dict.fromkeys(fresh)])
    return len(set(fresh))


# History the student cannot change in the simulator but the model still weighs. Shown next to the comparison so a
# result that stays high after "perfect" marks is not mistaken for a bug.
FIXED_FACTORS = ("previous_cgpa", "previous_backlogs")


def _fixed_factors(model, row: dict) -> list[dict]:
    """The fixed factors that are still pushing this scenario towards risk.

    Uses the model's own per-student explanation (SHAP). If only the static feature importance is available,
    falls back to plain rules on the recorded values, so the note never claims more than the model told us."""
    _, factors, method = model.explain(row, top_n=len(FEATURES))
    if method == "shap":
        pushing = {f["feature"] for f in factors if f["direction"] == "increases_risk"}
    else:
        pushing = {f for f in FIXED_FACTORS
                   if row.get(f) is not None and (row[f] > 0 if f == "previous_backlogs" else row[f] < 2.5)}
    return [{"feature": f, "label": LABELS[f], "value": row.get(f)} for f in FIXED_FACTORS if f in pushing]


@router.post("/what-if")
def what_if(body: PredictBody, user: User = Depends(require_roles("student")), db: Session = Depends(get_db)):
    """A student's own what-if simulation for one of their courses: "what if my attendance / quizzes / habits were
    different?". Nothing is saved. Returns the current prediction, the prediction with ALL the changes applied, and
    the effect of each change on its own (so the student can see which change matters most)."""
    if not registry.ready:
        raise HTTPException(503, "The prediction model is not loaded.")
    if body.courseId is None:
        raise HTTPException(422, "courseId is required: pick the subject to simulate.")
    student_id = _resolve_student(db, user, None)
    course = access.ensure_course_for_student(db, user, student_id, body.courseId)
    changes = _overrides(body)
    if not changes:
        raise HTTPException(422, "Change at least one value to run a simulation.")

    model = model_service.active_model(db)
    base = risk.single_row(db, student_id, course.id)
    rows = [risk.finalize({**base})] + [risk.finalize({**base, **changes})] + [
        risk.finalize({**base, feature: value}) for feature, value in changes.items()
    ]
    probs = model.probabilities(rows)

    def snapshot(row, p):
        status = status_for(p)
        return {"risk_probability": round(p, 4), "status": status, "status_label": STATUS_LABELS[status],
                "stage": row["_stage"], "stage_name": risk.STAGE_NAMES[row["_stage"]]}

    effects = [
        {"feature": feature, "label": LABELS[feature], "from": base.get(feature), "to": value,
         "risk_probability": round(p, 4), "delta": round(p - probs[0], 4), "stage": row["_stage"]}
        for (feature, value), row, p in zip(changes.items(), rows[2:], probs[2:])
    ]
    effects.sort(key=lambda e: abs(e["delta"]), reverse=True)
    return {
        "model": model.key, "model_label": model.label,
        "course_id": course.id, "course": course.name,
        "baseline": snapshot(rows[0], probs[0]),
        "scenario": snapshot(rows[1], probs[1]),
        "delta": round(probs[1] - probs[0], 4),
        "effects": effects,
        "threshold": config.RISK_THRESHOLD,
        "fixed_factors": _fixed_factors(model, rows[1]),
    }


def _score_batch(db: Session, user: User, model, student_ids: list[int] | None, course_ids: list[int] | None,
                 save: bool) -> dict:
    """Score every (student, course) in the given scope with one model call. Same stage logic as /api/predict."""
    triples = risk.collect_rows(db, student_ids, course_ids)
    scored = model.explain_many([row for _, _, row in triples])

    ids = {sid for sid, _, _ in triples}
    names = {u.id: u.name for u in db.scalars(select(User).where(User.id.in_(ids)))} if ids else {}
    profiles = {p.user_id: p for p in
                db.scalars(select(StudentProfile).where(StudentProfile.user_id.in_(ids)))} if ids else {}

    cids = {cid for _, cid, _ in triples}
    course_semesters = {
        course_id: semester
        for course_id, semester in db.execute(select(Course.id, Course.semester).where(Course.id.in_(cids)))
    } if cids else {}

    latest = risk.latest_predictions(db, list(ids)) if save else {}
    results, records = [], []
    for (sid, cid, row), (prob, factors, method) in zip(triples, scored):
        result = risk.make_result(row, prob, factors, method, model.key)
        profile = profiles.get(sid)
        if save and not risk.same_prediction(latest.get((sid, cid)), result):
            records.append(risk.new_prediction(sid, cid, result))
        results.append({
            "studentId": sid, "studentName": names.get(sid, f"Student {sid}"),
            "studentCode": profile.student_code if profile else None,
            "semester": profile.semester if profile else None,
            "courseId": cid, "course": row["course_name"], "courseSemester": course_semesters.get(cid),
            "status": result["status"], "status_label": result["status_label"],
            "risk_probability": result["risk_probability"], "stage": result["stage"],
            "explanation_method": result["explanation_method"],
        })
    db.add_all(records)  # one bulk insert of the results that changed (none unless `save`)

    alerts = _alert_messages(db, [(r["studentId"], r["course"]) for r in results if r["status"] == "At Risk"])
    alerts_saved = _persist_alerts(db, user, alerts) if save and user.role == "teacher" and config.PERSIST_ALERTS else 0
    db.commit()

    return {
        "model": model.key,
        "model_label": model.label,
        "predicted": len(results),
        "students": len(ids),
        "at_risk": sum(r["status"] == "At Risk" for r in results),
        "on_track": sum(r["status"] == "On Track" for r in results),
        "by_stage": {str(s): sum(r["stage"] == s for r in results) for s in (1, 2, 3)},
        "alerts": alerts,
        "alerts_saved": alerts_saved,
        "saved": save,
        "recorded": len(records),   # new history records; unchanged results are not stored again
        "results": results,
        "threshold": config.RISK_THRESHOLD,
    }


@router.post("/predict/batch")
def predict_many(body: BatchPredictBody, user: User = Depends(require_roles("admin", "teacher")),
                 db: Session = Depends(get_db)):
    """Predict for many students at once, optionally for one semester and / or one course.

    A teacher is limited to their own courses (and so to their enrolled students); an admin may score everyone.
    A teacher's run is stored (their feedback attaches to stored predictions); an admin's run is only displayed.

    Also returns the in-memory alerts for At Risk results; with PERSIST_ALERTS on, a teacher's
    alerts are additionally stored in the `alerts` table."""
    if not registry.ready:
        raise HTTPException(503, "The prediction model is not loaded.")
    model = model_service.active_model(db)

    course_ids = access.teacher_course_ids(db, user.id) if user.role == "teacher" else None
    if body.semester is not None:  # the semester the course belongs to
        stmt = select(Course.id).where(Course.semester == body.semester)
        if course_ids is not None:
            stmt = stmt.where(Course.id.in_(course_ids))
        course_ids = list(db.scalars(stmt))
    if body.courseId is not None:
        course = db.get(Course, body.courseId)
        if course is None:
            raise HTTPException(404, "Course not found.")
        access.ensure_course_manager(user, course)  # teachers: only their own course
        course_ids = [course.id] if course_ids is None or course.id in course_ids else []

    return _score_batch(db, user, model, None, course_ids, save=user.role == "teacher")


@router.get("/predictions")
def prediction_history(
    studentId: int | None = None,
    courseId: int | None = None,
    limit: int = 50,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if studentId is not None:
        access.ensure_can_view_student(db, user, studentId)
    stmt = access.scope_records(db, user, select(Prediction), Prediction).order_by(Prediction.created_at.desc())
    if studentId is not None:
        stmt = stmt.where(Prediction.student_id == studentId)
    if courseId is not None:
        stmt = stmt.where(Prediction.course_id == courseId)
    rows = db.scalars(stmt.limit(max(1, min(limit, 200)))).all()

    out = []
    for p in rows:
        student, course = db.get(User, p.student_id), (db.get(Course, p.course_id) if p.course_id else None)
        out.append({
            "id": p.id, "studentId": p.student_id, "studentName": student.name if student else "—",
            "courseId": p.course_id, "course": course.name if course else None,
            "status": p.risk_status, "status_label": STATUS_LABELS.get(p.risk_status, p.risk_status),
            "stage": p.stage, "model": p.model_key, "modelLabel": MODEL_LABELS.get(p.model_key or ""),
            "risk_probability": p.risk_probability,
            "top_contributing_factors": p.contributing_factors, "createdAt": p.created_at.isoformat(),
        })
    return out
