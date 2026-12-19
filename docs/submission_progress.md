# Submission progress: Phase 5 and Bonus

The team's working checklist until both Moodle submissions are made. Update the **Status** and **Verified** columns in the
same commit as the work. Statuses: **DONE** (verified, evidence named), **OPEN** (work remaining), **WAITING** (blocked on
another item). Nothing in this file is a result: results live in the evidence files it points to.

Last full audit: 2026-12-19, on `phase5/integration` after merging `main` (b4c2d4a): unit suite 594 passed / 3 skipped,
statement coverage 93%; live MySQL 3 passed (FR probe 113/113); Docker + HTTPS: NFR-02 10/10, journey 31/31 and 3/3 after
a restart, NFR-01 passed; Chrome and Firefox 44/44 page checks. `main` has failed CI since PR #8 was merged (see G2).

Source of truth: the course description *CSAI203 Course Project 2026*, Phase 5 and "Bonus Opportunities".

## 1. Already verified

| Requirement | Evidence | Verified |
|---|---|---|
| FR-01 to FR-20 implemented and tested | `tests/mysql_fr_audit_probe.py` (113 checks), `tests/e2e/http_journey.py`, CI job "Live MySQL tests" | 2026-12-19 |
| MVC architecture, NFR-06 | `tests/test_architecture.py` | 2026-12-19 |
| NFR-01 performance | `docs/nfr/evidence/nfr01_results.json`, CI step "NFR-01 load test" | 2026-12-19 |
| NFR-02 security / HTTPS | `docs/nfr/evidence/nfr02_https_results.json`, `tests/test_nfr_security.py` | 2026-12-19 |
| NFR-04 data integrity | FR probe, schema constraints | 2026-12-19 |
| NFR-05 Chrome and Firefox | `docs/nfr/evidence/nfr05/` (44 screenshots), `nfr05_results.json` | 2026-12-19 |
| Dockerfile, compose, HTTPS proxy | CI job "Build and verify Docker deployment" | 2026-12-19 |
| ≥ 12 unit tests; CI on every push and PR (tests + Docker build) | `tests/`, `.github/workflows/ci.yml` | 2026-12-19 |
| Schema, seed, `.env.example` | `deployment/db/`, `.env.example` | 2026-12-19 |
| Final Report structure, cover page (team 05), required sections | `FinalReport.pdf` (8 pages) | 2026-12-19 |
| Bonus 1A, 1B, 1C, 1D, 2 (code and 17 + 1 tests), 3 (test_client suite, ≥ 80 % gate in CI) | branch `bonus/req-evolution`, `docs/bonus/README.md` | 2026-12-19 |
| SRS v2.0 and Design v2.0 (.docx and .pdf), UML diagrams | `docs/bonus/srs_v2/`, `docs/bonus/design_v2/`, `docs/bonus/diagrams/` (on `bonus/req-evolution`) | 2026-12-19 |
| Original Phase 2 SRS and Phase 3 Design unchanged | same blob on `main`, `phase5/integration`, `bonus/req-evolution` | 2026-12-19 |

## 2. Open tasks

| # | Task | File and location | Action | Who | Status |
|---|---|---|---|---|---|
| P1 | NFR-03 usability sessions | `docs/nfr/nfr03_usability_protocol.md` (whole protocol) | Run 5 real first-time students and 5 real first-time recruiters (different people). Copy `docs/nfr/nfr03_results_template.csv` to `docs/nfr/nfr03_results.csv`, one row per participant, codes S1-S5 / R1-R5, no names. Fill in the sign-off table in section 8 of the protocol | Marwa (moderator), Maryam (observer); participants | OPEN |
| P2 | NFR-03 figures in the report | `docs/final_report/FinalReport.html`, section 2.3, row "03 Usability" | Run `python tests/nfr/nfr03_summary.py` and copy its counts, median times and problems into the row; set the status to Met or Not met as the tool reports; replace the sentence "No participants have been tested…" in `docs/nfr/README.md` | Marwa | WAITING (P1) |
| P3 | NFR-05 Safari | `tests/nfr/nfr05_safari_check.py` | Safari > Settings > Developer > "Allow remote automation" (checked 2026-12-19: still off, safaridriver refuses the session); start the app; run the script; commit what it writes to `docs/nfr/evidence/nfr05/`. Playwright's WebKit build crashes on launch on this Mac (macOS 26), and is not the Safari app anyway | Sarah (her Mac has Safari 26.0.1) | OPEN |
| P4 | NFR-05 Edge | `tests/nfr/nfr05_browser_check.py --browsers msedge` | Install Microsoft Edge; run; commit the evidence (2026-12-19: Edge is not installed on Sarah's Mac) | Maryam (or whoever installs Edge) | OPEN |
| P5 | NFR-05 row in the report | `FinalReport.html` section 2.3, row "05 Compatibility", and the yellow box under the table | Add the Safari and Edge results, set Met if all four browsers pass, delete the box | Maryam | WAITING (P3, P4) |
| P6 | Manual testing section | `FinalReport.html` section 2.4 (yellow box) | Write who tested which flows, on which devices and browsers, what was found and what changed | All three, each their own part | OPEN |
| P7 | Team contributions | `FinalReport.html` section 5 (yellow box) | Each member writes their own paragraph: FRs, files, tests, branches and PRs, Phase 5 role, short reflection | Sarah, Maryam, Marwa (each their own) | OPEN |
| P8 | Review and rebuild the Final Report | `FinalReport.html` note before section 1; then `sh scripts/build_final_report.sh --final` | Everyone reads the whole report, delete the note, rebuild; the script must report no open items and about 8 pages | All; last editor rebuilds | WAITING (P2, P5-P7) |
| G1 | Marwa's own Phase 5 pull request | GitHub, branch `marwa_phase5` | Marwa opens a PR `marwa_phase5` → `main` from her own account, describing her FRs (applicant board, interviews, status rules, `tests/test_marwa_phase5.py`). Open it **before** PR #6 is merged | Marwa | OPEN |
| G2 | Maryam's PR #5 | GitHub PR #5 (`Phase5/maryam`) | Merged into `main` on 2026-12-19 with two regressions: the apply route sent a student without a résumé to /my-applications (failing unit test and live FR probe) and the Design Document PDF was the corrupted copy from 9d8ebd8. Both repaired in the merge commit b4c2d4a on `phase5/integration`; `main` is fixed when PR #6 is merged. `tests/test_submission_documents.py` now guards the PDFs | Sarah | DONE (in PR #6) |
| G3 | Reviews | GitHub PRs #6 to #12 | Maryam and Marwa read and review each PR (a review comment or approval) | Maryam, Marwa | OPEN |
| G4 | TA access | GitHub repository settings | The repository is public; confirm with the TA, or add the TA as a collaborator | Marwa (admin) | OPEN |
| G5 | Merge into `main` | PRs #6 → #7 → #9 → #10 → #11 → #12 | PR #8 (bonus 1C, which contains 1B) was already merged on 2026-12-19, before #6 and #7. Merge #6 next, only after P1-P8 and the team's approval, and only with green CI. Never delete a branch | Team approval, then Sarah | WAITING |
| B1 | CI coverage screenshot | `docs/bonus/report/BonusReport.html` section 5 (yellow box); file `docs/bonus/report/ci_coverage.png` | After G5: GitHub → Actions → the run on `main` → "Unit and route tests" → Summary; screenshot the coverage table; save it as `docs/bonus/report/ci_coverage.png`; then `sh docs/bonus/report/build_report.sh` puts it in the PDF | Anyone | WAITING (G5) |
| B2 | Bonus Report review | `BonusReport.html` note before section 1 | All read it and both v2 documents, reword anything that is not yours, delete the note | All | OPEN |
| B3 | `main` commit in the Bonus Report | `BonusReport.html` section 6 (yellow box) | Paste the commit id that `scripts/make_bonus_zip.sh` prints (optional) | Marwa | WAITING (G5) |
| B4 | Trade-offs "in the Final Report" | course text (Mandatory Verification Rule) vs "do not include bonus material in Phase 5" | Ask the TA whether the Bonus Report section 2 and Design v2 section 3.4 are enough | Any member | OPEN |
| Z1 | Phase 5 ZIP | `scripts/make_submission_zip.sh Team05_Phase5` (run on `main`) | After G5 and P8; upload to the Phase 5 Moodle link | Marwa | WAITING |
| Z2 | Bonus ZIP | `scripts/make_bonus_zip.sh` (run on `main`) | After G5, B1, B2; upload to the Bonus Moodle link | Marwa | WAITING |
| D1 | Oral defence | all of 1A-1D, 2, 3 and Phase 5 | Every member can explain every bonus item | All | OPEN |

## 3. Log

| Date | Change | By |
|---|---|---|
| 2026-12-19 | Checklist created after the full audit | Sarah |
| 2026-12-19 | Merged `main` into `phase5/integration`, repaired the PR #5 regressions (G2), re-ran every check (see the audit line at the top) | Sarah |
