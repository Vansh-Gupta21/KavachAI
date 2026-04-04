from sqlalchemy import String, Float, Integer, Boolean, JSON, DateTime, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy import UUID
from datetime import datetime, timedelta
from decimal import Decimal
from . import Base


class Policy(Base):
    """KavachAI weekly parametric insurance policy"""
    __tablename__ = "policies"

    policy_number: Mapped[str] = mapped_column(String(100), unique=True, nullable=False, index=True)
    
    # Policy holder (worker)
    worker_id: Mapped[str] = mapped_column(String(36), ForeignKey("workers.id"), nullable=False)
    worker = relationship("Worker", back_populates="policies")
    
    # Dark store node
    dark_store_id: Mapped[str] = mapped_column(String(36), ForeignKey("dark_stores.id"), nullable=False)
    dark_store = relationship("DarkStore", back_populates="policies")
    
    # Policy details
    policy_type: Mapped[str] = mapped_column(String(20), default="parametric")  # parametric
    coverage_cap: Mapped[float] = mapped_column(nullable=False)  # max payout per week
    weekly_premium: Mapped[float] = mapped_column(nullable=False)
    
    # Risk assessment
    risk_tier: Mapped[str] = mapped_column(String(20), nullable=False)  # low, medium, high, surge
    risk_score: Mapped[float] = mapped_column(nullable=False)  # 0-100 from XGBoost
    zone_risk_score: Mapped[float] = mapped_column(nullable=False)  # node-specific risk
    
    # Policy dates (weekly policies)
    start_date: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    end_date: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    
    # Payment status
    payment_status: Mapped[str] = mapped_column(String(20), default="pending")  # pending, paid, failed
    razorpay_order_id: Mapped[str] = mapped_column(String(100), nullable=True)
    razorpay_payment_id: Mapped[str] = mapped_column(String(100), nullable=True)
    payment_date: Mapped[datetime] = mapped_column(nullable=True)
    
    # Policy status
    status: Mapped[str] = mapped_column(String(20), default="active")  # active, expired, cancelled
    
    # Coverage triggers (what this policy covers)
    covered_triggers: Mapped[dict] = mapped_column(JSON, default=dict)  # trigger types and thresholds
    
    # Claims and payouts
    total_claims_this_week: Mapped[int] = mapped_column(default=0)
    total_payout_this_week: Mapped[float] = mapped_column(default=0.0)
    remaining_coverage: Mapped[float] = mapped_column(nullable=False)  # decreases as claims paid
    
    # Metrics
    income_loss_per_hour: Mapped[float] = mapped_column(default=0.0)
    per_hour_payout_rate: Mapped[float] = mapped_column(default=0.0)
    
    # Metadata
    policy_terms: Mapped[dict] = mapped_column(JSON, default=dict)
    pricing_factors: Mapped[dict] = mapped_column(JSON, default=dict)  # XGBoost input features
    
    def __repr__(self) -> str:
        return f"<Policy(id={self.id}, policy_number={self.policy_number}, tier={self.risk_tier})>"
    
    @property
    def is_expired(self) -> bool:
        return datetime.utcnow() > self.end_date
    
    @property
    def days_remaining(self) -> int:
        return max(0, (self.end_date - datetime.utcnow()).days)
    
    @classmethod
    def generate_weekly_policy_number(cls) -> str:
        """Generate unique weekly policy number"""
        import uuid
        timestamp = datetime.utcnow().strftime("%Y%W")  # Year + Week number
        unique_id = str(uuid.uuid4())[:8].upper()
        return f"KAV-{timestamp}-{unique_id}"
