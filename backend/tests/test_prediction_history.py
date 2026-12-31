"""The prediction history records changes only, and looking at a prediction writes nothing."""


def _pair(client, teacher1, index=0):
    student = client.get("/api/teacher/students", headers=teacher1).json()[index]
    return student["id"], student["courses"][0]["id"]


def _history(client, headers, sid, cid):
    return client.get(f"/api/predictions?studentId={sid}&courseId={cid}&limit=200", headers=headers).json()


def _predict(client, headers, **body):
    res = client.post("/api/predict", headers=headers, json=body)
    assert res.status_code == 200, res.text
    return res.json()


def test_viewing_a_prediction_stores_nothing(client, teacher1):
    sid, cid = _pair(client, teacher1)
    before = len(client.get("/api/predictions?limit=200", headers=teacher1).json())
    for _ in range(2):
        assert _predict(client, teacher1, studentId=sid)["saved"] is False           # what "Inspect" does
        assert _predict(client, teacher1, studentId=sid, courseId=cid)["saved"] is False
    assert len(client.get("/api/predictions?limit=200", headers=teacher1).json()) == before


def test_saving_the_same_result_again_reuses_the_record(client, teacher1):
    sid, cid = _pair(client, teacher1)
    first = _predict(client, teacher1, studentId=sid, courseId=cid, save=True)
    count = len(_history(client, teacher1, sid, cid))
    again = _predict(client, teacher1, studentId=sid, courseId=cid, save=True)
    assert again["prediction_id"] == first["prediction_id"]
    assert len(_history(client, teacher1, sid, cid)) == count
    # a teacher who only looks is told which stored record this result is, so earlier feedback can be shown
    assert _predict(client, teacher1, studentId=sid, courseId=cid)["prediction_id"] == first["prediction_id"]


def test_a_changed_result_is_a_new_history_record(client, teacher1):
    sid, cid = _pair(client, teacher1)
    base = _predict(client, teacher1, studentId=sid, courseId=cid, save=True)
    changed = _predict(client, teacher1, studentId=sid, courseId=cid, save=True, attendance=5, midterm_marks=3)
    assert changed["prediction_id"] != base["prediction_id"]
    back = _predict(client, teacher1, studentId=sid, courseId=cid, save=True)  # changing back is a change too
    assert back["prediction_id"] not in (base["prediction_id"], changed["prediction_id"])
    assert _history(client, teacher1, sid, cid)[0]["id"] == back["prediction_id"]


def test_running_the_batch_twice_stores_nothing_new(client, teacher1):
    assert client.post("/api/predict/batch", headers=teacher1, json={}).status_code == 200
    again = client.post("/api/predict/batch", headers=teacher1, json={}).json()
    assert again["saved"] is True and again["predicted"] > 0 and again["recorded"] == 0


def test_feedback_on_a_viewed_result_is_stored_once(client, teacher1):
    sid, cid = _pair(client, teacher1, index=1)
    shown = _predict(client, teacher1, studentId=sid, courseId=cid)
    body = {"studentId": sid, "courseId": cid, "verdict": "correct"}
    first = client.post("/api/feedback", headers=teacher1, json=body).json()
    assert first["predictedProbability"] == shown["risk_probability"]
    second = client.post("/api/feedback", headers=teacher1, json=body).json()
    assert second["predictionId"] == first["predictionId"] and second["updated"] is True
    assert second["id"] == first["id"]


def test_the_duplicate_batch_route_is_gone(client, teacher1):
    assert client.post("/api/teacher/predict-batch", headers=teacher1).status_code in (404, 405)


def test_attendance_and_marks_rows_carry_the_university_student_id(client, admin):
    codes = {s["id"]: s["studentCode"] for s in client.get("/api/students", headers=admin).json()}
    for path in ("/api/attendance", "/api/marks"):
        rows = client.get(path, headers=admin).json()
        assert rows and all(r["studentCode"] == codes[r["studentId"]] for r in rows)
