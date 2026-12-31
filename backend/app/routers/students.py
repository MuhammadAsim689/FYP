import secrets

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import access, risk, serializers
from ..database import get_db
from ..models import Course, Enrollment, StudentProfile, User
from ..schemas import StudentCreate, StudentUpdate, SurveyBody
from ..security import get_current_user, hash_password, require_roles

router = APIRouter(prefix="/api", tags=["students"])

# API field -> StudentProfile column
# (Self-reported habits are deliberately absent: only the student sets those, via /students/me/survey.)
PROFILE_FIELDS = {
    "studentCode": "student_code",
    "department": "department",
    "semester": "semester",
    "cgpa": "previous_cgpa",
    "backlogs": "previous_backlogs",
    "age": "age",
    "gender": "gender",
    "lmsLoginsPerWeek": "lms_logins_per_week",
}


def _apply_profile(db: Session, profile: StudentProfile, body) -> None:
    for api_name in body.model_fields_set & PROFILE_FIELDS.keys():
        value = getattr(body, api_name)
        setattr(profile, PROFILE_FIELDS[api_name], value)


def _code_taken(db: Session, code: str, except_id: int | None = None) -> bool:
    found = db.scalar(select(StudentProfile.user_id).where(StudentProfile.student_code == code))
    return found is not None and found != except_id


def _email_taken(db: Session, email: str, except_id: int | None = None) -> bool:
    found = db.scalar(select(User.id).where(User.email == email.lower()))
    return found is not None and found != except_id


def _set_courses(db: Session, student_id: int, course_ids: list[int]) -> None:
    """Make the student's enrolments exactly `course_ids`. Marks and attendance of a removed course are kept."""
    wanted = set(course_ids)
    known = set(db.scalars(select(Course.id).where(Course.id.in_(wanted)))) if wanted else set()
    if wanted - known:
        raise HTTPException(400, f"Unknown course id(s): {', '.join(map(str, sorted(wanted - known)))}.")
    current = {e.course_id: e for e in db.scalars(select(Enrollment).where(Enrollment.student_id == student_id))}
    for course_id in current.keys() - wanted:
        db.delete(current[course_id])
    db.add_all(Enrollment(student_id=student_id, course_id=c) for c in sorted(wanted - current.keys()))


@router.get("/students")
def list_students(
    includeRisk: bool = False,
    user: User = Depends(require_roles("admin", "teacher")),
    db: Session = Depends(get_db),
):
    """Admin: every student. Teacher: only students enrolled in their own courses."""
    return serializers.students_in_scope(db, user, includeRisk)


@router.get("/teacher/students")
def teacher_students(user: User = Depends(require_roles("teacher")), db: Session = Depends(get_db)):
    """The teacher's roster, each student with the courses they share and a model risk score
    computed over those courses only."""
    students = serializers.students_in_scope(db, user, include_risk=True)
    shared = db.execute(
        select(Enrollment.student_id, Course.id, Course.name)
        .join(Course, Course.id == Enrollment.course_id)
        .where(Course.teacher_id == user.id)
    ).all()
    by_student: dict[int, list[dict]] = {}
    for sid, cid, cname in shared:
        by_student.setdefault(sid, []).append({"id": cid, "name": cname})
    for s in students:
        s["courses"] = by_student.get(s["id"], [])
    return students


@router.get("/students/me")
def my_student_record(
    includeRisk: bool = False,
    user: User = Depends(require_roles("student")),
    db: Session = Depends(get_db),
):
    sid = access.own_student_id(db, user)
    if sid is None:
        raise HTTPException(404, "No student is linked to this account yet.")
    return serializers.one_student(db, sid, include_risk=includeRisk)


@router.put("/students/me/survey")
def save_survey(body: SurveyBody, user: User = Depends(require_roles("student")), db: Session = Depends(get_db)):
    """The student's own onboarding / settings survey. Re-submittable at any time."""
    profile = db.get(StudentProfile, user.id)
    if profile is None:
        raise HTTPException(404, "No student profile is linked to this account yet.")
    profile.study_hours_per_day = body.studyHoursPerDay
    profile.sleep_hours = body.sleepHours
    profile.social_media_hours = body.socialMediaHours
    profile.internet_access = body.internetAccess
    profile.family_support = body.familySupport
    profile.parent_education = body.parentEducation
    if body.lmsLoginsPerWeek is not None:
        profile.lms_logins_per_week = body.lmsLoginsPerWeek
    profile.has_completed_behavioral_survey = True
    db.commit()
    return serializers.one_student(db, user.id)


@router.get("/students/{student_id}")
def get_student(student_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    access.ensure_can_view_student(db, user, student_id)
    course_ids = access.teacher_course_ids(db, user.id) if user.role == "teacher" else None
    return serializers.one_student(db, student_id, course_ids)


@router.get("/students/{student_id}/features")
def student_features(
    student_id: int,
    courseId: int | None = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Model inputs for a student in one course, plus the courses the caller may pick from.
    The Prediction page uses this to pre-fill its form."""
    access.ensure_can_view_student(db, user, student_id)

    stmt = (
        select(Course.id, Course.name)
        .join(Enrollment, Enrollment.course_id == Course.id)
        .where(Enrollment.student_id == student_id)
        .order_by(Course.name)
    )
    if user.role == "teacher":
        stmt = stmt.where(Course.teacher_id == user.id)
    courses = [{"id": cid, "name": name} for cid, name in db.execute(stmt)]

    allowed = {c["id"] for c in courses}
    if courseId is None and courses:
        courseId = courses[0]["id"]
    if courseId is not None and courseId not in allowed:
        raise HTTPException(403, "This student is not enrolled in that course (or it is not yours).")

    row = risk.single_row(db, student_id, courseId)
    return {"studentId": student_id, "courseId": courseId, "courses": courses, "features": row,
            "total_percentage": risk.total_percentage(row)}


@router.post("/students", status_code=201)
def create_student(body: StudentCreate, _: User = Depends(require_roles("admin")), db: Session = Depends(get_db)):
    if _email_taken(db, body.email):
        raise HTTPException(409, "An account with this email already exists.")
    if body.studentCode and _code_taken(db, body.studentCode):
        raise HTTPException(409, "That Student ID is already in use.")
    course_ids = list(dict.fromkeys(body.courseIds))
    courses = {c.id: c for c in db.scalars(select(Course).where(Course.id.in_(course_ids)))} if course_ids else {}
    unknown = [cid for cid in course_ids if cid not in courses]
    if unknown:
        raise HTTPException(400, f"Unknown course id(s): {', '.join(map(str, unknown))}.")

    # The admin form has no password field: generate one, shown to the admin once.
    temporary_password = None if body.password else secrets.token_urlsafe(9)
    user = User(name=body.name, email=body.email.lower(), role="student",
                password_hash=hash_password(body.password or temporary_password))
    db.add(user)
    db.flush()
    profile = StudentProfile(user_id=user.id, previous_backlogs=0)  # a new student has no recorded backlogs
    db.add(profile)
    _apply_profile(db, profile, body)
    if not profile.student_code:
        profile.student_code = f"STU-{user.id:04d}"

    # Enrol in the chosen courses. The teacher comes from the course (course.teacher_id) - there is no direct
    # student -> teacher link, so the student shows up in each of those teachers' rosters automatically.
    enrollments, warnings = [], []
    teachers = {t.id: t.name for t in db.scalars(
        select(User).where(User.id.in_({c.teacher_id for c in courses.values() if c.teacher_id})))}
    for cid in course_ids:
        course = courses[cid]
        db.add(Enrollment(student_id=user.id, course_id=cid))
        enrollments.append({"courseId": cid, "code": course.code, "course": course.name,
                            "teacherId": course.teacher_id, "teacher": teachers.get(course.teacher_id)})
        if course.teacher_id is None:
            warnings.append({"courseId": cid, "course": course.name,
                             "message": f"{course.name} has no teacher assigned yet, so no teacher will see this "
                                        "student until one is assigned."})
    db.commit()
    created = serializers.one_student(db, user.id)
    created["enrollments"], created["warnings"] = enrollments, warnings
    if temporary_password:
        created["temporaryPassword"] = temporary_password
    return created


@router.put("/students/{student_id}")
def update_student(
    student_id: int, body: StudentUpdate, _: User = Depends(require_roles("admin")), db: Session = Depends(get_db)
):
    user, profile = db.get(User, student_id), db.get(StudentProfile, student_id)
    if user is None or profile is None:
        raise HTTPException(404, "Student not found.")
    if body.email is not None:
        if _email_taken(db, body.email, student_id):
            raise HTTPException(409, "An account with this email already exists.")
        user.email = body.email.lower()
    if body.name is not None:
        user.name = body.name
    if body.password:
        user.password_hash = hash_password(body.password)
    if body.studentCode and _code_taken(db, body.studentCode, student_id):
        raise HTTPException(409, "That Student ID is already in use.")
    _apply_profile(db, profile, body)
    if body.courseIds is not None:
        _set_courses(db, student_id, body.courseIds)
    db.commit()
    return serializers.one_student(db, student_id)


@router.delete("/students/{student_id}")
def delete_student(student_id: int, _: User = Depends(require_roles("admin")), db: Session = Depends(get_db)):
    user = db.get(User, student_id)
    if user is None or user.role != "student":
        raise HTTPException(404, "Student not found.")
    db.delete(user)  # profile, enrollments, marks, attendance, predictions cascade
    db.commit()
    return {"message": "Deleted."}
