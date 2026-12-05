from src.app import create_app
from src.models.user import User


class TestConfig:
    TESTING = True
    SECRET_KEY = 'test-secret'
    UPLOAD_FOLDER = '/tmp/icp-test-uploads'


def make_client():
    return create_app(TestConfig).test_client()


def get_csrf_token(client, path='/login'):
    response = client.get(path)
    assert b'name="csrf_token"' in response.data
    with client.session_transaction() as session:
        return session['_csrf_token']


def test_registration_creates_student_or_recruiter(monkeypatch):
    created = []

    def register(name, email, password, role, company_name=''):
        created.append((name, email, password, role, company_name))
        return 7, []

    monkeypatch.setattr(User, 'register', staticmethod(register))
    client = make_client()
    token = get_csrf_token(client, '/register')
    for role in ('Student', 'Recruiter'):
        response = client.post('/register', data={
            'name': 'Sarah', 'email': 'sarah@example.com',
            'password': 'Pass1234', 'role': role, 'company_name': 'Acme',
            'csrf_token': token,
        })
        assert response.status_code == 302
        assert response.headers['Location'].endswith('/login')
    assert [entry[3] for entry in created] == ['Student', 'Recruiter']


def test_registration_shows_validation_errors(monkeypatch):
    monkeypatch.setattr(
        User, 'register', staticmethod(lambda *args: (None, ['Invalid email.']))
    )
    client = make_client()
    token = get_csrf_token(client, '/register')
    response = client.post('/register', data={
        'name': '', 'email': 'bad', 'password': 'x', 'role': 'Student',
        'csrf_token': token,
    })
    assert response.status_code == 200
    assert b'Invalid email.' in response.data


def test_login_redirects_to_dashboard_for_each_role(monkeypatch):
    client = make_client()
    for role, path in (('Student', '/student'), ('Recruiter', '/recruiter')):
        token = get_csrf_token(client)
        monkeypatch.setattr(User, 'authenticate', staticmethod(lambda email, password, role=role: {
            'user_id': 12, 'role': role, 'name': 'Sarah',
        }))
        response = client.post('/login', data={
            'email': 'sarah@example.com', 'password': 'Pass1234', 'csrf_token': token,
        })
        assert response.status_code == 302
        assert response.headers['Location'].endswith(path)
        with client.session_transaction() as session:
            assert session['user_id'] == 12
            assert session['role'] == role


def test_failed_login_does_not_create_session(monkeypatch):
    monkeypatch.setattr(User, 'authenticate', staticmethod(lambda *_args: None))
    client = make_client()
    token = get_csrf_token(client)
    response = client.post('/login', data={
        'email': 'unknown@example.com', 'password': 'bad', 'csrf_token': token,
    })
    assert response.status_code == 200
    assert b'Email or password is incorrect.' in response.data
    with client.session_transaction() as session:
        assert 'user_id' not in session


def test_logout_clears_authenticated_session():
    client = make_client()
    token = get_csrf_token(client)
    with client.session_transaction() as session:
        session.update(user_id=12, role='Student', name='Sarah')
    response = client.post('/logout', data={'csrf_token': token})
    assert response.status_code == 302
    assert response.headers['Location'].endswith('/login')
    with client.session_transaction() as session:
        assert 'user_id' not in session
        assert 'role' not in session


def test_unauthenticated_user_is_redirected_to_login():
    response = make_client().get('/student')
    assert response.status_code == 302
    assert response.headers['Location'].endswith('/login')


def test_role_based_access_blocks_other_role_pages():
    client = make_client()
    with client.session_transaction() as session:
        session.update(user_id=12, role='Student', name='Sarah')
    response = client.get('/recruiter')
    assert response.status_code == 302
    assert response.headers['Location'].endswith('/student')

    with client.session_transaction() as session:
        session['role'] = 'Recruiter'
    response = client.get('/student')
    assert response.status_code == 302
    assert response.headers['Location'].endswith('/recruiter')


def test_student_only_application_routes_reject_recruiter():
    client = make_client()
    with client.session_transaction() as session:
        session.update(user_id=12, role='Recruiter', name='Sarah')
    response = client.get('/my-applications')
    assert response.status_code == 302
    assert response.headers['Location'].endswith('/recruiter')


def test_missing_or_invalid_csrf_tokens_are_rejected(monkeypatch):
    monkeypatch.setattr(User, 'authenticate', staticmethod(lambda *_args: None))
    client = make_client()
    get_csrf_token(client)

    missing = client.post('/login', data={'email': 'sarah@example.com', 'password': 'Pass1234'})
    invalid = client.post('/login', data={
        'email': 'sarah@example.com', 'password': 'Pass1234', 'csrf_token': 'wrong-token',
    })
    assert missing.status_code == 400
    assert invalid.status_code == 400


def test_profile_template_includes_csrf_token(monkeypatch):
    from src.models.skill import Skill
    from src.models.student import Student

    student = {'student_id': 31, 'university': None, 'major': None,
               'graduation_year': None, 'career_interests': None}
    monkeypatch.setattr(User, 'get_by_id', staticmethod(lambda user_id: {
        'user_id': user_id, 'name': 'Sarah', 'email': 'sarah@example.com',
    }))
    monkeypatch.setattr(Student, 'by_user', staticmethod(lambda _user_id: student))
    monkeypatch.setattr(Student, 'skills', staticmethod(lambda _student_id: []))
    monkeypatch.setattr(Student, 'resumes', staticmethod(lambda _student_id: []))
    monkeypatch.setattr(Skill, 'all', staticmethod(lambda: []))
    client = make_client()
    with client.session_transaction() as session:
        session.update(user_id=12, role='Student', name='Sarah')
    response = client.get('/student/profile')
    assert response.status_code == 200
    assert b'name="csrf_token"' in response.data
