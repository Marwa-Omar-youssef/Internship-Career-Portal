# Internship & Career Portal (ICP)

A beginner-friendly Flask and MySQL MVC web app that connects students with internship and entry-level opportunities and gives recruiters tools to manage listings and applicants.

CSAI 203 – Introduction to Software Engineering, Fall 2026, Zewail City.

## Team

| Member | ID |
|---|---|
| Marwa Omar Youssef | 202401652 |
| Sarah Hossam Ahmed | 202402219 |
| Maryam Hamdy Seddek | 202401754 |

## Documents

- [Software Requirements Specification (Phase 2)](docs/CSAI203_SRS_Team_202401652.pdf)
- [Design Document (Phase 3)](docs/CSAI203_Design_Team_202401652.pdf)
- [Phase 4 audit](docs/phase4_audit.md) and [Phase 4 implementation report](docs/phase4_implementation_report.md)
- [Phase 5 integration and FR audit](docs/phase5_audit.md)
- [Deployment instructions](deployment/setup_instructions.md)

## Features

- Student and recruiter registration, login, logout, and role-specific pages.
- Student and company profiles; predefined skills from the existing database.
- Student résumé uploads (PDF only, maximum 5 MB); applications keep the résumé selected at submission.
- Opportunity search by keyword, filters, and publication/deadline sorting; saved favorites show closed or expired listings.
- Recruiter listing creation, draft/published/closed states, and required-skill tags.
- Applications, status tracking, eligible withdrawal, recruiter review, four independent review groups, private evaluation notes, and student-facing feedback.
- Interview scheduling and updates, notifications, and student skill-gap analysis.

## Requirements

- **Docker route:** Docker Desktop (or Docker Engine with the Compose plugin) only; see [Run with Docker](#run-with-docker).
- **Local route:** the items below.
- Python 3.10 or newer.
- MySQL 8.0 or newer, with the isolated `internship_career_portal_test` database and the 13 tables in `deployment/db/schema.sql`.
- The app does not drop tables or reset data. Local defaults target `internship_career_portal_test`; the demo seed is restricted to that database and is safe to run again.

## Setup

1. Create and activate a virtual environment, then install dependencies:

   ```bash
   python3 -m venv .venv
   source .venv/bin/activate       # Windows: .venv\\Scripts\\activate
   pip install -r requirements.txt
   ```

2. For a **new, empty test database only**, create and initialize `internship_career_portal_test`. This command rewrites the schema database name in a temporary stream; the tracked schema file remains unchanged:

   ```sh
   mysql --host=127.0.0.1 --port=3306 --user=root -p -e "CREATE DATABASE IF NOT EXISTS internship_career_portal_test CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
   sed 's/internship_career_portal/internship_career_portal_test/g' deployment/db/schema.sql | mysql --host=127.0.0.1 --port=3306 --user=root -p
   ```

   The application does not automatically create or migrate tables. For an existing test database, confirm that all 13 tables in `deployment/db/schema.sql` are present before starting the app. Never run local tests against `internship_career_portal`.

3. Copy `.env.example` to `.env` and set the local MySQL host, port, username, password, and `DB_NAME=internship_career_portal_test`. Keep `.env` private. The example sets `APP_ENV=development`; local development can leave `SECRET_KEY` blank, and the app creates a temporary random key on startup, so browser sessions end when the app restarts.
4. Start the app from the project root:

   ```bash
   python -m src.app
   ```

5. Open `http://127.0.0.1:5000`. Create a Student or Recruiter account.

Uploaded résumés are stored under `uploads/resumes` by default. This directory is created as needed and should be writable by the app. For production, set `APP_ENV=production`, set `SECRET_KEY` to a private random value of at least 32 characters using a secure local generator or secret manager, and set `SESSION_COOKIE_SECURE=true` behind HTTPS. Production startup fails if the secret is missing or weak. Do not use Flask's development server for production.

## Run with Docker

The repository includes a `Dockerfile` for the Flask app (served by gunicorn) and a `docker-compose.yml` that runs the app with MySQL 8.0. You need Docker Desktop (or Docker Engine with the Compose plugin).

1. Copy `.env.example` to `.env` (or edit your existing `.env`) and fill in the **Docker** section:
   - `SECRET_KEY`: a private random value of at least 32 characters. The container runs with `APP_ENV=production` and refuses to start with a blank or weak key. Generate one with `python -c "import secrets; print(secrets.token_urlsafe(48))"`.
   - `MYSQL_ROOT_PASSWORD` and `MYSQL_APP_PASSWORD`: new passwords for the container's MySQL root and application accounts.
   - `ICP_LOAD_DEMO_DATA=true` if you want the demo accounts from the table below (only for local demos).

   Compose stops with a clear message if a required value is missing. `.env` is never copied into the image.

2. Build and start:

   ```sh
   docker compose up -d --build
   docker compose ps          # wait until both services show (healthy)
   ```

   Open `http://localhost:8000` (change the port with `APP_PORT`).

3. Inspect and stop:

   ```sh
   docker compose logs -f app                 # application log
   docker compose logs db                     # MySQL log, including [icp-init] lines
   docker compose exec db mysql -uroot -p     # MySQL shell (root password from .env)
   docker compose down                        # stop; data is kept
   docker compose down -v                     # stop and DELETE the database and résumé volumes
   ```

How it works:

- **Database initialization.** On the first start (empty `mysql-data` volume), `deployment/docker/mysql-init/01-init-icp.sh` applies the unchanged `deployment/db/schema.sql` (13 tables) and loads the predefined skill list from the first statement of `deployment/db/seed.sql`. Demo accounts and listings are loaded only when `ICP_LOAD_DEMO_DATA=true`. Later starts reuse the volume, so changing these settings requires `docker compose down -v` (which deletes the data).
- **Readiness.** The app waits until MySQL accepts TCP connections (`service_healthy`). Both containers have health checks.
- **Persistence.** The named volumes `mysql-data` and `resume-uploads` keep the database and résumé PDFs across restarts and rebuilds.
- **Accounts.** The app connects as `MYSQL_APP_USER` (default `icp_app`), which has privileges only on the application database. MySQL is not published to the host. The app runs as an unprivileged user.
- **Database name.** The container uses `internship_career_portal` by default (`DOCKER_DB_NAME`). It is a separate MySQL instance, so it never touches the local `internship_career_portal_test` database.
- **HTTPS (NFR-02).** The stack serves plain HTTP on port 8000. In a real deployment, put a TLS-terminating reverse proxy in front of it and set `SESSION_COOKIE_SECURE=true` and `TRUST_PROXY=true`.

## Continuous integration

`.github/workflows/ci.yml` runs on every push and pull request:

1. **Unit and route tests:** `pytest -q` on Python 3.12, with no database needed.
2. **Live MySQL tests:** creates `internship_career_portal_test` from the schema and seed in a MySQL 8.0 service, then runs the 20-FR audit (`tests/test_mysql_fr_audit.py`).
3. **Docker:** builds the image, starts the compose stack with throwaway secrets, waits for both health checks, smoke-tests `/login` and checks that all 13 tables exist.

## Isolated Phase 4 demo data and manual browser checks

Use only `internship_career_portal_test` for local/manual browser checks. These commands create only that named test database and initialize its schema; they do not modify `internship_career_portal`:

```sh
mysql --host=127.0.0.1 --port=3306 --user=root -e "CREATE DATABASE IF NOT EXISTS internship_career_portal_test CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
sed 's/internship_career_portal/internship_career_portal_test/g' deployment/db/schema.sql | mysql --host=127.0.0.1 --port=3306 --user=root
```

Run schema initialization only when the test database is new or empty. The script uses `CREATE TABLE` statements and is not a schema migration for an existing database.

`deployment/db/seed.sql` adds repeatable local demo data only when the active database is `internship_career_portal_test`. It uses fully qualified test-database table names, checks the active database on every insert, and does not delete or update rows. It adds demo accounts, profiles, skills, and listings; résumé and application records are created only through the app.

To run it safely, first connect directly to the test database:

```sh
mysql --host=127.0.0.1 --port=3306 --user=root internship_career_portal_test
```

At the MySQL prompt, verify the selected database before sourcing the seed. Stop if the result is anything other than `internship_career_portal_test`:

```sql
SELECT DATABASE();
SOURCE deployment/db/seed.sql;
```

Or run the seed from the project root after the test schema exists:

```sh
mysql --host=127.0.0.1 --port=3306 --user=root internship_career_portal_test < deployment/db/seed.sql
```

Start the app with process-local settings so it uses the same isolated database without changing `.env`:

```sh
APP_ENV=development DB_HOST=127.0.0.1 DB_PORT=3306 DB_USER=root DB_PASSWORD='' DB_NAME=internship_career_portal_test python -m src.app
```

The seed credentials are for local testing only:

| Role | Email | Password |
|---|---|---|
| Student | `student.amira@example.test` | `StudentTest123!` |
| Student | `student.omar@example.test` | `StudentTest123!` |
| Recruiter | `recruiter.nour@example.test` | `RecruiterTest123!` |
| Recruiter | `recruiter.ahmed@example.test` | `RecruiterTest123!` |

The seed provides five published opportunities with future deadlines (four internships and one entry-level job), one expired published opportunity, and one draft. Students must upload a résumé through their profile before they can apply.

## Project structure

- `Dockerfile`, `docker-compose.yml`, `.dockerignore` – container build and the app + MySQL stack.
- `.github/workflows/ci.yml` – CI pipeline (tests, live MySQL audit, Docker build and smoke test).
- `deployment/docker/mysql-init/` – first-start database initialization for the MySQL container.
- `src/controllers/` – Flask routes and request handling.
- `src/models/` – MySQL data access and business rules.
- `src/templates/` – Jinja2 views.
- `src/static/` – CSS and JavaScript.
- `deployment/db/` – existing MySQL schema and idempotent skill seed.
- `docs/` – SRS and design document.

## Checks

The default `pytest -q` suite uses isolated fakes for database-facing tests and skips the opt-in live MySQL tests (`tests/test_mysql_*.py`). To run the live checks, first make sure `DB_NAME` is the isolated test database, then run:

```sh
DB_NAME=internship_career_portal_test APP_ENV=development ICP_MYSQL_INTEGRATION=1 pytest -q tests/test_mysql_fr_audit.py
DB_NAME=internship_career_portal_test APP_ENV=development ICP_MYSQL_INTEGRATION=1 pytest -q tests/test_mysql_integration.py
```

`tests/test_mysql_fr_audit.py` runs `tests/mysql_fr_audit_probe.py`, which exercises all 20 functional requirements through the real routes (113 checks). You can also run it directly with `APP_ENV=development python tests/mysql_fr_audit_probe.py` to see one PASS/FAIL line per check. Every live test asserts the selected database before writing, uses uniquely named data, and deletes only the rows it created. The two Phase 4 checks in `tests/test_mysql_integration.py` also expect data from the original local test database (user 11 and an existing résumé PDF under `uploads/`), so they fail on a freshly created database. Check Python syntax with `python -m compileall -q src tests`.

For manual browser testing, start the app with process-local test-database settings (the command below avoids changing `.env`):

```sh
APP_ENV=development DB_HOST=127.0.0.1 DB_PORT=3306 DB_USER=root DB_PASSWORD='' DB_NAME=internship_career_portal_test python -m src.app
```

The test database must be created and seeded as described above. Use the demo credentials only in this isolated local database. The live MySQL test supplements, and does not replace, the normal unit suite.
