import pytest

from src.app import create_app
from src.core.db_singleton import Database
from src.models.application import Application
from src.models.evaluation_note import EvaluationNote
from src.models.interview import Interview
from src.models.recruiter import Recruiter


class TestConfig:
    TESTING = True
    SECRET_KEY = 'test-secret'


def test_recruiter_status_update_cannot_skip_interview_workflow(monkeypatch):
    monkeypatch.setattr(Database, 'get_connection', staticmethod(
        lambda: pytest.fail('The interview transition must be handled by FR-13.')
    ))

    with pytest.raises(ValueError, match='Schedule an interview'):
        Application.update_status(17, 31, 'Interview Scheduled')


def test_review_page_does_not_offer_interview_as_a_direct_status(monkeypatch):
    monkeypatch.setattr(Recruiter, 'by_user', staticmethod(lambda _uid: {'recruiter_id': 31}))
    monkeypatch.setattr(Application, 'owned', staticmethod(lambda *_args: {
        'application_id': 17, 'listing_id': 8, 'status': 'Shortlisted',
        'student_name': 'Student', 'title': 'Internship', 'resume_id': 22,
    }))
    monkeypatch.setattr(EvaluationNote, 'for_application', staticmethod(lambda *_args: []))
    monkeypatch.setattr(Interview, 'by_application', staticmethod(lambda *_args: None))
    client = create_app(TestConfig).test_client()
    client.get('/login')
    with client.session_transaction() as session:
        session.update(user_id=21, role='Recruiter', name='Recruiter')

    response = client.get('/recruiter/applications/17')

    assert response.status_code == 200
    assert b'<option value="Accepted">Accepted</option>' in response.data
    assert b'<option value="Rejected">Rejected</option>' in response.data
    assert b'<option value="Interview Scheduled">' not in response.data
    assert b'Schedule interview' in response.data
