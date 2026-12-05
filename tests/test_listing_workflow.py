from datetime import date, timedelta

import pytest

from src.app import create_app
from src.models.job_listing import JobListing
from src.models.recruiter import Recruiter
from src.models.skill import Skill


class TestConfig:
    TESTING = True
    SECRET_KEY = 'test-secret'


def recruiter_client():
    client = create_app(TestConfig).test_client()
    client.get('/login')
    with client.session_transaction() as session:
        session.update(user_id=21, role='Recruiter', name='Test Recruiter')
        token = session['_csrf_token']
    return client, token


def valid_listing(**overrides):
    values = {
        'title': 'Software Engineering Intern',
        'description': 'Build software with our team.',
        'requirements': 'Python experience required.',
        'opportunity_type': 'Internship',
        'location': 'Cairo',
        'work_mode': 'Hybrid',
        'duration': '3 months',
        'deadline': (date.today() + timedelta(days=30)).isoformat(),
        'skill_ids': ['2'],
    }
    values.update(overrides)
    return values


@pytest.fixture(autouse=True)
def recruiter_and_skills(monkeypatch):
    monkeypatch.setattr(Recruiter, 'by_user', staticmethod(lambda _user_id: {'recruiter_id': 31}))
    monkeypatch.setattr(Skill, 'all', staticmethod(lambda: [{'skill_id': 2, 'skill_name': 'Python'}]))


def test_listing_form_contains_csrf_token():
    client, token = recruiter_client()
    response = client.get('/recruiter/listings/new')

    assert response.status_code == 200
    assert f'name="csrf_token" value="{token}"'.encode() in response.data


def test_create_and_publish_listing_submits_validated_data(monkeypatch):
    saved = []
    monkeypatch.setattr(JobListing, 'save', staticmethod(lambda *args: saved.append(args) or 73))
    client, token = recruiter_client()

    response = client.post('/recruiter/listings/new', data={
        **valid_listing(), 'action': 'publish', 'csrf_token': token,
    })

    assert response.status_code == 302
    assert response.headers['Location'].endswith('/recruiter/listings')
    assert len(saved) == 1
    recruiter_id, data, skill_ids, listing_id, status = saved[0]
    assert recruiter_id == 31
    assert data[:7] == (
        'Software Engineering Intern', 'Build software with our team.',
        'Python experience required.', 'Internship', 'Cairo', 'Hybrid', '3 months',
    )
    assert data[7] == date.fromisoformat(valid_listing()['deadline'])
    assert skill_ids == [2]
    assert listing_id is None
    assert status == 'Published'


@pytest.mark.parametrize('overrides', [
    {'deadline': (date.today() - timedelta(days=1)).isoformat()},
    {'duration': 'D' * 51},
    {'skill_ids': ['999']},
])
def test_invalid_listing_data_is_rejected_before_database_write(monkeypatch, overrides):
    monkeypatch.setattr(JobListing, 'save', staticmethod(
        lambda *_args: pytest.fail('Invalid listing data must not be persisted.')
    ))
    client, token = recruiter_client()

    response = client.post('/recruiter/listings/new', data={
        **valid_listing(**overrides), 'action': 'publish', 'csrf_token': token,
    })

    assert response.status_code == 200
    assert b'class="notice error"' in response.data


def test_listing_post_without_csrf_token_is_rejected():
    client, _token = recruiter_client()
    response = client.post('/recruiter/listings/new', data=valid_listing())

    assert response.status_code == 400


def test_editing_and_publishing_listing_requires_recruiter_ownership(monkeypatch):
    monkeypatch.setattr(JobListing, 'owned', staticmethod(lambda *_args: None))
    monkeypatch.setattr(JobListing, 'save', staticmethod(
        lambda *_args: pytest.fail('A recruiter must not change another recruiter listing.')
    ))
    client, token = recruiter_client()

    response = client.post('/recruiter/listings/73/edit', data={
        **valid_listing(), 'action': 'publish', 'csrf_token': token,
    })

    assert response.status_code == 404


def test_close_form_contains_csrf_token_and_close_action_is_owned(monkeypatch):
    listing = {'listing_id': 73, 'title': 'Intern', 'status': 'Published', 'deadline': date.today()}
    monkeypatch.setattr(JobListing, 'owned_all', staticmethod(lambda _rid: [listing]))
    monkeypatch.setattr(JobListing, 'owned', staticmethod(lambda *_args: listing))
    statements = []
    monkeypatch.setattr('src.core.db_singleton.execute', lambda *args: statements.append(args))
    client, token = recruiter_client()

    page = client.get('/recruiter/listings')
    response = client.post('/recruiter/listings/73/close', data={'csrf_token': token})

    assert page.status_code == 200
    assert f'name="csrf_token" value="{token}"'.encode() in page.data
    assert response.status_code == 302
    assert statements == [("UPDATE job_listings SET status='Closed' WHERE listing_id=%s", (73,))]


def test_close_action_cannot_change_another_recruiter_listing(monkeypatch):
    monkeypatch.setattr(JobListing, 'owned', staticmethod(lambda *_args: None))
    monkeypatch.setattr('src.core.db_singleton.execute', lambda *_args: pytest.fail('Must not update an unowned listing.'))
    client, token = recruiter_client()

    response = client.post('/recruiter/listings/73/close', data={'csrf_token': token})

    assert response.status_code == 404
