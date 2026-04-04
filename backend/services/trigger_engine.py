"""
Parametric Trigger Engine for KavachAI
Evaluates real-time signals against thresholds to fire insurance claims
"""

import asyncio
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple
import logging
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, or_

from models import (
    SignalReading, TriggerEvent, Claim, Policy, Worker, DarkStore,
    SignalType, TriggerType, TriggerStatus, ClaimStatus, ClaimTriggerType
)
from database import get_db
from ml.pricing_model import pricing_model
from ml.income_loss_predictor import income_loss_predictor
from ml.fraud_detection import fraud_detection_model

logger = logging.getLogger(__name__)


class ParametricTriggerEngine:
    """Core engine for evaluating parametric triggers and generating claims"""
    
    # Trigger thresholds based on README specifications
    TRIGGER_THRESHOLDS = {
        TriggerType.HEAVY_RAINFALL: 40.0,      # > 40mm/hr
        TriggerType.EXTREME_HEAT: 45.0,         # > 45°C
        TriggerType.SEVERE_POLLUTION: 350,      # AQI > 350
        TriggerType.TRAFFIC_GRIDLOCK: 80.0,    # Congestion index > 80%
        TriggerType.CIVIC_DISRUPTION: 0.5,     # News confidence > 50%
        TriggerType.PLATFORM_SHUTDOWN: 30       # Zero deliveries for 30+ min
    }
    
    def __init__(self):
        self.active_triggers = {}  # Cache of active triggers by node
        self.signal_cache = {}     # Cache of recent signals by node
    
    async def evaluate_signal(self, signal_reading: SignalReading, db: AsyncSession) -> List[TriggerEvent]:
        """Evaluate a new signal reading and potentially fire triggers"""
        
        try:
            # Cache the signal
            node_id = signal_reading.dark_store_id
            if node_id not in self.signal_cache:
                self.signal_cache[node_id] = []
            
            self.signal_cache[node_id].append(signal_reading)
            
            # Keep only last 30 minutes of signals per node
            cutoff_time = datetime.utcnow() - timedelta(minutes=30)
            self.signal_cache[node_id] = [
                s for s in self.signal_cache[node_id] 
                if s.signal_timestamp > cutoff_time
            ]
            
            # Check each trigger type
            triggered_events = []
            
            for trigger_type in TriggerType:
                trigger_event = await self._evaluate_trigger_type(
                    trigger_type, signal_reading, db
                )
                if trigger_event:
                    triggered_events.append(trigger_event)
            
            return triggered_events
            
        except Exception as e:
            logger.error(f"Signal evaluation failed: {e}")
            return []
    
    async def _evaluate_trigger_type(self, trigger_type: TriggerType, 
                                   signal_reading: SignalReading, 
                                   db: AsyncSession) -> Optional[TriggerEvent]:
        """Evaluate a specific trigger type for a signal"""
        
        try:
            threshold = self.TRIGGER_THRESHOLDS.get(trigger_type)
            if not threshold:
                return None
            
            # Check if signal crosses threshold
            crosses_threshold, actual_value = await self._check_threshold(
                trigger_type, signal_reading, threshold
            )
            
            if not crosses_threshold:
                return None
            
            # Check if there's already an active trigger for this node and type
            existing_trigger = await self._get_active_trigger(
                signal_reading.dark_store_id, trigger_type, db
            )
            
            if existing_trigger:
                # Update existing trigger
                return await self._update_existing_trigger(
                    existing_trigger, signal_reading, actual_value, db
                )
            else:
                # Create new trigger
                return await self._create_new_trigger(
                    trigger_type, signal_reading, actual_value, db
                )
            
        except Exception as e:
            logger.error(f"Trigger type evaluation failed for {trigger_type}: {e}")
            return None
    
    async def _check_threshold(self, trigger_type: TriggerType, 
                              signal_reading: SignalReading, 
                              threshold: float) -> Tuple[bool, float]:
        """Check if signal reading crosses threshold"""
        
        try:
            if trigger_type == TriggerType.HEAVY_RAINFALL:
                actual_value = signal_reading.rainfall_mm_per_hour or 0
                return actual_value > threshold, actual_value
            
            elif trigger_type == TriggerType.EXTREME_HEAT:
                actual_value = signal_reading.temperature_celsius or 0
                return actual_value > threshold, actual_value
            
            elif trigger_type == TriggerType.SEVERE_POLLUTION:
                actual_value = signal_reading.aqi_value or 0
                return actual_value > threshold, actual_value
            
            elif trigger_type == TriggerType.TRAFFIC_GRIDLOCK:
                actual_value = signal_reading.congestion_index or 0
                return actual_value > threshold, actual_value
            
            elif trigger_type == TriggerType.CIVIC_DISRUPTION:
                # For civic disruption, check news confidence
                actual_value = signal_reading.confidence_score or 0
                return actual_value > threshold, actual_value
            
            elif trigger_type == TriggerType.PLATFORM_SHUTDOWN:
                # Check for platform suspension
                is_suspended = signal_reading.platform_status == "suspended"
                actual_value = 1.0 if is_suspended else 0.0
                return is_suspended, actual_value
            
            return False, 0.0
            
        except Exception as e:
            logger.error(f"Threshold check failed: {e}")
            return False, 0.0
    
    async def _get_active_trigger(self, dark_store_id: str, 
                                 trigger_type: TriggerType, 
                                 db: AsyncSession) -> Optional[TriggerEvent]:
        """Get existing active trigger for node and type"""
        
        try:
            result = await db.execute(
                select(TriggerEvent).where(
                    and_(
                        TriggerEvent.dark_store_id == dark_store_id,
                        TriggerEvent.trigger_type == trigger_type,
                        TriggerEvent.status == TriggerStatus.ACTIVE
                    )
                )
            )
            return result.scalar_one_or_none()
            
        except Exception as e:
            logger.error(f"Failed to get active trigger: {e}")
            return None
    
    async def _update_existing_trigger(self, existing_trigger: TriggerEvent,
                                     signal_reading: SignalReading,
                                     actual_value: float,
                                     db: AsyncSession) -> TriggerEvent:
        """Update existing trigger with new signal data"""
        
        try:
            # Update trigger with new peak value and timing
            existing_trigger.last_detected = signal_reading.signal_timestamp
            existing_trigger.current_value = actual_value
            existing_trigger.peak_value = max(existing_trigger.peak_value, actual_value)
            existing_trigger.duration_minutes = int(
                (existing_trigger.last_detected - existing_trigger.first_detected).total_seconds() / 60
            )
            
            # Add signal to trigger's signal readings
            if not existing_trigger.signal_readings:
                existing_trigger.signal_readings = []
            existing_trigger.signal_readings.append(signal_reading.id)
            
            # Update verification score with new signal
            await self._update_trigger_verification(existing_trigger, signal_reading, db)
            
            await db.commit()
            await db.refresh(existing_trigger)
            
            logger.info(f"Updated trigger {existing_trigger.trigger_id} with new signal")
            return existing_trigger
            
        except Exception as e:
            logger.error(f"Failed to update existing trigger: {e}")
            await db.rollback()
            return existing_trigger
    
    async def _create_new_trigger(self, trigger_type: TriggerType,
                                 signal_reading: SignalReading,
                                 actual_value: float,
                                 db: AsyncSession) -> TriggerEvent:
        """Create new trigger event"""
        
        try:
            # Get trigger threshold
            threshold = self.TRIGGER_THRESHOLDS.get(trigger_type, 0)
            
            # Create new trigger
            trigger = TriggerEvent(
                trigger_id=TriggerEvent.generate_trigger_id(
                    trigger_type.value, 
                    signal_reading.dark_store_id,
                    signal_reading.signal_timestamp
                ),
                trigger_type=trigger_type,
                dark_store_id=signal_reading.dark_store_id,
                trigger_latitude=signal_reading.latitude,
                trigger_longitude=signal_reading.longitude,
                first_detected=signal_reading.signal_timestamp,
                last_detected=signal_reading.signal_timestamp,
                threshold_value=threshold,
                peak_value=actual_value,
                current_value=actual_value,
                trigger_conditions={
                    "threshold": threshold,
                    "actual_value": actual_value,
                    "signal_source": signal_reading.source,
                    "signal_confidence": signal_reading.confidence_score
                },
                trigger_data=signal_reading.raw_data,
                signal_readings=[signal_reading.id]
            )
            
            # Calculate initial verification score
            await self._update_trigger_verification(trigger, signal_reading, db)
            
            db.add(trigger)
            await db.commit()
            await db.refresh(trigger)
            
            logger.info(f"Created new trigger {trigger.trigger_id}")
            
            # Generate claims for affected workers
            await self._generate_claims_for_trigger(trigger, db)
            
            return trigger
            
        except Exception as e:
            logger.error(f"Failed to create new trigger: {e}")
            await db.rollback()
            return None
    
    async def _update_trigger_verification(self, trigger: TriggerEvent,
                                         signal_reading: SignalReading,
                                         db: AsyncSession):
        """Update trigger verification score with multi-signal analysis"""
        
        try:
            node_signals = self.signal_cache.get(trigger.dark_store_id, [])
            
            # Count corroborating signals
            verifying_signals = []
            conflicting_signals = []
            
            for signal in node_signals:
                if signal.id == signal_reading.id:
                    continue
                
                # Check if signal corroborates trigger
                if await self._signal_corroborates_trigger(signal, trigger.trigger_type):
                    verifying_signals.append(signal.id)
                else:
                    conflicting_signals.append(signal.id)
            
            # Calculate verification score
            total_signals = len(verifying_signals) + len(conflicting_signals) + 1
            verification_score = (len(verifying_signals) + 1) / total_signals * 100
            
            trigger.verifying_signals = verifying_signals
            trigger.conflicting_signals = conflicting_signals
            trigger.verification_score = verification_score
            trigger.confidence_score = min(100, verification_score * signal_reading.confidence_score)
            
        except Exception as e:
            logger.error(f"Failed to update trigger verification: {e}")
    
    async def _signal_corroborates_trigger(self, signal: SignalReading, 
                                          trigger_type: TriggerType) -> bool:
        """Check if a signal corroborates a trigger type"""
        
        try:
            if trigger_type == TriggerType.HEAVY_RAINFALL:
                return signal.signal_type == SignalType.WEATHER and signal.rainfall_mm_per_hour > 20
            
            elif trigger_type == TriggerType.EXTREME_HEAT:
                return signal.signal_type == SignalType.WEATHER and signal.temperature_celsius > 35
            
            elif trigger_type == TriggerType.SEVERE_POLLUTION:
                return signal.signal_type == SignalType.AQI and signal.aqi_value > 200
            
            elif trigger_type == TriggerType.TRAFFIC_GRIDLOCK:
                return signal.signal_type == SignalType.TRAFFIC and signal.congestion_index > 60
            
            elif trigger_type == TriggerType.CIVIC_DISRUPTION:
                return signal.signal_type in [SignalType.NEWS, SignalType.CIVIC_ALERT]
            
            elif trigger_type == TriggerType.PLATFORM_SHUTDOWN:
                return signal.signal_type == SignalType.PLATFORM_WEBHOOK
            
            return False
            
        except Exception as e:
            logger.error(f"Signal corroboration check failed: {e}")
            return False
    
    async def _generate_claims_for_trigger(self, trigger: TriggerEvent, db: AsyncSession):
        """Generate claims for all workers affected by trigger"""
        
        try:
            # Get active policies for workers at this dark store
            result = await db.execute(
                select(Policy, Worker).join(Worker).where(
                    and_(
                        Policy.dark_store_id == trigger.dark_store_id,
                        Policy.status == "active",
                        Policy.is_active == True,
                        Policy.end_date > datetime.utcnow(),
                        Worker.is_active == True
                    )
                )
            )
            
            active_policies = result.all()
            
            for policy, worker in active_policies:
                claim = await self._create_claim_for_worker(
                    trigger, policy, worker, db
                )
                if claim:
                    logger.info(f"Generated claim {claim.claim_number} for worker {worker.id}")
            
        except Exception as e:
            logger.error(f"Failed to generate claims for trigger: {e}")
    
    async def _create_claim_for_worker(self, trigger: TriggerEvent,
                                     policy: Policy,
                                     worker: Worker,
                                     db: AsyncSession) -> Optional[Claim]:
        """Create a claim for a specific worker"""
        
        try:
            # Calculate income loss using Prophet model
            income_loss_result = income_loss_predictor.predict_income_loss(
                worker_hourly_rate=worker.hourly_rate or 150.0,
                disruption_duration_minutes=trigger.duration_minutes,
                trigger_type=trigger.trigger_type.value,
                start_time=trigger.first_detected,
                worker_data={
                    'account_age_days': worker.account_age_days,
                    'total_claims': worker.total_claims,
                    'average_weekly_earnings': worker.average_weekly_earnings
                },
                node_data={
                    'latitude': trigger.trigger_latitude,
                    'longitude': trigger.trigger_longitude,
                    'node_risk_score': 50.0  # Would come from dark store
                }
            )
            
            estimated_loss = income_loss_result['predicted_loss']
            
            # Check if remaining coverage allows this claim
            if policy.remaining_coverage < estimated_loss:
                logger.warning(f"Insufficient coverage for worker {worker.id}")
                return None
            
            # Perform fraud detection
            fraud_result = fraud_detection_model.detect_fraud(
                claim_data={
                    'gps_accuracy_radius': worker.gps_accuracy_radius,
                    'claim_latitude': trigger.trigger_latitude,
                    'claim_longitude': trigger.trigger_longitude,
                    'platform_session_active': True,  # Would come from platform API
                    'device_info': {},
                    'location_data': {},
                    'timing_data': {},
                    'network_data': {}
                },
                worker_data={
                    'account_age_days': worker.account_age_days,
                    'total_claims': worker.total_claims,
                    'current_latitude': worker.current_latitude,
                    'current_longitude': worker.current_longitude,
                    'last_claim_date': worker.last_claim_date
                },
                node_data={
                    'latitude': trigger.trigger_latitude,
                    'longitude': trigger.trigger_longitude,
                    'avg_claim_frequency': 0.05
                },
                recent_claims=[]  # Would fetch from database
            )
            
            # Determine claim status based on fraud score
            fraud_score = fraud_result['fraud_score']
            processing_tier = fraud_result['processing_tier']
            
            if processing_tier == "auto" and fraud_score < 30:
                claim_status = ClaimStatus.AUTO_APPROVED
            elif processing_tier == "hold":
                claim_status = ClaimStatus.SOFT_HOLD
            else:
                claim_status = ClaimStatus.MANUAL_REVIEW
            
            # Create claim
            claim = Claim(
                claim_number=Claim.generate_claim_number(),
                policy_id=policy.id,
                worker_id=worker.id,
                dark_store_id=trigger.dark_store_id,
                trigger_type=ClaimTriggerType(trigger.trigger_type.value),
                trigger_event_id=trigger.id,
                trigger_threshold=trigger.threshold_value,
                actual_value=trigger.peak_value,
                trigger_confidence=trigger.confidence_score,
                trigger_time=trigger.first_detected,
                disruption_duration_minutes=trigger.duration_minutes,
                estimated_income_loss=estimated_loss,
                payout_amount=estimated_loss if claim_status == ClaimStatus.AUTO_APPROVED else None,
                status=claim_status,
                processing_tier=processing_tier,
                fraud_score=fraud_score,
                fraud_indicators=fraud_result['fraud_indicators'],
                behavioral_fingerprint=fraud_result['behavioral_fingerprint'],
                syndicate_risk_score=fraud_result['syndicate_risk_score'],
                claim_latitude=trigger.trigger_latitude,
                claim_longitude=trigger.trigger_longitude,
                signal_readings=trigger.signal_readings,
                claim_metadata={
                    'trigger_verification_score': trigger.verification_score,
                    'income_loss_factors': income_loss_result['calculation_factors'],
                    'fraud_analysis': fraud_result
                }
            )
            
            db.add(claim)
            
            # Update policy
            policy.total_claims_this_week += 1
            if claim_status == ClaimStatus.AUTO_APPROVED:
                policy.total_payout_this_week += estimated_loss
                policy.remaining_coverage -= estimated_loss
            
            # Update worker
            worker.total_claims += 1
            worker.last_claim_date = datetime.utcnow()
            worker.fraud_score = max(worker.fraud_score, fraud_score)
            
            # Update trigger
            if not trigger.claims_generated:
                trigger.claims_generated = []
            trigger.claims_generated.append(claim.id)
            trigger.affected_workers_count += 1
            trigger.estimated_total_payout += estimated_loss
            
            await db.commit()
            await db.refresh(claim)
            
            # If auto-approved, initiate payment
            if claim_status == ClaimStatus.AUTO_APPROVED:
                await self._initiate_payment(claim, worker, db)
            
            return claim
            
        except Exception as e:
            logger.error(f"Failed to create claim for worker: {e}")
            await db.rollback()
            return None
    
    async def _initiate_payment(self, claim: Claim, worker: Worker, db: AsyncSession):
        """Initiate UPI payment for approved claim"""
        
        try:
            # This would integrate with Razorpay UPI Payouts API
            # For now, we'll just mark as payment initiated
            
            claim.payment_status = "initiated"
            claim.payment_initiated_time = datetime.utcnow()
            
            # In real implementation:
            # 1. Create Razorpay payout
            # 2. Get payout ID
            # 3. Update claim with payout details
            # 4. Send notification to worker
            
            logger.info(f"Payment initiated for claim {claim.claim_number}")
            
        except Exception as e:
            logger.error(f"Failed to initiate payment: {e}")
    
    async def resolve_trigger(self, trigger_id: str, db: AsyncSession):
        """Resolve a trigger when conditions normalize"""
        
        try:
            result = await db.execute(
                select(TriggerEvent).where(TriggerEvent.trigger_id == trigger_id)
            )
            trigger = result.scalar_one_or_none()
            
            if not trigger:
                return
            
            # Mark trigger as resolved
            trigger.status = TriggerStatus.CONFIRMED
            trigger.resolved_at = datetime.utcnow()
            trigger.resolution_reason = "conditions_normalized"
            
            # Calculate final duration
            trigger.duration_minutes = int(
                (trigger.last_detected - trigger.first_detected).total_seconds() / 60
            )
            
            await db.commit()
            logger.info(f"Resolved trigger {trigger_id}")
            
        except Exception as e:
            logger.error(f"Failed to resolve trigger: {e}")
            await db.rollback()
    
    async def cleanup_expired_triggers(self, db: AsyncSession):
        """Clean up expired triggers"""
        
        try:
            # Mark triggers as expired if no signals for 2 hours
            cutoff_time = datetime.utcnow() - timedelta(hours=2)
            
            result = await db.execute(
                select(TriggerEvent).where(
                    and_(
                        TriggerEvent.status == TriggerStatus.ACTIVE,
                        TriggerEvent.last_detected < cutoff_time
                    )
                )
            )
            
            expired_triggers = result.scalars().all()
            
            for trigger in expired_triggers:
                trigger.status = TriggerStatus.EXPIRED
                trigger.resolved_at = datetime.utcnow()
                trigger.resolution_reason = "timeout_no_signals"
            
            await db.commit()
            logger.info(f"Cleaned up {len(expired_triggers)} expired triggers")
            
        except Exception as e:
            logger.error(f"Failed to cleanup expired triggers: {e}")
            await db.rollback()


# Singleton instance for global use
trigger_engine = ParametricTriggerEngine()
