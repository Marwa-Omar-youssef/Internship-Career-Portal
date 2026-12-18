from src.repositories.base import Repository
from src.repositories.recruiter_repository import RecruiterRepository


class Recruiter:
    @staticmethod
    def by_user(user_id): return RecruiterRepository.find_by_user(user_id)

    @staticmethod
    def create(user_id, company, cursor=None):
        return RecruiterRepository.insert(user_id, company, cursor)

    @staticmethod
    def update(recruiter_id, data, cursor=None):
        RecruiterRepository.update(recruiter_id, data, cursor)

    @staticmethod
    def save_profile(user_id, name, email, recruiter, data):
        """FR-04: account details and company profile are saved together or not at all.

        Creates the company row if this recruiter has none yet.
        Raises DuplicateEmailError if the e-mail belongs to another account.
        """
        from src.models.user import User

        with Repository.transaction() as cursor:
            User.update_profile(user_id, name, email, cursor)
            if recruiter is None:
                Recruiter.create(user_id, data['company_name'], cursor)
            else:
                Recruiter.update(recruiter['recruiter_id'], data, cursor)
