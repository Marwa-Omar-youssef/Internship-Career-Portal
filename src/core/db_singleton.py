"""Small MySQL connection pool shared by model classes."""
from contextlib import contextmanager

import mysql.connector
from mysql.connector import pooling
from src.config import Config


class Database:
    _pool = None

    @classmethod
    def initialize(cls):
        if cls._pool is None:
            cls._pool = pooling.MySQLConnectionPool(
                pool_name="internship_pool", pool_size=5,
                host=Config.DB_HOST, port=Config.DB_PORT,
                user=Config.DB_USER, password=Config.DB_PASSWORD,
                database=Config.DB_NAME, charset="utf8mb4",
                collation="utf8mb4_unicode_ci",
            )

    @classmethod
    def get_connection(cls):
        if cls._pool is None:
            cls.initialize()
        return cls._pool.get_connection()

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
