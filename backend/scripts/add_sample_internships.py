"""Add 15 SAMPLE internships in Abbottabad, for demonstrations:

    cd backend
    .venv\\Scripts\\python scripts\\add_sample_internships.py

The companies are made up and every listing says it is a sample, so nobody mistakes it for a real offer.
Running it again adds nothing that is already there. Delete or edit them on the admin Placements page.
"""

import datetime as dt
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sqlalchemy import select  # noqa: E402

from app.database import SessionLocal  # noqa: E402
from app.models import InternshipOpportunity, StudentProfile, User  # noqa: E402
from app.placement import ineligibility_reasons  # noqa: E402
from app.schemas import OpportunityBody  # noqa: E402

NOTE = "\n\nSample listing for demonstration only - not a real offer."
CS, SE, DS, CY = "Computer Science", "Software Engineering", "Data Science", "Cyber Security"

# (title, company, description, work mode, duration, stipend, deadline, min CGPA, max backlogs, min semester, departments)
INTERNSHIPS = [
    ("Frontend Web Developer Intern", "Pine Ridge Software",
     "Build responsive pages with React, HTML and CSS alongside the product team.",
     "hybrid", "8 weeks", "PKR 20,000 / month", "2027-01-31", 2.5, 2, 3, [CS, SE]),
    ("Backend Developer Intern (Python)", "Cedar Labs",
     "Develop and test REST APIs with Python, FastAPI and SQL.",
     "onsite", "3 months", "PKR 25,000 / month", "2027-02-15", 2.8, 1, 5, [CS, SE]),
    ("Mobile App Developer Intern", "Hilltop Apps",
     "Work on a Flutter app: screens, API integration and bug fixing.",
     "onsite", "10 weeks", "PKR 22,000 / month", "2027-02-28", 2.7, 2, 4, [CS, SE]),
    ("Data Analyst Intern", "Valley Insights",
     "Clean data sets, write SQL queries and build dashboards for clients.",
     "hybrid", "2 months", "PKR 18,000 / month", "2027-01-20", 3.0, 1, 5, [DS, CS]),
    ("Machine Learning Intern", "Summit AI Studio",
     "Prepare training data, run experiments with scikit-learn and report the results.",
     "onsite", "3 months", "PKR 30,000 / month", "2027-03-15", 3.3, 0, 6, [DS, CS]),
    ("Cyber Security Analyst Intern", "Fortline Security",
     "Help with vulnerability assessments and write remediation reports under supervision.",
     "onsite", "3 months", "PKR 25,000 / month", "2027-02-20", 2.8, 1, 5, [CY]),
    ("SOC Monitoring Intern", "Nightwatch Networks",
     "Watch security alerts, triage incidents and keep the incident log.",
     "onsite", "6 months", "PKR 20,000 / month", "2027-03-31", 2.5, 2, 4, [CY, CS]),
    ("Software QA Intern", "Maple Quality Works",
     "Write test cases, run manual and automated tests and report defects clearly.",
     "hybrid", "8 weeks", "PKR 15,000 / month", "2027-01-15", 2.0, 3, 3, []),
    ("UI/UX Design Intern", "Blue Pine Studio",
     "Sketch wireframes and prototypes and test them with users. Share a portfolio if you have one.",
     "hybrid", "6 weeks", "PKR 15,000 / month", "2027-02-10", None, None, 2, []),
    ("DevOps and Cloud Intern", "Ridgeway Cloud",
     "Support build pipelines, containers and cloud monitoring.",
     "remote", "3 months", "PKR 28,000 / month", "2027-03-20", 3.0, 1, 6, [CS, SE, CY]),
    ("Database Administration Intern", "Stonebridge Data",
     "Assist with database design, backups and query tuning.",
     "onsite", "10 weeks", "PKR 20,000 / month", "2027-03-05", 2.6, 2, 4, [CS, SE, DS]),
    ("Network Support Intern", "Highland Connect",
     "Set up and troubleshoot office networks with the support engineers.",
     "onsite", "2 months", "PKR 15,000 / month", "2027-04-10", 2.2, 3, 3, [CS, CY]),
    ("Technical Content Writer Intern", "Evergreen Docs",
     "Write user guides and short technical articles in clear English.",
     "remote", "2 months", "PKR 12,000 / month", "2027-04-30", None, None, 1, []),
    ("Game Developer Intern (Unity)", "Cloudpeak Games",
     "Prototype game mechanics in Unity and C# with the design team.",
     "hybrid", "3 months", "PKR 18,000 / month", "2027-04-15", 2.5, 2, 4, [SE, CS]),
    ("Business Intelligence Intern", "Orchard Analytics",
     "Model business data and present insights to the management team.",
     "hybrid", "3 months", "PKR 24,000 / month", "2027-03-25", 3.2, 0, 7, [DS]),
]


def main() -> None:
    db = SessionLocal()
    try:
        admin = db.scalar(select(User.id).where(User.role == "admin").order_by(User.id))
        have = {(o.title, o.company) for o in db.scalars(select(InternshipOpportunity))}
        profiles = db.scalars(select(StudentProfile)).all()
        added = 0
        for (title, company, description, mode, duration, stipend, deadline,
             cgpa, backlogs, semester, departments) in INTERNSHIPS:
            if (title, company) in have or (title, f"{company} (Sample)") in have:
                continue
            if dt.date.fromisoformat(deadline) < dt.date.today():
                print(f"skipped {title}: its deadline {deadline} has passed")
                continue
            body = OpportunityBody(  # the same validation as the admin form
                title=title, company=company, description=description + NOTE, location="Abbottabad", workMode=mode,
                duration=duration, stipend=stipend, deadline=deadline, isOpen=True, minCgpa=cgpa,
                maxBacklogs=backlogs, minSemester=semester, departments=departments)
            opportunity = InternshipOpportunity(
                title=body.title, company=body.company, description=body.description, location=body.location,
                work_mode=body.workMode, duration=body.duration, stipend=body.stipend, deadline=body.deadline,
                is_open=body.isOpen, min_cgpa=body.minCgpa, max_backlogs=body.maxBacklogs,
                min_semester=body.minSemester, departments=body.departments, created_by=admin)
            db.add(opportunity)
            added += 1
            eligible = sum(not ineligibility_reasons(opportunity, p) for p in profiles)
            print(f"{title:38} {eligible:3} of {len(profiles)} students eligible")
        db.commit()
        print(f"Added {added} internship(s).")
    finally:
        db.close()


if __name__ == "__main__":
    main()
