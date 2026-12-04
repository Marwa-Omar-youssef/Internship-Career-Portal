import re

from mysql.connector.errors import IntegrityError

from src.core.db_singleton import Database
from src.core.security import hash_password, verify_password

EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class DuplicateEmailError(Exception):
    """Raised only when the users table's unique email constraint fails."""


class User:
    # ---------- queries (same as before) ----------
    @staticmethod
    def create(name, email, password, role):
        conn = Database.get_connection()
        cursor = conn.cursor()
        try:
            cursor.execute("INSERT INTO users (name,email,password_hash,role) VALUES (%s,%s,%s,%s)",
                           (name, email, hash_password(password), role))
            conn.commit()
            return cursor.lastrowid
        except Exception:
            conn.rollback()
            raise
        finally:
            cursor.close()
            conn.close()

    @staticmethod
    def get_by_email(email):
        return User._get("SELECT * FROM users WHERE email=%s", (email,))

    @staticmethod
    def get_by_id(user_id):
        return User._get("SELECT * FROM users WHERE user_id=%s", (user_id,))

    @staticmethod
    def _get(sql, params):
        conn = Database.get_connection()
        cursor = conn.cursor(dictionary=True)
        try:
            cursor.execute(sql, params)
            return cursor.fetchone()
        finally:
            cursor.close()
            conn.close()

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
            with Database.transaction() as cursor:
                try:
                    cursor.execute(
                        "INSERT INTO users (name,email,password_hash,role) VALUES (%s,%s,%s,%s)",
                        (name, email, hash_password(password), role),
                    )
                except IntegrityError as error:
                    # The users table has one unique non-primary key: email.
                    if getattr(error, 'errno', None) == 1062:
                        raise DuplicateEmailError from error
                    raise

                user_id = cursor.lastrowid
                if role == 'Student':
                    cursor.execute("INSERT INTO students (user_id) VALUES (%s)", (user_id,))
                else:
                    cursor.execute(
                        "INSERT INTO recruiters (user_id,company_name) VALUES (%s,%s)",
                        (user_id, company_name or name),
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
        """Update the account's personal details without changing its role."""
        try:
            if cursor is not None:
                cursor.execute(
                    "UPDATE users SET name=%s, email=%s WHERE user_id=%s",
                    (name, email, user_id),
                )
            else:
                with Database.transaction() as transaction_cursor:
                    User.update_profile(user_id, name, email, transaction_cursor)
        except IntegrityError as error:
            if getattr(error, 'errno', None) == 1062:
                raise DuplicateEmailError from error
            raise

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
