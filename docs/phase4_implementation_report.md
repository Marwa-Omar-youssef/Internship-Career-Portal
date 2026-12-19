# Phase 4 Audit, Fixes, and Verification

**Date:** 5 December 2026
**Branch:** `feature/phase4-audit-fixes`
**Scope:** the agreed twelve Phase 4 requirements from the supplied task request.

## 1. Root cause: recruiter dashboard error

The error was caused by a database target mismatch. The workspace’s effective configuration selected `internship_career_portal`, but the supplied recruiter IDs and profiles are in `internship_career_portal_test`. I verified the test database with `SELECT DATABASE()` and confirmed users 11–13 have recruiter IDs 3–5. I did not connect to or modify `internship_career_portal`.

There was also a pool-selection defect: `Database` cached one process-wide connection pool built from module-level `Config`. It did not use the active Flask app’s configuration, so an app configured for the test database could continue using a pool created for another target. When `Recruiter.by_user()` returned `None`, the dashboard dereferenced it and raised the reported TypeError. The recruiter profile GET route also silently created a placeholder company profile, masking missing data.

Fixes:

- Changed the local `.env`, `.env.example`, and development fallback to use `internship_career_portal_test`.
- Made connection pools keyed by their complete connection target and read the active Flask app’s DB settings inside requests.
- Added authenticated-user and role consistency checks; stale sessions are cleared and redirected to login.
- Cleared old session data before every login attempt, including failed attempts.
- Made a missing recruiter profile redirect to an explicit profile completion form. A real profile row is created only after valid company information is submitted, in the same transaction as account updates.
- Made the dashboard handle a missing profile with a recovery redirect rather than an exception. Student role checks remain enforced before recruiter controllers run.

### Follow-up: existing résumé view returned HTTP 500

I reproduced the failure through `/resume/3` using the real `internship_career_portal_test` record and file. The row stored `uploads/resumes/fc621e...pdf` as a relative path; the PDF existed under the repository’s `uploads/resumes` directory. Flask’s `send_file` wrapper rooted that relative path under `src/`, and the actual exception was `FileNotFoundError` for `src/uploads/resumes/...`.

The route now resolves relative paths from the project root, accepts existing absolute paths, verifies that resolved files remain inside the configured résumé directory (including symlink resolution), and returns 404 for missing or out-of-directory paths. It sends PDF bytes inline with an explicit PDF MIME type, which lets the browser view the document. Student ownership and recruiter listing/application ownership checks run before path resolution and remain enforced. The résumé anchor templates already used `/resume/<resume_id>` correctly; upload behavior was not changed.

Verification: the previous relative-path résumé returned HTTP 200 and byte-for-byte matching PDF content for its owning student and an authorized recruiter through the real Flask route. A different student and a recruiter without an application to that résumé received 404. Unit regressions also cover absolute paths, filenames with spaces, missing files, and path traversal.

## 2. Phase 4 requirement traceability

“Verified” refers to the checks described in the result column. A component or unit test is not represented as full end-to-end proof.

| FR | Requirement | Status and evidence | Controllers | Models / logic | Views | Main tables |
|---|---|---|---|---|---|---|
| FR-01 | User Registration | Implemented; validation/hash/duplicate tests pass; real MySQL account/profile creation exercised as integration setup. Registration UI route itself is component-tested. | `auth_controller.py` | `user.py`, `security.py` | `auth/register.html` | `users`, `students`, `recruiters` |
| FR-02 | Login and Logout | Implemented; real MySQL login route exercised for Student and Recruiter. Stale/failed login and logout session behavior covered by route tests. | `auth_controller.py`, `app.py` | `user.py`, `security.py` | `auth/login.html`, `base.html` | `users` |
| FR-03 | Student Profile Management | Implemented; real profile update and résumé upload exercised; profile transaction and field validation tests pass. | `profile_controller.py` | `student.py`, `user.py`, `skill.py`, `resume.py` | `student/profile.html` | `users`, `students`, `skills`, `student_skills`, `resumes` |
| FR-04 | Recruiter Profile Management | Implemented; registration creates the real recruiter profile; update validation and transaction behavior are component-tested. Missing-profile recovery is tested. | `profile_controller.py` | `recruiter.py`, `user.py` | `recruiter/profile.html` | `users`, `recruiters` |
| FR-05 | Create and Manage Opportunity Listings | **End-to-end verified against test MySQL:** create draft, edit, publish, timestamp/skill persistence, student visibility, close and exclusion. Form CSRF and ownership regression tests pass. | `listing_controller.py`, `opportunity_controller.py` | `job_listing.py`, `skill.py` | `listing/form.html`, `listing/list.html`, `opportunity/list.html` | `recruiters`, `job_listings`, `skills`, `listing_skills` |
| FR-06 | Browse and Search Opportunities | Real published listing browse and details route exercised; draft and closed listings excluded. Keyword matching is also unit-tested. | `opportunity_controller.py` | `job_listing.py` | `opportunity/list.html`, `opportunity/details.html` | `job_listings`, `recruiters`, `listing_skills`, `skills` |
| FR-07 | Filter and Sort Listings | Filter/sort SQL construction and parameter ordering are unit-tested. Full MySQL combinations of every filter/sort option were not exercised. | `opportunity_controller.py` | `job_listing.py` | `opportunity/list.html` | `job_listings`, `recruiters`, `listing_skills`, `skills` |
| FR-08 | Submit Opportunity Application | Real submission and duplicate rejection exercised. Database row retained the selected résumé and initial `Submitted` / `New Applicants` values. | `application_controller.py` | `application.py`, `job_listing.py`, `resume.py` | `application/confirm.html`, `application/my_applications.html` | `applications`, `job_listings`, `resumes`, `students`, `notifications` |
| FR-09 | Upload and Manage Résumés | Real PDF upload and replacement exercised; prior application retained its original résumé ID. Invalid PDF/size and authorization component tests pass. | `profile_controller.py` | `student.py`, `resume.py` | `student/profile.html` | `resumes`, `students`, `applications` |
| FR-11 | View and Manage Applicants | Real recruiter view of the applicant for its own listing exercised. Recruiter-scoped SQL is present; a separate second-recruiter denial was not included in the MySQL journey. | `applicant_controller.py`, `profile_controller.py` | `application.py`, `job_listing.py` | `applicant/board.html`, `applicant/review.html` | `applications`, `job_listings`, `students`, `users`, `resumes` |
| FR-12 | Update Application Decisions | Real `Submitted → Under Review → Shortlisted → Interview Scheduled` path persisted with notifications; allowed transition and direct-interview-bypass tests pass. All terminal transitions were not exhaustively run against MySQL. | `applicant_controller.py`, `interview_controller.py` | `application.py`, `interview.py`, `business_rules.py` | `applicant/review.html`, `interview/form.html` | `applications`, `interviews`, `notifications` |
| FR-17 | Applicant Shortlisting Board | Real group change persisted independently from status, and the board displayed the applicant. Group ordering/status independence unit tests pass. | `applicant_controller.py` | `application.py`, `business_rules.py` | `applicant/board.html`, `applicant/review.html` | `applications`, `job_listings` |

## 3. Additional SRS functionality

The supplied SRS has 20 functional requirements. Additional source paths exist for FR-10 application tracking, FR-13 interview scheduling/update, FR-14 notifications, FR-15 favorites, FR-16 skill-gap analysis, FR-18 withdrawal, FR-19 notes/feedback, and FR-20 opportunity details. The MySQL integration run exercised tracking/withdrawal, interview scheduling and notifications, and opportunity details. Favorites, skill-gap analysis, notes, and feedback have not been verified end-to-end in this run. No administrator feature is claimed.

## 4. MySQL verification

- **Database used:** `internship_career_portal_test` only. The integration test asserts `SELECT DATABASE()` equals this exact name before creating any data.
- Confirmed all 13 expected schema tables exist: `applications`, `evaluation_notes`, `favorites`, `interviews`, `job_listings`, `listing_skills`, `notifications`, `recruiters`, `resumes`, `skills`, `student_skills`, `students`, and `users`.
- Confirmed the supplied user/profile mapping: 8–10 are Students; 11–13 are Recruiters with recruiter IDs 3–5.
- The real integration journey performed MySQL registration/profile inserts, listing draft/publish/update/close, skill-link writes, résumé metadata writes and replacement, application insert/duplicate prevention, status/group changes, interview insert, and notification writes.
- A fresh pool checkout read the committed application status, review group, interview, and notifications.
- The integration test deleted only its uniquely identified test users, listings, related application/resume/notification data, and skill. A read-only post-check found zero `phase4-*` test users and zero `ICP * Opportunity *` test listings; the database returned to its original 8 listing rows.
- No statement targeted `internship_career_portal`; the tracked production schema file was not changed.

## 5. Test and runtime results

Commands run:

```sh
source .venv/bin/activate
pytest -q
DB_NAME=internship_career_portal_test APP_ENV=development ICP_MYSQL_INTEGRATION=1 pytest -q tests/test_mysql_integration.py
python -m compileall -q src tests
git diff --check
```

- Standard suite: **98 passed, 2 skipped, 0 failed**. The skipped cases are the opt-in live-MySQL checks when the integration flag is absent.
- Live MySQL integration: **2 passed** (separate run; combined executed tests: 100 passed, 2 skipped).
- Python compilation and whitespace checks passed.
- Flask started at `127.0.0.1:5000` using the test database. Real HTTP GET checks returned 200 for `/login`, CSS, and JavaScript assets; the login page included a CSRF token.
- The full multi-role workflow was exercised through Flask’s test client with real MySQL operations. A real graphical browser and browser console were not used.
- The previously failing existing résumé route returned HTTP 200 with exact PDF bytes for authorized Student and Recruiter sessions; unauthorized sessions returned 404.

The live integration test is [test_mysql_integration.py](../tests/test_mysql_integration.py). It is opt-in to prevent routine test runs from writing to a database. It refuses to run unless `DB_NAME` is exactly `internship_career_portal_test`.

## 6. Files modified

- `.env` (local, ignored): changed only `DB_NAME` to the isolated test database; other settings and credentials were preserved.
- `.env.example`, `src/config.py`: safe local default now selects the test database.
- `src/core/db_singleton.py`: thread-safe pools now follow the active Flask config and are keyed to their connection target.
- `src/app.py`, `src/controllers/auth_controller.py`: stale user/role sessions are invalidated; failed login clears an existing session.
- `src/controllers/recruiter_controller.py`, `src/controllers/profile_controller.py`, `src/models/recruiter.py`, `src/templates/recruiter/profile.html`: dashboard recovery and explicit, transactional recruiter profile completion.
- `src/controllers/listing_controller.py`, `src/templates/listing/form.html`, `src/templates/listing/list.html`: listing CSRF and validation fixes from the previous audit.
- `src/controllers/applicant_controller.py`, `src/models/application.py`: interview transition guard and atomic withdrawal/notification.
- `src/controllers/profile_controller.py`: secure resolution and inline serving for existing relative/absolute résumé paths, while retaining role and ownership checks.
- `tests/conftest.py`, `tests/test_profiles.py`, `tests/test_recruiter_dashboard.py`: route/session and missing-profile regression coverage.
- `tests/test_listing_workflow.py`, `tests/test_job_listing_model.py`, `tests/test_status_workflow.py`: listing and status regressions.
- `tests/test_mysql_integration.py`, `tests/test_resume_view.py`, `pytest.ini`: guarded real MySQL workflows and student/recruiter CV viewing authorization/path regressions.
- `README.md`, `deployment/setup_instructions.md`: test database setup and run instructions.
- `docs/phase4_audit.md`: appended follow-up findings and verified results.
- `docs/phase4_implementation_report.md`: this final traceability report.

## 7. Remaining work and submission assessment

- Complete live MySQL tests for every filter/sort combination, favorites, skill-gap analysis, private notes/feedback, and recruiter-to-other-recruiter denial.
- Run responsive and cross-browser checks required by the SRS.
- Confirm GitHub PR records and the submission ZIP against the current branch. Local branches/history were inspected earlier; external PR state and ZIP contents were not independently verified.

**Assessment:** the recruiter dashboard mismatch and listing publishing workflow are fixed and verified against the isolated test database. The agreed Phase 4 target is substantially implemented and exercised. The broader claim that all twelve requirements and all submission deliverables are completely verified would still be too strong until the remaining checks above are completed.

## 8. Run locally on macOS

The local `.env` and `.env.example` now select `internship_career_portal_test`. From the repository root:

```sh
source .venv/bin/activate
python -m src.app
```

For a fresh empty test database only, use the isolated schema setup in README. Do not run the schema script directly against `internship_career_portal`. Run ordinary automated tests with `pytest -q`; run the live MySQL workflow with:

```sh
DB_NAME=internship_career_portal_test APP_ENV=development ICP_MYSQL_INTEGRATION=1 pytest -q tests/test_mysql_integration.py
```
