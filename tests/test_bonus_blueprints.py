"""Bonus 1A: domain-based Flask Blueprints."""
from pathlib import Path

from src.app import create_app
from src.controllers import BLUEPRINT_DOMAINS, blueprint_names

CONTROLLERS = Path(__file__).resolve().parents[1] / 'src' / 'controllers'


def app_and_client(role=None):
    app = create_app('testing')
    client = app.test_client()
    if role:
        with client.session_transaction() as session:
            session.update(user_id=1, role=role, name='T', csrf_token='t')
    return app, client


def test_every_controller_module_is_one_blueprint_in_exactly_one_domain():
    modules = {p.stem.removesuffix('_controller') for p in CONTROLLERS.glob('*_controller.py')}
    names = [bp.name for group in BLUEPRINT_DOMAINS.values() for bp in group]
    assert len(names) == len(set(names)) == len(modules) == 11


def test_domains_split_the_application_by_user_role():
    assert blueprint_names('auth') == {'auth'}
    assert blueprint_names('student') == {'student', 'opportunity', 'application', 'skill_gap'}
    assert blueprint_names('recruiter') == {'recruiter', 'listing', 'applicant', 'interview'}
    assert blueprint_names('shared') == {'profile', 'notification'}


def test_each_route_belongs_to_its_blueprint():
    app, _client = app_and_client()
    endpoints = {rule.endpoint for rule in app.url_map.iter_rules() if rule.endpoint != 'static'}
    owners = {endpoint.split('.')[0] for endpoint in endpoints if '.' in endpoint}
    assert owners == {bp.name for group in BLUEPRINT_DOMAINS.values() for bp in group}
    assert endpoints - {e for e in endpoints if '.' in e} == {'home'}


def test_recruiter_domain_pages_turn_students_away():
    _app, client = app_and_client('Student')
    response = client.get('/recruiter/listings')
    assert response.status_code == 302
    assert response.headers['Location'].endswith('/student')


def test_student_domain_pages_turn_recruiters_away():
    _app, client = app_and_client('Recruiter')
    response = client.get('/opportunities')
    assert response.status_code == 302
    assert response.headers['Location'].endswith('/recruiter')
