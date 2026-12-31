"""Load demo data:  python seed.py [--reset]

Creates the demo logins plus a small university (2 teachers, 5 courses, 25 students) with
marks and attendance, so every role and the teacher-scoping rule can be tried straight away.

Built-in scenarios:
  * Artificial Intelligence: the midterm has NOT been held yet (stored as NULL, not 0), so it is
    evaluated at Stage 2 (mid-quarter) - the missing exam is withheld from the model, never estimated.
  * newstudent@gmail.com is enrolled in Software Engineering with no marks or attendance yet -> Stage 1
    (pre-semester); in Machine Learning they have quizzes/assignments but no midterm -> Stage 2.
  * Areeba Fatima reports 7 study hours a day with 3 backlogs; the report is used as entered.
  * newstudent@gmail.com has not done the onboarding survey yet (the survey pop-up appears on login).
Run `alembic upgrade head` first.
"""

import random
import sys

from sqlalchemy import select

from app.database import Base, SessionLocal, engine
from app.models import (
    Assessment, Attendance, Course, Enrollment, StudentProfile, Subject, TeacherProfile, User,
)
from app.security import hash_password

rng = random.Random(42)


def clip(value, lo, hi):
    return max(lo, min(hi, value))


def add_user(db, name, email, password, role):
    user = User(name=name, email=email, password_hash=hash_password(password), role=role)
    db.add(user)
    db.flush()
    return user


def main(reset: bool):
    db = SessionLocal()
    try:
        if db.scalar(select(User.id).limit(1)):
            if not reset:
                print("Database already has users. Re-run with --reset to wipe and reseed.")
                return
            for table in reversed(Base.metadata.sorted_tables):
                db.execute(table.delete())
            db.commit()

        add_user(db, "Admin", "admin@demo.com", "admin123", "admin")

        t1 = add_user(db, "Dr. Ayesha Khan", "teacher@demo.com", "teacher123", "teacher")
        t2 = add_user(db, "Prof. Imran Shah", "teacher2@demo.com", "teacher123", "teacher")
        db.add_all([
            TeacherProfile(user_id=t1.id, department="Computer Science", qualification="PhD", experience=8),
            TeacherProfile(user_id=t2.id, department="Software Engineering", qualification="MS", experience=5),
        ])

        # Course names must be ones the trained model knows (see app/ml.py).
        courses = {
            "ml": Course(code="CS-301", name="Machine Learning", department="Computer Science", semester=6,
                         credit_hours=3, has_lab=True, teacher_id=t1.id),
            "ai": Course(code="CS-302", name="Artificial Intelligence", department="Computer Science", semester=6,
                         credit_hours=3, has_lab=False, teacher_id=t1.id),
            "se": Course(code="SE-201", name="Software Engineering", department="Software Engineering", semester=4,
                         credit_hours=3, has_lab=False, teacher_id=t2.id),
            "db": Course(code="SE-202", name="Database Systems", department="Software Engineering", semester=4,
                         credit_hours=4, has_lab=True, teacher_id=t2.id),
            "ds": Course(code="DS-101", name="Data Structures", department="Data Science", semester=2,
                         credit_hours=3, has_lab=True, teacher_id=None),  # unassigned
        }
        db.add_all(courses.values())
        db.flush()
        db.add_all([
            Subject(code="ML-A", name="Supervised Learning", course_id=courses["ml"].id, semester=6),
            Subject(code="ML-B", name="Neural Networks", course_id=courses["ml"].id, semester=6),
            Subject(code="DB-A", name="Relational Modelling", course_id=courses["db"].id, semester=4),
        ])

        # (name, email, department, semester, ability 0..1, courses)
        cs_names = ["Ali Raza", "Sara Malik", "Hamza Tariq", "Zainab Noor", "Bilal Ahmed", "Maryam Iqbal",
                    "Usman Ghani", "Hira Saeed", "Daniyal Khan", "Areeba Fatima", "Talha Mehmood", "Noor Ul Ain"]
        se_names = ["Faizan Ali", "Ayesha Siddiqui", "Rehan Butt", "Kinza Aslam", "Saad Hussain", "Mahnoor Zafar",
                    "Omar Farooq", "Laiba Shahid", "Yasir Mahmood", "Iqra Nadeem", "Haris Javed", "Sana Rauf"]
        students = []
        for i, name in enumerate(cs_names):
            ability = {0: 0.72, 2: 0.08}.get(i, rng.random())
            enrolled = ["ml", "ai"] + (["db"] if i == 0 else [])  # Ali also sits a teacher-2 course
            students.append((name, "Computer Science", 6, ability, enrolled))
        for i, name in enumerate(se_names):
            ability = {3: 0.12}.get(i, rng.random())
            enrolled = ["se", "db"] + (["ml"] if i == 1 else [])  # one SE student also sits teacher-1's ML
            students.append((name, "Software Engineering", 4, ability, enrolled))

        for idx, (name, dept, sem, ability, enrolled) in enumerate(students):
            email = "student@gmail.com" if idx == 0 else f"{name.lower().replace(' ', '.')}@gmail.com"
            user = add_user(db, name, email, "student123", "student")
            db.add(StudentProfile(
                user_id=user.id, department=dept, semester=sem,
                age=rng.randint(19, 24), gender=rng.choice(["Male", "Female"]),
                previous_cgpa=round(clip(1.5 + ability * 2.3 + rng.gauss(0, 0.2), 1.4, 4.0), 2),
                previous_backlogs=int(clip(round((1 - ability) * 3 + rng.gauss(0, 0.5)), 0, 4)),
                student_code=f"{'CS' if dept == 'Computer Science' else 'SE'}-{sem}{idx + 1:03d}",
                has_completed_behavioral_survey=True,
                study_hours_per_day=round(clip(1 + ability * 5 + rng.gauss(0, 0.7), 0.5, 8), 1),
                lms_logins_per_week=round(clip(3 + ability * 14 + rng.gauss(0, 2), 1, 40)),
                sleep_hours=round(clip(rng.gauss(6.8, 1), 4, 9), 1),
                social_media_hours=round(clip(4.5 - ability * 3 + rng.gauss(0, 0.8), 0.3, 8), 1),
                family_support=rng.choice(["Low", "Medium", "High"]),
                parent_education=rng.choice(["Primary", "Secondary", "Bachelor", "Master"]),
                internet_access=rng.choice(["Poor", "Average", "Good"]),
            ))
            for key in enrolled:
                course = courses[key]
                db.add(Enrollment(student_id=user.id, course_id=course.id))

                def mark():
                    return round(clip(28 + ability * 66 + rng.gauss(0, 7), 5, 100), 1)

                db.add(Assessment(
                    student_id=user.id, course_id=course.id,
                    quiz_avg=mark(), assignment_avg=mark(),
                    # AI's midterm has not taken place yet: NULL means "not conducted", never 0
                    midterm_marks=None if key == "ai" else mark(),
                    lab_assignment_avg=mark() if course.has_lab else None,
                    lab_mid_avg=mark() if course.has_lab and key != "ai" else None,
                ))
                total = 40
                attended = round(total * clip(0.42 + ability * 0.55 + rng.gauss(0, 0.05), 0.3, 1.0))
                db.add(Attendance(student_id=user.id, course_id=course.id,
                                  total_classes=total, attended_classes=attended))

        # A student who reports heavy study time despite a weak record: used as entered, like everyone else.
        areeba = db.scalar(select(User).where(User.name == "Areeba Fatima"))
        liar = db.get(StudentProfile, areeba.id)
        liar.study_hours_per_day, liar.previous_backlogs, liar.previous_cgpa = 7.0, 3, 1.9
        liar.sleep_hours, liar.social_media_hours = 6.0, 3.0

        # A brand-new student: no survey answers yet, so the onboarding pop-up appears on first login.
        newbie = add_user(db, "Nadia Hussain", "newstudent@gmail.com", "student123", "student")
        db.add(StudentProfile(user_id=newbie.id, student_code="CS-6099", department="Computer Science",
                              semester=6, previous_cgpa=3.0, previous_backlogs=0,
                              has_completed_behavioral_survey=False))
        db.add(Enrollment(student_id=newbie.id, course_id=courses["ml"].id))
        db.add(Enrollment(student_id=newbie.id, course_id=courses["se"].id))  # nothing recorded yet -> Stage 1
        db.add(Assessment(student_id=newbie.id, course_id=courses["ml"].id, quiz_avg=64.0, assignment_avg=71.0,
                          midterm_marks=None, lab_assignment_avg=None, lab_mid_avg=None))
        db.add(Attendance(student_id=newbie.id, course_id=courses["ml"].id, total_classes=12, attended_classes=11))

        db.commit()
        print("Seeded. Demo logins:")
        print("  admin@demo.com    / admin123")
        print("  teacher@demo.com  / teacher123   (teaches Machine Learning, Artificial Intelligence)")
        print("  teacher2@demo.com / teacher123   (teaches Software Engineering, Database Systems)")
        print("  student@gmail.com  / student123   (Ali Raza)")
        print("  newstudent@gmail.com / student123 (new student: shows the onboarding survey)")
    finally:
        db.close()


if __name__ == "__main__":
    main(reset="--reset" in sys.argv)
