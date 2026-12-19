"""Automated exploratory walk-through of the two NFR-03 tasks (developer testing).

    python tests/nfr/nfr03_walkthrough.py [--base-url http://localhost:8000] [--out docs/nfr/evidence/nfr03_automated]

This is NOT a usability test and its result is NOT a participant: a script that
knows the portal cannot be a first-time user. It checks that each NFR-03 task can
be completed through the visible interface alone (links, buttons and field labels
as a user sees them), counts the steps, and records the messages and dead ends a
first-time user would meet. NFR-03 itself is verified only by the moderated
sessions in docs/nfr/nfr03_usability_protocol.md.

Needs a running portal with the demo data (ICP_LOAD_DEMO_DATA=true) and Playwright
with Google Chrome (tests/nfr/requirements-nfr.txt). It registers fresh accounts,
so it never touches the demo accounts the sessions use.
"""
import argparse
import datetime
import json
import pathlib
import time

from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parents[2]
RESUME_LABEL = 'Upload or replace résumé (PDF, up to 5 MB). Earlier applications keep their selected résumé.'


def notices(page):
    return [t.strip() for t in page.locator('main .notice').all_inner_texts() if t.strip()]


class Task:
    """Records each step: what was done, where the user landed, and what the page said."""

    def __init__(self, page, base, prefix, out):
        self.page, self.base, self.prefix, self.out = page, base, prefix, out
        self.steps, self.started = [], time.monotonic()

    def step(self, action, do=None, shot=False):
        if do:
            do()
        self.page.wait_for_load_state()
        heading = self.page.locator('h1')
        record = {'n': len(self.steps) + 1, 'action': action, 'url': self.page.url.replace(self.base, ''),
                  'heading': heading.first.inner_text() if heading.count() else '',
                  'messages': notices(self.page), 'elapsed_s': round(time.monotonic() - self.started, 2)}
        if shot:
            record['screenshot'] = f'{self.prefix}_{record["n"]:02d}.png'
            self.page.screenshot(path=str(self.out / record['screenshot']), full_page=True)
        self.steps.append(record)
        print(f'  {self.prefix} {record["n"]:>2}. {action} -> {record["url"]} {record["messages"] or ""}')


def register(page, base, name, email, password, role, company=''):
    page.goto(base + '/register')
    page.get_by_label('Full name').fill(name)
    page.get_by_label('Email').fill(email)
    page.get_by_label('Password (at least 8 characters)').fill(password)
    page.get_by_label('Account type').select_option(role)
    if company:
        page.get_by_label('Company name (recruiters)').fill(company)
    page.get_by_role('button', name='Create account').click()
    page.wait_for_load_state()
    page.context.clear_cookies()


def log_in(page, email, password):
    page.get_by_label('Email').fill(email)
    page.get_by_label('Password').fill(password)
    page.get_by_role('button', name='Log in').click()


def student_task(browser, base, out, cv, stamp):
    """Search for an opportunity and submit an application, starting from a new account."""
    page = browser.new_page(viewport={'width': 1280, 'height': 800})
    email, password = f'auto.student.{stamp}@example.test', 'AutoStudent123!'
    register(page, base, 'Automated Student', email, password, 'Student')
    page.goto(base + '/login')
    t = Task(page, base, 'student', out)
    search = lambda: (page.get_by_label('Search').fill('data'), page.get_by_role('button', name='Search').click())
    t.step('Open the login page', shot=True)
    t.step('Log in', lambda: log_in(page, email, password), shot=True)
    t.step('Click "Browse opportunities" on the dashboard', lambda: page.get_by_role('link', name='Browse opportunities').click())
    t.step('Type "data" in Search and press Search', search, shot=True)
    results = page.locator('main h2').all_inner_texts()
    t.step('Open "Data Science Internship"', lambda: page.get_by_role('link', name='Data Science Internship').first.click(), shot=True)
    t.step('Click "Apply"', lambda: page.get_by_role('link', name='Apply', exact=True).click(), shot=True)
    if '/profile' in page.url:        # a new student has no résumé yet
        t.step('Choose my-cv.pdf under "Upload or replace résumé" and press "Save profile"',
               lambda: (page.get_by_label(RESUME_LABEL).set_input_files(str(cv)),
                        page.get_by_role('button', name='Save profile').click()), shot=True)
        t.step('Click "Opportunities" in the menu', lambda: page.get_by_role('link', name='Opportunities', exact=True).click())
        t.step('Type "data" in Search and press Search again', search)
        t.step('Open "Data Science Internship" again', lambda: page.get_by_role('link', name='Data Science Internship').first.click())
        t.step('Click "Apply" again', lambda: page.get_by_role('link', name='Apply', exact=True).click(), shot=True)
    t.step('Press "Confirm application"', lambda: page.get_by_role('button', name='Confirm application').click(), shot=True)
    t.step('Click "My applications" in the menu', lambda: page.get_by_role('link', name='My applications').click(), shot=True)
    table = page.locator('main').inner_text()
    met = 'Data Science Internship' in table and 'Submitted' in table
    # Probe: does the listing still offer "Apply" after the student has applied?
    page.get_by_role('link', name='Opportunities', exact=True).click()
    page.get_by_role('link', name='Data Science Internship').first.click()
    page.wait_for_load_state()
    apply_after = page.get_by_role('link', name='Apply', exact=True).count() > 0
    page.close()
    return {'success_criterion': 'an application for a published listing is listed on "My applications" with status Submitted',
            'met': met, 'search_results_for_data': results, 'steps': t.steps, 'step_count': len(t.steps),
            'apply_offered_again_after_applying': apply_after}, (email, password)


def recruiter_task(browser, base, out, stamp, student_login):
    """Create and publish an opportunity listing, starting from a new recruiter account."""
    page = browser.new_page(viewport={'width': 1280, 'height': 800})
    email, password = f'auto.recruiter.{stamp}@example.test', 'AutoRecruit123!'
    register(page, base, 'Automated Recruiter', email, password, 'Recruiter', 'Automated Test Company')
    page.goto(base + '/login')
    t = Task(page, base, 'recruiter', out)
    title = 'Junior Web Developer'
    deadline = (datetime.date.today() + datetime.timedelta(days=30)).isoformat()

    def fill(listing_title, listing_deadline):
        page.get_by_label('Title').fill(listing_title)
        page.get_by_label('Opportunity Type').select_option('Internship')
        page.get_by_label('Location').fill('Cairo')
        page.get_by_label('Work Mode').select_option('Remote')
        page.get_by_label('Application Deadline').fill(listing_deadline)
        page.get_by_label('Description').fill('Build and test pages of our web app with the team.')
        page.get_by_label('Requirements').fill('HTML, CSS and some JavaScript.')
        page.get_by_label('HTML', exact=True).check()

    t.step('Open the login page')
    t.step('Log in', lambda: log_in(page, email, password), shot=True)
    t.step('Click "Create listing" on the dashboard', lambda: page.get_by_role('link', name='Create listing').click(), shot=True)
    t.step('Fill in the form: title, Internship, location, Remote, deadline in 30 days, description, requirements, one skill',
           lambda: fill(title, deadline), shot=True)
    t.step('Press "Save and Publish"', lambda: page.get_by_role('button', name='Save and Publish').first.click(), shot=True)
    row = page.locator('article', has_text=title)
    row_text = row.first.inner_text() if row.count() else ''
    met = 'Published' in row_text
    # Probe: a deadline in the past, a likely first-time mistake.
    page.goto(base + '/recruiter/listings/new')
    fill('Past deadline probe', (datetime.date.today() - datetime.timedelta(days=1)).isoformat())
    page.get_by_role('button', name='Save and Publish').first.click()
    page.wait_for_load_state()
    past_deadline = {'url': page.url.replace(base, ''), 'messages': notices(page)}
    page.screenshot(path=str(out / 'probe_past_deadline.png'), full_page=True)
    # Probe: can a student now find the published listing?
    page.context.clear_cookies()
    page.goto(base + '/login')
    log_in(page, *student_login)
    page.wait_for_load_state()
    page.goto(base + '/opportunities?q=' + title.replace(' ', '+'))
    visible = title in page.locator('main').inner_text()
    page.close()
    return {'success_criterion': 'the listing is shown as Published in the recruiter\'s listings',
            'met': met, 'listing_row_text': ' '.join(row_text.split()), 'steps': t.steps, 'step_count': len(t.steps),
            'probe_past_deadline': past_deadline, 'probe_listing_found_by_student_search': visible}


def invalid_upload_probe(browser, base, out, stamp):
    """Probe: what a student sees after choosing a file that is not a PDF."""
    page = browser.new_page(viewport={'width': 1280, 'height': 800})
    email, password = f'auto.probe.{stamp}@example.test', 'AutoProbe123!'
    register(page, base, 'Automated Probe', email, password, 'Student')
    page.goto(base + '/login')
    log_in(page, email, password)
    page.wait_for_load_state()
    page.get_by_role('link', name='My profile').click()
    fake = out / '_not_a_pdf.pdf'
    fake.write_text('this is a text file, not a PDF\n')
    page.get_by_label(RESUME_LABEL).set_input_files(str(fake))
    page.get_by_role('button', name='Save profile').click()
    page.wait_for_load_state()
    fake.unlink()
    result = {'file': 'a text file named *.pdf', 'messages': notices(page)}
    page.screenshot(path=str(out / 'probe_invalid_pdf.png'))
    page.close()
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--base-url', default='http://localhost:8000')
    parser.add_argument('--out', default=str(ROOT / 'docs' / 'nfr' / 'evidence' / 'nfr03_automated'))
    args = parser.parse_args()
    base, out = args.base_url.rstrip('/'), pathlib.Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    stamp = datetime.datetime.now().strftime('%Y%m%d%H%M%S')
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel='chrome')
        cv = out / 'my-cv.pdf'
        page = browser.new_page()
        page.set_content('<h1>My CV</h1><p>Test résumé for the automated NFR-03 walk-through.</p>')
        page.pdf(path=str(cv))
        page.close()
        print('Student task')
        student, student_login = student_task(browser, base, out, cv, stamp)
        print('Recruiter task')
        recruiter = recruiter_task(browser, base, out, stamp, student_login)
        probe = invalid_upload_probe(browser, base, out, stamp)
        version = browser.version
        browser.close()
    cv.unlink()
    log = {'kind': 'automated exploratory walk-through by the developers; not a usability participant',
           'run_at': datetime.datetime.now().isoformat(timespec='seconds'), 'base_url': base,
           'browser': f'Google Chrome {version} (Playwright, headless), 1280x800',
           'student_task': student, 'recruiter_task': recruiter, 'probe_invalid_pdf_upload': probe}
    (out / 'walkthrough.json').write_text(json.dumps(log, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
    print(f'Student task completed: {student["met"]} in {student["step_count"]} steps; '
          f'recruiter task completed: {recruiter["met"]} in {recruiter["step_count"]} steps. Log: {out / "walkthrough.json"}')
    return 0 if student['met'] and recruiter['met'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
