"""Bonus 1C: Repository Pattern.

Models keep the business rules and call repositories; repositories hold the
SQL and file I/O. These tests replace repositories (or the connection) with
fakes, so no MySQL is needed.
"""
from datetime import datetime, timedelta
from io import BytesIO

import pytest
from werkzeug.datastructures import FileStorage

from src.core.db_singleton import Database
from src.models.application import Application
from src.models.favorite import Favorite
from src.models.interview import Interview
from src.models.resume import Resume
from src.models.student import Student
from src.repositories.favorite_repository import FavoriteRepository
from src.repositories.resume_repository import ResumeFileRepository


class FakeCursor:
    def __init__(self, rows):
        self.rows = list(rows)
        self.statements = []
        self.lastrowid = 41

    def execute(self, sql, params=()):
        self.statements.append((sql, params))

    def fetchone(self):
        return self.rows.pop(0) if self.rows else None

    def close(self):
        pass


class FakeConnection:
    def __init__(self, rows=()):
        self.cursor_obj = FakeCursor(rows)
        self.committed = self.rolled_back = False

    def cursor(self, **_kwargs):
        return self.cursor_obj

    def commit(self):
        self.committed = True

    def rollback(self):
        self.rolled_back = True

    def close(self):
        pass


def use_connection(monkeypatch, connection):
    monkeypatch.setattr(Database, 'get_connection', staticmethod(lambda: connection))
    return connection


# ----- the model decides, the repository stores -----

def test_favorite_rule_is_in_the_model_and_storage_in_the_repository(monkeypatch):
    monkeypatch.setattr(FavoriteRepository, 'find', staticmethod(lambda *_a: None))
    monkeypatch.setattr(FavoriteRepository, 'insert_if_open', staticmethod(lambda *_a: 0))

    with pytest.raises(ValueError, match='Only open, published'):
        Favorite.toggle(4, 9)


def test_saving_a_favorite_goes_through_the_repository(monkeypatch):
    saved = []
    monkeypatch.setattr(FavoriteRepository, 'find', staticmethod(lambda *_a: None))
    monkeypatch.setattr(FavoriteRepository, 'insert_if_open',
                        staticmethod(lambda sid, lid: saved.append((sid, lid)) or 1))

    assert Favorite.toggle(4, 9) is True
    assert saved == [(4, 9)]


def test_a_refused_status_change_rolls_back_and_writes_nothing(monkeypatch):
    connection = use_connection(monkeypatch, FakeConnection(rows=[('Rejected', 3, 'Data Intern')]))

    with pytest.raises(ValueError, match='Cannot change status'):
        Application.update_status(17, 5, 'Accepted')

    assert connection.rolled_back and not connection.committed
    assert len(connection.cursor_obj.statements) == 1  # only the locking SELECT


def test_status_change_and_notification_share_one_transaction(monkeypatch):
    connection = use_connection(monkeypatch, FakeConnection(rows=[('Submitted', 3, 'Data Intern')]))

    Application.update_status(17, 5, 'Under Review')

    sql = [statement for statement, _ in connection.cursor_obj.statements]
    assert 'FOR UPDATE' in sql[0]
    assert sql[1].startswith('UPDATE applications SET status=')
    assert sql[2].startswith('INSERT INTO notifications')
    assert connection.committed and not connection.rolled_back


def test_interview_for_an_unshortlisted_application_is_refused_inside_the_transaction(monkeypatch):
    connection = use_connection(monkeypatch, FakeConnection(rows=[('Submitted', 3, 'Data Intern')]))

    with pytest.raises(ValueError, match='Only shortlisted'):
        Interview.save(17, 5, datetime.now() + timedelta(days=2), 'Online', 'https://meet.example')

    assert connection.rolled_back
    assert not any('INSERT INTO interviews' in sql for sql, _ in connection.cursor_obj.statements)


def test_profile_save_is_one_unit_of_work(monkeypatch):
    connection = use_connection(monkeypatch, FakeConnection())

    Student.save_profile(8, 'Amira', 'amira@example.test', 4,
                         {'university': 'ZC', 'major': 'CS', 'graduation_year': 2027,
                          'career_interests': 'Data'}, [1, 2])

    sql = [statement for statement, _ in connection.cursor_obj.statements]
    assert sql[0].startswith('UPDATE users SET name=')
    assert sql[1].startswith('UPDATE students SET')
    assert sum('INSERT IGNORE INTO student_skills' in s for s in sql) == 2
    assert connection.committed


# ----- résumé files: file I/O lives in ResumeFileRepository -----

def pdf_upload(name='cv.pdf'):
    return FileStorage(stream=BytesIO(b'%PDF-1.4 test'), filename=name)


def test_saved_resume_gets_a_random_name_inside_the_folder(tmp_path):
    original, path = Resume.store(pdf_upload('My CV.pdf'), tmp_path / 'resumes')

    assert original == 'My_CV.pdf'
    assert path.endswith('.pdf') and 'My_CV' not in path
    assert (tmp_path / 'resumes').joinpath(path.split('/')[-1]).read_bytes().startswith(b'%PDF')


def test_discarding_a_resume_deletes_its_file(tmp_path):
    _original, path = ResumeFileRepository.save(pdf_upload(), tmp_path)

    Resume.discard(path)
    Resume.discard(None)  # nothing stored: nothing to do

    assert not list(tmp_path.iterdir())


def test_resume_files_outside_the_upload_folder_are_never_served(tmp_path):
    uploads = tmp_path / 'uploads'
    _original, path = ResumeFileRepository.save(pdf_upload(), uploads)
    secret = tmp_path / 'secret.pdf'
    secret.write_bytes(b'%PDF- private')

    assert Resume.file_path(path, uploads, tmp_path) is not None
    assert Resume.file_path(str(secret), uploads, tmp_path) is None
    assert Resume.file_path('../secret.pdf', uploads, tmp_path) is None
    assert Resume.file_path('missing.pdf', uploads, tmp_path) is None
