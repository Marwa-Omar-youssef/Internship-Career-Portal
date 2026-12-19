"""Bonus 2 (SRS v2.0): tests for the five new functional requirements FR-21 to FR-25.

Unit and route tests replace repositories or model calls, so they need no MySQL.
The last test runs the same features against the real test database.
"""
import csv
from datetime import date, timedelta
from io import StringIO
import os
from uuid import uuid4

import pytest

from src.app import create_app
from src.config import Config
from src.core.db_singleton import Database
from src.core.ranking import BestSkillMatch, ranking_for
from src.models.applicant_export import ApplicantExport
from src.models.application import Application
from src.models.favorite import Favorite
from src.models.job_listing import JobListing
from src.models.notification import Notification
from src.models.recruiter import Recruiter
from src.models.student import Student
from src.repositories.job_listing_repository import JobListingRepository
from src.repositories.student_repository import StudentRepository

TODAY = date(2027, 3, 10)


class NewFrConfig:
    TESTING = True
    SECRET_KEY = 'new-fr-test-secret'


def client_for(role, user_id=1):
    client = create_app(NewFrConfig).test_client()
    with client.session_transaction() as session:
        session.update(user_id=user_id, role=role, name='Tester', _csrf_token='tok')
    return client


# ---------------- FR-21: sort opportunities by skill match ----------------

LISTINGS = [
    {'listing_id': 1, 'deadline': date(2027, 4, 1)},
    {'listing_id': 2, 'deadline': date(2027, 3, 20)},
    {'listing_id': 3, 'deadline': date(2027, 3, 15)},
    {'listing_id': 4, 'deadline': date(2027, 3, 12)},
]
CONTEXT = {'student_skill_ids': {10, 11},
           'listing_skill_ids': {1: {10, 11}, 2: {10, 12}, 3: {12, 13}, 4: set()}}


def test_fr21_best_match_ranks_by_percentage_and_puts_no_skill_listings_last():
    ranked = BestSkillMatch().rank(LISTINGS, CONTEXT)
    assert [(l['listing_id'], l['match_percent']) for l in ranked] == [(1, 100), (2, 50), (3, 0), (4, None)]


def test_fr21_equal_matches_are_ordered_by_soonest_deadline():
    context = {'student_skill_ids': {10}, 'listing_skill_ids': {1: {10}, 2: {10}, 3: {10}}}
    assert [l['listing_id'] for l in BestSkillMatch().rank(LISTINGS[:3], context)] == [3, 2, 1]


def test_fr21_is_a_ranking_strategy_selected_by_the_sort_value():
    assert isinstance(ranking_for('match'), BestSkillMatch)


def test_fr21_search_builds_the_match_context_from_repositories(monkeypatch):
    monkeypatch.setattr(JobListingRepository, 'search', staticmethod(lambda *_a: [dict(l) for l in LISTINGS]))
    monkeypatch.setattr(StudentRepository, 'skills', staticmethod(lambda _sid: [{'skill_id': 10}, {'skill_id': 11}]))
    monkeypatch.setattr(JobListingRepository, 'skill_ids_for', staticmethod(lambda ids: CONTEXT['listing_skill_ids']))
    assert [l['listing_id'] for l in JobListing.search({'sort': 'match'}, student_id=4)] == [1, 2, 3, 4]


def test_fr21_opportunity_page_offers_the_option_and_shows_percentages(monkeypatch):
    monkeypatch.setattr(Student, 'by_user', staticmethod(lambda _u: {'student_id': 4}))
    monkeypatch.setattr(JobListing, 'search', staticmethod(lambda *_a, **_k: [
        {'listing_id': 1, 'title': 'Data Intern', 'deadline': '2027-04-01', 'match_percent': 75, 'skill_count': 4}]))
    page = client_for('Student').get('/opportunities?sort=match').get_data(as_text=True)
    assert 'Best skill match' in page and '75% skill match' in page


# ---------------- FR-22: unread count and mark all as read ----------------

def test_fr22_unread_count_counts_only_unread_notifications():
    assert Notification.unread_count([{'is_read': 0}, {'is_read': 1}, {'is_read': False}]) == 2
    assert Notification.unread_count([]) == 0


def test_fr22_page_shows_the_count_and_mark_all_marks_only_the_users_own(monkeypatch):
    calls = []
    monkeypatch.setattr(Notification, 'all', staticmethod(lambda _u: [
        {'notification_id': 1, 'message': 'a', 'is_read': 0, 'created_at': ''},
        {'notification_id': 2, 'message': 'b', 'is_read': 1, 'created_at': ''}]))
    monkeypatch.setattr('src.repositories.notification_repository.execute',
                        lambda sql, params: calls.append((sql, params)) or (0, 1))
    client = client_for('Recruiter', user_id=9)
    page = client.get('/notifications').get_data(as_text=True)
    assert '1 unread' in page and 'Mark all as read' in page

    response = client.post('/notifications/read-all', data={'csrf_token': 'tok'})
    assert response.status_code == 302
    assert calls == [("UPDATE notifications SET is_read=TRUE WHERE user_id=%s AND is_read=FALSE", (9,))]


# ---------------- FR-23: reminders for saved opportunities closing soon ----------------

def test_fr23_closing_soon_keeps_open_unapplied_favorites_due_within_seven_days():
    favorites = [
        {'listing_id': 1, 'listing_status': 'Published', 'applied': 0, 'deadline': TODAY + timedelta(days=7)},
        {'listing_id': 2, 'listing_status': 'Published', 'applied': 0, 'deadline': TODAY},
        {'listing_id': 3, 'listing_status': 'Published', 'applied': 0, 'deadline': TODAY + timedelta(days=8)},
        {'listing_id': 4, 'listing_status': 'Published', 'applied': 1, 'deadline': TODAY + timedelta(days=1)},
        {'listing_id': 5, 'listing_status': 'Closed', 'applied': 0, 'deadline': TODAY + timedelta(days=1)},
        {'listing_id': 6, 'listing_status': 'Published', 'applied': 0, 'deadline': TODAY - timedelta(days=1)},
        {'listing_id': 7, 'listing_status': 'Published', 'applied': 0, 'deadline': str(TODAY + timedelta(days=3))},
    ]
    assert [f['listing_id'] for f in Favorite.closing_soon(favorites, today=TODAY)] == [2, 7, 1]


def test_fr23_favorites_page_shows_the_closing_soon_section(monkeypatch):
    monkeypatch.setattr(Student, 'by_user', staticmethod(lambda _u: {'student_id': 4}))
    monkeypatch.setattr(Favorite, 'all', staticmethod(lambda _s: [
        {'listing_id': 1, 'title': 'Data Intern', 'company_name': 'Acme', 'listing_status': 'Published',
         'applied': 0, 'deadline': date.today() + timedelta(days=2)}]))
    page = client_for('Student').get('/favorites').get_data(as_text=True)
    assert 'Closing soon' in page and 'Data Intern' in page


# ---------------- FR-24: duplicate a listing as a draft ----------------

class FakeCursor:
    def __init__(self, row):
        self.row, self.statements, self.lastrowid = row, [], 99

    def execute(self, sql, params=()):
        self.statements.append((sql, params))

    def fetchone(self):
        return self.row

    def close(self):
        pass


class FakeConnection:
    def __init__(self, row):
        self.cur, self.committed, self.rolled_back = FakeCursor(row), False, False

    def cursor(self, **_k):
        return self.cur

    def commit(self):
        self.committed = True

    def rollback(self):
        self.rolled_back = True

    def close(self):
        pass


def test_fr24_duplicate_creates_a_draft_copy_with_skills_and_a_valid_deadline(monkeypatch):
    source = ('Data Intern', 'desc', 'reqs', 'Internship', 'Cairo', 'Remote', '3 months', TODAY - timedelta(days=5))
    connection = FakeConnection(source)
    monkeypatch.setattr(Database, 'get_connection', staticmethod(lambda: connection))

    assert JobListing.duplicate(12, 5, today=TODAY) == 99

    sql = connection.cur.statements
    assert 'FOR UPDATE' in sql[0][0] and sql[0][1] == (12, 5)
    assert "'Draft'" in sql[1][0]
    assert sql[1][1] == (5, 'Copy of Data Intern', 'desc', 'reqs', 'Internship', 'Cairo', 'Remote', '3 months', TODAY)
    assert sql[2][0].startswith('INSERT INTO listing_skills') and sql[2][1] == (99, 12)
    assert connection.committed


def test_fr24_another_recruiters_listing_cannot_be_duplicated(monkeypatch):
    connection = FakeConnection(None)
    monkeypatch.setattr(Database, 'get_connection', staticmethod(lambda: connection))
    with pytest.raises(ValueError):
        JobListing.duplicate(12, 5)
    assert connection.rolled_back and len(connection.cur.statements) == 1


def test_fr24_copy_title_fits_the_title_column():
    assert JobListing.copy_title('x' * 150) == 'Copy of ' + 'x' * 142
    assert len(JobListing.copy_title('x' * 150)) == 150


def test_fr24_route_opens_the_new_draft_for_editing(monkeypatch):
    monkeypatch.setattr(Recruiter, 'by_user', staticmethod(lambda _u: {'recruiter_id': 5}))
    monkeypatch.setattr(JobListing, 'duplicate', staticmethod(lambda lid, rid: 77))
    response = client_for('Recruiter').post('/recruiter/listings/12/duplicate', data={'csrf_token': 'tok'})
    assert response.status_code == 302 and response.headers['Location'].endswith('/recruiter/listings/77/edit')


# ---------------- FR-25: export applicants as CSV ----------------

ROWS = [{'student_name': 'Amira', 'student_email': 'a@example.test', 'university': 'ZC', 'major': 'CS',
         'status': 'Shortlisted', 'review_group': 'Top Candidates', 'submitted_at': '2027-03-01 10:00:00',
         'file_path': '/secret/path.pdf'},
        {'student_name': '=HYPERLINK("http://evil")', 'student_email': 'b@example.test', 'university': None,
         'major': '+1', 'status': 'Submitted', 'review_group': 'New Applicants', 'submitted_at': None}]


def test_fr25_csv_has_the_documented_columns_and_no_private_data():
    rows = list(csv.reader(StringIO(ApplicantExport.to_csv(ROWS))))
    assert rows[0] == ['Name', 'Email', 'University', 'Major', 'Status', 'Review group', 'Submitted at']
    assert rows[1] == ['Amira', 'a@example.test', 'ZC', 'CS', 'Shortlisted', 'Top Candidates', '2027-03-01 10:00:00']
    assert '/secret/path.pdf' not in ApplicantExport.to_csv(ROWS)


def test_fr25_cells_that_would_run_as_spreadsheet_formulas_are_neutralised():
    rows = list(csv.reader(StringIO(ApplicantExport.to_csv(ROWS))))
    assert rows[2][0] == "'=HYPERLINK(\"http://evil\")" and rows[2][3] == "'+1" and rows[2][2] == ''


def test_fr25_route_downloads_only_the_recruiters_own_listing(monkeypatch):
    monkeypatch.setattr(Recruiter, 'by_user', staticmethod(lambda _u: {'recruiter_id': 5}))
    monkeypatch.setattr(JobListing, 'owned', staticmethod(lambda lid, rid: {'listing_id': lid} if lid == 12 else None))
    monkeypatch.setattr(Application, 'board', staticmethod(lambda lid, rid, status=None: ROWS[:1]))
    client = client_for('Recruiter')

    response = client.get('/recruiter/applicants/12/export.csv')
    assert response.status_code == 200 and response.mimetype == 'text/csv'
    assert 'attachment; filename="applicants-listing-12.csv"' == response.headers['Content-Disposition']
    assert 'Amira' in response.get_data(as_text=True)
    assert client.get('/recruiter/applicants/13/export.csv').status_code == 404


def test_fr25_students_cannot_export(monkeypatch):
    response = client_for('Student').get('/recruiter/applicants/12/export.csv')
    assert response.status_code == 302 and response.headers['Location'].endswith('/student')


# ---------------- all five against the real test database ----------------

class LiveConfig:
    TESTING = True
    SECRET_KEY = 'new-fr-live-secret'
    DB_HOST, DB_PORT, DB_USER = Config.DB_HOST, Config.DB_PORT, Config.DB_USER
    DB_PASSWORD, DB_NAME = Config.DB_PASSWORD, Config.DB_NAME


@pytest.mark.mysql_integration
def test_new_frs_against_the_mysql_test_database():
    if os.getenv('ICP_MYSQL_INTEGRATION') != '1':
        pytest.skip('Set ICP_MYSQL_INTEGRATION=1 to opt into test-database writes.')
    if Config.DB_NAME != 'internship_career_portal_test':
        pytest.fail('Refused: DB_NAME must be internship_career_portal_test.')
    from src.models.user import User

    app = create_app(LiveConfig)
    suffix = uuid4().hex[:10]
    user_ids, listing_ids = [], []
    with app.app_context():
        try:
            rec_user, _ = User.register('FR Recruiter', f'fr-rec-{suffix}@example.test', f'Pw-{suffix}-1!', 'Recruiter', 'FR Co')
            stu_user, _ = User.register('FR Student', f'fr-stu-{suffix}@example.test', f'Pw-{suffix}-1!', 'Student')
            user_ids += [rec_user, stu_user]
            recruiter_id = Recruiter.by_user(rec_user)['recruiter_id']
            student_id = Student.by_user(stu_user)['student_id']
            with Database.transaction() as cur:
                cur.execute('SELECT skill_id FROM skills ORDER BY skill_id LIMIT 2')
                s1, s2 = [row[0] for row in cur.fetchall()]
            Student.update(student_id, {'university': '', 'major': '', 'graduation_year': None,
                                        'career_interests': ''}, [s1])
            soon = date.today() + timedelta(days=3)
            full = JobListing.save(recruiter_id, (f'FR full {suffix}', 'd', 'r', 'Internship', 'Cairo', 'Remote', None, soon), [s1], status='Published')
            half = JobListing.save(recruiter_id, (f'FR half {suffix}', 'd', 'r', 'Internship', 'Cairo', 'Remote', None, soon), [s1, s2], status='Published')
            listing_ids += [full, half]

            # FR-21
            ranked = [l for l in JobListing.search({'q': suffix, 'sort': 'match'}, student_id)]
            assert [(l['listing_id'], l['match_percent']) for l in ranked] == [(full, 100), (half, 50)]

            # FR-23 (applied flag comes from the favorites query)
            Favorite.toggle(student_id, full); Favorite.toggle(student_id, half)
            Student.add_resume(student_id, 'cv.pdf', '/nonexistent/cv.pdf')
            resume_id = Student.resumes(student_id)[0]['resume_id']
            Application.submit(student_id, half, resume_id)
            assert [f['listing_id'] for f in Favorite.closing_soon(Favorite.all(student_id))] == [full]

            # FR-22: the application above notified the recruiter
            assert Notification.unread_count(Notification.all(rec_user)) == 1
            assert Notification.mark_all_read(rec_user) == 1
            assert Notification.unread_count(Notification.all(rec_user)) == 0

            # FR-24
            copy_id = JobListing.duplicate(half, recruiter_id)
            listing_ids.append(copy_id)
            copy = JobListing.owned(copy_id, recruiter_id)
            assert copy['status'] == 'Draft' and copy['title'] == f'Copy of FR half {suffix}'
            assert {s['skill_id'] for s in JobListing.skills(copy_id)} == {s1, s2}

            # FR-25
            rows = list(csv.reader(StringIO(ApplicantExport.to_csv(Application.board(half, recruiter_id)))))
            assert rows[1][:2] == ['FR Student', f'fr-stu-{suffix}@example.test'] and rows[1][4] == 'Submitted'
        finally:
            with Database.transaction() as cur:
                for lid in listing_ids:
                    cur.execute('DELETE FROM applications WHERE listing_id=%s', (lid,))
                    cur.execute('DELETE FROM favorites WHERE listing_id=%s', (lid,))
                    cur.execute('DELETE FROM listing_skills WHERE listing_id=%s', (lid,))
                    cur.execute('DELETE FROM job_listings WHERE listing_id=%s', (lid,))
                for uid in user_ids:
                    cur.execute('DELETE FROM notifications WHERE user_id=%s', (uid,))
                    cur.execute('DELETE FROM student_skills WHERE student_id IN (SELECT student_id FROM students WHERE user_id=%s)', (uid,))
                    cur.execute('DELETE FROM resumes WHERE student_id IN (SELECT student_id FROM students WHERE user_id=%s)', (uid,))
                    cur.execute('DELETE FROM students WHERE user_id=%s', (uid,))
                    cur.execute('DELETE FROM recruiters WHERE user_id=%s', (uid,))
                    cur.execute('DELETE FROM users WHERE user_id=%s', (uid,))
