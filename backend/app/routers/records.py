"""Attendance and marks (assessments). Both are per student per course."""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import access, serializers
from ..database import get_db
from ..models import Assessment, Attendance, Course, Enrollment, User
from ..schemas import AttendanceCreate, AttendanceUpdate, BulkMarksBody, MarksCreate, MarksUpdate
from ..security import get_current_user, require_roles

router = APIRouter(prefix="/api", tags=["records"])

teacher_only = require_roles("teacher")         # attendance and marks: only the teacher of the course writes; admin is read-only


def _authorize_write(db: Session, user: User, student_id: int, course_id: int) -> None:
    """Admin may write anywhere. A teacher may write only for their own course and
    only for a student actually enrolled in it - otherwise 403."""
    course = db.get(Course, course_id)
    if course is None:
        raise HTTPException(404, "Course not found.")
    access.ensure_course_manager(user, course)
    if not access.is_enrolled(db, student_id, course_id):
        if user.role == "teacher":
            raise HTTPException(403, "This student is not enrolled in your course.")
        raise HTTPException(400, "This student is not enrolled in that course. Add the enrollment first.")


def _scoped_list(db: Session, user: User, model, studentId: int | None, courseId: int | None):
    if studentId is not None:
        access.ensure_can_view_student(db, user, studentId)
    if courseId is not None and user.role == "teacher":
        course = db.get(Course, courseId)
        if course is None or course.teacher_id != user.id:
            raise HTTPException(403, "This course is not assigned to you.")

    stmt = access.scope_records(db, user, select(model), model).order_by(model.id)
    if studentId is not None:
        stmt = stmt.where(model.student_id == studentId)
    if courseId is not None:
        stmt = stmt.where(model.course_id == courseId)
    return list(db.scalars(stmt))


def _load_for_write(db: Session, user: User, model, record_id: int, label: str):
    record = db.get(model, record_id)
    if record is None:
        raise HTTPException(404, f"{label} record not found.")
    _authorize_write(db, user, record.student_id, record.course_id)
    return record


# ===================== Attendance =====================
@router.get("/attendance")
def list_attendance(
    studentId: int | None = None,
    courseId: int | None = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return [serializers.attendance_dict(db, r) for r in _scoped_list(db, user, Attendance, studentId, courseId)]


@router.post("/attendance", status_code=201)
def create_attendance(body: AttendanceCreate, user: User = Depends(teacher_only), db: Session = Depends(get_db)):
    _authorize_write(db, user, body.studentId, body.courseId)
    if db.scalar(select(Attendance.id).where(Attendance.student_id == body.studentId, Attendance.course_id == body.courseId)):
        raise HTTPException(409, "Attendance already exists for this student and course. Edit the existing record.")
    record = Attendance(student_id=body.studentId, course_id=body.courseId,
                        total_classes=body.totalClasses, attended_classes=body.attendedClasses)
    db.add(record)
    db.commit()
    return serializers.attendance_dict(db, record)


@router.put("/attendance/{record_id}")
def update_attendance(record_id: int, body: AttendanceUpdate, user: User = Depends(teacher_only), db: Session = Depends(get_db)):
    record = _load_for_write(db, user, Attendance, record_id, "Attendance")
    total = body.totalClasses if body.totalClasses is not None else record.total_classes
    attended = body.attendedClasses if body.attendedClasses is not None else record.attended_classes
    if attended > total:
        raise HTTPException(422, "attendedClasses cannot exceed totalClasses.")
    record.total_classes, record.attended_classes = total, attended
    db.commit()
    return serializers.attendance_dict(db, record)


@router.delete("/attendance/{record_id}")
def delete_attendance(record_id: int, user: User = Depends(get_current_user)):
    raise HTTPException(403, "Attendance records cannot be deleted. Edit the attendance instead.")


# ===================== Marks =====================
MARK_COLUMNS = {
    "midtermMarks": "midterm_marks",
    "labAssignmentAvg": "lab_assignment_avg",
    "labMidAvg": "lab_mid_avg",
}


# api list field -> (api average field, average column, list column)
LISTED_ASSESSMENTS = {
    "quizMarks": ("quizAvg", "quiz_avg", "quiz_marks"),
    "assignmentMarks": ("assignmentAvg", "assignment_avg", "assignment_marks"),
}


def _apply_marks(record: Assessment, body) -> None:
    """Copy the submitted marks onto the record. For quizzes and assignments the individual marks are stored and
    the average is calculated here (never trusted from the client); an empty list means "not conducted yet" (NULL)."""
    given = body.model_fields_set
    for list_field, (avg_field, avg_column, list_column) in LISTED_ASSESSMENTS.items():
        if list_field in given:
            marks = getattr(body, list_field) or []
            setattr(record, list_column, marks or None)
            setattr(record, avg_column, round(sum(marks) / len(marks), 2) if marks else None)
        elif avg_field in given:  # a ready-made average replaces whatever list was stored
            setattr(record, list_column, None)
            setattr(record, avg_column, getattr(body, avg_field))
    for api_name, column in MARK_COLUMNS.items():
        if api_name in given:
            setattr(record, column, getattr(body, api_name))


@router.get("/marks")
def list_marks(
    studentId: int | None = None,
    courseId: int | None = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return [serializers.marks_dict(db, r) for r in _scoped_list(db, user, Assessment, studentId, courseId)]


@router.post("/marks", status_code=201)
def create_marks(body: MarksCreate, user: User = Depends(teacher_only), db: Session = Depends(get_db)):
    _authorize_write(db, user, body.studentId, body.courseId)
    if db.scalar(select(Assessment.id).where(Assessment.student_id == body.studentId, Assessment.course_id == body.courseId)):
        raise HTTPException(409, "Marks already exist for this student and course. Edit the existing record.")
    record = Assessment(student_id=body.studentId, course_id=body.courseId)
    _apply_marks(record, body)
    db.add(record)
    db.commit()
    return serializers.marks_dict(db, record)


BULK_LISTED = {"quiz": ("quiz_avg", "quiz_marks"), "assignment": ("assignment_avg", "assignment_marks")}
BULK_SINGLE = {"midterm": "midterm_marks", "labAssignment": "lab_assignment_avg", "labMid": "lab_mid_avg"}


@router.post("/marks/bulk")
def bulk_marks(body: BulkMarksBody, user: User = Depends(teacher_only), db: Session = Depends(get_db)):
    """Blank entries are skipped, never stored as 0. Quiz / assignment N replaces mark N, or appends when it is next in line."""
    course = db.get(Course, body.courseId)
    if course is None:
        raise HTTPException(404, "Course not found.")
    access.ensure_course_manager(user, course)
    if body.assessment in ("labAssignment", "labMid") and not course.has_lab:
        raise HTTPException(422, "This course has no lab.")

    given = [e for e in body.entries if e.mark is not None]
    enrolled = set(db.scalars(select(Enrollment.student_id).where(Enrollment.course_id == course.id)))
    if any(e.studentId not in enrolled for e in body.entries):
        raise HTTPException(403, "Some students are not enrolled in your course.")

    records = {
        a.student_id: a
        for a in db.scalars(select(Assessment).where(Assessment.course_id == course.id, Assessment.student_id.in_([e.studentId for e in given])))
    }

    changes = []
    for e in given:
        record = records.get(e.studentId)
        if body.assessment in BULK_LISTED:
            avg_col, list_col = BULK_LISTED[body.assessment]
            marks = list(getattr(record, list_col) or []) if record else []
            if record and not marks and getattr(record, avg_col) is not None:
                marks = [getattr(record, avg_col)]  # older records hold only an average
            if body.number > len(marks) + 1:
                name = db.get(User, e.studentId).name
                label = body.assessment.capitalize()
                raise HTTPException(422, f"{name} has {len(marks)} {body.assessment}(s) so far: enter {label} {len(marks) + 1} before {label} {body.number}.")
            if body.number <= len(marks):
                marks[body.number - 1] = e.mark
            else:
                marks.append(e.mark)
            changes.append((e.studentId, avg_col, list_col, marks))
        else:
            changes.append((e.studentId, BULK_SINGLE[body.assessment], None, e.mark))

    for student_id, column, list_col, value in changes:
        record = records.get(student_id)
        if record is None:
            record = records[student_id] = Assessment(student_id=student_id, course_id=course.id)
            db.add(record)
        if list_col:
            setattr(record, list_col, value)
            setattr(record, column, round(sum(value) / len(value), 2))
        else:
            setattr(record, column, value)
    db.commit()
    return {"saved": len(changes), "skipped": len(body.entries) - len(changes)}


@router.put("/marks/{record_id}")
def update_marks(record_id: int, body: MarksUpdate, user: User = Depends(teacher_only), db: Session = Depends(get_db)):
    record = _load_for_write(db, user, Assessment, record_id, "Marks")
    _apply_marks(record, body)
    db.commit()
    return serializers.marks_dict(db, record)


@router.delete("/marks/{record_id}")
def delete_marks(record_id: int, user: User = Depends(get_current_user)):
    raise HTTPException(403, "Marks records cannot be deleted. Edit the marks instead.")
