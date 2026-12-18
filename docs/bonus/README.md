# Bonus work: technical notes

Technical notes for the CSAI 203 bonus items, written to help explain the code. They do not
replace the team's Bonus Report, which must be written by the team. Each item was built on its own
`bonus/*` branch, cut from `phase5/integration`.

| Item | Branch | Main files | Tests |
|---|---|---|---|
| 1B Application Factory | `bonus/app-factory` | `src/config.py`, `src/app.py` | `tests/test_bonus_app_factory.py` |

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
