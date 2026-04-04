"""
Comprehensive monitoring and logging system for KavachAI
Includes structured logging, metrics collection, and health checks
"""

import logging
import json
import time
import asyncio
from datetime import datetime, timedelta
from typing import Dict, Any, Optional, List
from dataclasses import dataclass, asdict
from enum import Enum
import psutil
import redis
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from .database import get_async_session
from .ml.pricing_model import PricingModel
from .ml.fraud_detection import FraudDetector
from .ml.income_loss_predictor import IncomeLossPredictor
from .services.trigger_engine import TriggerEngine
from .services.signal_integrations import SignalIntegrator

class LogLevel(Enum):
    DEBUG = "DEBUG"
    INFO = "INFO"
    WARNING = "WARNING"
    ERROR = "ERROR"
    CRITICAL = "CRITICAL"

class MetricType(Enum):
    COUNTER = "counter"
    GAUGE = "gauge"
    HISTOGRAM = "histogram"
    TIMER = "timer"

@dataclass
class LogEntry:
    timestamp: datetime
    level: LogLevel
    service: str
    message: str
    metadata: Dict[str, Any]
    trace_id: Optional[str] = None
    user_id: Optional[str] = None

@dataclass
class Metric:
    name: str
    value: float
    metric_type: MetricType
    timestamp: datetime
    labels: Dict[str, str]
    unit: Optional[str] = None

@dataclass
class HealthCheck:
    service: str
    status: str  # "healthy", "degraded", "unhealthy"
    message: str
    timestamp: datetime
    response_time_ms: Optional[float] = None
    details: Optional[Dict[str, Any]] = None

class StructuredLogger:
    def __init__(self, service_name: str):
        self.service_name = service_name
        self.logger = logging.getLogger(service_name)
        self.logger.setLevel(logging.INFO)
        
        # Create console handler with JSON formatter
        handler = logging.StreamHandler()
        formatter = logging.Formatter(
            '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
        )
        handler.setFormatter(formatter)
        self.logger.addHandler(handler)
        
    def _log(self, level: LogLevel, message: str, **kwargs):
        log_entry = LogEntry(
            timestamp=datetime.utcnow(),
            level=level,
            service=self.service_name,
            message=message,
            metadata=kwargs
        )
        
        # Log to console
        log_level = getattr(logging, level.value)
        self.logger.log(log_level, json.dumps(asdict(log_entry), default=str))
        
        # Store in Redis for real-time monitoring
        try:
            redis_client = redis.Redis.from_url("redis://localhost:6379")
            redis_client.lpush(
                f"logs:{self.service_name}",
                json.dumps(asdict(log_entry), default=str)
            )
            redis_client.ltrim(f"logs:{self.service_name}", 0, 999)  # Keep last 1000
            redis_client.expire(f"logs:{self.service_name}", 3600)  # 1 hour TTL
        except Exception as e:
            self.logger.error(f"Failed to store log in Redis: {e}")
    
    def debug(self, message: str, **kwargs):
        self._log(LogLevel.DEBUG, message, **kwargs)
    
    def info(self, message: str, **kwargs):
        self._log(LogLevel.INFO, message, **kwargs)
    
    def warning(self, message: str, **kwargs):
        self._log(LogLevel.WARNING, message, **kwargs)
    
    def error(self, message: str, **kwargs):
        self._log(LogLevel.ERROR, message, **kwargs)
    
    def critical(self, message: str, **kwargs):
        self._log(LogLevel.CRITICAL, message, **kwargs)

class MetricsCollector:
    def __init__(self):
        self.metrics: Dict[str, List[Metric]] = {}
        self.redis_client = redis.Redis.from_url("redis://localhost:6379")
    
    def record_metric(self, name: str, value: float, metric_type: MetricType, 
                   labels: Dict[str, str] = None, unit: str = None):
        metric = Metric(
            name=name,
            value=value,
            metric_type=metric_type,
            timestamp=datetime.utcnow(),
            labels=labels or {},
            unit=unit
        )
        
        if name not in self.metrics:
            self.metrics[name] = []
        
        self.metrics[name].append(metric)
        
        # Keep only last 1000 metrics in memory
        if len(self.metrics[name]) > 1000:
            self.metrics[name] = self.metrics[name][-1000:]
        
        # Store in Redis
        try:
            self.redis_client.hset(
                f"metrics:{name}",
                str(int(time.time())),
                json.dumps(asdict(metric), default=str)
            )
            self.redis_client.expire(f"metrics:{name}", 3600)  # 1 hour TTL
        except Exception as e:
            print(f"Failed to store metric in Redis: {e}")
    
    def increment_counter(self, name: str, labels: Dict[str, str] = None):
        current_value = 0
        try:
            stored = self.redis_client.get(f"counters:{name}")
            if stored:
                current_value = float(stored)
        except:
            pass
        
        new_value = current_value + 1
        self.redis_client.set(f"counters:{name}", new_value, ex=3600)
        self.record_metric(name, new_value, MetricType.COUNTER, labels)
    
    def set_gauge(self, name: str, value: float, labels: Dict[str, str] = None):
        self.redis_client.set(f"gauges:{name}", value, ex=3600)
        self.record_metric(name, value, MetricType.GAUGE, labels)
    
    def record_timer(self, name: str, duration_ms: float, labels: Dict[str, str] = None):
        self.record_metric(name, duration_ms, MetricType.TIMER, labels, "ms")
    
    def get_metrics(self, name: str = None) -> Dict[str, List[Metric]]:
        if name:
            return {name: self.metrics.get(name, [])}
        return self.metrics

class HealthMonitor:
    def __init__(self, logger: StructuredLogger, metrics: MetricsCollector):
        self.logger = logger
        self.metrics = metrics
        self.health_checks: Dict[str, HealthCheck] = {}
    
    async def check_database_health(self) -> HealthCheck:
        start_time = time.time()
        try:
            async with get_async_session() as db:
                result = await db.execute(text("SELECT 1"))
                await result.fetchone()
            
            response_time = (time.time() - start_time) * 1000
            return HealthCheck(
                service="database",
                status="healthy",
                message="Database connection successful",
                timestamp=datetime.utcnow(),
                response_time_ms=response_time
            )
        except Exception as e:
            response_time = (time.time() - start_time) * 1000
            return HealthCheck(
                service="database",
                status="unhealthy",
                message=f"Database connection failed: {str(e)}",
                timestamp=datetime.utcnow(),
                response_time_ms=response_time
            )
    
    async def check_redis_health(self) -> HealthCheck:
        start_time = time.time()
        try:
            redis_client = redis.Redis.from_url("redis://localhost:6379")
            redis_client.ping()
            
            response_time = (time.time() - start_time) * 1000
            return HealthCheck(
                service="redis",
                status="healthy",
                message="Redis connection successful",
                timestamp=datetime.utcnow(),
                response_time_ms=response_time
            )
        except Exception as e:
            response_time = (time.time() - start_time) * 1000
            return HealthCheck(
                service="redis",
                status="unhealthy",
                message=f"Redis connection failed: {str(e)}",
                timestamp=datetime.utcnow(),
                response_time_ms=response_time
            )
    
    async def check_ml_models_health(self) -> HealthCheck:
        start_time = time.time()
        try:
            # Check if ML models are loaded
            pricing_model = PricingModel()
            fraud_detector = FraudDetector()
            loss_predictor = IncomeLossPredictor()
            
            # Test with dummy data
            pricing_model.calculate_risk_score(
                "test-node", "bangalore", "blinkit", 12.9716, 77.5946
            )
            
            response_time = (time.time() - start_time) * 1000
            return HealthCheck(
                service="ml_models",
                status="healthy",
                message="All ML models loaded and functional",
                timestamp=datetime.utcnow(),
                response_time_ms=response_time
            )
        except Exception as e:
            response_time = (time.time() - start_time) * 1000
            return HealthCheck(
                service="ml_models",
                status="unhealthy",
                message=f"ML models error: {str(e)}",
                timestamp=datetime.utcnow(),
                response_time_ms=response_time
            )
    
    async def check_external_apis_health(self) -> HealthCheck:
        start_time = time.time()
        try:
            signal_integrator = SignalIntegrator()
            
            # Test API connectivity (without making actual calls)
            # This would check API keys and basic connectivity
            apis_status = {
                "weather": bool(signal_integrator.openweathermap_api_key),
                "aqi": bool(signal_integrator.waqi_api_key),
                "news": bool(signal_integrator.newsdata_api_key),
                "google_maps": bool(signal_integrator.google_maps_api_key)
            }
            
            failed_apis = [api for api, status in apis_status.items() if not status]
            
            if failed_apis:
                status = "degraded" if len(failed_apis) < 2 else "unhealthy"
                message = f"Failed APIs: {', '.join(failed_apis)}"
            else:
                status = "healthy"
                message = "All external APIs configured"
            
            response_time = (time.time() - start_time) * 1000
            return HealthCheck(
                service="external_apis",
                status=status,
                message=message,
                timestamp=datetime.utcnow(),
                response_time_ms=response_time,
                details=apis_status
            )
        except Exception as e:
            response_time = (time.time() - start_time) * 1000
            return HealthCheck(
                service="external_apis",
                status="unhealthy",
                message=f"External APIs check failed: {str(e)}",
                timestamp=datetime.utcnow(),
                response_time_ms=response_time
            )
    
    def check_system_resources(self) -> HealthCheck:
        try:
            cpu_percent = psutil.cpu_percent(interval=1)
            memory = psutil.virtual_memory()
            disk = psutil.disk_usage('/')
            
            details = {
                "cpu_percent": cpu_percent,
                "memory_percent": memory.percent,
                "disk_percent": disk.percent,
                "memory_available_gb": memory.available / (1024**3),
                "disk_free_gb": disk.free / (1024**3)
            }
            
            # Determine overall health
            if cpu_percent > 90 or memory.percent > 90 or disk.percent > 95:
                status = "unhealthy"
                message = "Critical resource usage"
            elif cpu_percent > 70 or memory.percent > 70 or disk.percent > 80:
                status = "degraded"
                message = "High resource usage"
            else:
                status = "healthy"
                message = "Resource usage normal"
            
            return HealthCheck(
                service="system_resources",
                status=status,
                message=message,
                timestamp=datetime.utcnow(),
                details=details
            )
        except Exception as e:
            return HealthCheck(
                service="system_resources",
                status="unhealthy",
                message=f"System resource check failed: {str(e)}",
                timestamp=datetime.utcnow()
            )
    
    async def run_all_health_checks(self) -> Dict[str, HealthCheck]:
        """Run all health checks and return results"""
        checks = {
            "database": await self.check_database_health(),
            "redis": await self.check_redis_health(),
            "ml_models": await self.check_ml_models_health(),
            "external_apis": await self.check_external_apis_health(),
            "system_resources": self.check_system_resources()
        }
        
        self.health_checks = checks
        
        # Log overall health status
        unhealthy_count = sum(1 for check in checks.values() if check.status == "unhealthy")
        degraded_count = sum(1 for check in checks.values() if check.status == "degraded")
        
        if unhealthy_count > 0:
            self.logger.critical(
                "System health check failed",
                unhealthy_services=unhealthy_count,
                degraded_services=degraded_count,
                total_checks=len(checks)
            )
        elif degraded_count > 0:
            self.logger.warning(
                "System health degraded",
                unhealthy_services=unhealthy_count,
                degraded_services=degraded_count,
                total_checks=len(checks)
            )
        else:
            self.logger.info(
                "All health checks passed",
                total_checks=len(checks)
            )
        
        return checks
    
    def get_overall_health(self) -> str:
        """Get overall system health status"""
        if not self.health_checks:
            return "unknown"
        
        statuses = [check.status for check in self.health_checks.values()]
        
        if "unhealthy" in statuses:
            return "unhealthy"
        elif "degraded" in statuses:
            return "degraded"
        else:
            return "healthy"

class MonitoringService:
    def __init__(self):
        self.logger = StructuredLogger("kavachai")
        self.metrics = MetricsCollector()
        self.health_monitor = HealthMonitor(self.logger, self.metrics)
        
        # Start background monitoring tasks
        self._setup_monitoring()
    
    def _setup_monitoring(self):
        """Setup background monitoring tasks"""
        asyncio.create_task(self._collect_system_metrics())
        asyncio.create_task(self._periodic_health_checks())
    
    async def _collect_system_metrics(self):
        """Collect system metrics every 30 seconds"""
        while True:
            try:
                # CPU and Memory
                cpu_percent = psutil.cpu_percent(interval=1)
                memory = psutil.virtual_memory()
                
                self.metrics.set_gauge("system_cpu_percent", cpu_percent)
                self.metrics.set_gauge("system_memory_percent", memory.percent)
                self.metrics.set_gauge("system_memory_available_gb", memory.available / (1024**3))
                
                # Disk
                disk = psutil.disk_usage('/')
                self.metrics.set_gauge("system_disk_percent", disk.percent)
                self.metrics.set_gauge("system_disk_free_gb", disk.free / (1024**3))
                
                # Network (basic stats)
                network = psutil.net_io_counters()
                self.metrics.increment_counter("network_bytes_sent", labels={"direction": "out"})
                self.metrics.increment_counter("network_bytes_recv", labels={"direction": "in"})
                
            except Exception as e:
                self.logger.error("Failed to collect system metrics", error=str(e))
            
            await asyncio.sleep(30)
    
    async def _periodic_health_checks(self):
        """Run health checks every 5 minutes"""
        while True:
            try:
                await self.health_monitor.run_all_health_checks()
            except Exception as e:
                self.logger.error("Health check failed", error=str(e))
            
            await asyncio.sleep(300)  # 5 minutes
    
    def log_request(self, method: str, path: str, status_code: int, 
                   response_time_ms: float, user_id: str = None, **kwargs):
        """Log HTTP request"""
        self.logger.info(
            f"{method} {path} - {status_code}",
            method=method,
            path=path,
            status_code=status_code,
            response_time_ms=response_time_ms,
            user_id=user_id,
            **kwargs
        )
        
        # Record metrics
        self.metrics.record_timer("http_request_duration", response_time_ms, {
            "method": method,
            "path": path,
            "status_code": str(status_code)
        })
        
        self.metrics.increment_counter("http_requests_total", {
            "method": method,
            "path": path,
            "status_code": str(status_code)
        })
    
    def log_business_event(self, event_type: str, **kwargs):
        """Log business events"""
        self.logger.info(
            f"Business event: {event_type}",
            event_type=event_type,
            **kwargs
        )
        
        self.metrics.increment_counter("business_events_total", {
            "event_type": event_type
        })
    
    def log_ml_prediction(self, model_name: str, prediction_type: str, 
                        confidence: float, **kwargs):
        """Log ML predictions"""
        self.logger.info(
            f"ML prediction: {model_name} - {prediction_type}",
            model_name=model_name,
            prediction_type=prediction_type,
            confidence=confidence,
            **kwargs
        )
        
        self.metrics.record_timer("ml_prediction_time", kwargs.get("prediction_time_ms", 0), {
            "model_name": model_name,
            "prediction_type": prediction_type
        })
        
        self.metrics.set_gauge("ml_prediction_confidence", confidence, {
            "model_name": model_name,
            "prediction_type": prediction_type
        })

# Global monitoring instance
monitoring_service = MonitoringService()

# Convenience functions
def get_logger(service_name: str) -> StructuredLogger:
    return StructuredLogger(service_name)

def get_metrics() -> MetricsCollector:
    return monitoring_service.metrics

def get_health_monitor() -> HealthMonitor:
    return monitoring_service.health_monitor
