# NFR-03 usability test protocol

> **Status: not yet run.** This document only prepares the test. The sessions
> must be carried out by the team with real people, and the results must be
> recorded from what actually happened. Do not fill in results in advance.

## 1. What must be shown

SRS NFR-03 (Usability), verified by "usability testing with separate groups of five first-time users for each role":

| Group | Task | Pass |
|---|---|---|
| **S**: 5 first-time Student users | Search for an opportunity and submit an application, without assistance | At least **4 of 5** succeed |
| **R**: 5 first-time Recruiter users | Create and publish an opportunity listing, without assistance | At least **4 of 5** succeed |

These are all the SRS requires: two separate groups, first-time users, and the number of unaided successes in each group. The times, error counts and ratings below are optional extras that help explain the result.

The automated walk-through in `evidence/nfr03_automated/` is developer testing. It does not count as a participant.

## 2. Participants

- **Ten different people.** Five are in group S and five in group R; **nobody takes part in both**.
- **First-time users** have never used, built or seen the portal, not even in a demo. Team members cannot take part.
- **Students:** university students or recent graduates. **Recruiters:** anyone comfortable using a web form.
- Record only the codes S1–S5 and R1–R5, never names.
- Before starting, read the consent text in section 4. Participants may stop at any time.

## 3. Setup

1. Start the portal with the demo data (the listings to search):
   `ICP_LOAD_DEMO_DATA=true docker compose up -d --build`, then open `http://localhost:8000` (with the HTTPS proxy from the README: `https://localhost:8443`).
2. **Give each participant their own new account.** Create all ten in advance with "Create an account" on the login page, so every session starts the same way:
   - S1–S5: role Student, e.g. `s1@test.local` … `s5@test.local`. Do not upload a résumé: a real first-time student has none.
   - R1–R5: role Recruiter, company name "Test Company", e.g. `r1@test.local` … `r5@test.local`.
   - Use the same password for all, at least 8 characters. Write each participant's email and password on their task card.
3. For the Student sessions, put a real one-page PDF named `my-cv.pdf` on the desktop (any document exported as PDF). The portal rejects files that are not valid PDFs.
4. Use a laptop with a current Chrome, Firefox, Edge or Safari and note which. Before each session, log out and leave the browser on the login page.
5. Two team members attend: the **moderator** reads the script and never helps; the **observer** times the task and notes wrong turns.

## 4. Moderator script

> "Thank you for helping. We are testing the website, not you; there are no wrong
> answers. Please think aloud as you work. I cannot help you during the task, but
> tell me when you think you have finished, or if you want to give up. We will not
> record your name, and you may stop at any time. Is that OK?"

Hand over the task card. Start the timer when the participant has finished reading it.

## 5. Task cards and success criteria

**Assistance** is any hint, pointing or answer. If the participant asks something, reply only "What would you try?" The task **fails** if any assistance is given, if the participant gives up, or if it takes more than 10 minutes.

### Student card (group S)

> You are looking for an **internship related to data**.
> 1. Log in with the email and password on this card.
> 2. Find a suitable opportunity.
> 3. Apply to it, using the résumé file `my-cv.pdf` on the desktop.

**Success:** within 10 minutes and without assistance, an application appears on *My applications* with status *Submitted*. The observer checks this on screen.

The demo data has two matching listings, "Data Science Internship" and "Junior Data Analyst"; either counts. Do not mention "remote": no data listing in the demo data is remote.

### Recruiter card (group R)

> You recruit for your company.
> 1. Log in with the email and password on this card.
> 2. Create a new **Internship** listing for a "Junior Web Developer" (remote, any requirements, deadline next month).
> 3. Make it visible to students.

**Success:** within 10 minutes and without assistance, the listing shows as *Published* in *Your Listings*. The observer checks this on screen.

### What the observer should watch for

The automated walk-through (`evidence/nfr03_automated/README.md`) found these likely trouble spots. Note whether each participant meets them, without steering them:

- **Students:** "Apply" sends a new student to *My profile* to upload a résumé, and does not return them to the listing afterwards (A1). Does the participant find the way back?
- **Students:** if a wrong file is chosen, the page shows an error and "Profile saved." together (A3).
- **Recruiters:** the button is called "Create listing", but the form is headed "Create Opportunity" (A7). Do they use "Save and Publish" or "Save as Draft"?

## 6. Optional questionnaire (after the task)

On paper, from 1 (strongly disagree) to 5 (strongly agree):

1. The task was easy to complete.
2. I always knew what to do next.
3. The labels and buttons were clear.
4. I would be confident using the portal again without help.
5. *(Open)* What was the most confusing moment, if any?

## 7. Recording the results

Copy `nfr03_results_template.csv` to `nfr03_results.csv`. It already lists S1–S5 and R1–R5. Fill in each row straight after its session:

| Column | Value |
|---|---|
| `first_time_user` | `yes` only if the person had never seen the portal; a `no` row is not counted |
| `date`, `browser_and_device` | e.g. `2026-12-21`, `Chrome 131, MacBook` |
| `completed` | `yes` if the success check on screen passed, otherwise `no` |
| `assisted` | `yes` if any help was given, otherwise `no` |
| `time_seconds` | from reading the card to success or giving up |
| `errors` | number of wrong turns (optional) |
| `q1_easy` … `q4_confident` | 1–5 (optional) |
| `most_confusing_moment` | the participant's own words (optional) |

Then run `python tests/nfr/nfr03_summary.py`. It counts as a success only `completed=yes`, `assisted=no` and at most 600 seconds. It reports **MET** for a group only when five first-time participants are recorded and at least four succeeded; with fewer rows it reports **INCOMPLETE**. It also rejects:
- the same code twice;
- a code in the wrong group;
- a value it does not understand.

### Results table (fill in by hand during the sessions if easier)

| Code | Group | First-time? | Date | Browser | Completed | Assisted | Time (s) | Notes |
|---|---|---|---|---|---|---|---|---|
| S1 | Student | | | | | | | |
| S2 | Student | | | | | | | |
| S3 | Student | | | | | | | |
| S4 | Student | | | | | | | |
| S5 | Student | | | | | | | |
| R1 | Recruiter | | | | | | | |
| R2 | Recruiter | | | | | | | |
| R3 | Recruiter | | | | | | | |
| R4 | Recruiter | | | | | | | |
| R5 | Recruiter | | | | | | | |

## 8. Reporting

In FinalReport, section 2.3, row "03 Usability", report:

- the two pass counts, for example "Students 4/5, Recruiters 5/5", the verdict, the dates and the browsers;
- the problems participants met, and any change made because of them;
- that the ten participants were first-time users in two separate groups (signed below).

Keep the automated walk-through separate. It is developer testing, not a result of the sessions.

## 9. Team sign-off

By signing, the moderator and observer confirm that the rows in `nfr03_results.csv` record what happened, that every participant was a first-time user, and that nobody was in both groups.

| Role | Name | Date | Signature |
|---|---|---|---|
| Moderator | | | |
| Observer | | | |
