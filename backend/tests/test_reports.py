import io

from openpyxl import load_workbook


def _export(client, headers, ids):
    return client.post("/api/reports/students/export", headers=headers, json={"studentIds": ids})


def _rows(response):
    return list(load_workbook(io.BytesIO(response.content)).active.iter_rows(values_only=True))


def test_admin_exports_the_chosen_students(client, admin):
    students = client.get("/api/students?includeRisk=true", headers=admin).json()[:3]
    res = _export(client, admin, [s["id"] for s in students])
    assert res.status_code == 200 and "spreadsheetml" in res.headers["content-type"]
    rows = _rows(res)
    assert rows[0][:3] == ("Student ID", "Name", "Email")
    assert [r[1] for r in rows[1:]] == [s["name"] for s in students]
    status = {s["name"]: s["riskStatus"] for s in students}
    assert all(r[7] == (status[r[1]] or "No data") for r in rows[1:])


def test_teacher_export_only_contains_their_own_students(client, admin, teacher1):
    everyone = [s["id"] for s in client.get("/api/students", headers=admin).json()]
    mine = {s["id"] for s in client.get("/api/teacher/students", headers=teacher1).json()}
    assert mine and mine != set(everyone)
    rows = _rows(_export(client, teacher1, everyone))
    assert len(rows) - 1 == len(mine)


def test_students_and_anonymous_cannot_export(client, student):
    assert _export(client, student, [1]).status_code == 403
    assert client.post("/api/reports/students/export", json={"studentIds": [1]}).status_code == 401
