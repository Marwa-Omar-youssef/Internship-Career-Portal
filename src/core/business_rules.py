
"""Pure business rules that do not depend on the database or Flask."""

APPLICATION_TRANSITIONS = {
    'Submitted': {'Under Review', 'Shortlisted'},
    'Under Review': {'Shortlisted', 'Rejected'},
    'Shortlisted': {'Accepted', 'Rejected', 'Interview Scheduled'},
    'Interview Scheduled': {'Accepted', 'Rejected'},
}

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
