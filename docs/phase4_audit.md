# Phase 4 Initial Project Audit

**Audit date:** 5 December 2026
**Reviewed branch:** `main` at `4cb4e57` (`origin/main`)
**Working tree before implementation:** clean
**Scope:** source, route/template wiring, models, schema and seed files, existing tests, README/setup instructions, Git history, SRS, design document, official project instructions, and supplied CSAI 203 lab/support PDFs.

This is the pre-fix audit requested before implementation. Statuses below describe source-level evidence; passing unit tests do not establish working MySQL integration or browser workflows.

## Repository and architecture

The repository is a monolithic Flask application with a clear `src/controllers`, `src/models`, `src/templates`, and `src/static` layout. `src/app.py` creates the Flask app, registers eleven blueprints and applies session role checks and CSRF validation. MySQL access is centralized in `src/core/db_singleton.py`; the schema contains the 13 tables described by the design document. Résumé files are stored on disk and referenced by `resumes` rows. The app uses parameterized queries and transaction rollback for multi-write model operations.

Git is on `main`, tracking `origin/main`, with no uncommitted changes at audit start. The local repository contains retained feature branches for all three team members and the setup work. History shows merges for the existing member contributions. No branches were changed and no remote actions were taken.

## Critical findings

1. **Listing save and close requests fail CSRF validation.** `src/app.py` validates CSRF tokens on every POST. `src/templates/listing/form.html` and `src/templates/listing/list.html` do not include the required hidden token. As a result, a recruiter cannot save, publish, or close a listing through the rendered forms even though controller/model paths exist.
2. **Application status can bypass interview scheduling.** The SRS says `Shortlisted → Interview Scheduled` occurs through FR-13. The current review page exposes that status as a normal decision, and `Application.update_status` accepts it without an interview record. The interview workflow can also set this status, so the direct path bypasses the required operation.
3. **No live database or browser workflow could be verified at audit time.** The configured database is `internship_career_portal` on `localhost:3306`, but the connection attempt failed because no MySQL server was reachable. Existing tests primarily mock persistence. No evidence yet establishes actual schema compatibility, CRUD persistence, or a browser journey.
4. **Listing form validation has gaps.** Server-side validation checks required fields and selected enum/date values, but it does not verify submitted skill IDs against the skills table or enforce the duration length limit. A tampered skill value can reach a foreign-key write and produce an unhandled database error.
5. **Status and listing workflows lack focused regression tests.** The baseline suite has 69 passing tests, including authentication, profiles, security, opportunity search, application and résumé behavior, and pure status rules. It has no recruiter listing create/edit/publish/close tests, nor an end-to-end publish-to-student-visibility test.

## Existing strengths

- Passwords are hashed; registration creates the account and role profile in one transaction and handles duplicate emails.
- Session role checks protect Student and Recruiter route groups, and recruiter listing/applicant queries are scoped to recruiter ownership.
- Listing searches constrain results to published, unexpired rows; application submission rechecks publication, deadline, résumé ownership, and duplicate constraints in the model.
- The schema includes foreign keys, unique application/favorite constraints, one interview per application, and application status/review group enums.
- Résumé uploads enforce extension, size, readable PDF structure, and per-user download authorization. Each upload creates a new résumé record, preserving prior application references.
- Application review groups are distinct from application statuses; the schema default places new applications in `New Applicants`.
- Existing templates cover all agreed Phase 4 areas and additional SRS features, including interviews, notifications, favorites, notes/feedback, and skill-gap analysis.

## Preliminary traceability status

“Implemented, unverified” means source paths exist but this audit has not verified them end-to-end against MySQL and a browser. The status will be updated in the final implementation report after fixes and available checks.

| FR | Requirement | Pre-fix status | Audit evidence / gap |
|---|---|---|---|
| FR-01 | User Registration | Implemented, unit-tested; DB unverified | `auth_controller`, `User`, registration template, `users` plus role profile tables; no live MySQL. |
| FR-02 | Login and Logout | Implemented, unit-tested; DB unverified | `auth_controller`, `User.authenticate`, session and role checks; live session/database journey unverified. |
| FR-03 | Student Profile Management | Implemented, unit-tested; DB unverified | `profile_controller`, `Student`, `User`, student template and profile/skills/resume tables. |
| FR-04 | Recruiter Profile Management | Implemented, unit-tested; DB unverified | `profile_controller`, `Recruiter`, `User`, recruiter template and profile tables. |
| FR-05 | Create and Manage Opportunity Listings | **Blocked by CSRF; incomplete validation** | Listing controller/model/templates/schema exist; forms cannot POST; no listing regression tests. |
| FR-06 | Browse and Search Opportunities | Implemented, unit-tested; DB unverified | `opportunity_controller`, `JobListing.search`, opportunity list/detail templates and listing tables. |
| FR-07 | Filter and Sort Listings | Implemented, unit-tested; DB unverified | Query supports type, location, work mode, newest/oldest/deadline; live SQL unverified. |
| FR-08 | Submit Opportunity Application | Implemented, unit-tested; DB unverified | Application controller/model and confirmation template; persistence, notifications and constraints unverified against MySQL. |
| FR-09 | Upload and Manage Résumés | Implemented, unit-tested; DB unverified | Profile controller upload and resume model/table; replacement preserves old rows by adding a new version. |
| FR-11 | View and Manage Applicants | Implemented, unit-tested; DB unverified | Applicant controller/model, board/review templates; ownership logic exists; live query unverified. |
| FR-12 | Update Application Decisions | **Partially implemented** | Transition map exists, but direct transition to `Interview Scheduled` bypasses FR-13; no persistence integration test. |
| FR-17 | Applicant Shortlisting Board | Implemented, unit-tested at rules level; DB unverified | Board and model methods exist; group changes are separate from status; MySQL workflow unverified. |

## Reference materials reviewed

- Phase 2 SRS: all 20 functional requirements, use cases, constraints, data dictionary, and status rules.
- Phase 3 Design Document: monolithic Flask/MySQL MVC architecture, 13-table ER design, file storage, class/sequence descriptions, and UI flows.
- CSAI 203 Fall 2026 project instructions: Phase 4 minimum of 10 functional requirements, report traceability, MVC, retained per-member branches, pull requests/merges, and ZIP submission matching the main branch.
- Supplied lab set and supporting handouts: Git branching/history, HTML/CSS/JavaScript responsibilities, Flask routes/Jinja templates, SRS/use cases, design class/sequence diagrams, Flask Blueprints/MVC, MySQL persistence and transactions, and OOP practices.

## Baseline checks

- `pytest -q`: **69 passed** (baseline, before code changes).
- Flask route map: app imports and 27 application routes register successfully.
- MySQL read-only connection check: **failed to connect** to configured `localhost:3306`; no schema or CRUD verification possible at this time.
- Browser journey: not yet run; live MySQL is unavailable and listing POSTs fail CSRF based on source inspection.

## Follow-up investigation and implementation

The initial audit was performed on `main` before MySQL access was granted. The current follow-up is on `feature/phase4-audit-fixes`; its existing edits were preserved.

### Recruiter dashboard root cause

The workspace’s effective `DB_NAME` was `internship_career_portal`, while the supplied users 11–13 and recruiter profiles 3–5 are in `internship_career_portal_test`. The source also used a single `_pool` initialized from module-level `Config`, ignoring the active Flask app’s DB settings. This could keep an app configured for the test database on a pool created for another database. The dashboard assumed a recruiter profile existed and indexed the `None` result. Separately, the recruiter profile GET route silently created a placeholder company profile from the user’s name.

The local `.env`, `.env.example`, and development default now point to `internship_career_portal_test`. The connection manager builds/reuses pools per complete target and uses `current_app.config` in requests. Stale account/role sessions are invalidated. A missing recruiter profile redirects to a form; a real profile is inserted only after valid company data is submitted.

### Verification performed

- Read-only check in `internship_career_portal_test`: confirmed all 13 tables and the supplied user/recruiter mapping. No connection or write targeted `internship_career_portal`.
- Opt-in real MySQL integration flow passed: recruiter login/dashboard; create draft, edit and publish; verify publication date and skill link; student search/details; upload and replace résumé while preserving the submitted résumé reference; submit and reject duplicate application; recruiter applicant board; update status and shortlisting group; schedule interview; verify notifications and committed data from a fresh pool checkout; withdraw a separate application; close the listing and verify student exclusion.
- Integration cleanup removed only uniquely identified test rows. A read-only post-check found zero test users/listings left and the original listing count of 8.
- Standard suite after fixes: 91 passed, 1 opt-in integration test skipped. Separate live integration run: 1 passed. Python compilation and `git diff --check` passed.
- Flask bound to `127.0.0.1:5000` with the test database. HTTP smoke checks for login, CSS, and JavaScript returned 200. The full workflow used Flask’s test client, not a graphical browser.

See [phase4_implementation_report.md](phase4_implementation_report.md) for the final twelve-requirement traceability, file list, exact commands, test results, and remaining submission checks.

## Follow-up résumé viewing fix

The upload workflow works; the HTTP 500 was isolated to the `/resume/<resume_id>` view route. Existing test-database rows include relative `file_path` values such as `uploads/resumes/<uuid>.pdf`, while `send_file` resolved those paths relative to Flask’s `src/` root. The actual PDF was present at the repository root, so the route raised `FileNotFoundError` for the incorrect `src/uploads/...` location. Absolute-path rows did not have this failure.

The route now resolves both legacy project-relative paths and absolute paths under the configured résumé storage root, rejects missing or escaping paths, serves inline `application/pdf`, and retains student and recruiter ownership checks. The upload code and résumé links in the profile/applicant templates were not changed. A real existing test-database PDF was served with HTTP 200 and exact bytes for its owner and authorized recruiter; another student and unrelated recruiter received 404. Unit tests cover relative/absolute paths, filenames with spaces, missing files, and traversal rejection.

Final verification after this fix: default suite 98 passed and 2 opt-in integration tests skipped; separate live MySQL run 2 passed. `python -m compileall -q src tests` and `git diff --check` passed.
