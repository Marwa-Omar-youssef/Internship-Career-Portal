from io import BytesIO

from pypdf import PdfWriter

from src.app import create_app
from src.controllers import profile_controller
from src.models.resume import Resume
from src.models.recruiter import Recruiter
from src.models.student import Student


class TestConfig:
    TESTING = True
    SECRET_KEY = 'resume-view-test-secret'
    UPLOAD_FOLDER = 'uploads/resumes'


def pdf_bytes():
    writer = PdfWriter()
    writer.add_blank_page(width=72, height=72)
    stream = BytesIO()
    writer.write(stream)
    return stream.getvalue()


def authenticated_client(role, user_id=12):
    client = create_app(TestConfig).test_client()
    client.get('/login')
    with client.session_transaction() as session:
        session.update(user_id=user_id, role=role, name='Test User')
    return client


def prepare_relative_resume(monkeypatch, tmp_path, student_id=41, file_name='My Resume Final.pdf'):
    monkeypatch.setattr(profile_controller, 'BASE_DIR', tmp_path)
    resume_dir = tmp_path / 'uploads' / 'resumes'
    resume_dir.mkdir(parents=True)
    path = resume_dir / 'stored-uuid.pdf'
    content = pdf_bytes()
    path.write_bytes(content)
    resume = {
        'resume_id': 73,
        'student_id': student_id,
        'file_name': file_name,
        'file_path': 'uploads/resumes/stored-uuid.pdf',
    }
    return resume, content


def assert_pdf_response(response, content, file_name):
    assert response.status_code == 200
    assert response.mimetype == 'application/pdf'
    assert response.data == content
    assert response.data.startswith(b'%PDF-')
    assert response.headers['Content-Disposition'].startswith('inline;')
    assert file_name in response.headers['Content-Disposition']


def test_student_can_open_own_existing_relative_resume(monkeypatch, tmp_path):
    resume, content = prepare_relative_resume(monkeypatch, tmp_path)
    monkeypatch.setattr(Student, 'by_user', staticmethod(lambda _user_id: {'student_id': 41}))
    monkeypatch.setattr(Resume, 'by_id', staticmethod(lambda resume_id: resume if resume_id == 73 else None))

    response = authenticated_client('Student', user_id=8).get('/resume/73')

    assert_pdf_response(response, content, resume['file_name'])


def test_student_can_open_own_existing_absolute_resume(monkeypatch, tmp_path):
    resume, content = prepare_relative_resume(monkeypatch, tmp_path, file_name='CV with spaces.pdf')
    resume['file_path'] = str(tmp_path / 'uploads' / 'resumes' / 'stored-uuid.pdf')
    monkeypatch.setattr(Student, 'by_user', staticmethod(lambda _user_id: {'student_id': 41}))
    monkeypatch.setattr(Resume, 'by_id', staticmethod(lambda _resume_id: resume))

    response = authenticated_client('Student', user_id=8).get('/resume/73')

    assert_pdf_response(response, content, resume['file_name'])


def test_applicant_recruiter_can_open_resume_from_their_listing(monkeypatch, tmp_path):
    resume, content = prepare_relative_resume(monkeypatch, tmp_path)
    monkeypatch.setattr(Recruiter, 'by_user', staticmethod(lambda _user_id: {'recruiter_id': 5}))
    seen = {}

    def resume_for_owned_application(sql, params, *, one=False):
        seen['sql'] = sql
        seen['params'] = params
        seen['one'] = one
        return resume

    monkeypatch.setattr(profile_controller, 'query', resume_for_owned_application)

    response = authenticated_client('Recruiter', user_id=13).get('/resume/73')

    assert_pdf_response(response, content, resume['file_name'])
    assert 'JOIN applications' in seen['sql']
    assert 'JOIN job_listings' in seen['sql']
    assert 'j.recruiter_id=%s' in seen['sql']
    assert seen['params'] == (73, 5)
    assert seen['one'] is True


def test_student_cannot_open_another_students_resume(monkeypatch, tmp_path):
    resume, _content = prepare_relative_resume(monkeypatch, tmp_path, student_id=99)
    monkeypatch.setattr(Student, 'by_user', staticmethod(lambda _user_id: {'student_id': 41}))
    monkeypatch.setattr(Resume, 'by_id', staticmethod(lambda _resume_id: resume))

    response = authenticated_client('Student', user_id=8).get('/resume/73')

    assert response.status_code == 404


def test_other_recruiter_cannot_open_resume(monkeypatch, tmp_path):
    prepare_relative_resume(monkeypatch, tmp_path)
    monkeypatch.setattr(Recruiter, 'by_user', staticmethod(lambda _user_id: {'recruiter_id': 6}))
    monkeypatch.setattr(profile_controller, 'query', lambda *_args, **_kwargs: None)

    response = authenticated_client('Recruiter', user_id=14).get('/resume/73')

    assert response.status_code == 404


def test_resume_path_cannot_escape_configured_upload_directory(monkeypatch, tmp_path):
    resume, _content = prepare_relative_resume(monkeypatch, tmp_path)
    resume['file_path'] = '../../etc/passwd'
    monkeypatch.setattr(Student, 'by_user', staticmethod(lambda _user_id: {'student_id': 41}))
    monkeypatch.setattr(Resume, 'by_id', staticmethod(lambda _resume_id: resume))

    response = authenticated_client('Student', user_id=8).get('/resume/73')

    assert response.status_code == 404


def test_missing_resume_file_returns_not_found(monkeypatch, tmp_path):
    resume, _content = prepare_relative_resume(monkeypatch, tmp_path)
    resume['file_path'] = 'uploads/resumes/missing.pdf'
    monkeypatch.setattr(Student, 'by_user', staticmethod(lambda _user_id: {'student_id': 41}))
    monkeypatch.setattr(Resume, 'by_id', staticmethod(lambda _resume_id: resume))

    response = authenticated_client('Student', user_id=8).get('/resume/73')

    assert response.status_code == 404
