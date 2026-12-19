from contextlib import contextmanager

import pytest

from src.app import create_app
from src.core.db_singleton import Database
from src.models.job_listing import JobListing
from src.models.recruiter import Recruiter
from src.models.user import User


class TestConfig:
    TESTING = True
    SECRET_KEY = 'test-secret'


def client_for(role='Recruiter', user_id=11):
    client = create_app(TestConfig).test_client()
    client.get('/login')
    with client.session_transaction() as session:
        session.update(user_id=user_id, role=role, name='Test User')
        token = session['_csrf_token']
    return client, token


def test_valid_recruiter_dashboard_renders_owned_listings(monkeypatch):
    recruiter = {'recruiter_id': 3, 'company_name': 'Existing Company'}
    listings = [{'listing_id': 70, 'title': 'Internship'}]
    monkeypatch.setattr(Recruiter, 'by_user', staticmethod(lambda user_id: recruiter if user_id == 11 else None))
    monkeypatch.setattr(JobListing, 'owned_all', staticmethod(lambda recruiter_id: listings if recruiter_id == 3 else []))
    client, _token = client_for(user_id=11)

    response = client.get('/recruiter')

    assert response.status_code == 200
    assert b'Existing Company' in response.data


def test_recruiter_without_profile_is_sent_to_recovery_without_creating_fake_profile(monkeypatch):
    created = []
    monkeypatch.setattr(Recruiter, 'by_user', staticmethod(lambda _user_id: None))
    monkeypatch.setattr(Recruiter, 'create', staticmethod(lambda *args: created.append(args)))
    monkeypatch.setattr(JobListing, 'owned_all', staticmethod(lambda *_args: pytest.fail('No profile means no listing lookup.')))
    client, _token = client_for(user_id=11)

    response = client.get('/recruiter')

    assert response.status_code == 302
    assert response.headers['Location'].endswith('/recruiter/profile')
    assert created == []
    recovery = client.get('/recruiter/profile')
    assert recovery.status_code == 200
    assert b'Add a company name and save it' in recovery.data
    assert created == []


def test_stale_account_session_is_cleared_and_redirected_to_login(monkeypatch):
    monkeypatch.setattr(User, 'get_by_id', staticmethod(lambda _user_id: None))
    client, _token = client_for(user_id=999)

    response = client.get('/recruiter')

    assert response.status_code == 302
    assert response.headers['Location'].endswith('/login')
    with client.session_transaction() as session:
        assert 'user_id' not in session
        assert 'role' not in session


def test_session_role_mismatch_is_cleared_before_recruiter_access(monkeypatch):
    monkeypatch.setattr(User, 'get_by_id', staticmethod(lambda user_id: {
        'user_id': user_id, 'role': 'Student', 'name': 'Student',
    }))
    client, _token = client_for(role='Recruiter', user_id=8)

    response = client.get('/recruiter')

    assert response.status_code == 302
    assert response.headers['Location'].endswith('/login')
    with client.session_transaction() as session:
        assert 'user_id' not in session


def test_student_cannot_access_recruiter_dashboard(monkeypatch):
    monkeypatch.setattr(Recruiter, 'by_user', staticmethod(lambda *_args: pytest.fail('Role guard must run first.')))
    client, _token = client_for(role='Student', user_id=8)

    response = client.get('/recruiter')

    assert response.status_code == 302
    assert response.headers['Location'].endswith('/student')


def test_failed_login_clears_an_existing_authenticated_session(monkeypatch):
    monkeypatch.setattr(User, 'authenticate', staticmethod(lambda *_args: None))
    client, token = client_for(user_id=11)

    response = client.post('/login', data={
        'email': 'unknown@example.test', 'password': 'bad', 'csrf_token': token,
    })

    assert response.status_code == 200
    with client.session_transaction() as session:
        assert 'user_id' not in session
        assert 'role' not in session


def test_recovering_missing_recruiter_profile_creates_only_after_valid_save(monkeypatch):
    recruiter_lookups = iter([None])
    monkeypatch.setattr(Recruiter, 'by_user', staticmethod(lambda _user_id: next(recruiter_lookups)))
    monkeypatch.setattr(User, 'get_by_id', staticmethod(lambda user_id: {
        'user_id': user_id, 'role': 'Recruiter', 'name': 'Recruiter',
        'email': 'recruiter@example.test',
    }))
    monkeypatch.setattr(User, 'get_by_email', staticmethod(lambda _email: None))
    user_updates = []
    monkeypatch.setattr(User, 'update_profile', staticmethod(lambda *args: user_updates.append(args)))

    class Cursor:
        lastrowid = 44
        statements = []

        def execute(self, sql, params):
            self.statements.append((sql, params))

    cursor = Cursor()

    @contextmanager
    def transaction():
        yield cursor

    monkeypatch.setattr(Database, 'transaction', staticmethod(transaction))
    client, token = client_for(user_id=11)

    response = client.post('/recruiter/profile', data={
        'name': 'Recruiter', 'email': 'recruiter@example.test',
        'company_name': 'Real Company', 'industry': 'Software',
        'description': 'Company description', 'contact_information': 'hr@example.test',
        'csrf_token': token,
    })

    assert response.status_code == 302
    assert user_updates[0][:3] == (11, 'Recruiter', 'recruiter@example.test')
    assert cursor.statements == [(
        'INSERT INTO recruiters (user_id,company_name) VALUES (%s,%s)',
        (11, 'Real Company'),
    )]


def test_pool_settings_follow_the_active_flask_app_config():
    class TestDatabaseConfig(TestConfig):
        DB_HOST = 'test-db-host'
        DB_PORT = 3307
        DB_USER = 'test-user'
        DB_PASSWORD = 'test-password'
        DB_NAME = 'internship_career_portal_test'

    app = create_app(TestDatabaseConfig)
    with app.app_context():
        settings = Database._settings()

    assert settings['database'] == 'internship_career_portal_test'
    assert settings['host'] == 'test-db-host'
    assert settings['port'] == 3307
