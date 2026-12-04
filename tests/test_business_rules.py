from src.core.business_rules import (
    APPLICATION_TRANSITIONS, can_recruiter_change_status, can_student_withdraw,
)


def test_application_status_transitions_follow_srs():
    assert APPLICATION_TRANSITIONS == {
        "Submitted": {"Under Review", "Shortlisted"},
        "Under Review": {"Shortlisted", "Rejected"},
        "Shortlisted": {"Accepted", "Rejected", "Interview Scheduled"},
        "Interview Scheduled": {"Accepted", "Rejected"},
    }


def test_terminal_statuses_cannot_transition():
    for status in ("Accepted", "Rejected", "Withdrawn"):
        assert not can_recruiter_change_status(status, "Under Review")


def test_student_withdrawal_is_limited_to_submitted_or_under_review():
    assert can_student_withdraw("Submitted")
    assert can_student_withdraw("Under Review")
    for status in ("Shortlisted", "Interview Scheduled", "Accepted", "Rejected", "Withdrawn"):
        assert not can_student_withdraw(status)
