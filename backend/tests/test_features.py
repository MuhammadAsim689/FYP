"""Unheld assessments, factor-specific advice, behavioural input limits, onboarding, marks permissions,
enrollment tools and batch prediction. (Multi-stage evaluation, SHAP fail-safe and alerts: test_stages.py.)"""

import pytest


def by_name(rows, name):
    return next(r for r in rows if r["name"] == name)


def course_id(client, headers, name):
    return next(c["id"] for c in client.get("/api/courses", headers=headers).json() if c["name"] == name)


# ---------------- 1. unheld assessments are stored as NULL ----------------
def test_blank_marks_are_stored_as_null_not_zero(client, admin, teacher1):
    students = client.get("/api/teacher/students", headers=teacher1).json()
    nadia = by_name(students, "Nadia Hussain")
    marks = client.get(f"/api/marks?studentId={nadia['id']}", headers=teacher1).json()[0]
    assert marks["midtermMarks"] is None          # not conducted yet - never 0
    assert marks["quizAvg"] == 64.0
    assert marks["total"] == pytest.approx((64.0 + 71.0) / 2, abs=0.1)  # average of the held ones only


def test_teacher_can_save_a_record_with_unheld_exams(client, admin, teacher1):
    everyone = client.get("/api/students", headers=admin).json()
    ml = course_id(client, teacher1, "Machine Learning")
    # Enroll a fresh student so a new marks record can be created
    created = client.post("/api/students", headers=admin, json={
        "name": "Marks Test", "email": "marks.test@demo.com", "studentCode": "T-001", "department": "Computer Science",
        "semester": 6, "cgpa": 3.1}).json()
    client.post("/api/enrollments", headers=admin, json={"studentId": created["id"], "courseId": ml})
    res = client.post("/api/marks", headers=teacher1, json={"studentId": created["id"], "courseId": ml, "quizAvg": 55})
    assert res.status_code == 201
    body = res.json()
    assert body["quizAvg"] == 55 and body["midtermMarks"] is None and body["assignmentAvg"] is None
    # but a completely blank record is rejected
    res = client.post("/api/marks", headers=teacher1, json={"studentId": everyone[0]["id"], "courseId": ml})
    assert res.status_code == 422


# ---------------- 2. factor-specific recommendations ----------------
def test_exact_action_items_for_an_at_risk_student(client, teacher1):
    res = client.post("/api/predict", headers=teacher1, json={
        "attendance": 60, "quiz_avg": 30, "assignment_avg": 45, "midterm_marks": 35,
        "previous_backlogs": 2, "previous_cgpa": 1.6, "study_hours": 1.5, "social_media_hours": 5.5}).json()
    assert res["status"] == "At Risk"
    assert res["recommendations"] == [
        "Attendance is 60%. Missing classes increases academic risk. Raise attendance above 75% immediately.",
        "Low continuous assessment scores (30%). Review fundamental concepts or attend TA tutoring sessions.",
        "Carrying 2 active backlog(s). Allocate extra weekly study time for prerequisite clearing.",
        "Daily self-study time is low (1.5 hrs/day). Increase self-study to at least 3 hours daily.",
        "High screen time (5.5 hrs/day). Reduce social media usage to under 2 hours daily to improve academic focus.",
    ]
    assert [a["factor"] for a in res["action_items"]][0] == "attendance_percentage"


def test_no_action_item_for_a_value_that_passes_its_threshold(client, teacher1):
    res = client.post("/api/predict", headers=teacher1, json={
        "attendance": 90, "quiz_avg": 30, "assignment_avg": 35, "midterm_marks": 30,
        "previous_cgpa": 1.4, "previous_backlogs": 3, "study_hours": 3, "social_media_hours": 2}).json()
    text = " ".join(res["recommendations"])
    assert "Attendance is" not in text and "screen time" not in text and "self-study" not in text
    assert "continuous assessment" in text and "backlog" in text


def test_advice_only_uses_recorded_values(client, teacher1):
    # Only the quiz is recorded (40). The missing assignment is not guessed, so the advice quotes the real mark.
    res = client.post("/api/predict", headers=teacher1, json={
        "attendance": 50, "quiz_avg": 40, "midterm_marks": 35, "previous_cgpa": 1.5, "previous_backlogs": 3}).json()
    assert res["features_used"]["assignment_average"] is None
    cont = [r for r in res["recommendations"] if "continuous assessment" in r][0]
    assert "(40%)" in cont


def test_on_track_students_get_no_warning_actions(client, teacher1):
    res = client.post("/api/predict", headers=teacher1, json={
        "attendance": 97, "assignment_avg": 92, "quiz_avg": 90, "midterm_marks": 91, "previous_cgpa": 3.8,
        "previous_backlogs": 0, "study_hours": 5}).json()
    assert res["status"] == "On Track"
    assert len(res["recommendations"]) == 1 and res["recommendations"][0].startswith("Currently on track")


# ---------------- 3. behavioural input limits (no dishonesty detection) ----------------
@pytest.mark.parametrize("payload", [
    {"study_hours": 9},                                      # > 8
    {"sleep_hours": 2},                                      # < 3
    {"social_media_hours": 13},                              # > 12
    {"study_hours": 8, "sleep_hours": 8, "social_media_hours": 5},   # 21h in a day
])
def test_predict_rejects_impossible_behaviour(client, teacher1, payload):
    res = client.post("/api/predict", headers=teacher1, json={"attendance": 80, **payload})
    assert res.status_code == 422 and "error" in res.json()


def test_survey_rejects_more_than_20_hours_a_day(client, student):
    body = {"studyHoursPerDay": 8, "sleepHours": 8, "socialMediaHours": 5, "internetAccess": "Good",
            "familySupport": "High", "parentEducation": "Bachelor"}
    res = client.put("/api/students/me/survey", headers=student, json=body)
    assert res.status_code == 422 and "cannot exceed 20" in res.json()["error"]
    assert client.put("/api/students/me/survey", headers=student, json={**body, "studyHoursPerDay": 9}).status_code == 422


def test_self_reported_habits_are_used_exactly_as_entered(client, teacher1, student):
    # Heavy study time with a weak record used to be second-guessed; now it goes to the model untouched.
    claim = {"attendance": 60, "quiz_avg": 40, "assignment_avg": 45, "midterm_marks": 42, "previous_backlogs": 3,
             "previous_cgpa": 1.9, "study_hours": 7, "sleep_hours": 6, "social_media_hours": 3}
    res = client.post("/api/predict", headers=teacher1, json=claim).json()
    used = res["features_used"]
    assert (used["study_hours_per_day"], used["sleep_hours"], used["social_media_hours"]) == (7, 6, 3)
    for gone in ("is_behavioral_data_inflated", "behavioral_note"):
        assert gone not in res
    roster = client.get("/api/teacher/students", headers=teacher1).json()
    assert "behavioralNote" not in by_name(roster, "Areeba Fatima")
    assert "behavioralNote" not in client.get("/api/students/me", headers=student).json()


# ---------------- 4. admin form & marks permissions ----------------
def test_admin_marks_are_read_only(client, admin):
    assert client.get("/api/marks", headers=admin).status_code == 200
    rec = client.get("/api/marks", headers=admin).json()[0]
    ml = course_id(client, admin, "Machine Learning")
    assert client.post("/api/marks", headers=admin, json={"studentId": rec["studentId"], "courseId": ml, "quizAvg": 50}).status_code == 403
    assert client.put(f"/api/marks/{rec['id']}", headers=admin, json={"quizAvg": 50}).status_code == 403
    assert client.delete(f"/api/marks/{rec['id']}", headers=admin).status_code == 403


def test_teacher_cannot_touch_marks_of_another_teachers_course(client, teacher1, teacher2):
    rec = [r for r in client.get("/api/marks", headers=teacher2).json() if r["course"] == "Software Engineering"][0]
    assert client.put(f"/api/marks/{rec['id']}", headers=teacher1, json={"quizAvg": 1}).status_code == 403
    assert client.delete(f"/api/marks/{rec['id']}", headers=teacher1).status_code == 403


def test_admin_create_student_takes_only_the_basic_fields(client, admin):
    res = client.post("/api/students", headers=admin, json={
        "name": "Basic Only", "email": "basic.only@demo.com", "studentCode": "FA25-001",
        "department": "Software Engineering", "semester": 3, "cgpa": 3.2,
        # behavioural fields are ignored: only the student can set those
        "studyHours": 7, "sleepHours": 7, "socialMediaHours": 2, "internetAccess": "Good"})
    assert res.status_code == 201, res.text
    body = res.json()
    assert body["studentCode"] == "FA25-001" and body["cgpa"] == 3.2
    assert body["studyHours"] is None and body["sleepHours"] is None and body["internetAccess"] is None
    assert body["hasCompletedBehavioralSurvey"] is False
    assert len(body["temporaryPassword"]) >= 8
    # the generated password really works
    login = client.post("/api/auth/login", json={"email": "basic.only@demo.com", "password": body["temporaryPassword"]})
    assert login.status_code == 200


def test_student_id_must_be_unique_and_is_generated_when_blank(client, admin):
    dup = client.post("/api/students", headers=admin, json={"name": "Dup", "email": "dup@demo.com", "studentCode": "FA25-001"})
    assert dup.status_code == 409
    auto = client.post("/api/students", headers=admin, json={"name": "Auto", "email": "auto@demo.com"}).json()
    assert auto["studentCode"].startswith("STU-")


# ---------------- 5. onboarding & enrollment ----------------
def test_onboarding_survey_flow(client):
    login = client.post("/api/auth/login", json={"email": "newstudent@gmail.com", "password": "student123"})
    headers = {"Authorization": f"Bearer {login.json()['token']}"}
    assert client.get("/api/students/me", headers=headers).json()["hasCompletedBehavioralSurvey"] is False

    body = {"studyHoursPerDay": 3.5, "sleepHours": 7, "socialMediaHours": 2.5, "internetAccess": "Good",
            "familySupport": "High", "parentEducation": "Master"}
    res = client.put("/api/students/me/survey", headers=headers, json=body)
    assert res.status_code == 200
    me = res.json()
    assert me["hasCompletedBehavioralSurvey"] is True and me["studyHours"] == 3.5 and me["familySupport"] == "High"

    # can be updated again at any time
    body["studyHoursPerDay"] = 4
    assert client.put("/api/students/me/survey", headers=headers, json=body).json()["studyHours"] == 4


def test_only_students_can_submit_the_survey(client, teacher1, admin):
    body = {"studyHoursPerDay": 3, "sleepHours": 7, "socialMediaHours": 2, "internetAccess": "Good",
            "familySupport": "High", "parentEducation": "Master"}
    for who in (teacher1, admin):
        assert client.put("/api/students/me/survey", headers=who, json=body).status_code == 403


def test_bulk_enrollment(client, admin, teacher1):
    ds = course_id(client, admin, "Data Structures")
    sres = client.get("/api/students", headers=admin).json()
    ids = [s["id"] for s in sres if s["department"] == "Data Science" or s["semester"] == 4][:5]
    first = client.post("/api/enrollments/bulk", headers=admin, json={"courseId": ds, "studentIds": ids})
    assert first.status_code == 201 and first.json() == {"enrolled": len(ids), "alreadyEnrolled": 0}
    again = client.post("/api/enrollments/bulk", headers=admin, json={"courseId": ds, "studentIds": ids}).json()
    assert again == {"enrolled": 0, "alreadyEnrolled": len(ids)}
    assert client.post("/api/enrollments/bulk", headers=teacher1, json={"courseId": ds, "studentIds": ids}).status_code == 403
    assert client.post("/api/enrollments/bulk", headers=admin, json={"courseId": ds, "studentIds": [999999]}).status_code == 400


# ---------------- 6. batch prediction ----------------
def test_batch_prediction_scores_only_the_teachers_own_students_and_saves_in_bulk(client, teacher1, teacher2, admin):
    before = len(client.get("/api/predictions?limit=200", headers=teacher1).json())
    res = client.post("/api/predict/batch", headers=teacher1, json={})
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["predicted"] == len(body["results"]) > 0
    assert body["at_risk"] + body["on_track"] == body["predicted"]
    assert {r["course"] for r in body["results"]} <= {"Machine Learning", "Artificial Intelligence"}
    assert sum(body["by_stage"].values()) == body["predicted"]
    assert body["by_stage"]["2"] > 0                             # AI: midterm not held -> evaluated mid-quarter
    after = client.get("/api/predictions?limit=200", headers=teacher1).json()
    assert len(after) - before == body["recorded"] <= body["predicted"]

    other = client.post("/api/predict/batch", headers=teacher2, json={}).json()
    assert {r["course"] for r in other["results"]} <= {"Software Engineering", "Database Systems"}
    roster2 = {s["id"] for s in client.get("/api/teacher/students", headers=teacher2).json()}
    assert {r["studentId"] for r in other["results"]} <= roster2   # never a student outside their roster


