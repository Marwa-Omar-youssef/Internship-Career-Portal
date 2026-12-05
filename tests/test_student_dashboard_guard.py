from src.app import create_app
from src.models.application import Application
from src.models.notification import Notification
from src.models.student import Student
from src.models.user import User


class TestConfig:
    TESTING = True
    SECRET_KEY = 'test-secret'


def student_client():
    client = create_app(TestConfig).test_client()
    client.get('/login')
    with client.session_transaction() as session:
        session.update(user_id=51, role='Student', name='Test Student')
    return client


def test_dashboard_redirects_to_profile_setup_when_student_profile_is_missing(monkeypatch):
    monkeypatch.setattr(Student, 'by_user', staticmethod(lambda _user_id: None))
    monkeypatch.setattr(User, 'get_by_id', staticmethod(lambda _user_id: {
        'user_id': 51, 'role': 'Student', 'name': 'Test Student',
    }))

    response = student_client().get('/student')

    assert response.status_code == 302
    assert response.headers['Location'].endswith('/student/profile')


def test_dashboard_clears_session_when_account_no_longer_exists(monkeypatch):
    monkeypatch.setattr(Student, 'by_user', staticmethod(lambda _user_id: None))
    monkeypatch.setattr(User, 'get_by_id', staticmethod(lambda _user_id: None))
    client = student_client()

    response = client.get('/student')

    assert response.status_code == 302
    assert response.headers['Location'].endswith('/login')
    with client.session_transaction() as session:
        assert 'user_id' not in session
        assert 'role' not in session


def test_dashboard_renders_normally_when_student_profile_exists(monkeypatch):
    monkeypatch.setattr(Student, 'by_user', staticmethod(lambda _user_id: {
        'student_id': 81,
    }))
    monkeypatch.setattr(Application, 'for_student', staticmethod(lambda _student_id: []))
    monkeypatch.setattr(Notification, 'all', staticmethod(lambda _user_id: []))
    monkeypatch.setattr(Student, 'resumes', staticmethod(lambda _student_id: []))

    response = student_client().get('/student')

    assert response.status_code == 200
    assert b'Student workspace' in response.data
