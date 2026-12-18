"""NFR-05 compatibility check: browsers and 360-pixel viewports.

For each browser engine, a student and a recruiter log in through the real
login form, then every main page is opened at 360x800 (and key pages at
1280x800). Each page must answer 200, show its heading, raise no JavaScript
errors and have no horizontal overflow (document width <= viewport width).
Full-page screenshots are saved as evidence.

Setup (development only, not part of the app's requirements):
    pip install -r tests/nfr/requirements-nfr.txt
    python -m playwright install chromium firefox webkit

Run against a stack with demo data (any URL; HTTPS with a private CA is fine):
    python tests/nfr/nfr05_browser_check.py --base https://localhost:8443 \
        --out docs/nfr/evidence/nfr05

Browsers: "chrome" uses the installed Google Chrome; "msedge" the installed
Microsoft Edge; "firefox" and "webkit" use Playwright's builds of those engines
(WebKit is the engine of Safari, but it is not the Safari app itself).
"""
import argparse
import json
import platform
import sys
from datetime import datetime, timezone
from pathlib import Path

from playwright.sync_api import sync_playwright

STUDENT = ('student.amira@example.test', 'StudentTest123!')
RECRUITER = ('recruiter.nour@example.test', 'RecruiterTest123!')
NARROW = {'width': 360, 'height': 800}
WIDE = {'width': 1280, 'height': 800}
WIDE_PAGES = {'login', 'student-opportunities', 'recruiter-board', 'recruiter-listing-form'}

OVERFLOW_JS = """() => {
  const doc = document.documentElement;
  const offenders = [...document.querySelectorAll('body *')]
    .filter(el => el.getBoundingClientRect().right > window.innerWidth + 1)
    .slice(0, 3).map(el => el.tagName.toLowerCase() + (el.className ? '.' + el.className : ''));
  return {scrollWidth: doc.scrollWidth, innerWidth: window.innerWidth, offenders};
}"""


def launch(playwright, name):
    if name in ('chrome', 'msedge'):
        return playwright.chromium.launch(channel=name)
    return getattr(playwright, name).launch()


def login(page, base, account):
    page.goto(base + '/login')
    page.fill('input[name="email"]', account[0])
    page.fill('input[name="password"]', account[1])
    page.click('form button[type="submit"], form button')
    page.wait_for_load_state('networkidle')


def first_link(page, base, path, href_prefix):
    page.goto(base + path)
    href = page.eval_on_selector(f'a[href^="{href_prefix}"]', 'a => a.getAttribute("href")')
    return href


def check_page(page, base, label, path, viewport, out_dir, browser, results, errors):
    page.set_viewport_size(viewport)
    errors.clear()
    response = page.goto(base + path)
    page.wait_for_load_state('networkidle')
    status = response.status if response else None
    heading = page.locator('h1').first
    heading_visible = heading.count() > 0 and heading.is_visible()
    overflow = page.evaluate(OVERFLOW_JS)
    no_overflow = overflow['scrollWidth'] <= overflow['innerWidth']
    shot = out_dir / f"{browser}_{viewport['width']}_{label}.jpg"
    page.screenshot(path=str(shot), full_page=True, type='jpeg', quality=55)
    passed = status == 200 and heading_visible and no_overflow and not errors
    results.append({
        'browser': browser, 'viewport': f"{viewport['width']}x{viewport['height']}", 'page': label,
        'path': path, 'status': status, 'heading_visible': heading_visible,
        'scroll_width': overflow['scrollWidth'], 'viewport_width': overflow['innerWidth'],
        'overflowing_elements': [] if no_overflow else overflow['offenders'],
        'js_errors': list(errors), 'screenshot': shot.name, 'passed': passed,
    })
    print(f"{'PASS' if passed else 'FAIL'}  {browser:8} {viewport['width']:>4}px  {label:28} "
          f"status={status} width={overflow['scrollWidth']}/{overflow['innerWidth']}"
          + (f" errors={errors}" if errors else ''))


def run_browser(playwright, name, base, out_dir, results):
    browser = launch(playwright, name)
    version = browser.version
    for role, account in (('student', STUDENT), ('recruiter', RECRUITER)):
        context = browser.new_context(ignore_https_errors=True, viewport=NARROW)
        page = context.new_page()
        errors = []
        page.on('pageerror', lambda error: errors.append(str(error)))
        if role == 'student':
            for label, path in (('login', '/login'), ('register', '/register')):
                check_page(page, base, label, path, NARROW, out_dir, name, results, errors)
                if label in WIDE_PAGES:
                    check_page(page, base, label, path, WIDE, out_dir, name, results, errors)
        login(page, base, account)
        if role == 'student':
            listing = first_link(page, base, '/opportunities', '/opportunities/')
            pages = [('student-dashboard', '/student'), ('student-opportunities', '/opportunities'),
                     ('student-search', '/opportunities?q=data&sort=deadline'),
                     ('student-listing-details', listing), ('student-skill-gap', listing + '/skill-gap'),
                     ('student-my-applications', '/my-applications'), ('student-favorites', '/favorites'),
                     ('student-notifications', '/notifications'), ('student-profile', '/student/profile')]
        else:
            board = first_link(page, base, '/recruiter/listings', '/recruiter/applicants/')
            application = first_link(page, base, board, '/recruiter/applications/')
            pages = [('recruiter-dashboard', '/recruiter'), ('recruiter-listings', '/recruiter/listings'),
                     ('recruiter-listing-form', '/recruiter/listings/new'), ('recruiter-board', board),
                     ('recruiter-review', application), ('recruiter-notifications', '/notifications'),
                     ('recruiter-profile', '/recruiter/profile')]
        for label, path in pages:
            check_page(page, base, label, path, NARROW, out_dir, name, results, errors)
            if label in WIDE_PAGES:
                check_page(page, base, label, path, WIDE, out_dir, name, results, errors)
        context.close()
    browser.close()
    return version


def main():
    parser = argparse.ArgumentParser(description='NFR-05 browser and 360 px check')
    parser.add_argument('--base', default='http://127.0.0.1:8000')
    parser.add_argument('--out', default='nfr05-evidence')
    parser.add_argument('--browsers', default='chrome,firefox,webkit')
    args = parser.parse_args()
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)

    results, versions, failures = [], {}, {}
    with sync_playwright() as playwright:
        for name in args.browsers.split(','):
            try:
                versions[name] = run_browser(playwright, name, args.base.rstrip('/'), out_dir, results)
            except Exception as error:  # browser not installed, etc.
                failures[name] = f'{type(error).__name__}: {str(error).splitlines()[0]}'
                print(f'ERROR {name}: {failures[name]}')

    summary = {
        'run_at_utc': datetime.now(timezone.utc).isoformat(timespec='seconds'),
        'base_url': args.base, 'client_host': f'{platform.system()} {platform.release()} {platform.machine()}',
        'browser_versions': versions, 'browsers_not_run': failures,
        'checks': len(results), 'failed': sum(not r['passed'] for r in results),
        'passed': bool(results) and all(r['passed'] for r in results) and not failures,
        'results': results,
    }
    (out_dir / 'nfr05_results.json').write_text(json.dumps(summary, indent=2) + '\n', encoding='utf-8')
    print(f"\n{summary['checks'] - summary['failed']} of {summary['checks']} page checks passed; "
          f"browsers: {versions}; not run: {failures or 'none'}")
    sys.exit(0 if summary['passed'] else 1)


if __name__ == '__main__':
    main()
