"""NFR-05 check in the real Apple Safari app, through safaridriver (macOS only).

Same pages and checks as nfr05_browser_check.py: a student and a recruiter log
in through the real login form, then 18 main pages are checked at 360 px wide
and 4 of them again at 1280 px. Each page must answer 200 (no redirect to the
login page), show its <h1>, raise no JavaScript error and be no wider than its
viewport. A screenshot of each check is saved as evidence. It uses the W3C
WebDriver protocol with the standard library, so nothing needs installing.

How a page is measured at 360 px: a Safari window cannot be made that narrow,
and the app sends "X-Frame-Options: DENY", so a page cannot simply be loaded
into a narrow iframe. Instead the page is fetched (same origin, with the
logged-in session) and rendered by Safari inside a same-origin `srcdoc`
iframe of exactly 360 x 800 (or 1280 x 800); its CSS media queries see that
width. A <base> tag keeps the page's own CSS and JS loading, and an error
listener placed before them records JavaScript errors.

One-time setup on the Mac (a person must do this; see docs/nfr/README.md):
  Safari > Settings > Advanced > "Show features for web developers", then
  Safari > Settings > Developer > "Allow remote automation".

Safari does not trust Caddy's private CA, so point it at the plain-HTTP stack
with demo data (ICP_LOAD_DEMO_DATA=true):
    python3 tests/nfr/nfr05_safari_check.py --base http://localhost:8000 \
        --out docs/nfr/evidence/nfr05
Do not click in the Safari window while it runs.
"""
import argparse
import base64
import json
import platform
import subprocess
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

STUDENT = ('student.amira@example.test', 'StudentTest123!')
RECRUITER = ('recruiter.nour@example.test', 'RecruiterTest123!')
NARROW, WIDE = 360, 1280
HEIGHT = 800
WIDE_PAGES = {'login', 'student-opportunities', 'recruiter-board', 'recruiter-listing-form'}
ELEMENT_KEY = 'element-6066-11e4-a52e-4f735466cecf'

# Fetches the page with the session cookie, renders it in a srcdoc iframe of
# the given width and measures it. Runs in a same-origin host page.
PROBE_JS = r"""
const [url, width, height, done] = arguments;
fetch(url, {credentials: 'same-origin'}).then(async (r) => {
  let html = await r.text();
  const probe = '<base href="' + r.url + '"><script>window.__nfrErrors=[];' +
    'addEventListener("error",e=>__nfrErrors.push(String(e.message||e)));<\/script>';
  html = /<head[^>]*>/i.test(html) ? html.replace(/<head[^>]*>/i, m => m + probe) : probe + html;
  document.documentElement.innerHTML = '<head></head><body style="margin:0"></body>';
  const f = document.createElement('iframe');
  f.id = 'probe';
  f.style.cssText = 'width:' + width + 'px;height:' + height + 'px;border:0;display:block';
  f.onload = () => setTimeout(() => {
    const d = f.contentDocument, w = f.contentWindow;
    const offenders = [...d.querySelectorAll('body *')]
      .filter(el => el.getBoundingClientRect().right > d.documentElement.clientWidth + 1)
      .slice(0, 3).map(el => el.tagName.toLowerCase() + (el.className ? '.' + el.className : ''));
    const h1 = d.querySelector('h1');
    done({status: r.status, final_url: r.url, redirected: r.redirected,
          scroll_width: d.documentElement.scrollWidth, viewport_width: d.documentElement.clientWidth,
          heading_visible: !!h1 && h1.getClientRects().length > 0, title: d.title,
          offenders: offenders, js_errors: w.__nfrErrors || []});
  }, 800);
  f.srcdoc = html;
  document.body.appendChild(f);
}).catch(e => done({error: String(e)}));
"""


class Safari:
    def __init__(self, port):
        self.url = f'http://127.0.0.1:{port}'
        caps = {'capabilities': {'alwaysMatch': {'browserName': 'safari'}}}
        self.session = None
        self.session = self.call('POST', '/session', caps)['sessionId']
        self.s('POST', '/timeouts', {'script': 60000, 'pageLoad': 60000})

    def call(self, method, path, body=None):
        data = json.dumps(body).encode() if body is not None else None
        request = urllib.request.Request(self.url + path, data=data, method=method,
                                         headers={'Content-Type': 'application/json'})
        try:
            with urllib.request.urlopen(request, timeout=90) as response:
                return json.loads(response.read())['value']
        except urllib.error.HTTPError as error:
            raise RuntimeError(json.loads(error.read())['value']['message']) from None

    def s(self, method, path, body=None):
        return self.call(method, f'/session/{self.session}{path}', body)

    def go(self, url):
        self.s('POST', '/url', {'url': url})

    def run(self, script, *args):
        return self.s('POST', '/execute/sync', {'script': script, 'args': list(args)})

    def run_async(self, script, *args):
        return self.s('POST', '/execute/async', {'script': script, 'args': list(args)})

    def find(self, css):
        return self.s('POST', '/element', {'using': 'css selector', 'value': css})[ELEMENT_KEY]

    def quit(self):
        if self.session:
            self.call('DELETE', f'/session/{self.session}')


def wait_for_driver(port, process):
    for _ in range(50):
        if process.poll() is not None:
            raise RuntimeError('safaridriver exited at start (is the port in use?)')
        try:
            urllib.request.urlopen(f'http://127.0.0.1:{port}/status', timeout=1)
            return
        except (urllib.error.URLError, OSError):
            time.sleep(0.2)
    raise RuntimeError('safaridriver did not start')


def login(safari, base, account):
    safari.go(base + '/login')
    safari.s('POST', f"/element/{safari.find('input[name=email]')}/value", {'text': account[0]})
    safari.s('POST', f"/element/{safari.find('input[name=password]')}/value", {'text': account[1]})
    safari.s('POST', f"/element/{safari.find('form.stack button')}/click", {})
    for _ in range(40):
        time.sleep(0.25)
        if not safari.s('GET', '/url').rstrip('/').endswith('/login'):
            return
    raise RuntimeError(f'login failed for {account[0]} (is the demo data loaded?)')


def first_link(safari, base, path, href_prefix):
    safari.go(base + path)
    # Safari can return from navigation before the new document is ready (seen once
    # on 19 Dec 2026), so look for the link for up to 5 seconds before giving up.
    href = None
    for _ in range(20):
        href = safari.run('const a=document.querySelector(arguments[0]); return a && a.getAttribute("href");',
                          f'a[href^="{href_prefix}"]')
        if href:
            break
        time.sleep(0.25)
    if not href:
        raise RuntimeError(f'no link starting with {href_prefix} on {path} (is the demo data loaded?)')
    return href


def check_page(safari, base, label, path, width, out, results):
    safari.go(base + '/login')  # any same-origin page can host the probe
    m = safari.run_async(PROBE_JS, base + path, width, HEIGHT)
    if 'error' in m:
        raise RuntimeError(f'{path}: {m["error"]}')
    shot = out / f'safari_{width}_{label}.png'
    shot.write_bytes(base64.b64decode(safari.s('GET', f"/element/{safari.find('#probe')}/screenshot")))
    no_overflow = m['scroll_width'] <= m['viewport_width']
    on_login = m['final_url'].rstrip('/').endswith('/login') and not path.startswith('/login')
    passed = (m['status'] == 200 and not on_login and m['heading_visible'] and no_overflow
              and not m['js_errors'])
    results.append({'browser': 'safari', 'viewport': f'{width}x{HEIGHT}', 'page': label, 'path': path,
                    'status': m['status'], 'final_url': m['final_url'],
                    'heading_visible': m['heading_visible'], 'title': m['title'],
                    'scroll_width': m['scroll_width'], 'viewport_width': m['viewport_width'],
                    'overflowing_elements': [] if no_overflow else m['offenders'],
                    'js_errors': m['js_errors'], 'screenshot': shot.name, 'passed': passed})
    print(f"{'PASS' if passed else 'FAIL'}  safari {width:>4}px  {label:28} status={m['status']} "
          f"width={m['scroll_width']}/{m['viewport_width']}"
          + (' (redirected to login)' if on_login else '')
          + (f" errors={m['js_errors']}" if m['js_errors'] else ''))


def check_all(safari, base, out, results):
    def check(label, path):
        check_page(safari, base, label, path, NARROW, out, results)
        if label in WIDE_PAGES:
            check_page(safari, base, label, path, WIDE, out, results)

    for label, path in (('login', '/login'), ('register', '/register')):
        check(label, path)

    login(safari, base, STUDENT)
    listing = first_link(safari, base, '/opportunities', '/opportunities/')
    for label, path in (('student-dashboard', '/student'), ('student-opportunities', '/opportunities'),
                        ('student-search', '/opportunities?q=data&sort=deadline'),
                        ('student-listing-details', listing), ('student-skill-gap', listing + '/skill-gap'),
                        ('student-my-applications', '/my-applications'), ('student-favorites', '/favorites'),
                        ('student-notifications', '/notifications'), ('student-profile', '/student/profile')):
        check(label, path)
    safari.go(base + '/student')
    safari.s('POST', f"/element/{safari.find('form.logout button')}/click", {})
    time.sleep(1)

    login(safari, base, RECRUITER)
    board = first_link(safari, base, '/recruiter/listings', '/recruiter/applicants/')
    application = first_link(safari, base, board, '/recruiter/applications/')
    for label, path in (('recruiter-dashboard', '/recruiter'), ('recruiter-listings', '/recruiter/listings'),
                        ('recruiter-listing-form', '/recruiter/listings/new'), ('recruiter-board', board),
                        ('recruiter-review', application), ('recruiter-notifications', '/notifications'),
                        ('recruiter-profile', '/recruiter/profile')):
        check(label, path)


def main():
    parser = argparse.ArgumentParser(description='NFR-05 check in Apple Safari')
    parser.add_argument('--base', default='http://localhost:8000')
    parser.add_argument('--out', default='nfr05-evidence')
    parser.add_argument('--port', type=int, default=4471)
    args = parser.parse_args()
    base = args.base.rstrip('/')
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    version = subprocess.run(['safaridriver', '--version'], capture_output=True, text=True).stdout.strip()
    driver = subprocess.Popen(['safaridriver', '-p', str(args.port)])
    results, error, safari = [], None, None
    try:
        wait_for_driver(args.port, driver)
        safari = Safari(args.port)
        safari.s('POST', '/window/rect', {'width': 1440, 'height': 1000})
        check_all(safari, base, out, results)
    except Exception as exc:  # report it, and do not count the run as passed
        error = f'{type(exc).__name__}: {exc}'
        print(f'ERROR {error}')
        if 'remote automation' in str(exc).lower():
            print('Turn on Safari > Settings > Developer > "Allow remote automation" and run again.')
    finally:
        try:
            if safari:
                safari.quit()
        finally:
            driver.terminate()

    if not results:
        print('No checks ran; nothing was written.')
        sys.exit(2)
    summary = {'run_at_utc': datetime.now(timezone.utc).isoformat(timespec='seconds'), 'base_url': base,
               'client_host': f'{platform.system()} {platform.mac_ver()[0]} {platform.machine()}',
               'safari': version, 'method': 'page fetched and rendered by Safari in a same-origin srcdoc '
               'iframe of the stated width (see script docstring)',
               'error': error, 'checks': len(results), 'failed': sum(not r['passed'] for r in results),
               'passed': not error and all(r['passed'] for r in results), 'results': results}
    (out / 'nfr05_safari_results.json').write_text(json.dumps(summary, indent=2) + '\n', encoding='utf-8')
    print(f"\n{summary['checks'] - summary['failed']} of {summary['checks']} Safari checks passed"
          + (f'; stopped early: {error}' if error else ''))
    sys.exit(0 if summary['passed'] else 1)


if __name__ == '__main__':
    main()
