"""End-to-end HTTP journey against a running ICP deployment (Docker or local).

Drives the real app over HTTP the way a browser does (sessions, CSRF tokens,
multipart uploads, redirects) across the main FRs of both roles. Needs the demo
accounts from deployment/db/seed.sql (Docker: ICP_LOAD_DEMO_DATA=true).

    python tests/e2e/http_journey.py --base http://127.0.0.1:8000
    python tests/e2e/http_journey.py --base http://127.0.0.1:8000 --phase after-restart

Over HTTPS (docker-compose.tls.yml), pass the proxy's CA so certificates are checked:

    python tests/e2e/http_journey.py --base https://localhost:8443 --cafile caddy-root.crt

"full" stores what it created in --state; "after-restart" checks that it is still
there (MySQL and résumé volumes survived `docker compose down` + `up`).
Writes only through the app. Exit status 0 only if every check passed.
"""
import argparse
import http.cookiejar
import io
import json
import re
import ssl
import sys
import urllib.error
import urllib.parse
import urllib.request
import uuid
from datetime import date, datetime, timedelta

STUDENT = ('student.amira@example.test', 'StudentTest123!')
RECRUITER = ('recruiter.nour@example.test', 'RecruiterTest123!')
results = []


def check(description, ok, detail=''):
    results.append(bool(ok))
    print(f"{'PASS' if ok else 'FAIL'}  {description}" + (f'  [{detail}]' if not ok and detail != '' else ''))


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


class Browser:
    def __init__(self, base, context):
        self.base = base
        self.jar = http.cookiejar.CookieJar()
        handlers = [urllib.request.HTTPCookieProcessor(self.jar), NoRedirect]
        if context:
            handlers.append(urllib.request.HTTPSHandler(context=context))
        self.opener = urllib.request.build_opener(*handlers)

    def request(self, method, path, data=None, files=None):
        headers, body = {}, None
        if files:
            boundary = uuid.uuid4().hex
            buf = io.BytesIO()
            for key, value in (data or {}).items():
                buf.write(f'--{boundary}\r\nContent-Disposition: form-data; name="{key}"\r\n\r\n{value}\r\n'.encode())
            for key, (filename, content) in files.items():
                buf.write(f'--{boundary}\r\nContent-Disposition: form-data; name="{key}"; filename="{filename}"\r\n'
                          'Content-Type: application/pdf\r\n\r\n'.encode() + content + b'\r\n')
            buf.write(f'--{boundary}--\r\n'.encode())
            body = buf.getvalue()
            headers['Content-Type'] = f'multipart/form-data; boundary={boundary}'
        elif data is not None:
            body = urllib.parse.urlencode(data, doseq=True).encode()
            headers['Content-Type'] = 'application/x-www-form-urlencoded'
        req = urllib.request.Request(self.base + path, data=body, method=method, headers=headers)
        try:
            response = self.opener.open(req, timeout=20)
        except urllib.error.HTTPError as error:
            response = error
        return response.status, response.headers, response.read()

    def get(self, path):
        return self.request('GET', path)

    def token(self, path):
        _status, _headers, body = self.get(path)
        match = re.search(rb'name="csrf_token" value="([^"]+)"', body)
        return match.group(1).decode() if match else ''

    def post(self, path, data, token_from, files=None):
        return self.request('POST', path, {**data, 'csrf_token': self.token(token_from)}, files)

    def login(self, account):
        return self.post('/login', {'email': account[0], 'password': account[1]}, '/login')


def minimal_pdf():
    """A tiny valid one-page PDF with a correct cross-reference table."""
    objects = [b'<< /Type /Catalog /Pages 2 0 R >>', b'<< /Type /Pages /Kids [3 0 R] /Count 1 >>',
               b'<< /Type /Page /Parent 2 0 R /MediaBox [0 0 72 72] >>']
    out = io.BytesIO()
    out.write(b'%PDF-1.4\n')
    offsets = []
    for number, obj in enumerate(objects, 1):
        offsets.append(out.tell())
        out.write(f'{number} 0 obj\n'.encode() + obj + b'\nendobj\n')
    xref = out.tell()
    out.write(f'xref\n0 {len(objects) + 1}\n0000000000 65535 f \n'.encode())
    for offset in offsets:
        out.write(f'{offset:010d} 00000 n \n'.encode())
    out.write(f'trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n'.encode())
    return out.getvalue()


def full(new, state_file):
    tag = uuid.uuid4().hex[:6]
    status, headers, _ = new().get('/login')
    check('GET /login answers 200', status == 200)
    check('security headers (X-Frame-Options, nosniff, Referrer-Policy)', headers.get('X-Frame-Options') == 'DENY'
          and headers.get('X-Content-Type-Options') == 'nosniff' and headers.get('Referrer-Policy') == 'same-origin')
    status, headers, _ = new().get('/student')
    check('anonymous user is redirected to login', status == 302 and headers['Location'].endswith('/login'))
    check('static CSS served', new().get('/static/css/styles.css')[0] == 200)
    status, _h, _ = new().post('/login', {'email': STUDENT[0], 'password': 'wrong-password'}, '/login')
    check('FR-02 wrong password is refused', status == 200)
    status, _h, _ = new().request('POST', '/login', {'email': STUDENT[0], 'password': STUDENT[1]})
    check('POST without CSRF token is rejected', status == 400, status)

    # FR-05: recruiter creates a draft, cannot move a published listing back to draft, publishes.
    rec = new()
    status, headers, _ = rec.login(RECRUITER)
    check('FR-02 recruiter login lands on the recruiter dashboard', status == 302 and headers['Location'].endswith('/recruiter'))
    title = f'Journey Verified Intern {tag}'
    form = {'title': title, 'description': 'End-to-end check.', 'requirements': 'Python, SQL',
            'opportunity_type': 'Internship', 'location': 'Cairo', 'work_mode': 'Remote', 'duration': '3 months',
            'deadline': (date.today() + timedelta(days=15)).isoformat()}
    status, headers, _ = rec.post('/recruiter/listings/new', {**form, 'action': 'publish'}, '/recruiter/listings/new')
    check('FR-05 recruiter publishes a listing', status == 302 and headers['Location'].endswith('/recruiter/listings'), status)
    _s, _h, body = rec.get('/recruiter/listings')
    # Each listing row shows its title followed by its Edit link.
    listing_id = int(re.search(re.escape(title.encode()) + rb'</h2>.*?/recruiter/listings/(\d+)/edit', body, re.S).group(1))
    status, _h, body = rec.post(f'/recruiter/listings/{listing_id}/edit', {**form, 'action': 'draft'},
                                f'/recruiter/listings/{listing_id}/edit')
    check('FR-05 published listing cannot go back to Draft', status == 200 and b'cannot be moved back to Draft' in body, status)

    # Student: search, details, favorites, skill gap, résumé, apply.
    stu = new()
    status, headers, _ = stu.login(STUDENT)
    check('FR-02 student login lands on the student dashboard', status == 302 and headers['Location'].endswith('/student'))
    _s, _h, body = stu.get('/opportunities?q=' + urllib.parse.quote(tag))
    check('FR-06 keyword search finds the new listing', title.encode() in body)
    _s, _h, body = stu.get('/opportunities?type=Internship&work_mode=Remote&location=Cairo&sort=deadline')
    check('FR-07 filters and sort keep the matching listing', title.encode() in body)
    _s, _h, body = stu.get(f'/opportunities/{listing_id}')
    check('FR-20 details page shows requirements and contact', b'Python, SQL' in body and b'Contact' in body)
    stu.post(f'/opportunities/{listing_id}/favorite', {}, f'/opportunities/{listing_id}')
    _s, _h, body = stu.get('/favorites')
    check('FR-15 listing saved to favorites', title.encode() in body)
    status, _h, body = stu.get(f'/opportunities/{listing_id}/skill-gap')
    check('FR-16 skill gap analysis page answers', status == 200 and b'skill' in body.lower(), status)

    pdf = minimal_pdf()
    status, headers, _ = stu.post('/my-applications/resume', {}, '/my-applications',
                                  files={'resume': (f'cv-{tag}.pdf', pdf)})
    check('FR-09 résumé uploaded from My applications', status == 302 and headers['Location'].endswith('/my-applications'))
    _s, _h, body = stu.get('/my-applications')
    resume_match = re.search(rb'/resume/(\d+)">' + re.escape(f'cv-{tag}.pdf'.encode()), body)
    check('FR-09 new résumé listed as latest', bool(resume_match))
    resume_id = int(resume_match.group(1)) if resume_match else 0
    status, _h, served = stu.get(f'/resume/{resume_id}')
    check('FR-09 résumé served back to its owner', status == 200 and served == pdf, status)
    status, headers, _ = stu.post(f'/opportunities/{listing_id}/apply', {'confirm': 'yes', 'resume_id': str(resume_id)},
                                  f'/opportunities/{listing_id}/apply')
    check('FR-08 student applies', status == 302 and headers['Location'].endswith('/my-applications'), status)
    status, _h, body = stu.get(f'/opportunities/{listing_id}/apply')
    check('FR-08 duplicate application refused', status == 302)
    _s, _h, body = stu.get('/my-applications')
    check('FR-10 application tracked as Submitted', title.encode() in body and b'Submitted' in body)

    # Recruiter side: board, decisions, notes, feedback, interview.
    _s, _h, body = rec.get(f'/recruiter/applicants/{listing_id}')
    check('FR-11/17 applicant appears on the board under New Applicants', b'New Applicants' in body and b'/recruiter/applications/' in body)
    application_id = int(re.search(rb'/recruiter/applications/(\d+)', body).group(1))
    review = f'/recruiter/applications/{application_id}'
    status, _h, pdf_seen = rec.get(f'/resume/{resume_id}')
    check('FR-11 recruiter opens the applicant résumé', status == 200 and pdf_seen == pdf)
    rec.post(review, {'action': 'group', 'review_group': 'Under Evaluation'}, review)
    rec.post(review, {'action': 'status', 'status': 'Shortlisted'}, review)
    rec.post(review, {'action': 'note', 'note': f'private-note-{tag}'}, review)
    rec.post(review, {'action': 'feedback', 'feedback': f'Strong application {tag}'}, review)
    _s, _h, body = rec.get(review)
    check('FR-12/17/19 status, group and private note saved', b'Shortlisted' in body and b'Under Evaluation' in body
          and f'private-note-{tag}'.encode() in body)
    when = (datetime.now() + timedelta(days=3)).strftime('%Y-%m-%dT10:00')
    status, _h, _ = rec.post(f'{review}/interview', {'date_time': when, 'format': 'Online',
                                                     'location_or_link': 'https://meet.example.test/icp'}, f'{review}/interview')
    check('FR-13 interview scheduled', status == 302, status)
    _s, _h, body = stu.get('/my-applications')
    check('FR-13/19 student sees interview and feedback', b'Interview Scheduled' in body and b'Interview:' in body
          and f'Strong application {tag}'.encode() in body)
    check('FR-19 private note never shown to the student', f'private-note-{tag}'.encode() not in body)
    _s, _h, body = stu.get('/notifications')
    check('FR-14 student notified of the status change and interview', b'Shortlisted' in body and b'nterview' in body)

    # Access control between roles.
    check('NFR-02 student cannot open recruiter pages', stu.get(review)[0] in (302, 403, 404))
    check('NFR-02 recruiter cannot open student pages', rec.get('/my-applications')[0] in (302, 403, 404))

    # FR-05 close: the listing leaves search.
    rec.post(f'/recruiter/listings/{listing_id}/close', {}, '/recruiter/listings')
    _s, _h, body = stu.get('/opportunities?q=' + urllib.parse.quote(tag))
    check('FR-05 closed listing leaves the student search', title.encode() not in body)

    with open(state_file, 'w', encoding='utf-8') as handle:
        json.dump({'title': title, 'resume_id': resume_id, 'pdf_len': len(pdf)}, handle)


def after_restart(new, state_file):
    with open(state_file, encoding='utf-8') as handle:
        state = json.load(handle)
    stu = new()
    status, _h, _ = stu.login(STUDENT)
    check('login works after restart', status == 302)
    _s, _h, body = stu.get('/my-applications')
    check('application persisted across restart', state['title'].encode() in body)
    status, _h, pdf = stu.get(f"/resume/{state['resume_id']}")
    check('résumé file persisted in its volume', status == 200 and len(pdf) == state['pdf_len'], status)


def main():
    parser = argparse.ArgumentParser(description='ICP end-to-end HTTP journey')
    parser.add_argument('--base', default='http://127.0.0.1:8000')
    parser.add_argument('--phase', choices=('full', 'after-restart'), default='full')
    parser.add_argument('--state', default='http_journey_state.json')
    parser.add_argument('--cafile', help='CA certificate to verify an HTTPS --base')
    args = parser.parse_args()
    context = ssl.create_default_context(cafile=args.cafile) if args.cafile else None
    base = args.base.rstrip('/')

    def new():
        return Browser(base, context)

    (full if args.phase == 'full' else after_restart)(new, args.state)
    print(f'\n{sum(results)} passed, {len(results) - sum(results)} failed')
    sys.exit(0 if results and all(results) else 1)


if __name__ == '__main__':
    main()
