"""Opt-in end-to-end test that writes only to internship_career_portal_test."""
from datetime import date, datetime, timedelta
from io import BytesIO
import os
from pathlib import Path
from uuid import uuid4

import pytest
from pypdf import PdfWriter

from src.app import create_app
from src.config import Config
from src.core.db_singleton import Database
from src.models.job_listing import JobListing
from src.models.notification import Notification
from src.models.recruiter import Recruiter
from src.models.user import User


pytestmark = pytest.mark.mysql_integration


class IntegrationConfig:
    TESTING = True
    SECRET_KEY = 'phase4-mysql-integration-test-key'
    DB_HOST = Config.DB_HOST
    DB_PORT = Config.DB_PORT
    DB_USER = Config.DB_USER
    DB_PASSWORD = Config.DB_PASSWORD
    DB_NAME = Config.DB_NAME
    UPLOAD_FOLDER = Config.UPLOAD_FOLDER


def _csrf(client, path):
    response = client.get(path)
    assert response.status_code == 200, response.status_code
    with client.session_transaction() as session:
        return session['_csrf_token']


def _login(client, email, password):
    token = _csrf(client, '/login')
    response = client.post('/login', data={
        'email': email, 'password': password, 'csrf_token': token,
    })
    assert response.status_code == 302
    return response


def _pdf_bytes():
    writer = PdfWriter()
    writer.add_blank_page(width=72, height=72)
    stream = BytesIO()
    writer.write(stream)
    stream.seek(0)
    return stream


def test_mysql_recruiter_to_student_recruitment_journey(tmp_path):
    if os.getenv('ICP_MYSQL_INTEGRATION') != '1':
        pytest.skip('Set ICP_MYSQL_INTEGRATION=1 to opt into test-database writes.')
    if Config.DB_NAME != 'internship_career_portal_test':
        pytest.fail('Integration test refused: DB_NAME must be internship_career_portal_test.')

    app = create_app(IntegrationConfig)
    app.config['UPLOAD_FOLDER'] = str(tmp_path / 'resumes')
    user_ids = []
    listing_ids = []
    skill_id = None

    with app.app_context():
        probe = Database.get_connection()
        probe_cursor = probe.cursor()
        probe_cursor.execute('SELECT DATABASE()')
        selected_database = probe_cursor.fetchone()[0]
        probe_cursor.close()
        probe.close()
        assert selected_database == 'internship_career_portal_test'

        # Reproduce the reported account/profile mapping against the same
        # connection target before creating any integration-owned data. The
        # seeded recruiter is found by e-mail, so the check does not depend on
        # the auto-increment IDs of one particular database.
        from src.models.recruiter import Recruiter
        seeded = Database.get_connection()
        seeded_cursor = seeded.cursor()
        seeded_cursor.execute(
            'SELECT u.user_id, r.recruiter_id FROM users u JOIN recruiters r USING(user_id) '
            "WHERE u.email='recruiter.nour@example.test'"
        )
        seeded_row = seeded_cursor.fetchone()
        seeded_cursor.close()
        seeded.close()
        assert seeded_row, 'Load deployment/db/seed.sql into the test database first.'
        seeded_user_id, seeded_recruiter_id = seeded_row
        known_recruiter = Recruiter.by_user(seeded_user_id)
        assert known_recruiter and known_recruiter['recruiter_id'] == seeded_recruiter_id
        known_account_client = app.test_client()
        known_account_client.get('/login')
        with known_account_client.session_transaction() as session:
            session.update(user_id=seeded_user_id, role='Recruiter', name='Verified Recruiter')
        assert known_account_client.get('/recruiter').status_code == 200

        suffix = uuid4().hex
        recruiter_email = f'phase4-recruiter-{suffix}@example.test'
        student_email = f'phase4-student-{suffix}@example.test'
        password = f'ICP-{suffix}-Pass123!'

        try:
            recruiter_user_id, errors = User.register(
                'ICP Integration Recruiter', recruiter_email, password,
                'Recruiter', f'ICP Integration {suffix[:10]}',
            )
            assert not errors
            user_ids.append(recruiter_user_id)

            student_user_id, errors = User.register(
                'ICP Integration Student', student_email, password, 'Student',
            )
            assert not errors
            user_ids.append(student_user_id)

            recruiter_client = app.test_client()
            _login(recruiter_client, recruiter_email, password)
            assert recruiter_client.get('/recruiter').status_code == 200

            # Create a test-only catalog skill and use the regular listing form.
            with Database.transaction() as cursor:
                cursor.execute(
                    'INSERT INTO skills (skill_name) VALUES (%s)',
                    (f'ICP Integration {suffix[:10]}',),
                )
                skill_id = cursor.lastrowid

            listing_form = '/recruiter/listings/new'
            form_values = {
                'title': f'ICP Integration Opportunity {suffix[:10]}',
                'description': 'Temporary end-to-end integration listing.',
                'requirements': 'Integration test skill.',
                'opportunity_type': 'Internship',
                'location': 'Cairo',
                'work_mode': 'Remote',
                'duration': '3 months',
                'deadline': (date.today() + timedelta(days=45)).isoformat(),
                'skill_ids': str(skill_id),
            }
            token = _csrf(recruiter_client, listing_form)
            draft_response = recruiter_client.post(listing_form, data={
                **form_values, 'action': 'draft', 'csrf_token': token,
            })
            assert draft_response.status_code == 302

            with Database.transaction() as cursor:
                cursor.execute(
                    'SELECT listing_id,status,published_at FROM job_listings WHERE title=%s AND recruiter_id=(SELECT recruiter_id FROM recruiters WHERE user_id=%s)',
                    (form_values['title'], recruiter_user_id),
                )
                draft = cursor.fetchone()
            assert draft and draft[1] == 'Draft' and draft[2] is None
            listing_id = draft[0]
            listing_ids.append(listing_id)

            student_client = app.test_client()
            _login(student_client, student_email, password)
            denied_recruiter_page = student_client.get('/recruiter')
            assert denied_recruiter_page.status_code == 302
            assert denied_recruiter_page.headers['Location'].endswith('/student')
            draft_search = student_client.get('/opportunities')
            assert form_values['title'].encode() not in draft_search.data

            edit_path = f'/recruiter/listings/{listing_id}/edit'
            token = _csrf(recruiter_client, edit_path)
            publish_response = recruiter_client.post(edit_path, data={
                **form_values, 'duration': '4 months', 'action': 'publish',
                'csrf_token': token,
            })
            assert publish_response.status_code == 302

            with Database.transaction() as cursor:
                cursor.execute(
                    'SELECT status,published_at,duration FROM job_listings WHERE listing_id=%s',
                    (listing_id,),
                )
                published = cursor.fetchone()
                cursor.execute(
                    'SELECT skill_id FROM listing_skills WHERE listing_id=%s',
                    (listing_id,),
                )
                linked_skill = cursor.fetchone()
            assert published[0] == 'Published' and published[1] is not None
            assert published[2] == '4 months'
            assert linked_skill == (skill_id,)

            visible = student_client.get('/opportunities')
            assert visible.status_code == 200
            assert form_values['title'].encode() in visible.data
            details = student_client.get(f'/opportunities/{listing_id}')
            assert details.status_code == 200

            profile_path = '/student/profile'
            token = _csrf(student_client, profile_path)
            profile_response = student_client.post(
                profile_path,
                data={
                    'name': 'ICP Integration Student',
                    'email': student_email,
                    'university': 'Integration University',
                    'major': 'Software Engineering',
                    'graduation_year': str(date.today().year + 1),
                    'career_interests': 'Integration testing',
                    'resume': (_pdf_bytes(), 'integration-resume.pdf'),
                    'csrf_token': token,
                },
                content_type='multipart/form-data',
            )
            assert profile_response.status_code == 302

            with Database.transaction() as cursor:
                cursor.execute(
                    'SELECT resume_id FROM resumes WHERE student_id=(SELECT student_id FROM students WHERE user_id=%s) ORDER BY resume_id DESC LIMIT 1',
                    (student_user_id,),
                )
                resume_row = cursor.fetchone()
            assert resume_row
            resume_id = resume_row[0]

            apply_path = f'/opportunities/{listing_id}/apply'
            token = _csrf(student_client, apply_path)
            apply_response = student_client.post(apply_path, data={
                'confirm': 'yes', 'resume_id': str(resume_id), 'csrf_token': token,
            })
            assert apply_response.status_code == 302
            duplicate = student_client.get(apply_path)
            assert duplicate.status_code == 302

            with Database.transaction() as cursor:
                cursor.execute('SELECT application_id,status,review_group,resume_id FROM applications WHERE listing_id=%s', (listing_id,))
                application = cursor.fetchone()
            assert application and application[1:] == ('Submitted', 'New Applicants', resume_id)
            application_id = application[0]

            # Replacing a résumé creates a new version and must not change the
            # résumé referenced by the already submitted application.
            token = _csrf(student_client, profile_path)
            replace_response = student_client.post(
                profile_path,
                data={
                    'name': 'ICP Integration Student',
                    'email': student_email,
                    'university': 'Integration University',
                    'major': 'Software Engineering',
                    'graduation_year': str(date.today().year + 1),
                    'career_interests': 'Integration testing',
                    'resume': (_pdf_bytes(), 'replacement-resume.pdf'),
                    'csrf_token': token,
                },
                content_type='multipart/form-data',
            )
            assert replace_response.status_code == 302
            with Database.transaction() as cursor:
                cursor.execute('SELECT resume_id FROM applications WHERE application_id=%s', (application_id,))
                assert cursor.fetchone() == (resume_id,)
                cursor.execute(
                    'SELECT COUNT(*) FROM resumes WHERE student_id=(SELECT student_id FROM students WHERE user_id=%s)',
                    (student_user_id,),
                )
                assert cursor.fetchone()[0] == 2

            # Exercise student withdrawal on a second test listing, leaving the
            # primary application available for status and interview checks.
            second_listing = JobListing.save(
                Recruiter.by_user(recruiter_user_id)['recruiter_id'],
                (
                    f'ICP Withdrawal Opportunity {suffix[:10]}',
                    'Temporary withdrawal test listing.',
                    'Integration test only.', 'Internship', 'Cairo', 'Remote', None,
                    date.today() + timedelta(days=45),
                ),
                [], status='Published',
            )
            listing_ids.append(second_listing)
            second_apply_path = f'/opportunities/{second_listing}/apply'
            token = _csrf(student_client, second_apply_path)
            second_apply = student_client.post(second_apply_path, data={
                'confirm': 'yes', 'resume_id': str(resume_id), 'csrf_token': token,
            })
            assert second_apply.status_code == 302
            with Database.transaction() as cursor:
                cursor.execute('SELECT application_id FROM applications WHERE listing_id=%s', (second_listing,))
                withdrawal_application_id = cursor.fetchone()[0]
            token = _csrf(student_client, '/my-applications')
            withdrawal = student_client.post(
                f'/my-applications/{withdrawal_application_id}/withdraw',
                data={'csrf_token': token},
            )
            assert withdrawal.status_code == 302
            with Database.transaction() as cursor:
                cursor.execute('SELECT status FROM applications WHERE application_id=%s', (withdrawal_application_id,))
                assert cursor.fetchone() == ('Withdrawn',)

            board = recruiter_client.get(f'/recruiter/applicants/{listing_id}')
            assert board.status_code == 200
            assert b'ICP Integration Student' in board.data

            review_path = f'/recruiter/applications/{application_id}'
            token = _csrf(recruiter_client, review_path)
            response = recruiter_client.post(review_path, data={
                'action': 'status', 'status': 'Under Review', 'csrf_token': token,
            })
            assert response.status_code == 302

            token = _csrf(recruiter_client, review_path)
            response = recruiter_client.post(review_path, data={
                'action': 'group', 'review_group': 'Under Evaluation', 'csrf_token': token,
            })
            assert response.status_code == 302

            token = _csrf(recruiter_client, review_path)
            response = recruiter_client.post(review_path, data={
                'action': 'status', 'status': 'Shortlisted', 'csrf_token': token,
            })
            assert response.status_code == 302

            interview_path = f'/recruiter/applications/{application_id}/interview'
            token = _csrf(recruiter_client, interview_path)
            interview_at = (datetime.now() + timedelta(days=2)).replace(second=0, microsecond=0)
            response = recruiter_client.post(interview_path, data={
                'date_time': interview_at.strftime('%Y-%m-%dT%H:%M'),
                'format': 'Online', 'location_or_link': 'https://example.test/interview',
                'csrf_token': token,
            })
            assert response.status_code == 302

            # A fresh pool checkout sees the committed application, status,
            # group, interview, and notifications.
            fresh = Database.get_connection()
            cursor = fresh.cursor(dictionary=True)
            cursor.execute(
                'SELECT a.status,a.review_group,i.format FROM applications a LEFT JOIN interviews i USING(application_id) WHERE a.application_id=%s',
                (application_id,),
            )
            persisted = cursor.fetchone()
            cursor.close()
            fresh.close()
            assert persisted == {
                'status': 'Interview Scheduled',
                'review_group': 'Under Evaluation',
                'format': 'Online',
            }
            assert Notification.all(recruiter_user_id)
            assert Notification.all(student_user_id)

            close_path = f'/recruiter/listings/{listing_id}/close'
            token = _csrf(recruiter_client, '/recruiter/listings')
            close_response = recruiter_client.post(close_path, data={'csrf_token': token})
            assert close_response.status_code == 302
            closed_search = student_client.get('/opportunities')
            assert form_values['title'].encode() not in closed_search.data

        finally:
            # All cleanup is scoped to IDs created by this test.
            with Database.transaction() as cursor:
                for owned_listing_id in listing_ids:
                    cursor.execute('DELETE FROM applications WHERE listing_id=%s', (owned_listing_id,))
                    cursor.execute('DELETE FROM favorites WHERE listing_id=%s', (owned_listing_id,))
                    cursor.execute('DELETE FROM job_listings WHERE listing_id=%s', (owned_listing_id,))
                for user_id in user_ids:
                    cursor.execute('DELETE FROM notifications WHERE user_id=%s', (user_id,))
                    cursor.execute('DELETE FROM student_skills WHERE student_id IN (SELECT student_id FROM students WHERE user_id=%s)', (user_id,))
                    cursor.execute('DELETE FROM resumes WHERE student_id IN (SELECT student_id FROM students WHERE user_id=%s)', (user_id,))
                    cursor.execute('DELETE FROM students WHERE user_id=%s', (user_id,))
                    cursor.execute('DELETE FROM recruiters WHERE user_id=%s', (user_id,))
                    cursor.execute('DELETE FROM users WHERE user_id=%s', (user_id,))
                if skill_id is not None:
                    cursor.execute('DELETE FROM skills WHERE skill_id=%s', (skill_id,))


def test_existing_relative_resume_opens_for_owner_and_applicant_recruiter(tmp_path):
    """A résumé stored with a relative path opens for its owner and for the
    recruiter it was sent to, and stays hidden from everyone else.

    The test creates its own accounts, listing, application and PDF, so it
    runs on any freshly seeded test database and cleans up after itself.
    """
    if os.getenv('ICP_MYSQL_INTEGRATION') != '1':
        pytest.skip('Set ICP_MYSQL_INTEGRATION=1 to opt into live résumé-route checks.')
    if Config.DB_NAME != 'internship_career_portal_test':
        pytest.fail('Résumé-route test refused: DB_NAME must be internship_career_portal_test.')

    from src.models.application import Application
    from src.models.student import Student

    upload_root = tmp_path / 'resumes'
    upload_root.mkdir()
    app = create_app(IntegrationConfig)
    app.config['UPLOAD_FOLDER'] = str(upload_root)
    suffix = uuid4().hex
    password = f'ICP-{suffix}-Pass123!'
    user_ids, listing_ids = [], []

    with app.app_context():
        conn = Database.get_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute('SELECT DATABASE() AS db_name')
        assert cursor.fetchone()['db_name'] == 'internship_career_portal_test'
        cursor.close()
        conn.close()

        try:
            def register(role, label):
                user_id, errors = User.register(
                    f'Résumé {label}', f'resume-{label}-{suffix}@example.test', password,
                    role, f'Résumé Co {label} {suffix[:8]}' if role == 'Recruiter' else '',
                )
                assert user_id and not errors, errors
                user_ids.append(user_id)
                return user_id

            student_user_id = register('Student', 'student-owner')
            other_student_user_id = register('Student', 'student-other')
            recruiter_user_id = register('Recruiter', 'recruiter-owner')
            other_recruiter_user_id = register('Recruiter', 'recruiter-other')
            student_id = Student.by_user(student_user_id)['student_id']
            recruiter_id = Recruiter.by_user(recruiter_user_id)['recruiter_id']

            listing_id = JobListing.save(recruiter_id, (
                f'Résumé route check {suffix[:8]}', 'Description', 'Requirements', 'Internship',
                'Cairo', 'Remote', None, date.today() + timedelta(days=14),
            ), [], None, 'Published')
            listing_ids.append(listing_id)

            # Stored the way older rows were: a path relative to upload storage.
            relative_name = f'itest-{suffix}.pdf'
            pdf_content = _pdf_bytes().getvalue()
            (upload_root / relative_name).write_bytes(pdf_content)
            resume_id = Student.add_resume(student_id, 'relative-cv.pdf', relative_name)
            Application.submit(student_id, listing_id, resume_id)
            assert pdf_content.startswith(b'%PDF-')

            def client_for(role, user_id):
                client = app.test_client()
                client.get('/login')
                with client.session_transaction() as session:
                    session.update(user_id=user_id, role=role, name='Résumé Integration User')
                return client

            student_response = client_for('Student', student_user_id).get(f'/resume/{resume_id}')
            assert student_response.status_code == 200
            assert student_response.mimetype == 'application/pdf'
            assert student_response.data == pdf_content

            recruiter_response = client_for('Recruiter', recruiter_user_id).get(f'/resume/{resume_id}')
            assert recruiter_response.status_code == 200
            assert recruiter_response.mimetype == 'application/pdf'
            assert recruiter_response.data == pdf_content

            unauthorized_student = client_for('Student', other_student_user_id).get(f'/resume/{resume_id}')
            unauthorized_recruiter = client_for('Recruiter', other_recruiter_user_id).get(f'/resume/{resume_id}')
            assert unauthorized_student.status_code == 404
            assert unauthorized_recruiter.status_code == 404
        finally:
            # All cleanup is scoped to IDs created by this test.
            with Database.transaction() as cleanup:
                for owned_listing_id in listing_ids:
                    cleanup.execute('DELETE FROM applications WHERE listing_id=%s', (owned_listing_id,))
                    cleanup.execute('DELETE FROM job_listings WHERE listing_id=%s', (owned_listing_id,))
                for user_id in user_ids:
                    cleanup.execute('DELETE FROM notifications WHERE user_id=%s', (user_id,))
                    cleanup.execute('DELETE FROM resumes WHERE student_id IN (SELECT student_id FROM students WHERE user_id=%s)', (user_id,))
                    cleanup.execute('DELETE FROM students WHERE user_id=%s', (user_id,))
                    cleanup.execute('DELETE FROM recruiters WHERE user_id=%s', (user_id,))
                    cleanup.execute('DELETE FROM users WHERE user_id=%s', (user_id,))
