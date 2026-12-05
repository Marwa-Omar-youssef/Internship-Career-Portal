import hmac
import secrets

from flask import abort, request, session
from werkzeug.security import generate_password_hash, check_password_hash

def hash_password(password):
    return generate_password_hash(password)

def verify_password(password, password_hash):
    return check_password_hash(password_hash, password)


def csrf_token():
    """Return a random token tied to the current signed Flask session."""
    token = session.get('_csrf_token')
    if token is None:
        token = secrets.token_urlsafe(32)
        session['_csrf_token'] = token
    return token


def validate_csrf_request():
    """Reject unsafe requests unless they carry the session's CSRF token."""
    if request.method not in {'POST', 'PUT', 'PATCH', 'DELETE'}:
        return

    expected = session.get('_csrf_token')
    submitted = request.form.get('csrf_token') or request.headers.get('X-CSRF-Token', '')
    if not expected or not submitted or not hmac.compare_digest(expected, submitted):
        abort(400, description='Missing or invalid CSRF token.')
