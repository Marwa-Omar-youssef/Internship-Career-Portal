import re

from src.core.security import hash_password, verify_password
from src.repositories.errors import DuplicateEmailError
from src.repositories.user_repository import UserRepository

EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

__all__ = ['DuplicateEmailError', 'EMAIL_PATTERN', 'User']


class User:
    @staticmethod
    def create(name, email, password, role):
        return UserRepository.insert(name, email, hash_password(password), role)

    @staticmethod
    def get_by_email(email):
        return UserRepository.find_by_email(email)

    @staticmethod
    def get_by_id(user_id):
        return UserRepository.find_by_id(user_id)

    # ---------- FR-01: registration (business rules live in the Model) ----------
    @staticmethod
    def validate_registration(name, email, password, role, company_name=''):
        """Returns a list of error messages (empty list = valid)."""
        errors = []
        if not name:
            errors.append('Name is required.')
        elif len(name) > 100:
            errors.append('Name must be at most 100 characters.')

        if not email:
            errors.append('Email is required.')
        elif len(email) > 150:
            errors.append('Email must be at most 150 characters.')
        elif not EMAIL_PATTERN.match(email):
            errors.append('Enter a valid email address.')

        if len(password) < 8:
            errors.append('Password must be at least 8 characters.')

        if role not in ('Student', 'Recruiter'):
            errors.append('Choose an account type: Student or Recruiter.')
        if role == 'Recruiter' and len(company_name) > 150:
            errors.append('Company name must be at most 150 characters.')
        return errors

    @staticmethod
    def register(name, email, password, role, company_name=''):
        """Creates the account AND its Student/Recruiter profile row in ONE
        transaction (no half-created accounts).
        Returns (user_id, errors). user_id is None when errors is not empty."""
        name = (name or '').strip()
        email = (email or '').strip().lower()
        password = password or ''
        company_name = (company_name or '').strip()

        errors = User.validate_registration(name, email, password, role, company_name)
        if errors:
            return None, errors
        if User.get_by_email(email):
            return None, ['That email address is already registered.']

        try:
            user_id = UserRepository.insert_with_profile(
                name, email, hash_password(password), role, company_name or name,
            )
            return user_id, []
        except DuplicateEmailError:
            return None, ['That email address is already registered.']

    # ---------- FR-02: login ----------
    @staticmethod
    def authenticate(email, password):
        """Returns the user row if the credentials are valid, otherwise None."""
        email = (email or '').strip().lower()
        if not email or not password:
            return None
        user = User.get_by_email(email)
        if user and verify_password(password, user['password_hash']):
            return user
        return None

    @staticmethod
    def update_profile(user_id, name, email, cursor=None):
        """Update the account's personal details without changing its role.

        Raises DuplicateEmailError if the e-mail belongs to another account.
        """
        UserRepository.update_details(user_id, name, email, cursor)

    @staticmethod
    def validate_profile(name, email):
        """Validate the name and email fields shared by both profile types."""
        errors = []
        if not name:
            errors.append('Name is required.')
        elif len(name) > 100:
            errors.append('Name must be at most 100 characters.')
        if not email:
            errors.append('Email is required.')
        elif len(email) > 150:
            errors.append('Email must be at most 150 characters.')
        elif not EMAIL_PATTERN.match(email):
            errors.append('Enter a valid email address.')
        return errors
