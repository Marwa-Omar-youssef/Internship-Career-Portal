from datetime import date, timedelta
from io import BytesIO
from pathlib import Path

import pytest
from pypdf import PdfWriter
from mysql.connector.errors import IntegrityError

from src.app import create_app
from src.controllers.profile_controller import _save_resume_upload
from src.core.db_singleton import Database
from src.models.application import Application
from src.models.favorite import Favorite
from src.models.job_listing import JobListing
from src.models.resume import Resume
from src.models.student import Student


class TestConfig:
    TESTING = True
    SECRET_KEY = 'test-secret'
    UPLOAD_FOLDER = '/tmp/icp-upload-tests'


def client_for(role='Student'):
    client = create_app(TestConfig).test_client()
    client.get('/login')
    with client.session_transaction() as session:
        session.update(user_id=12, role=role, name='Test User')
        token = session['_csrf_token']
    return client, token


def valid_pdf():
    writer = PdfWriter()
    writer.add_blank_page(width=72, height=72)
    stream = BytesIO()
    writer.write(stream)
    stream.seek(0)
    return stream


def test_recruiter_cannot_browse_student_opportunities():
    client, _ = client_for('Recruiter')
    response = client.get('/opportunities')
    assert response.status_code == 302
    assert response.headers['Location'].endswith('/recruiter')


def test_opportunity_search_combines_filters_and_sort(monkeypatch):
    seen = {}

    def query(sql, params, *, all=False):
        seen.update(sql=sql, params=params)
        return []

    monkeypatch.setattr('src.repositories.job_listing_repository.query', query)
    JobListing.search({
        'q': 'python', 'type': 'Internship', 'location': 'Cairo',
        'work_mode': 'Remote', 'sort': 'deadline',
    }, student_id=4)
    assert "j.status='Published'" in seen['sql']
    assert 'j.deadline >= CURDATE()' in seen['sql']
    assert 'j.opportunity_type=%s' in seen['sql']
    assert 'j.location=%s' in seen['sql']
    assert 'j.work_mode=%s' in seen['sql']
    assert 'ORDER BY j.deadline ASC' in seen['sql']
    assert seen['params'] == (4, '%python%', '%python%', '%python%', '%python%', '%python%', 'Internship', 'Cairo', 'Remote')


def test_invalid_sort_uses_newest_publication_order(monkeypatch):
    seen = {}
    monkeypatch.setattr('src.repositories.job_listing_repository.query', lambda sql, params, **kwargs: seen.update(sql=sql) or [])
    JobListing.search({'sort': 'unexpected'})
    assert 'ORDER BY j.published_at DESC' in seen['sql']


def test_oldest_sort_uses_publication_date_ascending(monkeypatch):
    seen = {}
    monkeypatch.setattr('src.repositories.job_listing_repository.query', lambda sql, params, **kwargs: seen.update(sql=sql) or [])
    JobListing.search({'sort': 'oldest'})
    assert 'ORDER BY j.published_at ASC' in seen['sql']


def test_opportunity_detail_hides_unpublished_from_students(monkeypatch):
    monkeypatch.setattr(Student, 'by_user', staticmethod(lambda _uid: {'student_id': 4}))
    monkeypatch.setattr(JobListing, 'get', staticmethod(lambda _id: {
        'listing_id': 8, 'status': 'Draft', 'deadline': date.today() + timedelta(days=2),
    }))
    monkeypatch.setattr(Favorite, 'all', staticmethod(lambda _sid: []))
    monkeypatch.setattr(Application, 'exists', staticmethod(lambda *_args: False))
    client, _ = client_for()
    response = client.get('/opportunities/8')
    assert response.status_code == 404


def test_opportunity_detail_hides_expired_listing_from_students(monkeypatch):
    monkeypatch.setattr(Student, 'by_user', staticmethod(lambda _uid: {'student_id': 4}))
    monkeypatch.setattr(JobListing, 'get', staticmethod(lambda _id: {
        'listing_id': 8, 'status': 'Published', 'deadline': date.today() - timedelta(days=1),
    }))
    monkeypatch.setattr(Favorite, 'all', staticmethod(lambda _sid: []))
    monkeypatch.setattr(Application, 'exists', staticmethod(lambda *_args: False))
    client, _ = client_for()
    assert client.get('/opportunities/8').status_code == 404


def test_application_route_rejects_duplicate_before_confirmation(monkeypatch):
    monkeypatch.setattr(Student, 'by_user', staticmethod(lambda _uid: {'student_id': 4}))
    monkeypatch.setattr(JobListing, 'get', staticmethod(lambda _lid: {
        'listing_id': 8, 'status': 'Published', 'deadline': date.today() + timedelta(days=2),
    }))
    monkeypatch.setattr(Student, 'resumes', staticmethod(lambda _sid: [{'resume_id': 9}]))
    monkeypatch.setattr(Application, 'exists', staticmethod(lambda *_args: True))
    client, _ = client_for()
    response = client.get('/opportunities/8/apply')
    assert response.status_code == 302
    assert response.headers['Location'].endswith('/opportunities/8')


def test_application_submission_uses_owned_resume_and_student(monkeypatch):
    monkeypatch.setattr(Student, 'by_user', staticmethod(lambda _uid: {'student_id': 4}))
    monkeypatch.setattr(JobListing, 'get', staticmethod(lambda _lid: {
        'listing_id': 8, 'status': 'Published', 'deadline': date.today() + timedelta(days=2),
    }))
    monkeypatch.setattr(Student, 'resumes', staticmethod(lambda _sid: [{'resume_id': 9}]))
    monkeypatch.setattr(Application, 'exists', staticmethod(lambda *_args: False))
    monkeypatch.setattr(Resume, 'by_id', staticmethod(lambda _rid: {'resume_id': 9, 'student_id': 4}))
    submitted = []
    monkeypatch.setattr(Application, 'submit', staticmethod(lambda *args: submitted.append(args) or 17))
    client, token = client_for()
    response = client.post('/opportunities/8/apply', data={
        'confirm': 'yes', 'resume_id': '9', 'csrf_token': token,
    })
    assert response.status_code == 302
    assert response.headers['Location'].endswith('/my-applications')
    assert submitted == [(4, 8, 9)]


def test_application_route_rejects_another_students_resume(monkeypatch):
    monkeypatch.setattr(Student, 'by_user', staticmethod(lambda _uid: {'student_id': 4}))
    monkeypatch.setattr(JobListing, 'get', staticmethod(lambda _lid: {
        'listing_id': 8, 'status': 'Published', 'deadline': date.today() + timedelta(days=2),
    }))
    monkeypatch.setattr(Student, 'resumes', staticmethod(lambda _sid: [{'resume_id': 9}]))
    monkeypatch.setattr(Application, 'exists', staticmethod(lambda *_args: False))
    monkeypatch.setattr(Resume, 'by_id', staticmethod(lambda _rid: {'resume_id': 9, 'student_id': 99}))
    monkeypatch.setattr(Application, 'submit', staticmethod(lambda *_args: pytest.fail('Must not submit another student résumé.')))
    client, token = client_for()
    response = client.post('/opportunities/8/apply', data={
        'confirm': 'yes', 'resume_id': '9', 'csrf_token': token,
    })
    assert response.status_code == 200
    assert b'Choose one of your uploaded' in response.data


def test_application_model_checks_published_listing_deadline_and_resume_owner(monkeypatch):
    class Cursor:
        def __init__(self):
            self.sql = ''

        def execute(self, sql, params):
            self.sql = sql

        def fetchone(self):
            return None

        def close(self):
            pass

    class Connection:
        def __init__(self):
            self.cur = Cursor()
            self.rolled_back = False

        def cursor(self):
            return self.cur

        def rollback(self):
            self.rolled_back = True

        def close(self):
            pass

    connection = Connection()
    monkeypatch.setattr(Database, 'get_connection', staticmethod(lambda: connection))
    with pytest.raises(ValueError, match='closed, expired, or the résumé is invalid'):
        Application.submit(4, 8, 9)
    assert "j.status='Published'" in connection.cur.sql
    assert 'j.deadline>=CURDATE()' in connection.cur.sql
    assert connection.rolled_back


def test_application_model_persists_student_listing_resume_and_notifies_recruiter(monkeypatch):
    class Cursor:
        def __init__(self):
            self.statements = []
            self.lastrowid = 61
            # Listing/résumé check finds recruiter 55; duplicate check finds nothing.
            self.rows = [(55,), None]

        def execute(self, sql, params):
            self.statements.append((sql, params))

        def fetchone(self):
            return self.rows.pop(0)

        def close(self):
            pass

    class Connection:
        def __init__(self):
            self.cur = Cursor()
            self.committed = False

        def cursor(self):
            return self.cur

        def commit(self):
            self.committed = True

        def rollback(self):
            pytest.fail('A valid application should commit.')

        def close(self):
            pass

    connection = Connection()
    monkeypatch.setattr(Database, 'get_connection', staticmethod(lambda: connection))
    assert Application.submit(4, 8, 9) == 61
    assert connection.cur.statements[0][1] == (9, 4, 8)
    assert connection.cur.statements[1][1] == (4, 8)  # duplicate-application check
    assert connection.cur.statements[2] == (
        'INSERT INTO applications (student_id,listing_id,resume_id) VALUES (%s,%s,%s)',
        (4, 8, 9),
    )
    assert connection.cur.statements[3][1][1] == 55
    assert connection.committed


def test_application_model_converts_duplicate_database_race_to_validation_error(monkeypatch):
    class Cursor:
        def execute(self, sql, params):
            if sql.startswith('INSERT INTO applications'):
                raise IntegrityError(msg='Duplicate application', errno=1062)

        def fetchone(self):
            return (77,)

        @property
        def lastrowid(self):
            return 99

        def close(self):
            pass

    class Connection:
        def __init__(self):
            self.rolled_back = False

        def cursor(self):
            return Cursor()

        def rollback(self):
            self.rolled_back = True

        def close(self):
            pass

    connection = Connection()
    monkeypatch.setattr(Database, 'get_connection', staticmethod(lambda: connection))
    with pytest.raises(ValueError, match='already applied'):
        Application.submit(4, 8, 9)
    assert connection.rolled_back


def test_resume_upload_accepts_parseable_pdf_and_saves_metadata(monkeypatch, tmp_path):
    app = create_app(TestConfig)
    app.config['UPLOAD_FOLDER'] = str(tmp_path)
    saved = []
    monkeypatch.setattr(Student, 'add_resume', staticmethod(lambda *args: saved.append(args)))
    with app.test_request_context('/student/profile', method='POST', data={
        'resume': (valid_pdf(), 'cv.pdf'),
    }, content_type='multipart/form-data'):
        _save_resume_upload(4)
    assert len(saved) == 1
    assert saved[0][0:2] == (4, 'cv.pdf')
    assert (tmp_path / Path(saved[0][2]).name).is_file()


@pytest.mark.parametrize('filename,content', [
    ('fake.pdf', b'%PDF-1.7 this is not a complete document'),
    ('notes.txt', b'%PDF-1.7'),
])
def test_resume_upload_rejects_invalid_pdf_or_extension(monkeypatch, tmp_path, filename, content):
    app = create_app(TestConfig)
    app.config['UPLOAD_FOLDER'] = str(tmp_path)
    monkeypatch.setattr(Student, 'add_resume', staticmethod(lambda *_args: pytest.fail('Invalid upload was stored.')))
    with app.test_request_context('/student/profile', method='POST', data={
        'resume': (BytesIO(content), filename),
    }, content_type='multipart/form-data'):
        _save_resume_upload(4)
        from flask import get_flashed_messages
        assert get_flashed_messages(category_filter=['error'])
    assert list(tmp_path.iterdir()) == []


def test_resume_upload_rejects_files_over_five_mib(monkeypatch, tmp_path):
    app = create_app(TestConfig)
    app.config['UPLOAD_FOLDER'] = str(tmp_path)
    monkeypatch.setattr(Student, 'add_resume', staticmethod(lambda *_args: pytest.fail('Oversized upload was stored.')))
    with app.test_request_context('/student/profile', method='POST', data={
        'resume': (BytesIO(b'x' * (5 * 1024 * 1024 + 1)), 'large.pdf'),
    }, content_type='multipart/form-data'):
        _save_resume_upload(4)
        from flask import get_flashed_messages
        assert 'Résumé must be 5 MB or smaller.' in get_flashed_messages(category_filter=['error'])
    assert list(tmp_path.iterdir()) == []


def test_resume_file_is_removed_if_metadata_insert_fails(monkeypatch, tmp_path):
    app = create_app(TestConfig)
    app.config['UPLOAD_FOLDER'] = str(tmp_path)
    monkeypatch.setattr(Student, 'add_resume', staticmethod(lambda *_args: (_ for _ in ()).throw(RuntimeError('db unavailable'))))
    with app.test_request_context('/student/profile', method='POST', data={
        'resume': (valid_pdf(), 'cv.pdf'),
    }, content_type='multipart/form-data'):
        _save_resume_upload(4)
        from flask import get_flashed_messages
        assert get_flashed_messages(category_filter=['error'])
    assert list(tmp_path.iterdir()) == []


def test_resume_download_is_limited_to_owning_student(monkeypatch):
    monkeypatch.setattr(Student, 'by_user', staticmethod(lambda _uid: {'student_id': 4}))
    monkeypatch.setattr(Resume, 'by_id', staticmethod(lambda _rid: {'student_id': 99, 'file_path': '/tmp/private.pdf', 'file_name': 'private.pdf'}))
    client, _ = client_for()
    assert client.get('/resume/9').status_code == 404


def test_recruiter_cannot_download_resume_from_another_recruiters_app(monkeypatch):
    from src.models.recruiter import Recruiter

    class NoRowsCursor:
        def execute(self, *_args): pass
        def fetchone(self): return None
        def close(self): pass

    class FakeConnection:
        def cursor(self, **_kwargs): return NoRowsCursor()
        def close(self): pass

    monkeypatch.setattr(Recruiter, 'by_user', staticmethod(lambda _uid: {'recruiter_id': 2}))
    # Fake the DB connection so the ownership lookup finds no row, wherever that SQL lives.
    monkeypatch.setattr(Database, 'get_connection', staticmethod(lambda: FakeConnection()))
    client, _ = client_for('Recruiter')
    assert client.get('/resume/9').status_code == 404
