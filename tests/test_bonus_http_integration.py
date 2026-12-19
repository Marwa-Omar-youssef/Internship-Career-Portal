"""Bonus 3: end-to-end HTTP integration tests with Flask's app.test_client().

Every step is a real HTTP request: route -> controller -> model -> repository ->
MySQL (and résumé files on disk). Nothing is mocked. The test writes only to
internship_career_portal_test and deletes exactly the rows it created.

Run with:
    ICP_MYSQL_INTEGRATION=1 APP_ENV=development DB_NAME=internship_career_portal_test \
        pytest tests/test_bonus_http_integration.py
"""
from datetime import date, timedelta
from io import BytesIO
import os
from uuid import uuid4

import pytest
from pypdf import PdfWriter

from src.app import create_app
from src.config import Config
from src.core.db_singleton import Database

pytestmark = pytest.mark.mysql_integration

TEST_DB = 'internship_career_portal_test'


class HttpIntegrationConfig:
    TESTING = True
    SECRET_KEY = 'bonus-http-integration-secret'
    DB_HOST, DB_PORT, DB_USER = Config.DB_HOST, Config.DB_PORT, Config.DB_USER
    DB_PASSWORD, DB_NAME = Config.DB_PASSWORD, Config.DB_NAME
    DB_POOL_SIZE, DB_POOL_TIMEOUT = 5, 10
    UPLOAD_FOLDER = Config.UPLOAD_FOLDER


def one(sql, params):
    with Database.transaction() as cursor:
        cursor.execute(sql, params)
        return cursor.fetchone()


def pdf_file(name):
    writer = PdfWriter(); writer.add_blank_page(width=72, height=72)
    stream = BytesIO(); writer.write(stream); stream.seek(0)
    return stream, name


class Browser:
    """A test_client that sends the CSRF token the way a browser form does."""

    def __init__(self, app):
        self.client = app.test_client()

    def token(self, path='/login'):
        self.client.get(path)
        with self.client.session_transaction() as session:
            return session.get('_csrf_token')

    def get(self, path, **kwargs):
        return self.client.get(path, **kwargs)

    def post(self, path, data=None, form_page=None, **kwargs):
        data = dict(data or {}); data['csrf_token'] = self.token(form_page or path)
        return self.client.post(path, data=data, **kwargs)


@pytest.fixture
def app(tmp_path):
    if os.getenv('ICP_MYSQL_INTEGRATION') != '1':
        pytest.skip('Set ICP_MYSQL_INTEGRATION=1 to opt into test-database writes.')
    if Config.DB_NAME != TEST_DB:
        pytest.fail(f'Refused: DB_NAME must be {TEST_DB}.')
    app = create_app(HttpIntegrationConfig)
    app.config['UPLOAD_FOLDER'] = str(tmp_path / 'resumes')
    with app.app_context():
        assert one('SELECT DATABASE()', ()) == (TEST_DB,)
        yield app


def test_full_http_journey_for_both_roles(app):
    suffix = uuid4().hex[:10]
    password = f'Http-{suffix}-Pass1!'
    student_email = f'http-student-{suffix}@example.test'
    recruiter_email = f'http-recruiter-{suffix}@example.test'
    other_email = f'http-other-{suffix}@example.test'
    emails = (student_email, recruiter_email, other_email)
    title = f'HTTP Integration Role {suffix}'

    try:
        # FR-01: register three accounts through the form.
        anonymous = Browser(app)
        for name, email, role in (('Http Student', student_email, 'Student'),
                                  ('Http Recruiter', recruiter_email, 'Recruiter'),
                                  ('Http Other Student', other_email, 'Student')):
            response = anonymous.post('/register', {'name': name, 'email': email, 'password': password,
                                                    'role': role, 'company_name': f'Http Co {suffix}'})
            assert response.status_code == 302 and response.headers['Location'].endswith('/login')
        duplicate = anonymous.post('/register', {'name': 'Again', 'email': student_email,
                                                 'password': password, 'role': 'Student'})
        assert b'already registered' in duplicate.data

        # FR-02: wrong password is refused; correct ones open each role's dashboard.
        bad = Browser(app).post('/login', {'email': student_email, 'password': 'wrong-password'})
        assert b'incorrect' in bad.data
        student, recruiter, other = Browser(app), Browser(app), Browser(app)
        for browser, email, home in ((student, student_email, '/student'),
                                     (recruiter, recruiter_email, '/recruiter'),
                                     (other, other_email, '/student')):
            response = browser.post('/login', {'email': email, 'password': password})
            assert response.headers['Location'].endswith(home)

        # FR-04: company profile.
        response = recruiter.post('/recruiter/profile', {
            'name': 'Http Recruiter', 'email': recruiter_email, 'company_name': f'Http Co {suffix}',
            'industry': 'Software', 'description': 'Integration company', 'contact_information': 'hr@example.test'})
        assert response.status_code == 302
        assert one('SELECT industry FROM recruiters r JOIN users u USING(user_id) WHERE u.email=%s',
                   (recruiter_email,)) == ('Software',)

        # FR-05: publish a listing that requires the first catalogue skill.
        skill_id, skill_name = one('SELECT skill_id, skill_name FROM skills ORDER BY skill_id LIMIT 1', ())
        response = recruiter.post('/recruiter/listings/new', {
            'title': title, 'description': 'End-to-end listing.', 'requirements': skill_name,
            'opportunity_type': 'Internship', 'location': 'Cairo', 'work_mode': 'Hybrid',
            'duration': '2 months', 'deadline': (date.today() + timedelta(days=20)).isoformat(),
            'skill_ids': str(skill_id), 'action': 'publish'})
        assert response.status_code == 302
        listing_id = one('SELECT listing_id FROM job_listings WHERE title=%s', (title,))[0]

        # FR-03 and FR-09: student profile with no skills yet, plus a PDF résumé.
        response = student.post('/student/profile', {
            'name': 'Http Student', 'email': student_email, 'university': 'ZC', 'major': 'CSAI',
            'graduation_year': str(date.today().year + 1), 'career_interests': 'Testing',
            'resume': pdf_file('cv.pdf')}, form_page='/student/profile', content_type='multipart/form-data')
        assert response.status_code == 302
        resume_id = one('SELECT r.resume_id FROM resumes r JOIN students s USING(student_id) '
                        'JOIN users u USING(user_id) WHERE u.email=%s', (student_email,))[0]

        # FR-06/07: search finds it; FR-15: save and list a favorite.
        assert title.encode() in student.get(f'/opportunities?q={suffix}').data
        assert student.post(f'/opportunities/{listing_id}/favorite', form_page='/opportunities').status_code == 302
        assert title.encode() in student.get('/favorites').data

        # FR-16: skill gap shows the required skill as missing.
        gap = student.get(f'/opportunities/{listing_id}/skill-gap')
        assert gap.status_code == 200 and skill_name.encode() in gap.data and b'0%' in gap.data

        # FR-08: apply with the uploaded résumé.
        response = student.post(f'/opportunities/{listing_id}/apply',
                                 {'confirm': 'yes', 'resume_id': str(resume_id)})
        assert response.status_code == 302
        application_id = one('SELECT application_id FROM applications WHERE listing_id=%s', (listing_id,))[0]

        # FR-11, FR-18: the recruiter sees the applicant and can open the résumé PDF.
        assert b'Http Student' in recruiter.get(f'/recruiter/applicants/{listing_id}').data
        pdf = recruiter.get(f'/resume/{resume_id}')
        assert pdf.status_code == 200 and pdf.mimetype == 'application/pdf'
        # Another student cannot open it.
        assert other.get(f'/resume/{resume_id}').status_code == 404

        # FR-12, FR-19: decision, private note, student-facing feedback.
        review = f'/recruiter/applications/{application_id}'
        for data in ({'action': 'status', 'status': 'Under Review'},
                     {'action': 'note', 'note': f'private-{suffix}'},
                     {'action': 'feedback', 'feedback': f'feedback-{suffix}'}):
            assert recruiter.post(review, data).status_code == 302
        assert one('SELECT status, student_feedback FROM applications WHERE application_id=%s',
                   (application_id,)) == ('Under Review', f'feedback-{suffix}')

        # FR-10/13/19 for the student: status and feedback visible, private note not.
        mine = student.get('/my-applications').data
        assert b'Under Review' in mine and f'feedback-{suffix}'.encode() in mine
        assert f'private-{suffix}'.encode() not in mine

        # FR-14: notification listed, then marked read through the route.
        assert title.encode() in student.get('/notifications').data
        notification_id = one('SELECT n.notification_id FROM notifications n JOIN users u USING(user_id) '
                              'WHERE u.email=%s AND n.is_read=FALSE ORDER BY n.notification_id DESC LIMIT 1',
                              (student_email,))[0]
        assert student.post(f'/notifications/{notification_id}/read', form_page='/notifications').status_code == 302
        assert one('SELECT is_read FROM notifications WHERE notification_id=%s', (notification_id,)) == (1,)

        # Role separation: each role is turned away from the other's pages.
        assert student.get('/recruiter/listings').headers['Location'].endswith('/student')
        assert recruiter.get('/opportunities').headers['Location'].endswith('/recruiter')

        # Logout ends the session.
        assert student.post('/logout', form_page='/student').headers['Location'].endswith('/login')
        assert student.get('/student').headers['Location'].endswith('/login')
    finally:
        with Database.transaction() as cursor:
            cursor.execute('SELECT listing_id FROM job_listings WHERE title=%s', (title,))
            for (listing_id,) in cursor.fetchall():
                cursor.execute('DELETE FROM evaluation_notes WHERE application_id IN '
                               '(SELECT application_id FROM applications WHERE listing_id=%s)', (listing_id,))
                cursor.execute('DELETE FROM interviews WHERE application_id IN '
                               '(SELECT application_id FROM applications WHERE listing_id=%s)', (listing_id,))
                cursor.execute('DELETE FROM applications WHERE listing_id=%s', (listing_id,))
                cursor.execute('DELETE FROM favorites WHERE listing_id=%s', (listing_id,))
                cursor.execute('DELETE FROM listing_skills WHERE listing_id=%s', (listing_id,))
                cursor.execute('DELETE FROM job_listings WHERE listing_id=%s', (listing_id,))
            for email in emails:
                cursor.execute('SELECT user_id FROM users WHERE email=%s', (email,))
                row = cursor.fetchone()
                if not row:
                    continue
                user_id = row[0]
                cursor.execute('DELETE FROM notifications WHERE user_id=%s', (user_id,))
                cursor.execute('DELETE FROM student_skills WHERE student_id IN (SELECT student_id FROM students WHERE user_id=%s)', (user_id,))
                cursor.execute('DELETE FROM resumes WHERE student_id IN (SELECT student_id FROM students WHERE user_id=%s)', (user_id,))
                cursor.execute('DELETE FROM students WHERE user_id=%s', (user_id,))
                cursor.execute('DELETE FROM recruiters WHERE user_id=%s', (user_id,))
                cursor.execute('DELETE FROM users WHERE user_id=%s', (user_id,))
