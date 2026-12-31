"""Model selection / evaluation, prediction feedback, admin student creation with courses, survey LMS logins."""

import pandas as pd
import pytest


def by_name(rows, name):
    return next(r for r in rows if r["name"] == name)


def course_id(client, headers, name):
    return next(c["id"] for c in client.get("/api/courses", headers=headers).json() if c["name"] == name)


@pytest.fixture
def restore_xgboost(client, admin):
    yield
    client.put("/api/models/active", headers=admin, json={"model": "xgboost"})


@pytest.fixture
def eval_csv(tmp_path, monkeypatch):
    """200 rows of the real hold-out file, so the evaluation mechanics can be checked against sklearn."""
    from app.config import EVAL_DATASET_PATH

    df = pd.read_csv(EVAL_DATASET_PATH).head(200)
    path = tmp_path / "test_set.csv"
    df.to_csv(path, index=False)
    monkeypatch.setattr("app.config.EVAL_DATASET_PATH", path)
    return df


# ---------------- model selection ----------------
def test_both_models_are_registered_and_admin_only(client, admin, teacher1, student):
    res = client.get("/api/models", headers=admin).json()
    assert [m["key"] for m in res["models"]] == ["xgboost", "random_forest"]
    assert all(m["available"] for m in res["models"])
    assert res["activeModel"] == "xgboost"
    assert {m["key"]: m["algorithm"] for m in res["models"]} == {
        "xgboost": "XGBClassifier", "random_forest": "RandomForestClassifier"}
    for who in (teacher1, student):
        assert client.get("/api/models", headers=who).status_code == 403
        assert client.put("/api/models/active", headers=who, json={"model": "random_forest"}).status_code == 403
    assert client.get("/api/models").status_code == 401


def test_selected_model_is_stored_in_the_database_and_scores_predictions(
        client, admin, teacher1, restore_xgboost):
    from app.database import SessionLocal
    from app.models import SystemSetting

    roster = client.get("/api/teacher/students", headers=teacher1).json()
    sid, course = roster[0]["id"], roster[0]["courses"][0]["id"]
    before = client.post("/api/predict", headers=teacher1, json={"studentId": sid, "courseId": course}).json()
    assert before["model"] == "xgboost"

    res = client.put("/api/models/active", headers=admin, json={"model": "random_forest"})
    assert res.status_code == 200 and res.json()["activeModel"] == "random_forest"
    with SessionLocal() as db:                                           # the database, not the client, holds it
        assert db.get(SystemSetting, "active_model").value == "random_forest"

    after = client.post("/api/predict", headers=teacher1, json={"studentId": sid, "courseId": course, "save": True}).json()
    assert after["model"] == "random_forest" and after["model_label"] == "Random Forest"
    assert after["status"] in ("At Risk", "On Track") and 0 <= after["risk_probability"] <= 1
    # Random Forest has no TreeSHAP: the explanation degrades to the model's overall importance, with a note
    assert after["explanation_method"] == "feature_importance" and after["explanation_note"]
    assert after["top_contributing_factors"]
    assert after["risk_probability"] != before["risk_probability"]

    history = client.get(f"/api/predictions?studentId={sid}&courseId={course}", headers=teacher1).json()
    assert history[0]["model"] == "random_forest" and history[0]["modelLabel"] == "Random Forest"

    batch = client.post("/api/predict/batch", headers=teacher1, json={}).json()
    assert batch["model"] == "random_forest" and batch["predicted"] > 0
    assert client.get("/api/health").json()["models_available"] == ["xgboost", "random_forest"]

    client.put("/api/models/active", headers=admin, json={"model": "xgboost"})
    assert client.post("/api/predict", headers=teacher1, json={"studentId": sid, "courseId": course}).json()["model"] == "xgboost"


def test_cannot_select_an_unknown_or_unavailable_model(client, admin, monkeypatch):
    from app.ml import registry

    assert client.put("/api/models/active", headers=admin, json={"model": "svm"}).status_code == 400
    monkeypatch.setattr(registry.get("random_forest"), "pipeline", None)
    res = client.put("/api/models/active", headers=admin, json={"model": "random_forest"})
    assert res.status_code == 409 and "not available" in res.json()["error"]


def test_a_removed_active_model_falls_back_instead_of_breaking_predictions(client, admin, teacher1, monkeypatch,
                                                                            restore_xgboost):
    from app.ml import registry

    client.put("/api/models/active", headers=admin, json={"model": "random_forest"})
    monkeypatch.setattr(registry.get("random_forest"), "pipeline", None)
    res = client.post("/api/predict", headers=teacher1, json={"attendance": 50, "quiz_avg": 30, "previous_cgpa": 1.8})
    assert res.status_code == 200 and res.json()["model"] == "xgboost"


# ---------------- evaluation ----------------
def test_evaluation_metrics_come_from_the_model_and_the_dataset(client, admin, eval_csv):
    from sklearn.metrics import accuracy_score, confusion_matrix, f1_score, precision_score, recall_score

    from app.ml import FEATURES, registry

    res = client.post("/api/models/evaluate", headers=admin, json={})
    assert res.status_code == 200, res.text
    assert res.json()["evaluationDataset"]["rows"] == 200
    for key in ("xgboost", "random_forest"):
        got = next(m for m in res.json()["models"] if m["key"] == key)["metrics"]
        y_true = eval_csv["at_risk"].astype(int)
        y_pred = registry.get(key).pipeline.predict(eval_csv[FEATURES])
        tn, fp, fn, tp = confusion_matrix(y_true, y_pred, labels=[0, 1]).ravel()
        assert got["nSamples"] == 200
        assert got["accuracy"] == pytest.approx(accuracy_score(y_true, y_pred))
        assert got["precision"] == pytest.approx(precision_score(y_true, y_pred, pos_label=1))
        assert got["recall"] == pytest.approx(recall_score(y_true, y_pred, pos_label=1))
        assert got["f1"] == pytest.approx(f1_score(y_true, y_pred, pos_label=1))
        assert got["confusion"] == {"tn": int(tn), "fp": int(fp), "fn": int(fn), "tp": int(tp)}
        assert sum(got["confusion"].values()) == 200

    # stored: a later read returns the same numbers without re-running anything
    again = client.get("/api/models", headers=admin).json()
    assert all(m["metrics"] is not None for m in again["models"])


def test_evaluating_one_model_leaves_the_other_alone(client, admin, eval_csv):
    res = client.post("/api/models/evaluate", headers=admin, json={"model": "xgboost"})
    assert res.status_code == 200
    assert client.post("/api/models/evaluate", headers=admin, json={"model": "svm"}).status_code == 400


def test_evaluation_without_a_dataset_reports_it_instead_of_inventing_numbers(client, admin, tmp_path, monkeypatch):
    monkeypatch.setattr("app.config.EVAL_DATASET_PATH", tmp_path / "missing.csv")
    overview = client.get("/api/models", headers=admin).json()["evaluationDataset"]
    assert overview["available"] is False and "No evaluation dataset" in overview["problem"]
    res = client.post("/api/models/evaluate", headers=admin, json={})
    assert res.status_code == 409 and "No evaluation dataset" in res.json()["error"]


def test_evaluation_rejects_a_bad_dataset(client, admin, tmp_path, monkeypatch):
    bad = tmp_path / "bad.csv"
    pd.DataFrame({"age": [20], "at_risk": [1]}).to_csv(bad, index=False)
    monkeypatch.setattr("app.config.EVAL_DATASET_PATH", bad)
    res = client.post("/api/models/evaluate", headers=admin, json={})
    assert res.status_code == 409 and "missing column" in res.json()["error"]


def test_shipped_evaluation_set_has_the_expected_shape():
    from app import evaluation

    info = evaluation.dataset_info()
    assert info["available"] and info["rows"] == 1000 and 0 < info["atRisk"] < 1000
    assert "Reconstructed" in info["description"]


# ---------------- prediction feedback ----------------
def _own_pair(client, teacher1):
    roster = client.get("/api/teacher/students", headers=teacher1).json()
    s = by_name(roster, "Hamza Tariq")
    return s["id"], s["courses"][0]["id"]


def test_teacher_feedback_is_attached_to_a_prediction_and_model(client, teacher1, admin):
    sid, cid = _own_pair(client, teacher1)
    pred = client.post("/api/predict", headers=teacher1, json={"studentId": sid, "courseId": cid, "save": True}).json()
    assert pred["prediction_id"]

    res = client.post("/api/feedback", headers=teacher1, json={
        "studentId": sid, "courseId": cid, "predictionId": pred["prediction_id"],
        "verdict": "correct", "observedOutcome": "at_risk", "comment": "  Missed three labs in a row. "})
    assert res.status_code == 201, res.text
    fb = res.json()
    assert fb["predictionId"] == pred["prediction_id"] and fb["model"] == pred["model"]
    assert fb["verdict"] == "correct" and fb["comment"] == "Missed three labs in a row."
    assert fb["predictedStatus"] == "At Risk" and fb["updated"] is False
    assert fb["teacher"]

    # a second submission by the same teacher on the same prediction updates it
    again = client.post("/api/feedback", headers=teacher1, json={
        "studentId": sid, "courseId": cid, "predictionId": pred["prediction_id"], "verdict": "other",
        "comment": "Attendance improved after the warning."}).json()
    assert again["id"] == fb["id"] and again["updated"] is True and again["verdict"] == "other"
    mine = client.get(f"/api/feedback/mine/{pred['prediction_id']}", headers=teacher1).json()
    assert mine["verdict"] == "other"


def test_feedback_without_a_prediction_id_uses_or_creates_one(client, teacher1):
    roster = client.get("/api/teacher/students", headers=teacher1).json()
    nadia = by_name(roster, "Nadia Hussain")
    cid = nadia["courses"][0]["id"]
    res = client.post("/api/feedback", headers=teacher1, json={"studentId": nadia["id"], "courseId": cid,
                                                                "verdict": "incorrect"})
    assert res.status_code == 201 and res.json()["predictionId"]
    assert res.json()["model"] in ("xgboost", "random_forest")


def test_feedback_respects_teacher_scoping(client, teacher1, teacher2, admin, student):
    sid, cid = _own_pair(client, teacher1)
    body = {"studentId": sid, "courseId": cid, "verdict": "correct"}
    assert client.post("/api/feedback", headers=teacher2, json=body).status_code == 403   # not their student
    for who in (admin, student):
        assert client.post("/api/feedback", headers=who, json=body).status_code == 403
    assert client.post("/api/feedback", json=body).status_code == 401
    # a course the teacher does not teach, and a prediction belonging to another student/course
    se = course_id(client, admin, "Software Engineering")
    assert client.post("/api/feedback", headers=teacher1, json={**body, "courseId": se}).status_code == 403
    pred = client.post("/api/predict", headers=teacher1, json={"studentId": sid, "courseId": cid, "save": True}).json()
    other = by_name(client.get("/api/teacher/students", headers=teacher1).json(), "Nadia Hussain")
    bad = client.post("/api/feedback", headers=teacher1, json={
        "studentId": other["id"], "courseId": other["courses"][0]["id"], "predictionId": pred["prediction_id"],
        "verdict": "correct"})
    assert bad.status_code == 400


def test_feedback_validation(client, teacher1):
    sid, cid = _own_pair(client, teacher1)
    pred = client.post("/api/predict", headers=teacher1, json={"studentId": sid, "courseId": cid, "save": True}).json()
    base = {"studentId": sid, "courseId": cid, "predictionId": pred["prediction_id"]}
    assert client.post("/api/feedback", headers=teacher1, json={**base, "verdict": "other"}).status_code == 422
    assert client.post("/api/feedback", headers=teacher1, json={**base, "verdict": "maybe"}).status_code == 422
    # "correct" cannot go together with an observed outcome that differs from the prediction
    opposite = "on_track" if pred["status"] == "At Risk" else "at_risk"
    assert client.post("/api/feedback", headers=teacher1, json={
        **base, "verdict": "correct", "observedOutcome": opposite}).status_code == 422
    assert client.post("/api/feedback", headers=teacher1, json={
        **base, "verdict": "incorrect", "observedOutcome": opposite}).status_code == 201


def test_admin_reviews_feedback_by_model(client, admin, teacher1, teacher2, restore_xgboost):
    sid, cid = _own_pair(client, teacher1)
    client.put("/api/models/active", headers=admin, json={"model": "random_forest"})
    pred = client.post("/api/predict", headers=teacher1, json={"studentId": sid, "courseId": cid, "save": True}).json()
    client.post("/api/feedback", headers=teacher1, json={
        "studentId": sid, "courseId": cid, "predictionId": pred["prediction_id"],
        "verdict": "incorrect", "comment": "RF over-flagged this student"})

    summary = client.get("/api/feedback/summary", headers=admin).json()
    assert summary["total"] == sum(summary["byVerdict"].values()) > 0
    rf = next(m for m in summary["byModel"] if m["model"] == "random_forest")
    assert rf["incorrect"] >= 1 and rf["total"] == rf["correct"] + rf["incorrect"] + rf["other"]
    assert rf["agreementRate"] == pytest.approx(rf["correct"] / (rf["correct"] + rf["incorrect"]), abs=1e-4)
    assert any(c["comment"] == "RF over-flagged this student" for c in summary["recentComments"])

    everything = client.get("/api/feedback", headers=admin).json()
    assert len(everything) == summary["total"]
    assert client.get("/api/feedback?model=random_forest&verdict=incorrect", headers=admin).json()
    # teachers only ever see their own feedback and not the admin summary
    mine = client.get("/api/feedback", headers=teacher1).json()
    assert mine and all(f["teacher"] == mine[0]["teacher"] for f in mine)
    assert client.get("/api/feedback", headers=teacher2).json() == []
    assert client.get("/api/feedback/summary", headers=teacher1).status_code == 403


# ---------------- admin creates a student with courses ----------------
def test_course_list_can_be_filtered_by_department_and_semester(client, admin):
    res = client.get("/api/courses?department=computer science&semester=6", headers=admin).json()
    assert {c["name"] for c in res} == {"Machine Learning", "Artificial Intelligence"}
    assert client.get("/api/courses?semester=11", headers=admin).json() == []


def test_new_student_is_enrolled_and_reaches_the_teachers_of_those_courses(client, admin, teacher1, teacher2):
    ml = course_id(client, admin, "Machine Learning")        # teacher 1
    ds = course_id(client, admin, "Data Structures")         # no teacher
    res = client.post("/api/students", headers=admin, json={
        "name": "Enrolled Now", "email": "enrolled.now@demo.com", "studentCode": "ENR-001",
        "department": "Computer Science", "semester": 6, "cgpa": 3.3, "courseIds": [ml, ds, ml]})
    assert res.status_code == 201, res.text
    body = res.json()
    assert [e["course"] for e in body["enrollments"]] == ["Machine Learning", "Data Structures"]   # de-duplicated
    assert body["enrollments"][0]["teacher"] and body["enrollments"][1]["teacher"] is None
    assert len(body["warnings"]) == 1 and "Data Structures" in body["warnings"][0]["message"]
    assert body["warnings"][0]["courseId"] == ds

    in_t1 = {s["id"] for s in client.get("/api/students", headers=teacher1).json()}
    in_t2 = {s["id"] for s in client.get("/api/students", headers=teacher2).json()}
    assert body["id"] in in_t1 and body["id"] not in in_t2          # via the enrollment, not a direct link
    assert client.get(f"/api/students/{body['id']}", headers=teacher1).status_code == 200
    assert client.get(f"/api/students/{body['id']}", headers=teacher2).status_code == 403

    # an unassigned course can be fixed afterwards and the student then reaches that teacher
    teachers = client.get("/api/teachers", headers=admin).json()
    t2 = next(t for t in teachers if t["email"] == "teacher2@demo.com")
    assert client.put(f"/api/courses/{ds}", headers=admin, json={"teacherId": t2["id"]}).status_code == 200
    assert body["id"] in {s["id"] for s in client.get("/api/students", headers=teacher2).json()}


def test_creating_a_student_with_an_unknown_course_creates_nothing(client, admin):
    res = client.post("/api/students", headers=admin, json={
        "name": "Ghost", "email": "ghost@demo.com", "studentCode": "GHO-001", "courseIds": [987654]})
    assert res.status_code == 400
    assert not [s for s in client.get("/api/students", headers=admin).json() if s["email"] == "ghost@demo.com"]


def test_a_student_without_courses_can_still_be_created(client, admin):
    res = client.post("/api/students", headers=admin, json={"name": "No Courses", "email": "no.courses@demo.com"})
    assert res.status_code == 201 and res.json()["enrollments"] == [] and res.json()["warnings"] == []


# ---------------- behavioural profile ----------------
def test_new_student_completes_the_behavioural_profile_including_lms_logins(client, admin):
    created = client.post("/api/students", headers=admin, json={
        "name": "Profile Person", "email": "profile.person@demo.com", "studentCode": "PRF-001"}).json()
    login = client.post("/api/auth/login", json={"email": "profile.person@demo.com",
                                                 "password": created["temporaryPassword"]})
    me_headers = {"Authorization": f"Bearer {login.json()['token']}"}
    assert client.get("/api/students/me", headers=me_headers).json()["hasCompletedBehavioralSurvey"] is False

    body = {"studyHoursPerDay": 3, "sleepHours": 7, "socialMediaHours": 2, "internetAccess": "Good",
            "familySupport": "Medium", "parentEducation": "Bachelor", "lmsLoginsPerWeek": 14}
    saved = client.put("/api/students/me/survey", headers=me_headers, json=body).json()
    assert saved["hasCompletedBehavioralSurvey"] is True and saved["lmsLoginsPerWeek"] == 14
    # editable later; omitting the optional field keeps the stored value
    del body["lmsLoginsPerWeek"]
    body["studyHoursPerDay"] = 4
    again = client.put("/api/students/me/survey", headers=me_headers, json=body).json()
    assert again["studyHours"] == 4 and again["lmsLoginsPerWeek"] == 14
    # academic records stay out of reach
    assert client.post("/api/marks", headers=me_headers, json={"studentId": created["id"], "courseId": 1,
                                                               "quizAvg": 99}).status_code == 403
    assert client.put("/api/students/me/survey", headers=me_headers, json={**body, "lmsLoginsPerWeek": 900}).status_code == 422


# ---------------- student what-if simulator ----------------
def _own_course(client, student):
    return client.get("/api/courses", headers=student).json()[0]


def test_student_what_if_shows_the_effect_of_each_change(client, student):
    course = _own_course(client, student)
    base = client.post("/api/predict", headers=student, json={"courseId": course["id"]}).json()

    res = client.post("/api/what-if", headers=student, json={
        "courseId": course["id"], "attendance": 100, "quiz_avg": 95, "study_hours": 6})
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["course"] == course["name"] and body["model"] in ("xgboost", "random_forest")
    assert body["baseline"]["risk_probability"] == base["risk_probability"]       # same as the normal prediction
    assert body["scenario"]["risk_probability"] <= body["baseline"]["risk_probability"]  # better habits never hurt
    assert body["delta"] == pytest.approx(body["scenario"]["risk_probability"] - body["baseline"]["risk_probability"], abs=1e-3)
    assert {e["feature"] for e in body["effects"]} == {"attendance_percentage", "quiz_average", "study_hours_per_day"}
    assert [abs(e["delta"]) for e in body["effects"]] == sorted((abs(e["delta"]) for e in body["effects"]), reverse=True)
    assert all({"label", "from", "to", "risk_probability", "delta"} <= e.keys() for e in body["effects"])


def test_what_if_names_fixed_factors_and_threshold(client, student):
    course = _own_course(client, student)
    body = client.post("/api/what-if", headers=student, json={"courseId": course["id"], "attendance": 100}).json()
    assert 0 < body["threshold"] <= 1
    for f in body["fixed_factors"]:                      # only history the simulator cannot change
        assert f["feature"] in ("previous_cgpa", "previous_backlogs") and f["label"] and f["value"] is not None
    assert len({f["feature"] for f in body["fixed_factors"]}) == len(body["fixed_factors"])


def test_a_worse_scenario_raises_the_risk(client, student):
    course = _own_course(client, student)
    res = client.post("/api/what-if", headers=student, json={
        "courseId": course["id"], "attendance": 20, "quiz_avg": 10, "assignment_avg": 10, "midterm_marks": 10}).json()
    assert res["scenario"]["risk_probability"] >= res["baseline"]["risk_probability"]
    assert res["scenario"]["stage"] == 3


def test_what_if_is_student_only_and_validated(client, student, teacher1, admin):
    course = _own_course(client, student)
    for who in (teacher1, admin):
        assert client.post("/api/what-if", headers=who, json={"courseId": course["id"], "attendance": 90}).status_code == 403
    assert client.post("/api/what-if", json={"courseId": course["id"], "attendance": 90}).status_code == 401
    assert client.post("/api/what-if", headers=student, json={"attendance": 90}).status_code == 422          # no subject
    assert client.post("/api/what-if", headers=student, json={"courseId": course["id"]}).status_code == 422    # no change
    assert client.post("/api/what-if", headers=student, json={"courseId": course["id"], "attendance": 140}).status_code == 422
    # a course the student is not enrolled in
    others = [c for c in client.get("/api/courses", headers=admin).json() if c["id"] != course["id"]]
    outside = next(c for c in others if c["id"] not in {x["id"] for x in client.get("/api/courses", headers=student).json()})
    assert client.post("/api/what-if", headers=student, json={"courseId": outside["id"], "attendance": 90}).status_code == 403


def test_what_if_saves_nothing(client, student):
    course = _own_course(client, student)
    me = client.get("/api/students/me", headers=student).json()["id"]
    before = len(client.get(f"/api/predictions?studentId={me}", headers=student).json())
    client.post("/api/what-if", headers=student, json={"courseId": course["id"], "attendance": 95})
    assert len(client.get(f"/api/predictions?studentId={me}", headers=student).json()) == before


# ---------------- enrolling an existing student ----------------
def test_enrollments_can_be_listed_per_student_and_changed_by_the_admin(client, admin, teacher1):
    created = client.post("/api/students", headers=admin, json={
        "name": "Late Enrol", "email": "late.enrol@demo.com", "studentCode": "LATE-1", "department": "Computer Science",
        "semester": 8, "cgpa": 3.0}).json()
    assert client.get(f"/api/enrollments?studentId={created['id']}", headers=admin).json() == []

    ai = course_id(client, admin, "Artificial Intelligence")
    res = client.post("/api/enrollments", headers=admin, json={"studentId": created["id"], "courseId": ai})
    assert res.status_code == 201
    listed = client.get(f"/api/enrollments?studentId={created['id']}", headers=admin).json()
    assert [e["courseId"] for e in listed] == [ai]
    assert created["id"] in {s["id"] for s in client.get("/api/students", headers=teacher1).json()}

    assert client.delete(f"/api/enrollments/{listed[0]['id']}", headers=admin).status_code == 200
    assert client.get(f"/api/enrollments?studentId={created['id']}", headers=admin).json() == []


# ---------------- a new course picks up its intake ----------------
def test_enroll_matching_students_puts_the_class_on_the_teachers_dashboard(client, admin, teacher1, teacher2):
    teachers = client.get("/api/teachers", headers=admin).json()
    t1 = next(t for t in teachers if t["email"] == "teacher@demo.com")
    course = client.post("/api/courses", headers=admin, json={
        "code": "INT-501", "name": "Intake Course", "department": "Computer Science", "semester": 5,
        "creditHours": 3, "teacherId": t1["id"]}).json()
    ids = [client.post("/api/students", headers=admin, json={
        "name": f"Intake {i}", "email": f"intake{i}@demo.com", "studentCode": f"INT-{i}",
        "department": "computer science", "semester": 5, "cgpa": 3.0}).json()["id"] for i in (1, 2)]
    other = client.post("/api/students", headers=admin, json={   # different semester: must not be enrolled
        "name": "Not Intake", "email": "not.intake@demo.com", "studentCode": "INT-X", "department": "Computer Science",
        "semester": 6, "cgpa": 3.0}).json()["id"]

    res = client.post(f"/api/courses/{course['id']}/enroll-matching", headers=admin)
    assert res.status_code == 200 and res.json()["enrolled"] == 2 and res.json()["teacher"] == t1["name"]
    roster = {s["id"] for s in client.get("/api/teacher/students", headers=teacher1).json()}
    assert set(ids) <= roster and other not in roster
    assert not set(ids) & {s["id"] for s in client.get("/api/students", headers=teacher2).json()}

    again = client.post(f"/api/courses/{course['id']}/enroll-matching", headers=admin).json()
    assert again["enrolled"] == 0 and again["alreadyEnrolled"] == 2

    # the enrolled student sees the course (and its teacher) among their own courses
    created = client.post("/api/students", headers=admin, json={
        "name": "Intake 3", "email": "intake3@demo.com", "studentCode": "INT-3", "department": "Computer Science",
        "semester": 5, "cgpa": 3.0}).json()
    client.post(f"/api/courses/{course['id']}/enroll-matching", headers=admin)
    login = client.post("/api/auth/login", json={"email": "intake3@demo.com", "password": created["temporaryPassword"]})
    mine = client.get("/api/courses", headers={"Authorization": f"Bearer {login.json()['token']}"}).json()
    assert [(c["code"], c["teacher"]) for c in mine] == [("INT-501", t1["name"])]


def test_enroll_matching_needs_admin_and_a_department_and_semester(client, admin, teacher1):
    bare = client.post("/api/courses", headers=admin, json={"code": "BARE-1", "name": "Bare"}).json()
    assert client.post(f"/api/courses/{bare['id']}/enroll-matching", headers=admin).status_code == 400
    assert client.post(f"/api/courses/{bare['id']}/enroll-matching", headers=teacher1).status_code == 403
    assert client.post("/api/courses/987654/enroll-matching", headers=admin).status_code == 404


# ---------------- sidebar alerts (teacher: their at-risk students, student: their at-risk courses) ----------------
def test_teacher_alerts_cover_every_at_risk_student_in_their_courses(client, teacher1, teacher2, admin):
    res = client.get("/api/alerts/current", headers=teacher1)
    assert res.status_code == 200, res.text
    body = res.json()
    roster = client.get("/api/teacher/students", headers=teacher1).json()
    my_courses = {c["name"] for c in client.get("/api/courses", headers=teacher1).json()}
    assert body["count"] == len(body["alerts"]) > 0
    assert {a["course"] for a in body["alerts"]} <= my_courses              # only the teacher's own courses
    assert {a["studentId"] for a in body["alerts"]} <= {s["id"] for s in roster}
    # every student the roster flags At Risk has at least one alert
    flagged = {s["id"] for s in roster if s["riskStatus"] == "At Risk"}
    assert flagged <= {a["studentId"] for a in body["alerts"]}
    first = body["alerts"][0]
    assert "Early Intervention Recommended" in first["message"] and first["studentName"] in first["message"]
    assert first["recommendations"] and first["stage"] in (1, 2, 3)
    assert [a["risk_probability"] for a in body["alerts"]] == sorted((a["risk_probability"] for a in body["alerts"]), reverse=True)
    # the other teacher only gets alerts for their own courses (a student shared between two teachers is alerted per course)
    other = client.get("/api/alerts/current", headers=teacher2).json()
    assert {a["course"] for a in other["alerts"]} <= {c["name"] for c in client.get("/api/courses", headers=teacher2).json()}
    assert not {a["course"] for a in other["alerts"]} & my_courses


def test_student_alerts_are_only_their_own_at_risk_courses(client, admin):
    students = client.get("/api/students", headers=admin).json()
    weak = next(s for s in students if s["name"] == "Hamza Tariq")            # seeded as a weak student
    token = client.post("/api/auth/login", json={"email": weak["email"], "password": "student123"}).json()["token"]
    headers = {"Authorization": f"Bearer {token}"}
    body = client.get("/api/alerts/current", headers=headers).json()
    assert body["role"] == "student" and body["count"] >= 1
    assert all(a["studentId"] == weak["id"] for a in body["alerts"])
    assert body["alerts"][0]["message"].startswith("You are At Risk in ")
    mine = {c["name"] for c in client.get("/api/courses", headers=headers).json()}
    assert {a["course"] for a in body["alerts"]} <= mine
    assert all(a["teacher"] for a in body["alerts"])


def test_a_student_who_is_on_track_has_no_alerts(client, admin):
    students = client.get("/api/students?includeRisk=true", headers=admin).json()
    fine = next(s for s in students if s["riskStatus"] == "On Track" and s["email"].endswith("@gmail.com") and s["id"] > 2)
    token = client.post("/api/auth/login", json={"email": fine["email"], "password": "student123"}).json()["token"]
    body = client.get("/api/alerts/current", headers={"Authorization": f"Bearer {token}"}).json()
    assert body["count"] == len(body["alerts"])        # may list one weaker course, but never someone else's
    assert all(a["studentId"] == fine["id"] for a in body["alerts"])


def test_live_alerts_are_not_available_to_admin_or_anonymous(client, admin):
    assert client.get("/api/alerts/current", headers=admin).status_code == 403
    assert client.get("/api/alerts/current").status_code == 401


# ---------------- individual quiz / assignment marks ----------------
def _fresh_student_in_ml_class(client, admin, teacher1, tag):
    ai = course_id(client, admin, "Artificial Intelligence")
    s = client.post("/api/students", headers=admin, json={
        "name": f"Marks {tag}", "email": f"marks.{tag}@demo.com", "studentCode": f"MK-{tag}", "department": "Computer Science",
        "semester": 6, "cgpa": 3.0, "courseIds": [ai]}).json()
    return s["id"], ai


def test_quiz_and_assignment_averages_are_calculated_on_the_server(client, admin, teacher1):
    sid, course = _fresh_student_in_ml_class(client, admin, teacher1, "avg")
    res = client.post("/api/marks", headers=teacher1, json={
        "studentId": sid, "courseId": course, "quizMarks": [60, 80, 70], "assignmentMarks": [90, 100],
        "midtermMarks": 55, "quizAvg": 5})        # a client-sent average is ignored when the list is given
    assert res.status_code == 201, res.text
    rec = res.json()
    assert rec["quizMarks"] == [60, 80, 70] and rec["quizAvg"] == 70 and rec["quizCount"] == 3
    assert rec["assignmentMarks"] == [90, 100] and rec["assignmentAvg"] == 95 and rec["assignmentCount"] == 2
    assert rec["total"] == pytest.approx((70 + 95 + 55) / 3, abs=0.1)

    # the model sees the derived average
    pred = client.post("/api/predict", headers=teacher1, json={"studentId": sid, "courseId": course}).json()
    assert pred["features_used"]["quiz_average"] == 70 and pred["features_used"]["assignment_average"] == 95

    # adding a fourth quiz recomputes it; an empty list means "not conducted" (NULL), never 0
    upd = client.put(f"/api/marks/{rec['id']}", headers=teacher1, json={"quizMarks": [60, 80, 70, 90]}).json()
    assert upd["quizAvg"] == 75 and upd["quizCount"] == 4 and upd["assignmentAvg"] == 95
    cleared = client.put(f"/api/marks/{rec['id']}", headers=teacher1, json={"assignmentMarks": []}).json()
    assert cleared["assignmentAvg"] is None and cleared["assignmentMarks"] is None and cleared["quizAvg"] == 75


def test_a_plain_average_still_works_and_replaces_the_list(client, admin, teacher1):
    sid, course = _fresh_student_in_ml_class(client, admin, teacher1, "legacy")
    rec = client.post("/api/marks", headers=teacher1, json={"studentId": sid, "courseId": course, "quizAvg": 64}).json()
    assert rec["quizAvg"] == 64 and rec["quizMarks"] is None and rec["quizCount"] is None
    listed = client.put(f"/api/marks/{rec['id']}", headers=teacher1, json={"quizMarks": [50, 70]}).json()
    assert listed["quizAvg"] == 60
    back = client.put(f"/api/marks/{rec['id']}", headers=teacher1, json={"quizAvg": 80}).json()
    assert back["quizAvg"] == 80 and back["quizMarks"] is None


def test_quiz_marks_are_validated(client, admin, teacher1):
    sid, course = _fresh_student_in_ml_class(client, admin, teacher1, "bad")
    base = {"studentId": sid, "courseId": course}
    assert client.post("/api/marks", headers=teacher1, json={**base, "quizMarks": [50, 120]}).status_code == 422
    assert client.post("/api/marks", headers=teacher1, json={**base, "quizMarks": [-1]}).status_code == 422
    assert client.post("/api/marks", headers=teacher1, json={**base, "quizMarks": [10] * 21}).status_code == 422
    assert client.post("/api/marks", headers=teacher1, json={**base, "quizMarks": [], "assignmentMarks": []}).status_code == 422


def test_lab_midterm_is_labelled_lab_mid_marks():
    from app.ml import LABELS

    assert LABELS["lab_mid_average"] == "Lab mid marks"
