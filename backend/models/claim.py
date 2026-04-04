from sqlalchemy import String, Float, Integer, Boolean, JSON, DateTime, ForeignKey, Text, Enum
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy import UUID
from datetime import datetime, timedelta
from decimal import Decimal
import enum
from . import Base


class ClaimStatus(enum.Enum):
    PENDING = "pending"
    AUTO_APPROVED = "auto_approved"
    SOFT_HOLD = "soft_hold"  # waiting for corroboration
    MANUAL_REVIEW = "manual_review"
    APPROVED = "approved"
    REJECTED = "rejected"
    PAID = "paid"
    INVESTIGATION = "investigation"


class ClaimTriggerType(enum.Enum):
    HEAVY_RAINFALL = "heavy_rainfall"
    EXTREME_HEAT = "extreme_heat"
    SEVERE_POLLUTION = "severe_pollution"
    TRAFFIC_GRIDLOCK = "traffic_gridlock"
    CIVIC_DISRUPTION = "civic_disruption"
    PLATFORM_SHUTDOWN = "platform_shutdown"


class Claim(Base):
    """KavachAI parametric insurance claim"""
    __tablename__ = "claims"

    claim_number: Mapped[str] = mapped_column(String(100), unique=True, nullable=False, index=True)
    
    # Policy reference
    policy_id: Mapped[str] = mapped_column(String(36), ForeignKey("policies.id"), nullable=False)
    policy = relationship("Policy")
    
    # Worker reference
    worker_id: Mapped[str] = mapped_column(String(36), ForeignKey("workers.id"), nullable=False)
    worker = relationship("Worker")
    
    # Dark store node
    dark_store_id: Mapped[str] = mapped_column(String(36), ForeignKey("dark_stores.id"), nullable=False)
    dark_store = relationship("DarkStore")
    
    # Parametric trigger details
    trigger_type: Mapped[ClaimTriggerType] = mapped_column(Enum(ClaimTriggerType), nullable=False)
    trigger_event_id: Mapped[str] = mapped_column(String(36), ForeignKey("trigger_events.id"), nullable=True)
    trigger_event = relationship("TriggerEvent")
    
    # Trigger thresholds and actual values
    trigger_threshold: Mapped[float] = mapped_column(nullable=False)  # threshold that was crossed
    actual_value: Mapped[float] = mapped_column(nullable=False)  # actual reading
    trigger_confidence: Mapped[float] = mapped_column(default=100.0)  # confidence in trigger detection
    
    # Timing
    trigger_time: Mapped[datetime] = mapped_column(DateTime, nullable=False)  # when trigger occurred
    claim_time: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)  # when claim generated
    disruption_duration_minutes: Mapped[int] = mapped_column(default=60)  # estimated duration
    
    # Financial calculations
    estimated_income_loss: Mapped[float] = mapped_column(nullable=False)  # from Prophet model
    payout_amount: Mapped[float] = mapped_column(nullable=True)  # final approved amount
    
    # Claim status
    status: Mapped[ClaimStatus] = mapped_column(default=ClaimStatus.PENDING)
    processing_tier: Mapped[str] = mapped_column(String(20), default="auto")  # auto, hold, manual
    
    # Fraud detection (Isolation Forest)
    fraud_score: Mapped[float] = mapped_column(default=0.0)  # 0-100, higher = more suspicious
    fraud_indicators: Mapped[dict] = mapped_column(JSON, default=dict)
    
    # Multi-signal verification
    traffic_confidence: Mapped[float] = mapped_column(nullable=True)
    platform_confidence_score: Mapped[float] = mapped_column(default=0.9)
    signal_value: Mapped[float] = mapped_column(nullable=True)
    overall_confidence: Mapped[float] = mapped_column(nullable=True)
    
    # Processing details
    auto_approval_time: Mapped[datetime] = mapped_column(nullable=True)
    manual_review_time: Mapped[datetime] = mapped_column(nullable=True)
    payment_initiated_time: Mapped[datetime] = mapped_column(nullable=True)
    payment_completed_time: Mapped[datetime] = mapped_column(nullable=True)
    
    # Payment details
    razorpay_payout_id: Mapped[str] = mapped_column(String(100), nullable=True)
    upi_transaction_id: Mapped[str] = mapped_column(String(100), nullable=True)
    payment_status: Mapped[str] = mapped_column(String(20), default="pending")
    
    # Communication
    gemini_explanation_id: Mapped[str] = mapped_column(String(100), nullable=True)
    notification_sent: Mapped[bool] = mapped_column(default=False)
    worker_notified_time: Mapped[datetime] = mapped_column(nullable=True)
    
    # Location verification
    claim_latitude: Mapped[float] = mapped_column(nullable=True)
    claim_longitude: Mapped[float] = mapped_column(nullable=True)
    gps_accuracy_at_claim: Mapped[float] = mapped_column(nullable=True)
    cell_tower_verification: Mapped[dict] = mapped_column(JSON, default=dict)
    
    # Metadata
    signal_readings: Mapped[dict] = mapped_column(JSON, default=dict)  # all signals at trigger time
    claim_metadata: Mapped[dict] = mapped_column(JSON, default=dict)
    
    def __repr__(self) -> str:
        return f"<Claim(id={self.id}, claim_number={self.claim_number}, trigger={self.trigger_type.value})>"
    
    @property
    def is_high_confidence(self) -> bool:
        return self.overall_confidence and self.overall_confidence > 85.0
    
    @property
    def is_suspicious(self) -> bool:
        return self.fraud_score > 50.0
    
    @property
    def processing_time_minutes(self) -> int:
        if self.payment_completed_time:
            return int((self.payment_completed_time - self.claim_time).total_seconds() / 60)
        return int((datetime.utcnow() - self.claim_time).total_seconds() / 60)
    
    @classmethod
    def generate_claim_number(cls) -> str:
        """Generate unique claim number"""
        import uuid
        timestamp = datetime.utcnow().strftime("%Y%m%d%H%M%S")
        unique_id = str(uuid.uuid4())[:6].upper()
        return f"KAV-CLAIM-{timestamp}-{unique_id}"
