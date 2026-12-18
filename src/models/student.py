from src.repositories.base import Repository
from src.repositories.student_repository import StudentRepository


class Student:
    @staticmethod
    def by_user(user_id):
        return StudentRepository.find_by_user(user_id)

    @staticmethod
    def create(user_id):
        return StudentRepository.insert(user_id)

    @staticmethod
    def update(student_id, fields, skill_ids, cursor=None):
        StudentRepository.update(student_id, fields, skill_ids, cursor)

    @staticmethod
    def save_profile(user_id, name, email, student_id, fields, skill_ids):
        """FR-03: account details, academic details and skills are saved together or not at all.

        Raises DuplicateEmailError if the e-mail belongs to another account.
        """
        from src.models.user import User

        with Repository.transaction() as cursor:
            User.update_profile(user_id, name, email, cursor)
            Student.update(student_id, fields, skill_ids, cursor)

    @staticmethod
    def skills(student_id):
        return StudentRepository.skills(student_id)

    @staticmethod
    def resumes(student_id):
        return StudentRepository.resumes(student_id)

    @staticmethod
    def add_resume(student_id, filename, path):
        return StudentRepository.add_resume(student_id, filename, path)
