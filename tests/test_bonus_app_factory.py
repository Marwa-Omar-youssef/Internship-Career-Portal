"""Bonus 1B: Application Factory, create_app(config_name).

Each environment has its own settings class, and every create_app() call
returns an independent app. No test here needs MySQL.
"""
import pytest

from src.app import create_app
from src.config import (
    CONFIG_BY_NAME, DevelopmentConfig, ProductionConfig, TestingConfig, get_config,
)

STRONG_KEY = '8hL2qV9mN4pR7xK3cB6wF1zD5aS0uYgJ'


@pytest.mark.parametrize('name,expected', [
    ('development', DevelopmentConfig),
    ('testing', TestingConfig),
    ('production', ProductionConfig),
    ('  Testing ', TestingConfig),
])
def test_each_configuration_name_selects_its_settings_class(name, expected):
    assert get_config(name) is expected


def test_unknown_configuration_name_is_rejected():
    with pytest.raises(ValueError, match='Unknown configuration'):
        get_config('staging')


def test_app_env_decides_when_no_name_is_given(monkeypatch):
    monkeypatch.setenv('APP_ENV', 'testing')
    assert get_config() is TestingConfig


def test_production_is_the_default_when_no_environment_is_set(monkeypatch):
    monkeypatch.delenv('APP_ENV', raising=False)
    monkeypatch.delenv('FLASK_ENV', raising=False)
    assert get_config() is ProductionConfig


def test_testing_app_uses_an_isolated_test_database():
    app = create_app('testing')
    assert app.config['TESTING'] is True
    assert app.config['DB_NAME'].endswith('_test')


def test_testing_app_refuses_a_non_test_database(monkeypatch):
    monkeypatch.setattr(TestingConfig, 'DB_NAME', 'internship_career_portal')
    with pytest.raises(RuntimeError, match='ends in _test'):
        create_app('testing')


def test_development_app_runs_in_debug_mode_with_a_generated_key(monkeypatch):
    monkeypatch.setattr(DevelopmentConfig, 'SECRET_KEY', '')
    app = create_app('development')
    assert app.config['DEBUG'] is True
    assert len(app.config['SECRET_KEY']) >= 32


def test_production_app_refuses_to_start_without_a_strong_secret_key(monkeypatch):
    monkeypatch.setattr(ProductionConfig, 'SECRET_KEY', 'short')
    with pytest.raises(RuntimeError, match='private SECRET_KEY'):
        create_app('production')


def test_production_app_starts_with_a_strong_key_and_no_debugging(monkeypatch):
    monkeypatch.setattr(ProductionConfig, 'SECRET_KEY', STRONG_KEY)
    app = create_app('production')
    assert app.config['DEBUG'] is False and app.config['TESTING'] is False
    assert app.config['SECRET_KEY'] == STRONG_KEY


def test_every_call_returns_an_independent_app():
    first, second = create_app('testing'), create_app('development')
    first.config['ONLY_IN_FIRST'] = True
    assert first is not second
    assert 'ONLY_IN_FIRST' not in second.config
    assert set(first.blueprints) == set(second.blueprints)


def test_all_blueprints_are_registered_for_every_environment(monkeypatch):
    monkeypatch.setattr(ProductionConfig, 'SECRET_KEY', STRONG_KEY)
    expected = {'auth', 'profile', 'listing', 'opportunity', 'application', 'skill_gap',
                'notification', 'applicant', 'interview', 'student', 'recruiter'}
    for name in CONFIG_BY_NAME:
        assert set(create_app(name).blueprints) == expected


def test_a_factory_built_app_serves_requests():
    response = create_app('testing').test_client().get('/login')
    assert response.status_code == 200
    assert b'password' in response.data.lower()
