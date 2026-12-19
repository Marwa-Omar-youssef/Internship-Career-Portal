"""Phase 5 completion: FR-11 applicant profile on the review page and the FR-16
skill-gap route, tested through Flask's test client with the models replaced."""
import pytest

from src.app import create_app
from src.models.application import Application
from src.models.evaluation_note import EvaluationNote
from src.models.interview import Interview
from src.models.job_listing import JobListing
from src.models.recruiter import Recruiter
from src.models.student import Student


class TestConfig:
    TESTING = True
    SECRET_KEY = 'phase5-completion-test-secret'


def client_as(role):
    client = create_app(TestConfig).test_client()
    client.get('/login')
    with client.session_transaction() as session:
        session.update(user_id=21, role=role, name='Test User')
    return client


# ---------------------------------------------------------------- FR-11

APPLICATION = {
    'application_id': 17, 'listing_id': 8, 'student_id': 4, 'status': 'Submitted',
    'student_name': 'Amira', 'student_email': 'amira@example.test',
    'university': 'Zewail City', 'major': 'CSAI', 'graduation_year': 2027,
    'career_interests': 'Data engineering', 'title': 'Data Intern', 'resume_id': 22,
    'file_name': 'cv.pdf', 'review_group': 'New Applicants', 'student_feedback': None,
}


@pytest.fixture
def review_page(monkeypatch):
    asked = []
    monkeypatch.setattr(Recruiter, 'by_user', staticmethod(lambda _uid: {'recruiter_id': 31}))
    monkeypatch.setattr(Application, 'owned', staticmethod(lambda *_a: dict(APPLICATION)))
    monkeypatch.setattr(EvaluationNote, 'for_application', staticmethod(lambda *_a: []))
    monkeypatch.setattr(Interview, 'by_application', staticmethod(lambda *_a: None))

    def skills(student_id):
        asked.append(student_id)
        return [{'skill_id': 1, 'skill_name': 'Python'}, {'skill_id': 2, 'skill_name': 'SQL'}]

    monkeypatch.setattr(Student, 'skills', staticmethod(skills))
    return asked


def test_review_page_shows_the_applicants_full_profile(review_page):
    page = client_as('Recruiter').get('/recruiter/applications/17').data.decode()
    for text in ('Amira', 'amira@example.test', 'Zewail City', 'CSAI', 'Graduation 2027',
                 'Data engineering', 'Python', 'SQL', 'cv.pdf'):
        assert text in page
    assert review_page == [4]          # skills of this application's student only


def test_review_page_says_when_no_skills_are_recorded(review_page, monkeypatch):
    monkeypatch.setattr(Student, 'skills', staticmethod(lambda _sid: []))
    page = client_as('Recruiter').get('/recruiter/applications/17').data.decode()
    assert 'none recorded' in page


# ---------------------------------------------------------------- FR-16

PYTHON, SQL, DOCKER = ({'skill_id': i, 'skill_name': n} for i, n in ((1, 'Python'), (2, 'SQL'), (3, 'Docker')))


@pytest.fixture
def skill_gap(monkeypatch):
    state = {'listing': {'listing_id': 8, 'title': 'Data Intern', 'status': 'Published'},
             'required': [PYTHON, SQL, DOCKER], 'owned': [PYTHON, SQL]}
    monkeypatch.setattr(JobListing, 'get', staticmethod(lambda _lid: state['listing']))
    monkeypatch.setattr(JobListing, 'skills', staticmethod(lambda _lid: state['required']))
    monkeypatch.setattr(Student, 'by_user', staticmethod(lambda _uid: {'student_id': 4}))
    monkeypatch.setattr(Student, 'skills', staticmethod(lambda _sid: state['owned']))
    return state


def page(path='/opportunities/8/skill-gap'):
    response = client_as('Student').get(path)
    return response.status_code, response.data.decode()


def test_skill_gap_lists_matching_and_missing_skills_with_percentage(skill_gap):
    status, html = page()
    assert status == 200
    assert '67% skill match' in html                 # 2 of 3 required skills
    matching, missing = html.split('Skills to develop')
    assert 'Python' in matching and 'SQL' in matching
    assert 'Docker' in missing and 'Python' not in missing


def test_skill_gap_without_required_skills_shows_a_message_and_no_percentage(skill_gap):
    skill_gap['required'] = []
    status, html = page()
    assert status == 200
    assert 'no required skill tags' in html
    assert 'skill match' not in html


def test_student_without_skills_sees_all_missing_and_is_prompted(skill_gap):
    skill_gap['owned'] = []
    status, html = page()
    assert '0% skill match' in html
    assert 'Add skills to your profile' in html
    assert html.count('class="tag"') == 3            # all three required skills listed as missing


def test_full_match_reports_nothing_to_develop(skill_gap):
    skill_gap['owned'] = [PYTHON, SQL, DOCKER]
    _status, html = page()
    assert '100% skill match' in html
    assert 'You have all listed required skills.' in html


@pytest.mark.parametrize('listing', [None, {'listing_id': 8, 'title': 'x', 'status': 'Draft'},
                                     {'listing_id': 8, 'title': 'x', 'status': 'Closed'}])
def test_skill_gap_is_404_for_missing_or_unpublished_listings(skill_gap, listing):
    skill_gap['listing'] = listing
    assert page()[0] == 404


def test_recruiters_cannot_open_the_skill_gap_page(skill_gap):
    response = client_as('Recruiter').get('/opportunities/8/skill-gap')
    assert response.status_code == 302
    assert response.headers['Location'].endswith('/recruiter')
