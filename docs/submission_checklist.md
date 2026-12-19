# Phase 5 submission checklist

The live task list, with owners and status, is `docs/submission_progress.md`. This page lists what the ZIP must contain.

The course requires one ZIP (for example `TeamID_Phase5.zip`) that **matches the exact state of `main` on GitHub**. Build it only after the final version is merged into `main`:

```bash
git checkout main && git pull
scripts/make_submission_zip.sh Team05_Phase5   # writes Team05_Phase5.zip and verifies it
```

The script uses `git archive`, so only committed files are included. `.env`, `.venv/`, `__pycache__/`, `uploads/` and other local files can never be packed. It stops if:

- local `main` differs from `origin/main`;
- `FinalReport.pdf` is missing;
- the ZIP does not list exactly the files tracked on `main`.

## Required contents (course Phase 5 "Final Deliverable Package")

| Course item | File(s) in the repository | Ready? |
|---|---|---|
| Complete source code, MVC | `src/` (controllers, models, templates, static, core) | Yes |
| Containerization | `Dockerfile`, `docker-compose.yml`, `.dockerignore`, `deployment/docker/mysql-init/`, HTTPS: `docker-compose.tls.yml`, `deployment/tls/Caddyfile` | Yes |
| CI/CD in `.github/workflows/` | `.github/workflows/ci.yml` | Yes. It must pass on GitHub before the merge |
| At least 12 unit test scripts and fixtures | `tests/` (34 unit test files, 672 tests, `conftest.py`), plus `tests/e2e/` and `tests/nfr/` | Yes |
| Schemas, seed data, configuration templates | `deployment/db/schema.sql`, `deployment/db/seed.sql`, `.env.example` | Yes |
| FinalReport.pdf (about 5–8 pages): testing and NFR verification, user documentation, technical documentation | `FinalReport.pdf` (source `docs/final_report/FinalReport.html`) | **Draft, 8 pages.** The team must complete the yellow boxes (see `docs/submission_progress.md`) |
| SRS and Design Document | `docs/CSAI203_SRS_Team_202401652.pdf`, `docs/CSAI203_Design_Team_202401652.pdf` | See the open items below |
| Supporting documents | `README.md`, `docs/user_guide.md`, `docs/api_endpoints.md`, `docs/testing.md`, `docs/nfr/`, `deployment/setup_instructions.md` | Yes |

## Must be done by people before submission

1. **NFR-03 usability sessions:** 5 students and 5 recruiters, using `docs/nfr/nfr03_usability_protocol.md`. Record the results in `docs/nfr/nfr03_results.csv`, then run `python tests/nfr/nfr03_summary.py` and copy its figures into FinalReport section 2.3.
2. **NFR-05 Edge** (Chrome, Firefox and Safari passed on 19 December 2026):
   - install Microsoft Edge, start the stack with demo data and run `tests/e2e/http_journey.py` (it creates the application the recruiter pages need);
   - run `tests/nfr/nfr05_browser_check.py --browsers msedge` and commit the evidence it produces.
3. **FinalReport.pdf:**
   - write the yellow sections in your own words: manual testing, NFR-03 results, team contributions;
   - review every other section;
   - rebuild and check the PDF with `sh scripts/build_final_report.sh --final` (it fails while any yellow box is left).
4. **GitHub:**
   - each member opens or updates their own pull request (see the GitHub status in the PR description);
   - CI must be green;
   - the team approves the merge of `phase5/integration` into `main`.
5. **ZIP:** build it from `main` with the script above, then upload it.

## Never include

- `.env` or any real password or secret key;
- `.venv/`, `__pycache__/`, `.pytest_cache/`;
- `uploads/` (real résumés);
- local database dumps;
- generated `caddy-root.crt` files.
