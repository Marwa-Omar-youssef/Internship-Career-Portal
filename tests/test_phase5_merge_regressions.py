"""Regression tests for the Phase 5 integration merge (Sarah's branch + Maryam's branch).

Each test pins a decision made while resolving the merge, so a later change
cannot silently undo it. No test here needs MySQL.
"""
from datetime import date, timedelta
from io import BytesIO
from pathlib import Path

import pytest
from pypdf import PdfWriter
from werkzeug.datastructures import FileStorage

from src.app import create_app
from src.models.application import Application
from src.models.favorite import Favorite
from src.models.job_listing import JobListing
from src.models.resume import Resume
from src.models.student import Student


class TestConfig:
    TESTING = True
    SECRET_KEY = 'merge-regression-secret'
    UPLOAD_FOLDER = '/tmp/icp-upload-tests'


def client_for(app=None, role='Student'):
    client = (app or create_app(TestConfig)).test_client()
    client.get('/login')
    with client.session_transaction() as session:
        session.update(user_id=12, role=role, name='Test User')
        token = session['_csrf_token']
    return client, token


def valid_pdf_bytes():
    writer = PdfWriter()
    writer.add_blank_page(width=72, height=72)
    stream = BytesIO()
    writer.write(stream)
    return stream.getvalue()


@pytest.fixture
def student(monkeypatch):
    monkeypatch.setattr(Student, 'by_user', staticmethod(lambda _uid: {'student_id': 4}))


# ---------- Résumé validation is the same on every upload route (FR-09) ----------

def test_check_upload_accepts_a_readable_pdf():
    upload = FileStorage(stream=BytesIO(valid_pdf_bytes()), filename='cv.pdf')
    assert Resume.check_upload(upload) == (True, None)


def test_check_upload_rejects_header_only_fake_pdf():
    # validate_pdf() alone accepts this (it only reads the header); check_upload must not.
    upload = FileStorage(stream=BytesIO(b'%PDF-1.7 not really a document'), filename='cv.pdf')
    assert Resume.validate_pdf(upload)[0]
    ok, error = Resume.check_upload(upload)
    assert not ok and 'readable PDF' in error


def test_my_applications_upload_rejects_unreadable_pdf(student, monkeypatch, tmp_path):
    app = create_app(TestConfig)
    app.config['UPLOAD_FOLDER'] = str(tmp_path)
    monkeypatch.setattr(Student, 'add_resume', staticmethod(lambda *_a: pytest.fail('Invalid PDF was stored.')))
    client, token = client_for(app)
    response = client.post('/my-applications/resume', data={
        'csrf_token': token, 'resume': (BytesIO(b'%PDF-1.7 broken'), 'cv.pdf'),
    }, content_type='multipart/form-data')
    assert response.status_code == 302
    assert list(tmp_path.iterdir()) == []


def test_my_applications_upload_stores_valid_pdf(student, monkeypatch, tmp_path):
    app = create_app(TestConfig)
    app.config['UPLOAD_FOLDER'] = str(tmp_path)
    saved = []
    monkeypatch.setattr(Student, 'add_resume', staticmethod(lambda *args: saved.append(args)))
    client, token = client_for(app)
    response = client.post('/my-applications/resume', data={
        'csrf_token': token, 'resume': (BytesIO(valid_pdf_bytes()), 'cv.pdf'),
    }, content_type='multipart/form-data')
    assert response.status_code == 302
    assert saved and saved[0][:2] == (4, 'cv.pdf')
    assert Path(saved[0][2]).parent == tmp_path


def test_my_applications_upload_removes_file_when_row_insert_fails(student, monkeypatch, tmp_path):
    app = create_app(TestConfig)
    app.config['UPLOAD_FOLDER'] = str(tmp_path)

    def fail(*_args):
        raise RuntimeError('db unavailable')

    monkeypatch.setattr(Student, 'add_resume', staticmethod(fail))
    client, token = client_for(app)
    client.post('/my-applications/resume', data={
        'csrf_token': token, 'resume': (BytesIO(valid_pdf_bytes()), 'cv.pdf'),
    }, content_type='multipart/form-data')
    assert list(tmp_path.iterdir()) == []


def test_my_applications_upload_is_student_only():
    client, token = client_for(role='Recruiter')
    response = client.post('/my-applications/resume', data={'csrf_token': token})
    assert response.status_code == 302
    assert response.headers['Location'].endswith('/recruiter')


# ---------- Deadline helper (FR-05 / FR-08) ----------

@pytest.mark.parametrize('value,expected', [
    (date.today() - timedelta(days=1), True),
    (date.today(), False),
    ((date.today() - timedelta(days=1)).isoformat(), True),
    (date.today().isoformat(), False),
    (None, False),
])
def test_deadline_passed_accepts_dates_and_iso_strings(value, expected):
    assert Application.deadline_passed(value) is expected


# ---------- Opportunity details page markup (FR-20) ----------

def test_details_page_renders_html_links_not_plain_text(student, monkeypatch):
    # The merged branch had stripped every tag from this template; keep the real markup.
    monkeypatch.setattr(JobListing, 'get', staticmethod(lambda _lid: {
        'listing_id': 8, 'title': 'Data Intern', 'status': 'Published',
        'deadline': date.today() + timedelta(days=5), 'opportunity_type': 'Internship',
        'company_name': 'Acme', 'location': 'Cairo', 'work_mode': 'Remote',
        'description': 'Work on data.', 'requirements': 'Python', 'duration': None,
        'industry': None, 'company_description': None,
    }))
    monkeypatch.setattr(JobListing, 'skills', staticmethod(lambda _lid: [{'skill_id': 1, 'skill_name': 'Python'}]))
    monkeypatch.setattr(Favorite, 'all', staticmethod(lambda _sid: []))
    monkeypatch.setattr(Application, 'exists', staticmethod(lambda *_a: False))
    client, _ = client_for()
    html = client.get('/opportunities/8').get_data(as_text=True)
    assert '<h1>Data Intern</h1>' in html
    assert '<a class="button" href="/opportunities/8/apply">Apply</a>' in html
    assert 'href="/opportunities/8/skill-gap"' in html
    assert '<span class="tag">Python</span>' in html
