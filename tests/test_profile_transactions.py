import pytest

from src.app import create_app
from src.core.db_singleton import Database
from src.models.recruiter import Recruiter
from src.models.skill import Skill
from src.models.student import Student
from src.models.user import User


class TestConfig:
    TESTING = True
    SECRET_KEY = 'test-secret'
    UPLOAD_FOLDER = '/tmp/icp-test-uploads'


class FailingCursor:
    def __init__(self, fail_on):
        self.fail_on = fail_on
        self.statements = []

    def execute(self, sql, params):
        self.statements.append((sql, params))
        if self.fail_on in sql:
            raise RuntimeError('Simulated database failure')

    def close(self):
        pass


class FakeConnection:
    def __init__(self, fail_on):
        self.fake_cursor = FailingCursor(fail_on)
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


def make_client(role):
    client = create_app(TestConfig).test_client()
    client.get('/login')
    with client.session_transaction() as session:
        session.update(user_id=12, role=role, name='Sarah')
        token = session['_csrf_token']
    return client, token


def test_student_profile_rolls_back_user_and_student_writes(monkeypatch):
    connection = FakeConnection('DELETE FROM student_skills')
    monkeypatch.setattr(Database, 'get_connection', staticmethod(lambda: connection))
    monkeypatch.setattr(User, 'get_by_id', staticmethod(lambda user_id: {
        'user_id': user_id, 'name': 'Sarah', 'email': 'sarah@example.com',
    }))
    monkeypatch.setattr(User, 'get_by_email', staticmethod(lambda _email: None))
    monkeypatch.setattr(Student, 'by_user', staticmethod(lambda _user_id: {
        'student_id': 31, 'university': None, 'major': None,
        'graduation_year': None, 'career_interests': None,
    }))
    monkeypatch.setattr(Skill, 'all', staticmethod(lambda: []))
    monkeypatch.setattr(Student, 'skills', staticmethod(lambda _student_id: []))
    monkeypatch.setattr(Student, 'resumes', staticmethod(lambda _student_id: []))
    client, token = make_client('Student')

    with pytest.raises(RuntimeError, match='Simulated database failure'):
        client.post('/student/profile', data={
            'name': 'Sarah', 'email': 'sarah@example.com',
            'university': 'New University', 'major': 'CS',
            'graduation_year': '2028', 'career_interests': 'AI',
            'csrf_token': token,
        })

    sql = [statement for statement, _params in connection.fake_cursor.statements]
    assert any(statement.startswith('UPDATE users') for statement in sql)
    assert any(statement.startswith('UPDATE students') for statement in sql)
    assert connection.rolled_back
    assert not connection.committed


def test_recruiter_profile_rolls_back_user_and_company_writes(monkeypatch):
    connection = FakeConnection('UPDATE recruiters SET')
    monkeypatch.setattr(Database, 'get_connection', staticmethod(lambda: connection))
    monkeypatch.setattr(User, 'get_by_id', staticmethod(lambda user_id: {
        'user_id': user_id, 'name': 'Sarah', 'email': 'sarah@example.com',
    }))
    monkeypatch.setattr(User, 'get_by_email', staticmethod(lambda _email: None))
    monkeypatch.setattr(Recruiter, 'by_user', staticmethod(lambda _user_id: {
        'recruiter_id': 44, 'company_name': 'Acme', 'industry': None,
        'description': None, 'contact_information': None,
    }))
    client, token = make_client('Recruiter')

    with pytest.raises(RuntimeError, match='Simulated database failure'):
        client.post('/recruiter/profile', data={
            'name': 'Sarah', 'email': 'sarah@example.com', 'company_name': 'New Acme',
            'industry': 'Software', 'description': 'Company',
            'contact_information': 'hr@example.com', 'csrf_token': token,
        })

    sql = [statement for statement, _params in connection.fake_cursor.statements]
    assert any(statement.startswith('UPDATE users') for statement in sql)
    assert any(statement.startswith('UPDATE recruiters') for statement in sql)
    assert connection.rolled_back
    assert not connection.committed
