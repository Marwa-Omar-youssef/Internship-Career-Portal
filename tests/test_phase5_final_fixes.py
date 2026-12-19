"""Regression tests for the defects found by the final Phase 5 compliance audit.

* Connection pool: concurrent requests used to fail with PoolError (HTTP 500)
as soon as more requests than pooled connections ran at once.
* FR-05: a published listing could be saved back to Draft.
* FR-09: POST /my-applications/resume existed but no page linked to it.

No test here needs MySQL.
"""
import threading
import time
from datetime import date, timedelta

import pytest
from mysql.connector import errors

from src.core import db_singleton
from src.core.business_rules import can_change_listing_status
from src.core.db_singleton import Database
from src.models.job_listing import JobListing
from src.models.skill import Skill
from src.models.student import Student
from tests.test_phase5_fr_fixes import LockingConnection, client_for, listing_data, recruiter, student  # noqa: F401


# ---------- Connection pool waits instead of failing ----------

class FakePool:
    """Behaves like MySQLConnectionPool: raises PoolError when every connection is out."""

    def __init__(self, pool_size, **_settings):
        self.size = pool_size
        self.out = 0
        self.peak = 0
        self.lock = threading.Lock()

    def get_connection(self):
        with self.lock:
            if self.out >= self.size:
                raise errors.PoolError('Failed getting connection; pool exhausted')
            self.out += 1
            self.peak = max(self.peak, self.out)
        pool = self

        class Conn:
            def close(self_inner):
                with pool.lock:
                    pool.out -= 1
        return Conn()


@pytest.fixture
def fake_pool(monkeypatch):
    created = []

    def factory(pool_name, pool_size, **settings):
        created.append(FakePool(pool_size, **settings))
        return created[-1]

    monkeypatch.setattr(db_singleton.pooling, 'MySQLConnectionPool', factory)
    monkeypatch.setattr(Database, '_pools', {})
    return created


def set_pool(monkeypatch, size, timeout):
    monkeypatch.setattr(db_singleton.Config, 'DB_POOL_SIZE', size)
    monkeypatch.setattr(db_singleton.Config, 'DB_POOL_TIMEOUT', timeout)


def test_more_concurrent_requests_than_connections_wait_instead_of_failing(fake_pool, monkeypatch):
    set_pool(monkeypatch, size=2, timeout=5)
    failures = []

    def request():
        try:
            conn = Database.get_connection()
            time.sleep(0.05)
            conn.close()
        except Exception as error:  # pragma: no cover - recorded for the assertion
            failures.append(error)

    threads = [threading.Thread(target=request) for _ in range(12)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert failures == []
    assert fake_pool[0].peak == 2


def test_pool_wait_has_a_timeout(fake_pool, monkeypatch):
    set_pool(monkeypatch, size=1, timeout=0)
    held = Database.get_connection()
    with pytest.raises(errors.PoolError, match='No database connection became free'):
        Database.get_connection()
    held.close()
    Database.get_connection().close()  # the slot is usable again


def test_closing_twice_frees_one_slot_only(fake_pool, monkeypatch):
    set_pool(monkeypatch, size=1, timeout=0)
    conn = Database.get_connection()
    conn.close()
    conn.close()
    Database.get_connection()
    with pytest.raises(errors.PoolError):
        Database.get_connection()


def test_failed_connect_frees_its_slot(monkeypatch):
    class BrokenPool:
        def get_connection(self):
            raise errors.InterfaceError('database is down')

    monkeypatch.setattr(db_singleton.pooling, 'MySQLConnectionPool', lambda **_k: BrokenPool())
    monkeypatch.setattr(Database, '_pools', {})
    set_pool(monkeypatch, size=1, timeout=0)
    for _ in range(3):  # would raise PoolError on the 2nd try if the slot leaked
        with pytest.raises(errors.InterfaceError):
            Database.get_connection()


def test_pool_size_is_clamped_to_the_driver_limit(fake_pool, monkeypatch):
    set_pool(monkeypatch, size=500, timeout=1)
    Database.get_connection().close()
    assert fake_pool[0].size == 32


# ---------- FR-05: published listings cannot go back to Draft ----------

@pytest.mark.parametrize('current,requested,allowed', [
    ('Draft', 'Draft', True), ('Draft', 'Published', True), ('Draft', 'Closed', True),
    ('Published', 'Published', True), ('Published', 'Closed', True),
    ('Published', 'Draft', False), ('Closed', 'Draft', False), ('Closed', 'Published', False),
])
def test_listing_status_rule(current, requested, allowed):
    assert can_change_listing_status(current, requested) is allowed


def test_model_refuses_published_to_draft(monkeypatch):
    connection = LockingConnection('Published')
    monkeypatch.setattr(Database, 'get_connection', staticmethod(lambda: connection))
    with pytest.raises(ValueError, match='cannot be moved back to Draft'):
        JobListing.save(31, listing_data(), [], listing_id=5, status='Draft')
    assert connection.rolled_back and not connection.committed
    assert len(connection.cur.statements) == 1  # only the locking SELECT ran


def test_draft_listing_can_still_be_saved_as_draft(monkeypatch):
    connection = LockingConnection('Draft')
    monkeypatch.setattr(Database, 'get_connection', staticmethod(lambda: connection))
    assert JobListing.save(31, listing_data(), [], listing_id=5, status='Draft') == 5
    assert connection.committed


def published_listing(monkeypatch):
    monkeypatch.setattr(JobListing, 'owned', staticmethod(lambda *_a: {
        'listing_id': 5, 'status': 'Published', 'title': 'Intern', 'description': 'D', 'requirements': 'R',
        'opportunity_type': 'Internship', 'location': 'Cairo', 'work_mode': 'Remote', 'duration': None,
        'deadline': date.today() + timedelta(days=9)}))
    monkeypatch.setattr(Skill, 'all', staticmethod(lambda: []))
    monkeypatch.setattr(JobListing, 'skills', staticmethod(lambda _lid: []))


def test_route_refuses_draft_for_published_listing_and_keeps_the_form(recruiter, monkeypatch):
    published_listing(monkeypatch)
    monkeypatch.setattr(JobListing, 'save', staticmethod(lambda *_a: pytest.fail('Must not save as Draft.')))
    client, token = client_for('Recruiter')
    form = {'csrf_token': token, 'action': 'draft', 'title': 'Edited title', 'description': 'D',
            'requirements': 'R', 'opportunity_type': 'Internship', 'location': 'Cairo',
            'work_mode': 'Remote', 'deadline': (date.today() + timedelta(days=9)).isoformat()}
    response = client.post('/recruiter/listings/5/edit', data=form)
    html = response.get_data(as_text=True)
    assert response.status_code == 200
    assert 'cannot be moved back to Draft' in html
    assert 'Edited title' in html


def test_published_listing_form_offers_no_draft_button(recruiter, monkeypatch):
    published_listing(monkeypatch)
    client, _ = client_for('Recruiter')
    html = client.get('/recruiter/listings/5/edit').get_data(as_text=True)
    assert 'value="draft"' not in html
    assert 'Save changes' in html


# ---------- FR-09: the My applications page links to the résumé upload ----------

def test_my_applications_page_has_a_working_resume_upload_form(student, monkeypatch):
    from src.models.application import Application
    monkeypatch.setattr(Application, 'for_student', staticmethod(lambda _sid: []))
    monkeypatch.setattr(Student, 'resumes', staticmethod(lambda _sid: [
        {'resume_id': 9, 'file_name': 'cv.pdf', 'uploaded_at': '2026-12-18 10:00'}]))
    client, _ = client_for()
    html = client.get('/my-applications').get_data(as_text=True)
    assert 'action="/my-applications/resume"' in html
    assert 'enctype="multipart/form-data"' in html
    assert 'name="resume"' in html and 'name="csrf_token"' in html
    assert 'cv.pdf' in html


def test_resume_upload_route_rejects_a_non_pdf_and_returns_to_my_applications(student):
    from io import BytesIO
    client, token = client_for()
    response = client.post('/my-applications/resume', data={
        'csrf_token': token, 'resume': (BytesIO(b'not a pdf'), 'notes.txt')},
        content_type='multipart/form-data')
    assert response.status_code == 302
    assert response.headers['Location'].endswith('/my-applications')
