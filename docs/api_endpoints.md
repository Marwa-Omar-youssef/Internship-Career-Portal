# HTTP endpoint reference

The ICP is a server-rendered Flask application. Every endpoint returns an HTML page or a redirect; there is no separate JSON API.

- Generate this list from the code with `flask --app src.app routes`.
- The route-access matrix in `tests/test_nfr_security.py` fails if a route is added without an access rule.

**Conventions**

- **Access** is enforced centrally in `src/app.py` (`before_request`):
  - *Public* pages need no login.
  - *Student* and *Recruiter* pages need a login with that role. An anonymous user is redirected to `/login`; a user with the wrong role is redirected to their own dashboard with an error message.
  - Records owned by someone else (listings, applications, résumés) answer **404**, so their existence is not revealed.
- **POST** requests are HTML form submissions. They must include the session's `csrf_token` field; a missing or wrong token answers **400**.
- After a successful POST the app redirects (**302**) and shows a flash message on the next page ("post/redirect/get").

## Public and shared

| Method | Path | Access | Purpose | FR |
|---|---|---|---|---|
| GET | `/` | Public | Redirects to `/login`, or to the user's dashboard when logged in | FR-02 |
| GET, POST | `/register` | Public | Registration form; POST creates the account and its Student or Recruiter profile. Fields: `name`, `email`, `password`, `role` (`Student` or `Recruiter`), `company_name` (recruiters) | FR-01 |
| GET, POST | `/login` | Public | Login form; POST checks `email` and `password`, then redirects to `/student` or `/recruiter` | FR-02 |
| POST | `/logout` | Logged in | Ends the session | FR-02 |
| GET | `/notifications` | Student or Recruiter | The user's notifications, newest first | FR-14 |
| POST | `/notifications/<notification_id>/read` | Student or Recruiter | Marks one of the user's own notifications as read | FR-14 |
| POST | `/notifications/read-all` | Student or Recruiter | Marks all of the user's own notifications as read; the page shows the unread count (SRS v2.0) | FR-22 |
| GET | `/resume/<resume_id>` | Student (owner) or Recruiter (who received an application with it) | Streams the PDF; anyone else gets 404 | FR-09, FR-11 |
| GET | `/static/<path>` | Public | CSS and JavaScript | — |

## Student

| Method | Path | Purpose | FR |
|---|---|---|---|
| GET | `/student` | Dashboard: recent applications, profile checklist, recent notifications | FR-03, FR-10, FR-14 |
| GET, POST | `/student/profile` | Edit `name`, `email`, `university`, `major`, `graduation_year`, `career_interests` and `skill_ids`. An optional `resume` PDF (≤ 5 MB) is uploaded in the same request | FR-03, FR-09 |
| GET | `/opportunities` | Published listings with an open deadline. Query parameters: `q` (keyword in title, description, requirements, company or skill), `type`, `location`, `work_mode`, `sort` (`newest` default, `oldest`, `deadline`, `match`: best skill match first, with a match percentage on each card, SRS v2.0) | FR-06, FR-07, FR-21 |
| GET | `/opportunities/<listing_id>` | Listing details: requirements, skills, deadline, company contact, availability, Apply and skill-gap links | FR-20 |
| POST | `/opportunities/<listing_id>/favorite` | Saves or removes a favorite (buttons on the opportunity list and Favorites page). Only open, published listings can be saved | FR-15 |
| GET | `/favorites` | Saved listings; closed or expired ones are flagged. A "Closing soon" section lists saved, published listings that close within 7 days and were not applied to (SRS v2.0) | FR-15, FR-23 |
| GET | `/opportunities/<listing_id>/skill-gap` | Matching and missing skills, with a match percentage | FR-16 |
| GET, POST | `/opportunities/<listing_id>/apply` | Confirmation page; POST with `confirm=yes` and `resume_id` submits. Refused for closed, expired or already-applied listings | FR-08 |
| GET | `/my-applications` | Applications with status, review group, dates, interview details and feedback; also the latest résumé and an upload form | FR-10, FR-13, FR-19 |
| POST | `/my-applications/resume` | Uploads a new PDF résumé (field `resume`); earlier applications keep their résumé | FR-09 |
| POST | `/my-applications/<application_id>/withdraw` | Withdraws a *Submitted* or *Under Review* application; the recruiter is notified | FR-18 |

## Recruiter

| Method | Path | Purpose | FR |
|---|---|---|---|
| GET | `/recruiter` | Dashboard: the company's listings with status, deadline and a link to each applicant board | FR-04, FR-05 |
| GET, POST | `/recruiter/profile` | Edit `company_name`, `industry`, `description` and `contact_information` | FR-04 |
| GET | `/recruiter/listings` | The recruiter's own listings, with Edit, Applicants and Close actions | FR-05 |
| GET, POST | `/recruiter/listings/new` | Create a listing. Fields: `title`, `description`, `requirements`, `opportunity_type`, `location`, `work_mode`, `duration`, `deadline`, `skill_ids`. `action=draft` saves a draft; `action=publish` publishes and records `published_at` | FR-05 |
| GET, POST | `/recruiter/listings/<listing_id>/edit` | Edit an owned listing. Closed listings cannot be edited; published listings cannot go back to Draft | FR-05 |
| POST | `/recruiter/listings/<listing_id>/close` | Closes the listing; it leaves student search | FR-05 |
| POST | `/recruiter/listings/<listing_id>/duplicate` | Copies an owned listing (any status) and its skills as a new Draft titled "Copy of …"; a past deadline becomes today; redirects to the edit form. Another recruiter's listing gives 404 (SRS v2.0) | FR-24 |
| GET | `/recruiter/applicants/<listing_id>` | Shortlisting board in four review groups. Optional `status` filter | FR-11, FR-17 |
| GET | `/recruiter/applicants/<listing_id>/export.csv` | CSV download of the listing's applicants: name, email, university, major, status, review group, submitted at. No private notes or résumés; formula-like values are neutralised. Owner only, else 404 (SRS v2.0) | FR-25 |
| GET, POST | `/recruiter/applications/<application_id>` | Applicant profile and résumé. POST `action` is one of: `status` (+ `status`), `group` (+ `review_group`), `note` (+ `note`, private) or `feedback` (+ `feedback`, shown to the student). Text is limited to 2,000 characters | FR-11, FR-12, FR-17, FR-19 |
| GET, POST | `/recruiter/applications/<application_id>/interview` | Schedule or update the interview: `date_time` (future), `format`, `location_or_link`. Only for *Shortlisted* or *Interview Scheduled* applications | FR-13 |

## Status rules enforced by the endpoints

- **Application status** (`src/core/business_rules.py`, `APPLICATION_TRANSITIONS`):
  - Submitted → Under Review or Shortlisted.
  - Under Review → Shortlisted or Rejected.
  - Shortlisted → Interview Scheduled (only by scheduling an interview), Accepted or Rejected.
  - Interview Scheduled → Accepted or Rejected.
  - A student may withdraw while the status is Submitted or Under Review.
- **Listing status** (`LISTING_TRANSITIONS`):
  - Draft → Draft, Published or Closed.
  - Published → Published or Closed.
  - Closed is final.
