"""Class attendance checklist, spreadsheet import, and who may change attendance and delete students."""

import io

from openpyxl import Workbook, load_workbook


def _course(client, headers, name):
    return next(c["id"] for c in client.get("/api/courses", headers=headers).json() if c["name"] == name)


def _totals(client, headers, course):
    return {r["studentId"]: (r["totalClasses"], r["attendedClasses"])
            for r in client.get(f"/api/attendance?courseId={course}", headers=headers).json()}


def _sheet(client, headers, course, date):
    res = client.get(f"/api/attendance/sheet?courseId={course}&date={date}", headers=headers)
    assert res.status_code == 200, res.text
    return res.json()


def _xlsx(rows):
    wb = Workbook()
    for row in rows:
        wb.active.append(row)
    out = io.BytesIO()
    wb.save(out)
    return out.getvalue()


XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def test_checklist_updates_totals_and_resubmitting_a_date_does_not_double_count(client, teacher1):
    ml = _course(client, teacher1, "Machine Learning")
    sheet = _sheet(client, teacher1, ml, "2020-01-06")
    assert sheet["recorded"] is False and all(s["present"] is None for s in sheet["students"])
    ids = [s["studentId"] for s in sheet["students"]]
    assert len(ids) >= 2
    before = _totals(client, teacher1, ml)

    body = {"courseId": ml, "date": "2020-01-06",
            "records": [{"studentId": sid, "present": i == 0} for i, sid in enumerate(ids)]}
    res = client.post("/api/attendance/session", headers=teacher1, json=body)
    assert res.status_code == 200 and res.json()["present"] == 1 and res.json()["absent"] == len(ids) - 1

    after = _totals(client, teacher1, ml)
    for i, sid in enumerate(ids):
        old_total, old_attended = before.get(sid, (0, 0))
        assert after[sid] == (old_total + 1, old_attended + (1 if i == 0 else 0))

    again = _sheet(client, teacher1, ml, "2020-01-06")
    assert again["recorded"] is True
    saved = {s["studentId"]: s["present"] for s in again["students"]}
    assert saved[ids[0]] is True and all(saved[sid] is False for sid in ids[1:])

    body["records"] = [{"studentId": sid, "present": True} for sid in ids]
    assert client.post("/api/attendance/session", headers=teacher1, json=body).status_code == 200
    final = _totals(client, teacher1, ml)
    for sid in ids:
        old_total, old_attended = before.get(sid, (0, 0))
        assert final[sid] == (old_total + 1, old_attended + 1)


def test_checklist_is_limited_to_the_teachers_own_course_and_enrolled_students(client, teacher1, teacher2, admin):
    ml = _course(client, teacher1, "Machine Learning")
    se = _course(client, teacher2, "Software Engineering")
    ml_students = _sheet(client, teacher1, ml, "2020-01-07")["students"]
    se_students = _sheet(client, teacher2, se, "2020-01-07")["students"]

    assert client.get(f"/api/attendance/sheet?courseId={ml}", headers=teacher2).status_code == 403
    assert client.get(f"/api/attendance/template?courseId={ml}", headers=teacher2).status_code == 403
    other = {"courseId": ml, "date": "2020-01-07", "records": [{"studentId": ml_students[0]["studentId"], "present": True}]}
    assert client.post("/api/attendance/session", headers=teacher2, json=other).status_code == 403
    assert client.post("/api/attendance/sheet/parse", headers=teacher2, data={"courseId": ml},
                       files={"file": ("a.xlsx", _xlsx([["Student ID", "Status"]]), XLSX)}).status_code == 403

    stranger = next((s for s in se_students if s["studentId"] not in {m["studentId"] for m in ml_students}), None)
    if stranger:
        bad = {"courseId": ml, "date": "2020-01-07", "records": [{"studentId": stranger["studentId"], "present": True}]}
        assert client.post("/api/attendance/session", headers=teacher1, json=bad).status_code == 403


def test_checklist_rejects_bad_input_and_students(client, teacher1, student):
    ml = _course(client, teacher1, "Machine Learning")
    sid = _sheet(client, teacher1, ml, "2020-01-08")["students"][0]["studentId"]
    entry = {"studentId": sid, "present": True}
    assert client.post("/api/attendance/session", headers=teacher1,
                       json={"courseId": ml, "date": "2999-01-01", "records": [entry]}).status_code == 422
    assert client.post("/api/attendance/session", headers=teacher1,
                       json={"courseId": ml, "date": "2020-01-08", "records": [entry, entry]}).status_code == 422
    assert client.post("/api/attendance/session", headers=teacher1,
                       json={"courseId": ml, "date": "2020-01-08", "records": []}).status_code == 422
    assert client.post("/api/attendance/session", headers=student,
                       json={"courseId": ml, "date": "2020-01-08", "records": [entry]}).status_code == 403
    assert client.get(f"/api/attendance/sheet?courseId={ml}", headers=student).status_code == 403


def test_spreadsheet_prefills_the_checklist_and_reports_problems(client, teacher1):
    ml = _course(client, teacher1, "Machine Learning")
    students = _sheet(client, teacher1, ml, "2020-01-09")["students"]
    a, b = students[0], students[1]
    sheet = _xlsx([
        ["Student ID", "Name", "Status"],
        [a["studentCode"], a["name"], "Present"],
        [b["studentCode"], b["name"], "A"],
        ["NOPE-1", "Nobody", "Present"],
        [a["studentCode"], a["name"], "maybe"],
    ])
    res = client.post("/api/attendance/sheet/parse", headers=teacher1, data={"courseId": ml},
                      files={"file": ("attendance.xlsx", sheet, XLSX)})
    assert res.status_code == 200, res.text
    out = res.json()
    assert {r["studentId"]: r["present"] for r in out["records"]} == {a["studentId"]: True, b["studentId"]: False}
    assert len(out["problems"]) == 2 and {p["row"] for p in out["problems"]} == {4, 5}
    assert _sheet(client, teacher1, ml, "2020-01-09")["recorded"] is False


def test_csv_import_and_bad_files(client, teacher1):
    ml = _course(client, teacher1, "Machine Learning")
    first = _sheet(client, teacher1, ml, "2020-01-10")["students"][0]
    csv_bytes = f"Email,Attendance\n{first['email']},yes\n".encode()
    res = client.post("/api/attendance/sheet/parse", headers=teacher1, data={"courseId": ml},
                      files={"file": ("a.csv", csv_bytes, "text/csv")})
    assert res.status_code == 200 and res.json()["records"] == [{"studentId": first["studentId"], "present": True}]

    def parse(name, data):
        return client.post("/api/attendance/sheet/parse", headers=teacher1, data={"courseId": ml},
                           files={"file": (name, data, "application/octet-stream")})

    assert parse("a.xls", b"x").status_code == 400
    assert parse("a.xlsx", b"not a zip").status_code == 400
    assert parse("a.csv", b"Name,Mark\nx,1\n").status_code == 400
    assert parse("a.csv", b"").status_code == 400
    assert parse("a.csv", b"x" * (2 * 1024 * 1024 + 1)).status_code == 413


def test_template_lists_the_enrolled_students(client, teacher1):
    ml = _course(client, teacher1, "Machine Learning")
    res = client.get(f"/api/attendance/template?courseId={ml}", headers=teacher1)
    assert res.status_code == 200 and res.headers["content-type"].startswith(XLSX)
    rows = list(load_workbook(io.BytesIO(res.content)).active.iter_rows(values_only=True))
    assert rows[0] == ("Student ID", "Name", "Status")
    roster = _sheet(client, teacher1, ml, "2020-01-11")["students"]
    assert {r[1] for r in rows[1:]} == {s["name"] for s in roster}

    filled = _xlsx([list(rows[0])] + [[r[0], r[1], "Present"] for r in rows[1:]])
    out = client.post("/api/attendance/sheet/parse", headers=teacher1, data={"courseId": ml},
                      files={"file": ("t.xlsx", filled, XLSX)}).json()
    assert out["problems"] == [] and out["notInFile"] == [] and len(out["records"]) == len(roster)


def test_only_admin_can_delete_a_student(client, admin, teacher1, student):
    victim = client.get("/api/students", headers=admin).json()[0]["id"]
    assert client.delete(f"/api/students/{victim}", headers=teacher1).status_code == 403
    assert client.delete(f"/api/students/{victim}", headers=student).status_code == 403
    assert client.delete(f"/api/users/{victim}", headers=teacher1).status_code == 403
    still_there = {s["id"] for s in client.get("/api/students", headers=admin).json()}
    assert victim in still_there


def test_teacher_cannot_delete_marks_or_attendance_records(client, teacher1, admin):
    mark = client.get("/api/marks", headers=teacher1).json()[0]
    attendance = client.get("/api/attendance", headers=teacher1).json()[0]
    assert client.delete(f"/api/marks/{mark['id']}", headers=teacher1).status_code == 403
    assert client.delete(f"/api/attendance/{attendance['id']}", headers=teacher1).status_code == 403
    assert mark["id"] in {m["id"] for m in client.get("/api/marks", headers=teacher1).json()}
    assert attendance["id"] in {a["id"] for a in client.get("/api/attendance", headers=teacher1).json()}
    assert client.put(f"/api/attendance/{attendance['id']}", headers=teacher1,
                      json={"totalClasses": attendance["totalClasses"]}).status_code == 200


def test_admin_can_view_attendance_but_not_change_it(client, admin, teacher1):
    ml = _course(client, teacher1, "Machine Learning")
    sheet = _sheet(client, teacher1, ml, "2020-01-12")["students"]
    record = client.get("/api/attendance", headers=admin).json()[0]
    assert client.get("/api/attendance", headers=admin).status_code == 200
    assert client.post("/api/attendance", headers=admin, json={
        "studentId": sheet[0]["studentId"], "courseId": ml, "totalClasses": 5, "attendedClasses": 5}).status_code == 403
    assert client.put(f"/api/attendance/{record['id']}", headers=admin, json={"totalClasses": 9}).status_code == 403
    assert client.delete(f"/api/attendance/{record['id']}", headers=admin).status_code == 403
    entry = [{"studentId": sheet[0]["studentId"], "present": True}]
    assert client.post("/api/attendance/session", headers=admin, json={"courseId": ml, "date": "2020-01-12", "records": entry}).status_code == 403
    assert client.get(f"/api/attendance/sheet?courseId={ml}", headers=admin).status_code == 403
    assert client.get(f"/api/attendance/template?courseId={ml}", headers=admin).status_code == 403
    assert client.post("/api/attendance/sheet/parse", headers=admin, data={"courseId": ml},
                       files={"file": ("a.csv", b"Student ID,Status\n", "text/csv")}).status_code == 403


def test_attendance_shows_the_last_class_date_and_a_dated_history(client, admin, teacher1, teacher2):
    ml = _course(client, teacher1, "Machine Learning")
    ids = [s["studentId"] for s in _sheet(client, teacher1, ml, "2020-02-03")["students"]]
    body = {"courseId": ml, "records": [{"studentId": sid, "present": i == 0} for i, sid in enumerate(ids)]}
    for day in ("2020-02-03", "2020-02-10"):
        assert client.post("/api/attendance/session", headers=teacher1, json={**body, "date": day}).status_code == 200

    rows = {r["studentId"]: r for r in client.get(f"/api/attendance?courseId={ml}", headers=teacher1).json()}
    assert rows[ids[0]]["lastClassDate"] == "2020-02-10"
    assert any(r["lastClassDate"] == "2020-02-10" for r in client.get("/api/attendance", headers=admin).json())

    history = client.get(f"/api/attendance/history?courseId={ml}", headers=teacher1).json()
    by_date = {h["date"]: h for h in history}
    assert by_date["2020-02-10"] == {"date": "2020-02-10", "students": len(ids), "present": 1}
    assert [h["date"] for h in history] == sorted(by_date, reverse=True)

    assert client.get(f"/api/attendance/history?courseId={ml}", headers=admin).status_code == 403
    assert client.get(f"/api/attendance/history?courseId={ml}", headers=teacher2).status_code == 403
