"""Database rows -> the JSON shapes the React pages consume (camelCase)."""

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from . import access, risk
from .models import (Assessment, Attendance, AttendanceSession, Course, Enrollment, StudentProfile, TeacherProfile,
                     User)


def user_dict(user: User) -> dict:
    return {"id": user.id, "name": user.name, "email": user.email, "role": user.role}


def attendance_map(db: Session, student_ids: list[int], course_ids: list[int] | None = None) -> dict[int, int]:
    """Overall attendance % per student (optionally limited to some courses)."""
    stmt = (
        select(Attendance.student_id, func.sum(Attendance.attended_classes), func.sum(Attendance.total_classes))
        .where(Attendance.student_id.in_(student_ids))
        .group_by(Attendance.student_id)
    )
    if course_ids is not None:
        stmt = stmt.where(Attendance.course_id.in_(course_ids))
    return {sid: round(att / total * 100) for sid, att, total in db.execute(stmt) if total}


def student_dict(user: User, profile: StudentProfile | None, attendance: int | None, risk_info: dict | None = None,
                 include_risk: bool = False) -> dict:
    p = profile
    data = {
        "id": user.id,
        "studentCode": p.student_code if p else None,
        "hasCompletedBehavioralSurvey": bool(p.has_completed_behavioral_survey) if p else False,
        "name": user.name,
        "email": user.email,
        "department": p.department if p else None,
        "semester": p.semester if p else None,
        "cgpa": p.previous_cgpa if p else None,
        "backlogs": p.previous_backlogs if p else None,
        "studyHours": p.study_hours_per_day if p else None,
        "age": p.age if p else None,
        "gender": p.gender if p else None,
        "lmsLoginsPerWeek": p.lms_logins_per_week if p else None,
        "sleepHours": p.sleep_hours if p else None,
        "socialMediaHours": p.social_media_hours if p else None,
        "familySupport": p.family_support if p else None,
        "parentEducation": p.parent_education if p else None,
        "internetAccess": p.internet_access if p else None,
        "attendance": attendance,
    }
    if include_risk:
        info = risk_info or {}
        data["riskStatus"] = info.get("risk_status")
        data["riskProbability"] = info.get("risk_probability")
        data["riskCourse"] = info.get("course")
    return data


def students_in_scope(db: Session, user: User, include_risk: bool = False) -> list[dict]:
    """Students the caller may list. Teachers get only their enrolled roster,
    and every per-student figure (attendance, risk) is limited to their courses."""
    if user.role == "teacher":
        course_ids = access.teacher_course_ids(db, user.id)
        student_ids = sorted(set(db.scalars(access.teacher_student_ids_stmt(user.id))))
    else:
        course_ids = None
        student_ids = list(db.scalars(select(User.id).where(User.role == "student").order_by(User.id)))

    if not student_ids:
        return []

    users = {u.id: u for u in db.scalars(select(User).where(User.id.in_(student_ids)))}
    profiles = {p.user_id: p for p in db.scalars(select(StudentProfile).where(StudentProfile.user_id.in_(student_ids)))}
    attendance = attendance_map(db, student_ids, course_ids)
    risks = risk.risk_summary(db, student_ids, course_ids) if include_risk else {}

    return [
        student_dict(users[sid], profiles.get(sid), attendance.get(sid), risks.get(sid), include_risk)
        for sid in student_ids
    ]


def one_student(db: Session, student_id: int, course_ids: list[int] | None = None, include_risk: bool = False) -> dict:
    user = db.get(User, student_id)
    profile = db.get(StudentProfile, student_id)
    attendance = attendance_map(db, [student_id], course_ids).get(student_id)
    risks = risk.risk_summary(db, [student_id], course_ids) if include_risk else {}
    return student_dict(user, profile, attendance, risks.get(student_id), include_risk)


def teacher_dict(db: Session, user: User, profile: TeacherProfile | None) -> dict:
    return {
        "id": user.id,
        "name": user.name,
        "email": user.email,
        "department": profile.department if profile else None,
        "qualification": profile.qualification if profile else None,
        "experience": profile.experience if profile else None,
        "courses": db.scalar(select(func.count()).select_from(Course).where(Course.teacher_id == user.id)) or 0,
    }


def course_dict(db: Session, course: Course) -> dict:
    teacher = db.get(User, course.teacher_id) if course.teacher_id else None
    return {
        "id": course.id,
        "code": course.code,
        "name": course.name,
        "department": course.department,
        "semester": course.semester,
        "creditHours": course.credit_hours,
        "hasLab": course.has_lab,
        "teacherId": course.teacher_id,
        "teacher": teacher.name if teacher else "Unassigned",
        "studentCount": db.scalar(
            select(func.count()).select_from(Enrollment).where(Enrollment.course_id == course.id)
        ) or 0,
    }


def _student_code(db: Session, student_id: int) -> str | None:
    profile = db.get(StudentProfile, student_id)
    return profile.student_code if profile else None


def attendance_dict(db: Session, record: Attendance) -> dict:
    student, course = db.get(User, record.student_id), db.get(Course, record.course_id)
    last_class = db.scalar(
        select(func.max(AttendanceSession.session_date)).where(
            AttendanceSession.student_id == record.student_id, AttendanceSession.course_id == record.course_id)
    )
    return {
        "id": record.id,
        "studentId": record.student_id,
        "courseId": record.course_id,
        "studentCode": _student_code(db, record.student_id),
        "studentName": student.name if student else "—",
        "course": course.name if course else "—",
        "totalClasses": record.total_classes,
        "attendedClasses": record.attended_classes,
        "lastClassDate": last_class.isoformat() if last_class else None,
    }


def marks_dict(db: Session, record: Assessment) -> dict:
    student, course = db.get(User, record.student_id), db.get(Course, record.course_id)
    row = {
        "quiz_average": record.quiz_avg,
        "assignment_average": record.assignment_avg,
        "midterm_marks": record.midterm_marks,
        "lab_assignment_average": record.lab_assignment_avg,
        "lab_mid_average": record.lab_mid_avg,
    }
    return {
        "id": record.id,
        "studentId": record.student_id,
        "courseId": record.course_id,
        "studentCode": _student_code(db, record.student_id),
        "studentName": student.name if student else "—",
        "course": course.name if course else "—",
        "quizAvg": record.quiz_avg,
        "assignmentAvg": record.assignment_avg,
        "quizMarks": record.quiz_marks,                # null for records entered as a single average
        "assignmentMarks": record.assignment_marks,
        "quizCount": len(record.quiz_marks) if record.quiz_marks else None,
        "assignmentCount": len(record.assignment_marks) if record.assignment_marks else None,
        "midtermMarks": record.midterm_marks,
        "labAssignmentAvg": record.lab_assignment_avg,
        "labMidAvg": record.lab_mid_avg,
        "total": risk.total_percentage(row),
    }
