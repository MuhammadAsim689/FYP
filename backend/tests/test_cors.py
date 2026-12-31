def _preflight(client, origin):
    return client.options("/api/auth/login", headers={
        "Origin": origin, "Access-Control-Request-Method": "POST", "Access-Control-Request-Headers": "content-type"})


def test_the_frontend_may_run_on_any_localhost_port(client):
    for origin in ("http://localhost:5173", "http://localhost:5174", "http://127.0.0.1:5199"):
        assert _preflight(client, origin).headers.get("access-control-allow-origin") == origin


def test_other_websites_are_not_allowed(client):
    for origin in ("https://evil.example", "http://localhost.evil.example:5173"):
        assert "access-control-allow-origin" not in _preflight(client, origin).headers
