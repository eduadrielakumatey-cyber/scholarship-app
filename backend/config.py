"""
config.py
---------
Central place for all environment-driven configuration.
"""

import os
from datetime import timedelta

from dotenv import load_dotenv

load_dotenv()


class BaseConfig:
    """Shared settings for all environments."""

    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-secret-key")
    JWT_SECRET_KEY = os.environ.get("JWT_SECRET_KEY", "dev-jwt-secret")
    JWT_ACCESS_TOKEN_EXPIRES = timedelta(days=7)
    # Bump whenever the Terms of Service or Privacy Policy materially change
    # (keep in sync with LEGAL_VERSION in frontend/src/legal/siteInfo.js).
    # Stored on each user at signup as a record of what they agreed to.
    TERMS_VERSION = "2026-12-20"

    # 🔥 FIX: NO FALLBACK DATABASE (prevents fake scholar_user issue)
    # Some hosts (Railway, Heroku) hand out DATABASE_URL with the old
    # `postgres://` scheme, which SQLAlchemy's psycopg2 dialect rejects --
    # normalize it to `postgresql://` before use. No-op for URLs that
    # already use the modern scheme (e.g. local dev).
    _database_url = os.environ.get("DATABASE_URL")
    if _database_url and _database_url.startswith("postgres://"):
        _database_url = _database_url.replace("postgres://", "postgresql://", 1)
    SQLALCHEMY_DATABASE_URI = _database_url

    SQLALCHEMY_TRACK_MODIFICATIONS = False
    # Neon closes idle connections; test each pooled connection before use
    # and replace ones older than 4 minutes instead of failing a request.
    SQLALCHEMY_ENGINE_OPTIONS = {"pool_pre_ping": True, "pool_recycle": 240}

    # Optional launch market: when set (comma-separated, e.g. "MD,VA,DC"),
    # only those states' awards plus national ones are shown and profiles
    # must be from one of them. Empty (the default) = all 50 states and DC.
    FOCUS_STATES = [s.strip().upper() for s in os.environ.get("FOCUS_STATES", "").split(",") if s.strip()]

    # Essay Coach (AI feedback). Off unless an Anthropic API key is set.
    # COACH_MODEL defaults to Claude Haiku 5.5 (the cheapest). COACH_DAILY_LIMIT
    # and DRAFT_DAILY_LIMIT are per student per 24 hours; 0 (the default)
    # means unlimited for students, with AI_FAIR_USE_CAP as a quiet ceiling
    # so one runaway script can't run up the bill.
    ANTHROPIC_API_KEY = os.environ.get("ANTHROPIC_API_KEY") or None
    COACH_MODEL = os.environ.get("COACH_MODEL", "claude-haiku-5-5")
    COACH_DAILY_LIMIT = int(os.environ.get("COACH_DAILY_LIMIT", "0"))
    # "Write my draft here" (AI first drafts). Same API key, its own model.
    DRAFT_MODEL = os.environ.get("DRAFT_MODEL", "claude-haiku-5-5")
    DRAFT_DAILY_LIMIT = int(os.environ.get("DRAFT_DAILY_LIMIT", "0"))
    # Scout (brag sheets, best fits, application kits). Same API key.
    SCOUT_MODEL = os.environ.get("SCOUT_MODEL", "claude-haiku-5-5")
    AI_FAIR_USE_CAP = int(os.environ.get("AI_FAIR_USE_CAP", "100"))

    # Unlocks /admin (approving sponsor-posted scholarships). Unset = admin off.
    ADMIN_KEY = os.environ.get("ADMIN_KEY") or None

    CORS_ORIGINS = os.environ.get(
        "CORS_ORIGINS",
        "http://localhost:5173"
    ).split(",")


class DevelopmentConfig(BaseConfig):
    DEBUG = True
    SQLALCHEMY_ECHO = False


class TestingConfig(BaseConfig):
    TESTING = True
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"


class ProductionConfig(BaseConfig):
    DEBUG = False


config_by_name = {
    "development": DevelopmentConfig,
    "testing": TestingConfig,
    "production": ProductionConfig,
}