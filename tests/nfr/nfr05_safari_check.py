"""NFR-05 check in the real Apple Safari app, through safaridriver (macOS only).

Same checks as nfr05_browser_check.py (status page heading, no horizontal
overflow at 360 px, screenshots), driven over the W3C WebDriver protocol with
the standard library, so nothing needs installing.

One-time setup on the Mac (a person must do this):
  Safari > Settings > Advanced > "Show features for web developers", then
  Safari > Settings > Developer > "Allow remote automation".

Safari does not trust Caddy's private CA, so point it at the plain-HTTP stack:
    docker compose up -d          # http://localhost:8000, demo data on
    python tests/nfr/nfr05_safari_check.py --base http://localhost:8000 \
        --out docs/nfr/evidence/nfr05
"""
import argparse
import base64
import json
import subprocess
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

STUDENT = ('student.amira@example.test', 'StudentTest123!')
RECRUITER = ('recruiter.nour@example.test', 'RecruiterTest123!')
STUDENT_PAGES = ['/student', '/opportunities', '/opportunities?q=data&sort=deadline', '/my-applications',
                 '/favorites', '/notifications', '/student/profile']
RECRUITER_PAGES = ['/recruiter', '/recruiter/listings', '/recruiter/listings/new', '/notifications',
                   '/recruiter/profile']


class Safari:
    def __init__(self, port):
        self.url = f'http://127.0.0.1:{port}'
        caps = {'capabilities': {'alwaysMatch': {'browserName': 'safari'}}}
        self.session = self.call('POST', '/session', caps)['sessionId']

    def call(self, method, path, body=None):
        data = json.dumps(body).encode() if body is not None else None
        request = urllib.request.Request(self.url + path, data=data, method=method,
                                         headers={'Content-Type': 'application/json'})
        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                return json.loads(response.read())['value']
        except urllib.error.HTTPError as error:
            raise RuntimeError(json.loads(error.read())['value']['message']) from None

    def s(self, method, path, body=None):
        return self.call(method, f'/session/{self.session}{path}', body)

    def run(self, script):
        return self.s('POST', '/execute/sync', {'script': script, 'args': []})

    def quit(self):
        self.call('DELETE', f'/session/{self.session}')


def main():
    parser = argparse.ArgumentParser(description='NFR-05 check in Apple Safari')
    parser.add_argument('--base', default='http://localhost:8000')
    parser.add_argument('--out', default='nfr05-evidence')
    parser.add_argument('--port', type=int, default=4471)
    args = parser.parse_args()
    base = args.base.rstrip('/')
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    driver = subprocess.Popen(['safaridriver', '-p', str(args.port)])
    time.sleep(2)
    results, version = [], None
    try:
        safari = Safari(args.port)
        version = subprocess.run(['safaridriver', '--version'], capture_output=True, text=True).stdout.strip()
        # Safari's window cannot be narrower than its toolbar allows, so the page
        # is measured inside a 360-pixel-wide iframe of the same origin instead.
        for account, pages in ((STUDENT, STUDENT_PAGES), (RECRUITER, RECRUITER_PAGES)):
            safari.s('POST', '/url', {'url': base + '/login'})
            safari.run(f"""document.querySelector('input[name=email]').value={json.dumps(account[0])};
                document.querySelector('input[name=password]').value={json.dumps(account[1])};
                document.querySelector('form').submit();""")
            time.sleep(1.5)
            for path in pages:
                safari.s('POST', '/url', {'url': base + '/login'})  # same-origin host page
                safari.run(f"""document.body.innerHTML='';
                    const f=document.createElement('iframe'); f.id='probe'; f.src={json.dumps(base + path)};
                    f.style.cssText='width:360px;height:800px;border:0'; document.body.appendChild(f);""")
                time.sleep(2)
                metrics = safari.run("""const d=document.getElementById('probe').contentDocument;
                    return {w:d.documentElement.scrollWidth, v:d.documentElement.clientWidth,
                            h1:!!d.querySelector('h1'), title:d.title};""")
                shot = out / f"safari_360_{path.strip('/').replace('/', '-').replace('?', '_') or 'home'}.png"
                element = safari.s('POST', '/element', {'using': 'css selector', 'value': '#probe'})
                element_id = next(iter(element.values()))
                shot.write_bytes(base64.b64decode(safari.s('GET', f'/element/{element_id}/screenshot')))
                passed = metrics['h1'] and metrics['w'] <= metrics['v']
                results.append({'browser': 'safari', 'viewport': '360x800', 'path': path, **metrics,
                                'screenshot': shot.name, 'passed': passed})
                print(f"{'PASS' if passed else 'FAIL'}  safari 360px {path:40} width={metrics['w']}/{metrics['v']}")
        safari.quit()
    finally:
        driver.terminate()

    summary = {'run_at_utc': datetime.now(timezone.utc).isoformat(timespec='seconds'), 'base_url': base,
               'safari': version, 'checks': len(results), 'failed': sum(not r['passed'] for r in results),
               'passed': bool(results) and all(r['passed'] for r in results), 'results': results}
    (out / 'nfr05_safari_results.json').write_text(json.dumps(summary, indent=2) + '\n', encoding='utf-8')
    print(f"\n{summary['checks'] - summary['failed']} of {summary['checks']} Safari checks passed")
    sys.exit(0 if summary['passed'] else 1)


if __name__ == '__main__':
    main()
