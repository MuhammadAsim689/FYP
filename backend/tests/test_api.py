"""Security rules (teacher scoping, student isolation) and the prediction endpoint."""

import pytest


def ids(rows):
    return {r["id"] for r in rows}


def by_name(rows, name):
    return next(r for r in rows if r["name"] == name)


# ---------------- auth ----------------
def test_login_returns_token_and_user(client):
    res = client.post("/api/auth/login", json={"email": "admin@demo.com", "password": "admin123"})
    assert res.status_code == 200
    assert res.json()["user"]["role"] == "admin" and res.json()["token"]


def test_bad_login_uses_error_key(client):
    res = client.post("/api/auth/login", json={"email": "admin@demo.com", "password": "nope"})
    assert res.status_code == 401 and "error" in res.json()


def test_routes_require_a_token(client):
    assert client.get("/api/students").status_code == 401
    assert client.post("/api/predict", json={"studentId": 1}).status_code == 401


# ---------------- teacher scoping ----------------
def test_admin_sees_every_student(client, admin):
    assert len(client.get("/api/students", headers=admin).json()) == 25


def test_teacher_lists_only_enrolled_students(client, admin, teacher1, teacher2):
    everyone = client.get("/api/students", headers=admin).json()
    t1 = client.get("/api/students", headers=teacher1).json()
    t2 = client.get("/api/students", headers=teacher2).json()
    # Teacher 1: 12 CS students (ML + AI) + one SE student also taking ML + the new student = 14.
    # (the new student is also enrolled in Software Engineering, so teacher 2 gets 13 + 1 = 14)
    assert len(t1) == 14 and len(t2) == 14
    assert len(t1) < len(everyone)
    assert by_name(everyone, "Ali Raza")["id"] in ids(t1) | ids(t2)
    assert "Faizan Ali" not in {s["name"] for s in t1}  # SE-only student
    assert "Bilal Ahmed" not in {s["name"] for s in t2}  # CS-only student


def test_teacher_students_endpoint_matches_scope_and_has_risk(client, teacher1):
    roster = client.get("/api/teacher/students", headers=teacher1).json()
    assert len(roster) == 14
    assert all(s["courses"] for s in roster)
    assert {c["name"] for s in roster for c in s["courses"]} <= {"Machine Learning", "Artificial Intelligence"}
    assert all(s["riskStatus"] in ("At Risk", "On Track") for s in roster)


def test_teacher_gets_403_for_a_student_outside_their_courses(client, admin, teacher1):
    everyone = client.get("/api/students", headers=admin).json()
    outsider = by_name(everyone, "Faizan Ali")
    assert client.get(f"/api/students/{outsider['id']}", headers=teacher1).status_code == 403
    assert client.get(f"/api/students/{outsider['id']}/features", headers=teacher1).status_code == 403
    assert client.get(f"/api/marks?studentId={outsider['id']}", headers=teacher1).status_code == 403
    assert client.post("/api/predict", json={"studentId": outsider["id"]}, headers=teacher1).status_code == 403


def test_teacher_cannot_enter_marks_for_outside_student_or_course(client, admin, teacher1):
    everyone = client.get("/api/students", headers=admin).json()
    courses = {c["name"]: c["id"] for c in client.get("/api/courses", headers=admin).json()}
    faizan = by_name(everyone, "Faizan Ali")["id"]   # SE student, not in teacher 1's courses
    bilal = by_name(everyone, "Bilal Ahmed")["id"]   # CS student

    # their own course, but the student is not enrolled in it
    res = client.post("/api/marks", headers=teacher1,
                      json={"studentId": faizan, "courseId": courses["Machine Learning"] , "quizAvg": 50})
    assert res.status_code == 403
    # a course taught by someone else
    res = client.post("/api/marks", headers=teacher1,
                      json={"studentId": bilal, "courseId": courses["Software Engineering"], "quizAvg": 50})
    assert res.status_code == 403
    res = client.post("/api/attendance", headers=teacher1,
                      json={"studentId": bilal, "courseId": courses["Database Systems"],
                            "totalClasses": 10, "attendedClasses": 9})
    assert res.status_code == 403


def test_teacher_sees_only_their_marks_and_attendance(client, teacher1):
    for path in ("/api/marks", "/api/attendance"):
        rows = client.get(path, headers=teacher1).json()
        assert rows and {r["course"] for r in rows} <= {"Machine Learning", "Artificial Intelligence"}


def test_teacher_can_update_marks_in_own_course(client, teacher1):
    rec = client.get("/api/marks", headers=teacher1).json()[0]
    res = client.put(f"/api/marks/{rec['id']}", headers=teacher1, json={"quizAvg": 88})
    assert res.status_code == 200 and res.json()["quizAvg"] == 88


def test_teacher_cannot_manage_structure(client, teacher1):
    assert client.post("/api/students", headers=teacher1, json={
        "name": "X", "email": "x@x.com", "password": "secret1"}).status_code == 403
    assert client.get("/api/teachers", headers=teacher1).status_code == 403
    assert client.post("/api/courses", headers=teacher1, json={"code": "Z", "name": "Z"}).status_code == 403
    assert client.post("/api/enrollments", headers=teacher1, json={"studentId": 1, "courseId": 1}).status_code == 403
    assert {c["name"] for c in client.get("/api/courses", headers=teacher1).json()} == {
        "Machine Learning", "Artificial Intelligence"}


# ---------------- student ----------------
def test_student_is_limited_to_self(client, admin, student):
    assert client.get("/api/students", headers=student).status_code == 403
    me = client.get("/api/students/me", headers=student).json()
    assert me["name"] == "Ali Raza"
    other = by_name(client.get("/api/students", headers=admin).json(), "Sara Malik")
    assert client.get(f"/api/students/{other['id']}", headers=student).status_code == 403
    assert client.get(f"/api/marks?studentId={other['id']}", headers=student).status_code == 403
    assert {r["studentId"] for r in client.get("/api/marks", headers=student).json()} == {me["id"]}
    assert client.post("/api/marks", headers=student, json={"studentId": me["id"], "courseId": 1}).status_code == 403
    assert client.post("/api/predict", json={"studentId": other["id"]}, headers=student).status_code == 403
    assert client.post("/api/predict", json={"save": True}, headers=student).status_code == 403


# ---------------- prediction ----------------
def test_predict_contract_for_student(client, student):
    res = client.post("/api/predict", json={}, headers=student)
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["status"] in ("At Risk", "On Track")
    assert 0.0 <= body["risk_probability"] <= 1.0
    assert isinstance(body["top_contributing_factors"], list) and body["top_contributing_factors"]
    f = body["top_contributing_factors"][0]
    assert {"feature", "label", "impact", "direction"} <= f.keys()
    assert body["scope"] == "overall" and body["recommendations"]


def test_model_separates_strong_and_weak_students(client, teacher1):
    roster = client.get("/api/teacher/students", headers=teacher1).json()
    weak = by_name(roster, "Hamza Tariq")        # seeded with ability 0.08
    assert weak["riskStatus"] == "At Risk" and weak["riskProbability"] > 0.5
    assert any(s["riskStatus"] == "On Track" for s in roster)
    detail = client.post("/api/predict", json={"studentId": weak["id"]}, headers=teacher1).json()
    assert detail["status"] == "At Risk"
    assert any(f["direction"] == "increases_risk" for f in detail["top_contributing_factors"])


def test_what_if_prediction_direction(client, teacher1):
    strong = {"attendance": 97, "assignment_avg": 92, "quiz_avg": 90, "midterm_marks": 91,
              "lab_assignment_average": 90, "lab_mid_average": 92, "previous_cgpa": 3.8,
              "previous_backlogs": 0, "study_hours": 5}
    weak = {"attendance": 45, "assignment_avg": 30, "quiz_avg": 25, "midterm_marks": 28,
            "lab_assignment_average": 30, "lab_mid_average": 25, "previous_cgpa": 1.5,
            "previous_backlogs": 3, "study_hours": 0.5}
    s = client.post("/api/predict", json=strong, headers=teacher1).json()
    w = client.post("/api/predict", json=weak, headers=teacher1).json()
    assert s["status"] == "On Track" and w["status"] == "At Risk"
    assert w["risk_probability"] > s["risk_probability"]
    assert s["scope"] == "what_if" and s["total_percentage"] > w["total_percentage"]


def test_predict_validates_ranges(client, teacher1):
    res = client.post("/api/predict", json={"attendance": 140}, headers=teacher1)
    assert res.status_code == 422 and "error" in res.json()


def test_save_prediction_and_history(client, teacher1):
    roster = client.get("/api/teacher/students", headers=teacher1).json()
    sid, course = roster[0]["id"], roster[0]["courses"][0]
    res = client.post("/api/predict", json={"studentId": sid, "courseId": course["id"], "save": True}, headers=teacher1)
    assert res.status_code == 200 and res.json()["saved"] is True
    history = client.get(f"/api/predictions?studentId={sid}", headers=teacher1).json()
    assert history and history[0]["courseId"] == course["id"]


def test_predict_overrides_are_applied(client, teacher1):
    roster = client.get("/api/teacher/students", headers=teacher1).json()
    sid, course = roster[0]["id"], roster[0]["courses"][0]["id"]
    base = client.post("/api/predict", json={"studentId": sid, "courseId": course}, headers=teacher1).json()
    worse = client.post("/api/predict", json={"studentId": sid, "courseId": course, "attendance": 30,
                                              "quiz_avg": 10, "midterm_marks": 10}, headers=teacher1).json()
    assert worse["features_used"]["attendance_percentage"] == 30
    assert worse["risk_probability"] >= base["risk_probability"]
