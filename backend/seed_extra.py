import random

from sqlalchemy import select

from app import risk
from app.database import SessionLocal
from app.ml import registry
from app.models import Assessment, Attendance, Course, Enrollment, StudentProfile, TeacherProfile, User
from app.security import hash_password

rng = random.Random(2026)

# (code, model course name, department, semester, has_lab). Names are ones the trained model knows.
COURSES = [
    ("CS-111", "Programming Fundamentals", "Computer Science", 1, True),
    ("CS-231", "Object Oriented Programming", "Computer Science", 3, True),
    ("CS-351", "Operating Systems", "Computer Science", 5, True),
    ("CS-471", "Deep Learning", "Computer Science", 7, True),
    ("SE-122", "Discrete Structures", "Software Engineering", 2, False),
    ("SE-242", "Software Design and Architecture", "Software Engineering", 4, False),
    ("SE-362", "Software Quality Assurance", "Software Engineering", 6, True),
    ("SE-482", "Software Project Management", "Software Engineering", 8, False),
    ("DS-113", "Linear Algebra", "Data Science", 1, False),
    ("DS-233", "Probability and Statistics", "Data Science", 3, False),
    ("DS-353", "Data Mining", "Data Science", 5, True),
    ("DS-473", "Big Data Analytics", "Data Science", 7, True),
    ("CY-124", "Computer Networks", "Cyber Security", 2, True),
    ("CY-244", "Information Security", "Cyber Security", 4, False),
    ("CY-364", "Ethical Hacking", "Cyber Security", 6, True),
    ("CY-484", "Digital Forensics", "Cyber Security", 8, True),
]

# (name, department, qualification, years); each teaches the next slice of COURSES below
TEACHERS = [
    ("Dr. Sadia Rehman", "Computer Science", "PhD", 11),
    ("Prof. Kamran Yousaf", "Software Engineering", "MS", 7),
    ("Dr. Hina Qureshi", "Data Science", "PhD", 9),
    ("Mr. Adeel Anwar", "Data Science", "MS", 4),
    ("Dr. Farah Naveed", "Cyber Security", "PhD", 13),
]
COURSES_PER_TEACHER = [4, 3, 3, 3, 3]

DEPARTMENTS = ["Computer Science", "Software Engineering", "Data Science", "Cyber Security"]
DEPT_CODE = {"Computer Science": "CS", "Software Engineering": "SE", "Data Science": "DS", "Cyber Security": "CY"}
SEMESTERS_OF = {"Computer Science": (1, 3, 5, 7), "Software Engineering": (2, 4, 6, 8),
                "Data Science": (1, 3, 5, 7), "Cyber Security": (2, 4, 6, 8)}

MALE = ["Ahmed", "Hassan", "Imran", "Junaid", "Kashif", "Luqman", "Moiz", "Nabeel", "Owais", "Qasim", "Rizwan",
        "Shahzaib", "Taimoor", "Umair", "Waqas", "Zeeshan", "Danish", "Fahad", "Ghazi", "Hammad", "Irfan", "Jawad",
        "Mubashir", "Salman", "Arslan"]
FEMALE = ["Aiman", "Bushra", "Dua", "Eman", "Fatima", "Gulnaz", "Hafsa", "Inaya", "Javeria", "Komal", "Lubna",
          "Mehwish", "Nimra", "Rabia", "Sidra", "Tooba", "Urooj", "Wajiha", "Zara", "Anum", "Bisma", "Cheema",
          "Hoorain", "Mahira", "Sehrish"]
LAST = ["Abbasi", "Baig", "Chaudhry", "Dar", "Farooqi", "Gillani", "Hashmi", "Javed", "Kazmi", "Lodhi", "Mirza",
        "Niazi", "Qureshi", "Rana", "Sheikh", "Tahir", "Usmani", "Virk", "Wani", "Yousuf", "Zaidi", "Bhatti"]

STUDENTS = 50
AT_RISK_EVERY = 5   # every 5th student -> 10 of 50 = 20%


def clip(value, lo, hi):
    return max(lo, min(hi, value))


def profile_for(at_risk: bool) -> dict:
    """Weak or strong record. The numbers are chosen so the model agrees with the label."""
    if at_risk:
        return dict(
            cgpa=rng.uniform(1.5, 2.2), backlogs=rng.randint(2, 4), attendance=rng.uniform(48, 64),
            quiz=rng.uniform(25, 42), assignment=rng.uniform(25, 42), midterm=rng.uniform(22, 40),
            study=rng.uniform(0.5, 1.3), social=rng.uniform(5.0, 7.5), sleep=rng.uniform(4.2, 5.8),
            lms=rng.randint(1, 4), support=rng.choice(["Low", "Low", "Medium"]),
            internet=rng.choice(["Poor", "Average"]),
        )
    return dict(
        cgpa=rng.uniform(3.0, 3.9), backlogs=0, attendance=rng.uniform(85, 97),
        quiz=rng.uniform(68, 92), assignment=rng.uniform(68, 94), midterm=rng.uniform(65, 92),
        study=rng.uniform(3.0, 6.0), social=rng.uniform(0.5, 2.2), sleep=rng.uniform(6.5, 8.3),
        lms=rng.randint(10, 22), support=rng.choice(["High", "Medium", "High"]),
        internet=rng.choice(["Good", "Good", "Average"]),
    )


def marks(center: float, count: int) -> list[float]:
    return [round(clip(center + rng.gauss(0, 4), 5, 100), 1) for _ in range(count)]


def add_user(db, name, email, role, password_hash):
    user = User(name=name, email=email, password_hash=password_hash, role=role)
    db.add(user)
    db.flush()
    return user


def main():
    db = SessionLocal()
    try:
        if db.scalar(select(User.id).where(User.email == "student.demo001@gmail.com")):
            print("The extra demo data is already in this database; nothing added.")
            return

        teacher_hash, student_hash = hash_password("teacher123"), hash_password("student123")
        taken_codes = set(db.scalars(select(Course.code)))
        taken_student_codes = set(db.scalars(select(StudentProfile.student_code)))

        teachers = []
        for name, department, qualification, years in TEACHERS:
            email = name.split(". ", 1)[1].lower().replace(" ", ".") + "@demo.com"
            user = add_user(db, name, email, "teacher", teacher_hash)
            db.add(TeacherProfile(user_id=user.id, department=department, qualification=qualification, experience=years))
            teachers.append(user)

        owners = [t for t, n in zip(teachers, COURSES_PER_TEACHER) for _ in range(n)]
        courses: list[Course] = []
        for (code, name, department, semester, has_lab), teacher in zip(COURSES, owners):
            if code in taken_codes:
                raise SystemExit(f"Course code {code} already exists - rename it in COURSES and run again.")
            course = Course(code=code, name=name, department=department, semester=semester,
                            credit_hours=4 if has_lab else 3, has_lab=has_lab, teacher_id=teacher.id)
            db.add(course)
            courses.append(course)
        db.flush()
        by_dept = {d: sorted((c for c in courses if c.department == d), key=lambda c: c.semester) for d in DEPARTMENTS}

        names = [(f, "Male") for f in MALE] + [(f, "Female") for f in FEMALE]
        rng.shuffle(names)
        used = set()
        slots = [(d, s) for d in DEPARTMENTS for s in SEMESTERS_OF[d]]  # 16 department / semester pairs

        for i in range(STUDENTS):
            department, semester = slots[i % len(slots)]
            first, gender = names[i]
            last = LAST[(i * 7 + 3) % len(LAST)]
            while (first, last) in used:
                last = LAST[(LAST.index(last) + 1) % len(LAST)]
            used.add((first, last))
            at_risk = i % AT_RISK_EVERY == 0
            p = profile_for(at_risk)

            user = add_user(db, f"{first} {last}", f"student.demo{i + 1:03d}@gmail.com", "student", student_hash)
            code = f"2026-{DEPT_CODE[department]}-{i + 1:03d}"
            if code in taken_student_codes:
                code = f"X-{code}"
            db.add(StudentProfile(
                user_id=user.id, student_code=code, department=department, semester=semester,
                age=clip(17 + semester // 2 + rng.randint(1, 2), 18, 25), gender=gender,
                previous_cgpa=round(p["cgpa"], 2), previous_backlogs=p["backlogs"],
                has_completed_behavioral_survey=True,
                study_hours_per_day=round(p["study"], 1), lms_logins_per_week=p["lms"],
                sleep_hours=round(p["sleep"], 1), social_media_hours=round(p["social"], 1),
                family_support=p["support"], parent_education=rng.choice(["Secondary", "Bachelor", "Master", "Higher"]),
                internet_access=p["internet"],
            ))

            mine = by_dept[department]
            home = next(c for c in mine if c.semester == semester)
            other = mine[mine.index(home) + 1] if mine.index(home) + 1 < len(mine) else mine[mine.index(home) - 1]
            for course in (home, other):
                db.add(Enrollment(student_id=user.id, course_id=course.id))
                quizzes, assignments = marks(p["quiz"], rng.randint(3, 4)), marks(p["assignment"], rng.randint(2, 3))
                db.add(Assessment(
                    student_id=user.id, course_id=course.id,
                    quiz_marks=quizzes, quiz_avg=round(sum(quizzes) / len(quizzes), 2),
                    assignment_marks=assignments, assignment_avg=round(sum(assignments) / len(assignments), 2),
                    midterm_marks=marks(p["midterm"], 1)[0],
                    lab_assignment_avg=marks(p["assignment"], 1)[0] if course.has_lab else None,
                    lab_mid_avg=marks(p["midterm"], 1)[0] if course.has_lab else None,
                ))
                total = rng.randint(30, 40)
                attended = round(total * clip(p["attendance"] + rng.gauss(0, 2), 30, 100) / 100)
                db.add(Attendance(student_id=user.id, course_id=course.id, total_classes=total, attended_classes=attended))

        db.commit()
        report(db)
    finally:
        db.close()


def report(db):
    """What the active model says about the new students."""
    registry.load_all()
    ids = list(db.scalars(select(User.id).where(User.email.like("student.demo%@gmail.com")).order_by(User.id)))
    summary = risk.risk_summary(db, ids)
    flagged = [sid for sid in ids if summary.get(sid, {}).get("risk_status") == "At Risk"]
    expected = {sid for i, sid in enumerate(ids) if i % AT_RISK_EVERY == 0}
    print(f"Added {len(TEACHERS)} teachers, {len(COURSES)} courses, {len(ids)} students.")
    print(f"Model: {len(flagged)} At Risk, {len(ids) - len(flagged)} On Track "
          f"({len(flagged) / len(ids):.0%} at risk); {len(expected & set(flagged))} of {len(expected)} intended at-risk students flagged.")
    off = sorted(set(flagged) ^ expected)
    if off:
        names = {u.id: u.name for u in db.scalars(select(User).where(User.id.in_(off)))}
        print("Disagree with the intended label:", ", ".join(f"{names[s]} ({summary[s]['risk_probability']:.0%})" for s in off))


if __name__ == "__main__":
    main()
