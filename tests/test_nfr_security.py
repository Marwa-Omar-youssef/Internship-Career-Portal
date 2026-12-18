"""NFR-02 (Security) tests: HTTPS awareness, browser hardening headers,
session cookies, password hashing, route authorization and CSRF coverage.

Route-matrix tests are generated from the application's URL map, so new routes
added to existing blueprints are covered automatically.
"""
import secrets

import pytest
from flask import request

from src.app import create_app
from src.config import Config, _env_flag, _env_non_negative_int
from src.core.security import hash_password


class TestConfig(Config):
    TESTING = True
    SECRET_KEY = 'nfr-security-test-secret'
    TRUST_PROXY = False
    SESSION_COOKIE_SECURE = False
    HSTS_MAX_AGE = 31536000


class ProxiedConfig(TestConfig):
    TRUST_PROXY = True


def make_app(config=TestConfig):
    return create_app(config)


def client_for(app=None, role=None, user_id=12, **client_kwargs):
    client = (app or make_app()).test_client(**client_kwargs)
    client.get('/login')  # the real login page issues the session CSRF token
    with client.session_transaction() as session:
        # Apps whose views are replaced by markers never render that page.
        session.setdefault('_csrf_token', secrets.token_urlsafe(32))
        if role:
            session.update(user_id=user_id, role=role, name='Test User')
    return client


def csrf(client):
    with client.session_transaction() as session:
        return session['_csrf_token']


def add_probe_route(app):
    """A logged-in-only route that reports how the app sees the incoming request."""
    @app.route('/_test/request-info')
    def request_info():
        return {'scheme': request.scheme, 'host': request.host,
                'remote_addr': request.remote_addr, 'secure': request.is_secure}
    return app


# ===================== WP4: HTTPS awareness and headers =====================
SECURITY_HEADERS = {
    'X-Content-Type-Options': 'nosniff',
    'X-Frame-Options': 'DENY',
    'Referrer-Policy': 'same-origin',
}


def assert_hardening_headers(response):
    for name, value in SECURITY_HEADERS.items():
        assert response.headers.get(name) == value, name


def test_https_settings_are_off_unless_explicitly_enabled(monkeypatch):
    for name in ('TRUST_PROXY', 'SESSION_COOKIE_SECURE'):
        monkeypatch.delenv(name, raising=False)
        assert _env_flag(name) is False
    monkeypatch.setenv('TRUST_PROXY', ' TRUE ')
    assert _env_flag('TRUST_PROXY') is True
    monkeypatch.setenv('TRUST_PROXY', 'yes')
    assert _env_flag('TRUST_PROXY') is False


def test_hsts_max_age_setting_is_validated(monkeypatch):
    monkeypatch.delenv('HSTS_MAX_AGE', raising=False)
    assert _env_non_negative_int('HSTS_MAX_AGE', 31536000) == 31536000
    monkeypatch.setenv('HSTS_MAX_AGE', '0')
    assert _env_non_negative_int('HSTS_MAX_AGE', 31536000) == 0
    for invalid in ('-1', 'one year', ''):
        monkeypatch.setenv('HSTS_MAX_AGE', invalid)
        with pytest.raises(RuntimeError, match='HSTS_MAX_AGE'):
            _env_non_negative_int('HSTS_MAX_AGE', 31536000)


def test_trusted_proxy_headers_make_the_request_https():
    client = client_for(add_probe_route(make_app(ProxiedConfig)), role='Student')

    response = client.get('/_test/request-info', headers={
        'X-Forwarded-Proto': 'https',
        'X-Forwarded-Host': 'portal.example.edu',
        'X-Forwarded-For': '203.0.113.7',
    })

    assert response.status_code == 200
    assert response.json == {'scheme': 'https', 'host': 'portal.example.edu',
                             'remote_addr': '203.0.113.7', 'secure': True}
    assert response.headers['Strict-Transport-Security'] == 'max-age=31536000'


def test_forwarded_headers_are_ignored_without_a_trusted_proxy():
    client = client_for(add_probe_route(make_app()), role='Student')

    response = client.get('/_test/request-info', headers={
        'X-Forwarded-Proto': 'https',
        'X-Forwarded-Host': 'attacker.example',
        'X-Forwarded-For': '203.0.113.7',
    })

    assert response.json['scheme'] == 'http'
    assert response.json['host'] == 'localhost'
    assert response.json['remote_addr'] != '203.0.113.7'
    assert response.json['secure'] is False
    assert 'Strict-Transport-Security' not in response.headers


def test_hsts_is_sent_on_direct_https_but_never_on_plain_http():
    https_response = make_app().test_client().get('/login', base_url='https://localhost')
    http_response = make_app().test_client().get('/login')

    assert https_response.headers['Strict-Transport-Security'] == 'max-age=31536000'
    assert 'Strict-Transport-Security' not in http_response.headers


def test_hsts_can_be_disabled():
    class NoHstsConfig(TestConfig):
        HSTS_MAX_AGE = 0

    response = make_app(NoHstsConfig).test_client().get('/login', base_url='https://localhost')

    assert 'Strict-Transport-Security' not in response.headers
    assert_hardening_headers(response)


def test_hardening_headers_are_on_every_kind_of_response():
    client = client_for()
    responses = {
        'page': client.get('/login'),
        'redirect': client.get('/student'),
        'not found': client.get('/no-such-page'),
        'csrf rejection': client.post('/login', data={'email': 'a@b.co', 'password': 'x'}),
        'static file': client.get('/static/css/styles.css'),
    }

    assert [r.status_code for r in responses.values()] == [200, 302, 302, 400, 200]
    for response in responses.values():
        assert_hardening_headers(response)
        response.close()


@pytest.mark.parametrize('secure_cookie', [False, True])
def test_session_cookie_flags(secure_cookie):
    class CookieConfig(TestConfig):
        SESSION_COOKIE_SECURE = secure_cookie

    response = make_app(CookieConfig).test_client().get('/login')
    cookie = response.headers['Set-Cookie']

    assert 'HttpOnly' in cookie
    assert 'SameSite=Lax' in cookie
    assert ('Secure' in cookie.split('; ')) is secure_cookie


# ===================== WP5: route authorization (RBAC) =====================
# Every endpoint must appear in exactly one group. A new route makes
# test_every_route_has_an_access_rule fail until its access rule is decided here.
PUBLIC = {'static', 'auth.login', 'auth.register'}
ANY_LOGGED_IN = {'home', 'auth.logout', 'notification.index', 'notification.mark_read',
                 'notification.mark_all_read',  # FR-22 (SRS v2.0)
                 'profile.download_resume'}
STUDENT_ONLY = {'student.dashboard', 'profile.student_profile', 'opportunity.index',
                'opportunity.details', 'opportunity.favorites', 'opportunity.toggle_favorite',
                'application.apply', 'application.mine', 'application.withdraw',
                'application.upload_resume',
                'skill_gap.analyze'}
RECRUITER_ONLY = {'recruiter.dashboard', 'profile.recruiter_profile', 'listing.listings',
                  'listing.form', 'listing.close', 'applicant.board', 'applicant.review',
                  'interview.form',
                  'listing.duplicate', 'applicant.export_csv'}  # FR-24, FR-25 (SRS v2.0)
HOME_FOR = {'Student': '/student', 'Recruiter': '/recruiter'}


def guarded_app(monkeypatch):
    """The real app and guards, with every view replaced by a marker so the
    tests see only whether a request got past the before_request checks."""
    from src.models.student import Student

    monkeypatch.setattr(Student, 'by_user', staticmethod(lambda _uid: {'student_id': 31}))
    app = make_app()
    for endpoint in list(app.view_functions):
        if endpoint != 'static':
            app.view_functions[endpoint] = lambda endpoint=endpoint, **_kw: f'reached {endpoint}'
    return app


def route_cases(*, methods=('GET', 'POST')):
    """(endpoint, method, url) for each route, using id 1 for URL parameters."""
    app = make_app()
    adapter = app.url_map.bind('localhost')
    cases = []
    for rule in sorted(app.url_map.iter_rules(), key=lambda r: (r.rule, r.endpoint)):
        if rule.endpoint == 'static':
            continue
        url = adapter.build(rule.endpoint, {name: 1 for name in rule.arguments})
        for method in methods:
            if method in rule.methods:
                cases.append(pytest.param(rule.endpoint, method, url, id=f'{method} {rule.rule}'))
    return cases


def request_as(client, method, url, token=True):
    data = {'csrf_token': csrf(client)} if token and method == 'POST' else None
    return client.open(url, method=method, data=data)


def reached(response, endpoint):
    return response.status_code == 200 and response.get_data(as_text=True) == f'reached {endpoint}'


def test_every_route_has_an_access_rule():
    groups = [PUBLIC, ANY_LOGGED_IN, STUDENT_ONLY, RECRUITER_ONLY]
    endpoints = {rule.endpoint for rule in make_app().url_map.iter_rules()}

    assert sum(len(group) for group in groups) == len(set().union(*groups)), 'endpoint listed twice'
    unclassified = endpoints - set().union(*groups)
    assert not unclassified, f'Decide who may use these routes and add them above: {sorted(unclassified)}'
    assert not set().union(*groups) - endpoints, 'a listed endpoint no longer exists'


@pytest.mark.parametrize('endpoint,method,url', route_cases())
def test_route_access_matrix(monkeypatch, endpoint, method, url):
    app = guarded_app(monkeypatch)

    anonymous = request_as(client_for(app), method, url)
    if endpoint in PUBLIC:
        assert reached(anonymous, endpoint)
    else:
        assert anonymous.status_code == 302
        assert anonymous.headers['Location'].endswith('/login')

    for role in ('Student', 'Recruiter'):
        response = request_as(client_for(app, role=role), method, url)
        allowed = (endpoint in PUBLIC or endpoint in ANY_LOGGED_IN
                   or endpoint in (STUDENT_ONLY if role == 'Student' else RECRUITER_ONLY))
        if allowed:
            assert reached(response, endpoint), role
        else:
            assert response.status_code == 302, role
            assert response.headers['Location'].endswith(HOME_FOR[role]), role


def test_forged_session_cookie_is_not_accepted(monkeypatch):
    class AttackerConfig(TestConfig):
        SECRET_KEY = 'a-key-the-attacker-chose-themselves'

    forger = make_app(AttackerConfig).test_client()
    with forger.session_transaction() as session:
        session.update(user_id=1, role='Recruiter', name='Admin')
    forged = forger.get_cookie('session').value

    victim = make_app().test_client()
    victim.set_cookie('session', forged)
    response = victim.get('/recruiter')

    assert response.status_code == 302
    assert response.headers['Location'].endswith('/login')


# ===================== WP5: CSRF on every state-changing route =====================
@pytest.mark.parametrize('endpoint,method,url', route_cases(methods=('POST',)))
@pytest.mark.parametrize('token', [None, 'wrong-token'])
def test_every_post_route_rejects_a_missing_or_wrong_csrf_token(monkeypatch, endpoint, method, url, token):
    app = guarded_app(monkeypatch)
    role = 'Recruiter' if endpoint in RECRUITER_ONLY else 'Student'
    client = client_for(app, role=role)

    response = client.post(url, data={'csrf_token': token} if token else {})

    assert response.status_code == 400
    assert 'reached' not in response.get_data(as_text=True)


@pytest.mark.parametrize('endpoint,method,url', route_cases(methods=('POST',)))
def test_csrf_token_is_also_accepted_from_the_request_header(monkeypatch, endpoint, method, url):
    app = guarded_app(monkeypatch)
    role = 'Recruiter' if endpoint in RECRUITER_ONLY else 'Student'
    client = client_for(app, role=role)

    response = client.post(url, headers={'X-CSRF-Token': csrf(client)})

    assert reached(response, endpoint)


def test_csrf_token_is_bound_to_the_session():
    first, second = client_for(), client_for()

    response = second.post('/login', data={'email': 'sarah@example.com', 'password': 'Pass1234',
                                           'csrf_token': csrf(first)})

    assert csrf(first) != csrf(second)
    assert response.status_code == 400


# ===================== WP5: credentials =====================
def test_passwords_are_hashed_with_salted_scrypt():
    stored = hash_password('Pass1234')
    method, salt, digest = stored.split('$')

    assert method.startswith('scrypt:')
    assert len(salt) >= 16
    assert 'Pass1234' not in stored and len(digest) >= 64


def test_sql_injection_in_login_form_does_not_log_in(monkeypatch):
    from src.core.db_singleton import Database

    statements = []

    class NoRowCursor:
        def execute(self, sql, params=()):
            statements.append((sql, params))

        def fetchone(self):
            return None

        def close(self):
            pass

    class FakeConnection:
        def cursor(self, **_kwargs):
            return NoRowCursor()

        def close(self):
            pass

    monkeypatch.setattr(Database, 'get_connection', staticmethod(lambda: FakeConnection()))
    client = client_for()
    payload = "' OR '1'='1' -- "

    response = client.post('/login', data={'email': f'x@example.com{payload}',
                                           'password': payload, 'csrf_token': csrf(client)})

    assert response.status_code == 200
    with client.session_transaction() as session:
        assert 'user_id' not in session
    assert statements, 'the login form should look the account up'
    injected = payload.strip().lower()  # the login form lower-cases emails
    for sql, params in statements:
        assert injected not in sql.lower()
        assert any(injected in str(value).lower() for value in params)
