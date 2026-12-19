"""Phase 5 tests for recruiter and platform management (Marwa).

FR-05 listings, FR-11 applicants, FR-12 status decisions, FR-13 interviews,
FR-14 notifications, FR-17 shortlisting board, FR-19 notes and feedback.
None of these tests needs MySQL: models get fake connections, and
routes get stubbed model methods.
"""
import ast
from datetime import date, datetime, timedelta
from pathlib import Path

import pytest

from src.app import create_app
from src.core import business_rules
from src.core.business_rules import APPLICATION_STATUSES, MAX_RECRUITER_TEXT_LENGTH
from src.core.db_singleton import Database
from src.repositories import application_repository as application_module  # SQL lives in the repository (Bonus 1C)
from src.repositories import job_listing_repository as job_listing_module
from src.repositories import notification_repository as notification_module
from src.models.application import Application
from src.models.evaluation_note import EvaluationNote
from src.models.interview import Interview
from src.models.job_listing import JobListing
from src.models.notification import Notification
from src.models.recruiter import Recruiter

SRC = Path(__file__).resolve().parents[1] / 'src'
RECRUITER_ID = 31
APPLICATION = {
    'application_id': 17, 'listing_id': 8, 'status': 'Shortlisted',
    'student_name': 'Amira', 'student_email': 'amira@example.test',
    'title': 'Data Intern', 'resume_id': 22, 'file_name': 'cv.pdf',
    'review_group': 'New Applicants', 'student_feedback': None,
}


class TestConfig:
    TESTING = True
    SECRET_KEY = 'marwa-phase5-test-secret'


def logged_in(role='Recruiter', user_id=21):
    client = create_app(TestConfig).test_client()
    client.get('/login')
    with client.session_transaction() as session:
        session.update(user_id=user_id, role=role, name='Test User')
        token = session['_csrf_token']
    return client, token


def flashes(client):
    with client.session_transaction() as session:
        return [message for _category, message in session.get('_flashes', [])]


class FakeCursor:
    def __init__(self, rows):
        self.rows = list(rows)
        self.statements = []
        self.lastrowid = 99
        self.rowcount = 1

    def execute(self, sql, params=()):
        self.statements.append((' '.join(sql.split()), params))

    def fetchone(self):
        return self.rows.pop(0) if self.rows else None

    def close(self):
        pass


class FakeConnection:
    def __init__(self, *rows):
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

    @property
    def statements(self):
        return self.cursor_obj.statements


def use_connection(monkeypatch, connection):
    monkeypatch.setattr(Database, 'get_connection', staticmethod(lambda: connection))
    return connection


@pytest.fixture
def recruiter(monkeypatch):
    monkeypatch.setattr(Recruiter, 'by_user', staticmethod(lambda _uid: {'recruiter_id': RECRUITER_ID}))


@pytest.fixture
def no_recruiter_profile(monkeypatch):
    monkeypatch.setattr(Recruiter, 'by_user', staticmethod(lambda _uid: None))


@pytest.fixture
def owned_application(monkeypatch, recruiter):
    item = dict(APPLICATION)
    monkeypatch.setattr(Application, 'owned', staticmethod(lambda *_args: item))
    monkeypatch.setattr(EvaluationNote, 'for_application', staticmethod(lambda *_args: []))
    monkeypatch.setattr(Interview, 'by_application', staticmethod(lambda *_args: None))
    return item


# ---------------------------------------------------------------- FR-05

def test_listing_controller_leaves_sql_to_the_model():
    tree = ast.parse((SRC / 'controllers' / 'listing_controller.py').read_text(encoding='utf-8'))
    imports = [node.module for node in ast.walk(tree) if isinstance(node, ast.ImportFrom)]
    strings = [node.value for node in ast.walk(tree)
               if isinstance(node, ast.Constant) and isinstance(node.value, str)]

    assert 'src.core.db_singleton' not in imports
    assert not [text for text in strings if 'UPDATE ' in text or 'SELECT ' in text]


def test_close_model_is_scoped_to_the_owner_and_skips_closed_listings(monkeypatch):
    calls = []
    monkeypatch.setattr(job_listing_module, 'execute', lambda sql, params: calls.append((sql, params)) or (0, 1))

    assert JobListing.close(73, RECRUITER_ID) is True
    sql, params = calls[0]
    assert "SET status='Closed'" in sql
    assert 'recruiter_id=%s' in sql and "status<>'Closed'" in sql
    assert params == (73, RECRUITER_ID)


def test_closing_an_already_closed_or_unowned_listing_changes_nothing(monkeypatch):
    monkeypatch.setattr(job_listing_module, 'execute', lambda *_args: (0, 0))

    assert JobListing.close(73, RECRUITER_ID) is False


def test_close_route_needs_a_company_profile(monkeypatch, no_recruiter_profile):
    monkeypatch.setattr(JobListing, 'close', staticmethod(lambda *_args: pytest.fail('No profile, no close.')))
    client, token = logged_in()

    response = client.post('/recruiter/listings/73/close', data={'csrf_token': token})

    assert response.status_code == 404


def test_students_cannot_close_listings(monkeypatch):
    monkeypatch.setattr(JobListing, 'close', staticmethod(lambda *_args: pytest.fail('Students cannot close listings.')))
    client, token = logged_in(role='Student')

    response = client.post('/recruiter/listings/73/close', data={'csrf_token': token})

    assert response.status_code == 302


def test_close_requires_csrf_token(monkeypatch, recruiter):
    monkeypatch.setattr(JobListing, 'close', staticmethod(lambda *_args: pytest.fail('CSRF must block the close.')))
    client, _token = logged_in()

    assert client.post('/recruiter/listings/73/close').status_code == 400


def test_listing_list_offers_close_only_for_open_listings(monkeypatch, recruiter):
    listings = [
        {'listing_id': 1, 'title': 'Open', 'status': 'Published', 'deadline': date.today(), 'location': 'Cairo'},
        {'listing_id': 2, 'title': 'Shut', 'status': 'Closed', 'deadline': date.today(), 'location': 'Cairo'},
    ]
    monkeypatch.setattr(JobListing, 'owned_all', staticmethod(lambda _rid: listings))
    client, _token = logged_in()

    page = client.get('/recruiter/listings').data.decode()

    assert '/recruiter/listings/1/close' in page
    assert '/recruiter/listings/2/close' not in page


def test_new_listing_saved_without_publish_stays_draft(monkeypatch, recruiter):
    from src.models.skill import Skill
    monkeypatch.setattr(Skill, 'all', staticmethod(lambda: []))
    saved = []
    monkeypatch.setattr(JobListing, 'save', staticmethod(lambda *args: saved.append(args) or 5))
    client, token = logged_in()

    response = client.post('/recruiter/listings/new', data={
        'csrf_token': token, 'title': 'Intern', 'description': 'Work', 'requirements': 'Python',
        'opportunity_type': 'Internship', 'location': 'Cairo', 'work_mode': 'Remote',
        'deadline': (date.today() + timedelta(days=10)).isoformat(),
    })

    assert response.status_code == 302
    assert saved[0][0] == RECRUITER_ID and saved[0][-1] == 'Draft'


# ---------------------------------------------------------------- FR-11

@pytest.mark.parametrize('url', [
    '/recruiter/applicants/8',
    '/recruiter/applications/17',
    '/recruiter/applications/17/interview',
])
def test_recruiter_without_company_profile_is_redirected_not_crashed(no_recruiter_profile, url):
    client, _token = logged_in()

    response = client.get(url)

    assert response.status_code == 302
    assert response.headers['Location'].endswith('/recruiter/profile')
    assert any('company profile' in message for message in flashes(client))


@pytest.mark.parametrize('url', [
    '/recruiter/applicants/8',
    '/recruiter/applications/17',
    '/recruiter/applications/17/interview',
])
def test_students_cannot_open_recruiter_applicant_pages(url):
    client, _token = logged_in(role='Student')

    response = client.get(url)

    assert response.status_code == 302
    assert '/recruiter' not in response.headers['Location']


def test_board_for_another_recruiters_listing_is_404(monkeypatch, recruiter):
    monkeypatch.setattr(JobListing, 'owned', staticmethod(lambda *_args: None))
    monkeypatch.setattr(Application, 'board', staticmethod(lambda *_args: pytest.fail('Must not load applicants.')))
    client, _token = logged_in()

    assert client.get('/recruiter/applicants/8').status_code == 404


@pytest.fixture
def board_calls(monkeypatch, recruiter):
    listing = {'listing_id': 8, 'title': 'Data Intern'}
    monkeypatch.setattr(JobListing, 'owned', staticmethod(lambda *_args: listing))
    monkeypatch.setattr(JobListing, 'get', staticmethod(lambda _lid: listing))
    calls = []
    monkeypatch.setattr(Application, 'board', staticmethod(lambda *args: calls.append(args) or []))
    return calls


def test_board_filters_by_a_valid_status_and_keeps_it_selected(board_calls):
    client, _token = logged_in()

    page = client.get('/recruiter/applicants/8?status=Shortlisted').data.decode()

    assert board_calls == [(8, RECRUITER_ID, 'Shortlisted')]
    assert '<option value="Shortlisted" selected>' in page
    for status in APPLICATION_STATUSES:
        assert f'<option value="{status}"' in page


@pytest.mark.parametrize('status', ['Hired', "Submitted' OR '1'='1", ''])
def test_board_ignores_unknown_status_filters(board_calls, status):
    client, _token = logged_in()

    response = client.get('/recruiter/applicants/8', query_string={'status': status})

    assert response.status_code == 200
    assert board_calls == [(8, RECRUITER_ID, None)]


def test_board_query_is_scoped_to_the_recruiter_and_binds_the_status(monkeypatch):
    calls = []
    monkeypatch.setattr(application_module, 'query', lambda sql, args, **_kw: calls.append((sql, args)) or [])

    Application.board(8, RECRUITER_ID, 'Rejected')

    sql, args = calls[0]
    assert 'j.recruiter_id=%s' in sql and 'a.status=%s' in sql
    assert args == (8, RECRUITER_ID, 'Rejected')


def test_owned_application_lookup_is_scoped_to_the_recruiter(monkeypatch):
    calls = []
    monkeypatch.setattr(application_module, 'query', lambda sql, args, **_kw: calls.append((sql, args)))

    Application.owned(17, RECRUITER_ID)

    assert 'j.recruiter_id=%s' in calls[0][0] and calls[0][1] == (17, RECRUITER_ID)


# ---------------------------------------------------------------- FR-17

def test_board_shows_four_groups_in_srs_order(board_calls):
    client, _token = logged_in()

    page = client.get('/recruiter/applicants/8').data.decode()

    positions = [page.index(f'<h2>{group}</h2>') for group in business_rules.REVIEW_GROUP_ORDER]
    assert positions == sorted(positions)


def test_moving_group_does_not_touch_status(monkeypatch):
    statements = []
    monkeypatch.setattr(application_module, 'query', lambda *_args, **_kw: {'application_id': 17})
    monkeypatch.setattr(application_module, 'execute', lambda sql, args: statements.append((sql, args)))

    Application.update_group(17, RECRUITER_ID, 'Final Candidates')

    sql, args = statements[0]
    assert 'review_group=%s' in sql and 'status' not in sql.replace('review_group', '')
    assert args == ('Final Candidates', 17, RECRUITER_ID)


def test_invalid_review_group_is_rejected_before_the_database(monkeypatch):
    monkeypatch.setattr(application_module, 'query', lambda *_a, **_k: pytest.fail('No DB for a bad group.'))

    with pytest.raises(ValueError, match='Invalid review group'):
        Application.update_group(17, RECRUITER_ID, 'Hired')


def test_moving_another_recruiters_applicant_is_refused(monkeypatch):
    monkeypatch.setattr(application_module, 'query', lambda *_a, **_k: None)
    monkeypatch.setattr(application_module, 'execute', lambda *_a: pytest.fail('Must not update.'))

    with pytest.raises(ValueError, match='not owned'):
        Application.update_group(17, RECRUITER_ID, 'Shortlisted')


# ---------------------------------------------------------------- FR-12

@pytest.mark.parametrize('current,new', [
    ('Submitted', 'Under Review'), ('Submitted', 'Shortlisted'),
    ('Under Review', 'Shortlisted'), ('Under Review', 'Rejected'),
    ('Shortlisted', 'Accepted'), ('Shortlisted', 'Rejected'),
    ('Interview Scheduled', 'Accepted'), ('Interview Scheduled', 'Rejected'),
])
def test_valid_status_change_is_saved_with_a_student_notification(monkeypatch, current, new):
    connection = use_connection(monkeypatch, FakeConnection((current, 4, 'Data Intern')))

    Application.update_status(17, RECRUITER_ID, new)

    sqls = [sql for sql, _params in connection.statements]
    assert 'FOR UPDATE' in sqls[0] and 'j.recruiter_id=%s' in sqls[0]
    assert connection.statements[1] == ('UPDATE applications SET status=%s WHERE application_id=%s', (new, 17))
    assert sqls[2].startswith('INSERT INTO notifications')
    assert connection.statements[2][1] == (f'Your application for Data Intern is now {new}.', 4)
    assert connection.committed


@pytest.mark.parametrize('current,new', [
    ('Submitted', 'Accepted'), ('Submitted', 'Rejected'), ('Under Review', 'Accepted'),
    ('Shortlisted', 'Under Review'), ('Accepted', 'Rejected'), ('Rejected', 'Accepted'),
    ('Withdrawn', 'Under Review'), ('Submitted', 'Withdrawn'), ('Submitted', 'Submitted'),
    ('Submitted', 'Hired'),
])
def test_invalid_or_terminal_transitions_are_rejected_and_rolled_back(monkeypatch, current, new):
    connection = use_connection(monkeypatch, FakeConnection((current, 4, 'Data Intern')))

    with pytest.raises(ValueError, match='Cannot change status'):
        Application.update_status(17, RECRUITER_ID, new)

    assert len(connection.statements) == 1
    assert connection.rolled_back and not connection.committed


def test_status_change_on_another_recruiters_application_is_refused(monkeypatch):
    connection = use_connection(monkeypatch, FakeConnection())

    with pytest.raises(ValueError, match='not owned'):
        Application.update_status(17, RECRUITER_ID, 'Under Review')

    assert connection.rolled_back and len(connection.statements) == 1


def test_review_page_shows_invalid_transition_as_a_message(monkeypatch, owned_application):
    def refuse(*_args):
        raise ValueError('Cannot change status from Shortlisted to Submitted.')
    monkeypatch.setattr(Application, 'update_status', staticmethod(refuse))
    client, token = logged_in()

    response = client.post('/recruiter/applications/17', data={
        'csrf_token': token, 'action': 'status', 'status': 'Submitted'})

    assert response.status_code == 302
    assert 'Cannot change status from Shortlisted to Submitted.' in flashes(client)


def test_review_rejects_unknown_actions(owned_application):
    client, token = logged_in()

    client.post('/recruiter/applications/17', data={'csrf_token': token, 'action': 'delete'})

    assert 'Invalid application update action.' in flashes(client)


@pytest.mark.parametrize('method', ['get', 'post'])
def test_review_of_another_recruiters_application_is_404(monkeypatch, recruiter, method):
    monkeypatch.setattr(Application, 'owned', staticmethod(lambda *_args: None))
    monkeypatch.setattr(Application, 'update_status', staticmethod(lambda *_a: pytest.fail('Must not update.')))
    client, token = logged_in()

    response = getattr(client, method)('/recruiter/applications/17', data={
        'csrf_token': token, 'action': 'status', 'status': 'Rejected'})

    assert response.status_code == 404


def test_terminal_application_offers_no_status_change(owned_application):
    owned_application['status'] = 'Accepted'
    client, _token = logged_in()

    page = client.get('/recruiter/applications/17').data.decode()

    assert 'No further recruiter status changes are allowed.' in page
    assert 'Schedule interview' not in page


# ---------------------------------------------------------------- FR-13

def future(days=3):
    return datetime.now().replace(second=0, microsecond=0) + timedelta(days=days)


@pytest.mark.parametrize('status', ['Submitted', 'Under Review', 'Accepted', 'Rejected', 'Withdrawn'])
def test_interview_form_is_only_for_shortlisted_applications(monkeypatch, owned_application, status):
    owned_application['status'] = status
    monkeypatch.setattr(Interview, 'save', staticmethod(lambda *_a: pytest.fail('Must not schedule.')))
    client, token = logged_in()

    for response in (client.get('/recruiter/applications/17/interview'),
                     client.post('/recruiter/applications/17/interview', data={'csrf_token': token})):
        assert response.status_code == 302
        assert response.headers['Location'].endswith('/recruiter/applications/17')
    assert 'Only shortlisted applications can have an interview scheduled.' in flashes(client)


def test_interview_for_another_recruiters_application_is_404(monkeypatch, recruiter):
    monkeypatch.setattr(Application, 'owned', staticmethod(lambda *_args: None))
    client, _token = logged_in()

    assert client.get('/recruiter/applications/17/interview').status_code == 404


@pytest.mark.parametrize('value', ['', 'tomorrow', '2026-13-40T25:00'])
def test_malformed_interview_time_gets_a_friendly_message(monkeypatch, owned_application, value):
    monkeypatch.setattr(Interview, 'save', staticmethod(lambda *_a: pytest.fail('Must not save.')))
    client, token = logged_in()

    response = client.post('/recruiter/applications/17/interview', data={
        'csrf_token': token, 'date_time': value, 'format': 'Online', 'location_or_link': 'https://meet.test/x'})

    assert response.status_code == 200
    assert b'Enter a valid interview date and time.' in response.data
    assert b'does not match format' not in response.data


@pytest.mark.parametrize('fmt,place', [('', 'Room 1'), ('Online', ''), ('x' * 31, 'Room 1'), ('Online', 'x' * 256)])
def test_interview_needs_format_and_location(monkeypatch, owned_application, fmt, place):
    monkeypatch.setattr(Interview, 'save', staticmethod(lambda *_a: pytest.fail('Must not save.')))
    client, token = logged_in()

    response = client.post('/recruiter/applications/17/interview', data={
        'csrf_token': token, 'date_time': future().strftime('%Y-%m-%dT%H:%M'),
        'format': fmt, 'location_or_link': place})

    assert b'Enter interview format and location or meeting link.' in response.data


def test_valid_interview_is_saved_and_returns_to_review(monkeypatch, owned_application):
    saved = []
    monkeypatch.setattr(Interview, 'save', staticmethod(lambda *args: saved.append(args)))
    when = future()
    client, token = logged_in()

    response = client.post('/recruiter/applications/17/interview', data={
        'csrf_token': token, 'date_time': when.strftime('%Y-%m-%dT%H:%M'),
        'format': ' Online ', 'location_or_link': ' https://meet.test/x '})

    assert response.status_code == 302
    assert saved == [(17, RECRUITER_ID, when, 'Online', 'https://meet.test/x')]


def test_scheduling_moves_shortlisted_to_interview_scheduled_and_notifies(monkeypatch):
    connection = use_connection(monkeypatch, FakeConnection(('Shortlisted', 4, 'Data Intern')))

    Interview.save(17, RECRUITER_ID, future(), 'Online', 'https://meet.test/x')

    sqls = [sql for sql, _params in connection.statements]
    assert 'j.recruiter_id=%s' in sqls[0] and 'FOR UPDATE' in sqls[0]
    assert sqls[1].startswith('INSERT INTO interviews')
    assert "SET status='Interview Scheduled'" in sqls[2]
    assert sqls[3].startswith('INSERT INTO notifications')
    assert connection.committed


def test_updating_an_interview_keeps_the_application_status(monkeypatch):
    connection = use_connection(monkeypatch, FakeConnection(('Interview Scheduled', 4, 'Data Intern')))

    Interview.save(17, RECRUITER_ID, future(), 'On-site', 'Room 2')

    sqls = [sql for sql, _params in connection.statements]
    assert not [sql for sql in sqls if sql.startswith('UPDATE applications')]
    assert 'ON DUPLICATE KEY UPDATE' in sqls[1]
    assert sqls[-1].startswith('INSERT INTO notifications')
    assert connection.committed


@pytest.mark.parametrize('status', ['Submitted', 'Under Review', 'Accepted', 'Rejected', 'Withdrawn'])
def test_interview_model_refuses_non_shortlisted_applications(monkeypatch, status):
    connection = use_connection(monkeypatch, FakeConnection((status, 4, 'Data Intern')))

    with pytest.raises(ValueError, match='Only shortlisted'):
        Interview.save(17, RECRUITER_ID, future(), 'Online', 'Link')

    assert connection.rolled_back and len(connection.statements) == 1


def test_interview_in_the_past_is_refused_before_the_database(monkeypatch):
    monkeypatch.setattr(Database, 'get_connection', staticmethod(lambda: pytest.fail('No DB for a past time.')))

    with pytest.raises(ValueError, match='future'):
        Interview.save(17, RECRUITER_ID, datetime.now() - timedelta(minutes=1), 'Online', 'Link')


def test_interview_model_refuses_another_recruiters_application(monkeypatch):
    connection = use_connection(monkeypatch, FakeConnection())

    with pytest.raises(ValueError, match='not owned'):
        Interview.save(17, RECRUITER_ID, future(), 'Online', 'Link')

    assert connection.rolled_back


@pytest.mark.parametrize('status,allowed', [(s, s in ('Shortlisted', 'Interview Scheduled')) for s in APPLICATION_STATUSES])
def test_can_schedule_interview_rule(status, allowed):
    assert business_rules.can_schedule_interview(status) is allowed


# ---------------------------------------------------------------- FR-14

def test_new_application_notifies_the_recruiter(monkeypatch):
    connection = use_connection(monkeypatch, FakeConnection((RECRUITER_ID,)))

    Application.submit(4, 8, 22)

    notify = [s for s in connection.statements if s[0].startswith('INSERT INTO notifications')]
    assert notify and notify[0][1] == ('New application received for listing #8.', RECRUITER_ID)
    assert connection.committed


def test_notifications_page_lists_only_the_current_users(monkeypatch):
    calls = []
    monkeypatch.setattr(Notification, 'all', staticmethod(lambda uid: calls.append(uid) or [
        {'notification_id': 1, 'message': 'Interview scheduled or updated for Data Intern.',
         'created_at': '2026-12-18 10:00', 'is_read': False}]))
    client, token = logged_in(role='Student', user_id=55)

    page = client.get('/notifications').data.decode()

    assert calls == [55]
    assert 'Interview scheduled or updated for Data Intern.' in page
    assert 'Mark as read' in page and token in page


def test_notifications_need_login():
    client = create_app(TestConfig).test_client()

    response = client.get('/notifications')

    assert response.status_code == 302 and '/login' in response.headers['Location']


def test_mark_read_is_scoped_to_the_user(monkeypatch):
    calls = []
    monkeypatch.setattr(notification_module, 'execute', lambda sql, args: calls.append((sql, args)))

    Notification.mark_read(9, 55)

    assert 'user_id=%s' in calls[0][0] and calls[0][1] == (9, 55)


def test_mark_read_route_uses_session_user_and_csrf(monkeypatch):
    calls = []
    monkeypatch.setattr(Notification, 'mark_read', staticmethod(lambda *args: calls.append(args)))
    client, token = logged_in(user_id=21)

    assert client.post('/notifications/9/read').status_code == 400
    assert client.post('/notifications/9/read', data={'csrf_token': token}).status_code == 302
    assert calls == [(9, 21)]


# ---------------------------------------------------------------- FR-19

def test_private_note_is_saved_for_the_owning_recruiter(monkeypatch, owned_application):
    added = []
    monkeypatch.setattr(EvaluationNote, 'add', staticmethod(lambda *args: added.append(args)))
    client, token = logged_in()

    client.post('/recruiter/applications/17', data={'csrf_token': token, 'action': 'note', 'note': '  Strong SQL.  '})

    assert added == [(17, RECRUITER_ID, 'Strong SQL.')]
    assert 'Application updated.' in flashes(client)


@pytest.mark.parametrize('action,field,value,message', [
    ('note', 'note', '   ', 'Note cannot be empty.'),
    ('note', 'note', 'x' * (MAX_RECRUITER_TEXT_LENGTH + 1), f'Note must be {MAX_RECRUITER_TEXT_LENGTH} characters or fewer.'),
    ('feedback', 'feedback', 'x' * (MAX_RECRUITER_TEXT_LENGTH + 1), f'Feedback must be {MAX_RECRUITER_TEXT_LENGTH} characters or fewer.'),
], ids=['empty-note', 'long-note', 'long-feedback'])
def test_bad_note_or_feedback_is_rejected_without_saving(monkeypatch, owned_application, action, field, value, message):
    monkeypatch.setattr(EvaluationNote, 'add', staticmethod(lambda *_a: pytest.fail('Must not save.')))
    monkeypatch.setattr(Application, 'feedback', staticmethod(lambda *_a: pytest.fail('Must not save.')))
    client, token = logged_in()

    response = client.post('/recruiter/applications/17', data={'csrf_token': token, 'action': action, field: value})

    assert response.status_code == 302
    assert message in flashes(client)


def test_feedback_can_be_saved_or_cleared(monkeypatch, owned_application):
    saved = []
    monkeypatch.setattr(Application, 'feedback', staticmethod(lambda *args: saved.append(args)))
    client, token = logged_in()

    for text in ('Great interview, thank you.', ''):
        client.post('/recruiter/applications/17', data={'csrf_token': token, 'action': 'feedback', 'feedback': text})

    assert saved == [(17, RECRUITER_ID, 'Great interview, thank you.'), (17, RECRUITER_ID, '')]


def test_review_page_limits_note_and_feedback_length(owned_application):
    client, _token = logged_in()

    page = client.get('/recruiter/applications/17').data.decode()

    assert page.count(f'maxlength="{MAX_RECRUITER_TEXT_LENGTH}"') == 2


def test_notes_are_read_only_for_the_owning_recruiter(monkeypatch):
    from src.repositories import evaluation_note_repository as note_module
    calls = []
    monkeypatch.setattr(note_module, 'query', lambda sql, args, **_kw: calls.append((sql, args)) or [])
    monkeypatch.setattr(note_module, 'execute', lambda sql, args: calls.append((sql, args)) or (1, 1))

    EvaluationNote.for_application(17, RECRUITER_ID)
    EvaluationNote.add(17, RECRUITER_ID, 'Note')

    assert 'recruiter_id=%s' in calls[0][0] and calls[0][1] == (17, RECRUITER_ID)
    assert 'j.recruiter_id=%s' in calls[1][0] and calls[1][1][-2:] == (17, RECRUITER_ID)


def test_feedback_update_is_scoped_to_the_recruiter(monkeypatch):
    statements = []
    monkeypatch.setattr(application_module, 'query', lambda *_a, **_k: {'application_id': 17})
    monkeypatch.setattr(application_module, 'execute', lambda sql, args: statements.append((sql, args)))

    Application.feedback(17, RECRUITER_ID, 'Thanks')

    assert 'j.recruiter_id=%s' in statements[0][0]
    assert statements[0][1] == ('Thanks', 17, RECRUITER_ID)


def test_feedback_on_another_recruiters_application_is_refused(monkeypatch):
    monkeypatch.setattr(application_module, 'query', lambda *_a, **_k: None)
    monkeypatch.setattr(application_module, 'execute', lambda *_a: pytest.fail('Must not update.'))

    with pytest.raises(ValueError, match='not owned'):
        Application.feedback(17, RECRUITER_ID, 'Thanks')
