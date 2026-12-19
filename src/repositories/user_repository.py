from mysql.connector.errors import IntegrityError

from src.core.db_singleton import Database
from src.repositories.errors import DuplicateEmailError


def _raise_duplicate_email(error):
    # The users table has one unique non-primary key: email.
    if getattr(error, 'errno', None) == 1062:
        raise DuplicateEmailError from error
    raise error


class UserRepository:
    @staticmethod
    def insert(name, email, password_hash, role):
        conn = Database.get_connection()
        cursor = conn.cursor()
        try:
            cursor.execute("INSERT INTO users (name,email,password_hash,role) VALUES (%s,%s,%s,%s)",
                           (name, email, password_hash, role))
            conn.commit()
            return cursor.lastrowid
        except Exception:
            conn.rollback()
            raise
        finally:
            cursor.close()
            conn.close()

    @staticmethod
    def find_by_email(email):
        return UserRepository._one("SELECT * FROM users WHERE email=%s", (email,))

    @staticmethod
    def find_by_id(user_id):
        return UserRepository._one("SELECT * FROM users WHERE user_id=%s", (user_id,))

    @staticmethod
    def _one(sql, params):
        conn = Database.get_connection()
        cursor = conn.cursor(dictionary=True)
        try:
            cursor.execute(sql, params)
            return cursor.fetchone()
        finally:
            cursor.close()
            conn.close()

    @staticmethod
    def insert_with_profile(name, email, password_hash, role, company_name):
        """Insert the account and its Student or Recruiter row in one transaction."""
        with Database.transaction() as cursor:
            try:
                cursor.execute(
                    "INSERT INTO users (name,email,password_hash,role) VALUES (%s,%s,%s,%s)",
                    (name, email, password_hash, role),
                )
            except IntegrityError as error:
                _raise_duplicate_email(error)

            user_id = cursor.lastrowid
            if role == 'Student':
                cursor.execute("INSERT INTO students (user_id) VALUES (%s)", (user_id,))
            else:
                cursor.execute(
                    "INSERT INTO recruiters (user_id,company_name) VALUES (%s,%s)",
                    (user_id, company_name),
                )
        return user_id

    @staticmethod
    def update_details(user_id, name, email, cursor=None):
        try:
            if cursor is not None:
                cursor.execute(
                    "UPDATE users SET name=%s, email=%s WHERE user_id=%s",
                    (name, email, user_id),
                )
            else:
                with Database.transaction() as transaction_cursor:
                    UserRepository.update_details(user_id, name, email, transaction_cursor)
        except IntegrityError as error:
            _raise_duplicate_email(error)
