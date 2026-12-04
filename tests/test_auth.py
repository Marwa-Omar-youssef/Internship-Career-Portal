import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from src.core.security import hash_password, verify_password
from src.models.user import User


# ---------- FR-01: registration validation ----------
def test_valid_registration_has_no_errors():
    assert User.validate_registration('Sarah', 'sarah@mail.com', 'Pass1234', 'Student') == []


def test_registration_requires_name():
    errors = User.validate_registration('', 'sarah@mail.com', 'Pass1234', 'Student')
    assert 'Name is required.' in errors


def test_registration_rejects_invalid_email():
    errors = User.validate_registration('Sarah', 'not-an-email', 'Pass1234', 'Student')
    assert 'Enter a valid email address.' in errors


def test_registration_rejects_short_password():
    errors = User.validate_registration('Sarah', 'sarah@mail.com', 'short', 'Student')
    assert 'Password must be at least 8 characters.' in errors


def test_registration_rejects_invalid_role():
    errors = User.validate_registration('Sarah', 'sarah@mail.com', 'Pass1234', 'Admin')
    assert any('account type' in e for e in errors)


def test_register_returns_errors_without_touching_database():
    user_id, errors = User.register('', 'bad', 'x', '')
    assert user_id is None and len(errors) >= 3


def test_register_rejects_duplicate_email(monkeypatch):
    monkeypatch.setattr(User, 'get_by_email', staticmethod(lambda email: {'user_id': 1}))
    user_id, errors = User.register('Sarah', 'sarah@mail.com', 'Pass1234', 'Student')
    assert user_id is None
    assert errors == ['That email address is already registered.']


# ---------- FR-02: login ----------
def test_authenticate_accepts_correct_password(monkeypatch):
    row = {'user_id': 1, 'password_hash': hash_password('Pass1234'), 'role': 'Student'}
    monkeypatch.setattr(User, 'get_by_email', staticmethod(lambda email: row))
    assert User.authenticate('Sarah@Mail.com', 'Pass1234') == row


def test_authenticate_rejects_wrong_password(monkeypatch):
    row = {'user_id': 1, 'password_hash': hash_password('Pass1234'), 'role': 'Student'}
    monkeypatch.setattr(User, 'get_by_email', staticmethod(lambda email: row))
    assert User.authenticate('sarah@mail.com', 'wrong-password') is None


def test_authenticate_rejects_unknown_email(monkeypatch):
    monkeypatch.setattr(User, 'get_by_email', staticmethod(lambda email: None))
    assert User.authenticate('nobody@mail.com', 'Pass1234') is None


# ---------- NFR-02: password hashing ----------
def test_password_is_stored_as_salted_hash():
    hashed = hash_password('Pass1234')
    assert hashed != 'Pass1234'
    assert verify_password('Pass1234', hashed)
    assert not verify_password('other', hashed)
    assert hash_password('Pass1234') != hashed