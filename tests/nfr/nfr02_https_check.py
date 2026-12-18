"""NFR-02 HTTPS check for the TLS deployment (docker-compose.tls.yml).

Verifies, against the running proxy:
  1. HTTPS works and the certificate validates against the given CA (no -k).
  2. Plain HTTP is redirected (308) to HTTPS.
  3. HTTPS responses carry Strict-Transport-Security and the hardening headers.
  4. The session cookie is marked Secure and HttpOnly (sent only over HTTPS).
  5. After login, redirects stay on https:// (the app trusts the proxy's headers).
  6. TLS 1.2 or newer is negotiated (Caddy's minimum is TLS 1.2).
  7. The app's own port is not reachable directly (traffic must use the proxy).

    python tests/nfr/nfr02_https_check.py --https https://localhost:8443 \
        --http http://localhost:8080 --cafile caddy-root.crt --direct http://127.0.0.1:8000

Get the CA from the running proxy (Caddy's internal CA):
    docker compose -f docker-compose.yml -f docker-compose.tls.yml cp \
        proxy:/data/caddy/pki/authorities/local/root.crt caddy-root.crt
"""
import argparse
import http.cookiejar
import json
import re
import socket
import ssl
import sys
import urllib.error
import urllib.parse
import urllib.request

results = []


def check(name, ok, detail=''):
    results.append({'check': name, 'passed': bool(ok), 'detail': str(detail)})
    print(f"{'PASS' if ok else 'FAIL'}  {name}" + (f'  [{detail}]' if detail else ''))


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def main():
    parser = argparse.ArgumentParser(description='NFR-02 HTTPS deployment check')
    parser.add_argument('--https', default='https://localhost:8443')
    parser.add_argument('--http', default='http://localhost:8080')
    parser.add_argument('--direct', default='http://127.0.0.1:8000',
                        help='the app port that must NOT answer when the proxy is used')
    parser.add_argument('--cafile', required=True)
    parser.add_argument('--email', default='student.amira@example.test')
    parser.add_argument('--password', default='StudentTest123!')
    parser.add_argument('--json', help='also write the results to this file')
    args = parser.parse_args()

    context = ssl.create_default_context(cafile=args.cafile)
    jar = http.cookiejar.CookieJar()
    opener = urllib.request.build_opener(urllib.request.HTTPSHandler(context=context),
                                         urllib.request.HTTPCookieProcessor(jar), NoRedirect)

    # 1 + 3: certificate verified, HSTS and headers.
    try:
        response = opener.open(args.https + '/login', timeout=15)
        body = response.read()
        headers = response.headers
        check('HTTPS /login answers 200 with a certificate verified against the CA', response.status == 200)
    except Exception as error:  # certificate failure or connection error
        check('HTTPS /login answers 200 with a certificate verified against the CA', False, error)
        print(json.dumps(results, indent=2))
        sys.exit(1)
    hsts = headers.get('Strict-Transport-Security', '')
    check('Strict-Transport-Security header on HTTPS', re.match(r'max-age=\d{7,}', hsts), hsts)
    check('X-Frame-Options DENY and X-Content-Type-Options nosniff',
          headers.get('X-Frame-Options') == 'DENY' and headers.get('X-Content-Type-Options') == 'nosniff')

    # 2: HTTP redirects to HTTPS.
    plain = urllib.request.build_opener(NoRedirect)
    try:
        plain.open(args.http + '/login', timeout=15)
        check('HTTP redirects to HTTPS', False, 'no redirect')
    except urllib.error.HTTPError as error:
        location = error.headers.get('Location', '')
        check('HTTP redirects to HTTPS', error.code in (301, 308) and location.startswith('https://'),
              f'{error.code} -> {location}')

    # 4 + 5: secure session cookie, redirects keep https.
    token = re.search(rb'name="csrf_token" value="([^"]+)"', body).group(1).decode()
    form = urllib.parse.urlencode({'csrf_token': token, 'email': args.email, 'password': args.password}).encode()
    location, set_cookie = '', []
    try:
        opener.open(args.https + '/login', data=form, timeout=15)
    except urllib.error.HTTPError as error:
        location = error.headers.get('Location', '')
        set_cookie = error.headers.get_all('Set-Cookie') or []
    session_cookie = next((c for c in set_cookie if c.startswith('session=')), '') if location else ''
    check('login redirect stays on https://', location.startswith('https://') or location.startswith('/'), location)
    check('session cookie is Secure', '; secure' in session_cookie.lower(), session_cookie.split(';', 1)[-1].strip())
    check('session cookie is HttpOnly', '; httponly' in session_cookie.lower())
    response = opener.open(args.https + '/student', timeout=15)
    check('authenticated page served over HTTPS', response.status == 200 and b'Student' in response.read())

    # 6: TLS version.
    host = urllib.parse.urlsplit(args.https)
    with socket.create_connection((host.hostname, host.port or 443), timeout=10) as raw:
        with context.wrap_socket(raw, server_hostname=host.hostname) as tls:
            version = tls.version()
    check('TLS 1.2 or newer negotiated', version in ('TLSv1.2', 'TLSv1.3'), version)

    # 7: app port closed.
    try:
        urllib.request.urlopen(args.direct + '/login', timeout=5)
        reachable = True
    except Exception:
        reachable = False
    check('app port is not reachable directly (proxy only)', not reachable, args.direct)

    if args.json:
        with open(args.json, 'w', encoding='utf-8') as handle:
            json.dump({'https': args.https, 'results': results,
                       'passed': all(r['passed'] for r in results)}, handle, indent=2)
            handle.write('\n')
    print(f"\n{sum(r['passed'] for r in results)} passed, {sum(not r['passed'] for r in results)} failed")
    sys.exit(0 if all(r['passed'] for r in results) else 1)


if __name__ == '__main__':
    main()
