"""Bulk upload from Excel / CSV. Roles stay separate:

  admin    - students and the courses they take
  teacher  - marks and attendance of their OWN courses

Every upload is first checked without saving anything (`commit=false`). Saving is all-or-nothing: if any row has
an error, nothing is written. A blank cell never changes what is already recorded and is never read as 0.
"""

import os
import re
import secrets
from concurrent.futures import ThreadPoolExecutor

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from openpyxl import Workbook
from pydantic import ValidationError
from sqlalchemy import Integer, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .. import access, spreadsheet
from ..database import get_db
from ..models import Assessment, Attendance, AttendanceSession, Course, Enrollment, StudentProfile, User
from ..schemas import StudentCreate, StudentUpdate
from ..security import hash_password, require_roles
from .students import PROFILE_FIELDS

router = APIRouter(prefix="/api/imports", tags=["imports"])

admin_only = require_roles("admin")
teacher_only = require_roles("teacher")

MAX_STUDENTS = 500
MAX_CLASSES = 1000
MAX_NUMBERED = 20  # quizzes / assignments per course

# Temporary passwords are typed by hand and read from a spreadsheet: no look-alike characters, no punctuation
# (a leading "-" or "=" would be treated as a formula), and always starting with a letter.
LETTERS = "abcdefghijkmnpqrstuvwxyzABCDEFGHJKLMNPQRSTUVWXYZ"


def _temporary_password() -> str:
    return secrets.choice(LETTERS) + "".join(secrets.choice(LETTERS + "23456789") for _ in range(11))


def _columns(header: list[str], aliases: dict[str, str]) -> tuple[dict[str, int], list[str]]:
    """{field: column index} for the recognised headings, plus the headings that will be ignored."""
    found, ignored = {}, []
    for index, title in enumerate(header):
        field = aliases.get(spreadsheet.normal_header(title))
        if field and field not in found:
            found[field] = index
        elif title:
            ignored.append(title)
    return found, ignored


def _row_result(number: int, code: str = "", name: str = "") -> dict:
    return {"row": number, "studentCode": code, "name": name, "action": "unchanged",
            "details": [], "errors": [], "warnings": []}


def _report(rows: list[dict], ignored: list[str], committed: bool, notes: list[str] = (), credentials=()) -> dict:
    for r in rows:
        if r["errors"]:
            r["action"] = "error"
    summary = {action: sum(r["action"] == action for r in rows) for action in ("create", "update", "unchanged", "error")}
    return {"committed": committed, "rows": rows, "summary": {**summary, "total": len(rows)},
            "ignoredColumns": ignored, "notes": list(notes), "credentials": list(credentials)}


def _refuse_if_errors(rows: list[dict]) -> None:
    bad = sum(bool(r["errors"]) for r in rows)
    if bad:
        raise HTTPException(422, f"{bad} row(s) have errors. Nothing was saved - fix the file and upload it again.")


# ============================================================ students (admin)
# heading in the template -> (field, accepted spellings)
STUDENT_COLUMNS = {
    "Student ID": ("studentCode", ["studentid", "studentcode", "rollno", "rollnumber", "regno", "registrationno"]),
    "Name": ("name", ["name", "studentname", "fullname"]),
    "Email": ("email", ["email", "emailaddress"]),
    "Department": ("department", ["department", "program"]),
    "Semester": ("semester", ["semester"]),
    "CGPA": ("cgpa", ["cgpa", "previouscgpa", "initialcgpa"]),
    "Backlogs": ("backlogs", ["backlogs", "previousbacklogs"]),
    "Age": ("age", ["age"]),
    "Gender": ("gender", ["gender"]),
    "Course Codes": ("courses", ["coursecodes", "coursecode", "courses"]),
}
STUDENT_ALIASES = {alias: field for field, aliases in STUDENT_COLUMNS.values() for alias in aliases}
FIELD_TITLES = {field: title for title, (field, _) in STUDENT_COLUMNS.items()}
GENDERS = {"m": "Male", "male": "Male", "f": "Female", "female": "Female"}
REQUIRED_FOR_NEW = ("name", "email", "department", "semester")


@router.get("/students/template")
def student_template(_: User = Depends(admin_only), db: Session = Depends(get_db)):
    workbook = Workbook()
    spreadsheet.add_sheet(workbook, "Students", list(STUDENT_COLUMNS), widths=[18, 26, 30, 22, 10, 8, 9, 6, 9, 34])
    courses = db.scalars(select(Course).order_by(Course.code)).all()
    spreadsheet.add_sheet(workbook, "Courses", ["Course Code", "Course Name", "Department", "Semester"],
                          [[c.code, c.name, c.department, c.semester] for c in courses], [14, 34, 24, 10])
    spreadsheet.add_sheet(workbook, "How to use", ["Instructions"], [
        ["Fill one student per row on the 'Students' sheet."],
        ["New students need: Student ID, Name, Email, Department and Semester."],
        ["A Student ID that already exists updates that student. Blank cells are left as they are."],
        ["Course Codes: one or more codes from the 'Courses' sheet, separated by commas, e.g. CS-111, CS-231."],
        ["Uploading only ever adds courses. Remove a course on the Enrollments page or in Edit Student."],
        ["Marks and attendance are uploaded by each course's teacher."],
        [f"At most {MAX_STUDENTS} students per file."],
    ], [100])
    return spreadsheet.download(workbook, "students_template.xlsx")


def _validation_messages(error: ValidationError) -> list[str]:
    out = []
    for e in error.errors():
        field = str(e["loc"][0]) if e["loc"] else ""
        out.append(f"{FIELD_TITLES.get(field, field)}: {e['msg']}")
    return out


def _check_students(db: Session, table: list[tuple[int, list[str]]]):
    """-> (row reports, ignored headings, planned changes). Reads only."""
    header = table[0][1]
    columns, ignored = _columns(header, STUDENT_ALIASES)
    if "studentCode" not in columns:
        raise HTTPException(400, "The first row must have a 'Student ID' column. Download the template to start from.")
    if len(table) == 1:
        raise HTTPException(400, "The file has headings but no students.")

    users = {u.id: u for u in db.scalars(select(User))}
    email_owner = {u.email.lower(): u.id for u in users.values()}
    profiles = db.scalars(select(StudentProfile)).all()
    by_code = {p.student_code.lower(): p for p in profiles if p.student_code}
    courses = db.scalars(select(Course)).all()
    by_course_code = {c.code.lower(): c for c in courses}
    departments = {d.lower(): d for d in [c.department for c in courses] + [p.department for p in profiles] if d}
    enrolled: dict[int, set[int]] = {}
    for sid, cid in db.execute(select(Enrollment.student_id, Enrollment.course_id)):
        enrolled.setdefault(sid, set()).add(cid)

    reports, plans = [], []
    seen_codes: dict[str, int] = {}
    seen_emails: dict[str, int] = {}
    for number, row in table[1:]:
        values = {field: row[i].strip() for field, i in columns.items() if i < len(row) and row[i].strip()}
        code = values.get("studentCode", "")
        report = _row_result(number, code, values.get("name", ""))
        reports.append(report)
        errors, warnings = report["errors"], report["warnings"]
        if not code:
            errors.append("Student ID is missing.")
            continue
        if code.lower() in seen_codes:
            errors.append(f"This Student ID is already on row {seen_codes[code.lower()]}.")
            continue
        seen_codes[code.lower()] = number

        profile = by_code.get(code.lower())
        user = users.get(profile.user_id) if profile else None
        report["name"] = values.get("name") or (user.name if user else "")

        if "email" in values:
            email = values["email"] = values["email"].lower()
            if email in seen_emails:
                errors.append(f"This email is already on row {seen_emails[email]}.")
            seen_emails.setdefault(email, number)
            owner = email_owner.get(email)
            if owner is not None and (user is None or owner != user.id):
                errors.append("This email already belongs to another account.")
        if "gender" in values:
            values["gender"] = GENDERS.get(values["gender"].lower(), values["gender"])
        if "department" in values:
            known = departments.get(values["department"].lower())
            if known:
                values["department"] = known
            else:
                warnings.append(f"New department '{values['department']}' - check the spelling.")

        # ---- courses (only ever added)
        wanted = []
        for text in re.split(r"[,;|\n]+", values.pop("courses", "")):
            if not text.strip():
                continue
            course = by_course_code.get(text.strip().lower())
            if course is None:
                errors.append(f"There is no course with code '{text.strip()}'.")
            elif course not in wanted:
                wanted.append(course)
        have = enrolled.get(user.id, set()) if user else set()
        add = [c for c in wanted if c.id not in have]
        warnings.extend(f"{c.code} has no teacher assigned yet." for c in add if c.teacher_id is None)

        # ---- the same rules as the Add / Edit Student form
        fields = {k: v for k, v in values.items() if k != "studentCode"}
        if profile is None:
            missing = [FIELD_TITLES[f] for f in REQUIRED_FOR_NEW if f not in fields]
            if missing:
                errors.append(f"A new student needs: {', '.join(missing)}.")
                continue
        try:
            body = StudentCreate(studentCode=code, **fields) if profile is None else StudentUpdate(**fields)
        except ValidationError as error:
            errors.extend(_validation_messages(error))
            continue
        if errors:
            continue

        if profile is None:
            report["action"] = "create"
            report["details"].append("New student")
            # Show everything that will be saved, so the admin can check it before saving.
            shown = [("email", body.email.lower())] + [(f, getattr(body, f)) for f in
                     ("department", "semester", "cgpa", "backlogs", "age", "gender")]
            report["details"].append(" · ".join(
                f"{FIELD_TITLES[f]}: {'—' if v is None else v}" for f, v in shown))
            if body.cgpa is None:
                warnings.append("No CGPA: there is no prediction until marks or attendance are recorded.")
            if not add:
                warnings.append("No course codes: this student will not appear to any teacher.")
            changed = set(body.model_fields_set)
        else:
            changed = set()
            for field in body.model_fields_set:
                current = user.name if field == "name" else user.email if field == "email" else getattr(
                    profile, PROFILE_FIELDS[field])
                new = getattr(body, field)
                if new is not None and new != current:
                    changed.add(field)
                    report["details"].append(f"{FIELD_TITLES[field]}: {current if current is not None else '—'} → {new}")
            if changed or add:
                report["action"] = "update"
        if add:
            report["details"].append("Add course(s): " + ", ".join(c.code for c in add))
        if report["action"] != "unchanged":
            plans.append({"report": report, "body": body, "changed": changed, "user": user, "profile": profile, "add": add})
    return reports, ignored, plans


@router.post("/students")
def import_students(file: UploadFile = File(...), commit: bool = Form(False),
                    _: User = Depends(admin_only), db: Session = Depends(get_db)):
    """`commit=false` checks the file and reports what would happen. `commit=true` saves it. New accounts get a
    temporary password, returned once in `credentials`."""
    table = spreadsheet.read_upload(file, MAX_STUDENTS, "Students")
    reports, ignored, plans = _check_students(db, table)
    notes = []
    if ignored:
        notes.append("Marks and attendance are not read here: each course's teacher uploads them.")
    if not commit:
        return _report(reports, ignored, False, notes)
    _refuse_if_errors(reports)

    new = [p for p in plans if p["user"] is None]
    passwords = [_temporary_password() for _ in new]
    with ThreadPoolExecutor(max_workers=os.cpu_count() or 4) as pool:  # bcrypt is slow on purpose
        hashes = list(pool.map(hash_password, passwords))

    credentials = []
    try:
        for plan, password, hashed in zip(new, passwords, hashes):
            body = plan["body"]
            user = User(name=body.name, email=body.email.lower(), role="student", password_hash=hashed)
            db.add(user)
            db.flush()
            profile = StudentProfile(user_id=user.id, previous_backlogs=0)
            db.add(profile)
            plan["user"], plan["profile"] = user, profile
            credentials.append({"studentCode": body.studentCode, "name": user.name, "email": user.email,
                                "temporaryPassword": password})
        for plan in plans:
            body, user, profile = plan["body"], plan["user"], plan["profile"]
            if "name" in plan["changed"]:
                user.name = body.name
            if "email" in plan["changed"]:
                user.email = body.email.lower()
            for field in plan["changed"] & PROFILE_FIELDS.keys():
                value = getattr(body, field)
                if value is not None:
                    setattr(profile, PROFILE_FIELDS[field], value)
            db.add_all(Enrollment(student_id=user.id, course_id=c.id) for c in plan["add"])
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "The data changed while uploading. Nothing was saved - check the file again.")
    return _report(reports, ignored, True, notes, credentials)


# ============================================================ marks and attendance (teacher)
SINGLE_MARKS = {  # column attribute -> (heading, accepted spellings, needs a lab)
    "midterm_marks": ("Midterm", ["midterm", "midtermmarks", "mid"], False),
    "lab_assignment_avg": ("Lab Assignment", ["labassignment", "labassignmentavg", "labassignmentaverage"], True),
    "lab_mid_avg": ("Lab Mid", ["labmid", "labmidmarks", "labmidterm"], True),
}
LISTED = {"quiz": ("Quiz", "quiz_avg", "quiz_marks"), "assignment": ("Assignment", "assignment_avg", "assignment_marks")}
ID_ALIASES = ["studentid", "studentcode", "rollno", "rollnumber", "regno", "registrationno"]
COURSE_ALIASES = {
    **{a: "studentCode" for a in ID_ALIASES},
    "email": "email", "emailaddress": "email",
    "name": "name", "studentname": "name",
    "totalclasses": "total", "classesheld": "total",
    "attendedclasses": "attended", "classesattended": "attended",
    **{alias: column for column, (_, aliases, _lab) in SINGLE_MARKS.items() for alias in aliases},
    **{f"{kind}{n}": f"{kind}{n}" for kind in LISTED for n in range(1, MAX_NUMBERED + 1)},
}


def _own_course(db: Session, user: User, course_id: int) -> Course:
    course = db.get(Course, course_id)
    if course is None:
        raise HTTPException(404, "Course not found.")
    access.ensure_course_manager(user, course)
    return course


def _course_data(db: Session, course_id: int):
    students = db.execute(
        select(User.id, User.name, User.email, StudentProfile.student_code)
        .join(Enrollment, Enrollment.student_id == User.id)
        .outerjoin(StudentProfile, StudentProfile.user_id == User.id)
        .where(Enrollment.course_id == course_id)
        .order_by(User.name)
    ).all()
    marks = {a.student_id: a for a in db.scalars(select(Assessment).where(Assessment.course_id == course_id))}
    attendance = {a.student_id: a for a in db.scalars(select(Attendance).where(Attendance.course_id == course_id))}
    return students, marks, attendance


def _marks_list(record: Assessment | None, kind: str) -> list[float]:
    """The individual quiz / assignment marks. A record saved as a plain average counts as one mark."""
    if record is None:
        return []
    _, average_column, list_column = LISTED[kind]
    stored = getattr(record, list_column)
    if stored:
        return list(stored)
    average = getattr(record, average_column)
    return [] if average is None else [average]


@router.get("/courses/{course_id}/template")
def course_template(course_id: int, user: User = Depends(teacher_only), db: Session = Depends(get_db)):
    """The course's roster, filled in with what is already recorded."""
    course = _own_course(db, user, course_id)
    students, marks, attendance = _course_data(db, course_id)
    counts = {kind: min(MAX_NUMBERED, max([3] + [len(_marks_list(marks.get(s.id), kind)) + 1 for s in students]))
              for kind in LISTED}
    singles = [column for column, (_, _, lab) in SINGLE_MARKS.items() if course.has_lab or not lab]

    header = ["Student ID", "Name"]
    for kind, (title, _, _) in LISTED.items():
        header += [f"{title} {n}" for n in range(1, counts[kind] + 1)]
    header += [SINGLE_MARKS[c][0] for c in singles] + ["Total Classes", "Attended Classes"]

    rows = []
    for s in students:
        record, present = marks.get(s.id), attendance.get(s.id)
        row = [s.student_code or s.email, s.name]
        for kind in LISTED:
            values = _marks_list(record, kind)
            row += [values[n] if n < len(values) else None for n in range(counts[kind])]
        row += [getattr(record, c) if record else None for c in singles]
        row += [present.total_classes, present.attended_classes] if present else [None, None]
        rows.append(row)

    workbook = Workbook()
    spreadsheet.add_sheet(workbook, "Marks", header, rows, [18, 26] + [13] * (len(header) - 2))
    spreadsheet.add_sheet(workbook, "How to use", ["Instructions"], [
        [f"Marks and attendance for {course.code} {course.name}."],
        ["Marks are percentages from 0 to 100. Leave a cell blank if the assessment has not been held."],
        ["A blank cell never changes or erases what is already saved."],
        [f"More quizzes or assignments: add a column such as 'Quiz {counts['quiz'] + 1}'. Fill them in order."],
        ["Total Classes and Attended Classes are running totals for the whole course; fill in both."],
    ], [100])
    return spreadsheet.download(workbook, f"{course.code}_marks_attendance.xlsx")


def _number(text: str, title: str, errors: list[str]) -> float | None:
    try:
        value = float(text.rstrip("% "))
    except ValueError:
        errors.append(f"{title}: '{text}' is not a number (leave it blank if not held).")
        return None
    if not 0 <= value <= 100:  # also refuses nan
        errors.append(f"{title}: {text} is not between 0 and 100.")
        return None
    return value


def _count(text: str, title: str, errors: list[str]) -> int | None:
    if not re.fullmatch(r"\d{1,4}", text) or int(text) > MAX_CLASSES:
        errors.append(f"{title}: '{text}' is not a whole number of classes.")
        return None
    return int(text)


def _check_course(db: Session, course: Course, table: list[tuple[int, list[str]]]):
    columns, ignored = _columns(table[0][1], COURSE_ALIASES)
    if "studentCode" not in columns and "email" not in columns:
        raise HTTPException(400, "The first row must have a 'Student ID' (or 'Email') column. Download the template to start from.")
    if len(table) == 1:
        raise HTTPException(400, "The file has headings but no students.")
    if not set(columns) - {"studentCode", "email", "name"}:
        raise HTTPException(400, "The file has no marks or attendance columns. Download the template to start from.")

    students, marks, attendance = _course_data(db, course.id)
    by_code = {s.student_code.lower(): s for s in students if s.student_code}
    by_email = {s.email.lower(): s for s in students}
    logged = {sid: (n, int(present or 0)) for sid, n, present in db.execute(
        select(AttendanceSession.student_id, func.count(), func.sum(AttendanceSession.present.cast(Integer)))
        .where(AttendanceSession.course_id == course.id)
        .group_by(AttendanceSession.student_id))}

    reports, plans = [], []
    seen: dict[int, int] = {}
    for number, row in table[1:]:
        values = {field: row[i].strip() for field, i in columns.items() if i < len(row) and row[i].strip()}
        key = values.get("studentCode") or values.get("email") or ""
        report = _row_result(number, key, values.get("name", ""))
        reports.append(report)
        errors, details = report["errors"], report["details"]

        student = by_code.get(key.lower()) or by_email.get(key.lower()) or by_email.get(values.get("email", "").lower())
        if student is None:
            errors.append(f"'{key or '(blank)'}' is not a student enrolled in this course.")
            continue
        report["name"] = student.name
        if student.id in seen:
            errors.append(f"This student is already on row {seen[student.id]}.")
            continue
        seen[student.id] = number
        record = marks.get(student.id)
        changes: dict[str, object] = {}

        for kind, (title, average_column, list_column) in LISTED.items():
            current = _marks_list(record, kind)
            updated = list(current)
            for n in range(1, MAX_NUMBERED + 1):
                text = values.get(f"{kind}{n}")
                if text is None:
                    continue
                value = _number(text, f"{title} {n}", errors)
                if value is None:
                    continue
                if n > len(updated) + 1:
                    errors.append(f"{title} {n}: fill in {title} {len(updated) + 1} first.")
                    continue
                before = updated[n - 1] if n <= len(updated) else None
                if before is None:
                    updated.append(value)
                else:
                    updated[n - 1] = value
                if before != value:
                    details.append(f"{title} {n}: {'—' if before is None else f'{before:g}'} → {value:g}")
            if updated != current:
                changes[list_column] = updated
                changes[average_column] = round(sum(updated) / len(updated), 2)

        for column, (title, _, needs_lab) in SINGLE_MARKS.items():
            text = values.get(column)
            if text is None:
                continue
            if needs_lab and not course.has_lab:
                errors.append(f"{title}: this course has no lab.")
                continue
            value = _number(text, title, errors)
            before = getattr(record, column) if record else None
            if value is not None and value != before:
                changes[column] = value
                details.append(f"{title}: {'—' if before is None else f'{before:g}'} → {value:g}")

        new_attendance = None
        if "total" in values or "attended" in values:
            if not ("total" in values and "attended" in values):
                errors.append("Fill in both Total Classes and Attended Classes.")
            else:
                total = _count(values["total"], "Total Classes", errors)
                attended = _count(values["attended"], "Attended Classes", errors)
                current = attendance.get(student.id)
                if total is not None and attended is not None and (
                        current is None or (total, attended) != (current.total_classes, current.attended_classes)):
                    classes, present = logged.get(student.id, (0, 0))
                    if total < 1:
                        errors.append("Total Classes must be at least 1.")
                    elif attended > total:
                        errors.append("Attended Classes cannot be more than Total Classes.")
                    elif attended < present or total - attended < classes - present:
                        errors.append(f"{classes} class(es) are already recorded by date ({present} present, "
                                      f"{classes - present} absent); the totals must include them.")
                    else:
                        new_attendance = (total, attended)
                        before = f"{current.attended_classes}/{current.total_classes}" if current else "—"
                        details.append(f"Attendance: {before} → {attended}/{total}")

        if not errors and (changes or new_attendance):
            report["action"] = "update"
            plans.append((student.id, changes, new_attendance))

    missing = [s.name for s in students if s.id not in seen]
    notes = []
    if missing:
        shown = ", ".join(missing[:5]) + (f" and {len(missing) - 5} more" if len(missing) > 5 else "")
        notes.append(f"{len(missing)} enrolled student(s) are not in the file and will not change: {shown}.")
    return reports, ignored, plans, notes, marks, attendance


@router.post("/courses/{course_id}")
def import_course(course_id: int, file: UploadFile = File(...), commit: bool = Form(False),
                  user: User = Depends(teacher_only), db: Session = Depends(get_db)):
    """Marks and attendance totals for one of the teacher's own courses. `commit=false` only checks the file."""
    course = _own_course(db, user, course_id)
    table = spreadsheet.read_upload(file, MAX_STUDENTS, "Marks")
    reports, ignored, plans, notes, marks, attendance = _check_course(db, course, table)
    if not commit:
        return _report(reports, ignored, False, notes)
    _refuse_if_errors(reports)

    for student_id, changes, new_attendance in plans:
        if changes:
            record = marks.get(student_id)
            if record is None:
                record = marks[student_id] = Assessment(student_id=student_id, course_id=course.id)
                db.add(record)
            for column, value in changes.items():
                setattr(record, column, value)
        if new_attendance:
            record = attendance.get(student_id)
            if record is None:
                record = Attendance(student_id=student_id, course_id=course.id, total_classes=0, attended_classes=0)
                db.add(record)
            record.total_classes, record.attended_classes = new_attendance
    db.commit()
    return _report(reports, ignored, True, notes)
