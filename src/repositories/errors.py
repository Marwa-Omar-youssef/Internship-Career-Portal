class DuplicateEmailError(Exception):
    """Raised only when the users table's unique email constraint fails."""
