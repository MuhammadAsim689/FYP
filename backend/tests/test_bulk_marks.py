"""Entering one assessment (Quiz 3, Midterm, ...) for a whole class at once.

These tests work on two freshly created students so the seeded marks other tests read are never touched."""

import pytest


@pytest.fixture(scope="module")
def fresh(client, admin, teacher1):
    """(course id, [two new students enrolled in it])"""
    ml = next(c["id"] for c in client.get("/api/courses", headers=teacher1).json() if c["name"] == "Machine Learning")
    ids = []
    for n in (1, 2):
        created = client.post("/api/students", headers=admin, json={
            "name": f"Bulk Test {n}", "email": f"bulk.test{n}@demo.com", "studentCode": f"B-00{n}",
            "department": "Computer Science", "semester": 6, "cgpa": 3.0}).json()
        assert client.post("/api/enrollments", headers=admin, json={"studentId": created["id"], "courseId": ml}).status_code == 201
        ids.append(created["id"])
    return ml, ids


def _courses(client, headers):
    return client.get("/api/courses", headers=headers).json()


def _roster_ids(client, headers, course_id):
    return [e["studentId"] for e in client.get(f"/api/enrollments?courseId={course_id}", headers=headers).json()
            if e["courseId"] == course_id]


def _records(client, headers, course_id):
    return {r["studentId"]: r for r in client.get(f"/api/marks?courseId={course_id}", headers=headers).json()}


def _bulk(client, headers, course_id, assessment, entries, number=None):
    body = {"courseId": course_id, "assessment": assessment, "entries": entries}
    if number is not None:
        body["number"] = number
    return client.post("/api/marks/bulk", headers=headers, json=body)


def test_midterm_for_the_whole_class_skips_blanks_and_never_stores_zero(client, teacher1, fresh):
    course, (first, second) = fresh
    res = _bulk(client, teacher1, course, "midterm", [{"studentId": first, "mark": 71.5}, {"studentId": second, "mark": None}])
    assert res.status_code == 200 and res.json() == {"saved": 1, "skipped": 1}
    records = _records(client, teacher1, course)
    assert records[first]["midtermMarks"] == 71.5
    assert second not in records


def test_next_quiz_is_added_and_an_existing_one_is_replaced(client, teacher1, fresh):
    course, (sid, _) = fresh
    count = 0
    res = _bulk(client, teacher1, course, "quiz", [{"studentId": sid, "mark": 80}], number=count + 1)
    assert res.status_code == 200, res.text
    rec = _records(client, teacher1, course)[sid]
    assert rec["quizMarks"][count] == 80 and rec["quizCount"] == count + 1
    assert rec["quizAvg"] == round(sum(rec["quizMarks"]) / len(rec["quizMarks"]), 2)

    assert _bulk(client, teacher1, course, "quiz", [{"studentId": sid, "mark": 90}], number=count + 1).status_code == 200
    rec = _records(client, teacher1, course)[sid]
    assert rec["quizMarks"][count] == 90 and rec["quizCount"] == count + 1


def test_a_quiz_cannot_skip_ahead_and_nothing_is_saved_when_one_row_is_wrong(client, teacher1, fresh):
    course, (first, second) = fresh
    before = _records(client, teacher1, course)
    res = _bulk(client, teacher1, course, "assignment",
                [{"studentId": second, "mark": 40}, {"studentId": first, "mark": 50}], number=15)
    assert res.status_code == 422 and "before" in res.json()["error"]
    assert _records(client, teacher1, course) == before


def test_lab_marks_only_for_lab_courses(client, admin, teacher1, fresh):
    mine = _courses(client, teacher1)
    _, (sid, _) = fresh
    no_lab = next((c for c in mine if not c["hasLab"]), None)
    with_lab = next((c for c in mine if c["hasLab"]), None)
    assert no_lab or with_lab
    if no_lab:
        assert client.post("/api/enrollments", headers=admin, json={"studentId": sid, "courseId": no_lab["id"]}).status_code in (201, 409)
        res = _bulk(client, teacher1, no_lab["id"], "labMid", [{"studentId": sid, "mark": 50}])
        assert res.status_code == 422 and "no lab" in res.json()["error"]
    if with_lab:
        assert client.post("/api/enrollments", headers=admin, json={"studentId": sid, "courseId": with_lab["id"]}).status_code in (201, 409)
        assert _bulk(client, teacher1, with_lab["id"], "labAssignment", [{"studentId": sid, "mark": 66}]).status_code == 200
        assert _records(client, teacher1, with_lab["id"])[sid]["labAssignmentAvg"] == 66


def test_bulk_marks_permissions_and_validation(client, teacher1, teacher2, admin, student):
    ml_course = _courses(client, teacher1)[0]["id"]
    sid = _roster_ids(client, teacher1, ml_course)[0]
    entry = [{"studentId": sid, "mark": 50}]
    assert _bulk(client, teacher2, ml_course, "midterm", entry).status_code == 403   # someone else's course
    assert _bulk(client, admin, ml_course, "midterm", entry).status_code == 403
    assert _bulk(client, student, ml_course, "midterm", entry).status_code == 403
    other = _courses(client, teacher2)[0]["id"]
    foreign = _roster_ids(client, teacher2, other)[0]
    assert _bulk(client, teacher1, ml_course, "midterm", [{"studentId": foreign, "mark": 50}]).status_code == 403
    assert _bulk(client, teacher1, ml_course, "midterm", [{"studentId": sid, "mark": 101}]).status_code == 422
    assert _bulk(client, teacher1, ml_course, "midterm", [{"studentId": sid, "mark": -1}]).status_code == 422
    assert _bulk(client, teacher1, ml_course, "quiz", entry).status_code == 422
    assert _bulk(client, teacher1, ml_course, "midterm", entry + entry).status_code == 422
    assert _bulk(client, teacher1, ml_course, "midterm", []).status_code == 422
