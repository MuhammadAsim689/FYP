def _batch(client, headers, **body):
    return client.post("/api/predict/batch", headers=headers, json=body)


def _saved_count(client, headers):
    return len(client.get("/api/predictions?limit=200", headers=headers).json())


def test_admin_can_predict_everyone_or_one_semester(client, admin):
    everyone = _batch(client, admin)
    assert everyone.status_code == 200, everyone.text
    body = everyone.json()
    assert body["predicted"] == len(body["results"]) > 0
    assert body["at_risk"] + body["on_track"] == body["predicted"]
    assert body["students"] == len({r["studentId"] for r in body["results"]})
    assert body["saved"] is False and {"studentName", "studentCode", "semester"} <= set(body["results"][0])

    semester = next(r["courseSemester"] for r in body["results"] if r["courseSemester"])
    one = _batch(client, admin, semester=semester).json()
    assert 0 < one["predicted"] < body["predicted"]
    assert {r["courseSemester"] for r in one["results"]} == {semester}
    assert _batch(client, admin, semester=11).json()["predicted"] == 0

    # a course from another semester gives nothing: the course list in the page only offers the semester's courses
    other = next(c for c in client.get("/api/courses", headers=admin).json() if c["semester"] != semester)
    assert _batch(client, admin, semester=semester, courseId=other["id"]).json()["predicted"] == 0
    same = next(c for c in client.get("/api/courses", headers=admin).json() if c["semester"] == semester and c["studentCount"])
    both = _batch(client, admin, semester=semester, courseId=same["id"]).json()
    assert both["predicted"] > 0 and {r["courseId"] for r in both["results"]} == {same["id"]}


def test_admin_can_narrow_to_one_course(client, admin):
    course = next(c for c in client.get("/api/courses", headers=admin).json() if c["studentCount"])
    out = _batch(client, admin, courseId=course["id"]).json()
    assert 0 < out["predicted"] <= course["studentCount"]
    assert {r["courseId"] for r in out["results"]} == {course["id"]}
    assert _batch(client, admin, courseId=987654).status_code == 404


def test_teacher_only_scores_their_own_students_and_the_run_is_stored(client, admin, teacher1, teacher2):
    mine = {s["id"] for s in client.get("/api/teacher/students", headers=teacher1).json()}
    before = _saved_count(client, teacher1)
    out = _batch(client, teacher1)
    assert out.status_code == 200 and out.json()["saved"] is True
    assert {r["studentId"] for r in out.json()["results"]} <= mine
    assert out.json()["predicted"] < _batch(client, admin).json()["predicted"]
    assert _saved_count(client, teacher1) > before

    theirs = next(c["id"] for c in client.get("/api/courses", headers=teacher2).json())
    assert _batch(client, teacher1, courseId=theirs).status_code == 403


def test_admin_run_is_not_stored_and_students_cannot_use_it(client, admin, student):
    before = _saved_count(client, admin)
    assert _batch(client, admin).status_code == 200
    assert _saved_count(client, admin) == before
    assert _batch(client, student).status_code == 403
    assert client.post("/api/predict/batch", json={}).status_code == 401
