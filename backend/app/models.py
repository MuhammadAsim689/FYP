from datetime import date, datetime, timezone

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    false,
    true,
)
from sqlalchemy.orm import Mapped, mapped_column

from .database import Base

ROLES = ("admin", "teacher", "student")


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint("role IN ('admin','teacher','student')", name="ck_users_role"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(20), index=True)
    reset_token_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    reset_token_expires: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class StudentProfile(Base):
    """Per-student attributes that are not tied to a single course.

    Most columns are model inputs (see app/ml.py). They are nullable on purpose:
    the pipeline imputes anything that is missing.
    """

    __tablename__ = "student_profiles"
    __table_args__ = (UniqueConstraint("student_code", name="uq_student_code"),)

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    student_code: Mapped[str | None] = mapped_column(String(30), nullable=True)  # university "Student ID"
    # False until the student fills in the onboarding survey (study / sleep / social media / ...)
    has_completed_behavioral_survey: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default=false()
    )
    department: Mapped[str | None] = mapped_column(String(80), nullable=True)
    semester: Mapped[int | None] = mapped_column(Integer, nullable=True)
    age: Mapped[int | None] = mapped_column(Integer, nullable=True)
    gender: Mapped[str | None] = mapped_column(String(20), nullable=True)
    previous_cgpa: Mapped[float | None] = mapped_column(Float, nullable=True)
    previous_backlogs: Mapped[int | None] = mapped_column(Integer, nullable=True)
    study_hours_per_day: Mapped[float | None] = mapped_column(Float, nullable=True)
    lms_logins_per_week: Mapped[float | None] = mapped_column(Float, nullable=True)
    sleep_hours: Mapped[float | None] = mapped_column(Float, nullable=True)
    social_media_hours: Mapped[float | None] = mapped_column(Float, nullable=True)
    family_support: Mapped[str | None] = mapped_column(String(20), nullable=True)
    parent_education: Mapped[str | None] = mapped_column(String(30), nullable=True)
    internet_access: Mapped[str | None] = mapped_column(String(20), nullable=True)


class TeacherProfile(Base):
    __tablename__ = "teacher_profiles"

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    department: Mapped[str | None] = mapped_column(String(80), nullable=True)
    qualification: Mapped[str | None] = mapped_column(String(80), nullable=True)
    experience: Mapped[int | None] = mapped_column(Integer, nullable=True)


class Course(Base):
    __tablename__ = "courses"

    id: Mapped[int] = mapped_column(primary_key=True)
    # `code` is the logical "course_id" users see (e.g. "CSC101", unique). `id` is the surrogate key other tables
    # reference. `name` is the model's `course_name` feature - do not rename it.
    code: Mapped[str] = mapped_column(String(30), unique=True)
    name: Mapped[str] = mapped_column(String(150))
    department: Mapped[str | None] = mapped_column(String(80), nullable=True)
    semester: Mapped[int | None] = mapped_column(Integer, nullable=True)
    credit_hours: Mapped[int] = mapped_column(Integer, default=3)
    has_lab: Mapped[bool] = mapped_column(Boolean, default=False)
    teacher_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )


class Subject(Base):
    """Catalogue of topics under a course. Marks and attendance are per course."""

    __tablename__ = "subjects"

    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(30), unique=True)
    name: Mapped[str] = mapped_column(String(150))
    course_id: Mapped[int] = mapped_column(ForeignKey("courses.id", ondelete="CASCADE"), index=True)
    semester: Mapped[int | None] = mapped_column(Integer, nullable=True)
    credit_hours: Mapped[int] = mapped_column(Integer, default=3)


class Enrollment(Base):
    __tablename__ = "enrollments"
    __table_args__ = (UniqueConstraint("student_id", "course_id", name="uq_enrollment"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    course_id: Mapped[int] = mapped_column(ForeignKey("courses.id", ondelete="CASCADE"), index=True)


class Assessment(Base):
    """All marks are percentages (0-100), matching the scale the model was trained on."""

    __tablename__ = "assessments"
    __table_args__ = (UniqueConstraint("student_id", "course_id", name="uq_assessment"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    course_id: Mapped[int] = mapped_column(ForeignKey("courses.id", ondelete="CASCADE"), index=True)
    quiz_avg: Mapped[float | None] = mapped_column(Float, nullable=True)
    assignment_avg: Mapped[float | None] = mapped_column(Float, nullable=True)
    # The individual marks behind the two averages (NULL for records entered as a single average earlier).
    # The server always derives quiz_avg / assignment_avg from them - that is what the model uses.
    quiz_marks: Mapped[list | None] = mapped_column(JSON, nullable=True)
    assignment_marks: Mapped[list | None] = mapped_column(JSON, nullable=True)
    midterm_marks: Mapped[float | None] = mapped_column(Float, nullable=True)
    lab_assignment_avg: Mapped[float | None] = mapped_column(Float, nullable=True)
    lab_mid_avg: Mapped[float | None] = mapped_column(Float, nullable=True)


class Attendance(Base):
    __tablename__ = "attendance"
    __table_args__ = (
        UniqueConstraint("student_id", "course_id", name="uq_attendance"),
        CheckConstraint("attended_classes <= total_classes", name="ck_attendance_range"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    course_id: Mapped[int] = mapped_column(ForeignKey("courses.id", ondelete="CASCADE"), index=True)
    total_classes: Mapped[int] = mapped_column(Integer)
    attended_classes: Mapped[int] = mapped_column(Integer)


class AttendanceSession(Base):
    """One student's presence in one class meeting; `attendance` keeps the running totals."""

    __tablename__ = "attendance_sessions"
    __table_args__ = (UniqueConstraint("student_id", "course_id", "session_date", name="uq_attendance_session"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    course_id: Mapped[int] = mapped_column(ForeignKey("courses.id", ondelete="CASCADE"), index=True)
    session_date: Mapped[date] = mapped_column(Date)
    present: Mapped[bool] = mapped_column(Boolean)


class Prediction(Base):
    __tablename__ = "predictions"

    id: Mapped[int] = mapped_column(primary_key=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    course_id: Mapped[int | None] = mapped_column(
        ForeignKey("courses.id", ondelete="CASCADE"), nullable=True, index=True
    )
    risk_status: Mapped[str] = mapped_column(String(20))
    risk_probability: Mapped[float] = mapped_column(Float)
    stage: Mapped[int | None] = mapped_column(Integer, nullable=True)  # 1 pre-semester, 2 mid-quarter, 3 post-midterm
    model_key: Mapped[str | None] = mapped_column(String(30), nullable=True)  # which model produced it
    contributing_factors: Mapped[list] = mapped_column(JSON, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Alert(Base):
    """Teacher notification history. Rows are only written when PERSIST_ALERTS is on."""

    __tablename__ = "alerts"

    alert_id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)  # the recipient
    message: Mapped[str] = mapped_column(String(500))
    is_read: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class SystemSetting(Base):
    """Small key/value store; the admin-selected active model lives here (the database is the source of truth)."""

    __tablename__ = "system_settings"

    key: Mapped[str] = mapped_column(String(50), primary_key=True)
    value: Mapped[str] = mapped_column(String(200))
    updated_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class ModelEvaluation(Base):
    """One real evaluation run of a trained model on the labelled hold-out set."""

    __tablename__ = "model_evaluations"

    id: Mapped[int] = mapped_column(primary_key=True)
    model_key: Mapped[str] = mapped_column(String(30), index=True)
    dataset_name: Mapped[str] = mapped_column(String(200))
    n_samples: Mapped[int] = mapped_column(Integer)
    threshold: Mapped[float] = mapped_column(Float)
    accuracy: Mapped[float] = mapped_column(Float)
    precision: Mapped[float] = mapped_column(Float)
    recall: Mapped[float] = mapped_column(Float)
    f1: Mapped[float] = mapped_column(Float)
    true_negatives: Mapped[int] = mapped_column(Integer)
    false_positives: Mapped[int] = mapped_column(Integer)
    false_negatives: Mapped[int] = mapped_column(Integer)
    true_positives: Mapped[int] = mapped_column(Integer)
    evaluated_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    evaluated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class PredictionFeedback(Base):
    """A teacher's judgement of one stored prediction. Monitoring data only - it does not retrain anything."""

    __tablename__ = "prediction_feedback"
    __table_args__ = (
        UniqueConstraint("prediction_id", "teacher_id", name="uq_feedback_prediction_teacher"),
        CheckConstraint("verdict IN ('correct','incorrect','other')", name="ck_feedback_verdict"),
        CheckConstraint("observed_outcome IS NULL OR observed_outcome IN ('at_risk','on_track')",
                        name="ck_feedback_outcome"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    prediction_id: Mapped[int] = mapped_column(ForeignKey("predictions.id", ondelete="CASCADE"), index=True)
    teacher_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    course_id: Mapped[int | None] = mapped_column(ForeignKey("courses.id", ondelete="CASCADE"), nullable=True)
    model_key: Mapped[str | None] = mapped_column(String(30), nullable=True, index=True)  # model that made the prediction
    verdict: Mapped[str] = mapped_column(String(10))
    observed_outcome: Mapped[str | None] = mapped_column(String(10), nullable=True)
    comment: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class InternshipOpportunity(Base):
    """An internship posted by the admin. Eligibility criteria left empty (NULL / []) do not restrict anyone."""

    __tablename__ = "internship_opportunities"
    __table_args__ = (
        CheckConstraint("work_mode IN ('onsite','remote','hybrid')", name="ck_internship_work_mode"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(150))
    company: Mapped[str] = mapped_column(String(150))
    description: Mapped[str] = mapped_column(Text)
    location: Mapped[str | None] = mapped_column(String(120), nullable=True)
    work_mode: Mapped[str] = mapped_column(String(10), default="onsite")
    duration: Mapped[str | None] = mapped_column(String(60), nullable=True)
    stipend: Mapped[str | None] = mapped_column(String(60), nullable=True)
    deadline: Mapped[date] = mapped_column(Date)  # last day on which applications are accepted
    is_open: Mapped[bool] = mapped_column(Boolean, default=True, server_default=true())
    min_cgpa: Mapped[float | None] = mapped_column(Float, nullable=True)
    max_backlogs: Mapped[int | None] = mapped_column(Integer, nullable=True)
    min_semester: Mapped[int | None] = mapped_column(Integer, nullable=True)
    departments: Mapped[list] = mapped_column(JSON, default=list)
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class InternshipApplication(Base):
    """A student's application for one opportunity. Only the admin changes its status."""

    __tablename__ = "internship_applications"
    __table_args__ = (
        UniqueConstraint("opportunity_id", "student_id", name="uq_internship_application"),
        CheckConstraint("status IN ('pending','shortlisted','accepted','rejected')",
                        name="ck_internship_application_status"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    opportunity_id: Mapped[int] = mapped_column(
        ForeignKey("internship_opportunities.id", ondelete="CASCADE"), index=True
    )
    student_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    cover_note: Mapped[str | None] = mapped_column(String(2000), nullable=True)
    resume_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    status: Mapped[str] = mapped_column(String(12), default="pending")
    admin_remarks: Mapped[str | None] = mapped_column(String(1000), nullable=True)  # shown to the student
    applied_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)
