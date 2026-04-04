from pydantic_settings import BaseSettings
from typing import Optional


class Settings(BaseSettings):
    # ── Database ─────────────────────────
    DATABASE_URL: str

    # ── Supabase ────────────────────────
    SUPABASE_URL: str
    SUPABASE_ANON_KEY: str
    SUPABASE_SERVICE_KEY: str

    # ── Redis ───────────────────────────
    REDIS_URL: str

    # ── AI ──────────────────────────────
    GEMINI_API_KEY: str

    # ── Payments ────────────────────────
    RAZORPAY_KEY_ID: str
    RAZORPAY_KEY_SECRET: str
    # RAZORPAY_ACCOUNT_NUMBER: Optional[str] = None  # optional

    # ── External APIs ───────────────────
    WAQI_TOKEN: str
    NEWSDATA_API_KEY: str
    GOOGLE_MAPS_KEY: str

    # ── App ─────────────────────────────
    ENVIRONMENT: str = "development"
    FRONTEND_URL: str

    class Config:
        env_file = ".env"


# create a global settings object
settings = Settings()