"""Excel download of the student performance report."""

import io
from datetime import date

from fastapi import APIRouter, Depends
from fastapi.responses import Response
from openpyxl import Workbook
from openpyxl.styles import Font
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import access, serializers
from ..database import get_db
from ..models import Course, Enrollment, User
from ..schemas import ReportExportBody
from ..security import require_roles

router = APIRouter(prefix="/api/reports", tags=["reports"])

COLUMNS = ["Student ID", "Name", "Email", "Department", "Semester", "CGPA", "Attendance %",
           "AI Status", "Risk Probability %", "Highest-Risk Course", "Courses"]


@router.post("/students/export")
def export_students(body: ReportExportBody, user: User = Depends(require_roles("admin", "teacher")),
                    db: Session = Depends(get_db)):
    """The students listed in `studentIds`, limited to what the caller may see (a teacher: own courses only)."""
    in_scope = {s["id"]: s for s in serializers.students_in_scope(db, user, include_risk=True)}

    stmt = select(Enrollment.student_id, Course.name).join(Course, Course.id == Enrollment.course_id).order_by(Course.name)
    if user.role == "teacher":
        stmt = stmt.where(Course.id.in_(access.teacher_course_ids(db, user.id)))
    course_names: dict[int, list[str]] = {}
    for student_id, name in db.execute(stmt):
        course_names.setdefault(student_id, []).append(name)

    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Student Report"
    sheet.append(COLUMNS)
    for cell in sheet[1]:
        cell.font = Font(bold=True)

    for student_id in body.studentIds:
        s = in_scope.get(student_id)
        if s is None:
            continue
        probability = s.get("riskProbability")
        sheet.append([
            s["studentCode"] or s["id"], s["name"], s["email"], s["department"], s["semester"], s["cgpa"],
            s["attendance"], s.get("riskStatus") or "No data",
            round(probability * 100) if probability is not None else None,
            s.get("riskCourse"), ", ".join(course_names.get(student_id, [])),
        ])

    for column, width in zip("ABCDEFGHIJK", (14, 24, 30, 22, 10, 8, 13, 12, 18, 26, 44)):
        sheet.column_dimensions[column].width = width
    sheet.freeze_panes = "A2"

    out = io.BytesIO()
    workbook.save(out)
    return Response(
        out.getvalue(),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="student_report_{date.today().isoformat()}.xlsx"'},
    )
