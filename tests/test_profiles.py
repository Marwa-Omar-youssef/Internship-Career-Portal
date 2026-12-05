import pytest
from contextlib import contextmanager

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


def authenticated_client(role='Student', user_id=12):
    client = create_app(TestConfig).test_client()
    client.get('/login')
    with client.session_transaction() as session:
        session.update(user_id=user_id, role=role, name='Sarah')
    return client


def csrf_token(client):
    with client.session_transaction() as session:
        return session['_csrf_token']


def use_fake_transaction(monkeypatch):
    @contextmanager
    def transaction():
        yield object()

    monkeypatch.setattr(Database, 'transaction', staticmethod(transaction))


def test_student_profile_view_creates_missing_profile(monkeypatch):
    created = []
    student = {'student_id': 31, 'university': None, 'major': None,
               'graduation_year': None, 'career_interests': None}
    lookups = iter([None, student])
    monkeypatch.setattr(Student, 'by_user', staticmethod(lambda _user_id: next(lookups)))
    monkeypatch.setattr(Student, 'create', staticmethod(lambda user_id: created.append(user_id)))
    monkeypatch.setattr(Student, 'skills', staticmethod(lambda _student_id: []))
    monkeypatch.setattr(Student, 'resumes', staticmethod(lambda _student_id: []))
    monkeypatch.setattr(Skill, 'all', staticmethod(lambda: []))
    monkeypatch.setattr(User, 'get_by_id', staticmethod(lambda user_id: {
        'user_id': user_id, 'name': 'Sarah', 'email': 'sarah@example.com',
    }))

    response = authenticated_client().get('/student/profile')
    assert response.status_code == 200
    assert created == [12]
    assert b'sarah@example.com' in response.data


def test_student_profile_update_uses_authenticated_user_and_student(monkeypatch):
    student = {'student_id': 31, 'university': 'Old University', 'major': 'CS',
               'graduation_year': 2027, 'career_interests': 'AI'}
    updates = []
    monkeypatch.setattr(Student, 'by_user', staticmethod(lambda user_id: student if user_id == 12 else None))
    monkeypatch.setattr(Student, 'skills', staticmethod(lambda _student_id: []))
    monkeypatch.setattr(Student, 'resumes', staticmethod(lambda _student_id: []))
    monkeypatch.setattr(Student, 'update', staticmethod(lambda *args: updates.append(args)))
    monkeypatch.setattr(Skill, 'all', staticmethod(lambda: []))
    monkeypatch.setattr(User, 'get_by_id', staticmethod(lambda user_id: {
        'user_id': user_id, 'name': 'Sarah', 'email': 'sarah@example.com',
    }))
    monkeypatch.setattr(User, 'get_by_email', staticmethod(lambda _email: None))
    user_updates = []
    monkeypatch.setattr(User, 'update_profile', staticmethod(lambda *args: user_updates.append(args)))
    use_fake_transaction(monkeypatch)

    client = authenticated_client()
    response = client.post('/student/profile', data={
        'name': 'Sarah Updated', 'email': 'sarah@example.com',
        'university': 'New University', 'major': 'Software Engineering',
        'graduation_year': '2028', 'career_interests': 'Security', 'user_id': '999',
        'csrf_token': csrf_token(client),
    })
    assert response.status_code == 302
    assert user_updates[0][:3] == (12, 'Sarah Updated', 'sarah@example.com')
    assert updates[0][0] == 31
    assert updates[0][1]['university'] == 'New University'


def test_student_profile_rejects_invalid_year_without_saving(monkeypatch):
    student = {'student_id': 31, 'university': None, 'major': None,
               'graduation_year': None, 'career_interests': None}
    updates = []
    monkeypatch.setattr(Student, 'by_user', staticmethod(lambda _user_id: student))
    monkeypatch.setattr(Student, 'skills', staticmethod(lambda _student_id: []))
    monkeypatch.setattr(Student, 'resumes', staticmethod(lambda _student_id: []))
    monkeypatch.setattr(Student, 'update', staticmethod(lambda *args: updates.append(args)))
    monkeypatch.setattr(Skill, 'all', staticmethod(lambda: []))
    monkeypatch.setattr(User, 'get_by_id', staticmethod(lambda user_id: {
        'user_id': user_id, 'name': 'Sarah', 'email': 'sarah@example.com',
    }))
    monkeypatch.setattr(User, 'get_by_email', staticmethod(lambda _email: None))

    client = authenticated_client()
    response = client.post('/student/profile', data={
        'name': 'Sarah', 'email': 'sarah@example.com', 'graduation_year': 'later',
        'user_id': '999', 'csrf_token': csrf_token(client),
    })
    assert response.status_code == 200
    assert b'Graduation year must be a whole number.' in response.data
    assert updates == []


def test_other_role_cannot_open_profile_edit_page():
    student_client = authenticated_client(role='Student')
    recruiter_response = student_client.get('/recruiter/profile')
    assert recruiter_response.status_code == 302
    assert recruiter_response.headers['Location'].endswith('/student')

    recruiter_client = authenticated_client(role='Recruiter')
    student_response = recruiter_client.get('/student/profile')
    assert student_response.status_code == 302
    assert student_response.headers['Location'].endswith('/recruiter')


def test_recruiter_profile_is_scoped_to_logged_in_recruiter(monkeypatch):
    recruiter = {'recruiter_id': 44, 'company_name': 'Acme', 'industry': None,
                 'description': None, 'contact_information': None}
    updates = []
    monkeypatch.setattr(Recruiter, 'by_user', staticmethod(lambda user_id: recruiter if user_id == 22 else None))
    monkeypatch.setattr(Recruiter, 'create', staticmethod(lambda user_id, name: updates.append(('create', user_id, name))))
    monkeypatch.setattr(Recruiter, 'update', staticmethod(lambda *args: updates.append(args)))
    monkeypatch.setattr(User, 'get_by_id', staticmethod(lambda user_id: {
        'user_id': user_id, 'name': 'Riley', 'email': 'riley@example.com',
    }))
    monkeypatch.setattr(User, 'get_by_email', staticmethod(lambda _email: None))
    monkeypatch.setattr(User, 'update_profile', staticmethod(lambda *_args: None))
    use_fake_transaction(monkeypatch)

    client = authenticated_client(role='Recruiter', user_id=22)
    response = client.post('/recruiter/profile', data={
        'name': 'Riley', 'email': 'riley@example.com', 'company_name': 'New Acme',
        'industry': 'Software', 'description': 'A company', 'contact_information': 'hr@example.com',
        'csrf_token': csrf_token(client),
    })
    assert response.status_code == 302
    assert updates[0][0] == 44
    assert updates[0][1]['company_name'] == 'New Acme'


def test_recruiter_profile_view_creates_missing_profile(monkeypatch):
    created = []
    recruiter = {'recruiter_id': 44, 'company_name': 'Riley', 'industry': None,
                 'description': None, 'contact_information': None}
    lookups = iter([None, recruiter])
    monkeypatch.setattr(Recruiter, 'by_user', staticmethod(lambda _user_id: next(lookups)))
    monkeypatch.setattr(Recruiter, 'create', staticmethod(lambda user_id, name: created.append((user_id, name))))
    monkeypatch.setattr(User, 'get_by_id', staticmethod(lambda user_id: {
        'user_id': user_id, 'name': 'Riley', 'email': 'riley@example.com',
    }))

    response = authenticated_client(role='Recruiter').get('/recruiter/profile')
    assert response.status_code == 200
    assert created == [(12, 'Riley')]


def test_recruiter_profile_rejects_oversized_company_name(monkeypatch):
    recruiter = {'recruiter_id': 44, 'company_name': 'Acme', 'industry': None,
                 'description': None, 'contact_information': None}
    monkeypatch.setattr(Recruiter, 'by_user', staticmethod(lambda _user_id: recruiter))
    monkeypatch.setattr(User, 'get_by_id', staticmethod(lambda user_id: {
        'user_id': user_id, 'name': 'Riley', 'email': 'riley@example.com',
    }))
    monkeypatch.setattr(User, 'get_by_email', staticmethod(lambda _email: None))
    monkeypatch.setattr(Database, 'transaction', staticmethod(
        lambda: pytest.fail('Invalid company names must not start a transaction.')
    ))
    client = authenticated_client(role='Recruiter')
    response = client.post('/recruiter/profile', data={
        'name': 'Riley', 'email': 'riley@example.com', 'company_name': 'C' * 151,
        'csrf_token': csrf_token(client),
    })

    assert response.status_code == 200
    assert b'Company name must be at most 150 characters.' in response.data
