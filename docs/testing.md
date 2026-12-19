# Testing guide

The project has five layers of tests. Every layer runs in CI
(`.github/workflows/ci.yml`) on every push and pull request.

| Layer | Where | Needs | What it proves |
|---|---|---|---|
| Unit and route tests | `tests/test_*.py` (672 tests, 34 files) | Python only | Models, business rules, controllers, templates, access control, CSRF, MVC structure |
| Live MySQL tests | `tests/test_mysql_fr_audit.py`, `tests/test_mysql_integration.py` | MySQL test database | All 20 FRs against real SQL (113 probe checks); full recruitment journey; résumé access |
| End-to-end HTTP journey | `tests/e2e/http_journey.py` | Running deployment with demo data | 31 checks across both roles over real HTTP(S), plus persistence after a restart |
| NFR checks | `tests/nfr/` | Running deployment | NFR-01 load, NFR-02 HTTPS, NFR-05 browsers and 360 px (see `docs/nfr/README.md`) |
| Usability (NFR-03) | `docs/nfr/nfr03_usability_protocol.md`; developer walk-through `tests/nfr/nfr03_walkthrough.py` | Ten people; the walk-through needs a running deployment | Sessions run by the team; the walk-through only shows that both tasks can be completed |

## 1. Unit and route tests

```bash
APP_ENV=development pytest -q
```

Result on 2026-12-19: **667 passed, 5 skipped** (statement coverage of `src/` 93%; controllers and repositories 92.5%, CI gate 80%).

- The three skipped tests are the opt-in live MySQL tests below. They are skipped, not passed, unless `ICP_MYSQL_INTEGRATION=1` is set.
- These tests replace the database with fakes and use Flask's test client, so they run anywhere in about 5 seconds.

| File | Tests | Focus (FRs) |
|---|---|---|
| `test_nfr_security.py` | 95 | Route-access matrix for every route and role, CSRF, password hashing, headers (NFR-02) |
| `test_marwa_phase5.py` | 93 | Applicant board, decisions, interviews, notes and feedback, shortlisting (FR-11 to FR-13, FR-17, FR-19) |
| `test_architecture.py` | 57 | MVC separation (NFR-06) |
| `test_sarah_phase5.py` | 46 | Registration, login, profiles, résumés, security (FR-01 to FR-04, FR-09) |
| `test_maryam_phase5.py` | 32 | Search, filters, application submit, résumé upload (FR-06 to FR-09) |
| `test_student_opportunities.py`, `test_member2.py` | 19 + 11 | Opportunities, favorites, applications |
| `test_phase5_final_fixes.py` | 19 | Connection pool, Published → Draft, résumé upload form |
| `test_phase5_fr_fixes.py`, `test_phase5_merge_regressions.py` | 15 + 12 | Defects found in the Phase 5 audit and the branch merges |
| Other files (13) | 84 | Auth, profiles, listings, status workflow, recruiter dashboard, configuration |

## 2. Live MySQL tests

```bash
# One-time: create the test database and load the demo data (README, "Setup").
sed 's/internship_career_portal/internship_career_portal_test/g' deployment/db/schema.sql | mysql -uroot -p
mysql -uroot -p internship_career_portal_test < deployment/db/seed.sql
ICP_MYSQL_INTEGRATION=1 APP_ENV=development DB_NAME=internship_career_portal_test \
    pytest -q tests/test_mysql_fr_audit.py tests/test_mysql_integration.py
```

- They refuse to run unless `DB_NAME` is `internship_career_portal_test`.
- They create their own users, listings and files, and delete them afterwards.
- `tests/mysql_fr_audit_probe.py` is the 113-check probe covering FR-01 to FR-20.

Result: **3 passed**. They passed both on the local test database and on a freshly created MySQL 8.0 database loaded from `schema.sql` and `seed.sql`, which is what CI uses.

## 3. End-to-end journey

```bash
docker compose -f docker-compose.yml -f docker-compose.tls.yml up -d --build    # ICP_LOAD_DEMO_DATA=true in .env
docker compose -f docker-compose.yml -f docker-compose.tls.yml cp proxy:/data/caddy/pki/authorities/local/root.crt caddy-root.crt
python tests/e2e/http_journey.py --base https://localhost:8443 --cafile caddy-root.crt --state journey.json
docker compose -f docker-compose.yml -f docker-compose.tls.yml down && \
docker compose -f docker-compose.yml -f docker-compose.tls.yml up -d
python tests/e2e/http_journey.py --base https://localhost:8443 --cafile caddy-root.crt --state journey.json --phase after-restart
```

Without the proxy, use `--base http://127.0.0.1:8000` and leave out `--cafile`.

Result: **31/31** checks over HTTPS, then **3/3** after a full stack restart.

The journey covers the following:

- **Recruiter:** login (correct and wrong password); publish a listing, with Published → Draft refused.
- **Student:** search, filter and sort; listing details; favorite; skill gap.
- **Résumé:** upload from My applications and download; apply, with a duplicate application refused; status tracking.
- **Applicant handling:** board and groups; status, private note and feedback; interview; notifications.
- **Access:** cross-role access blocked; closing a listing removes it from search.

The database-only restart was checked by hand: after `docker restart icp-db-1`, logins work again once MySQL is healthy.

## 4. Manual checks

Before a release, a team member should also click through the main pages in a browser. The scripted browser checks (NFR-05) cover rendering and layout, but not judgment about the wording or flow. The usability protocol (NFR-03) covers first-time users.

## 5. CI evidence

Screenshots of GitHub Actions run #49 ("CI", workflow `.github/workflows/ci.yml`), triggered by the push of commit `cf04418` to `main` (the merge of PR #17). They are stored unchanged in `docs/ci/evidence/`.

![CI run #49: status Success, three jobs passed, unit and route test coverage](ci/evidence/ci_run49_main_cf04418_summary.png)

*`ci_run49_main_cf04418_summary.png`:* the run finished with status **Success**. All three jobs passed: "Unit and route tests" (37 s), "Live MySQL tests (isolated test database)" (59 s) and "Build and verify Docker deployment (HTTPS proxy)" (1 m 23 s). The job summary of "Unit and route tests" shows the `pytest-cov` table for `src/controllers` and `src/repositories`: 796 statements, 60 missed, **92%**. The job log of this run reports 667 passed, 5 skipped, and "Required test coverage of 80% reached. Total coverage: 92.46%". The coverage of the Live MySQL job (96%) is shown in the next screenshot.

![CI run #49: Live MySQL job coverage and annotations](ci/evidence/ci_run49_main_cf04418_mysql_coverage.png)

*`ci_run49_main_cf04418_mysql_coverage.png`:* the end of the unit-test table (TOTAL 92%), then the job summary of "Live MySQL tests (isolated test database)". That job runs the full suite, including the live MySQL tests, against an isolated MySQL test database. Its `pytest-cov` table for the same modules shows 796 statements, 33 missed, **96%**; its log reports 672 passed and a total coverage of 95.85%. The three annotations are warnings, one per job, that GitHub runs `actions/checkout@v4` and `actions/setup-python@v5` on Node.js 24 because Node.js 20 is deprecated. They are not failures: every job passed.

The coverage figures cover controllers and repositories only, not all of `src/`. The screenshots show the state of commit `cf04418`. The commit that added this section changed only documentation; it and any later commits are checked by their own CI runs.
