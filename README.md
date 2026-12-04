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
- MySQL 8.0 or newer, with the existing `internship_career_portal` database and the 13 tables in `deployment/db/schema.sql`.
- The app does not drop tables or reset data. `deployment/db/seed.sql` uses `INSERT IGNORE` to preserve existing skills.

## Setup

1. Create and activate a virtual environment, then install dependencies:

   ```bash
   python3 -m venv .venv
   source .venv/bin/activate       # Windows: .venv\\Scripts\\activate
   pip install -r requirements.txt
   ```

2. Copy `.env.example` to `.env` and set the local MySQL host, port, username, password, and database name. Keep `.env` private. The example sets `APP_ENV=development`; local development can leave `SECRET_KEY` blank, and the app creates a temporary random key on startup, so browser sessions end when the app restarts.
3. Ensure the existing database tables are present. If setting up a fresh local copy only, use the provided schema and seed scripts; never use them to reset an existing database. The seed uses `INSERT IGNORE`.
4. Start the app from the project root:

   ```bash
   python -m src.app
   ```

5. Open `http://127.0.0.1:5000`. Create a Student or Recruiter account.

Uploaded résumés are stored under `uploads/resumes` by default. This directory is created as needed and should be writable by the app. For production, set `APP_ENV=production`, set `SECRET_KEY` to a private random value of at least 32 characters using a secure local generator or secret manager, and set `SESSION_COOKIE_SECURE=true` behind HTTPS. Production startup fails if the secret is missing or weak. Do not use Flask's development server for production.

## Project structure

- `src/controllers/` – Flask routes and request handling.
- `src/models/` – MySQL data access and business rules.
- `src/templates/` – Jinja2 views.
- `src/static/` – CSS and JavaScript.
- `deployment/db/` – existing MySQL schema and idempotent skill seed.
- `docs/` – SRS and design document.

## Checks

Run automated tests with `pytest` and syntax checks with `python -m compileall src tests`.
