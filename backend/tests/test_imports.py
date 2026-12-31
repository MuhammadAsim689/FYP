"""Bulk upload: students and courses (admin), marks and attendance (course teacher)."""

import io

import pytest
from openpyxl import Workbook, load_workbook

STUDENT_HEADER = ["Student ID", "Name", "Email", "Department", "Semester", "CGPA", "Course Codes"]


def _xlsx(header, rows, sheet="Students", number_format=None):
    workbook = Workbook()
    ws = workbook.active
    ws.title = sheet
    ws.append(header)
    for row in rows:
        ws.append(row)
    if number_format:
        column, fmt = number_format
        for cell in ws[column][1:]:
            cell.number_format = fmt
    out = io.BytesIO()
    workbook.save(out)
    return out.getvalue()


def _upload(client, headers, path, data, commit=False, name="file.xlsx"):
    return client.post(path, headers=headers, files={"file": (name, data)}, data={"commit": str(commit).lower()})


def _courses(client, admin):
    return {c["code"]: c for c in client.get("/api/courses", headers=admin).json()}


def _students(client, admin):
    return {s["studentCode"]: s for s in client.get("/api/students", headers=admin).json()}


def _enrolled(client, admin, student_id):
    return {e["courseId"] for e in client.get(f"/api/enrollments?studentId={student_id}", headers=admin).json()}


@pytest.fixture
def cleanup(client, admin):
    """Removes the students and courses a test created."""
    students, courses = [], []
    yield students, courses
    for code, s in _students(client, admin).items():
        if code in students:
            client.delete(f"/api/students/{s['id']}", headers=admin)
    for code, c in _courses(client, admin).items():
        if code in courses:
            client.delete(f"/api/courses/{c['id']}", headers=admin)


# ---------------------------------------------------------------- students
def test_only_the_admin_uploads_students(client, teacher1, student):
    data = _xlsx(STUDENT_HEADER, [])
    for who in (teacher1, student):
        assert client.get("/api/imports/students/template", headers=who).status_code == 403
        assert _upload(client, who, "/api/imports/students", data).status_code == 403
    assert _upload(client, {}, "/api/imports/students", data).status_code == 401


def test_student_template_lists_the_columns_and_courses(client, admin):
    res = client.get("/api/imports/students/template", headers=admin)
    assert res.status_code == 200
    workbook = load_workbook(io.BytesIO(res.content))
    assert workbook.sheetnames == ["Students", "Courses", "How to use"]
    assert [c.value for c in workbook["Students"][1]][:5] == STUDENT_HEADER[:5]
    assert {r[0].value for r in workbook["Courses"].iter_rows(min_row=2)} == set(_courses(client, admin))


def test_students_are_previewed_then_created_with_their_courses(client, admin, cleanup):
    cleanup[0].extend(["IMP-1", "IMP-2"])
    codes = list(_courses(client, admin))[:2]
    data = _xlsx(STUDENT_HEADER, [
        ["IMP-1", "Import One", "Imp.One@demo.com", "computer science", 6, 3.4, f"{codes[0]}, {codes[1].lower()}"],
        ["IMP-2", "Import Two", "imp.two@demo.com", "Computer Science", 2, None, None],
    ])
    preview = _upload(client, admin, "/api/imports/students", data).json()
    assert preview["committed"] is False and preview["summary"]["create"] == 2 and preview["summary"]["error"] == 0
    assert preview["credentials"] == [] and "IMP-1" not in _students(client, admin)      # nothing saved yet

    done = _upload(client, admin, "/api/imports/students", data, commit=True).json()
    assert done["committed"] is True and [c["studentCode"] for c in done["credentials"]] == ["IMP-1", "IMP-2"]
    one = _students(client, admin)["IMP-1"]
    assert (one["email"], one["department"], one["semester"], one["cgpa"], one["backlogs"]) == (
        "imp.one@demo.com", "Computer Science", 6, 3.4, 0)
    assert _enrolled(client, admin, one["id"]) == {_courses(client, admin)[c]["id"] for c in codes}
    for c in done["credentials"]:
        assert c["temporaryPassword"].isalnum() and c["temporaryPassword"][0].isalpha()
        assert len(c["temporaryPassword"]) == 12
    login = client.post("/api/auth/login", json={"email": "imp.one@demo.com",
                                                 "password": done["credentials"][0]["temporaryPassword"]})
    assert login.status_code == 200 and login.json()["user"]["role"] == "student"

    again = _upload(client, admin, "/api/imports/students", data, commit=True).json()   # no duplicates
    assert again["summary"]["unchanged"] == 2 and again["credentials"] == []


def test_uploading_an_existing_student_updates_and_only_adds_courses(client, admin, cleanup):
    cleanup[0].append("IMP-3")
    first, second = list(_courses(client, admin))[:2]
    header = STUDENT_HEADER
    _upload(client, admin, "/api/imports/students", _xlsx(header, [
        ["IMP-3", "Three", "imp.three@demo.com", "Computer Science", 3, 2.5, first]]), commit=True)
    change = _xlsx(header, [["IMP-3", None, None, None, 4, None, second]])
    preview = _upload(client, admin, "/api/imports/students", change).json()
    assert preview["rows"][0]["action"] == "update" and any("Semester: 3 → 4" in d for d in preview["rows"][0]["details"])
    _upload(client, admin, "/api/imports/students", change, commit=True)
    s = _students(client, admin)["IMP-3"]
    assert (s["name"], s["semester"], s["cgpa"]) == ("Three", 4, 2.5)                   # blanks left alone
    courses = _courses(client, admin)
    assert _enrolled(client, admin, s["id"]) == {courses[first]["id"], courses[second]["id"]}


def test_any_error_blocks_the_whole_student_file(client, admin, cleanup):
    cleanup[0].extend(["IMP-4", "IMP-5"])
    data = _xlsx(STUDENT_HEADER, [
        ["IMP-4", "Good Row", "imp.four@demo.com", "Computer Science", 3, 3.0, None],
        ["IMP-5", "Bad Row", "admin@demo.com", "Computer Science", 99, 7, "NOPE-1"],
        ["IMP-4", "Twice", "imp.six@demo.com", "Computer Science", 3, 3.0, None],
        [None, "No Id", "imp.seven@demo.com", "Computer Science", 3, 3.0, None],
        ["IMP-8", None, None, None, None, None, None],
    ])
    preview = _upload(client, admin, "/api/imports/students", data).json()
    assert preview["summary"]["error"] == 4 and preview["summary"]["create"] == 1
    problems = " ".join(preview["rows"][1]["errors"])
    assert "another account" in problems and "NOPE-1" in problems and "Semester" in problems and "CGPA" in problems
    res = _upload(client, admin, "/api/imports/students", data, commit=True)
    assert res.status_code == 422 and "Nothing was saved" in res.json()["error"]
    assert "IMP-4" not in _students(client, admin)


def test_unreadable_or_wrong_files_are_refused(client, admin):
    assert _upload(client, admin, "/api/imports/students", b"x", name="a.pdf").status_code == 400
    assert _upload(client, admin, "/api/imports/students", b"not a workbook").status_code == 400
    assert _upload(client, admin, "/api/imports/students", _xlsx(["Name"], [["x"]])).status_code == 400
    assert _upload(client, admin, "/api/imports/students", _xlsx(STUDENT_HEADER, [])).status_code == 400


def test_csv_works_and_marks_columns_are_reported_as_ignored(client, admin):
    csv = "Student ID,Name,Email,Department,Semester,Midterm\nIMP-9,Csv,imp.nine@demo.com,Computer Science,1,55\n"
    body = _upload(client, admin, "/api/imports/students", csv.encode(), name="s.csv").json()
    assert body["summary"]["create"] == 1 and body["ignoredColumns"] == ["Midterm"] and body["notes"]


# ---------------------------------------------------------------- the student form's course list
def test_editing_a_student_sets_their_courses(client, admin, cleanup):
    cleanup[0].append("IMP-10")
    courses = [c["id"] for c in _courses(client, admin).values()][:3]
    sid = client.post("/api/students", headers=admin, json={
        "name": "Ten", "email": "imp.ten@demo.com", "studentCode": "IMP-10", "courseIds": courses[:2]}).json()["id"]
    assert client.put(f"/api/students/{sid}", headers=admin, json={"name": "Ten B"}).status_code == 200
    assert _enrolled(client, admin, sid) == set(courses[:2])                            # omitted: unchanged
    client.put(f"/api/students/{sid}", headers=admin, json={"courseIds": courses[1:]})
    assert _enrolled(client, admin, sid) == set(courses[1:])
    bad = client.put(f"/api/students/{sid}", headers=admin, json={"name": "No", "courseIds": [987654]})
    assert bad.status_code == 400 and _enrolled(client, admin, sid) == set(courses[1:])
    assert _students(client, admin)["IMP-10"]["name"] == "Ten B"                        # nothing half-saved
    client.put(f"/api/students/{sid}", headers=admin, json={"courseIds": []})
    assert _enrolled(client, admin, sid) == set()


# ---------------------------------------------------------------- marks and attendance
@pytest.fixture
def lab_course(client, admin, cleanup):
    """A course of teacher@demo.com (with a lab) holding two new students."""
    cleanup[0].extend(["IMP-M1", "IMP-M2"])
    cleanup[1].append("IMP-101")
    teacher_id = next(t["id"] for t in client.get("/api/teachers", headers=admin).json() if t["email"] == "teacher@demo.com")
    course = client.post("/api/courses", headers=admin, json={
        "code": "IMP-101", "name": "Import Lab Course", "department": "Computer Science", "semester": 1,
        "hasLab": True, "teacherId": teacher_id}).json()
    for n in (1, 2):
        client.post("/api/students", headers=admin, json={
            "name": f"Marks {n}", "email": f"imp.m{n}@demo.com", "studentCode": f"IMP-M{n}", "courseIds": [course["id"]]})
    return course


def _marks(client, headers, course_id):
    return {m["studentCode"]: m for m in client.get(f"/api/marks?courseId={course_id}", headers=headers).json()}


def _attendance(client, headers, course_id):
    return {a["studentCode"]: a for a in client.get(f"/api/attendance?courseId={course_id}", headers=headers).json()}


def test_only_the_course_teacher_uploads_marks(client, admin, teacher2, student, lab_course):
    path = f"/api/imports/courses/{lab_course['id']}"
    data = _xlsx(["Student ID", "Midterm"], [["IMP-M1", 50]], "Marks")
    for who in (admin, teacher2, student):
        assert _upload(client, who, path, data, commit=True).status_code == 403
        assert client.get(f"{path}/template", headers=who).status_code == 403


def test_marks_and_attendance_are_uploaded_and_round_trip(client, teacher1, lab_course):
    path = f"/api/imports/courses/{lab_course['id']}"
    header = ["Student ID", "Quiz 1", "Quiz 2", "Assignment 1", "Midterm", "Lab Assignment", "Lab Mid",
              "Total Classes", "Attended Classes"]
    data = _xlsx(header, [["IMP-M1", 80, 90, 70, 65.5, 60, 55, 20, 18], ["IMP-M2", 40, None, None, None, None, None, None, None]], "Marks")
    preview = _upload(client, teacher1, path, data).json()
    assert preview["summary"]["update"] == 2 and _marks(client, teacher1, lab_course["id"]) == {}
    assert _upload(client, teacher1, path, data, commit=True).json()["committed"] is True
    one = _marks(client, teacher1, lab_course["id"])["IMP-M1"]
    assert (one["quizMarks"], one["quizAvg"], one["assignmentAvg"], one["midtermMarks"], one["labMidAvg"]) == (
        [80, 90], 85, 70, 65.5, 55)
    two = _marks(client, teacher1, lab_course["id"])["IMP-M2"]
    assert two["quizAvg"] == 40 and two["midtermMarks"] is None                          # blank is not 0
    attendance = _attendance(client, teacher1, lab_course["id"])
    assert (attendance["IMP-M1"]["totalClasses"], attendance["IMP-M1"]["attendedClasses"]) == (20, 18)
    assert "IMP-M2" not in attendance

    # the downloaded template holds exactly what is saved, so uploading it back changes nothing
    template = client.get(f"{path}/template", headers=teacher1).content
    same = _upload(client, teacher1, path, template).json()
    assert same["summary"] == {"create": 0, "update": 0, "unchanged": 2, "error": 0, "total": 2}


def test_a_blank_cell_keeps_the_mark_and_percent_cells_are_understood(client, teacher1, lab_course):
    path = f"/api/imports/courses/{lab_course['id']}"
    _upload(client, teacher1, path, _xlsx(["Student ID", "Quiz 1", "Midterm"], [["IMP-M1", 80, 70]], "Marks"), commit=True)
    change = _xlsx(["Student ID", "Quiz 1", "Quiz 2", "Midterm"], [["IMP-M1", None, 60, None]], "Marks")
    _upload(client, teacher1, path, change, commit=True)
    row = _marks(client, teacher1, lab_course["id"])["IMP-M1"]
    assert row["quizMarks"] == [80, 60] and row["midtermMarks"] == 70
    percent = _xlsx(["Student ID", "Midterm"], [["IMP-M1", 0.85]], "Marks", number_format=("B", "0%"))
    _upload(client, teacher1, path, percent, commit=True)
    assert _marks(client, teacher1, lab_course["id"])["IMP-M1"]["midtermMarks"] == 85


def test_any_error_blocks_the_whole_marks_file(client, teacher1, lab_course):
    path = f"/api/imports/courses/{lab_course['id']}"
    header = ["Student ID", "Quiz 2", "Midterm", "Total Classes", "Attended Classes"]
    data = _xlsx(header, [
        ["IMP-M1", None, 50, 10, 9],
        ["IMP-M2", 70, 120, 5, 9],
        ["NOT-HERE", None, 50, None, None],
        ["IMP-M1", None, "absent", None, None],
    ], "Marks")
    preview = _upload(client, teacher1, path, data).json()
    assert preview["summary"]["error"] == 3
    problems = " ".join(preview["rows"][1]["errors"])
    assert "Quiz 1 first" in problems and "between 0 and 100" in problems and "cannot be more" in problems
    assert _upload(client, teacher1, path, data, commit=True).status_code == 422
    assert _marks(client, teacher1, lab_course["id"]) == {}


def test_attendance_totals_cannot_contradict_classes_recorded_by_date(client, teacher1, lab_course):
    ids = {s["studentCode"]: s["id"] for s in client.get("/api/students", headers=teacher1).json()}
    client.post("/api/attendance/session", headers=teacher1, json={
        "courseId": lab_course["id"], "date": "2026-01-05",
        "records": [{"studentId": ids["IMP-M1"], "present": True}]})
    path = f"/api/imports/courses/{lab_course['id']}"
    header = ["Student ID", "Total Classes", "Attended Classes"]
    wrong = _upload(client, teacher1, path, _xlsx(header, [["IMP-M1", 10, 0]], "Marks")).json()
    assert "recorded by date" in wrong["rows"][0]["errors"][0]
    right = _upload(client, teacher1, path, _xlsx(header, [["IMP-M1", 10, 8]], "Marks"), commit=True)
    assert right.status_code == 200
    assert _attendance(client, teacher1, lab_course["id"])["IMP-M1"]["attendedClasses"] == 8


def test_lab_columns_are_refused_for_a_course_without_a_lab(client, admin, teacher1, lab_course):
    client.put(f"/api/courses/{lab_course['id']}", headers=admin, json={"hasLab": False})
    path = f"/api/imports/courses/{lab_course['id']}"
    body = _upload(client, teacher1, path, _xlsx(["Student ID", "Lab Mid"], [["IMP-M1", 50]], "Marks")).json()
    assert "no lab" in body["rows"][0]["errors"][0]
    header = [c.value for c in load_workbook(io.BytesIO(client.get(f"{path}/template", headers=teacher1).content))["Marks"][1]]
    assert "Lab Mid" not in header and "Quiz 1" in header
