"""Placement module: internship opportunities and the applications for them.

  admin    - creates / edits / deletes opportunities, receives applications and decides on them
  student  - sees opportunities, applies when eligible, tracks and withdraws their own applications
  teacher  - no access
"""

from datetime import date, datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import Course, InternshipApplication, InternshipOpportunity, StudentProfile, User
from ..placement import ineligibility_reasons, is_accepting
from ..schemas import ApplicationReview, ApplyBody, OpportunityBody
from ..security import require_roles

router = APIRouter(prefix="/api/placements", tags=["placements"])

admin_only = require_roles("admin")
student_only = require_roles("student")


def _timestamp(value: datetime) -> str:
    # SQLite returns naive datetimes; they were stored in UTC.
    return (value if value.tzinfo else value.replace(tzinfo=timezone.utc)).isoformat()


def _opportunity_dict(o: InternshipOpportunity) -> dict:
    return {
        "id": o.id,
        "title": o.title,
        "company": o.company,
        "description": o.description,
        "location": o.location,
        "workMode": o.work_mode,
        "duration": o.duration,
        "stipend": o.stipend,
        "deadline": o.deadline.isoformat(),
        "isOpen": o.is_open,
        "acceptingApplications": is_accepting(o),
        "minCgpa": o.min_cgpa,
        "maxBacklogs": o.max_backlogs,
        "minSemester": o.min_semester,
        "departments": o.departments or [],
        "createdAt": _timestamp(o.created_at),
    }


def _application_dict(a: InternshipApplication, o: InternshipOpportunity) -> dict:
    return {
        "id": a.id,
        "opportunityId": a.opportunity_id,
        "title": o.title,
        "company": o.company,
        "status": a.status,
        "coverNote": a.cover_note,
        "resumeUrl": a.resume_url,
        "remarks": a.admin_remarks,
        "appliedAt": _timestamp(a.applied_at),
        "updatedAt": _timestamp(a.updated_at),
    }


def _received_dict(db: Session, a: InternshipApplication, o: InternshipOpportunity) -> dict:
    """An application as the admin sees it: with the applicant's record and whether it still meets the criteria."""
    student, profile = db.get(User, a.student_id), db.get(StudentProfile, a.student_id)
    reasons = ineligibility_reasons(o, profile)
    return {
        **_application_dict(a, o),
        "studentId": a.student_id,
        "studentName": student.name,
        "studentEmail": student.email,
        "studentCode": profile.student_code if profile else None,
        "department": profile.department if profile else None,
        "semester": profile.semester if profile else None,
        "cgpa": profile.previous_cgpa if profile else None,
        "backlogs": profile.previous_backlogs if profile else None,
        "eligible": not reasons,
        "ineligibilityReasons": reasons,
    }


def _admin_opportunity_dict(db: Session, o: InternshipOpportunity) -> dict:
    counts = dict(db.execute(
        select(InternshipApplication.status, func.count())
        .where(InternshipApplication.opportunity_id == o.id)
        .group_by(InternshipApplication.status)
    ).all())
    return {**_opportunity_dict(o), "applicationCount": sum(counts.values()), "pendingCount": counts.get("pending", 0)}


def _student_opportunity_dict(o: InternshipOpportunity, profile: StudentProfile | None,
                              application: InternshipApplication | None) -> dict:
    reasons = ineligibility_reasons(o, profile)
    return {
        **_opportunity_dict(o),
        "eligible": not reasons,
        "ineligibilityReasons": reasons,
        "myApplication": _application_dict(application, o) if application else None,
    }


def _get_opportunity(db: Session, opportunity_id: int) -> InternshipOpportunity:
    opportunity = db.get(InternshipOpportunity, opportunity_id)
    if opportunity is None:
        raise HTTPException(404, "Internship opportunity not found.")
    return opportunity


def _apply_fields(opportunity: InternshipOpportunity, body: OpportunityBody) -> None:
    opportunity.title = body.title
    opportunity.company = body.company
    opportunity.description = body.description
    opportunity.location = body.location or None
    opportunity.work_mode = body.workMode
    opportunity.duration = body.duration or None
    opportunity.stipend = body.stipend or None
    opportunity.deadline = body.deadline
    opportunity.is_open = body.isOpen
    opportunity.min_cgpa = body.minCgpa
    opportunity.max_backlogs = body.maxBacklogs
    opportunity.min_semester = body.minSemester
    opportunity.departments = list(dict.fromkeys(body.departments))


# ===================== Opportunities =====================
@router.get("/opportunities")
def list_opportunities(user: User = Depends(require_roles("admin", "student")), db: Session = Depends(get_db)):
    """Admin: every opportunity with application counts.
    Student: only the internships they are eligible for that are accepting applications, plus any they applied to."""
    opportunities = db.scalars(
        select(InternshipOpportunity).order_by(InternshipOpportunity.deadline, InternshipOpportunity.id)
    ).all()
    if user.role == "admin":
        return [_admin_opportunity_dict(db, o) for o in opportunities]

    profile = db.get(StudentProfile, user.id)
    mine = {a.opportunity_id: a for a in db.scalars(
        select(InternshipApplication).where(InternshipApplication.student_id == user.id))}
    return [
        _student_opportunity_dict(o, profile, mine.get(o.id))
        for o in opportunities
        if o.id in mine or (is_accepting(o) and not ineligibility_reasons(o, profile))
    ]


@router.get("/departments")
def list_departments(_: User = Depends(admin_only), db: Session = Depends(get_db)):
    """Departments that actually exist on student and course records, for the eligibility picker."""
    names = list(db.scalars(select(StudentProfile.department).distinct())) + list(
        db.scalars(select(Course.department).distinct()))
    unique = {n.strip().lower(): n.strip() for n in names if n and n.strip()}
    return sorted(unique.values())


@router.post("/opportunities", status_code=201)
def create_opportunity(body: OpportunityBody, user: User = Depends(admin_only), db: Session = Depends(get_db)):
    if body.deadline < date.today():
        raise HTTPException(400, "The application deadline cannot be in the past.")
    opportunity = InternshipOpportunity(created_by=user.id)
    _apply_fields(opportunity, body)
    db.add(opportunity)
    db.commit()
    return _admin_opportunity_dict(db, opportunity)


@router.put("/opportunities/{opportunity_id}")
def update_opportunity(opportunity_id: int, body: OpportunityBody, _: User = Depends(admin_only),
                       db: Session = Depends(get_db)):
    opportunity = _get_opportunity(db, opportunity_id)
    _apply_fields(opportunity, body)
    db.commit()
    return _admin_opportunity_dict(db, opportunity)


@router.delete("/opportunities/{opportunity_id}")
def delete_opportunity(opportunity_id: int, _: User = Depends(admin_only), db: Session = Depends(get_db)):
    db.delete(_get_opportunity(db, opportunity_id))  # its applications cascade
    db.commit()
    return {"message": "Deleted."}


# ===================== Applications: student side =====================
@router.post("/opportunities/{opportunity_id}/apply", status_code=201)
def apply(opportunity_id: int, body: ApplyBody, user: User = Depends(student_only), db: Session = Depends(get_db)):
    opportunity = _get_opportunity(db, opportunity_id)
    if not is_accepting(opportunity):
        raise HTTPException(409, "Applications for this internship are closed.")
    reasons = ineligibility_reasons(opportunity, db.get(StudentProfile, user.id))
    if reasons:
        raise HTTPException(403, f"You are not eligible for this internship. {' '.join(reasons)}")
    application = InternshipApplication(
        opportunity_id=opportunity.id, student_id=user.id,
        cover_note=body.coverNote or None, resume_url=body.resumeUrl or None,
    )
    db.add(application)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "You have already applied for this internship.")
    return _application_dict(application, opportunity)


@router.get("/my-applications")
def my_applications(user: User = Depends(student_only), db: Session = Depends(get_db)):
    rows = db.execute(
        select(InternshipApplication, InternshipOpportunity)
        .join(InternshipOpportunity, InternshipOpportunity.id == InternshipApplication.opportunity_id)
        .where(InternshipApplication.student_id == user.id)
        .order_by(InternshipApplication.applied_at.desc(), InternshipApplication.id.desc())
    ).all()
    return [_application_dict(a, o) for a, o in rows]


@router.delete("/my-applications/{application_id}")
def withdraw_application(application_id: int, user: User = Depends(student_only), db: Session = Depends(get_db)):
    application = db.get(InternshipApplication, application_id)
    if application is None or application.student_id != user.id:
        raise HTTPException(404, "Application not found.")
    if application.status != "pending":
        raise HTTPException(409, "Only a pending application can be withdrawn.")
    db.delete(application)
    db.commit()
    return {"message": "Withdrawn."}


# ===================== Applications: admin side =====================
@router.get("/applications")
def received_applications(
    opportunityId: int | None = None,
    _: User = Depends(admin_only),
    db: Session = Depends(get_db),
):
    stmt = (
        select(InternshipApplication, InternshipOpportunity)
        .join(InternshipOpportunity, InternshipOpportunity.id == InternshipApplication.opportunity_id)
        .order_by(InternshipApplication.applied_at.desc(), InternshipApplication.id.desc())
    )
    if opportunityId is not None:
        stmt = stmt.where(InternshipApplication.opportunity_id == opportunityId)
    return [_received_dict(db, a, o) for a, o in db.execute(stmt).all()]


@router.put("/applications/{application_id}")
def review_application(application_id: int, body: ApplicationReview, _: User = Depends(admin_only),
                       db: Session = Depends(get_db)):
    application = db.get(InternshipApplication, application_id)
    if application is None:
        raise HTTPException(404, "Application not found.")
    application.status = body.status
    if "remarks" in body.model_fields_set:
        application.admin_remarks = body.remarks or None
    db.commit()
    return _received_dict(db, application, db.get(InternshipOpportunity, application.opportunity_id))
