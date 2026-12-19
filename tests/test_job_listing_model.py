from datetime import date, timedelta

import pytest

from src.core.db_singleton import Database
from src.models.job_listing import JobListing


class FakeCursor:
    def __init__(self, owner_exists=True):
        self.statements = []
        self.owner_exists = owner_exists
        self.lastrowid = 901

    def execute(self, sql, params=()):
        self.statements.append((sql, params))

    def fetchone(self):
        return (901, 'Draft') if self.owner_exists else None

    def close(self):
        pass


class FakeConnection:
    def __init__(self, owner_exists=True):
        self.fake_cursor = FakeCursor(owner_exists)
        self.committed = False
        self.rolled_back = False

    def cursor(self):
        return self.fake_cursor

    def commit(self):
        self.committed = True

    def rollback(self):
        self.rolled_back = True

    def close(self):
        pass


def listing_data():
    return (
        'Backend Intern', 'Build APIs.', 'Python required.', 'Internship',
        'Cairo', 'Hybrid', '3 months', date.today() + timedelta(days=30),
    )


def test_new_published_listing_records_status_and_publication_date(monkeypatch):
    connection = FakeConnection()
    monkeypatch.setattr(Database, 'get_connection', staticmethod(lambda: connection))

    listing_id = JobListing.save(31, listing_data(), [2], status='Published')

    assert listing_id == 901
    assert connection.committed
    assert not connection.rolled_back
    assert "'Draft')" in connection.fake_cursor.statements[0][0]
    publication_update = connection.fake_cursor.statements[1][0]
    assert "status='Published'" in publication_update
    assert 'published_at=NOW()' in publication_update
    assert connection.fake_cursor.statements[2] == (
        'INSERT IGNORE INTO listing_skills (listing_id,skill_id) VALUES (%s,%s)', (901, 2),
    )


def test_owned_draft_publish_is_one_transaction_and_preserves_publication_time(monkeypatch):
    connection = FakeConnection()
    monkeypatch.setattr(Database, 'get_connection', staticmethod(lambda: connection))

    listing_id = JobListing.save(31, listing_data(), [2], listing_id=901, status='Published')

    assert listing_id == 901
    assert connection.committed
    sql = [statement for statement, _params in connection.fake_cursor.statements]
    assert 'FOR UPDATE' in sql[0]
    assert "status=%s WHERE listing_id=%s AND recruiter_id=%s" in sql[1]
    assert "published_at=COALESCE(published_at,NOW())" in sql[4]


def test_listing_cannot_be_saved_for_another_recruiter(monkeypatch):
    connection = FakeConnection(owner_exists=False)
    monkeypatch.setattr(Database, 'get_connection', staticmethod(lambda: connection))

    with pytest.raises(ValueError, match='not owned'):
        JobListing.save(31, listing_data(), [], listing_id=901, status='Published')

    assert connection.rolled_back
    assert not connection.committed
