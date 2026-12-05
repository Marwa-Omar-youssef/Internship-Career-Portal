import pytest
from mysql.connector.errors import IntegrityError

from src.core.db_singleton import Database
from src.core.security import verify_password
from src.models.user import User


class FakeCursor:
    def __init__(self, failure_sql=None, failure=None):
        self.statements = []
        self.lastrowid = 73
        self.rowcount = 1
        self.failure_sql = failure_sql
        self.failure = failure

    def execute(self, sql, params):
        self.statements.append((sql, params))
        if self.failure_sql and self.failure_sql in sql:
            raise self.failure

    def close(self):
        pass


class FakeConnection:
    def __init__(self, failure_sql=None, failure=None):
        self.fake_cursor = FakeCursor(failure_sql, failure)
        self.committed = False
        self.rolled_back = False

    def cursor(self):
        return self.fake_cursor

    def commit(self):
        self.committed = True

    def rollback(self):
        self.rolled_back = True

    def close(self):
        pass


def test_student_registration_stores_hash_and_creates_profile(monkeypatch):
    connection = FakeConnection()
    monkeypatch.setattr(Database, 'get_connection', staticmethod(lambda: connection))
    monkeypatch.setattr(User, 'get_by_email', staticmethod(lambda _email: None))

    user_id, errors = User.register(' Sarah ', 'Sarah@Mail.com ', 'Pass1234', 'Student')

    assert user_id == 73
    assert errors == []
    user_sql, user_values = connection.fake_cursor.statements[0]
    assert 'INSERT INTO users' in user_sql
    assert user_values[:2] == ('Sarah', 'sarah@mail.com')
    assert user_values[2] != 'Pass1234'
    assert verify_password('Pass1234', user_values[2])
    assert connection.fake_cursor.statements[1] == (
        'INSERT INTO students (user_id) VALUES (%s)', (73,),
    )
    assert connection.committed


def test_recruiter_registration_creates_company_profile(monkeypatch):
    connection = FakeConnection()
    monkeypatch.setattr(Database, 'get_connection', staticmethod(lambda: connection))
    monkeypatch.setattr(User, 'get_by_email', staticmethod(lambda _email: None))

    user_id, errors = User.register('Riley', 'riley@example.com', 'Pass1234', 'Recruiter', 'Acme')

    assert user_id == 73
    assert errors == []
    assert connection.fake_cursor.statements[1] == (
        'INSERT INTO recruiters (user_id,company_name) VALUES (%s,%s)',
        (73, 'Acme'),
    )
    assert connection.committed


def test_registration_rejects_company_name_over_schema_limit(monkeypatch):
    monkeypatch.setattr(User, 'get_by_email', staticmethod(
        lambda _email: pytest.fail('Validation should happen before the email query.')
    ))
    monkeypatch.setattr(Database, 'get_connection', staticmethod(
        lambda: pytest.fail('Oversized company names must not reach the database.')
    ))

    user_id, errors = User.register(
        'Riley', 'riley@example.com', 'Pass1234', 'Recruiter', 'C' * 151,
    )

    assert user_id is None
    assert 'Company name must be at most 150 characters.' in errors


def test_registration_duplicate_email_error_is_reported(monkeypatch):
    duplicate_email = IntegrityError(msg="Duplicate entry for key 'users.email'", errno=1062)
    connection = FakeConnection('INSERT INTO users', duplicate_email)
    monkeypatch.setattr(Database, 'get_connection', staticmethod(lambda: connection))
    monkeypatch.setattr(User, 'get_by_email', staticmethod(lambda _email: None))

    user_id, errors = User.register('Sarah', 'sarah@example.com', 'Pass1234', 'Student')

    assert user_id is None
    assert errors == ['That email address is already registered.']
    assert connection.rolled_back
    assert not connection.committed


def test_registration_rethrows_non_email_integrity_error(monkeypatch):
    profile_error = IntegrityError(msg='Foreign key constraint failed', errno=1452)
    connection = FakeConnection('INSERT INTO students', profile_error)
    monkeypatch.setattr(Database, 'get_connection', staticmethod(lambda: connection))
    monkeypatch.setattr(User, 'get_by_email', staticmethod(lambda _email: None))

    with pytest.raises(IntegrityError) as raised:
        User.register('Sarah', 'sarah@example.com', 'Pass1234', 'Student')

    assert raised.value is profile_error
    assert connection.rolled_back
    assert not connection.committed
