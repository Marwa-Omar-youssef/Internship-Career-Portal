# NFR-03 usability test protocol

> **Status: not yet run.** This document only prepares the test. The sessions
> must be carried out by the team with real people, and the results must be
> recorded from what actually happened. Do not fill in results in advance.

## 1. What is being verified

SRS NFR-03:

- At least 4 of 5 first-time **Student** test users successfully search for an opportunity and submit an application without assistance.
- At least 4 of 5 first-time **Recruiter** test users successfully create and publish an opportunity listing without assistance.

Verification method in the SRS: usability testing with a separate group of five first-time users for each role.

## 2. Participants

- **Ten people in two separate groups.** Five play Students and five play Recruiters, and nobody takes part in both groups.
- **First-time users:** no one who built, tested or has seen the portal. Team members are therefore excluded, and so are people who watched a demo.
- **Students:** university students or recent graduates. **Recruiters:** anyone comfortable using a web form; HR experience is helpful but not required.
- Record only a participant code (S1–S5, R1–R5), never names, in the results file.
- Each participant agrees verbally to take part after hearing the consent text below. They may stop at any time.

## 3. Setup (same for every session)

1. Start a fresh stack with demo data:
   `docker compose down -v && ICP_LOAD_DEMO_DATA=true docker compose up -d --build`.
   Alternatively, use the local setup in the README.
2. For **Student** sessions, prepare:
   - one demo student account the participant logs in with: `student.amira@example.test` / `StudentTest123!` (or a fresh account created in advance);
   - a small PDF file named `my-cv.pdf` on the desktop;
   - before each session, withdraw or delete any application the account already has for the target listing, so the task is possible.
3. For **Recruiter** sessions, prepare a recruiter account: `recruiter.nour@example.test` / `RecruiterTest123!`.
4. Use a laptop with a current Chrome, Firefox, Edge or Safari, and note which. Open the browser at the login page.
5. Two team members attend:
   - a **moderator**, who reads the script and never helps;
   - an **observer**, who times each task and writes down errors.

## 4. Moderator script

> "Thank you for helping. We are testing the website, not you; there are no wrong
> answers. Please think aloud as you work. I cannot help you during the tasks,
> but you can tell me when you think you are finished or if you want to give up.
> We will not record your name. You may stop at any time. Is that OK?"

Then hand over the printed task card for the participant's role. Start the timer when they finish reading.

## 5. Tasks and success criteria

**Assistance** means any hint, pointing or answer from the moderator. If the participant asks a question, reply only "What would you try?" Any assistance makes the task a failure, and so does giving up. A task also fails if it takes more than 10 minutes.

### Student card (group S)

> You are looking for a **remote internship** related to **data**.
> 1. Log in with the account on the card.
> 2. Find a suitable opportunity.
> 3. Apply to it using the résumé file `my-cv.pdf` on the desktop.

Success: within 10 minutes and without assistance, an application for a published listing appears on My applications with status *Submitted*. The observer confirms this on screen.

### Recruiter card (group R)

> You recruit for your company.
> 1. Log in with the account on the card.
> 2. Create a new **Internship** listing for a "Junior Web Developer" (remote, any requirements, deadline next month).
> 3. Make it visible to students.

Success: within 10 minutes and without assistance, the listing shows as *Published* in the recruiter's listings. The observer confirms this on screen.

## 6. After each session: questionnaire

Ask these questions on paper. Use a scale of 1 to 5, where 1 is strongly disagree and 5 is strongly agree.

1. The task was easy to complete.
2. I always knew what to do next.
3. The labels and buttons were clear.
4. I would be confident using the portal again without help.
5. *(Open)* What was the most confusing moment, if any?

## 7. Recording results

Copy `nfr03_results_template.csv` to `nfr03_results.csv` and add one row per participant:

- participant code, group, date, browser and device;
- completed (yes/no) and whether assistance was given (yes/no);
- time in seconds, the number of errors or wrong turns, and the four ratings;
- the open answer, summarised in the participant's own words.

**Pass rule for each group:** at least 4 of 5 rows have `completed=yes` and `assisted=no`.

Report in FinalReport.pdf, section "NFR verification":

- the two pass counts, the median time per group and the main usability problems seen;
- any changes made because of them.

## 8. Team sign-off

| Role | Name | Date | Signature |
|---|---|---|---|
| Moderator | | | |
| Observer | | | |
