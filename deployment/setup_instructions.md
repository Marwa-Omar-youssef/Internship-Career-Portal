# Setup and deployment

## Option A: Docker (app + MySQL)

From the project root:

1. Copy `.env.example` to `.env` and set `SECRET_KEY` (at least 32 random characters), `MYSQL_ROOT_PASSWORD` and `MYSQL_APP_PASSWORD`. Set `ICP_LOAD_DEMO_DATA=true` only for a local demo.
2. Run `docker compose up -d --build`, then `docker compose ps` until both services are `healthy`.
3. Open `http://localhost:8000`.

The first start creates the 13 tables from `deployment/db/schema.sql` and loads the skill list (plus demo data if enabled) through `deployment/docker/mysql-init/01-init-icp.sh`. Data persists in the `mysql-data` and `resume-uploads` volumes. `docker compose down` stops the stack and keeps the data; `docker compose down -v` deletes it. See the README section "Run with Docker" for details and inspection commands.

### With HTTPS (NFR-02)

Run `docker compose -f docker-compose.yml -f docker-compose.tls.yml up -d --build` and open `https://localhost:8443`.

- A Caddy proxy terminates TLS and redirects HTTP (port 8080) to HTTPS.
- The app is reachable only through the proxy and runs with secure cookies and HSTS.
- For a public server, set `ICP_HOSTNAME` and remove `tls internal` from `deployment/tls/Caddyfile` to get a publicly trusted certificate.

See the README section "HTTPS (NFR-02)" for details.

## Option B: Local setup

1. Install Python 3.10+ and MySQL 8+.
2. From the project root, create a virtual environment and install the application dependencies:

   ```bash
   python3 -m venv .venv
   source .venv/bin/activate       # Windows: .venv\\Scripts\\activate
   pip install -r requirements.txt
   ```

3. Copy `.env.example` to `.env`. Set `DB_HOST`, `DB_PORT`, `DB_USER`, and `DB_PASSWORD` for your MySQL installation. Local work must use `DB_NAME=internship_career_portal_test`; do not point the application or tests at `internship_career_portal`.
4. Use the existing isolated test database. Do not re-run schema scripts against an existing installation. To initialize a new empty test database, follow the isolated schema instructions in README; those instructions substitute the test database name without changing the tracked schema file.
5. Start the app from the project root with `python -m src.app`, then visit `http://127.0.0.1:5000`.
6. Recruiters and Students can register from the login page. Student résumé PDFs are stored in `uploads/resumes` unless `UPLOAD_FOLDER` is configured.

For deployment without Docker, use a production WSGI server (gunicorn is in `requirements.txt`: `gunicorn --bind 0.0.0.0:8000 src.app:app`) behind HTTPS, set `APP_ENV=production`, provide a private random `SECRET_KEY` of at least 32 characters using a secure local generator or secret manager, and set `SESSION_COOKIE_SECURE=true`. Startup without `APP_ENV=development` rejects missing or weak secrets, including when the environment mode is not specified. Store the key in the deployment environment rather than in source control. Local HTTP development can leave `SESSION_COOKIE_SECURE=false`. Ensure the résumé upload directory is writable and backed up. Do not expose the Flask development server to the public internet.
