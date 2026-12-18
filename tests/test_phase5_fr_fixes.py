"""Regression tests for defects found in the Phase 5 FR audit (live probe on the test DB).

Each test reproduces one defect that the live audit found, so it cannot come
back. No test here needs MySQL.
"""
from datetime import date, timedelta

import pytest

from src.app import create_app
from src.core.db_singleton import Database
from src.repositories import favorite_repository as favorite_module  # SQL lives in the repository (Bonus 1C)
from src.models.application import Application
from src.models.favorite import Favorite
from src.models.job_listing import JobListing
from src.models.recruiter import Recruiter
from src.models.skill import Skill
from src.models.student import Student


class TestConfig:
    TESTING = True
    SECRET_KEY = 'fr-fix-regression-secret'
    UPLOAD_FOLDER = '/tmp/icp-upload-tests'


def client_for(role='Student'):
    client = create_app(TestConfig).test_client()
    client.get('/login')
    with client.session_transaction() as session:
        session.update(user_id=12, role=role, name='Test User')
        token = session['_csrf_token']
    return client, token


@pytest.fixture
def student(monkeypatch):
    monkeypatch.setattr(Student, 'by_user', staticmethod(lambda _uid: {'student_id': 4}))


@pytest.fixture
def recruiter(monkeypatch):
    monkeypatch.setattr(Recruiter, 'by_user', staticmethod(lambda _uid: {'recruiter_id': 31, 'company_name': 'Acme'}))


def favorite_row(listing_id, status, days_left):
    return {'favorite_id': listing_id, 'listing_id': listing_id, 'title': f'Listing {listing_id}',
            'listing_status': status, 'deadline': date.today() + timedelta(days=days_left),
            'company_name': 'Acme', 'saved_at': '2026-12-18'}


# ---------- FR-15: favorites page flags only closed or expired listings ----------

def test_favorites_flag_only_closed_or_expired_listings(student, monkeypatch):
    monkeypatch.setattr(Favorite, 'all', staticmethod(lambda _sid: [
        favorite_row(1, 'Published', 10),   # open: no flag
        favorite_row(2, 'Closed', 10),      # closed by recruiter
        favorite_row(3, 'Published', -1),   # deadline passed
    ]))
    client, _ = client_for()
    html = client.get('/favorites').get_data(as_text=True)
    assert html.count('Closed or expired') == 2
    assert 'Acme · Published' in html and 'Acme · Closed' in html


# ---------- FR-15: only open, published listings can be saved ----------

def test_favorite_insert_is_limited_to_open_published_listings(monkeypatch):
    statements = []
    monkeypatch.setattr(favorite_module, 'query', lambda *_a, **_k: None)
    monkeypatch.setattr(favorite_module, 'execute', lambda sql, params: statements.append((sql, params)) or (0, 1))
    assert Favorite.toggle(4, 8) is True
    sql, params = statements[0]
    assert "status='Published'" in sql and 'deadline>=CURDATE()' in sql
    assert params == (4, 8)


def test_favorite_on_unavailable_listing_raises_instead_of_saving(monkeypatch):
    monkeypatch.setattr(favorite_module, 'query', lambda *_a, **_k: None)
    monkeypatch.setattr(favorite_module, 'execute', lambda *_a: (0, 0))
    with pytest.raises(ValueError, match='Only open, published'):
        Favorite.toggle(4, 999)


def test_saved_favorite_can_always_be_removed(monkeypatch):
    statements = []
    monkeypatch.setattr(favorite_module, 'query', lambda *_a, **_k: {'favorite_id': 77})
    monkeypatch.setattr(favorite_module, 'execute', lambda sql, params: statements.append((sql, params)) or (0, 1))
    assert Favorite.toggle(4, 8) is False
    assert statements == [('DELETE FROM favorites WHERE favorite_id=%s', (77,))]


def test_favorite_route_reports_unavailable_listing_without_500(student, monkeypatch):
    def refuse(*_args):
        raise ValueError('Only open, published opportunities can be saved.')

    monkeypatch.setattr(Favorite, 'toggle', staticmethod(refuse))
    client, token = client_for()
    response = client.post('/opportunities/999/favorite', data={'csrf_token': token}, follow_redirects=False)
    assert response.status_code == 302
    with client.session_transaction() as session:
        assert ('error', 'Only open, published opportunities can be saved.') in session['_flashes']


# ---------- FR-05: closed listings are read-only ----------

class LockingCursor:
    def __init__(self, status):
        self.status = status
        self.statements = []

    def execute(self, sql, params=()):
        self.statements.append(sql)

    def fetchone(self):
        return (5, self.status)

    def close(self):
        pass


class LockingConnection:
    def __init__(self, status):
        self.cur = LockingCursor(status)
        self.committed = self.rolled_back = False

    def cursor(self):
        return self.cur

    def commit(self):
        self.committed = True

    def rollback(self):
        self.rolled_back = True

    def close(self):
        pass


def listing_data():
    return ('Intern', 'Desc', 'Reqs', 'Internship', 'Cairo', 'Remote', None, date.today() + timedelta(days=9))


@pytest.mark.parametrize('status', ['Published', 'Draft'])
def test_closed_listing_cannot_be_saved_or_republished(monkeypatch, status):
    connection = LockingConnection('Closed')
    monkeypatch.setattr(Database, 'get_connection', staticmethod(lambda: connection))
    with pytest.raises(ValueError, match='Closed listings'):
        JobListing.save(31, listing_data(), [], listing_id=5, status=status)
    assert connection.rolled_back and not connection.committed
    assert len(connection.cur.statements) == 1  # only the locking SELECT ran


def test_open_listing_edit_still_saves(monkeypatch):
    connection = LockingConnection('Published')
    monkeypatch.setattr(Database, 'get_connection', staticmethod(lambda: connection))
    assert JobListing.save(31, listing_data(), [], listing_id=5, status='Published') == 5
    assert connection.committed


@pytest.mark.parametrize('method', ['get', 'post'])
def test_closed_listing_edit_route_redirects_to_list(recruiter, monkeypatch, method):
    monkeypatch.setattr(JobListing, 'owned', staticmethod(lambda *_a: {'listing_id': 5, 'status': 'Closed'}))
    monkeypatch.setattr(Skill, 'all', staticmethod(lambda: []))
    monkeypatch.setattr(JobListing, 'skills', staticmethod(lambda _lid: []))
    monkeypatch.setattr(JobListing, 'save', staticmethod(lambda *_a: pytest.fail('Closed listing must not be saved.')))
    client, token = client_for('Recruiter')
    response = getattr(client, method)('/recruiter/listings/5/edit', data={'csrf_token': token, 'action': 'publish'})
    assert response.status_code == 302
    assert response.headers['Location'].endswith('/recruiter/listings')


def test_listing_list_hides_edit_for_closed_listing(recruiter, monkeypatch):
    monkeypatch.setattr(JobListing, 'owned_all', staticmethod(lambda _rid: [
        {'listing_id': 1, 'title': 'Open', 'status': 'Published', 'deadline': date.today(), 'location': 'Cairo'},
        {'listing_id': 2, 'title': 'Shut', 'status': 'Closed', 'deadline': date.today(), 'location': 'Cairo'},
    ]))
    client, _ = client_for('Recruiter')
    html = client.get('/recruiter/listings').get_data(as_text=True)
    assert '/recruiter/listings/1/edit' in html
    assert '/recruiter/listings/2/edit' not in html


# ---------- FR-10: students see when the status last changed ----------

def test_my_applications_shows_last_status_update(student, monkeypatch):
    monkeypatch.setattr(Application, 'for_student', staticmethod(lambda _sid: [{
        'application_id': 5, 'title': 'Data Intern', 'company_name': 'Acme', 'status': 'Under Review',
        'review_group': 'New Applicants', 'submitted_at': '2026-12-10 09:00:00',
        'last_updated_at': '2026-12-12 14:30:00', 'interview_date': None, 'student_feedback': None,
    }]))
    monkeypatch.setattr(Student, 'resumes', staticmethod(lambda _sid: []))
    client, _ = client_for()
    html = client.get('/my-applications').get_data(as_text=True)
    assert '<th>Last updated</th>' in html
    assert '2026-12-12 14:30:00' in html


# ---------- FR-20: details include company contact information ----------

def test_details_show_company_contact_information(student, monkeypatch):
    monkeypatch.setattr(JobListing, 'get', staticmethod(lambda _lid: {
        'listing_id': 8, 'title': 'Data Intern', 'status': 'Published',
        'deadline': date.today() + timedelta(days=5), 'opportunity_type': 'Internship',
        'company_name': 'Acme', 'location': 'Cairo', 'work_mode': 'Remote', 'description': 'd',
        'requirements': 'r', 'duration': None, 'industry': 'Tech', 'company_description': 'About Acme',
        'contact_information': 'hr@acme.test',
    }))
    monkeypatch.setattr(JobListing, 'skills', staticmethod(lambda _lid: []))
    monkeypatch.setattr(Favorite, 'all', staticmethod(lambda _sid: []))
    monkeypatch.setattr(Application, 'exists', staticmethod(lambda *_a: False))
    client, _ = client_for()
    assert 'Contact: hr@acme.test' in client.get('/opportunities/8').get_data(as_text=True)


# ---------- Navigation matches role access ----------

def test_recruiter_navigation_has_no_student_only_links(recruiter, monkeypatch):
    monkeypatch.setattr(JobListing, 'owned_all', staticmethod(lambda _rid: []))
    client, _ = client_for('Recruiter')
    html = client.get('/recruiter').get_data(as_text=True)
    assert 'href="/opportunities"' not in html
    assert 'href="/my-applications"' not in html
    assert 'href="/recruiter/listings"' in html


def test_student_navigation_links_to_opportunities(student, monkeypatch):
    monkeypatch.setattr(Application, 'for_student', staticmethod(lambda _sid: []))
    monkeypatch.setattr(Student, 'resumes', staticmethod(lambda _sid: []))
    from src.models.notification import Notification
    monkeypatch.setattr(Notification, 'all', staticmethod(lambda _uid: []))
    client, _ = client_for()
    html = client.get('/student').get_data(as_text=True)
    assert 'href="/opportunities"' in html
    assert 'href="/recruiter/listings"' not in html
