from sqlalchemy import String, Float, Boolean, JSON, Integer
from sqlalchemy.orm import Mapped, mapped_column, relationship
from . import Base


class DarkStore(Base):
    """Q-Commerce dark store node for KavachAI"""
    __tablename__ = "dark_stores"

    # Basic info
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    platform: Mapped[str] = mapped_column(String(50), nullable=False)  # blinkit, zepto, swiggy
    store_code: Mapped[str] = mapped_column(String(50), unique=True, nullable=True)
    
    # Location (precise for node-level coverage)
    latitude: Mapped[float] = mapped_column(Float, nullable=False)
    longitude: Mapped[float] = mapped_column(Float, nullable=False)
    address: Mapped[str] = mapped_column(String(500), nullable=False)
    city: Mapped[str] = mapped_column(String(100), nullable=False)
    state: Mapped[str] = mapped_column(String(100), nullable=False)
    pincode: Mapped[str] = mapped_column(String(20), nullable=False)
    
    # Operational radius
    delivery_radius_km: Mapped[float] = mapped_column(default=3.0)  # typical 2-3km
    node_coverage_area: Mapped[dict] = mapped_column(JSON, default=dict)  # geo polygon
    
    # Platform metrics
    orders_per_hour_baseline: Mapped[float] = mapped_column(default=20.0)
    delivery_partners_active: Mapped[int] = mapped_column(default=15)
    average_delivery_time_minutes: Mapped[int] = mapped_column(default=10)
    
    # Node risk assessment
    node_risk_score: Mapped[float] = mapped_column(default=50.0)  # 0-100, historical disruption risk
    disruption_frequency: Mapped[float] = mapped_column(default=0.12)  # avg disruptions per week
    seasonal_multiplier: Mapped[dict] = mapped_column(JSON, default=dict)  # monsoon, summer, etc.
    
    # Status
    is_active: Mapped[bool] = mapped_column(default=True)
    is_suspended: Mapped[bool] = mapped_column(default=False)  # platform suspensions
    last_suspension_time: Mapped[str] = mapped_column(String(50), nullable=True)
    
    # Relationships
    workers = relationship("Worker", back_populates="dark_store")
    policies = relationship("Policy", back_populates="dark_store")
    
    # Metadata
    platform_data: Mapped[dict] = mapped_column(JSON, default=dict)  # platform-specific info
    node_metadata: Mapped[dict] = mapped_column(JSON, default=dict)
    
    def __repr__(self) -> str:
        return f"<DarkStore(id={self.id}, name={self.name}, platform={self.platform})>"
    
    @property
    def is_high_risk_node(self) -> bool:
        return self.node_risk_score > 70
    
    @property
    def coordinates(self) -> tuple:
        return (self.latitude, self.longitude)
