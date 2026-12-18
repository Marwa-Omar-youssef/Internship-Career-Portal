"""Live audit of all 20 functional requirements against internship_career_portal_test.

It drives the real Flask routes with the test client and checks the rows MySQL
actually stores. It refuses to run against any other database, creates only
uniquely tagged users and listings, and deletes every row it created.

Run from the project root (needs the isolated test DB from README):
    APP_ENV=development python tests/mysql_fr_audit_probe.py
or through pytest:  ICP_MYSQL_INTEGRATION=1 pytest tests/test_mysql_fr_audit.py
Prints one line per check, PASS/FAIL <FR> <description>, and exits 1 on any failure.
"""
import re
import sys
import tempfile
from datetime import date, datetime, timedelta
from io import BytesIO
from uuid import uuid4

sys.path.insert(0, '.')
from pypdf import PdfWriter  # noqa: E402

from src.app import create_app  # noqa: E402
from src.config import Config  # noqa: E402
from src.core.db_singleton import Database  # noqa: E402

assert Config.DB_NAME == 'internship_career_portal_test', Config.DB_NAME
UPLOADS = tempfile.mkdtemp(prefix='icp-probe-')


class ProbeConfig:
    TESTING = True
    SECRET_KEY = 'fr-probe-secret-key-for-local-test-db'
    DB_HOST, DB_PORT, DB_USER = Config.DB_HOST, Config.DB_PORT, Config.DB_USER
    DB_PASSWORD, DB_NAME = Config.DB_PASSWORD, Config.DB_NAME
    UPLOAD_FOLDER = UPLOADS


app = create_app(ProbeConfig)
tag = uuid4().hex[:8]
results = []


def check(fr, desc, ok, detail=''):
    results.append((fr, desc, bool(ok)))
    print(f"{'PASS' if ok else 'FAIL'} {fr:6} {desc}" + (f'  [{detail}]' if detail and not ok else ''))


def sql(statement, params=(), one=False):
    with app.app_context():
        conn = Database.get_connection(); cur = conn.cursor(dictionary=True)
        try:
            cur.execute(statement, params)
            if statement.lstrip().upper().startswith('SELECT'):
                return cur.fetchone() if one else cur.fetchall()
            conn.commit(); return cur.rowcount
        finally:
            cur.close(); conn.close()


def token(client, path='/login'):
    client.get(path)
    with client.session_transaction() as s:
        return s['_csrf_token']


def pdf():
    w = PdfWriter(); w.add_blank_page(width=72, height=72); b = BytesIO(); w.write(b); b.seek(0); return b


def text(resp):
    return resp.get_data(as_text=True)


def flashes(client):
    with client.session_transaction() as s:
        return [m for _c, m in s.get('_flashes', [])]


users = {}
created_listings = []
skill_ids = []
try:
    with app.app_context():
        assert sql('SELECT DATABASE() db', one=True)['db'] == 'internship_career_portal_test'

    # ---------- FR-01 registration ----------
    c = app.test_client()
    for role, key in (('Recruiter', 'rec'), ('Recruiter', 'rec2'), ('Student', 'stu'), ('Student', 'stu2')):
        email = f'probe.{key}.{tag}@example.test'
        r = c.post('/register', data={'name': f'Probe {key}', 'email': email, 'password': 'ProbePass123!',
                                      'role': role, 'company_name': f'Probe Co {key} {tag}', 'csrf_token': token(c)})
        row = sql('SELECT user_id FROM users WHERE email=%s', (email,), one=True)
        users[key] = (row or {}).get('user_id')
        check('FR-01', f'register {role} {key}', r.status_code == 302 and row, r.status_code)
    r = c.post('/register', data={'name': 'Dup', 'email': f'probe.stu.{tag}@example.test', 'password': 'ProbePass123!',
                                  'role': 'Student', 'csrf_token': token(c)})
    check('FR-01', 'duplicate email rejected', r.status_code == 200 and 'already registered' in text(r))
    r = c.post('/register', data={'name': '', 'email': 'bad', 'password': 'x', 'role': 'Admin', 'csrf_token': token(c)})
    check('FR-01', 'invalid fields + Admin role rejected', r.status_code == 200 and 'Choose an account type' in text(r))

    # ---------- FR-02 login/logout ----------
    def login(key):
        cl = app.test_client()
        r = cl.post('/login', data={'email': f'probe.{key}.{tag}@example.test', 'password': 'ProbePass123!', 'csrf_token': token(cl)})
        return cl, r
    rec, r = login('rec'); check('FR-02', 'recruiter login -> /recruiter', r.headers.get('Location', '').endswith('/recruiter'))
    rec2, _ = login('rec2')
    stu, r = login('stu'); check('FR-02', 'student login -> /student', r.headers.get('Location', '').endswith('/student'))
    stu2, _ = login('stu2')
    bad = app.test_client()
    r = bad.post('/login', data={'email': f'probe.stu.{tag}@example.test', 'password': 'wrong-password', 'csrf_token': token(bad)})
    check('FR-02', 'wrong password rejected', r.status_code == 200 and 'incorrect' in text(r))
    lo, _ = login('stu')
    lo.post('/logout', data={'csrf_token': token(lo, '/student')})
    check('FR-02', 'logout ends session', lo.get('/student').headers.get('Location', '').endswith('/login'))

    # ---------- FR-03 / FR-04 profiles ----------
    skill_rows = sql("SELECT skill_id,skill_name FROM skills ORDER BY skill_id LIMIT 3")
    skill_ids = []  # existing skills only; never deleted
    s_python, s_sql, s_git = [s['skill_id'] for s in skill_rows]
    r = stu.post('/student/profile', data={'name': 'Probe stu', 'email': f'probe.stu.{tag}@example.test',
                                           'university': 'Zewail City', 'major': 'CS', 'graduation_year': '2027',
                                           'career_interests': 'Data', 'skill_ids': [str(s_python)],
                                           'csrf_token': token(stu, '/student/profile')})
    st = sql('SELECT s.* FROM students s WHERE user_id=%s', (users['stu'],), one=True)
    check('FR-03', 'student profile saved', r.status_code == 302 and st['university'] == 'Zewail City' and st['graduation_year'] == 2027)
    r = rec.post('/recruiter/profile', data={'name': 'Probe rec', 'email': f'probe.rec.{tag}@example.test',
                                             'company_name': f'Probe Co {tag}', 'industry': 'Tech', 'description': 'We hire.',
                                             'contact_information': 'hr@probe.test', 'csrf_token': token(rec, '/recruiter/profile')})
    rr = sql('SELECT * FROM recruiters WHERE user_id=%s', (users['rec'],), one=True)
    check('FR-04', 'recruiter profile saved', r.status_code == 302 and rr['industry'] == 'Tech')
    r = stu.get('/recruiter/profile')
    check('FR-04', 'student cannot open recruiter profile', r.status_code == 302 and r.headers['Location'].endswith('/student'))

    # ---------- FR-05 listings ----------
    future = (date.today() + timedelta(days=20)).isoformat()
    base = {'title': f'Probe Data Intern {tag}', 'description': 'Analyse data.', 'requirements': 'Python, SQL',
            'opportunity_type': 'Internship', 'location': 'Cairo', 'work_mode': 'Remote', 'duration': '3 months',
            'deadline': future, 'skill_ids': [str(s_python), str(s_sql)]}
    r = rec.post('/recruiter/listings/new', data={**base, 'action': 'draft', 'csrf_token': token(rec, '/recruiter/listings/new')})
    L1 = sql('SELECT * FROM job_listings WHERE title=%s', (base['title'],), one=True); created_listings.append(L1['listing_id'])
    check('FR-05', 'create as Draft, no publish date', L1['status'] == 'Draft' and L1['published_at'] is None)
    check('FR-05', 'draft hidden from student search', base['title'] not in text(stu.get('/opportunities?q=' + tag)))
    r = stu.get(f"/opportunities/{L1['listing_id']}")
    check('FR-05', 'draft details 404 for student', r.status_code == 404)
    r = rec.post(f"/recruiter/listings/{L1['listing_id']}/edit", data={**base, 'action': 'publish', 'csrf_token': token(rec, '/recruiter/listings')})
    L1 = sql('SELECT * FROM job_listings WHERE listing_id=%s', (L1['listing_id'],), one=True)
    check('FR-05', 'publish records publication date', L1['status'] == 'Published' and L1['published_at'] is not None)
    r = rec2.get(f"/recruiter/listings/{L1['listing_id']}/edit")
    check('FR-05', "other recruiter cannot edit listing", r.status_code == 404)
    r = rec.post('/recruiter/listings/new', data={**base, 'deadline': '2020-01-01', 'action': 'publish', 'csrf_token': token(rec, '/recruiter/listings')})
    check('FR-05', 'past deadline rejected', r.status_code == 200 and 'deadline' in text(r).lower())
    r = rec.post('/recruiter/listings/new', data={**base, 'title': '', 'action': 'draft', 'csrf_token': token(rec, '/recruiter/listings')})
    check('FR-05', 'missing title rejected', r.status_code == 200 and 'Complete all required' in text(r))
    # second listing (no skills, entry-level, hybrid) and third (to close later)
    b2 = {**base, 'title': f'Probe Junior Dev {tag}', 'opportunity_type': 'Entry-level Job', 'work_mode': 'Hybrid',
          'location': 'Giza', 'deadline': (date.today() + timedelta(days=5)).isoformat(), 'skill_ids': []}
    rec.post('/recruiter/listings/new', data={**b2, 'action': 'publish', 'csrf_token': token(rec, '/recruiter/listings')})
    L2 = sql('SELECT * FROM job_listings WHERE title=%s', (b2['title'],), one=True); created_listings.append(L2['listing_id'])
    import time; time.sleep(1.1)  # distinct published_at seconds for the sort check
    b3 = {**base, 'title': f'Probe Closing Soon {tag}'}
    rec.post('/recruiter/listings/new', data={**b3, 'action': 'publish', 'csrf_token': token(rec, '/recruiter/listings')})
    L3 = sql('SELECT * FROM job_listings WHERE title=%s', (b3['title'],), one=True); created_listings.append(L3['listing_id'])
    check('FR-05', 'publish on create', L2['status'] == 'Published' and L3['status'] == 'Published')

    # ---------- FR-06 / FR-07 search, filter, sort ----------
    page = text(stu.get(f'/opportunities?q={tag}'))
    check('FR-06', 'keyword finds published listings', base['title'] in page and b2['title'] in page)
    page = text(stu.get(f'/opportunities?q=Probe+Co+{tag}'))
    check('FR-06', 'search by company name', base['title'] in page)
    page = text(stu.get('/opportunities?q=zzz-no-match-' + tag))
    check('FR-06', 'no-match message', 'No opportunities match' in page)
    page = text(stu.get(f'/opportunities?q={tag}&type=Entry-level+Job'))
    check('FR-07', 'filter by type', b2['title'] in page and base['title'] not in page)
    page = text(stu.get(f'/opportunities?q={tag}&work_mode=Remote'))
    check('FR-07', 'filter by work mode', base['title'] in page and b2['title'] not in page)
    page = text(stu.get(f'/opportunities?q={tag}&location=Giza'))
    check('FR-07', 'filter by location', b2['title'] in page and base['title'] not in page)
    page = text(stu.get(f'/opportunities?q={tag}&sort=deadline'))
    check('FR-07', 'sort by deadline ascending', page.index(b2['title']) < page.index(base['title']))
    page = text(stu.get(f'/opportunities?q={tag}&sort=newest'))
    check('FR-07', 'sort by newest publication', page.index(b3['title']) < page.index(b2['title']))

    # ---------- FR-20 details ----------
    page = text(stu.get(f"/opportunities/{L1['listing_id']}"))
    for label, needle in [('description', 'Analyse data.'), ('requirements', 'Python, SQL'), ('location', 'Cairo'),
                          ('work mode', 'Remote'), ('type', 'Internship'), ('deadline', future), ('status', 'Published'),
                          ('company', f'Probe Co {tag}'), ('industry', 'Tech'), ('company description', 'We hire.'),
                          ('availability', 'Application availability: Open'), ('apply link', f"/opportunities/{L1['listing_id']}/apply")]:
        check('FR-20', f'details show {label}', needle in page)
    check('FR-20', 'details show company contact information', 'hr@probe.test' in page)

    # ---------- FR-16 skill gap ----------
    page = text(stu.get(f"/opportunities/{L1['listing_id']}/skill-gap"))
    check('FR-16', 'match % with matching/missing', '50% skill match' in page)
    page = text(stu.get(f"/opportunities/{L2['listing_id']}/skill-gap"))
    check('FR-16', 'no required skills -> message, no %', 'no required skill tags' in page and '% skill match' not in page)
    page = text(stu2.get(f"/opportunities/{L1['listing_id']}/skill-gap"))
    check('FR-16', 'student without skills -> all missing + prompt', '0% skill match' in page and 'Add skills to your profile' in page)

    # ---------- FR-15 favorites ----------
    stu.post(f"/opportunities/{L1['listing_id']}/favorite", data={'csrf_token': token(stu, '/opportunities')})
    stu.post(f"/opportunities/{L3['listing_id']}/favorite", data={'csrf_token': token(stu, '/opportunities')})
    favs = sql('SELECT listing_id FROM favorites WHERE student_id=%s', (st['student_id'],))
    check('FR-15', 'save favorites', {f['listing_id'] for f in favs} == {L1['listing_id'], L3['listing_id']})
    page = text(stu.get('/favorites'))
    check('FR-15', 'open favorite NOT marked closed/expired', page.count('Closed or expired') == 0, f"count={page.count('Closed or expired')}")
    r = stu.post(f"/opportunities/{L1['listing_id']}/favorite", data={'csrf_token': token(stu, '/opportunities')})
    check('FR-15', 'toggle removes favorite', not sql('SELECT 1 FROM favorites WHERE student_id=%s AND listing_id=%s', (st['student_id'], L1['listing_id'])))
    stu.post(f"/opportunities/{L1['listing_id']}/favorite", data={'csrf_token': token(stu, '/opportunities')})
    draft_id = sql("SELECT listing_id FROM job_listings WHERE status='Draft' AND recruiter_id<>%s LIMIT 1", (rr['recruiter_id'],), one=True)
    if draft_id:
        r = stu.post(f"/opportunities/{draft_id['listing_id']}/favorite", data={'csrf_token': token(stu, '/opportunities')})
        saved = sql('SELECT 1 FROM favorites WHERE student_id=%s AND listing_id=%s', (st['student_id'], draft_id['listing_id']))
        check('FR-15', "cannot favorite someone's draft listing", not saved, f'status={r.status_code}')
        if saved: sql('DELETE FROM favorites WHERE student_id=%s AND listing_id=%s', (st['student_id'], draft_id['listing_id']))
    r = stu.post('/opportunities/987654321/favorite', data={'csrf_token': token(stu, '/opportunities')})
    check('FR-15', 'favorite on missing listing does not 500', r.status_code in (302, 404), r.status_code)

    # ---------- FR-09 résumé ----------
    r = stu.get(f"/opportunities/{L1['listing_id']}/apply")
    check('FR-08', 'apply without résumé -> profile', r.headers.get('Location', '').endswith('/student/profile'))
    profile_form = {'name': 'Probe stu', 'email': f'probe.stu.{tag}@example.test', 'university': 'Zewail City', 'major': 'CS',
                    'graduation_year': '2027', 'career_interests': 'Data', 'skill_ids': [str(s_python)]}
    stu.post('/student/profile', data={**profile_form, 'resume': (pdf(), 'cv1.pdf'), 'csrf_token': token(stu, '/student/profile')},
             content_type='multipart/form-data')
    stu.post('/student/profile', data={**profile_form, 'resume': (BytesIO(b'not a pdf'), 'cv.txt'), 'csrf_token': token(stu, '/student/profile')},
             content_type='multipart/form-data')
    stu.post('/student/profile', data={**profile_form, 'resume': (BytesIO(b'%PDF-1.4 fake'), 'fake.pdf'), 'csrf_token': token(stu, '/student/profile')},
             content_type='multipart/form-data')
    resumes = sql('SELECT * FROM resumes WHERE student_id=%s', (st['student_id'],))
    check('FR-09', 'valid PDF stored, invalid ones rejected', len(resumes) == 1 and resumes[0]['file_name'] == 'cv1.pdf', len(resumes))
    r = stu.post('/student/profile', data={**profile_form, 'resume': (BytesIO(b'%PDF-' + b'0' * (5 * 1024 * 1024 + 10)), 'big.pdf'),
                                           'csrf_token': token(stu, '/student/profile')}, content_type='multipart/form-data')
    check('FR-09', '>5 MB rejected', len(sql('SELECT 1 FROM resumes WHERE student_id=%s', (st['student_id'],))) == 1, r.status_code)
    resume1 = resumes[0]['resume_id']
    r = stu.get(f'/resume/{resume1}')
    check('FR-09', 'owner can open résumé', r.status_code == 200 and r.mimetype == 'application/pdf')
    check('FR-09', 'other student cannot open résumé', stu2.get(f'/resume/{resume1}').status_code == 404)

    # ---------- FR-08 apply ----------
    r = stu.post(f"/opportunities/{L1['listing_id']}/apply", data={'confirm': 'yes', 'resume_id': str(resume1), 'csrf_token': token(stu, '/opportunities')})
    A1 = sql('SELECT * FROM applications WHERE student_id=%s AND listing_id=%s', (st['student_id'], L1['listing_id']), one=True)
    check('FR-08', 'application Submitted with résumé ref', A1 and A1['status'] == 'Submitted' and A1['resume_id'] == resume1)
    check('FR-17', 'new application in New Applicants', A1 and A1['review_group'] == 'New Applicants')
    r = stu.post(f"/opportunities/{L1['listing_id']}/apply", data={'confirm': 'yes', 'resume_id': str(resume1), 'csrf_token': token(stu, '/opportunities')})
    check('FR-08', 'duplicate application blocked', len(sql('SELECT 1 FROM applications WHERE student_id=%s AND listing_id=%s', (st['student_id'], L1['listing_id']))) == 1)
    expired = sql("SELECT listing_id FROM job_listings WHERE status='Published' AND deadline<CURDATE() LIMIT 1", one=True)
    if expired:
        check('FR-08', 'expired listing rejects apply', stu.get(f"/opportunities/{expired['listing_id']}/apply").status_code == 404)
    stu.post(f"/opportunities/{L2['listing_id']}/apply", data={'confirm': 'yes', 'resume_id': str(resume1), 'csrf_token': token(stu, '/opportunities')})
    A2 = sql('SELECT * FROM applications WHERE student_id=%s AND listing_id=%s', (st['student_id'], L2['listing_id']), one=True)
    stu.post(f"/opportunities/{L3['listing_id']}/apply", data={'confirm': 'yes', 'resume_id': str(resume1), 'csrf_token': token(stu, '/opportunities')})
    A3 = sql('SELECT * FROM applications WHERE student_id=%s AND listing_id=%s', (st['student_id'], L3['listing_id']), one=True)
    # FR-09 replacement keeps the old reference
    stu.post('/student/profile', data={**profile_form, 'resume': (pdf(), 'cv2.pdf'), 'csrf_token': token(stu, '/student/profile')},
             content_type='multipart/form-data')
    A1b = sql('SELECT resume_id FROM applications WHERE application_id=%s', (A1['application_id'],), one=True)
    check('FR-09', 'replacing résumé keeps submitted reference', A1b['resume_id'] == resume1 and len(sql('SELECT 1 FROM resumes WHERE student_id=%s', (st['student_id'],))) == 2)

    # ---------- FR-14 recruiter notification ----------
    notes = sql('SELECT message FROM notifications WHERE user_id=%s', (users['rec'],))
    check('FR-14', 'recruiter notified of new applications', len(notes) >= 3)
    check('FR-14', 'new-application notification names the listing id', any(f"#{L1['listing_id']}" in n['message'] for n in notes), notes[:1])

    # ---------- FR-11 applicants ----------
    page = text(rec.get(f"/recruiter/applicants/{L1['listing_id']}"))
    check('FR-11', 'board lists applicant', 'Probe stu' in page and 'Zewail City' in page)
    check('FR-11', 'recruiter can open submitted résumé', rec.get(f'/resume/{resume1}').status_code == 200)
    check('FR-11', 'other recruiter cannot open résumé', rec2.get(f'/resume/{resume1}').status_code == 404)
    check('FR-11', 'other recruiter cannot open board', rec2.get(f"/recruiter/applicants/{L1['listing_id']}").status_code == 404)
    check('FR-11', 'other recruiter cannot open application', rec2.get(f"/recruiter/applications/{A1['application_id']}").status_code == 404)
    page = text(rec.get(f"/recruiter/applicants/{L1['listing_id']}?status=Rejected"))
    check('FR-11', 'status filter excludes non-matching', 'Probe stu' not in page)

    # ---------- FR-12 decisions ----------
    def set_status(app_id, status, client=rec):
        client.post(f'/recruiter/applications/{app_id}', data={'action': 'status', 'status': status, 'csrf_token': token(client, '/recruiter')})
        return sql('SELECT status FROM applications WHERE application_id=%s', (app_id,), one=True)['status']
    check('FR-12', 'Submitted -> Accepted rejected', set_status(A1['application_id'], 'Accepted') == 'Submitted')
    check('FR-12', 'direct Interview Scheduled rejected', set_status(A1['application_id'], 'Interview Scheduled') == 'Submitted')
    check('FR-12', 'other recruiter cannot change status', set_status(A1['application_id'], 'Under Review', rec2) == 'Submitted')
    check('FR-12', 'Submitted -> Under Review', set_status(A1['application_id'], 'Under Review') == 'Under Review')
    check('FR-12', 'Under Review -> Shortlisted', set_status(A1['application_id'], 'Shortlisted') == 'Shortlisted')
    stu_notes = sql('SELECT message FROM notifications WHERE user_id=%s', (users['stu'],))
    check('FR-14', 'student notified of status change', any('Shortlisted' in n['message'] for n in stu_notes))

    # ---------- FR-17 board groups ----------
    rec.post(f"/recruiter/applications/{A1['application_id']}", data={'action': 'group', 'review_group': 'Final Candidates', 'csrf_token': token(rec, '/recruiter')})
    row = sql('SELECT status,review_group FROM applications WHERE application_id=%s', (A1['application_id'],), one=True)
    check('FR-17', 'move group without status change', row['review_group'] == 'Final Candidates' and row['status'] == 'Shortlisted')
    rec.post(f"/recruiter/applications/{A1['application_id']}", data={'action': 'group', 'review_group': 'Hacked', 'csrf_token': token(rec, '/recruiter')})
    check('FR-17', 'invalid group rejected', sql('SELECT review_group FROM applications WHERE application_id=%s', (A1['application_id'],), one=True)['review_group'] == 'Final Candidates')
    page = text(rec.get(f"/recruiter/applicants/{L1['listing_id']}"))
    for g in ('New Applicants', 'Under Evaluation', 'Shortlisted', 'Final Candidates'):
        check('FR-17', f'board shows group {g}', g in page)

    # ---------- FR-19 notes and feedback ----------
    rec.post(f"/recruiter/applications/{A1['application_id']}", data={'action': 'note', 'note': f'PRIVATE-{tag}', 'csrf_token': token(rec, '/recruiter')})
    rec.post(f"/recruiter/applications/{A1['application_id']}", data={'action': 'feedback', 'feedback': f'FEEDBACK-{tag}', 'csrf_token': token(rec, '/recruiter')})
    rec2.post(f"/recruiter/applications/{A1['application_id']}", data={'action': 'note', 'note': f'INTRUDER-{tag}', 'csrf_token': token(rec2, '/recruiter')})
    my = text(stu.get('/my-applications'))
    check('FR-19', 'student sees feedback', f'FEEDBACK-{tag}' in my)
    check('FR-19', 'student never sees private note', f'PRIVATE-{tag}' not in my and f'PRIVATE-{tag}' not in text(stu.get('/student')))
    check('FR-19', 'recruiter sees note', f'PRIVATE-{tag}' in text(rec.get(f"/recruiter/applications/{A1['application_id']}")))
    check('FR-19', 'other recruiter cannot add note', not sql('SELECT 1 FROM evaluation_notes WHERE content=%s', (f'INTRUDER-{tag}',)))
    rec.post(f"/recruiter/applications/{A1['application_id']}", data={'action': 'note', 'note': 'x' * 2001, 'csrf_token': token(rec, '/recruiter')})
    check('FR-19', 'over-long note rejected', not sql('SELECT 1 FROM evaluation_notes WHERE application_id=%s AND CHAR_LENGTH(content)>2000', (A1['application_id'],)))

    # ---------- FR-13 interviews ----------
    when = (datetime.now() + timedelta(days=3)).replace(second=0, microsecond=0)
    r = rec.post(f"/recruiter/applications/{A1['application_id']}/interview", data={'date_time': when.strftime('%Y-%m-%dT%H:%M'), 'format': 'Online',
                 'location_or_link': 'https://meet.example/probe', 'csrf_token': token(rec, '/recruiter')})
    row = sql('SELECT a.status,i.* FROM applications a JOIN interviews i USING(application_id) WHERE application_id=%s', (A1['application_id'],), one=True)
    check('FR-13', 'schedule -> Interview Scheduled', row and row['status'] == 'Interview Scheduled' and row['date_time'] == when)
    r = rec.post(f"/recruiter/applications/{A1['application_id']}/interview", data={'date_time': (when + timedelta(days=1)).strftime('%Y-%m-%dT%H:%M'),
                 'format': 'On-site', 'location_or_link': 'Room 1', 'csrf_token': token(rec, '/recruiter')})
    rows = sql('SELECT * FROM interviews WHERE application_id=%s', (A1['application_id'],))
    check('FR-13', 'update modifies same record', len(rows) == 1 and rows[0]['format'] == 'On-site')
    r = rec.post(f"/recruiter/applications/{A1['application_id']}/interview", data={'date_time': '2020-01-01T10:00', 'format': 'Online',
                 'location_or_link': 'x', 'csrf_token': token(rec, '/recruiter')})
    check('FR-13', 'past date rejected', sql('SELECT format FROM interviews WHERE application_id=%s', (A1['application_id'],), one=True)['format'] == 'On-site')
    r = rec.get(f"/recruiter/applications/{A2['application_id']}/interview")
    check('FR-13', 'non-shortlisted cannot be scheduled', r.status_code == 302)
    my = text(stu.get('/my-applications'))
    check('FR-13', 'student sees interview details', 'Room 1' in my and 'On-site' in my)
    check('FR-14', 'student notified of interview', any('Interview' in n['message'] for n in sql('SELECT message FROM notifications WHERE user_id=%s', (users['stu'],))))
    check('FR-12', 'Interview Scheduled -> Accepted', set_status(A1['application_id'], 'Accepted') == 'Accepted')
    check('FR-12', 'Accepted is terminal', set_status(A1['application_id'], 'Rejected') == 'Accepted')

    # ---------- FR-10 tracking ----------
    my = text(stu.get('/my-applications'))
    check('FR-10', 'my applications shows statuses + dates', 'Accepted' in my and str(A1['submitted_at'].date()) in my)
    check('FR-10', 'my applications shows last status update', 'Last updated' in my or 'Updated' in my)
    check('FR-10', 'other student sees none of these', base['title'] not in text(stu2.get('/my-applications')))

    # ---------- FR-18 withdrawal ----------
    r = stu.post(f"/my-applications/{A2['application_id']}/withdraw", data={'csrf_token': token(stu, '/my-applications')})
    check('FR-18', 'withdraw Submitted', sql('SELECT status FROM applications WHERE application_id=%s', (A2['application_id'],), one=True)['status'] == 'Withdrawn')
    check('FR-18', 'withdrawn kept in history', b2['title'] in text(stu.get('/my-applications')))
    stu.post(f"/my-applications/{A1['application_id']}/withdraw", data={'csrf_token': token(stu, '/my-applications')})
    check('FR-18', 'cannot withdraw Accepted', sql('SELECT status FROM applications WHERE application_id=%s', (A1['application_id'],), one=True)['status'] == 'Accepted')
    stu2.post(f"/my-applications/{A3['application_id']}/withdraw", data={'csrf_token': token(stu2, '/my-applications')})
    check('FR-18', "cannot withdraw someone else's", sql('SELECT status FROM applications WHERE application_id=%s', (A3['application_id'],), one=True)['status'] == 'Submitted')
    check('FR-14', 'recruiter notified of withdrawal', any('withdrawn' in n['message'] for n in sql('SELECT message FROM notifications WHERE user_id=%s', (users['rec'],))))
    check('FR-12', 'Withdrawn is terminal', set_status(A2['application_id'], 'Under Review') == 'Withdrawn')

    # ---------- FR-05 close + FR-15 closed favorite ----------
    rec.post(f"/recruiter/listings/{L3['listing_id']}/close", data={'csrf_token': token(rec, '/recruiter/listings')})
    check('FR-05', 'close listing', sql('SELECT status FROM job_listings WHERE listing_id=%s', (L3['listing_id'],), one=True)['status'] == 'Closed')
    check('FR-05', 'closed listing hidden from search', b3['title'] not in text(stu.get(f'/opportunities?q={tag}')))
    check('FR-05', 'closed listing rejects apply', stu2.get(f"/opportunities/{L3['listing_id']}/apply").status_code == 404)
    page = text(stu.get('/favorites'))
    check('FR-15', 'closed favorite flagged', page.count('Closed or expired') == 1, f"count={page.count('Closed or expired')}")
    r = rec.post(f"/recruiter/listings/{L3['listing_id']}/edit", data={**b3, 'action': 'publish', 'csrf_token': token(rec, '/recruiter/listings')})
    check('FR-05', 'closed listing cannot be re-published via edit', sql('SELECT status FROM job_listings WHERE listing_id=%s', (L3['listing_id'],), one=True)['status'] == 'Closed')

    # ---------- FR-14 view + mark read ----------
    nid = sql('SELECT notification_id FROM notifications WHERE user_id=%s ORDER BY notification_id LIMIT 1', (users['stu'],), one=True)['notification_id']
    page = text(stu.get('/notifications'))
    check('FR-14', 'notifications page lists messages', 'Shortlisted' in page)
    rec2.post(f'/notifications/{nid}/read', data={'csrf_token': token(rec2, '/notifications')})
    check('FR-14', "cannot mark another user's notification", not sql('SELECT is_read FROM notifications WHERE notification_id=%s', (nid,), one=True)['is_read'])
    stu.post(f'/notifications/{nid}/read', data={'csrf_token': token(stu, '/notifications')})
    check('FR-14', 'mark own notification read', sql('SELECT is_read FROM notifications WHERE notification_id=%s', (nid,), one=True)['is_read'])

    # ---------- navigation / access ----------
    page = text(rec.get('/recruiter'))
    check('NAV', 'recruiter nav has no student-only Opportunities link', 'href="/opportunities"' not in page)
    check('RBAC', 'recruiter cannot open student routes', rec.get('/my-applications').status_code == 302)
    check('RBAC', 'student cannot open recruiter routes', stu.get('/recruiter/listings').status_code == 302)
finally:
    ids = [v for v in users.values() if v]
    with app.app_context():
        conn = Database.get_connection(); cur = conn.cursor()
        try:
            cur.execute('SELECT DATABASE()'); assert cur.fetchone()[0] == 'internship_career_portal_test'
            for lid in created_listings:
                cur.execute('DELETE FROM evaluation_notes WHERE application_id IN (SELECT application_id FROM applications WHERE listing_id=%s)', (lid,))
                cur.execute('DELETE FROM interviews WHERE application_id IN (SELECT application_id FROM applications WHERE listing_id=%s)', (lid,))
                cur.execute('DELETE FROM applications WHERE listing_id=%s', (lid,))
                cur.execute('DELETE FROM favorites WHERE listing_id=%s', (lid,))
                cur.execute('DELETE FROM listing_skills WHERE listing_id=%s', (lid,))
                cur.execute('DELETE FROM job_listings WHERE listing_id=%s', (lid,))
            for uid in ids:
                cur.execute('DELETE FROM favorites WHERE student_id IN (SELECT student_id FROM students WHERE user_id=%s)', (uid,))
                cur.execute('DELETE FROM notifications WHERE user_id=%s', (uid,))
                cur.execute('DELETE FROM student_skills WHERE student_id IN (SELECT student_id FROM students WHERE user_id=%s)', (uid,))
                cur.execute('DELETE FROM resumes WHERE student_id IN (SELECT student_id FROM students WHERE user_id=%s)', (uid,))
                cur.execute('DELETE FROM students WHERE user_id=%s', (uid,))
                cur.execute('DELETE FROM recruiters WHERE user_id=%s', (uid,))
                cur.execute('DELETE FROM users WHERE user_id=%s', (uid,))
            conn.commit()
            cur.execute("SELECT COUNT(*) FROM users WHERE email LIKE %s", (f'probe.%.{tag}@example.test',))
            left = cur.fetchone()[0]
        finally:
            cur.close(); conn.close()
    import shutil; shutil.rmtree(UPLOADS, ignore_errors=True)
    fails = [r for r in results if not r[2]]
    print(f'\n{len(results) - len(fails)} passed, {len(fails)} failed; leftover probe users: {left}')
    sys.exit(1 if fails or left else 0)
