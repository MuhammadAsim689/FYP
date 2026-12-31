"""Teachers, courses, subjects and enrollments (course mapping)."""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .. import access, serializers
from ..database import get_db
from ..models import Course, Enrollment, StudentProfile, Subject, TeacherProfile, User
from ..schemas import (
    CourseCreate,
    CourseUpdate,
    EnrollmentBulk,
    EnrollmentCreate,
    SubjectCreate,
    SubjectUpdate,
    TeacherCreate,
    TeacherUpdate,
)
from ..security import get_current_user, hash_password, require_roles

router = APIRouter(prefix="/api", tags=["academics"])

admin_only = require_roles("admin")


def _email_taken(db: Session, email: str, except_id: int | None = None) -> bool:
    found = db.scalar(select(User.id).where(User.email == email.lower()))
    return found is not None and found != except_id


# ===================== Teachers =====================
@router.get("/teachers")
def list_teachers(_: User = Depends(admin_only), db: Session = Depends(get_db)):
    users = db.scalars(select(User).where(User.role == "teacher").order_by(User.id)).all()
    return [serializers.teacher_dict(db, u, db.get(TeacherProfile, u.id)) for u in users]


@router.get("/teachers/me")
def my_teacher_record(user: User = Depends(require_roles("teacher")), db: Session = Depends(get_db)):
    return serializers.teacher_dict(db, user, db.get(TeacherProfile, user.id))


@router.get("/teachers/{teacher_id}")
def get_teacher(teacher_id: int, user: User = Depends(require_roles("admin", "teacher")), db: Session = Depends(get_db)):
    if user.role == "teacher" and teacher_id != user.id:
        raise HTTPException(403, "You can only view your own teacher profile.")
    target = db.get(User, teacher_id)
    if target is None or target.role != "teacher":
        raise HTTPException(404, "Teacher not found.")
    return serializers.teacher_dict(db, target, db.get(TeacherProfile, teacher_id))


@router.post("/teachers", status_code=201)
def create_teacher(body: TeacherCreate, _: User = Depends(admin_only), db: Session = Depends(get_db)):
    if _email_taken(db, body.email):
        raise HTTPException(409, "An account with this email already exists.")
    user = User(name=body.name, email=body.email.lower(), password_hash=hash_password(body.password), role="teacher")
    db.add(user)
    db.flush()
    profile = TeacherProfile(
        user_id=user.id, department=body.department, qualification=body.qualification, experience=body.experience
    )
    db.add(profile)
    db.commit()
    return serializers.teacher_dict(db, user, profile)


@router.put("/teachers/{teacher_id}")
def update_teacher(teacher_id: int, body: TeacherUpdate, _: User = Depends(admin_only), db: Session = Depends(get_db)):
    user, profile = db.get(User, teacher_id), db.get(TeacherProfile, teacher_id)
    if user is None or user.role != "teacher" or profile is None:
        raise HTTPException(404, "Teacher not found.")
    if body.email is not None:
        if _email_taken(db, body.email, teacher_id):
            raise HTTPException(409, "An account with this email already exists.")
        user.email = body.email.lower()
    if body.name is not None:
        user.name = body.name
    if body.password:
        user.password_hash = hash_password(body.password)
    for field in body.model_fields_set & {"department", "qualification", "experience"}:
        setattr(profile, field, getattr(body, field))
    db.commit()
    return serializers.teacher_dict(db, user, profile)


@router.delete("/teachers/{teacher_id}")
def delete_teacher(teacher_id: int, _: User = Depends(admin_only), db: Session = Depends(get_db)):
    user = db.get(User, teacher_id)
    if user is None or user.role != "teacher":
        raise HTTPException(404, "Teacher not found.")
    db.delete(user)  # their courses stay, with teacher_id set to NULL
    db.commit()
    return {"message": "Deleted."}


# ===================== Courses =====================
def _check_teacher(db: Session, teacher_id: int | None) -> None:
    if teacher_id is None:
        return
    teacher = db.get(User, teacher_id)
    if teacher is None or teacher.role != "teacher":
        raise HTTPException(400, "teacherId must belong to a teacher account.")


@router.get("/courses")
def list_courses(
    department: str | None = None,
    semester: int | None = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Admin: all courses. Teacher: only courses they teach. Student: enrolled courses.
    `department` / `semester` narrow the list (the admin uses them to offer a new student's courses)."""
    stmt = select(Course).order_by(Course.code)
    if department:
        stmt = stmt.where(func.lower(Course.department) == department.strip().lower())
    if semester is not None:
        stmt = stmt.where(Course.semester == semester)
    if user.role == "teacher":
        stmt = stmt.where(Course.teacher_id == user.id)
    elif user.role == "student":
        sid = access.own_student_id(db, user)
        stmt = stmt.where(Course.id.in_(select(Enrollment.course_id).where(Enrollment.student_id == sid)))
    return [serializers.course_dict(db, c) for c in db.scalars(stmt)]


@router.get("/teacher/courses")
def teacher_courses(user: User = Depends(require_roles("teacher")), db: Session = Depends(get_db)):
    courses = db.scalars(select(Course).where(Course.teacher_id == user.id).order_by(Course.code))
    return [serializers.course_dict(db, c) for c in courses]


@router.get("/courses/{course_id}")
def get_course(course_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    course = db.get(Course, course_id)
    if course is None:
        raise HTTPException(404, "Course not found.")
    if user.role == "teacher" and course.teacher_id != user.id:
        raise HTTPException(403, "This course is not assigned to you.")
    if user.role == "student" and not access.is_enrolled(db, access.own_student_id(db, user) or 0, course_id):
        raise HTTPException(403, "You are not enrolled in this course.")
    return serializers.course_dict(db, course)


@router.post("/courses", status_code=201)
def create_course(body: CourseCreate, _: User = Depends(admin_only), db: Session = Depends(get_db)):
    _check_teacher(db, body.teacherId)
    course = Course(
        code=body.code, name=body.name, department=body.department, semester=body.semester,
        credit_hours=body.creditHours or 3, has_lab=bool(body.hasLab), teacher_id=body.teacherId,
    )
    db.add(course)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "A course with this code already exists.")
    return serializers.course_dict(db, course)


def _enroll_matching(db: Session, course: Course) -> dict:
    """Enrol every student of the course's department + semester who is not enrolled yet."""
    if not course.department or course.semester is None:
        raise HTTPException(400, "Set the course's department and semester first, so matching students can be found.")
    ids = list(db.scalars(
        select(StudentProfile.user_id).where(
            func.lower(StudentProfile.department) == course.department.strip().lower(),
            StudentProfile.semester == course.semester,
        )
    ))
    already = set(db.scalars(select(Enrollment.student_id).where(Enrollment.course_id == course.id)))
    fresh = [sid for sid in ids if sid not in already]
    db.add_all([Enrollment(student_id=sid, course_id=course.id) for sid in fresh])
    db.commit()
    return {"matching": len(ids), "enrolled": len(fresh), "alreadyEnrolled": len(ids) - len(fresh),
            "teacher": db.get(User, course.teacher_id).name if course.teacher_id else None}


@router.post("/courses/{course_id}/enroll-matching")
def enroll_matching_students(course_id: int, _: User = Depends(admin_only), db: Session = Depends(get_db)):
    """Enrol all students of the course's department + semester (the usual intake) in one go."""
    course = db.get(Course, course_id)
    if course is None:
        raise HTTPException(404, "Course not found.")
    return _enroll_matching(db, course)


@router.put("/courses/{course_id}")
def update_course(course_id: int, body: CourseUpdate, _: User = Depends(admin_only), db: Session = Depends(get_db)):
    course = db.get(Course, course_id)
    if course is None:
        raise HTTPException(404, "Course not found.")
    _check_teacher(db, body.teacherId)
    mapping = {"code": "code", "name": "name", "department": "department", "semester": "semester",
               "creditHours": "credit_hours", "hasLab": "has_lab", "teacherId": "teacher_id"}
    for api_name in body.model_fields_set & mapping.keys():
        setattr(course, mapping[api_name], getattr(body, api_name))
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "A course with this code already exists.")
    return serializers.course_dict(db, course)


@router.delete("/courses/{course_id}")
def delete_course(course_id: int, _: User = Depends(admin_only), db: Session = Depends(get_db)):
    course = db.get(Course, course_id)
    if course is None:
        raise HTTPException(404, "Course not found.")
    db.delete(course)
    db.commit()
    return {"message": "Deleted."}


# ===================== Subjects =====================
def _subject_dict(db: Session, s: Subject) -> dict:
    course = db.get(Course, s.course_id)
    return {"id": s.id, "code": s.code, "name": s.name, "courseId": s.course_id,
            "course": course.name if course else "—", "semester": s.semester, "creditHours": s.credit_hours}


@router.get("/subjects")
def list_subjects(_: User = Depends(admin_only), db: Session = Depends(get_db)):
    return [_subject_dict(db, s) for s in db.scalars(select(Subject).order_by(Subject.code))]


@router.post("/subjects", status_code=201)
def create_subject(body: SubjectCreate, _: User = Depends(admin_only), db: Session = Depends(get_db)):
    if db.get(Course, body.courseId) is None:
        raise HTTPException(400, "courseId does not exist.")
    subject = Subject(code=body.code, name=body.name, course_id=body.courseId, semester=body.semester,
                      credit_hours=body.creditHours or 3)
    db.add(subject)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "A subject with this code already exists.")
    return _subject_dict(db, subject)


@router.put("/subjects/{subject_id}")
def update_subject(subject_id: int, body: SubjectUpdate, _: User = Depends(admin_only), db: Session = Depends(get_db)):
    subject = db.get(Subject, subject_id)
    if subject is None:
        raise HTTPException(404, "Subject not found.")
    if body.courseId is not None and db.get(Course, body.courseId) is None:
        raise HTTPException(400, "courseId does not exist.")
    mapping = {"code": "code", "name": "name", "courseId": "course_id", "semester": "semester",
               "creditHours": "credit_hours"}
    for api_name in body.model_fields_set & mapping.keys():
        setattr(subject, mapping[api_name], getattr(body, api_name))
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "A subject with this code already exists.")
    return _subject_dict(db, subject)


@router.delete("/subjects/{subject_id}")
def delete_subject(subject_id: int, _: User = Depends(admin_only), db: Session = Depends(get_db)):
    subject = db.get(Subject, subject_id)
    if subject is None:
        raise HTTPException(404, "Subject not found.")
    db.delete(subject)
    db.commit()
    return {"message": "Deleted."}


# ===================== Enrollments (course mapping) =====================
def _enrollment_dict(db: Session, e: Enrollment) -> dict:
    student, course = db.get(User, e.student_id), db.get(Course, e.course_id)
    return {"id": e.id, "studentId": e.student_id, "courseId": e.course_id,
            "studentName": student.name if student else "—", "course": course.name if course else "—"}


@router.get("/enrollments")
def list_enrollments(
    courseId: int | None = None,
    studentId: int | None = None,
    user: User = Depends(require_roles("admin", "teacher")),
    db: Session = Depends(get_db),
):
    stmt = select(Enrollment).order_by(Enrollment.course_id, Enrollment.student_id)
    if studentId is not None:
        stmt = stmt.where(Enrollment.student_id == studentId)
    if courseId is not None:
        stmt = stmt.where(Enrollment.course_id == courseId)
    if user.role == "teacher":
        stmt = stmt.where(Enrollment.course_id.in_(select(Course.id).where(Course.teacher_id == user.id)))
    return [_enrollment_dict(db, e) for e in db.scalars(stmt)]


@router.post("/enrollments", status_code=201)
def create_enrollment(body: EnrollmentCreate, _: User = Depends(admin_only), db: Session = Depends(get_db)):
    if db.get(StudentProfile, body.studentId) is None:
        raise HTTPException(400, "studentId does not belong to a student.")
    if db.get(Course, body.courseId) is None:
        raise HTTPException(400, "courseId does not exist.")
    if access.is_enrolled(db, body.studentId, body.courseId):
        raise HTTPException(409, "This student is already enrolled in that course.")
    enrollment = Enrollment(student_id=body.studentId, course_id=body.courseId)
    db.add(enrollment)
    db.commit()
    return _enrollment_dict(db, enrollment)


@router.post("/enrollments/bulk", status_code=201)
def bulk_enroll(body: EnrollmentBulk, _: User = Depends(admin_only), db: Session = Depends(get_db)):
    """Enroll many students in one course. Students already enrolled are skipped."""
    if db.get(Course, body.courseId) is None:
        raise HTTPException(400, "courseId does not exist.")
    wanted = set(body.studentIds)
    valid = set(db.scalars(select(StudentProfile.user_id).where(StudentProfile.user_id.in_(wanted))))
    if wanted - valid:
        raise HTTPException(400, f"Not student ids: {sorted(wanted - valid)}")
    already = set(db.scalars(select(Enrollment.student_id).where(
        Enrollment.course_id == body.courseId, Enrollment.student_id.in_(wanted))))
    db.add_all(Enrollment(student_id=sid, course_id=body.courseId) for sid in sorted(wanted - already))
    db.commit()
    return {"enrolled": len(wanted - already), "alreadyEnrolled": len(already)}


@router.delete("/enrollments/{enrollment_id}")
def delete_enrollment(enrollment_id: int, _: User = Depends(admin_only), db: Session = Depends(get_db)):
    enrollment = db.get(Enrollment, enrollment_id)
    if enrollment is None:
        raise HTTPException(404, "Enrollment not found.")
    db.delete(enrollment)
    db.commit()
    return {"message": "Deleted."}
