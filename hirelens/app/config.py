import os
from datetime import timedelta


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-only-change-me")
    SQLALCHEMY_DATABASE_URI = os.environ.get("DATABASE_URL")  # falls back to instance/hirelens.db
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    MONGO_URI = os.environ.get("MONGO_URI")

    # Session management
    PERMANENT_SESSION_LIFETIME = timedelta(minutes=45)   # idle timeout
    SESSION_REFRESH_EACH_REQUEST = True
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = os.environ.get("SESSION_COOKIE_SECURE", "0") == "1"  # set to 1 behind HTTPS
    REMEMBER_COOKIE_HTTPONLY = True

    # Uploads
    MAX_CONTENT_LENGTH = 5 * 1024 * 1024
    ALLOWED_RESUME_EXT = {"pdf", "docx"}

    # Brute-force protection
    MAX_LOGIN_ATTEMPTS = 5
    LOCKOUT_MINUTES = 10

    PAGE_SIZE = 15


class TestConfig(Config):
    TESTING = True
    SQLALCHEMY_DATABASE_URI = "sqlite://"
    WTF_CSRF_ENABLED = False
    SECRET_KEY = "test"
