# Internship & Career Portal (ICP)

A beginner-friendly Flask and MySQL MVC web app that connects students with internship and entry-level opportunities and gives recruiters tools to manage listings and applicants.

## Features

- Student and recruiter registration, login, logout, and role-specific pages.
- Student and company profiles; predefined skills from the existing database.
- Student résumé uploads (PDF only, maximum 5 MB); applications keep the résumé selected at submission.
- Opportunity search by keyword, filters, and publication/deadline sorting; saved favorites show closed or expired listings.
- Recruiter listing creation, draft/published/closed states, and required-skill tags.
- Applications, status tracking, eligible withdrawal, recruiter review, four independent review groups, private evaluation notes, and student-facing feedback.
- Interview scheduling and updates, notifications, and student skill-gap analysis.

## Requirements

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

- `src/controllers/` – Flask routes and request handling.
- `src/models/` – MySQL data access and business rules.
- `src/templates/` – Jinja2 views.
- `src/static/` – CSS and JavaScript.
- `deployment/db/` – existing MySQL schema and idempotent skill seed.
- `docs/` – SRS and design document.

## Checks

The default `pytest -q` suite uses isolated fakes for database-facing unit tests and skips the opt-in live integration test. To run the real route/MySQL workflow, first ensure `DB_NAME` is the isolated test database, then run:

```sh
DB_NAME=internship_career_portal_test APP_ENV=development ICP_MYSQL_INTEGRATION=1 pytest -q tests/test_mysql_integration.py
```

That test asserts the selected database before writing, uses uniquely named data, and cleans only the rows it created. Check Python syntax with `python -m compileall -q src tests`.

For manual browser testing, start the app with process-local test-database settings (the command below avoids changing `.env`):

```sh
APP_ENV=development DB_HOST=127.0.0.1 DB_PORT=3306 DB_USER=root DB_PASSWORD='' DB_NAME=internship_career_portal_test python -m src.app
```

The test database must be created and seeded as described above. Use the demo credentials only in this isolated local database. The live MySQL test supplements, and does not replace, the normal unit suite.
