from datetime import date, datetime

from mysql.connector.errors import IntegrityError

from src.core.business_rules import APPLICATION_TRANSITIONS as TRANSITIONS, REVIEW_GROUPS, can_student_withdraw
from src.repositories.application_repository import ApplicationRepository
from src.repositories.base import Repository
from src.repositories.notification_repository import NotificationRepository


class Application:
    @staticmethod
    def for_student(student_id):
        return ApplicationRepository.for_student(student_id)

    @staticmethod
    def exists(student_id, listing_id): return ApplicationRepository.exists(student_id, listing_id)

    @staticmethod
    def deadline_passed(deadline):
        """True if the deadline date is before today."""
        if isinstance(deadline, datetime):
            deadline = deadline.date()
        elif isinstance(deadline, str):
            deadline = date.fromisoformat(deadline[:10])
        return deadline is not None and deadline < date.today()

    @staticmethod
    def submit(student_id, listing_id, resume_id):
        """Apply to an open listing with one's own résumé (FR-08), once; notifies the recruiter."""
        try:
            with Repository.transaction() as cur:
                row = ApplicationRepository.open_listing_recruiter(cur, student_id, listing_id, resume_id)
                if not row: raise ValueError('This listing is closed, expired, or the résumé is invalid.')
                recruiter_id = row[0]
                if ApplicationRepository.has_applied(cur, student_id, listing_id):
                    raise ValueError('You have already applied to this opportunity.')
                app_id = ApplicationRepository.insert(cur, student_id, listing_id, resume_id)
                NotificationRepository.add_for_recruiter(cur, recruiter_id, f'New application received for listing #{listing_id}.')
            return app_id
        except IntegrityError as error:
            # UNIQUE(student_id, listing_id) catches two simultaneous submissions.
            if getattr(error, 'errno', None) == 1062:
                raise ValueError('You have already applied to this opportunity.') from error
            raise

    @staticmethod
    def owned(application_id, recruiter_id):
        return ApplicationRepository.owned(application_id, recruiter_id)

    @staticmethod
    def board(listing_id, recruiter_id, status=None):
        return ApplicationRepository.board(listing_id, recruiter_id, status)

    @staticmethod
    def update_status(application_id, recruiter_id, new_status):
        """Recruiter decision (FR-12): only valid transitions; the Student is notified."""
        # Interview Scheduled is reached only by the interview workflow (FR-13),
        # which writes the interview record and status in the same transaction.
        if new_status == 'Interview Scheduled':
            raise ValueError('Schedule an interview to move this application to Interview Scheduled.')
        with Repository.transaction() as cur:
            row = ApplicationRepository.lock_for_recruiter(cur, application_id, recruiter_id)
            if not row: raise ValueError('Application not found or not owned by you.')
            status, student_id, title = row[0], row[1], row[2]
            if new_status not in TRANSITIONS.get(status, set()): raise ValueError(f'Cannot change status from {status} to {new_status}.')
            ApplicationRepository.set_status(cur, application_id, new_status)
            NotificationRepository.add_for_student(cur, student_id, f'Your application for {title} is now {new_status}.')

    @staticmethod
    def withdraw(application_id, student_id):
        """Student withdraws a Submitted or Under Review application (FR-10); recruiter notified."""
        with Repository.transaction() as cur:
            row = ApplicationRepository.lock_for_student(cur, application_id, student_id)
            if not row or not can_student_withdraw(row[0]):
                raise ValueError('Only your Submitted or Under Review applications can be withdrawn.')
            ApplicationRepository.set_status(cur, application_id, 'Withdrawn')
            NotificationRepository.add_for_user(cur, row[3], f'An application for {row[1]} was withdrawn.')

    @staticmethod
    def update_group(application_id, recruiter_id, group):
        if group not in REVIEW_GROUPS:
            raise ValueError('Invalid review group.')
        if not ApplicationRepository.is_owned(application_id, recruiter_id):
            raise ValueError('Application not found or not owned by you.')
        ApplicationRepository.set_review_group(application_id, recruiter_id, group)

    @staticmethod
    def feedback(application_id, recruiter_id, text):
        if not ApplicationRepository.is_owned(application_id, recruiter_id):
            raise ValueError('Application not found or not owned by you.')
        ApplicationRepository.set_feedback(application_id, recruiter_id, text)
