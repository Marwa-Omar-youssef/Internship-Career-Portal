import pytest

from src.config import _secret_key_from_environment


def test_production_requires_secret_key(monkeypatch):
    monkeypatch.setenv('APP_ENV', 'production')
    monkeypatch.delenv('FLASK_ENV', raising=False)
    monkeypatch.delenv('SECRET_KEY', raising=False)

    with pytest.raises(RuntimeError, match='private SECRET_KEY'):
        _secret_key_from_environment()


def test_unspecified_environment_does_not_allow_missing_secret(monkeypatch):
    monkeypatch.delenv('APP_ENV', raising=False)
    monkeypatch.delenv('FLASK_ENV', raising=False)
    monkeypatch.delenv('SECRET_KEY', raising=False)

    with pytest.raises(RuntimeError, match='configure a private SECRET_KEY'):
        _secret_key_from_environment()


@pytest.mark.parametrize('secret', [
    'short',
    'a' * 48,
    'replace-with-a-long-random-value',
])
def test_production_rejects_weak_secret_keys(monkeypatch, secret):
    monkeypatch.setenv('APP_ENV', 'production')
    monkeypatch.setenv('SECRET_KEY', secret)

    with pytest.raises(RuntimeError, match='private SECRET_KEY'):
        _secret_key_from_environment()


def test_production_accepts_strong_environment_secret(monkeypatch):
    monkeypatch.setenv('APP_ENV', 'production')
    secret = '8hL2qV9mN4pR7xK3cB6wF1zD5aS0uYgJ'
    monkeypatch.setenv('SECRET_KEY', secret)

    assert _secret_key_from_environment() == secret


def test_local_development_generates_an_ephemeral_key_when_missing(monkeypatch):
    monkeypatch.setenv('APP_ENV', 'development')
    monkeypatch.delenv('SECRET_KEY', raising=False)

    first_key = _secret_key_from_environment()
    second_key = _secret_key_from_environment()
    assert len(first_key) >= 32
    assert first_key != second_key
