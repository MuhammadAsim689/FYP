"""The login-token secret: never a built-in default."""

from app import config


def test_a_configured_secret_is_used(monkeypatch, tmp_path):
    monkeypatch.setenv("JWT_SECRET", "my-own-secret")
    assert config._jwt_secret(tmp_path / "secret") == "my-own-secret"
    assert not (tmp_path / "secret").exists()


def test_a_random_secret_is_generated_once_and_kept(monkeypatch, tmp_path):
    monkeypatch.delenv("JWT_SECRET", raising=False)
    secret = config._jwt_secret(tmp_path / "secret")
    assert len(secret) >= 32 and (tmp_path / "secret").read_text() == secret
    assert config._jwt_secret(tmp_path / "secret") == secret            # survives a restart
    assert config._jwt_secret(tmp_path / "other") != secret             # not a constant


def test_the_old_public_default_is_refused(monkeypatch, tmp_path):
    monkeypatch.setenv("JWT_SECRET", "dev-only-secret-change-me")
    assert config._jwt_secret(tmp_path / "secret") not in config.PUBLIC_SECRETS


def test_an_empty_or_short_secret_file_is_replaced(monkeypatch, tmp_path):
    monkeypatch.delenv("JWT_SECRET", raising=False)
    (tmp_path / "secret").write_text("abc")
    assert len(config._jwt_secret(tmp_path / "secret")) >= 32
