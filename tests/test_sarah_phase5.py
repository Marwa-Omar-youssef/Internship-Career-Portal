"""Phase 5 gap tests for FR-01, FR-02, FR-03, FR-04 and FR-09.

These cover behaviour the Phase 4 suite did not exercise. Existing tests in
test_auth.py, test_auth_routes.py, test_user_registration.py, test_profiles.py,
test_profile_transactions.py, test_resume_view.py and the résumé tests in
test_student_opportunities.py are not repeated here.
"""
import inspect
from contextlib import contextmanager
from io import BytesIO
from pathlib import Path

import pytest
from flask import get_flashed_messages
from mysql.connector.errors import IntegrityError
from pypdf import PdfWriter

from src.app import create_app
from src.config import Config
from src.controllers.profile_controller import _save_resume_upload
from src.core.db_singleton import Database
from src.models.recruiter import Recruiter
from src.models.skill import Skill
from src.models.student import Student
from src.models.user import DuplicateEmailError, User


class TestConfig(Config):
    """Real application config (including MAX_CONTENT_LENGTH) with a fixed test key."""
    TESTING = True
    SECRET_KEY = 'phase5-auth-profile-test-secret'


# ---------- shared helpers ----------
class RecordingCursor:
    def __init__(self, row=None, failure_sql=None, failure=None):
        self.statements = []
        self.row = row
        self.lastrowid = 51
        self.failure_sql = failure_sql
        self.failure = failure
        self.closed = False

    def execute(self, sql, params=()):
        self.statements.append((sql, params))
        if self.failure_sql and self.failure_sql in sql:
            raise self.failure

    def fetchone(self):
        return self.row

    def close(self):
        self.closed = True


class RecordingConnection:
    def __init__(self, cursor):
        self.fake_cursor = cursor
        self.cursor_kwargs = None
        self.committed = False
        self.rolled_back = False
        self.closed = False

    def cursor(self, **kwargs):
        self.cursor_kwargs = kwargs
        return self.fake_cursor

    def commit(self):
        self.committed = True

    def rollback(self):
        self.rolled_back = True

    def close(self):
        self.closed = True


def make_app(upload_folder=None):
    app = create_app(TestConfig)
    if upload_folder is not None:
        app.config['UPLOAD_FOLDER'] = str(upload_folder)
    return app


def client_for(role=None, user_id=12, app=None):
    client = (app or make_app()).test_client()
    client.get('/login')  # issues the session CSRF token
    if role:
        with client.session_transaction() as session:
            session.update(user_id=user_id, role=role, name='Sarah')
    return client


def csrf(client):
    with client.session_transaction() as session:
        return session['_csrf_token']


def flashed(client):
    with client.session_transaction() as session:
        return [message for _category, message in session.get('_flashes', [])]


def normalized_sql(sql):
    """Collapse whitespace and case so assertions check meaning, not formatting."""
    return ' '.join(sql.split()).upper()


def pdf_bytes(password=None):
    writer = PdfWriter()
    writer.add_blank_page(width=72, height=72)
    if password:
        writer.encrypt(password)
    stream = BytesIO()
    writer.write(stream)
    return stream.getvalue()


# ---------- FR-01: User Registration ----------
@pytest.mark.parametrize('name,email,password,expected', [
    ('N' * 101, 'sarah@example.com', 'Pass1234', 'Name must be at most 100 characters.'),
    ('Sarah', '', 'Pass1234', 'Email is required.'),
    ('Sarah', 'a' * 139 + '@example.com', 'Pass1234', 'Email must be at most 150 characters.'),
    ('Sarah', 'sarah@example.com', 'Pass123', 'Password must be at least 8 characters.'),
])
def test_registration_enforces_field_limits(name, email, password, expected):
    assert expected in User.validate_registration(name, email, password, 'Student')


def test_registration_accepts_minimum_length_password():
    assert User.validate_registration('Sarah', 'sarah@example.com', 'Pass1234', 'Recruiter') == []


def test_unexpected_user_insert_error_is_not_reported_as_duplicate_email(monkeypatch):
    too_long = IntegrityError(msg='Data too long', errno=1406)
    connection = RecordingConnection(RecordingCursor(failure_sql='INSERT INTO users', failure=too_long))
    monkeypatch.setattr(Database, 'get_connection', staticmethod(lambda: connection))
    monkeypatch.setattr(User, 'get_by_email', staticmethod(lambda _email: None))

    with pytest.raises(IntegrityError) as raised:
        User.register('Sarah', 'sarah@example.com', 'Pass1234', 'Student')

    assert raised.value is too_long
    assert connection.rolled_back
    assert not connection.committed


# ---------- FR-02: Login and Logout ----------
@pytest.mark.parametrize('email,password', [
    ('', 'Pass1234'),
    ('   ', 'Pass1234'),
    ('sarah@example.com', ''),
])
def test_blank_credentials_are_rejected_without_a_database_lookup(monkeypatch, email, password):
    monkeypatch.setattr(User, 'get_by_email', staticmethod(
        lambda _email: pytest.fail('Blank credentials must not query the database.')
    ))
    assert User.authenticate(email, password) is None


def test_email_lookup_is_parameterized_and_releases_the_connection(monkeypatch):
    row = {'user_id': 12, 'email': 'sarah@example.com'}
    cursor = RecordingCursor(row=row)
    connection = RecordingConnection(cursor)
    monkeypatch.setattr(Database, 'get_connection', staticmethod(lambda: connection))

    hostile_email = "sarah@example.com' OR '1'='1"

    assert User.get_by_email(hostile_email) == row
    assert len(cursor.statements) == 1
    sql, params = cursor.statements[0]
    # The value travels only as a bound parameter and never appears in the SQL text.
    assert params == (hostile_email,)
    assert hostile_email not in sql and "'1'='1" not in sql
    assert 'FROM USERS' in normalized_sql(sql)
    assert 'EMAIL=%S' in normalized_sql(sql).replace(' ', '')
    assert connection.cursor_kwargs == {'dictionary': True}
    assert cursor.closed and connection.closed


def test_successful_login_replaces_previous_session_data(monkeypatch):
    monkeypatch.setattr(User, 'authenticate', staticmethod(lambda *_args: {
        'user_id': 12, 'role': 'Student', 'name': 'Sarah',
    }))
    client = client_for(role='Recruiter', user_id=99)
    with client.session_transaction() as session:
        session['leftover'] = 'from an earlier account'

    response = client.post('/login', data={
        'email': 'sarah@example.com', 'password': 'Pass1234', 'csrf_token': csrf(client),
    })

    assert response.status_code == 302
    assert response.headers['Location'].endswith('/student')
    with client.session_transaction() as session:
        assert session['user_id'] == 12
        assert session['role'] == 'Student'
        assert 'leftover' not in session


def test_logout_requires_post_and_keeps_session_on_get():
    client = client_for(role='Student')

    response = client.get('/logout')

    assert response.status_code == 405
    with client.session_transaction() as session:
        assert session['user_id'] == 12


@pytest.mark.parametrize('role,expected', [
    (None, '/login'),
    ('Student', '/student'),
    ('Recruiter', '/recruiter'),
])
def test_home_sends_each_user_to_their_entry_page(role, expected):
    response = client_for(role=role).get('/')
    assert response.status_code == 302
    assert response.headers['Location'].endswith(expected)


# ---------- FR-03: Student Profile Management ----------
SKILLS = [{'skill_id': 1, 'skill_name': 'Python'}, {'skill_id': 2, 'skill_name': 'SQL'}]


@pytest.fixture
def student_profile(monkeypatch):
    """Student 31 (user 12) with model writes recorded instead of stored."""
    calls = {'user': [], 'student': [], 'resumes': []}
    student = {'student_id': 31, 'university': None, 'major': None,
               'graduation_year': None, 'career_interests': None}

    @contextmanager
    def transaction():
        yield object()

    update_signature = inspect.signature(Student.update)

    def record_student_update(*args, **kwargs):
        # Record by parameter name so tests don't depend on positional vs keyword calls.
        calls['student'].append(update_signature.bind(*args, **kwargs).arguments)

    monkeypatch.setattr(Student, 'by_user', staticmethod(lambda user_id: student if user_id == 12 else None))
    monkeypatch.setattr(Student, 'skills', staticmethod(lambda _sid: []))
    monkeypatch.setattr(Student, 'resumes', staticmethod(lambda _sid: []))
    monkeypatch.setattr(Student, 'update', staticmethod(record_student_update))
    monkeypatch.setattr(Student, 'add_resume', staticmethod(lambda *args: calls['resumes'].append(args)))
    monkeypatch.setattr(Skill, 'all', staticmethod(lambda: SKILLS))
    monkeypatch.setattr(User, 'get_by_email', staticmethod(lambda _email: None))
    monkeypatch.setattr(User, 'update_profile', staticmethod(lambda *args: calls['user'].append(args)))
    monkeypatch.setattr(Database, 'transaction', staticmethod(transaction))
    return calls


def post_student_profile(client, **fields):
    data = {'name': 'Sarah', 'email': 'sarah@example.com', 'csrf_token': csrf(client)}
    data.update(fields)
    return client.post('/student/profile', data=data, content_type='multipart/form-data')


@pytest.mark.parametrize('fields,expected', [
    ({'university': 'U' * 101}, b'University must be at most 100 characters.'),
    ({'major': 'M' * 101}, b'Major must be at most 100 characters.'),
    ({'graduation_year': '1900'}, b'Enter a valid graduation year.'),
    ({'graduation_year': '2156'}, b'Enter a valid graduation year.'),
    ({'skill_ids': ['abc']}, b'Choose valid skills from the list.'),
    ({'skill_ids': ['99']}, b'Choose valid skills from the list.'),
])
def test_student_profile_rejects_invalid_fields_without_saving(student_profile, fields, expected):
    response = post_student_profile(client_for(role='Student'), **fields)

    assert response.status_code == 200
    assert expected in response.data
    assert student_profile['user'] == [] and student_profile['student'] == []


def test_student_profile_saves_selected_skills_and_blank_year(student_profile):
    response = post_student_profile(
        client_for(role='Student'), university='Zewail City', major='CSAI',
        graduation_year='', career_interests='Backend', skill_ids=['2', '1'],
    )

    assert response.status_code == 302
    assert len(student_profile['student']) == 1
    saved = student_profile['student'][0]
    assert saved['student_id'] == 31
    assert saved['fields'] == {'university': 'Zewail City', 'major': 'CSAI',
                               'graduation_year': None, 'career_interests': 'Backend'}
    assert saved['skill_ids'] == [1, 2]


def test_student_profile_rejects_email_owned_by_another_account(student_profile, monkeypatch):
    monkeypatch.setattr(User, 'get_by_email', staticmethod(lambda _email: {'user_id': 77}))

    response = post_student_profile(client_for(role='Student'), email='taken@example.com')

    assert response.status_code == 200
    assert b'That email address is already registered.' in response.data
    assert student_profile['user'] == []


def test_student_profile_keeps_own_email(student_profile, monkeypatch):
    monkeypatch.setattr(User, 'get_by_email', staticmethod(lambda _email: {'user_id': 12}))

    response = post_student_profile(client_for(role='Student'))

    assert response.status_code == 302
    assert student_profile['user'][0][:3] == (12, 'Sarah', 'sarah@example.com')


def test_student_profile_reports_duplicate_email_race(student_profile, monkeypatch):
    def duplicate(*_args):
        raise DuplicateEmailError

    monkeypatch.setattr(User, 'update_profile', staticmethod(duplicate))
    client = client_for(role='Student')

    response = post_student_profile(client)

    assert response.status_code == 200
    assert b'That email address is already registered.' in response.data
    assert student_profile['student'] == []
    assert 'Profile saved.' not in flashed(client)


def test_student_update_replaces_the_whole_skill_set():
    cursor = RecordingCursor()
    fields = {'university': 'Zewail City', 'major': 'CSAI',
              'graduation_year': None, 'career_interests': 'AI'}

    Student.update(31, fields, [3, 5], cursor)

    (update_sql, update_params), (delete_sql, delete_params), *inserts = cursor.statements
    assert normalized_sql(update_sql).startswith('UPDATE STUDENTS')
    assert update_params == ('Zewail City', 'CSAI', None, 'AI', 31)
    # Old skills are removed before the new set is written.
    assert normalized_sql(delete_sql).startswith('DELETE FROM STUDENT_SKILLS')
    assert delete_params == (31,)
    assert all('INSERT' in normalized_sql(sql) and 'STUDENT_SKILLS' in normalized_sql(sql)
               for sql, _params in inserts)
    assert [params for _sql, params in inserts] == [(31, 3), (31, 5)]


# ---------- FR-03 / FR-04: shared account details ----------
def test_profile_update_maps_only_duplicate_email_errors():
    duplicate = IntegrityError(msg='Duplicate entry', errno=1062)
    with pytest.raises(DuplicateEmailError):
        User.update_profile(12, 'Sarah', 'taken@example.com',
                            RecordingCursor(failure_sql='UPDATE users', failure=duplicate))

    other = IntegrityError(msg='Data too long', errno=1406)
    with pytest.raises(IntegrityError) as raised:
        User.update_profile(12, 'Sarah', 'sarah@example.com',
                            RecordingCursor(failure_sql='UPDATE users', failure=other))
    assert raised.value is other


@pytest.mark.parametrize('name,email,expected', [
    ('', 'sarah@example.com', 'Name is required.'),
    ('N' * 101, 'sarah@example.com', 'Name must be at most 100 characters.'),
    ('Sarah', '', 'Email is required.'),
    ('Sarah', 'a' * 139 + '@example.com', 'Email must be at most 150 characters.'),
    ('Sarah', 'not-an-email', 'Enter a valid email address.'),
])
def test_profile_account_validation(name, email, expected):
    assert User.validate_profile(name, email) == [expected]


# ---------- FR-04: Recruiter Profile Management ----------
@pytest.fixture
def recruiter_profile(monkeypatch):
    """Recruiter 44 (user 22) with model writes recorded instead of stored."""
    calls = {'user': [], 'recruiter': []}
    recruiter = {'recruiter_id': 44, 'company_name': 'Acme', 'industry': None,
                 'description': None, 'contact_information': None}

    @contextmanager
    def transaction():
        yield object()

    monkeypatch.setattr(Recruiter, 'by_user', staticmethod(lambda user_id: recruiter if user_id == 22 else None))
    monkeypatch.setattr(Recruiter, 'update', staticmethod(lambda *args: calls['recruiter'].append(args)))
    monkeypatch.setattr(User, 'get_by_email', staticmethod(lambda _email: None))
    monkeypatch.setattr(User, 'update_profile', staticmethod(lambda *args: calls['user'].append(args)))
    monkeypatch.setattr(Database, 'transaction', staticmethod(transaction))
    return calls


def post_recruiter_profile(client, **fields):
    data = {'name': 'Riley', 'email': 'riley@example.com', 'company_name': 'Acme',
            'csrf_token': csrf(client)}
    data.update(fields)
    return client.post('/recruiter/profile', data=data)


@pytest.mark.parametrize('fields,expected', [
    ({'company_name': '   '}, b'Company name is required.'),
    ({'industry': 'I' * 101}, b'Industry must be at most 100 characters.'),
    ({'contact_information': 'C' * 256}, b'Contact information must be at most 255 characters.'),
])
def test_recruiter_profile_rejects_invalid_fields_without_saving(recruiter_profile, monkeypatch, fields, expected):
    monkeypatch.setattr(Database, 'transaction', staticmethod(
        lambda: pytest.fail('Invalid company details must not start a transaction.')
    ))

    response = post_recruiter_profile(client_for(role='Recruiter', user_id=22), **fields)

    assert response.status_code == 200
    assert expected in response.data
    assert recruiter_profile['recruiter'] == []


def test_recruiter_profile_rejects_email_owned_by_another_account(recruiter_profile, monkeypatch):
    monkeypatch.setattr(User, 'get_by_email', staticmethod(lambda _email: {'user_id': 77}))

    response = post_recruiter_profile(client_for(role='Recruiter', user_id=22), email='taken@example.com')

    assert response.status_code == 200
    assert b'That email address is already registered.' in response.data
    assert recruiter_profile['user'] == [] and recruiter_profile['recruiter'] == []


def test_recruiter_profile_reports_duplicate_email_race(recruiter_profile, monkeypatch):
    def duplicate(*_args):
        raise DuplicateEmailError

    monkeypatch.setattr(User, 'update_profile', staticmethod(duplicate))
    client = client_for(role='Recruiter', user_id=22)

    response = post_recruiter_profile(client)

    assert response.status_code == 200
    assert b'That email address is already registered.' in response.data
    assert recruiter_profile['recruiter'] == []
    assert 'Company profile saved.' not in flashed(client)


# ---------- FR-09: Upload and Manage Résumés ----------
@pytest.mark.parametrize('content,expected', [
    (b'', 'Résumé file is empty.'),
    (pdf_bytes(password='secret'), 'The uploaded file is not a valid, readable PDF.'),
])
def test_empty_or_encrypted_resume_is_rejected(monkeypatch, tmp_path, content, expected):
    monkeypatch.setattr(Student, 'add_resume', staticmethod(
        lambda *_args: pytest.fail('A rejected résumé must not be recorded.')
    ))
    app = make_app(tmp_path)
    with app.test_request_context('/student/profile', method='POST', data={
        'resume': (BytesIO(content), 'cv.pdf'),
    }, content_type='multipart/form-data'):
        _save_resume_upload(31)
        assert get_flashed_messages(category_filter=['error']) == [expected]
    assert list(tmp_path.iterdir()) == []


def test_profile_form_upload_stores_resume_for_the_logged_in_student(student_profile, tmp_path):
    client = client_for(role='Student', app=make_app(tmp_path))

    response = post_student_profile(client, resume=(BytesIO(pdf_bytes()), 'My CV.pdf'))

    assert response.status_code == 302
    student_id, file_name, stored_path = student_profile['resumes'][0]
    assert (student_id, file_name) == (31, 'My_CV.pdf')
    assert Path(stored_path).parent == tmp_path and Path(stored_path).is_file()
    assert 'Profile saved.' in flashed(client)


def test_new_resume_is_inserted_so_earlier_applications_keep_theirs(monkeypatch):
    writes = []

    def execute(sql, params=(), **_kwargs):
        writes.append((sql, params))
        return 88, 1

    monkeypatch.setattr('src.repositories.student_repository.execute', execute)

    assert Student.add_resume(31, 'cv.pdf', '/uploads/new.pdf') == 88
    # Exactly one write, and it is an INSERT: no existing résumé row is changed or removed.
    assert len(writes) == 1
    sql, params = writes[0]
    assert normalized_sql(sql).startswith('INSERT INTO RESUMES')
    assert 'UPDATE' not in normalized_sql(sql) and 'DELETE' not in normalized_sql(sql)
    assert params == (31, 'cv.pdf', '/uploads/new.pdf')


def test_configured_upload_limit_fits_a_5_mb_resume_plus_form_overhead():
    limit = make_app().config['MAX_CONTENT_LENGTH']

    assert limit == Config.MAX_CONTENT_LENGTH == 6 * 1024 * 1024
    assert limit > 5 * 1024 * 1024


@pytest.mark.parametrize('role,path,status,location', [
    ('Student', '/student/profile', 302, '/student/profile'),
    ('Recruiter', '/recruiter/profile', 413, None),
])
def test_oversized_request_is_handled_by_role(role, path, status, location):
    # The 413 handler does not depend on the limit's size, so a 1 KiB limit is
    # used here. A body above the real 6 MiB limit makes Werkzeug spool to a
    # temporary file that is only closed by garbage collection when rejected.
    app = make_app()
    app.config['MAX_CONTENT_LENGTH'] = 1024
    client = client_for(role=role, user_id=12 if role == 'Student' else 22, app=app)

    response = client.post(path, data={
        'csrf_token': csrf(client),
        'resume': (BytesIO(b'x' * 2048), 'large.pdf'),
    }, content_type='multipart/form-data')

    assert response.status_code == status
    if location:
        assert response.headers['Location'].endswith(location)
        assert 'The upload is too large. Résumés must be 5 MB or smaller.' in flashed(client)


def test_student_without_profile_row_cannot_open_a_resume(monkeypatch):
    monkeypatch.setattr(Student, 'by_user', staticmethod(lambda _uid: None))
    monkeypatch.setattr('src.models.resume.Resume.by_id', staticmethod(
        lambda _rid: pytest.fail('Résumé lookup ran without a student profile.')
    ))

    assert client_for(role='Student').get('/resume/9').status_code == 404


def test_resume_download_requires_login():
    response = client_for().get('/resume/9')
    assert response.status_code == 302
    assert response.headers['Location'].endswith('/login')
