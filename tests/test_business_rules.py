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


def test_review_groups_are_returned_in_srs_order_even_when_empty():
    from src.core.business_rules import REVIEW_GROUP_ORDER, group_applications

    grouped = group_applications([])

    assert tuple(grouped) == REVIEW_GROUP_ORDER
    assert all(grouped[group] == [] for group in REVIEW_GROUP_ORDER)


def test_applications_are_grouped_without_changing_their_status():
    from src.core.business_rules import group_applications

    applications = [
        {'application_id': 1, 'review_group': 'Shortlisted', 'status': 'Submitted'},
        {'application_id': 2, 'review_group': 'New Applicants', 'status': 'Under Review'},
        {'application_id': 3, 'review_group': 'Final Candidates', 'status': 'Accepted'},
    ]

    grouped = group_applications(applications)

    assert [item['application_id'] for item in grouped['Shortlisted']] == [1]
    assert grouped['Shortlisted'][0]['status'] == 'Submitted'
    assert [item['application_id'] for item in grouped['New Applicants']] == [2]
    assert [item['application_id'] for item in grouped['Final Candidates']] == [3]
