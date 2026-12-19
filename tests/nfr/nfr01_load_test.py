"""NFR-01 load test: at least 95% of page and search requests answer within
3 seconds with 20 concurrent users (file uploads excluded).

Standard library only. Each simulated user logs in as a seeded demo student
(its own session and CSRF token) and then repeatedly requests the main
student pages and searches. Logins are part of the load and are counted.

Run against a stack started with demo data (ICP_LOAD_DEMO_DATA=true):

    python tests/nfr/nfr01_load_test.py --base http://127.0.0.1:8000 \
        --users 20 --rounds 15 --json docs/nfr/evidence/nfr01_results.json

Exit status is 0 only when every request succeeded and the 3-second target is met.
"""
import argparse
import http.cookiejar
import json
import platform
import re
import ssl
import statistics
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone

PAGES = (
    '/student',
    '/opportunities',
    '/opportunities?q=data',
    '/opportunities?type=Internship&sort=newest',
    '/opportunities?work_mode=Remote&sort=deadline',
    '/my-applications',
    '/favorites',
    '/notifications',
)
TARGET_SECONDS = 3.0
TARGET_SHARE = 0.95


def percentile(sorted_values, share):
    index = max(0, min(len(sorted_values) - 1, int(round(share * len(sorted_values))) - 1))
    return sorted_values[index]


def run(base, users, rounds, email, password, cafile=None):
    samples = []          # (seconds, path, status)
    lock = threading.Lock()
    start_gate = threading.Barrier(users)

    def timed(opener, path, data=None):
        started = time.perf_counter()
        try:
            response = opener.open(base + path, data=data, timeout=30)
            body = response.read()
            status = response.status
        except urllib.error.HTTPError as error:
            body, status = b'', error.code
        except Exception as error:  # connection reset, timeout, ...
            body, status = b'', type(error).__name__
        elapsed = time.perf_counter() - started
        with lock:
            samples.append((elapsed, path.split('?')[0] if data is None else 'POST /login', status))
        return status, body

    def user():
        jar = http.cookiejar.CookieJar()
        handlers = [urllib.request.HTTPCookieProcessor(jar)]
        if cafile:
            handlers.append(urllib.request.HTTPSHandler(context=ssl.create_default_context(cafile=cafile)))
        opener = urllib.request.build_opener(*handlers)
        start_gate.wait()  # all users start together
        status, body = timed(opener, '/login')
        token = re.search(rb'name="csrf_token" value="([^"]+)"', body or b'')
        if status != 200 or not token:
            return
        form = urllib.parse.urlencode({'csrf_token': token.group(1).decode(),
                                       'email': email, 'password': password}).encode()
        status, _ = timed(opener, '/login', form)  # follows the redirect to /student
        if status != 200:
            return
        for _ in range(rounds):
            for path in PAGES:
                timed(opener, path)

    threads = [threading.Thread(target=user) for _ in range(users)]
    wall = time.perf_counter()
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    wall = time.perf_counter() - wall

    times = sorted(s[0] for s in samples)
    errors = [s for s in samples if s[2] != 200]
    within = sum(1 for t in times if t <= TARGET_SECONDS)
    expected = users * (2 + rounds * len(PAGES))
    return {
        'run_at_utc': datetime.now(timezone.utc).isoformat(timespec='seconds'),
        'base_url': base,
        'client_host': f'{platform.system()} {platform.machine()} / Python {platform.python_version()}',
        'concurrent_users': users,
        'rounds_per_user': rounds,
        'pages': list(PAGES),
        'requests_expected': expected,
        'requests_completed': len(samples),
        'errors': len(errors),
        'error_examples': [list(map(str, e[1:])) for e in errors[:5]],
        'wall_seconds': round(wall, 2),
        'throughput_rps': round(len(samples) / wall, 1) if wall else None,
        'median_ms': round(statistics.median(times) * 1000, 1) if times else None,
        'p95_ms': round(percentile(times, 0.95) * 1000, 1) if times else None,
        'max_ms': round(times[-1] * 1000, 1) if times else None,
        'share_within_3s': round(within / len(times), 4) if times else 0.0,
        'target': '>= 95% of requests within 3 s, 0 errors',
        'passed': bool(times) and len(samples) == expected and not errors
                  and within / len(times) >= TARGET_SHARE,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    parser.add_argument('--base', default='http://127.0.0.1:8000')
    parser.add_argument('--users', type=int, default=20)
    parser.add_argument('--rounds', type=int, default=15)
    parser.add_argument('--email', default='student.amira@example.test')
    parser.add_argument('--password', default='StudentTest123!')
    parser.add_argument('--cafile', help='CA certificate for an https --base (TLS proxy)')
    parser.add_argument('--json', help='also write the results to this file')
    args = parser.parse_args()

    result = run(args.base.rstrip('/'), args.users, args.rounds, args.email, args.password, args.cafile)
    text = json.dumps(result, indent=2)
    print(text)
    if args.json:
        with open(args.json, 'w', encoding='utf-8') as handle:
            handle.write(text + '\n')
    sys.exit(0 if result['passed'] else 1)


if __name__ == '__main__':
    main()
