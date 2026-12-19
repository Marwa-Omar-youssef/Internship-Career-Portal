# User guide

The Internship & Career Portal connects **students and recent graduates** with **recruiters** offering internships and entry-level jobs. Open the portal in a current Chrome, Firefox, Edge or Safari, on a computer or phone. The address depends on how it is run:

- `http://localhost:8000` with Docker;
- `https://localhost:8443` with the HTTPS proxy;
- `http://127.0.0.1:5000` when run locally with Flask.

Demo accounts exist only when demo data is loaded:

| Role | E-mail | Password |
|---|---|---|
| Student | `student.amira@example.test` | `StudentTest123!` |
| Recruiter | `recruiter.nour@example.test` | `RecruiterTest123!` |

## Everyone

1. **Register:** choose *Register*, then enter your name, e-mail and a password. Choose *Student* or *Recruiter*; recruiters also enter the company name. Each e-mail can be registered only once.
2. **Log in:** enter your e-mail and password. You arrive at your dashboard. Use *Log out* in the top menu when you finish.
3. **Notifications:** *Notifications* in the menu lists updates, such as a status change, an interview or a new applicant. Mark each one as read when you have seen it, or use *Mark all as read*. The page shows how many are unread.

## Students

1. **Complete your profile** (*My profile*): fill in university, major, graduation year, career interests and your skills. Your skills are used for the skill-gap analysis.
2. **Upload a résumé:** on *My profile* or *My applications*, choose a PDF of up to 5 MB and upload it.
   - Uploading a new résumé does not change the résumé already sent with earlier applications.
3. **Find opportunities** (*Opportunities*):
   - type a keyword (title, company or skill);
   - filter by type (Internship or Entry-level Job), location and work mode;
   - sort by newest, oldest, nearest deadline or *Best skill match*. *Best skill match* puts the listings whose required skills you have first and shows "NN% skill match" on each one; listings that need no particular skills come last.
   Only published listings whose deadline has not passed are shown.
   *Save favorite* on a listing adds it to *Favorites*; saved listings that later close or expire are flagged there. A *Closing soon* section at the top lists saved listings that close within 7 days and that you have not applied to yet.
4. **Open a listing** to see the full description, requirements, required skills, deadline and company contact. *Analyze skill gap* compares the listing's required skills with yours and shows a match percentage.
5. **Apply:** choose *Apply*, pick one of your résumés and confirm. You can apply once per listing.
6. **Track applications** (*My applications*): see each status, the review stage, the dates, any interview (date, format, place or link) and the recruiter's feedback.
   - The statuses are Submitted, Under Review, Shortlisted, Interview Scheduled, Accepted, Rejected and Withdrawn.
7. **Withdraw** an application with *Withdraw* while it is *Submitted* or *Under Review*. It stays in your history as *Withdrawn*.

## Recruiters

1. **Company profile** (*Company profile*): enter the company name, industry, description and contact information. Students see the contact information on your listings.
2. **Create a listing** (*My listings → Create Listing*):
   - fill in the title, description, requirements, type, location, work mode, optional duration and deadline, then select the required skills;
   - *Save as Draft* keeps it private, and *Save and Publish* makes it visible to students straight away.
3. **Edit, publish or close:**
   - a draft can be edited and published later;
   - a published listing can be edited (*Save changes*) but not turned back into a draft;
   - *Close* removes it from student search permanently. A closed listing cannot be edited.
   - *Duplicate* copies any of your listings, with its required skills, as a new draft named "Copy of …" and opens it for editing. Check the deadline before publishing.
4. **Review applicants** (*Applicants* on a listing): the board groups applicants into New Applicants, Under Evaluation, Shortlisted and Final Candidates. You can filter by status. Open an applicant to see their profile and download the résumé they submitted. *Export applicants (CSV)* downloads the listing's applicants (name, e-mail, university, major, status, review group, submission date) for a spreadsheet; private notes are not included.
5. **Make decisions:** move the application through its statuses (Submitted → Under Review → Shortlisted → Accepted or Rejected). The student is notified of every change.
6. **Schedule an interview** (for shortlisted applicants): set a future date and time, the format and the place or meeting link. The status becomes *Interview Scheduled* and the student is notified. You can update the interview later.
7. **Notes and feedback:**
   - *Private evaluation notes* are visible only to you.
   - *Student-facing feedback* is shown to the student on *My applications*.

## Common messages

| Message | Meaning |
|---|---|
| "Upload a PDF résumé to your profile before applying." | Upload a résumé first (My profile or My applications). |
| "You have already applied to this opportunity." | Only one application per listing is allowed. |
| "The uploaded file is not a valid, readable PDF." | Upload a real, unencrypted PDF of at most 5 MB. |
| "Published listings cannot be moved back to Draft." | Save the changes as published, or close the listing. |
| "Your session is no longer valid. Please log in again." | Your session expired or your account changed; log in again. |
