import os
import sys
from pathlib import Path

import pytest

os.environ['APP_ENV'] = 'development'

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
