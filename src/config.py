import os
import secrets
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent.parent


def _secret_key_from_environment():
    secret_key = os.getenv("SECRET_KEY", "").strip()
    environment = os.getenv("APP_ENV", os.getenv("FLASK_ENV", "")).strip().lower()
    is_development = environment == "development"
    placeholders = {
        "change-this-before-deployment",
        "replace-with-a-long-random-value",
        "your-secret-key",
    }

    if is_development and not secret_key:
        # Local development can start without a configured key; it changes on restart.
        return secrets.token_hex(32)

    if (len(secret_key) < 32 or len(set(secret_key)) < 12
            or secret_key.lower() in placeholders):
        raise RuntimeError(
            "Set APP_ENV=development for local use, or configure a private SECRET_KEY "
            "with at least 32 characters."
        )
    return secret_key


class Config:
    SECRET_KEY = _secret_key_from_environment()
    DB_HOST = os.getenv("DB_HOST", "localhost")
    DB_PORT = int(os.getenv("DB_PORT", "3306"))
    DB_USER = os.getenv("DB_USER", "root")
    DB_PASSWORD = os.getenv("DB_PASSWORD", "")
    # Default local development to the isolated test database. Deployments must
    # explicitly provide their own DB_NAME through the environment.
    DB_NAME = os.getenv("DB_NAME", "internship_career_portal_test")
    UPLOAD_FOLDER = os.getenv("UPLOAD_FOLDER", str(BASE_DIR / "uploads" / "resumes"))
    MAX_CONTENT_LENGTH = 6 * 1024 * 1024  # Allows multipart overhead for one 5 MB résumé.
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    # Enable only when the app is served through HTTPS.
    SESSION_COOKIE_SECURE = os.getenv("SESSION_COOKIE_SECURE", "false").lower() == "true"
