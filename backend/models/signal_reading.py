from sqlalchemy import String, Float, Integer, Boolean, JSON, DateTime, ForeignKey, Text, Enum
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy import UUID
from datetime import datetime
import enum
from . import Base


class SignalType(enum.Enum):
    WEATHER = "weather"
    AQI = "aqi"
    TRAFFIC = "traffic"
    NEWS = "news"
    PLATFORM_WEBHOOK = "platform_webhook"
    CIVIC_ALERT = "civic_alert"


class SignalSeverity(enum.Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class SignalReading(Base):
    """Real-time signal data for parametric triggers"""
    __tablename__ = "signal_readings"

    # Signal identification
    signal_id: Mapped[str] = mapped_column(String(100), unique=True, nullable=False, index=True)
    signal_type: Mapped[SignalType] = mapped_column(Enum(SignalType), nullable=False)
    source: Mapped[str] = mapped_column(String(100), nullable=False)  # open_meteo, waqi, google_maps, newsdata, etc.
    
    # Dark store node this reading applies to
    dark_store_id: Mapped[str] = mapped_column(String(36), ForeignKey("dark_stores.id"), nullable=False)
    dark_store = relationship("DarkStore")
    
    # Geo location
    latitude: Mapped[float] = mapped_column(nullable=False)
    longitude: Mapped[float] = mapped_column(nullable=False)
    impact_radius_km: Mapped[float] = mapped_column(default=5.0)
    
    # Signal-specific values
    # Weather signals
    rainfall_mm_per_hour: Mapped[float] = mapped_column(nullable=True)
    temperature_celsius: Mapped[float] = mapped_column(nullable=True)
    humidity_percent: Mapped[float] = mapped_column(nullable=True)
    wind_speed_kmh: Mapped[float] = mapped_column(nullable=True)
    
    # Reading details
    signal_value: Mapped[float] = mapped_column(nullable=True)
    confidence_score: Mapped[float] = mapped_column(default=0.9)
    operational_metadata: Mapped[dict] = mapped_column(JSON, default=dict)
    no2_level: Mapped[float] = mapped_column(nullable=True)
    
    # Traffic signals
    congestion_index: Mapped[float] = mapped_column(nullable=True)  # 0-100
    traffic_speed_kmh: Mapped[float] = mapped_column(nullable=True)
    incidents_count: Mapped[int] = mapped_column(nullable=True)
    
    # Platform webhook signals
    platform_status: Mapped[str] = mapped_column(String(50), nullable=True)  # active, suspended, maintenance
    orders_per_minute: Mapped[float] = mapped_column(nullable=True)
    active_delivery_partners: Mapped[int] = mapped_column(nullable=True)
    average_delivery_time: Mapped[int] = mapped_column(nullable=True)
    
    # News/civic signals
    news_keywords: Mapped[list] = mapped_column(JSON, default=list)
    civic_event_type: Mapped[str] = mapped_column(String(50), nullable=True)  # bandh, curfew, strike, etc.
    affected_radius_km: Mapped[float] = mapped_column(nullable=True)
    
    # Signal metadata
    severity: Mapped[SignalSeverity] = mapped_column(Enum(SignalSeverity), default=SignalSeverity.LOW)
    # Risk assessment
    severity_score: Mapped[float] = mapped_column(default=0.5)  # 0.0 to 1.0
    data_quality_score: Mapped[float] = mapped_column(default=1.0)  # reliability of source
    
    # Timestamps
    signal_timestamp: Mapped[datetime] = mapped_column(nullable=False)  # when signal occurred
    received_at: Mapped[datetime] = mapped_column(default=datetime.utcnow)  # when received
    expires_at: Mapped[datetime] = mapped_column(nullable=True)  # when this reading becomes stale
    
    # Processing status
    is_processed: Mapped[bool] = mapped_column(Boolean, default=False)
    processed_at: Mapped[datetime] = mapped_column(nullable=True)
    processing_error: Mapped[str] = mapped_column(Text, nullable=True)
    
    # Trigger evaluation
    trigger_evaluation: Mapped[dict] = mapped_column(JSON, default=dict)  # which thresholds were checked
    triggered_thresholds: Mapped[list] = mapped_column(JSON, default=list)  # which thresholds were crossed
    
    # Raw API response for debugging
    raw_data: Mapped[dict] = mapped_column(JSON, nullable=False)
    
    # Additional metadata
    signal_tags: Mapped[dict] = mapped_column(JSON, default=dict)
    
    def __repr__(self) -> str:
        return f"<SignalReading(id={self.id}, type={self.signal_type.value}, node={self.dark_store_id})>"
    
    @property
    def is_stale(self) -> bool:
        return datetime.utcnow() > self.expires_at if self.expires_at else False
    
    @property
    def exceeds_rainfall_threshold(self) -> bool:
        return self.rainfall_mm_per_hour and self.rainfall_mm_per_hour > 40.0
    
    @property
    def exceeds_heat_threshold(self) -> bool:
        return self.temperature_celsius and self.temperature_celsius > 45.0
    
    @property
    def exceeds_pollution_threshold(self) -> bool:
        return self.aqi_value and self.aqi_value > 350
    
    @property
    def exceeds_traffic_threshold(self) -> bool:
        return self.congestion_index and self.congestion_index > 80.0
    
    @classmethod
    def generate_signal_id(cls, signal_type: str, dark_store_id: str, timestamp: datetime) -> str:
        """Generate unique signal ID"""
        ts_str = timestamp.strftime("%Y%m%d%H%M%S")
        return f"{signal_type.upper()}-{dark_store_id[:8]}-{ts_str}"
