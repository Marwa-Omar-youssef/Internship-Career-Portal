# Phase 5 Integration and Functional Requirement Audit

**Date:** 18 December 2026
**Branch:** `phase5/integration` (local; nothing pushed)
**References:** CSAI 203 Course Project Description (Fall 2026), ICP SRS (Phase 2), ICP Design Document (Phase 3)

This report records how the Phase 5 branches were integrated, the status of each of the 20 functional requirements before and after the Phase 5 fixes, and the evidence behind each status. "Verified" means the behaviour was exercised against the real `internship_career_portal_test` MySQL database through the Flask routes. A unit test with fakes alone does not count as verification.

## 1. Branch integration

| Step | Commit | Result |
|---|---|---|
| Merge `origin/Phase5/maryam` (FR-06–09) | `6f879e3` | 5 conflicted files resolved by hand; 2 corrupted files repaired (below) |
| Merge `origin/marwa_phase5` (FR-05, 11, 12, 13, 17, 19) | `800513a` | Clean merge |

### Conflict decisions (Maryam merge)

| File | Decision |
|---|---|
| `src/models/application.py` | Kept the transactional `withdraw`, the ownership-checked `feedback`/`update_group` and the duplicate-race handler from Phase 4. Added Maryam's `deadline_passed()` (now also accepts ISO date strings) and her explicit duplicate pre-check. |
| `src/models/resume.py` | Kept both sides: `for_recruiter()` ownership lookup and Maryam's `validate_pdf()`/`store()`. Added `check_upload()` so every upload route also rejects PDFs that are unreadable or encrypted. |
| `src/controllers/application_controller.py` | Expired, draft and closed listings return 404, and a student with no résumé goes to the profile page. Both behaviours are what Maryam's own `test_maryam_phase5.py` expects. Her `/my-applications/resume` route was kept and now uses the same validation and orphan-file cleanup as the profile upload. |
| `src/controllers/opportunity_controller.py` | Took Maryam's model-only version (no SQL in the controller). |
| `tests/test_student_opportunities.py` | Took Maryam's mocks (`Favorite.all`). |

### Corrupted files in the incoming branch

- `docs/CSAI203_Design_Team_202401652.pdf`: Maryam's commit replaced the 2.1 MB Design Document with a 3.9 MB file in which binary bytes had been converted to U+FFFD. It cannot be opened, so the existing valid PDF was kept. **Action for Maryam:** if a newer Design Document was intended, re-add it as a binary file (for example, upload it through GitHub's web interface).
- `src/templates/opportunity/details.html`: the incoming version had every HTML tag removed, so there was no Apply link and no skill-gap link, and Maryam's own detail-page test failed. The markup was restored, and her intended change (hide Apply when the listing is not Published) was kept.

Run on its own, Maryam's branch fails 8 of its own tests. They all pass on the integrated branch.

## 2. Functional requirement status

Live evidence comes from `tests/mysql_fr_audit_probe.py` (113 checks, run with `ICP_MYSQL_INTEGRATION=1 pytest tests/test_mysql_fr_audit.py`) and from the existing `tests/test_mysql_integration.py` journey.

| FR | Requirement | Before Phase 5 fixes | After | Evidence (live checks · main unit tests) |
|---|---|---|---|---|
| FR-01 | User registration | Complete and verified | Complete and verified | Register both roles, duplicate email and invalid role rejected · `test_user_registration`, `test_auth_routes`, `test_sarah_phase5` |
| FR-02 | Login and logout | Complete and verified | Complete and verified | Role dashboards, wrong password, logout ends session · `test_auth`, `test_auth_routes`, `test_nfr_security` |
| FR-03 | Student profile | Complete and verified | Complete and verified | University, year, interests, skills saved · `test_profiles`, `test_profile_transactions` |
| FR-04 | Recruiter profile | Complete and verified | Complete and verified | Company fields saved; students blocked · `test_profiles`, `test_recruiter_dashboard` |
| FR-05 | Create/manage listings | **Implemented, needs fixes** | Complete and verified | Draft (no publish date) → publish (date recorded) → close; ownership; past deadline and missing fields rejected. **Fixed:** a closed listing could be re-published through Edit; the Design's publish sequence requires a current-status check. · `test_listing_workflow`, `test_marwa_phase5`, `test_phase5_fr_fixes` |
| FR-06 | Browse and search | Complete and verified | Complete and verified | Keyword over title/company/skill, no-match message, drafts hidden · `test_maryam_phase5`, `test_student_opportunities` |
| FR-07 | Filter and sort | Complete and verified | Complete and verified | Type, work mode, location filters; deadline and newest sorts · `test_maryam_phase5`, `test_member2` |
| FR-08 | Submit application | Implemented, needs fixes (merge conflict) | Complete and verified | Submitted status, résumé reference, duplicate blocked, expired and closed listings rejected, no-résumé redirect · `test_maryam_phase5`, `test_student_opportunities`, `test_member2` |
| FR-09 | Upload/manage résumés | Implemented, needs fixes (merged upload route skipped the readable-PDF check) | Complete and verified | Valid PDF stored; .txt, header-only fake and >5 MB rejected; replacement keeps the submitted reference; owner-only access · `test_resume_view`, `test_sarah_phase5`, `test_phase5_merge_regressions` |
| FR-10 | Track application status | **Partially implemented** | Complete and verified | Status and submission date shown; student sees only their own rows. **Fixed:** the SRS asks for "status updates", so a *Last updated* column (`last_updated_at`) was added. · `test_maryam_phase5`, `test_phase5_fr_fixes` |
| FR-11 | View/manage applicants | Complete and verified | Complete and verified | Board, profile, résumé, status filter; other recruiter gets 404 for board, application and résumé · `test_marwa_phase5`, `test_recruiter_dashboard` |
| FR-12 | Application decisions | Complete and verified | Complete and verified | Valid chain Submitted→Under Review→Shortlisted→(interview)→Accepted; invalid jumps, direct *Interview Scheduled*, other recruiters and terminal states rejected · `test_status_workflow`, `test_business_rules`, `test_marwa_phase5` |
| FR-13 | Schedule interviews | Complete and verified | Complete and verified | Schedule → *Interview Scheduled*; update edits the same record; past date and non-shortlisted rejected; student sees details · `test_marwa_phase5` |
| FR-14 | In-app notifications | Complete and verified | Complete and verified | New application, status change, interview and withdrawal notifications; list; mark-read is limited to the user's own notifications · `test_marwa_phase5` |
| FR-15 | Favorites | **Implemented, needs fixes** | Complete and verified | **Fixed:** (1) every favorite was flagged "Closed or expired" because the template read `status` instead of `listing_status`; (2) students could favorite other recruiters' draft listings; (3) favoriting a missing listing caused an HTTP 500 (foreign-key error). · `test_phase5_fr_fixes` |
| FR-16 | Skill gap analysis | Complete and verified | Complete and verified | 50% match with matching and missing skills; no-tags message without a %; student with no skills sees all missing plus a prompt · `test_sarah_phase5`, `test_student_opportunities` |
| FR-17 | Shortlisting board | Complete and verified | Complete and verified | New applications start in *New Applicants*; four groups shown; moving a group leaves the status unchanged; invalid group rejected · `test_marwa_phase5`, `test_business_rules` |
| FR-18 | Withdrawal | Complete and verified | Complete and verified | Submitted withdrawn and kept in history; Accepted and other students' applications refused; recruiter notified; browser confirmation (`data-confirm`) · `test_maryam_phase5` |
| FR-19 | Notes and feedback | Complete and verified | Complete and verified | Feedback visible to the student; private note never shown to students; other recruiter blocked; 2000-character limit · `test_marwa_phase5` |
| FR-20 | Opportunity details | **Implemented, needs fixes** | Complete and verified | All SRS fields plus availability and Apply. **Fixed:** template markup lost in the merge; company contact information was not shown. · `test_maryam_phase5`, `test_phase5_merge_regressions`, `test_phase5_fr_fixes` |

Other fix: the navigation bar showed recruiters an *Opportunities* link that only bounced them back with an access error. Recruiters now see *Dashboard* and *My listings*.

## 3. Open points (not changed)

- **Listing location filter** matches the whole value exactly (`location=%s`). "Cairo" does not find "Cairo, Egypt". Tests in two members' suites pin this SQL, so it was left as is.
- **Published → Draft:** a recruiter can save a published listing back to Draft. The SRS neither allows nor forbids this. Only *Closed* was made read-only, because the Design's publish sequence requires that check.
- **Recruiter notification wording:** "New application received for listing #50." includes the listing number but not its title. Marwa's tests pin this wording.
- **`/my-applications/resume`** (Maryam) has no form linked from any page; résumé uploads happen on the profile page (UC-03). The route was kept and hardened.
- **Live résumé test:** `test_existing_relative_resume_opens_for_owner_and_applicant_recruiter` fails in this clone. It needs an existing PDF under `uploads/resumes/`, and that directory is not in Git. The same code path is unit-tested in `tests/test_resume_view.py`.

## 4. Non-functional requirements (status only)

| NFR | Status |
|---|---|
| NFR-01 Performance | Not yet load-tested (needs a 20-concurrent-user test) |
| NFR-02 Security | Hashing, RBAC, CSRF, cookie flags and headers covered by `test_nfr_security`; HTTPS works only through a TLS proxy (`TRUST_PROXY=true`), which has not been deployed or verified |
| NFR-03 Usability | Needs sessions with 5 first-time users per role |
| NFR-04 Data integrity | Verified live (duplicates, transitions, résumé references) |
| NFR-05 Compatibility | Needs manual cross-browser and 360 px checks |
| NFR-06 Maintainability | `tests/test_architecture.py`: no SQL in controllers; the exception list is now empty |

## 5. Final compliance follow-up (2026-12-18)

The final compliance audit re-checked the points above.

| Point | Outcome |
|---|---|
| Published → Draft | **Fixed.** `LISTING_TRANSITIONS` in `business_rules.py` is enforced in `JobListing.save`; published listings show "Save changes" only |
| `/my-applications/resume` without a form | **Fixed.** My applications shows the latest résumé and an upload form |
| Live résumé test needing local files | **Fixed.** The test now creates and removes its own data and PDF. The journey test finds the seeded recruiter by e-mail. Both pass on a fresh database, and CI now runs them |
| New: connection pool exhaustion | **Fixed.** More simultaneous requests than pooled connections returned HTTP 500; requests now wait for a free connection (`DB_POOL_SIZE`, `DB_POOL_TIMEOUT`) |
| Location filter exact match | **Unchanged.** It satisfies FR-07 as written. A partial match would mean rewriting two members' tests, so it is left for a team decision |
| Notification wording | **Unchanged** (pinned by Marwa's tests) |

The NFR status in section 4 is superseded by `docs/nfr/README.md`: NFR-01, 02, 04 and 06 are verified; NFR-05 is verified in Chrome and Firefox; NFR-03 and the Safari and Edge runs need people.
