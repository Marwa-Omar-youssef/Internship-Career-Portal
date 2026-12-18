from datetime import datetime

from src.core.business_rules import can_schedule_interview
from src.repositories.application_repository import ApplicationRepository
from src.repositories.base import Repository
from src.repositories.interview_repository import InterviewRepository
from src.repositories.notification_repository import NotificationRepository


class Interview:
    @staticmethod
    def by_application(application_id): return InterviewRepository.for_application(application_id)

    @staticmethod
    def save(application_id, recruiter_id, date_time, fmt, location):
        """Schedule or update the interview (FR-13) and notify the Student, in one transaction."""
        if date_time <= datetime.now(): raise ValueError('Interview date and time must be in the future.')
        with Repository.transaction() as cur:
            row = ApplicationRepository.lock_for_recruiter(cur, application_id, recruiter_id)
            if not row: raise ValueError('Application not found or not owned by you.')
            status, student_id, title = row[0], row[1], row[2]
            if not can_schedule_interview(status): raise ValueError('Only shortlisted applications can be scheduled.')
            InterviewRepository.upsert(cur, application_id, date_time, fmt, location)
            if status == 'Shortlisted': ApplicationRepository.mark_interview_scheduled(cur, application_id)
            NotificationRepository.add_for_student(cur, student_id, f'Interview scheduled or updated for {title}.')
