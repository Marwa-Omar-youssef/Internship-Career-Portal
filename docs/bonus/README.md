# Bonus work: technical notes

Technical notes for the CSAI 203 bonus items, written to help explain the code. They do not
replace the team's Bonus Report, which must be written by the team. Each item was built on its own
`bonus/*` branch, cut from `phase5/integration`.

| Item | Branch | Main files | Tests |
|---|---|---|---|
| 1A Blueprints | `bonus/blueprints` | `src/controllers/__init__.py`, `src/app.py` | `tests/test_bonus_blueprints.py` |
| 1B Application Factory | `bonus/app-factory` | `src/config.py`, `src/app.py` | `tests/test_bonus_app_factory.py` |
| 1D Singleton, Adapter, Strategy | `bonus/design-patterns` | `src/core/db_singleton.py`, `src/core/pdf_adapter.py`, `src/core/ranking.py`, `src/models/skill_gap.py` | `tests/test_bonus_design_patterns.py` |
| 3 test_client integration & coverage | `bonus/test-coverage` | `.github/workflows/ci.yml`, `requirements.txt` | `tests/test_bonus_http_integration.py` |
| 1C Repository Pattern | `bonus/repository-pattern` | `src/repositories/*`, `src/models/*` | `tests/test_bonus_repository_pattern.py`, `tests/test_architecture.py` |
| 2 Requirements evolution (FR-21 to FR-25) | `bonus/req-evolution` | `src/core/ranking.py`, `src/models/applicant_export.py`, models, controllers and templates listed below; `docs/bonus/srs_v2/`, `docs/bonus/design_v2/`, `docs/bonus/diagrams/` | `tests/test_bonus_new_frs.py` |

## 1A: Domain-based Flask Blueprints

**What it is.**
- Each controller module (`src/controllers/*_controller.py`) is one Flask `Blueprint` for one
  feature area, for example `listing`, `applicant` or `interview`.
- `src/controllers/__init__.py` groups the 11 blueprints into four domains: `auth`, `student`,
  `recruiter` and `shared` (`BLUEPRINT_DOMAINS`).
- `create_app()` registers them with `register_blueprints(app)`.
- The role guard in `src/app.py` builds its "Students only" and "Recruiters only" lists from
  the same domains, so a new blueprint only has to be added in one place.

**History.** The team already split the routes into per-feature blueprints in Phase 4. This
branch adds the domain grouping and the shared registration, and makes the role guard use them.
URLs did not change.

**Benefits.**
- Each feature's routes are in one small file.
- Access rules follow the domain a blueprint belongs to.
- Features can be added without touching the others.

**Trade-offs.**
- More modules and imports.
- Blueprints share one app-wide `before_request` guard. That keeps access control in one place,
  but it means the guard has to know about the domains.

## 1B: Application Factory, `create_app(config_name)`

**What it is.** The app is not a module-level object configured at import time. Instead,
`create_app(config_name)` builds a new Flask app on each call:

1. It picks a settings class: `'development'`, `'testing'` or `'production'`. Without a name,
   `APP_ENV` decides, and production is the default when nothing is set.
2. It loads that class into `app.config`.
3. It checks the settings with `_check_configuration`.
4. It registers the 11 blueprints, the CSRF/role guard and the security headers.

| Class | Purpose | Key settings |
|---|---|---|
| `Config` | shared settings | database, uploads, cookies, proxy, pool |
| `DevelopmentConfig` | local work | `DEBUG = True`; may run without a `SECRET_KEY` (random key per start) |
| `TestingConfig` | automated tests | `TESTING = True`; `DB_NAME` from `TEST_DB_NAME`, and it **must end in `_test`** |
| `ProductionConfig` | Docker / server | needs a strong `SECRET_KEY` (≥ 32 chars), else start-up fails |

**Where it is used.**
- Docker runs `gunicorn src.app:app` with `APP_ENV=production`.
- `tests/conftest.py` sets `APP_ENV=testing`, and the CI unit job does the same.
- Most route tests call `create_app(SomeTestSettingsClass)`. A class is accepted as well as a
  name, so the existing 480 tests did not need changing.

**What changed and why.** The secret key used to be checked when `src/config.py` was imported.
That meant importing the module could fail, and the check depended on global state. The check
now runs inside the factory (`_check_configuration`), so each app is validated for its own
environment.

**Benefits.**
- Each test gets its own app with its own settings, so nothing leaks between tests.
- The test configuration cannot point at a real database.
- Production refuses unsafe settings at start-up, not at the first request.

**Trade-offs.** It adds one indirection: you have to know which configuration a running app
uses. `app.config['ENV_NAME']` tells you. The project uses no Flask extensions (the database
pool is our own `Database` class), so the factory has no extensions to initialise. The pool
already reads its settings from the active app, keyed by those settings, so apps with different
databases never share connections.

## 1C: Repository Pattern, `src/repositories/`

**What it is.** Each request now passes through three layers:

```
Controller  ──calls──▶  Model  ──calls──▶  Repository  ──▶  MySQL / résumé files
(HTTP, forms,          (business rules:    (SQL and file I/O only,
 flash, render)         transitions,        no rules, no Flask)
                        ownership, dates)
```

**Responsibilities.**
- **Repositories (12 modules)** hold all the SQL and all résumé file reading and writing.
  - Each table group has its own repository, for example `ApplicationRepository`,
    `JobListingRepository` and `UserRepository`.
  - Résumé rows are in `ResumeRepository`; the files on disk are in `ResumeFileRepository`.
- **Models** keep the same method names as before, so the controllers barely changed. They now
  contain only rules: valid status transitions, "only shortlisted applications get interviews",
  "only open listings can be saved", and so on. They then call the repositories.
- **Controllers** call models only. Two parts of the code changed:
  - The profile pages used to open a database transaction in the controller. They now call
    `Student.save_profile(...)` and `Recruiter.save_profile(...)`.
  - Résumé file deletion and path checks were in the controllers. They are now in
    `Resume.discard(...)` and `Resume.file_path(...)`.

**Transactions: the "unit of work".** Some rules must be checked *inside* a transaction. For
example, `Application.update_status` locks the row (`SELECT … FOR UPDATE`), checks the
transition, then updates the row and adds a notification. The model opens
`Repository.transaction()` and passes the cursor to the repository methods. As a result:
- every SQL statement is still in a repository;
- the rule is still in the model;
- the status change and its notification are saved together or not at all.

**Enforced by tests.** `tests/test_architecture.py` reads the source code and fails if:
- any file outside `src/repositories/` (and `db_singleton.py`) contains SQL;
- a model imports the database module;
- a controller uses `Database` or imports a repository.

`tests/test_bonus_repository_pattern.py` checks that:
- the rules stay in the models;
- a refused change rolls back without writing anything;
- profile saves are one unit of work;
- résumé files are never served from outside the upload folder.

**Existing tests.** Seven teammates' test files used to replace `query`/`execute` inside a model
module. Since that SQL now lives in a repository module, only their *import or patch target* was
updated (for example `src.models.job_listing.query` became
`src.repositories.job_listing_repository.query`). No assertion was changed or removed. The live
MySQL tests, including the 113-check FR probe, pass against the real database through the new
layer.

**Benefits.**
- Storage can change (another database, files in cloud storage) without touching rules or
  controllers.
- Rules can be tested with fake repositories.
- Each layer is small and has one job.

**Trade-offs.**
- There are more files, and a simple read goes through one extra call (`Model.get` →
  `Repository.get`).
- Transactions that mix rules and writes need the cursor passed explicitly from the model to
  the repository methods.

## 1D: Singleton, Adapter and Strategy

The course asks for at least two of these patterns. ICP uses all three, each where it solves a
real problem.

**Singleton: `Database` in `src/core/db_singleton.py`.** The whole app shares one MySQL
connection pool per database target, held in the class attribute `Database._pools`. Every
repository borrows a connection with `Database.get_connection()` and returns it when done.
- *Why:* opening a new MySQL connection per query is slow. A single shared pool also caps the
  number of connections; requests that find no free connection wait up to `DB_POOL_TIMEOUT`.
- *Trade-off:* shared global state. Tests must replace it (`tests/conftest.py` does), and the
  pools are keyed by the settings so different configurations never share connections.

**Adapter: `PypdfAdapter` in `src/core/pdf_adapter.py`.** `Resume.is_readable_pdf()` (FR-09) needs
to know whether an upload is a real, unencrypted PDF with pages. The application only knows the
small `PdfInspector` interface (`is_readable`, `page_count`). `PypdfAdapter` translates those
calls into the third-party `pypdf.PdfReader` API and its exceptions.
- *Why:* only one file depends on pypdf. A library change or a breaking pypdf release is
  handled in the adapter, and tests can pass a fake inspector.
- *Trade-off:* one more class and interface for a single library call.

**Strategy: `RankingStrategy` in `src/core/ranking.py`.** Each "Sort" option on the opportunities
page is a strategy class with the same `rank(listings, context)` method: `NewestFirst`,
`DeadlineFirst` and `OldestFirst`. `JobListing.search()` asks `ranking_for(sort)` for the
strategy and applies it without knowing how it ranks. Unknown values fall back to newest first.
- *Why:* adding an ordering means adding one class to `RANKING_STRATEGIES`; no controller or
  query changes. Bonus 2 uses this to add "Best skill match".
- *Trade-off:* the repository's SQL still orders the rows first, so the database-backed
  strategies repeat an order the database already gives. They are kept so every option is
  handled the same way.

**Also in this branch.** The FR-16 skill comparison was calculated inside
`skill_gap_controller`. It now lives in the `SkillGap` model (`src/models/skill_gap.py`), so the
controller has no business logic. Bonus 2's ranking reuses it.

## 2: Requirements evolution (SRS v2.0, Design v2.0, FR-21 to FR-25)

Five new functional requirements were added after the Phase 3 design, bringing the total to 25.
They extend existing features and stay inside the SRS scope: no administrator role, no AI
recommendation, no email or SMS, no external integration, and no database schema change.

| FR | What it does | Where | Route |
|---|---|---|---|
| FR-21 Sort by skill match | Orders open listings by the share of required skills the student has (the FR-16 rule), shows "NN% skill match"; ties by deadline; listings without required skills last | `BestSkillMatch` in `src/core/ranking.py` (a new Strategy), `JobListing.match_context`, `JobListingRepository.skill_ids_for`, `opportunity/list.html` | `GET /opportunities?sort=match` |
| FR-22 Mark all notifications read | One action marks all of the user's notifications read; unread count on the notifications page and the student dashboard | `Notification.mark_all_read`, `unread_count`, `NotificationRepository.mark_all_read` | `POST /notifications/read-all` |
| FR-23 Closing-soon reminders | "Closing soon" section on Favorites: saved, published, deadline within 7 days, not applied yet | `Favorite.closing_soon`, `FavoriteRepository.for_student` (adds `applied`) | `GET /favorites` |
| FR-24 Duplicate listing | Copies an owned listing and its skills as a new Draft ("Copy of …"; a past deadline becomes today) in one transaction | `JobListing.duplicate`, `copy_title`, `JobListingRepository.lock_owned_copy_source`, `copy_skills` | `POST /recruiter/listings/<id>/duplicate` |
| FR-25 Export applicants as CSV | Owner-only CSV of name, email, university, major, status, review group, submitted at; no private notes; formula-like cells neutralised | `src/models/applicant_export.py` | `GET /recruiter/applicants/<id>/export.csv` |

**Tests.** `tests/test_bonus_new_frs.py` has 17 unit and route tests (the course asks for at least
4) and one live MySQL test that runs all five FRs through `app.test_client()` and removes its rows.
`tests/test_nfr_security.py` includes the new routes in its role access matrix.

**Documents.** The original SRS and Design PDFs in `docs/` are unchanged. The v2.0 documents are
separate copies, built by scripts so every change can be traced:

| Deliverable | Editable source | PDF |
|---|---|---|
| SRS v2.0: FR-21 to FR-25, Figures 5 and 6 (use case diagrams), IEEE descriptions UC-13 to UC-17 | `srs_v2/CSAI203_SRS_v2_Team05_202401652.docx` (built by `srs_v2/make_srs_v2.py`) | `srs_v2/CSAI203_SRS_v2_Team05_202401652.pdf` |
| Design v2.0: Section 3.4 (patterns, Table 17), updated class diagram (Figure 2), new sequence diagrams SD7 to SD10 (Figures 15 to 18) | `design_v2/CSAI203_Design_v2_Team05_202401652.docx` (built by `design_v2/make_design_v2.py`) | `design_v2/CSAI203_Design_v2_Team05_202401652.pdf` |
| UML diagrams | `diagrams/*.py` (drawn as SVG by `diagrams/uml.py`) | `diagrams/*.svg`, `diagrams/*.png` |

Rebuild (macOS with Microsoft Word). The inputs are the team's Word files of the submitted documents, which are
not in the repository: the Phase 2 SRS (`CSAI203_SRS_Team_202401652.docx`) and the Phase 3 Design Document
(`ICP_Design_Document_Fixed_HD_Landscape.docx`). They are only read.

```bash
cd docs/bonus/diagrams && python3 usecase_diagrams.py && python3 class_diagram.py && python3 sequence_diagrams.py && sh render.sh
cd ../../.. && PYTHON=<python with python-docx, pypdf, PyMuPDF and Pillow> sh docs/bonus/build_docs.sh srs  <original SRS .docx>
PYTHON=<same> sh docs/bonus/build_docs.sh design <original Design .docx>
```

The file names follow the course pattern `CSAI203_<document>_<TeamID>_<RepresentativeID>` with
Team ID `Team05` (team number 05) and representative ID 202401652, as in the team's Phase 2 file
`CSAI203_SRS_Team05_202401652.docx`.

## 3: Flask test-client integration suite and coverage (≥ 80%)

**Integration suite.** `tests/test_bonus_http_integration.py` drives one end-to-end journey with
`app.test_client()`. Every step is a real HTTP request through route → controller → model →
repository → MySQL (and résumé files); nothing is mocked. The journey covers:
- registration, including a duplicate e-mail;
- login, including a wrong password;
- the company profile;
- publishing a listing with a required skill;
- the student profile with a PDF résumé;
- search, favorites and the skill gap;
- applying;
- the recruiter's applicant board, including opening the résumé PDF (another student gets 404);
- a status change, a private note and student-facing feedback;
- the student's view (feedback shown, private note hidden);
- marking a notification read;
- role separation and logout.

It also adds to the existing `test_client` suites:
- `tests/test_mysql_integration.py`: the recruitment journey;
- `tests/mysql_fr_audit_probe.py`: 113 checks covering all 20 FRs.

These tests write only to `internship_career_portal_test`, and only when
`ICP_MYSQL_INTEGRATION=1` is set. Each deletes exactly the rows it created.

**Coverage in GitHub Actions.** `pytest-cov` measures `src/controllers` and `src/repositories`,
and the build fails below 80% (`--cov-fail-under=80`). The table is written to the job summary
page of each run, which you can screenshot for the Bonus Report.
- "Unit and route tests" job: the whole unit suite.
- "Live MySQL tests" job: the whole suite plus the live MySQL and `test_client` integration tests.

| Run (local, 2026-12-19) | Tests | Coverage of controllers + repositories |
|---|---|---|
| Unit suite (`APP_ENV=testing`), before bonus 2 | 614 passed, 4 skipped | 92.4% |
| Full suite with live MySQL (`ICP_MYSQL_INTEGRATION=1`), before bonus 2 | 618 passed | 95.5% |
| Unit suite, with bonus 2 | 644 passed, 5 skipped | 91.8% |
| Full suite with live MySQL, with bonus 2 | 649 passed | 95.9% |

Run it locally:

```bash
pytest -q --cov=src/controllers --cov=src/repositories --cov-report=term-missing --cov-fail-under=80
```
