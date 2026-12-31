from fastapi import HTTPException
from sqlalchemy import exists, false, select
from sqlalchemy.orm import Session

from .models import Course, Enrollment, StudentProfile, User

FORBIDDEN = "You do not have access to this student."


def own_student_id(db: Session, user: User) -> int | None:
    """The student a student account is allowed to see (themselves)."""
    return user.id if user.role == "student" else None


def teacher_course_ids(db: Session, teacher_id: int) -> list[int]:
    return list(db.scalars(select(Course.id).where(Course.teacher_id == teacher_id)))


def teacher_student_ids_stmt(teacher_id: int):
    """SELECT of student ids enrolled in any course taught by this teacher."""
    return (
        select(Enrollment.student_id)
        .join(Course, Course.id == Enrollment.course_id)
        .where(Course.teacher_id == teacher_id)
    )


def is_enrolled(db: Session, student_id: int, course_id: int) -> bool:
    return db.scalar(
        select(exists().where(Enrollment.student_id == student_id, Enrollment.course_id == course_id))
    )


def can_view_student(db: Session, user: User, student_id: int) -> bool:
    if user.role == "admin":
        return True
    if user.role == "teacher":
        return student_id in set(db.scalars(teacher_student_ids_stmt(user.id)))
    return own_student_id(db, user) == student_id


def ensure_can_view_student(db: Session, user: User, student_id: int) -> None:
    if user.role == "admin":
        if db.get(StudentProfile, student_id) is None:
            raise HTTPException(404, "Student not found.")
        return
    if not can_view_student(db, user, student_id):
        raise HTTPException(403, FORBIDDEN)


def ensure_course_for_student(db: Session, user: User, student_id: int, course_id: int) -> Course:
    """The course must exist, belong to the teacher (if a teacher asks) and the student must be enrolled in it."""
    course = db.get(Course, course_id)
    if course is None:
        raise HTTPException(404, "Course not found.")
    if user.role == "teacher" and course.teacher_id != user.id:
        raise HTTPException(403, "This course is not assigned to you.")
    if not is_enrolled(db, student_id, course_id):
        raise HTTPException(403 if user.role != "admin" else 400, "This student is not enrolled in that course.")
    return course


def ensure_course_manager(user: User, course: Course) -> None:
    """Admin, or the teacher who owns the course."""
    if user.role == "admin":
        return
    if user.role == "teacher" and course.teacher_id == user.id:
        return
    raise HTTPException(403, "You can only manage courses assigned to you.")


def scope_records(db: Session, user: User, stmt, model):
    """Restrict a select() over Attendance/Assessment (or anything with
    student_id + course_id) to rows the user may see."""
    if user.role == "admin":
        return stmt
    if user.role == "teacher":
        return stmt.where(
            model.course_id.in_(select(Course.id).where(Course.teacher_id == user.id)),
            exists().where(
                Enrollment.student_id == model.student_id, Enrollment.course_id == model.course_id
            ),
        )
    sid = own_student_id(db, user)
    return stmt.where(model.student_id == sid) if sid is not None else stmt.where(false())
