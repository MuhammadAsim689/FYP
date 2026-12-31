"""Internship eligibility rules. The server is the only judge: the React pages just display the result."""

from datetime import date

from .models import InternshipOpportunity, StudentProfile


def is_accepting(opportunity: InternshipOpportunity, today: date | None = None) -> bool:
    """Open, and the deadline (inclusive) has not passed."""
    return bool(opportunity.is_open) and opportunity.deadline >= (today or date.today())


def ineligibility_reasons(opportunity: InternshipOpportunity, profile: StudentProfile | None) -> list[str]:
    """Why this student may not apply; an empty list means eligible.

    A value missing from the student record fails the criterion that needs it - it is never assumed to pass.
    """
    p = profile
    reasons = []

    if opportunity.departments:
        department = ((p.department if p else None) or "").strip().lower()
        if department not in {d.strip().lower() for d in opportunity.departments}:
            reasons.append(f"Open only to: {', '.join(opportunity.departments)}.")

    if opportunity.min_semester is not None:
        semester = p.semester if p else None
        if semester is None:
            reasons.append("Your semester is not recorded.")
        elif semester < opportunity.min_semester:
            reasons.append(f"Requires semester {opportunity.min_semester} or above (you are in semester {semester}).")

    if opportunity.min_cgpa is not None:
        cgpa = p.previous_cgpa if p else None
        if cgpa is None:
            reasons.append("Your CGPA is not recorded.")
        elif cgpa < opportunity.min_cgpa:
            reasons.append(f"Requires a CGPA of at least {opportunity.min_cgpa:.2f} (yours is {cgpa:.2f}).")

    if opportunity.max_backlogs is not None:
        backlogs = p.previous_backlogs if p else None
        if backlogs is None:
            reasons.append("Your backlogs are not recorded.")
        elif backlogs > opportunity.max_backlogs:
            reasons.append(f"Allows at most {opportunity.max_backlogs} backlog(s) (you have {backlogs}).")

    return reasons
