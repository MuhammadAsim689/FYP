"""Three-role scope, multi-stage evaluation, early-warning wording, the SHAP fail-safe and the alerts table."""

import pytest


def by_name(rows, name):
    return next(r for r in rows if r["name"] == name)


def course_id(client, headers, name):
    return next(c["id"] for c in client.get("/api/courses", headers=headers).json() if c["name"] == name)


# ---------------- 1. only admin / teacher / student ----------------
def test_parent_role_is_gone(client, admin):
    from app.models import ROLES

    assert ROLES == ("admin", "teacher", "student")
    assert client.post("/api/auth/login", json={"email": "parent@demo.com", "password": "parent123"}).status_code == 401
    res = client.post("/api/users", headers=admin, json={
        "name": "P", "email": "p@demo.com", "password": "secret1", "role": "parent"})
    assert res.status_code == 422
    assert {u["role"] for u in client.get("/api/users", headers=admin).json()} <= {"admin", "teacher", "student"}
    student = client.get("/api/students", headers=admin).json()[0]
    assert "parentId" not in student


# ---------------- 2. course_id / course_name ----------------
def test_course_name_is_still_the_model_feature(client, teacher1):
    from app.ml import FEATURES

    assert len(FEATURES) == 21 and "course_name" in FEATURES and "course_id" not in FEATURES
    ml = course_id(client, teacher1, "Machine Learning")
    course = next(c for c in client.get("/api/courses", headers=teacher1).json() if c["id"] == ml)
    assert course["code"] == "CS-301"                       # the human course identifier
    roster = client.get("/api/teacher/students", headers=teacher1).json()
    res = client.post("/api/predict", headers=teacher1, json={"studentId": roster[0]["id"], "courseId": ml}).json()
    assert res["features_used"]["course_name"] == "Machine Learning"


# ---------------- 3. threshold is an operational baseline ----------------
def test_threshold_is_reported_as_a_configurable_baseline(client, teacher1):
    res = client.post("/api/predict", headers=teacher1, json={"attendance": 80, "quiz_avg": 70}).json()
    assert res["threshold"] == 0.5
    health = client.get("/api/health").json()
    assert health["threshold"] == 0.5
    assert health["threshold_note"] == (
        "The initial classification threshold is set to 0.5 for early warnings and will be dynamically "
        "tuned/optimized based on Precision-Recall trade-offs and early intervention priorities.")


# ---------------- 4. multi-stage evaluation ----------------
def test_stage_follows_the_data_that_exists():
    from app import risk

    assert risk.stage_for({"previous_cgpa": 3.0}) == 1
    assert risk.stage_for({"attendance_percentage": 80.0}) == 2
    assert risk.stage_for({"quiz_average": 50.0}) == 2
    assert risk.stage_for({"lab_assignment_average": 50.0}) == 2        # continuous work, not an exam
    assert risk.stage_for({"quiz_average": 50.0, "midterm_marks": 40.0}) == 3
    assert risk.stage_for({"lab_mid_average": 40.0}) == 3


def test_nothing_is_invented_for_assessments_that_have_not_happened():
    from app import risk
    from app.ml import FEATURES

    row = risk.finalize({"previous_cgpa": 3.2, "previous_backlogs": 0, "study_hours_per_day": 3.0, "has_lab": 1})
    assert row["_stage"] == 1
    for feature in risk.FORMATIVE + risk.SUMMATIVE:
        assert row[feature] is None
    assert {p["feature"] for p in row["_pending"]} == set(risk.FORMATIVE + risk.SUMMATIVE)
    assert set(FEATURES) == set(risk.STAGE_FEATURES[3])                  # stage 3 = the full 21-feature vector

    no_lab = risk.finalize({"previous_cgpa": 3.2, "has_lab": 0})
    assert not {p["feature"] for p in no_lab["_pending"]} & set(risk.LABS)


def test_stage_1_2_and_3_over_the_api(client, teacher1, teacher2):
    # Nadia: ML has quiz + assignment but no midterm (stage 2); SE has nothing recorded (stage 1)
    nadia = by_name(client.get("/api/teacher/students", headers=teacher1).json(), "Nadia Hussain")
    ml = course_id(client, teacher1, "Machine Learning")
    two = client.post("/api/predict", headers=teacher1, json={"studentId": nadia["id"], "courseId": ml}).json()
    assert two["stage"] == 2 and two["stage_name"].startswith("Stage 2")
    assert two["features_used"]["quiz_average"] == 64.0
    assert two["features_used"]["midterm_marks"] is None                 # NOT replaced by a baseline
    assert "midterm_marks" in {p["feature"] for p in two["pending_assessments"]}

    se = course_id(client, teacher2, "Software Engineering")
    one = client.post("/api/predict", headers=teacher2, json={"studentId": nadia["id"], "courseId": se}).json()
    assert one["stage"] == 1 and one["status"] in ("At Risk", "On Track")
    assert one["features_used"]["previous_cgpa"] == 3.0
    assert all(one["features_used"][f] is None for f in
               ("attendance_percentage", "quiz_average", "assignment_average", "midterm_marks"))

    three = client.post("/api/predict", headers=teacher1, json={"quiz_avg": 70, "midterm_marks": 65}).json()
    assert three["stage"] == 3


def test_saved_predictions_remember_their_stage(client, teacher1):
    nadia = by_name(client.get("/api/teacher/students", headers=teacher1).json(), "Nadia Hussain")
    ml = course_id(client, teacher1, "Machine Learning")
    client.post("/api/predict", headers=teacher1, json={"studentId": nadia["id"], "courseId": ml, "save": True})
    history = client.get(f"/api/predictions?studentId={nadia['id']}", headers=teacher1).json()
    assert history[0]["stage"] == 2


def test_stage_2_differs_from_stage_3_when_the_exam_is_added(client, teacher1):
    base = {"attendance": 60, "quiz_avg": 35, "assignment_avg": 40, "previous_cgpa": 2.0, "previous_backlogs": 2}
    two = client.post("/api/predict", headers=teacher1, json=base).json()
    three = client.post("/api/predict", headers=teacher1, json={**base, "midterm_marks": 20}).json()
    assert (two["stage"], three["stage"]) == (2, 3)
    assert three["features_used"]["midterm_marks"] == 20


# ---------------- 5. early-warning wording ----------------
def test_labels_and_user_facing_status():
    from app.ml import STATUS_LABELS, class_label

    assert class_label("On Track") == 0 and class_label("At Risk") == 1
    assert STATUS_LABELS["At Risk"] == "At Risk — Early Intervention Recommended"


def test_results_carry_the_early_warning_label(client, teacher1):
    weak = client.post("/api/predict", headers=teacher1, json={
        "attendance": 45, "quiz_avg": 25, "assignment_avg": 30, "midterm_marks": 28, "previous_cgpa": 1.5,
        "previous_backlogs": 3}).json()
    assert (weak["status"], weak["label"]) == ("At Risk", 1)
    assert weak["status_label"] == "At Risk — Early Intervention Recommended"
    strong = client.post("/api/predict", headers=teacher1, json={
        "attendance": 97, "quiz_avg": 90, "assignment_avg": 92, "midterm_marks": 91, "previous_cgpa": 3.8,
        "previous_backlogs": 0}).json()
    assert (strong["status"], strong["label"], strong["status_label"]) == ("On Track", 0, "On Track")
    for text in weak["recommendations"] + strong["recommendations"]:
        assert "fail" not in text.lower()


# ---------------- 7. SHAP is optional, the prediction is not ----------------
def _roster_pick(client, teacher1):
    roster = client.get("/api/teacher/students", headers=teacher1).json()
    return by_name(roster, "Hamza Tariq")


def test_shap_failure_falls_back_to_model_feature_importance(client, teacher1, monkeypatch):
    from app.ml import registry

    model = registry.get("xgboost")

    hamza = _roster_pick(client, teacher1)
    normal = client.post("/api/predict", headers=teacher1, json={"studentId": hamza["id"]}).json()
    assert normal["explanation_method"] == "shap" and normal["explanation_note"] is None

    def boom(*_a, **_k):
        raise RuntimeError("shap backend unavailable")

    monkeypatch.setattr(model, "_shap_contributions", boom)
    res = client.post("/api/predict", headers=teacher1, json={"studentId": hamza["id"]})
    assert res.status_code == 200, res.text                                # the prediction itself is unaffected
    fallback = res.json()
    assert fallback["explanation_method"] == "feature_importance" and fallback["explanation_note"]
    assert fallback["status"] == normal["status"] and fallback["risk_probability"] == normal["risk_probability"]
    factors = fallback["top_contributing_factors"]
    assert factors and all(f["direction"] == "model_importance" for f in factors)
    assert all(f["value"] is not None for f in factors)                    # only features this student has
    assert fallback["recommendations"]


def test_batch_and_history_survive_a_shap_failure(client, teacher1, monkeypatch):
    from app.ml import registry

    model = registry.get("xgboost")

    monkeypatch.setattr(model, "_shap_contributions", lambda *_a, **_k: (_ for _ in ()).throw(ImportError("shap")))
    res = client.post("/api/predict/batch", headers=teacher1, json={})
    assert res.status_code == 200 and res.json()["predicted"] > 0
    assert {r["explanation_method"] for r in res.json()["results"]} == {"feature_importance"}


def test_no_explanation_at_all_still_returns_the_prediction(client, teacher1, monkeypatch):
    from app.ml import registry

    model = registry.get("xgboost")

    def boom(*_a, **_k):
        raise RuntimeError("nope")

    monkeypatch.setattr(model, "_shap_contributions", boom)
    monkeypatch.setattr(model, "feature_importance", boom)
    res = client.post("/api/predict", headers=teacher1, json={"attendance": 50, "quiz_avg": 30, "previous_cgpa": 1.8})
    assert res.status_code == 200
    body = res.json()
    assert body["explanation_method"] == "unavailable" and body["top_contributing_factors"] == []
    assert body["status"] in ("At Risk", "On Track") and body["recommendations"]


# ---------------- 8. alerts ----------------
def test_batch_returns_in_memory_alerts_and_stores_nothing_by_default(client, teacher1):
    body = client.post("/api/predict/batch", headers=teacher1, json={}).json()
    assert body["at_risk"] > 0 and len(body["alerts"]) == body["at_risk"]
    assert all("Early Intervention Recommended" in a["message"] for a in body["alerts"])
    assert body["alerts_saved"] == 0
    assert client.get("/api/alerts", headers=teacher1).json() == {"unread": 0, "alerts": []}


def test_persisted_alerts_history_and_read_toggle(client, teacher1, teacher2, admin, student, monkeypatch):
    monkeypatch.setattr("app.config.PERSIST_ALERTS", True)
    first = client.post("/api/predict/batch", headers=teacher1, json={}).json()
    assert first["alerts_saved"] > 0

    history = client.get("/api/alerts", headers=teacher1).json()
    assert history["unread"] == first["alerts_saved"] == len(history["alerts"])
    alert = history["alerts"][0]
    assert {"alertId", "message", "isRead", "createdAt"} == alert.keys() and alert["isRead"] is False

    # running the batch again does not pile up duplicates of unread alerts
    assert client.post("/api/predict/batch", headers=teacher1, json={}).json()["alerts_saved"] == 0

    # toggle one alert read, then unread again
    read = client.patch(f"/api/alerts/{alert['alertId']}", headers=teacher1, json={"isRead": True}).json()
    assert read["isRead"] is True and read["unread"] == history["unread"] - 1
    assert len(client.get("/api/alerts?unreadOnly=true", headers=teacher1).json()["alerts"]) == history["unread"] - 1
    again = client.patch(f"/api/alerts/{alert['alertId']}", headers=teacher1, json={"isRead": False}).json()
    assert again["isRead"] is False and again["unread"] == history["unread"]

    # alerts are private to their teacher; only teachers have a notification history
    assert client.patch(f"/api/alerts/{alert['alertId']}", headers=teacher2, json={"isRead": True}).status_code == 404
    assert all(a["alertId"] != alert["alertId"] for a in client.get("/api/alerts", headers=teacher2).json()["alerts"])
    for who in (admin, student):
        assert client.get("/api/alerts", headers=who).status_code == 403
    assert client.get("/api/alerts").status_code == 401

    assert client.post("/api/alerts/read-all", headers=teacher1).json() == {"unread": 0}
    assert client.get("/api/alerts?unreadOnly=true", headers=teacher1).json()["alerts"] == []
