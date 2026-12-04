"""Pure business rules that do not depend on the database or Flask."""
APPLICATION_TRANSITIONS = {
    'Submitted': {'Under Review', 'Shortlisted'},
    'Under Review': {'Shortlisted', 'Rejected'},
    'Shortlisted': {'Accepted', 'Rejected', 'Interview Scheduled'},
    'Interview Scheduled': {'Accepted', 'Rejected'},
}
REVIEW_GROUPS = {'New Applicants', 'Under Evaluation', 'Shortlisted', 'Final Candidates'}
TERMINAL_APPLICATION_STATUSES = {'Accepted', 'Rejected', 'Withdrawn'}


def can_recruiter_change_status(current, requested):
    return requested in APPLICATION_TRANSITIONS.get(current, set())


def can_student_withdraw(current):
    return current in {'Submitted', 'Under Review'}
