from src.core.db_singleton import Database
from src.core.security import hash_password


class User:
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
