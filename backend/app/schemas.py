"""Request bodies. Field names are camelCase because that is what the React app sends."""

import datetime as dt
from typing import Annotated, Literal

from pydantic import AliasChoices, BaseModel, ConfigDict, EmailStr, Field, model_validator

Percent = Field(None, ge=0, le=100)
Mark = Annotated[float, Field(ge=0, le=100)]  # one quiz / assignment mark, in percent


class Body(BaseModel):
    model_config = ConfigDict(extra="ignore", populate_by_name=True, str_strip_whitespace=True)



class LoginBody(Body):
    email: str
    password: str


class ForgotPasswordBody(Body):
    email: str


class ResetPasswordBody(Body):
    token: str
    password: str = Field(min_length=6, max_length=72)


class ChangePasswordBody(Body):
    currentPassword: str
    newPassword: str = Field(min_length=6, max_length=72)


class UserCreate(Body):
    name: str = Field(min_length=1, max_length=120)
    email: EmailStr
    password: str = Field(min_length=6, max_length=72)
    role: str = Field(pattern="^(admin|teacher|student)$")



MAX_DAILY_HOURS = 20.0  


def _check_daily_budget(study, sleep, social):
    if None not in (study, sleep, social) and study + sleep + social > MAX_DAILY_HOURS:
        raise ValueError(
            f"study + sleep + social media hours cannot exceed {MAX_DAILY_HOURS:g} per day "
            f"(got {study + sleep + social:g})"
        )


class StudentFields(Body):
    """What an admin may set on a student record."""

    studentCode: str | None = Field(None, min_length=1, max_length=30)
    department: str | None = Field(None, max_length=80)
    semester: int | None = Field(None, ge=1, le=12)
    cgpa: float | None = Field(None, ge=0, le=4)
    backlogs: int | None = Field(None, ge=0, le=30)
    age: int | None = Field(None, ge=10, le=80)
    gender: str | None = Field(None, pattern="^(Male|Female)$")
    lmsLoginsPerWeek: float | None = Field(None, ge=0, le=500)


class StudentCreate(StudentFields):
    name: str = Field(min_length=1, max_length=120)
    email: EmailStr
    # Optional: when omitted the server generates a one-time temporary password.
    password: str | None = Field(None, min_length=6, max_length=72)
    # Courses to enrol the new student in (their teachers follow from the courses).
    courseIds: list[int] = Field(default_factory=list, max_length=20)


class StudentUpdate(StudentFields):
    name: str | None = Field(None, min_length=1, max_length=120)
    email: EmailStr | None = None
    password: str | None = Field(None, min_length=6, max_length=72)
    # When sent, the student's enrolments become exactly these courses. Omit to leave them alone.
    courseIds: list[int] | None = Field(None, max_length=60)


class AlertState(Body):
    isRead: bool


class ActiveModelBody(Body):
    model: str


class EvaluateBody(Body):
    model: str | None = None  # omit to evaluate every available model


class FeedbackCreate(Body):
    studentId: int
    courseId: int
    predictionId: int | None = None  # omit to judge the current result (stored then, unless unchanged)
    verdict: str = Field(pattern="^(correct|incorrect|other)$")
    observedOutcome: str | None = Field(None, pattern="^(at_risk|on_track)$")
    comment: str | None = Field(None, max_length=1000)

    @model_validator(mode="after")
    def _other_needs_a_comment(self):
        if self.verdict == "other" and not (self.comment and self.comment.strip()):
            raise ValueError("comment is required when the feedback is an 'other' observation")
        return self


class SurveyBody(Body):
    """The student's own answers to the behavioural onboarding survey."""

    studyHoursPerDay: float = Field(ge=0, le=8)
    sleepHours: float = Field(ge=3, le=12)
    socialMediaHours: float = Field(ge=0, le=12)
    internetAccess: str = Field(pattern="^(Poor|Average|Good)$")
    familySupport: str = Field(pattern="^(Low|Medium|High)$")
    parentEducation: str = Field(pattern="^(Primary|Secondary|Bachelor|Master|Higher)$")
    lmsLoginsPerWeek: float | None = Field(None, ge=0, le=500)  # optional: only saved when given

    @model_validator(mode="after")
    def _daily_budget(self):
        _check_daily_budget(self.studyHoursPerDay, self.sleepHours, self.socialMediaHours)
        return self


class TeacherFields(Body):
    department: str | None = Field(None, max_length=80)
    qualification: str | None = Field(None, max_length=80)
    experience: int | None = Field(None, ge=0, le=60)


class TeacherCreate(TeacherFields):
    name: str = Field(min_length=1, max_length=120)
    email: EmailStr
    password: str = Field(min_length=6, max_length=72)


class TeacherUpdate(TeacherFields):
    name: str | None = Field(None, min_length=1, max_length=120)
    email: EmailStr | None = None
    password: str | None = Field(None, min_length=6, max_length=72)


# ---------- Academic structure ----------
class CourseFields(Body):
    department: str | None = Field(None, max_length=80)
    semester: int | None = Field(None, ge=1, le=12)
    creditHours: int | None = Field(None, ge=1, le=10)
    hasLab: bool | None = None
    teacherId: int | None = None


class CourseCreate(CourseFields):
    code: str = Field(min_length=1, max_length=30)
    name: str = Field(min_length=1, max_length=150)


class CourseUpdate(CourseFields):
    code: str | None = Field(None, min_length=1, max_length=30)
    name: str | None = Field(None, min_length=1, max_length=150)


class SubjectFields(Body):
    semester: int | None = Field(None, ge=1, le=12)
    creditHours: int | None = Field(None, ge=1, le=10)


class SubjectCreate(SubjectFields):
    code: str = Field(min_length=1, max_length=30)
    name: str = Field(min_length=1, max_length=150)
    courseId: int


class SubjectUpdate(SubjectFields):
    code: str | None = Field(None, min_length=1, max_length=30)
    name: str | None = Field(None, min_length=1, max_length=150)
    courseId: int | None = None


class EnrollmentCreate(Body):
    studentId: int
    courseId: int


class EnrollmentBulk(Body):
    courseId: int
    studentIds: list[int] = Field(min_length=1, max_length=500)


# ---------- Attendance & marks ----------
class AttendanceCreate(Body):
    studentId: int
    courseId: int
    totalClasses: int = Field(ge=1, le=500)
    attendedClasses: int = Field(ge=0, le=500)

    @model_validator(mode="after")
    def _attended_within_total(self):
        if self.attendedClasses > self.totalClasses:
            raise ValueError("attendedClasses cannot exceed totalClasses")
        return self


class AttendanceUpdate(Body):
    totalClasses: int | None = Field(None, ge=1, le=500)
    attendedClasses: int | None = Field(None, ge=0, le=500)


class AttendanceEntry(Body):
    studentId: int
    present: bool


class AttendanceSessionBody(Body):
    courseId: int
    date: dt.date
    records: list[AttendanceEntry] = Field(min_length=1, max_length=1000)

    @model_validator(mode="after")
    def _no_duplicate_students(self):
        ids = [r.studentId for r in self.records]
        if len(ids) != len(set(ids)):
            raise ValueError("a student appears more than once in the checklist")
        return self


class MarksFields(Body):
    # Preferred: the individual marks (one per quiz / assignment actually conducted). The server averages them.
    # An empty list means "none conducted yet". quizAvg / assignmentAvg are still accepted as a ready-made average.
    quizMarks: list[Mark] | None = Field(None, max_length=20)
    assignmentMarks: list[Mark] | None = Field(None, max_length=20)
    quizAvg: float | None = Percent
    assignmentAvg: float | None = Percent
    midtermMarks: float | None = Percent
    labAssignmentAvg: float | None = Percent
    labMidAvg: float | None = Percent


class BatchPredictBody(Body):
    """Score many students at once: everyone in the caller's scope, optionally one semester and / or one course."""

    semester: int | None = Field(None, ge=1, le=12)
    courseId: int | None = None


class ReportExportBody(Body):
    studentIds: list[int] = Field(max_length=5000)


class BulkMarkEntry(Body):
    studentId: int
    mark: float | None = Percent


class BulkMarksBody(Body):
    courseId: int
    assessment: Literal["quiz", "assignment", "labAssignment", "midterm", "labMid"]
    number: int | None = Field(None, ge=1, le=20)
    entries: list[BulkMarkEntry] = Field(min_length=1, max_length=1000)

    @model_validator(mode="after")
    def _check(self):
        if self.assessment in ("quiz", "assignment") and self.number is None:
            raise ValueError("number is required: which quiz / assignment is this?")
        ids = [e.studentId for e in self.entries]
        if len(ids) != len(set(ids)):
            raise ValueError("a student appears more than once")
        return self


class MarksCreate(MarksFields):
    studentId: int
    courseId: int

    @model_validator(mode="after")
    def _at_least_one_assessment(self):
        # Blank means "not conducted yet" and is stored as NULL - but an entirely blank record is pointless.
        if all(getattr(self, f) in (None, []) for f in MarksFields.model_fields):
            raise ValueError("enter at least one assessment that has been conducted")
        return self


class MarksUpdate(MarksFields):
    pass


# ---------- Placement (internships) ----------
class OpportunityBody(Body):
    """Admin create / update. An update replaces the whole opportunity. Empty criteria do not restrict anyone."""

    title: str = Field(min_length=1, max_length=150)
    company: str = Field(min_length=1, max_length=150)
    description: str = Field(min_length=1, max_length=4000)
    location: str | None = Field(None, max_length=120)
    workMode: Literal["onsite", "remote", "hybrid"] = "onsite"
    duration: str | None = Field(None, max_length=60)
    stipend: str | None = Field(None, max_length=60)
    deadline: dt.date
    isOpen: bool = True
    minCgpa: float | None = Field(None, ge=0, le=4)
    maxBacklogs: int | None = Field(None, ge=0, le=30)
    minSemester: int | None = Field(None, ge=1, le=12)
    departments: list[Annotated[str, Field(min_length=1, max_length=80)]] = Field(default_factory=list, max_length=30)


class ApplyBody(Body):
    coverNote: str | None = Field(None, max_length=2000)
    resumeUrl: str | None = Field(None, max_length=500)

    @model_validator(mode="after")
    def _web_link_only(self):
        # The admin clicks this link, so only web addresses are accepted (never javascript:, file: ...).
        if self.resumeUrl and not self.resumeUrl.lower().startswith(("http://", "https://")):
            raise ValueError("resumeUrl must start with http:// or https://")
        return self


class ApplicationReview(Body):
    status: Literal["pending", "shortlisted", "accepted", "rejected"]
    remarks: str | None = Field(None, max_length=1000)  # omit to keep the current remarks


# ---------- Prediction ----------
def _alias(*names: str):
    return Field(None, validation_alias=AliasChoices(*names))


class PredictBody(Body):
    """Marks and profile values are percentages (0-100) unless stated.

    With studentId (+ courseId) every value you omit is filled from the database.
    Without studentId it is a what-if run on exactly what you send.
    """

    studentId: int | None = _alias("studentId", "student_id")
    courseId: int | None = _alias("courseId", "course_id")
    save: bool = False

    attendance_percentage: float | None = Field(
        None, ge=0, le=100, validation_alias=AliasChoices("attendance_percentage", "attendance", "attendancePercentage")
    )
    assignment_average: float | None = Field(
        None, ge=0, le=100, validation_alias=AliasChoices("assignment_average", "assignment_avg", "assignmentAvg")
    )
    quiz_average: float | None = Field(
        None, ge=0, le=100, validation_alias=AliasChoices("quiz_average", "quiz_avg", "quizAvg")
    )
    midterm_marks: float | None = Field(
        None, ge=0, le=100, validation_alias=AliasChoices("midterm_marks", "midtermMarks")
    )
    lab_assignment_average: float | None = Field(
        None, ge=0, le=100, validation_alias=AliasChoices("lab_assignment_average", "lab_assignment_avg", "labAssignmentAvg")
    )
    lab_mid_average: float | None = Field(
        None, ge=0, le=100, validation_alias=AliasChoices("lab_mid_average", "lab_mid_avg", "labMidAvg")
    )
    previous_cgpa: float | None = Field(
        None, ge=0, le=4, validation_alias=AliasChoices("previous_cgpa", "cgpa", "previousCgpa")
    )
    previous_backlogs: int | None = Field(
        None, ge=0, le=30, validation_alias=AliasChoices("previous_backlogs", "backlogs", "previousBacklogs")
    )
    study_hours_per_day: float | None = Field(
        None, ge=0, le=8, validation_alias=AliasChoices("study_hours_per_day", "study_hours", "studyHours")
    )
    lms_logins_per_week: float | None = Field(
        None, ge=0, le=500, validation_alias=AliasChoices("lms_logins_per_week", "lmsLoginsPerWeek")
    )
    sleep_hours: float | None = Field(None, ge=3, le=12, validation_alias=AliasChoices("sleep_hours", "sleepHours"))
    social_media_hours: float | None = Field(
        None, ge=0, le=12, validation_alias=AliasChoices("social_media_hours", "socialMediaHours")
    )
    age: int | None = Field(None, ge=10, le=80)
    semester: int | None = Field(None, ge=1, le=12)
    has_lab: int | None = Field(None, ge=0, le=1, validation_alias=AliasChoices("has_lab", "hasLab"))
    gender: str | None = Field(None, pattern="^(Male|Female)$")
    department: str | None = None
    course_name: str | None = Field(None, validation_alias=AliasChoices("course_name", "courseName"))
    family_support: str | None = Field(
        None, pattern="^(Low|Medium|High)$", validation_alias=AliasChoices("family_support", "familySupport")
    )
    parent_education: str | None = Field(
        None,
        pattern="^(Primary|Secondary|Bachelor|Master|Higher)$",
        validation_alias=AliasChoices("parent_education", "parentEducation"),
    )
    internet_access: str | None = Field(
        None, pattern="^(Poor|Average|Good)$", validation_alias=AliasChoices("internet_access", "internetAccess")
    )

    @model_validator(mode="after")
    def _daily_budget(self):
        _check_daily_budget(self.study_hours_per_day, self.sleep_hours, self.social_media_hours)
        return self
