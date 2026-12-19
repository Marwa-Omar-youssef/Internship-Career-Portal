"""Small MySQL connection pool shared by model classes."""
from contextlib import contextmanager
from hashlib import sha256
from threading import BoundedSemaphore, RLock

import mysql.connector
from mysql.connector import errors, pooling
from flask import current_app, has_app_context
from src.config import Config


class _PoolSlotConnection:
    """A pooled connection that frees its pool slot when it is closed.

    mysql-connector's pool raises PoolError as soon as every connection is in
    use. The slot semaphore makes extra requests wait for a free connection
    instead, so a burst of concurrent users gets slower responses, not HTTP 500s.
    """

    def __init__(self, connection, slots):
        self._connection = connection
        self._slots = slots
        self._released = False

    def close(self):
        if self._released:
            return
        try:
            self._connection.close()
        finally:
            self._released = True
            self._slots.release()

    def __getattr__(self, name):
        return getattr(self._connection, name)


class Database:
    _pools = {}
    _pool_lock = RLock()

    @classmethod
    def _config(cls, name):
        settings = current_app.config if has_app_context() else vars(Config)
        return settings.get(name, getattr(Config, name))

    @classmethod
    def _settings(cls):
        """Use the active Flask app's database settings inside requests."""
        return {
            'host': cls._config('DB_HOST'),
            'port': cls._config('DB_PORT'),
            'user': cls._config('DB_USER'),
            'password': cls._config('DB_PASSWORD'),
            'database': cls._config('DB_NAME'),
            'charset': 'utf8mb4',
            'collation': 'utf8mb4_unicode_ci',
        }

    @classmethod
    def initialize(cls):
        """Return (pool, slot semaphore) for the active database settings."""
        settings = cls._settings()
        size = min(max(int(cls._config('DB_POOL_SIZE')), 1), 32)
        # Key pools by the full connection target so a stale pool from another
        # app configuration cannot send this request to a different database.
        key = tuple(settings.values()) + (size,)
        with cls._pool_lock:
            if key not in cls._pools:
                pool_suffix = sha256(repr(key).encode('utf-8')).hexdigest()[:12]
                pool = pooling.MySQLConnectionPool(
                    pool_name=f"icp_{pool_suffix}", pool_size=size, **settings,
                )
                cls._pools[key] = (pool, BoundedSemaphore(size))
            return cls._pools[key]

    @classmethod
    def get_connection(cls):
        pool, slots = cls.initialize()
        timeout = cls._config('DB_POOL_TIMEOUT')
        if not slots.acquire(timeout=timeout):
            raise errors.PoolError(
                f"No database connection became free within {timeout} seconds."
            )
        try:
            return _PoolSlotConnection(pool.get_connection(), slots)
        except Exception:
            slots.release()
            raise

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
