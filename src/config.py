import os
import secrets
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent.parent


PLACEHOLDER_SECRET_KEYS = {
    "change-this-before-deployment",
    "replace-with-a-long-random-value",
    "your-secret-key",
}


def _validated_secret_key(secret_key):
    """Return secret_key if it is strong enough for a deployment, else stop."""
    secret_key = (secret_key or "").strip()
    if (len(secret_key) < 32 or len(set(secret_key)) < 12
            or secret_key.lower() in PLACEHOLDER_SECRET_KEYS):
        raise RuntimeError(
            "Set APP_ENV=development for local use, or configure a private SECRET_KEY "
            "with at least 32 characters."
        )
    return secret_key


def _secret_key_from_environment():
    secret_key = os.getenv("SECRET_KEY", "").strip()
    environment = os.getenv("APP_ENV", os.getenv("FLASK_ENV", "")).strip().lower()
    if environment == "development" and not secret_key:
        # Local development can start without a configured key; it changes on restart.
        return secrets.token_hex(32)
    return _validated_secret_key(secret_key)


def _env_flag(name, default="false"):
    return os.getenv(name, default).strip().lower() == "true"


def _env_non_negative_int(name, default):
    value = os.getenv(name, str(default)).strip()
    if not value.isdigit():
        raise RuntimeError(f"{name} must be a whole number of seconds (0 or more).")
    return int(value)


class Config:
    """Settings shared by every environment.

    Nothing here is checked when the module is imported: create_app() picks one
    of the environment classes below and validates it (Application Factory).
    """
    ENV_NAME = "base"
    DEBUG = False
    TESTING = False
    # A strong key is required in production; development and testing may run
    # without one and then get a random key that changes on restart.
    REQUIRE_STRONG_SECRET = False
    SECRET_KEY = os.getenv("SECRET_KEY", "").strip()
    DB_HOST = os.getenv("DB_HOST", "localhost")
    DB_PORT = int(os.getenv("DB_PORT", "3306"))
    DB_USER = os.getenv("DB_USER", "root")
    DB_PASSWORD = os.getenv("DB_PASSWORD", "")
    # Default local development to the isolated test database. Deployments must
    # explicitly provide their own DB_NAME through the environment.
    DB_NAME = os.getenv("DB_NAME", "internship_career_portal_test")
    # Connections per app process (mysql-connector allows 1-32). Requests wait up
    # to DB_POOL_TIMEOUT seconds for a free connection instead of failing at once.
    DB_POOL_SIZE = min(max(_env_non_negative_int("DB_POOL_SIZE", 10), 1), 32)
    DB_POOL_TIMEOUT = _env_non_negative_int("DB_POOL_TIMEOUT", 10)
    UPLOAD_FOLDER = os.getenv("UPLOAD_FOLDER", str(BASE_DIR / "uploads" / "resumes"))
    MAX_CONTENT_LENGTH = 6 * 1024 * 1024  # Allows multipart overhead for one 5 MB résumé.
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    # Enable only when the app is served through HTTPS.
    SESSION_COOKIE_SECURE = os.getenv("SESSION_COOKIE_SECURE", "false").lower() == "true"
    PREFERRED_URL_SCHEME = "https" if SESSION_COOKIE_SECURE else "http"
    # HTTPS deployment (NFR-02): TLS ends at a reverse proxy that forwards
    # X-Forwarded-Proto/Host/Port/For. Trust those headers only when the app is
    # reachable solely through that one proxy; otherwise clients could spoof them.
    TRUST_PROXY = _env_flag("TRUST_PROXY")
    # Strict-Transport-Security max-age, sent only on HTTPS responses; 0 disables it.
    HSTS_MAX_AGE = _env_non_negative_int("HSTS_MAX_AGE", 31536000)


class DevelopmentConfig(Config):
    """Local development with the Flask debugger; uses the _test database by default."""
    ENV_NAME = "development"
    DEBUG = True


class TestingConfig(Config):
    """Automated tests: always an isolated database whose name ends in _test."""
    ENV_NAME = "testing"
    TESTING = True
    DB_NAME = os.getenv("TEST_DB_NAME", "internship_career_portal_test")


class ProductionConfig(Config):
    """Docker / server deployment: needs a strong SECRET_KEY and an explicit DB_NAME."""
    ENV_NAME = "production"
    REQUIRE_STRONG_SECRET = True


CONFIG_BY_NAME = {
    "development": DevelopmentConfig,
    "testing": TestingConfig,
    "production": ProductionConfig,
}


def get_config(config_name=None):
    """Return the settings class for 'development', 'testing' or 'production'.

    Without a name, APP_ENV (or FLASK_ENV) decides; when neither is set the
    safest choice, production, is used.
    """
    name = (config_name or os.getenv("APP_ENV") or os.getenv("FLASK_ENV") or "production")
    name = name.strip().lower()
    if name not in CONFIG_BY_NAME:
        raise ValueError(
            f"Unknown configuration {name!r}; use one of: {', '.join(CONFIG_BY_NAME)}."
        )
    return CONFIG_BY_NAME[name]
