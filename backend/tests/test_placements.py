"""Placement module: role separation, admin CRUD, eligibility, applying and reviewing."""

from datetime import date, timedelta

import pytest

BASE = "/api/placements"


def _body(**changes):
    body = {
        "title": "Software Intern", "company": "Acme", "description": "Build things.",
        "deadline": (date.today() + timedelta(days=10)).isoformat(),
    }
    return {**body, **changes}


@pytest.fixture
def make(client, admin):
    """Create opportunities and delete them (with their applications) afterwards."""
    ids = []

    def create(**changes):
        res = client.post(f"{BASE}/opportunities", json=_body(**changes), headers=admin)
        assert res.status_code == 201, res.text
        ids.append(res.json()["id"])
        return res.json()

    yield create
    for i in ids:
        client.delete(f"{BASE}/opportunities/{i}", headers=admin)


def _login(client, email, password):
    token = client.post("/api/auth/login", json={"email": email, "password": password}).json()["token"]
    return {"Authorization": f"Bearer {token}"}


def _seen_by(client, headers, opportunity_id):
    rows = client.get(f"{BASE}/opportunities", headers=headers).json()
    return next((r for r in rows if r["id"] == opportunity_id), None)


def test_only_the_admin_manages_opportunities_and_applications(client, student, teacher1, make):
    oid = make()["id"]
    for headers in (student, teacher1):
        assert client.post(f"{BASE}/opportunities", json=_body(), headers=headers).status_code == 403
        assert client.put(f"{BASE}/opportunities/{oid}", json=_body(), headers=headers).status_code == 403
        assert client.delete(f"{BASE}/opportunities/{oid}", headers=headers).status_code == 403
        assert client.get(f"{BASE}/applications", headers=headers).status_code == 403
        assert client.get(f"{BASE}/departments", headers=headers).status_code == 403
        assert client.put(f"{BASE}/applications/1", json={"status": "accepted"}, headers=headers).status_code == 403


def test_only_students_apply_and_teachers_have_no_access(client, admin, teacher1, make):
    oid = make()["id"]
    for headers in (admin, teacher1):
        assert client.post(f"{BASE}/opportunities/{oid}/apply", json={}, headers=headers).status_code == 403
        assert client.get(f"{BASE}/my-applications", headers=headers).status_code == 403
        assert client.delete(f"{BASE}/my-applications/1", headers=headers).status_code == 403
    assert client.get(f"{BASE}/opportunities", headers=teacher1).status_code == 403
    assert client.get(f"{BASE}/opportunities").status_code == 401


def test_admin_adds_modifies_and_deletes(client, admin, make):
    created = make(minCgpa=2.5, departments=["Computer Science"], stipend="20,000")
    assert created["applicationCount"] == 0 and created["acceptingApplications"] is True

    res = client.put(f"{BASE}/opportunities/{created['id']}",
                     json=_body(title="Data Intern", isOpen=False), headers=admin)
    assert res.status_code == 200, res.text
    changed = res.json()
    assert changed["title"] == "Data Intern" and changed["acceptingApplications"] is False
    assert changed["minCgpa"] is None and changed["departments"] == []  # an update replaces the criteria

    assert client.delete(f"{BASE}/opportunities/{created['id']}", headers=admin).status_code == 200
    assert client.delete(f"{BASE}/opportunities/{created['id']}", headers=admin).status_code == 404
    assert "Computer Science" in client.get(f"{BASE}/departments", headers=admin).json()


@pytest.mark.parametrize("bad, status", [
    ({"deadline": (date.today() - timedelta(days=1)).isoformat()}, 400),
    ({"title": "   "}, 422),
    ({"minCgpa": 5}, 422),
    ({"workMode": "moon"}, 422),
    ({"departments": [""]}, 422),
])
def test_validation(client, admin, bad, status):
    res = client.post(f"{BASE}/opportunities", json=_body(**bad), headers=admin)
    assert res.status_code == status, res.text


@pytest.mark.parametrize("criteria, phrase", [
    ({"minCgpa": 4.0}, "CGPA"),
    ({"departments": ["Fine Arts"]}, "Open only to"),
    ({"minSemester": 12}, "semester 12"),
])
def test_ineligible_students_cannot_apply(client, student, make, criteria, phrase):
    oid = make(**criteria)["id"]
    assert _seen_by(client, student, oid) is None  # ineligible internships are not shown to the student
    res = client.post(f"{BASE}/opportunities/{oid}/apply", json={}, headers=student)
    assert res.status_code == 403 and phrase in res.json()["error"]


def test_backlog_limit_and_missing_values(client, admin, make):
    created = client.post("/api/students", headers=admin, json={
        "name": "Placement Probe", "email": "probe.placement@example.com", "password": "secret123",
        "backlogs": 2}).json()
    open_to_all = make()["id"]
    try:
        probe = _login(client, "probe.placement@example.com", "secret123")
        strict = make(maxBacklogs=1, minCgpa=1.0)["id"]
        assert _seen_by(client, probe, strict) is None  # hidden, but applying still explains why not
        refused = client.post(f"{BASE}/opportunities/{strict}/apply", json={}, headers=probe)
        assert refused.status_code == 403
        reasons = refused.json()["error"]
        assert "at most 1 backlog" in reasons and "CGPA is not recorded" in reasons
        assert client.post(f"{BASE}/opportunities/{open_to_all}/apply", json={}, headers=probe).status_code == 201
    finally:
        client.delete(f"/api/students/{created['id']}", headers=admin)
    # deleting the student removes their application
    assert client.get(f"{BASE}/applications?opportunityId={open_to_all}", headers=admin).json() == []


def test_closed_opportunities_are_hidden_and_refuse_applications(client, student, make):
    oid = make(isOpen=False)["id"]
    assert _seen_by(client, student, oid) is None
    assert client.post(f"{BASE}/opportunities/{oid}/apply", json={}, headers=student).status_code == 409


def test_passed_deadline_refuses_applications(client, admin, student, make):
    oid = make()["id"]
    yesterday = (date.today() - timedelta(days=1)).isoformat()
    client.put(f"{BASE}/opportunities/{oid}", json=_body(deadline=yesterday), headers=admin)
    assert client.post(f"{BASE}/opportunities/{oid}/apply", json={}, headers=student).status_code == 409


def test_resume_link_must_be_a_web_address(client, student, make):
    oid = make()["id"]
    res = client.post(f"{BASE}/opportunities/{oid}/apply", json={"resumeUrl": "javascript:alert(1)"}, headers=student)
    assert res.status_code == 422


def test_apply_review_and_withdraw(client, admin, student, make):
    oid = make(maxBacklogs=30)["id"]
    res = client.post(f"{BASE}/opportunities/{oid}/apply",
                      json={"coverNote": "Pick me", "resumeUrl": "https://example.com/cv"}, headers=student)
    assert res.status_code == 201, res.text
    app_id = res.json()["id"]
    assert res.json()["status"] == "pending"
    assert client.post(f"{BASE}/opportunities/{oid}/apply", json={}, headers=student).status_code == 409

    received = client.get(f"{BASE}/applications?opportunityId={oid}", headers=admin).json()
    assert [r["id"] for r in received] == [app_id]
    assert received[0]["studentName"] == "Ali Raza" and received[0]["eligible"] is True
    counts = _seen_by(client, admin, oid)
    assert counts["applicationCount"] == 1 and counts["pendingCount"] == 1

    res = client.put(f"{BASE}/applications/{app_id}",
                     json={"status": "accepted", "remarks": "Come on Monday"}, headers=admin)
    assert res.status_code == 200, res.text
    mine = client.get(f"{BASE}/my-applications", headers=student).json()
    assert next(a for a in mine if a["id"] == app_id)["remarks"] == "Come on Monday"
    assert client.delete(f"{BASE}/my-applications/{app_id}", headers=student).status_code == 409

    # a status change without remarks keeps them
    res = client.put(f"{BASE}/applications/{app_id}", json={"status": "pending"}, headers=admin)
    assert res.json()["remarks"] == "Come on Monday"
    assert client.delete(f"{BASE}/my-applications/{app_id}", headers=student).status_code == 200


def test_students_only_reach_their_own_applications(client, admin, student, make):
    oid = make()["id"]
    app_id = client.post(f"{BASE}/opportunities/{oid}/apply", json={}, headers=student).json()["id"]
    other = _login(client, "newstudent@gmail.com", "student123")
    assert all(a["id"] != app_id for a in client.get(f"{BASE}/my-applications", headers=other).json())
    assert client.delete(f"{BASE}/my-applications/{app_id}", headers=other).status_code == 404
    assert _seen_by(client, other, oid)["myApplication"] is None
    # the applicant still sees an opportunity after it closes
    client.put(f"{BASE}/opportunities/{oid}", json=_body(isOpen=False), headers=admin)
    assert _seen_by(client, student, oid)["myApplication"]["id"] == app_id
