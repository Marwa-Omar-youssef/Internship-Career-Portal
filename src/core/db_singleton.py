"""Small MySQL connection pool shared by model classes."""
from contextlib import contextmanager
from hashlib import sha256
from threading import RLock

import mysql.connector
from mysql.connector import pooling
from flask import current_app, has_app_context
from src.config import Config


class Database:
    _pools = {}
    _pool_lock = RLock()

    @classmethod
    def _settings(cls):
        """Use the active Flask app's database settings inside requests."""
        settings = current_app.config if has_app_context() else vars(Config)
        return {
            'host': settings.get('DB_HOST', Config.DB_HOST),
            'port': settings.get('DB_PORT', Config.DB_PORT),
            'user': settings.get('DB_USER', Config.DB_USER),
            'password': settings.get('DB_PASSWORD', Config.DB_PASSWORD),
            'database': settings.get('DB_NAME', Config.DB_NAME),
            'charset': 'utf8mb4',
            'collation': 'utf8mb4_unicode_ci',
        }

    @classmethod
    def initialize(cls):
        settings = cls._settings()
        # Key pools by the full connection target so a stale pool from another
        # app configuration cannot send this request to a different database.
        key = tuple(settings.values())
        with cls._pool_lock:
            if key not in cls._pools:
                pool_suffix = sha256(repr(key).encode('utf-8')).hexdigest()[:12]
                cls._pools[key] = pooling.MySQLConnectionPool(
                    pool_name=f"icp_{pool_suffix}", pool_size=5, **settings,
                )
            return cls._pools[key]

    @classmethod
    def get_connection(cls):
        return cls.initialize().get_connection()

    @classmethod
    @contextmanager
    def transaction(cls):
        """Share one cursor across related writes and commit or roll back once."""
        conn = cls.get_connection()
        cursor = conn.cursor()
        try:
            yield cursor
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            cursor.close()
            conn.close()


def query(sql, params=(), *, one=False, all=False):
    """Run a SELECT and return dictionaries; connections always return to pool."""
    conn = Database.get_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute(sql, params)
        if one:
            return cursor.fetchone()
        if all:
            return cursor.fetchall()
        return cursor
    finally:
        cursor.close()
        conn.close()


def execute(sql, params=(), *, commit=True):
    if commit:
        with Database.transaction() as cursor:
            cursor.execute(sql, params)
            return cursor.lastrowid, cursor.rowcount

    conn = Database.get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(sql, params)
        return cursor.lastrowid, cursor.rowcount
    except Exception:
        conn.rollback()
        raise
    finally:
        cursor.close()
        conn.close()
