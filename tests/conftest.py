import os
import sys
from pathlib import Path

import pytest

os.environ['APP_ENV'] = 'testing'  # Bonus 1B: the app factory's testing configuration

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


@pytest.fixture(autouse=True)
def authenticated_test_sessions_resolve_to_test_users(monkeypatch, request):
    """Keep ordinary route tests isolated; MySQL integration tests use real users."""
    if request.node.get_closest_marker('mysql_integration'):
        return

    from flask import session
    from src.models.user import User

    def test_user(user_id):
        return {
            'user_id': user_id,
            'role': session.get('role'),
            'name': session.get('name', 'Test User'),
        }

    monkeypatch.setattr(User, 'get_by_id', staticmethod(test_user))


@pytest.fixture(autouse=True)
def unit_tests_never_reach_mysql(monkeypatch, request):
    """Fail loudly if a unit test reaches a real database.

    Without this guard, a test that forgets to replace a model call still passes
    on a developer machine with a local MySQL, and only fails in CI. Live tests
    carry the mysql_integration marker and are exempt.
    """
    if request.node.get_closest_marker('mysql_integration'):
        return

    from src.core import db_singleton

    def refuse(*_args, **_kwargs):
        raise RuntimeError(
            'A unit test tried to open a MySQL connection. Replace the model call '
            'with monkeypatch, or mark the test with pytest.mark.mysql_integration.'
        )

    monkeypatch.setattr(db_singleton.Database, '_pools', {})
    monkeypatch.setattr(db_singleton.pooling, 'MySQLConnectionPool', refuse)
