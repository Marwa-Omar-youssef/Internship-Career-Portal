# Bonus work: technical notes

Technical notes for the CSAI 203 bonus items, written to help explain the code. They do not
replace the team's Bonus Report, which must be written by the team. Each item was built on its own
`bonus/*` branch, cut from `phase5/integration`.

| Item | Branch | Main files | Tests |
|---|---|---|---|
| 1B Application Factory | `bonus/app-factory` | `src/config.py`, `src/app.py` | `tests/test_bonus_app_factory.py` |
| 1C Repository Pattern | `bonus/repository-pattern` | `src/repositories/*`, `src/models/*` | `tests/test_bonus_repository_pattern.py`, `tests/test_architecture.py` |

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
