
"""Pure business rules that do not depend on the database or Flask."""

APPLICATION_STATUSES = (
    'Submitted',
    'Under Review',
    'Shortlisted',
    'Interview Scheduled',
    'Accepted',
    'Rejected',
    'Withdrawn',
)

# Upper bound for recruiter notes and student-facing feedback (FR-19).
MAX_RECRUITER_TEXT_LENGTH = 2000

APPLICATION_TRANSITIONS = {
    'Submitted': {'Under Review', 'Shortlisted'},
    'Under Review': {'Shortlisted', 'Rejected'},
    'Shortlisted': {'Accepted', 'Rejected', 'Interview Scheduled'},
    'Interview Scheduled': {'Accepted', 'Rejected'},
}

# Listing lifecycle (FR-05): a draft may be published or closed; a published
# listing may be edited and stay published, or be closed; closed is final.
LISTING_TRANSITIONS = {
    'Draft': {'Draft', 'Published', 'Closed'},
    'Published': {'Published', 'Closed'},
    'Closed': set(),
}


def can_change_listing_status(current, requested):
    return requested in LISTING_TRANSITIONS.get(current, set())


REVIEW_GROUP_ORDER = (
    'New Applicants',
    'Under Evaluation',
    'Shortlisted',
    'Final Candidates',
)

REVIEW_GROUPS = set(REVIEW_GROUP_ORDER)

TERMINAL_APPLICATION_STATUSES = {
    'Accepted',
    'Rejected',
    'Withdrawn'
}


def can_recruiter_change_status(current, requested):
    """Check whether a recruiter can make this status transition."""
    return requested in APPLICATION_TRANSITIONS.get(current, set())


def can_schedule_interview(current):
    """Interviews are scheduled for Shortlisted applications and updated afterwards (FR-13)."""
    return current in {'Shortlisted', 'Interview Scheduled'}


def can_student_withdraw(current):
    """Students can withdraw only before shortlisting or interview."""
    return current in {'Submitted', 'Under Review'}


def group_applications(applications):
    """Group applications in the required SRS order."""
    grouped = {group: [] for group in REVIEW_GROUP_ORDER}

    for application in applications:
        group = application.get('review_group') or 'New Applicants'

        if group not in grouped:
            grouped[group] = []

        grouped[group].append(application)

    return grouped
