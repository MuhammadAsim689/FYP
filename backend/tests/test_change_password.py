import pytest


def _register(client, admin, email):
    res = client.post("/api/users", headers=admin, json={"name": "Pw Test", "email": email, "password": "first-pass", "role": "student"})
    assert res.status_code == 201
    login = client.post("/api/auth/login", json={"email": email, "password": "first-pass"})
    return {"Authorization": f"Bearer {login.json()['token']}"}


def _change(client, headers, current, new):
    return client.post("/api/auth/change-password", headers=headers, json={"currentPassword": current, "newPassword": new})


def test_user_changes_their_own_password(client, admin):
    headers = _register(client, admin, "pw.one@demo.com")
    assert _change(client, headers, "first-pass", "second-pass").status_code == 200
    assert client.post("/api/auth/login", json={"email": "pw.one@demo.com", "password": "first-pass"}).status_code == 401
    assert client.post("/api/auth/login", json={"email": "pw.one@demo.com", "password": "second-pass"}).status_code == 200


@pytest.mark.parametrize("current,new,status", [
    ("wrong-pass", "second-pass", 400),
    ("first-pass", "first-pass", 400),
    ("first-pass", "short", 422),
])
def test_bad_password_changes_are_refused(client, admin, current, new, status):
    headers = _register(client, admin, f"pw.bad{status}{len(new)}{current[:2]}@demo.com")
    assert _change(client, headers, current, new).status_code == status
    email = f"pw.bad{status}{len(new)}{current[:2]}@demo.com"
    assert client.post("/api/auth/login", json={"email": email, "password": "first-pass"}).status_code == 200


def test_changing_a_password_needs_a_login(client):
    assert client.post("/api/auth/change-password", json={"currentPassword": "a", "newPassword": "bbbbbb"}).status_code == 401
