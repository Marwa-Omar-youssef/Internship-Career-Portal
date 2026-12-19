"""Phase 5 checks for FR-06 to FR-09 (Maryam): browse, filter/sort, apply, résumé choice.

Route tests replace model methods, so no test here needs MySQL.
"""
from datetime import date, timedelta
from pathlib import Path

import pytest

from src.app import create_app
from src.models.application import Application
from src.models.favorite import Favorite
from src.models.job_listing import JobListing
from src.models.resume import Resume
from src.models.student import Student

OPPORTUNITY_CONTROLLER = (
    Path(__file__).resolve().parents[1] / 'src' / 'controllers' / 'opportunity_controller.py'
)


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


def listing(status='Published', days_left=5, **extra):
    row = {
        'listing_id': 8, 'title': 'Data Intern', 'status': status,
        'deadline': date.today() + timedelta(days=days_left),
        'opportunity_type': 'Internship', 'company_name': 'Acme', 'location': 'Cairo',
        'work_mode': 'Remote', 'description': 'Work on data.', 'requirements': 'Python',
        'duration': '3 months', 'industry': None, 'company_description': None,
    }
    row.update(extra)
    return row


@pytest.fixture
def student(monkeypatch):
    monkeypatch.setattr(Student, 'by_user', staticmethod(lambda _uid: {'student_id': 4}))
    monkeypatch.setattr(JobListing, 'skills', staticmethod(lambda _lid: []))
    monkeypatch.setattr(Favorite, 'all', staticmethod(lambda _sid: []))
    monkeypatch.setattr(Application, 'exists', staticmethod(lambda *_args: False))


def no_submit(*_args):
    pytest.fail('The application must not be submitted.')


# ---------- FR-06 / FR-07: browse, search, filter and sort ----------

def test_opportunities_require_login():
    client = create_app(TestConfig).test_client()
    response = client.get('/opportunities')
    assert response.status_code == 302
    assert response.headers['Location'].endswith('/login')


def test_empty_search_shows_no_match_message(student, monkeypatch):
    monkeypatch.setattr(JobListing, 'search', staticmethod(lambda *_args: []))
    client, _ = client_for()
    response = client.get('/opportunities?q=nothing-matches')
    assert response.status_code == 200
    assert b'No opportunities match those filters.' in response.data


def test_search_shows_only_published_unexpired_listings_and_binds_user_input(monkeypatch):
    seen = {}

    def query(sql, params, *, all=False):
        seen.update(sql=sql, params=params)
        return []

    monkeypatch.setattr('src.repositories.job_listing_repository.query', query)
    hostile = "x' OR '1'='1"
    JobListing.search({'q': hostile, 'location': hostile})

    assert "j.status='Published'" in seen['sql']
    assert 'j.deadline >= CURDATE()' in seen['sql']
    assert hostile not in seen['sql']
    assert seen['params'] == (f'%{hostile}%',) * 5 + (hostile,)


def test_search_keyword_covers_title_company_and_skills(monkeypatch):
    seen = {}
    monkeypatch.setattr('src.repositories.job_listing_repository.query',
                        lambda sql, params, *, all=False: seen.update(sql=sql) or [])
    JobListing.search({'q': 'python'})
    for column in ('j.title LIKE', 'r.company_name LIKE', 'sk.skill_name LIKE'):
        assert column in seen['sql']


def test_deadline_sort_is_ascending(monkeypatch):
    seen = {}
    monkeypatch.setattr('src.repositories.job_listing_repository.query',
                        lambda sql, params, *, all=False: seen.update(sql=sql) or [])
    JobListing.search({'sort': 'deadline'})
    assert seen['sql'].endswith('ORDER BY j.deadline ASC')


def test_list_page_keeps_selected_filters(student, monkeypatch):
    monkeypatch.setattr(JobListing, 'search', staticmethod(lambda *_args: []))
    client, _ = client_for()
    html = client.get('/opportunities?type=Internship&work_mode=Remote&sort=deadline').data
    assert b'<option selected>Internship</option>' in html
    assert b'<option selected>Remote</option>' in html
    assert b'value="deadline" selected' in html


# ---------- Opportunity details ----------

def test_open_listing_details_offer_apply(student, monkeypatch):
    monkeypatch.setattr(JobListing, 'get', staticmethod(lambda _lid: listing()))
    client, _ = client_for()
    response = client.get('/opportunities/8')
    assert response.status_code == 200
    assert b'/opportunities/8/apply' in response.data
    assert b'Application availability: Open' in response.data


def test_saved_closed_listing_is_visible_without_apply_button(student, monkeypatch):
    # Closed by the recruiter before its deadline: a student who saved it may
    # still read it, but must not be offered an Apply link that leads to 404.
    monkeypatch.setattr(JobListing, 'get', staticmethod(lambda _lid: listing(status='Closed')))
    monkeypatch.setattr(Favorite, 'all', staticmethod(lambda _sid: [{'listing_id': 8}]))
    client, _ = client_for()
    response = client.get('/opportunities/8')
    assert response.status_code == 200
    assert b'Closed or expired' in response.data
    assert b'/opportunities/8/apply' not in response.data


def test_applied_expired_listing_shows_already_applied(student, monkeypatch):
    monkeypatch.setattr(JobListing, 'get', staticmethod(lambda _lid: listing(days_left=-3)))
    monkeypatch.setattr(Application, 'exists', staticmethod(lambda *_args: True))
    client, _ = client_for()
    response = client.get('/opportunities/8')
    assert response.status_code == 200
    assert b'Already applied' in response.data
    assert b'/opportunities/8/apply' not in response.data


def test_closed_listing_saved_by_someone_else_stays_hidden(student, monkeypatch):
    monkeypatch.setattr(JobListing, 'get', staticmethod(lambda _lid: listing(status='Closed')))
    monkeypatch.setattr(Favorite, 'all', staticmethod(lambda _sid: [{'listing_id': 99}]))
    client, _ = client_for()
    assert client.get('/opportunities/8').status_code == 404


def test_missing_listing_is_404(student, monkeypatch):
    monkeypatch.setattr(JobListing, 'get', staticmethod(lambda _lid: None))
    client, _ = client_for()
    assert client.get('/opportunities/8').status_code == 404


def test_opportunity_controller_uses_models_only():
    source = OPPORTUNITY_CONTROLLER.read_text(encoding='utf-8')
    assert 'db_singleton' not in source
    assert '__import__' not in source
    assert 'SELECT ' not in source


# ---------- FR-08: submit an application ----------

@pytest.mark.parametrize('kwargs', [{'days_left': -1}, {'status': 'Draft'}, {'status': 'Closed'}])
def test_cannot_apply_to_unavailable_listing(student, monkeypatch, kwargs):
    monkeypatch.setattr(JobListing, 'get', staticmethod(lambda _lid: listing(**kwargs)))
    monkeypatch.setattr(Student, 'resumes', staticmethod(lambda _sid: [{'resume_id': 9}]))
    monkeypatch.setattr(Application, 'submit', staticmethod(no_submit))
    client, token = client_for()
    assert client.get('/opportunities/8/apply').status_code == 404
    response = client.post('/opportunities/8/apply',
                           data={'confirm': 'yes', 'resume_id': '9', 'csrf_token': token})
    assert response.status_code == 404


def test_apply_without_resume_sends_student_to_profile(student, monkeypatch):
    monkeypatch.setattr(JobListing, 'get', staticmethod(lambda _lid: listing()))
    monkeypatch.setattr(Student, 'resumes', staticmethod(lambda _sid: []))
    client, _ = client_for()
    response = client.get('/opportunities/8/apply')
    assert response.status_code == 302
    assert response.headers['Location'].endswith('/student/profile')


def test_apply_page_lists_only_the_students_resumes(student, monkeypatch):
    monkeypatch.setattr(JobListing, 'get', staticmethod(lambda _lid: listing()))
    asked = []
    monkeypatch.setattr(Student, 'resumes', staticmethod(
        lambda sid: asked.append(sid) or [{'resume_id': 9, 'file_name': 'cv.pdf', 'uploaded_at': '2026-12-01'}]))
    client, _ = client_for()
    response = client.get('/opportunities/8/apply')
    assert response.status_code == 200
    assert asked == [4]
    assert b'value="9"' in response.data


@pytest.mark.parametrize('form', [
    {'resume_id': '9'},                       # confirmation missing
    {'confirm': 'no', 'resume_id': '9'},      # confirmation declined
])
def test_apply_requires_explicit_confirmation(student, monkeypatch, form):
    monkeypatch.setattr(JobListing, 'get', staticmethod(lambda _lid: listing()))
    monkeypatch.setattr(Student, 'resumes', staticmethod(lambda _sid: [{'resume_id': 9}]))
    monkeypatch.setattr(Application, 'submit', staticmethod(no_submit))
    client, token = client_for()
    response = client.post('/opportunities/8/apply', data={**form, 'csrf_token': token})
    assert response.status_code == 302
    assert response.headers['Location'].endswith('/opportunities/8')


@pytest.mark.parametrize('resume_id', ['', 'abc', '9 OR 1=1', '-1'])
def test_apply_rejects_malformed_resume_id(student, monkeypatch, resume_id):
    monkeypatch.setattr(JobListing, 'get', staticmethod(lambda _lid: listing()))
    monkeypatch.setattr(Student, 'resumes', staticmethod(lambda _sid: [{'resume_id': 9}]))
    monkeypatch.setattr(Resume, 'by_id', staticmethod(lambda _rid: pytest.fail('Must not look up a malformed id.')))
    monkeypatch.setattr(Application, 'submit', staticmethod(no_submit))
    client, token = client_for()
    response = client.post('/opportunities/8/apply',
                           data={'confirm': 'yes', 'resume_id': resume_id, 'csrf_token': token})
    assert response.status_code == 200
    assert b'Choose one of your uploaded' in response.data


def test_apply_rejects_missing_csrf_token(student, monkeypatch):
    monkeypatch.setattr(JobListing, 'get', staticmethod(lambda _lid: listing()))
    monkeypatch.setattr(Application, 'submit', staticmethod(no_submit))
    client, _ = client_for()
    response = client.post('/opportunities/8/apply', data={'confirm': 'yes', 'resume_id': '9'})
    assert response.status_code == 400


def test_model_rejection_is_shown_not_crashed(student, monkeypatch):
    # The deadline can pass between showing the form and submitting it; the
    # model re-checks in SQL and the route must report that, not return 500.
    monkeypatch.setattr(JobListing, 'get', staticmethod(lambda _lid: listing()))
    monkeypatch.setattr(Student, 'resumes', staticmethod(lambda _sid: [{'resume_id': 9}]))
    monkeypatch.setattr(Resume, 'by_id', staticmethod(lambda _rid: {'resume_id': 9, 'student_id': 4}))

    def closed(*_args):
        raise ValueError('This listing is closed, expired, or the résumé is invalid.')

    monkeypatch.setattr(Application, 'submit', staticmethod(closed))
    client, token = client_for()
    response = client.post('/opportunities/8/apply',
                           data={'confirm': 'yes', 'resume_id': '9', 'csrf_token': token})
    assert response.status_code == 200
    assert 'This listing is closed, expired'.encode() in response.data


def test_duplicate_application_is_blocked_on_post_too(student, monkeypatch):
    monkeypatch.setattr(JobListing, 'get', staticmethod(lambda _lid: listing()))
    monkeypatch.setattr(Student, 'resumes', staticmethod(lambda _sid: [{'resume_id': 9}]))
    monkeypatch.setattr(Application, 'exists', staticmethod(lambda *_args: True))
    monkeypatch.setattr(Application, 'submit', staticmethod(no_submit))
    client, token = client_for()
    response = client.post('/opportunities/8/apply',
                           data={'confirm': 'yes', 'resume_id': '9', 'csrf_token': token})
    assert response.status_code == 302
    assert response.headers['Location'].endswith('/opportunities/8')


@pytest.mark.parametrize('method,path', [
    ('get', '/opportunities/8/apply'),
    ('get', '/my-applications'),
    ('post', '/my-applications/5/withdraw'),
])
def test_recruiters_cannot_use_student_application_routes(method, path, monkeypatch):
    monkeypatch.setattr(Application, 'submit', staticmethod(no_submit))
    monkeypatch.setattr(Application, 'withdraw', staticmethod(no_submit))
    client, token = client_for('Recruiter')
    response = getattr(client, method)(path, data={'csrf_token': token})
    assert response.status_code == 302
    assert response.headers['Location'].endswith('/recruiter')


# ---------- My applications ----------

def test_my_applications_loads_only_the_current_students_rows(student, monkeypatch):
    asked = []
    monkeypatch.setattr(Application, 'for_student', staticmethod(lambda sid: asked.append(sid) or [{
        'application_id': 5, 'title': 'Data Intern', 'company_name': 'Acme',
        'status': 'Submitted', 'review_group': 'New Applicants', 'submitted_at': '2026-12-10',
        'interview_date': None, 'student_feedback': None,
    }]))
    monkeypatch.setattr(Student, 'resumes', staticmethod(lambda _sid: []))  # page also lists résumés
    client, _ = client_for()
    response = client.get('/my-applications')
    assert response.status_code == 200
    assert asked == [4]
    assert b'Data Intern' in response.data
    assert b'Withdraw' in response.data


def test_withdrawing_someone_elses_application_is_refused(student, monkeypatch):
    calls = []

    def withdraw(application_id, student_id):
        calls.append((application_id, student_id))
        raise ValueError('Only your Submitted or Under Review applications can be withdrawn.')

    monkeypatch.setattr(Application, 'withdraw', staticmethod(withdraw))
    client, token = client_for()
    response = client.post('/my-applications/55/withdraw', data={'csrf_token': token},
                           follow_redirects=False)
    assert response.status_code == 302
    assert calls == [(55, 4)]


def test_withdraw_query_is_scoped_to_the_student(monkeypatch):
    class Cursor:
        def __init__(self):
            self.statements = []

        def execute(self, sql, params=()):
            self.statements.append((sql, params))

        def fetchone(self):
            return None

        def close(self):
            pass

    class Connection:
        def __init__(self):
            self.cursor_obj = Cursor()

        def cursor(self):
            return self.cursor_obj

        def rollback(self):
            pass

        def close(self):
            pass

    conn = Connection()
    monkeypatch.setattr('src.core.db_singleton.Database.get_connection', staticmethod(lambda: conn))
    with pytest.raises(ValueError):
        Application.withdraw(55, 4)
    sql, params = conn.cursor_obj.statements[0]
    assert 'a.student_id=%s' in sql
    assert params == (55, 4)
