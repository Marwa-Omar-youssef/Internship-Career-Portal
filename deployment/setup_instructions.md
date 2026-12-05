# Local setup

1. Install Python 3.10+ and MySQL 8+.
2. From the project root, create a virtual environment and install the application dependencies:

   ```bash
   python3 -m venv .venv
   source .venv/bin/activate       # Windows: .venv\\Scripts\\activate
   pip install -r requirements.txt
   ```

3. Copy `.env.example` to `.env`. Set `DB_HOST`, `DB_PORT`, `DB_USER`, and `DB_PASSWORD` for your MySQL installation. Keep the configured database name as `internship_career_portal` unless your local name differs.
4. Use the existing database. Do not re-run schema scripts against an existing installation. For a new empty development database only, the schema creates the tables and the seed uses `INSERT IGNORE` for the predefined skills.
5. Start the app from the project root with `python -m src.app`, then visit `http://127.0.0.1:5000`.
6. Recruiters and Students can register from the login page. Student résumé PDFs are stored in `uploads/resumes` unless `UPLOAD_FOLDER` is configured.

For deployment, use a production WSGI server behind HTTPS, set `APP_ENV=production`, provide a private random `SECRET_KEY` of at least 32 characters using a secure local generator or secret manager, and set `SESSION_COOKIE_SECURE=true`. Startup without `APP_ENV=development` rejects missing or weak secrets, including when the environment mode is not specified. Store the key in the deployment environment rather than in source control. Local HTTP development can leave `SESSION_COOKIE_SECURE=false`. Ensure the résumé upload directory is writable and backed up. Do not expose the Flask development server to the public internet.
