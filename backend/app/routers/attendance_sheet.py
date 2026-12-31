"""Per-class attendance checklist and spreadsheet import. Each meeting is logged by date in `attendance_sessions`
and rolled into the running totals in `attendance`, so re-submitting a date corrects it instead of double counting."""

import datetime as dt
import io
import re

from fastapi import APIRouter, Depends, File, Form, HTTPException, Response, UploadFile
from openpyxl import Workbook
from openpyxl.worksheet.datavalidation import DataValidation
from sqlalchemy import Integer, func, select
from sqlalchemy.orm import Session

from .. import access, spreadsheet
from ..database import get_db
from ..models import Attendance, AttendanceSession, Course, Enrollment, StudentProfile, User
from ..schemas import AttendanceSessionBody
from ..security import require_roles

router = APIRouter(prefix="/api/attendance", tags=["attendance"])

teacher_only = require_roles("teacher")

MAX_SHEET_ROWS = 1000

ID_HEADERS = {"studentid", "studentcode", "id", "rollno", "rollnumber", "regno", "registrationno"}
EMAIL_HEADERS = {"email", "emailaddress"}
STATUS_HEADERS = {"status", "present", "attendance", "attendancestatus"}
PRESENT_VALUES = {"present", "p", "yes", "y", "1", "true", "x", "✓", "✔"}
ABSENT_VALUES = {"absent", "a", "no", "n", "0", "false"}


def _course_for_write(db: Session, user: User, course_id: int) -> Course:
    course = db.get(Course, course_id)
    if course is None:
        raise HTTPException(404, "Course not found.")
    access.ensure_course_manager(user, course)
    return course


def _roster(db: Session, course_id: int) -> list[dict]:
    rows = db.execute(
        select(User.id, User.name, User.email, StudentProfile.student_code)
        .join(Enrollment, Enrollment.student_id == User.id)
        .outerjoin(StudentProfile, StudentProfile.user_id == User.id)
        .where(Enrollment.course_id == course_id)
        .order_by(User.name)
    ).all()
    return [{"studentId": r.id, "name": r.name, "email": r.email, "studentCode": r.student_code} for r in rows]


def _check_date(day: dt.date) -> None:
    # One day of slack so a server clock in a different time zone never rejects "today".
    if day > dt.date.today() + dt.timedelta(days=1):
        raise HTTPException(422, "Attendance cannot be recorded for a future date.")


@router.get("/sheet")
def attendance_sheet(courseId: int, date: dt.date | None = None, user: User = Depends(teacher_only), db: Session = Depends(get_db)):
    """`present` is null for a student until that date has been recorded."""
    course = _course_for_write(db, user, courseId)
    day = date or dt.date.today()
    saved = {
        s.student_id: s.present
        for s in db.scalars(
            select(AttendanceSession).where(AttendanceSession.course_id == courseId, AttendanceSession.session_date == day)
        )
    }
    students = [{**s, "present": saved.get(s["studentId"])} for s in _roster(db, courseId)]
    return {
        "course": {"id": course.id, "code": course.code, "name": course.name},
        "date": day.isoformat(),
        "recorded": bool(saved),
        "students": students,
    }


@router.get("/history")
def attendance_history(courseId: int, user: User = Depends(teacher_only), db: Session = Depends(get_db)):
    """The class dates recorded for a course, newest first, with how many students were present."""
    _course_for_write(db, user, courseId)
    rows = db.execute(
        select(AttendanceSession.session_date, func.count(), func.sum(AttendanceSession.present.cast(Integer)))
        .where(AttendanceSession.course_id == courseId)
        .group_by(AttendanceSession.session_date)
        .order_by(AttendanceSession.session_date.desc())
        .limit(60)
    ).all()
    return [{"date": d.isoformat(), "students": n, "present": int(p or 0)} for d, n, p in rows]


@router.post("/session")
def submit_session(body: AttendanceSessionBody, user: User = Depends(teacher_only), db: Session = Depends(get_db)):
    course = _course_for_write(db, user, body.courseId)
    _check_date(body.date)

    enrolled = {s["studentId"] for s in _roster(db, course.id)}
    outsiders = [r.studentId for r in body.records if r.studentId not in enrolled]
    if outsiders:
        raise HTTPException(403 if user.role == "teacher" else 400, "Some students are not enrolled in this course.")

    entries = {r.studentId: r.present for r in body.records}
    logged = {
        s.student_id: s
        for s in db.scalars(
            select(AttendanceSession).where(
                AttendanceSession.course_id == course.id,
                AttendanceSession.session_date == body.date,
                AttendanceSession.student_id.in_(entries),
            )
        )
    }
    totals = {
        a.student_id: a
        for a in db.scalars(select(Attendance).where(Attendance.course_id == course.id, Attendance.student_id.in_(entries)))
    }

    for student_id, present in entries.items():
        record = totals.get(student_id)
        if record is None:
            record = totals[student_id] = Attendance(
                student_id=student_id, course_id=course.id, total_classes=0, attended_classes=0
            )
            db.add(record)
        previous = logged.get(student_id)
        if previous is None:
            db.add(AttendanceSession(student_id=student_id, course_id=course.id, session_date=body.date, present=present))
            record.total_classes += 1
            record.attended_classes += int(present)
        elif previous.present != present:
            previous.present = present
            record.attended_classes += 1 if present else -1
        record.attended_classes = max(0, min(record.attended_classes, record.total_classes))

    db.commit()
    present_count = sum(entries.values())
    return {
        "message": "Attendance saved.",
        "date": body.date.isoformat(),
        "present": present_count,
        "absent": len(entries) - present_count,
    }


@router.post("/sheet/parse")
def parse_sheet(
    courseId: int = Form(...),
    file: UploadFile = File(...),
    user: User = Depends(teacher_only),
    db: Session = Depends(get_db),
):
    """Reads the file and returns what it says; nothing is stored until the teacher submits the checklist."""
    _course_for_write(db, user, courseId)
    data = file.file.read(spreadsheet.MAX_UPLOAD_BYTES + 1)
    if len(data) > spreadsheet.MAX_UPLOAD_BYTES:
        raise HTTPException(413, "The file is larger than 2 MB.")

    rows = [r for r in spreadsheet.read_rows(file.filename, data) if any(r)]
    if not rows:
        raise HTTPException(400, "The file is empty.")
    if len(rows) > MAX_SHEET_ROWS + 1:
        raise HTTPException(400, f"The file has more than {MAX_SHEET_ROWS} students.")

    header = [spreadsheet.normal_header(h) for h in rows[0]]
    id_col = next((i for i, h in enumerate(header) if h in ID_HEADERS), None)
    email_col = next((i for i, h in enumerate(header) if h in EMAIL_HEADERS), None)
    status_col = next((i for i, h in enumerate(header) if h in STATUS_HEADERS), None)
    if (id_col is None and email_col is None) or status_col is None:
        raise HTTPException(
            400, "The first row must have a 'Student ID' (or 'Email') column and a 'Status' column. Download the template to start from."
        )

    roster = _roster(db, courseId)
    by_code = {s["studentCode"].lower(): s["studentId"] for s in roster if s["studentCode"]}
    by_email = {s["email"].lower(): s["studentId"] for s in roster}

    def lookup(key: str) -> int | None:
        return by_code.get(key.lower()) or by_email.get(key.lower()) if key else None

    matched: dict[int, bool] = {}
    problems: list[dict] = []
    for number, row in enumerate(rows[1:], start=2):
        def cell(col):
            return row[col] if col is not None and col < len(row) else ""

        key = cell(id_col)
        student_id = lookup(key)
        if student_id is None and cell(email_col):
            key = cell(email_col)
            student_id = lookup(key)
        if student_id is None:
            problems.append({"row": number, "message": f"'{key or '(blank)'}' is not a student enrolled in this course."})
            continue

        status = cell(status_col).lower()
        if status in PRESENT_VALUES:
            present = True
        elif status in ABSENT_VALUES:
            present = False
        else:
            shown = f"Status '{cell(status_col)}'" if cell(status_col) else "The Status is empty"
            problems.append({"row": number, "message": f"{shown} for {key} - it must be Present or Absent."})
            continue
        if student_id in matched:
            problems.append({"row": number, "message": f"{key} appears more than once; the last row was used."})
        matched[student_id] = present

    names = {s["studentId"]: s["name"] for s in roster}
    return {
        "records": [{"studentId": sid, "present": p} for sid, p in matched.items()],
        "problems": problems,
        "notInFile": [names[sid] for sid in names if sid not in matched],
    }


@router.get("/template")
def sheet_template(courseId: int, user: User = Depends(teacher_only), db: Session = Depends(get_db)):
    course = _course_for_write(db, user, courseId)
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Attendance"
    sheet.append(["Student ID", "Name", "Status"])
    roster = _roster(db, course.id)
    for s in roster:
        sheet.append([s["studentCode"] or s["email"], s["name"], None])
    if roster:
        choices = DataValidation(type="list", formula1='"Present,Absent"', allow_blank=True)
        sheet.add_data_validation(choices)
        choices.add(f"C2:C{len(roster) + 1}")
    for column, width in (("A", 16), ("B", 30), ("C", 12)):
        sheet.column_dimensions[column].width = width

    out = io.BytesIO()
    workbook.save(out)
    filename = re.sub(r"[^A-Za-z0-9_-]", "_", course.code) + "_attendance.xlsx"
    return Response(
        out.getvalue(),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
