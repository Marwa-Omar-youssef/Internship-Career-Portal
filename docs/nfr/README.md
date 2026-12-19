# Non-functional requirement verification (NFR-01 to NFR-06)

This folder holds the method, the commands and the saved results for every
non-functional requirement in the SRS (section 3.4). Every result below was
produced by actually running the listed command; nothing is estimated.

| NFR | Requirement (SRS 3.4) | Method | Result | Status |
|---|---|---|---|---|
| NFR-01 Performance | ≥ 95% of page and search requests within 3 s with 20 concurrent users (uploads excluded) | Load test, `tests/nfr/nfr01_load_test.py` | 2,440 requests, 0 errors, median 35.3 ms, p95 67.3 ms, 100% within 3 s | **Verified** |
| NFR-02 Security | Salted one-way password hashing; role-based authorization; HTTPS between browser and server | Unit/security tests, HTTPS check `tests/nfr/nfr02_https_check.py`, HTTP journey | 10/10 HTTPS checks; 95 security tests; journey role checks pass | **Verified** |
| NFR-03 Usability | ≥ 4 of 5 first-time students search and apply unaided; ≥ 4 of 5 first-time recruiters create and publish a listing unaided | Moderated usability test, `nfr03_usability_protocol.md` | Protocol and results sheet ready; **no sessions run yet**. Automated walk-through (developer testing, not participants): both tasks completable | **Blocked: human participants required** |
| NFR-04 Data integrity | No duplicate applications or favorites; invalid status transitions rejected; résumé references preserved | Live MySQL probe (113 checks), unit tests, schema constraints | All pass | **Verified** |
| NFR-05 Compatibility | Latest Chrome, Firefox, Edge and Safari; no horizontal overflow at ≥ 360 px on main pages | Browser automation, `tests/nfr/nfr05_browser_check.py`, `nfr05_safari_check.py` | 19 Dec 2026: Chrome 159, Firefox 162 and Safari 26.0.1 each 22/22 page checks at 360 px and 1280 px. **Edge not run (not installed)** | **Partly verified: Edge needs a person (see below)** |
| NFR-06 Maintainability | MVC: presentation, application logic and data access separated | Architecture tests, `tests/test_architecture.py` | 154 checks pass; controllers never use the database, all SQL is in `src/repositories/` | **Verified** |

All runs on 2026-12-18 used the Docker deployment with the HTTPS proxy
(`docker compose -f docker-compose.yml -f docker-compose.tls.yml`, demo data
on), on an Apple-silicon Mac (macOS, Docker Desktop). CI repeats NFR-01,
NFR-02 and the end-to-end journey on every push (`.github/workflows/ci.yml`).

---

## NFR-01 Performance

**Command** (stack running with `ICP_LOAD_DEMO_DATA=true`):

```bash
docker compose -f docker-compose.yml -f docker-compose.tls.yml cp \
    proxy:/data/caddy/pki/authorities/local/root.crt caddy-root.crt
python tests/nfr/nfr01_load_test.py --base https://localhost:8443 --cafile caddy-root.crt \
    --users 20 --rounds 15 --json docs/nfr/evidence/nfr01_results.json
```

Each of the 20 simulated users starts at the same moment, loads the login page,
logs in as the demo student (its own session and CSRF token), then requests
eight pages 15 times: dashboard, opportunity list, keyword search, two
filter/sort combinations, My applications, Favorites and Notifications.

**Result** (`evidence/nfr01_results.json`):

| Concurrent users | Requests | Errors | Median | p95 | Max | Within 3 s |
|---|---|---|---|---|---|---|
| 20 | 2,440 | 0 | 35.3 ms | 67.3 ms | 512 ms | 100% |

Deployment measured: gunicorn, 2 workers × 4 threads, MySQL 8.0, Caddy TLS
proxy, all on one machine together with the load generator.

**Defect found and fixed while testing.** Before commit 0587e6e the MySQL pool
raised `PoolError` as soon as more requests ran at once than it had
connections, so 15 of 20 simultaneous logins on the threaded development server
returned HTTP 500. Requests now wait (up to `DB_POOL_TIMEOUT`, default 10 s)
for a free connection. Re-test on the development server: 40 concurrent users,
1,680 requests, 0 errors, p95 171 ms. Regression tests:
`tests/test_phase5_final_fixes.py`.

## NFR-02 Security

| Control | Evidence |
|---|---|
| Salted one-way hashing | Passwords are stored as salted scrypt hashes; `test_auth.py::test_password_is_stored_as_salted_hash` and `test_nfr_security.py::test_passwords_are_hashed_with_salted_scrypt` |
| Role-based authorization | Central role guard in `src/app.py` plus ownership checks in models; `tests/test_nfr_security.py` tests every route for both roles and anonymous users (route-access matrix); the HTTP journey checks cross-role access on the running stack |
| CSRF protection | Token required on every POST; journey check "POST without CSRF token is rejected" |
| HTTPS | Caddy TLS proxy, `docker-compose.tls.yml` + `deployment/tls/Caddyfile` |

**HTTPS command:**

```bash
python tests/nfr/nfr02_https_check.py --https https://localhost:8443 \
    --http http://localhost:8080 --cafile caddy-root.crt \
    --json docs/nfr/evidence/nfr02_https_results.json
```

**Result** (`evidence/nfr02_https_results.json`): 10 of 10 checks passed.

- The certificate validates against the proxy's CA (no "insecure" flag).
- HTTP returns 308 to `https://localhost:8443/...`.
- HSTS is `max-age=31536000`, and the hardening headers are present.
- The session cookie is `Secure; HttpOnly; SameSite=Lax`.
- Redirects stay on HTTPS, and authenticated pages are served over HTTPS.
- TLS 1.3 was negotiated.
- The app's own port 8000 is closed, so traffic must pass through the proxy.

The 31-check HTTP journey (`tests/e2e/http_journey.py`) also passed over HTTPS.

*Limit:* locally the proxy uses Caddy's private CA (browsers warn until it is
trusted). On a server with a public DNS name, deleting `tls internal` from the
Caddyfile makes Caddy obtain a publicly trusted certificate.

## NFR-03 Usability (BLOCKED: needs people)

This requirement can only be verified by observing real first-time users.
`nfr03_usability_protocol.md` gives:

- the protocol, the participant criteria, the tasks and success criteria;
- the moderator script and the questionnaire;
- `nfr03_results_template.csv` to record the outcomes (rows S1–S5 and R1–R5);
- `python tests/nfr/nfr03_summary.py`, which reports MET for a group only when five
  first-time participants are recorded and at least four succeeded unaided.

**No participants have been tested and no results exist yet.** The team must
run 5 student sessions and 5 recruiter sessions and record what happened.

**Developer testing (not participants).** `python tests/nfr/nfr03_walkthrough.py`
drives Chrome through both tasks using only the visible labels, from new accounts.
Run of 19 December 2026: both tasks completed (student 13 steps, recruiter 5 steps).
The findings are in `evidence/nfr03_automated/README.md`. The main risk is that a new
student without a résumé is sent to the profile page and not brought back to the
listing. The run also showed that the protocol's first Student task asked for a remote
data internship, which the demo data does not contain; the task has been corrected.
This shows that the tasks can be done, not that first-time users can do them unaided.

## NFR-04 Data integrity

| Rule | Database | Application | Test |
|---|---|---|---|
| No duplicate application | `UNIQUE (student_id, listing_id)` on `applications` | pre-check + 1062 handler | live probe, `test_phase5_merge_regressions.py` |
| No duplicate favorite | `UNIQUE (student_id, listing_id)` on `favorites` | `INSERT IGNORE` limited to open listings | live probe, `test_phase5_fr_fixes.py` |
| Invalid status transitions rejected | — | `APPLICATION_TRANSITIONS`, `LISTING_TRANSITIONS` | `test_business_rules.py`, `test_marwa_phase5.py`, `test_phase5_final_fixes.py` |
| Résumé references preserved | `applications.resume_id` FK; a new upload adds a row instead of replacing | `Student.add_resume` | live probe, HTTP journey |

**Command:**
`ICP_MYSQL_INTEGRATION=1 APP_ENV=development DB_NAME=internship_career_portal_test pytest -q tests/test_mysql_fr_audit.py tests/test_mysql_integration.py`

**Result:** 3 passed.

- The FR audit probe ran 113 checks and left 0 rows behind.
- The tests passed on the local test database and on a freshly created MySQL 8.0 database loaded from `schema.sql` and `seed.sql` (the same steps as CI).

## NFR-05 Compatibility

**Commands** (stack with demo data, `ICP_LOAD_DEMO_DATA=true`):

1. `python tests/e2e/http_journey.py --base https://localhost:8443 --cafile caddy-root.crt`.
   The demo data contains no application, and the recruiter's review page only exists once a student has applied. The journey applies through the real forms. Without this step, both scripts stop at the recruiter board ("no link starting with /recruiter/applications/").
2. `python tests/nfr/nfr05_browser_check.py --base https://localhost:8443 --out docs/nfr/evidence/nfr05 --browsers chrome,firefox,msedge`
3. Safari, on the plain-HTTP stack (Safari does not trust Caddy's private CA):
   `python3 tests/nfr/nfr05_safari_check.py --base http://localhost:8000 --out docs/nfr/evidence/nfr05`

For each browser, a student and a recruiter log in through the real form. Then:

- 18 main pages are opened at 360 × 800 and 4 of them again at 1280 × 800;
- each must answer 200, show its heading, raise no JavaScript error and be no wider than the viewport.

**Result of 19 December 2026** on commit `4eb1a6b` (application code as on `main` `a57a558`). Files: `evidence/nfr05/nfr05_results.json`, `nfr05_safari_results.json` and 66 screenshots.

| Browser | Version | Engine source | Page checks | Status |
|---|---|---|---|---|
| Google Chrome | 159.0.8154.112 | installed app | 22/22 | **PASS** |
| Firefox | 162.0.1 | Playwright build of Firefox | 22/22 | **PASS** (engine build, not the Mozilla-signed app) |
| Apple Safari | 26.0.1 (macOS 26.0.1, arm64) | installed app, through `safaridriver` | 22/22 | **PASS** (see the method note below) |
| Microsoft Edge | — | not installed on the test Mac | not run | **BLOCKED:** `--browsers msedge` reports "Chromium distribution 'msedge' is not found". Needs a person to install Edge and run step 2 |

**Safari method.** A Safari window cannot be made 360 px wide, and the app sends `X-Frame-Options: DENY`. The script therefore fetches each page with the logged-in session and has Safari render it in a same-origin `srcdoc` iframe of exactly 360 × 800 (or 1280 × 800). The page's own CSS media queries, JavaScript and fonts run in Safari's engine. Every check is the same as for Chrome and Firefox.

**Safari runs on 19 December.**
- The first full run passed its first 3 checks, then stopped: the script ran its link lookup before Safari had finished loading the page. When run separately, the same step found the links.
- The lookup now waits up to 5 seconds (`first_link`); no pass/fail check was changed.
- Runs after that: 22/22 and 22/22. The evidence is from the last run.

**SafariDriver crash (environment, not the project).** Two crash reports on this Mac (`~/Library/Logs/DiagnosticReports/safaridriver-2026-12-19-2244*.ips`) show `safaridriver` stopping with `SIGSEGV` (null pointer) in Apple's `+[WDSafariDriver authorizationWithUser:password:]`, called at start-up from a shell. That is the authorization path `safaridriver --enable` uses to ask for an administrator password. The project never calls it: the scripts run only `safaridriver --version` and `safaridriver -p PORT`. Once "Allow remote automation" was on (Safari > Settings > Developer), sessions started normally.

Playwright's own WebKit build also crashes at launch on this macOS version. It is not the Safari app, so it is not used.

## NFR-06 Maintainability (MVC)

`tests/test_architecture.py` (154 checks) parses every module and enforces:

- controllers contain no SQL and never use the database or the repositories;
- all SQL and résumé file storage are in `src/repositories/`; models hold the business rules and contain no SQL;
- models and `src/core` never depend on controllers or on Flask request state;
- only `src/core/db_singleton.py` opens MySQL connections;
- every controller blueprint is registered with the application.

There are no exceptions: `CONTROLLER_DB_EXCEPTIONS` is empty.

**Result:** all 154 pass (unit suite of 19 December 2026: 667 passed, 5 skipped).
