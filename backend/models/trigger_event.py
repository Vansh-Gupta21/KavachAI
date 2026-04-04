from sqlalchemy import String, Float, Integer, Boolean, JSON, DateTime, ForeignKey, Text, Enum
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy import UUID
from datetime import datetime, timedelta
import enum
from . import Base


class TriggerType(enum.Enum):
    HEAVY_RAINFALL = "heavy_rainfall"
    EXTREME_HEAT = "extreme_heat"
    SEVERE_POLLUTION = "severe_pollution"
    TRAFFIC_GRIDLOCK = "traffic_gridlock"
    CIVIC_DISRUPTION = "civic_disruption"
    PLATFORM_SHUTDOWN = "platform_shutdown"


class TriggerSeverity(enum.Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class TriggerStatus(enum.Enum):
    ACTIVE = "active"
    EVALUATING = "evaluating"
    CONFIRMED = "confirmed"
    FALSE_POSITIVE = "false_positive"
    EXPIRED = "expired"


class TriggerEvent(Base):
    """Parametric trigger event for KavachAI"""
    __tablename__ = "trigger_events"

    # Trigger identification
    trigger_id: Mapped[str] = mapped_column(String(100), unique=True, nullable=False, index=True)
    trigger_type: Mapped[TriggerType] = mapped_column(Enum(TriggerType), nullable=False)
    severity: Mapped[TriggerSeverity] = mapped_column(Enum(TriggerSeverity), default=TriggerSeverity.LOW)
    
    # Dark store node where trigger occurred
    dark_store_id: Mapped[str] = mapped_column(String(36), ForeignKey("dark_stores.id"), nullable=False)
    dark_store = relationship("DarkStore")
    
    # Location of trigger
    trigger_latitude: Mapped[float] = mapped_column(nullable=False)
    trigger_longitude: Mapped[float] = mapped_column(nullable=False)
    affected_radius_km: Mapped[float] = mapped_column(default=2.0)
    
    # Trigger timing
    first_detected: Mapped[datetime] = mapped_column(nullable=False)
    last_detected: Mapped[datetime] = mapped_column(nullable=False)
    duration_minutes: Mapped[int] = mapped_column(default=0)
    
    # Threshold information
    threshold_value: Mapped[float] = mapped_column(nullable=False)  # threshold that was crossed
    peak_value: Mapped[float] = mapped_column(nullable=False)  # highest reading during trigger
    current_value: Mapped[float] = mapped_column(nullable=True)  # latest reading
    
    # Trigger status
    status: Mapped[TriggerStatus] = mapped_column(Enum(TriggerStatus), default=TriggerStatus.ACTIVE)
    confidence_score: Mapped[float] = mapped_column(default=0.0)  # 0-100, confidence this is a real trigger
    
    # Multi-signal verification
    verifying_signals: Mapped[list] = mapped_column(JSON, default=list)  # signal IDs that confirm this trigger
    conflicting_signals: Mapped[list] = mapped_column(JSON, default=list)  # signal IDs that contradict
    verification_score: Mapped[float] = mapped_column(default=0.0)  # 0-100, multi-signal confidence
    
    # Impact assessment
    affected_workers_count: Mapped[int] = mapped_column(default=0)  # workers with active policies
    estimated_total_payout: Mapped[float] = mapped_column(default=0.0)  # potential payout amount
    actual_payout_amount: Mapped[float] = mapped_column(default=0.0)  # what was actually paid
    
    # Processing details
    auto_processed: Mapped[bool] = mapped_column(default=False)
    auto_processed_at: Mapped[datetime] = mapped_column(nullable=True)
    manual_review_required: Mapped[bool] = mapped_column(default=False)
    manual_review_at: Mapped[datetime] = mapped_column(nullable=True)
    
    # Claims generated from this trigger
    claims_generated: Mapped[list] = mapped_column(JSON, default=list)  # claim IDs
    claims_approved: Mapped[int] = mapped_column(default=0)
    claims_rejected: Mapped[int] = mapped_column(default=0)
    claims_pending: Mapped[int] = mapped_column(default=0)
    
    # Signal readings that contributed to this trigger
    signal_readings: Mapped[list] = mapped_column(JSON, default=list)  # signal IDs
    
    # Trigger metadata
    trigger_conditions: Mapped[dict] = mapped_column(JSON, nullable=False)  # exact conditions that fired
    trigger_data: Mapped[dict] = mapped_column(JSON, nullable=False)  # all data at trigger time
    
    # Geographic impact
    affected_areas: Mapped[list] = mapped_column(JSON, default=list)  # polygons or areas affected
    evacuation_required: Mapped[bool] = mapped_column(default=False)
    
    # Resolution
    resolved_at: Mapped[datetime] = mapped_column(nullable=True)
    resolution_reason: Mapped[str] = mapped_column(String(100), nullable=True)  # conditions_normalized, false_positive, etc.
    
    # Historical context
    is_recurring_event: Mapped[bool] = mapped_column(default=False)
    previous_occurrences: Mapped[int] = mapped_column(default=0)
    seasonality_pattern: Mapped[str] = mapped_column(String(50), nullable=True)  # monsoon, summer, winter, etc.
    
    # External references
    external_event_ids: Mapped[dict] = mapped_column(JSON, default=dict)  # IDs from external systems
    news_references: Mapped[list] = mapped_column(JSON, default=list)  # news article URLs/IDs
    
    def __repr__(self) -> str:
        return f"<TriggerEvent(id={self.id}, type={self.trigger_type.value}, status={self.status.value})>"
    
    @property
    def is_active(self) -> bool:
        return self.status == TriggerStatus.ACTIVE
    
    @property
    def is_verified(self) -> bool:
        return self.verification_score > 70.0
    
    @property
    def duration_hours(self) -> float:
        return self.duration_minutes / 60.0
    
    @property
    def ongoing_minutes(self) -> int:
        """How long this trigger has been active"""
        if self.status == TriggerStatus.ACTIVE:
            return int((datetime.utcnow() - self.first_detected).total_seconds() / 60)
        return self.duration_minutes
    
    @classmethod
    def generate_trigger_id(cls, trigger_type: str, dark_store_id: str, timestamp: datetime) -> str:
        """Generate unique trigger ID"""
        ts_str = timestamp.strftime("%Y%m%d%H%M%S")
        return f"TRIGGER-{trigger_type.upper()}-{dark_store_id[:8]}-{ts_str}"
