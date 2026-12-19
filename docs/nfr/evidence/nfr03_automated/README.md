# NFR-03: automated exploratory walk-through (developer testing)

> **This is not usability evidence for NFR-03.** A script written by the developers
> knows the portal, so it cannot be a first-time user and is not one of the ten
> participants. It shows only that both tasks *can* be completed through the visible
> interface, and where a first-time user may get stuck. NFR-03 is verified only by
> the moderated sessions in `../../nfr03_usability_protocol.md`.

- **Run:** 19 December 2026, 22:36, `python tests/nfr/nfr03_walkthrough.py`
- **Target:** local Docker stack with demo data (`ICP_LOAD_DEMO_DATA=true`), commit `a57a558`
- **Browser:** Google Chrome 159 (Playwright, headless), 1280 × 800
- **Method:** fresh accounts created through "Create an account"; every step uses only visible link and button names and field labels
- **Full log:** `walkthrough.json` (each step's action, page, heading, on-screen messages and time). The screenshots are named after the step number.

## Results

| Task (SRS NFR-03) | Completed | Steps | Success check |
|---|---|---|---|
| Student: search for an opportunity and submit an application (new account, no résumé yet) | Yes | 13 | "Data Science Internship" listed on My applications with status *Submitted* (`student_13.png`) |
| Recruiter: create and publish an opportunity listing (new account) | Yes | 5 | "Junior Web Developer" listed as *Published* in Your Listings (`recruiter_05.png`); a student finds it by search |

The script's own times (under 2 seconds per task) say nothing about how long people take, so they are not used for NFR-03.

## Findings

| # | Finding | Evidence | Risk for first-time users |
|---|---|---|---|
| A1 | A new student has no résumé. "Apply" leads to My profile with "Upload a PDF résumé to your profile before applying." After uploading, nothing leads back to the listing: the student has to search and open it again. This takes 5 extra steps (6–10), so 13 in total instead of 8. | `student_06.png`, `student_07.png`, steps 6–11 in `walkthrough.json` | **Highest.** This is where a student is most likely to lose the way or ask for help. |
| A2 | The dashboard's "Profile checklist" shows "0 résumé file(s) uploaded" but does not say that a résumé is needed before applying. | `student_02.png` | Medium |
| A3 | After choosing a file that is not a valid PDF, the profile page shows both "The uploaded file is not a valid PDF." and "Profile saved." | `probe_invalid_pdf.png` | Medium: the mixed message may suggest the résumé was saved. |
| A4 | With the demo data, searching "data" with Work mode = Remote returns no results; the two data listings are Hybrid and On-site. The first protocol's Student task asked for a remote data internship, which was impossible. | `walkthrough.json` (`search_results_for_data`) | Fixed in the protocol: the task now asks for an internship related to data. |
| A5 | Creating a listing is a single form with a "Save and Publish" button; the result page confirms "Listing published." | `recruiter_03.png`–`recruiter_05.png` | Low |
| A6 | A past deadline is rejected with "The application deadline must be today or later." and the form stays filled in. | `probe_past_deadline.png` | Low: the message is clear. |
| A7 | The same action is labelled three ways: "Create listing" (dashboard), "Create Listing" (Your Listings) and "Create Opportunity" (form heading). | `recruiter_02.png`, `recruiter_03.png`, `recruiter_05.png` | Low |
| A8 | After applying, the listing no longer offers "Apply", so a second application cannot be started from the page. | `walkthrough.json` (`apply_offered_again_after_applying: false`) | None: this is the intended behaviour. |

No application code was changed because of these findings. If the sessions confirm A1–A3 as real problems, the team can decide whether to fix them.
