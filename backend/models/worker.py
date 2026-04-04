from sqlalchemy import String, Boolean, JSON, Integer, ForeignKey, Float, DateTime
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy import UUID
from decimal import Decimal
from datetime import datetime
from . import Base


class Worker(Base):
    """Gig economy delivery worker model for KavachAI"""
    __tablename__ = "workers"

    # Basic info
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    phone: Mapped[str] = mapped_column(String(20), unique=True, nullable=False, index=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=True)
    
    # Authentication (phone-based via Supabase)
    supabase_id: Mapped[str] = mapped_column(String(255), unique=True, nullable=True)
    is_verified: Mapped[bool] = mapped_column(default=False)
    
    # Platform details
    platform: Mapped[str] = mapped_column(String(50), nullable=False)  # blinkit, zepto, swiggy
    platform_worker_id: Mapped[str] = mapped_column(String(100), nullable=True)
    
    # Dark store node assignment
    dark_store_id: Mapped[str] = mapped_column(String(36), ForeignKey("dark_stores.id"), nullable=True)
    dark_store = relationship("DarkStore", back_populates="workers")
    
    # Earnings and capacity
    average_weekly_earnings: Mapped[float] = mapped_column(nullable=False, default=1200.0)
    hourly_rate: Mapped[float] = mapped_column(nullable=True, default=150.0)
    working_hours_per_day: Mapped[int] = mapped_column(default=8)
    working_days_per_week: Mapped[int] = mapped_column(default=6)
    
    # Location tracking (for fraud detection)
    current_latitude: Mapped[float] = mapped_column(nullable=True)
    current_longitude: Mapped[float] = mapped_column(nullable=True)
    last_location_update: Mapped[datetime] = mapped_column(nullable=True)
    gps_accuracy_radius: Mapped[float] = mapped_column(nullable=True)  # in meters
    
    # Device and behavioral fingerprinting
    device_id: Mapped[str] = mapped_column(String(255), nullable=True)
    device_fingerprint: Mapped[str] = mapped_column(String(500), nullable=True)
    fcm_token: Mapped[str] = mapped_column(String(500), nullable=True)
    
    # Fraud detection metrics
    account_age_days: Mapped[int] = mapped_column(default=0)
    total_claims: Mapped[int] = mapped_column(default=0)
    total_payout_received: Mapped[float] = mapped_column(default=0.0)
    fraud_score: Mapped[float] = mapped_column(default=0.0)  # 0-100, higher = more risky
    is_flagged: Mapped[bool] = mapped_column(default=False)
    
    # Activity status
    is_active: Mapped[bool] = mapped_column(default=True)
    last_policy_purchase: Mapped[datetime] = mapped_column(nullable=True)
    last_claim_date: Mapped[datetime] = mapped_column(nullable=True)
    
    # Language preference (for Gemini AI responses)
    preferred_language: Mapped[str] = mapped_column(String(10), default="en")
    
    # Additional metadata
    profile_data: Mapped[dict] = mapped_column(JSON, default=dict)
    
    def __repr__(self) -> str:
        return f"<Worker(id={self.id}, name={self.name}, platform={self.platform})>"
