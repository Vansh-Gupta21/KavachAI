"""
Admin Router for KavachAI
Administrative endpoints for monitoring and manual interventions
"""

from fastapi import APIRouter, Depends, HTTPException, Query, Path, Body
from pydantic import BaseModel, Field
from sqlalchemy import select, desc, and_, or_
from sqlalchemy.ext.asyncio import AsyncSession
from typing import Optional, List, Dict, Any
from datetime import datetime, timedelta
import logging
import redis.asyncio as redis

from database import get_db
from config import settings
from models import TriggerEvent, Claim, SignalReading, DarkStore
from models.trigger_event import TriggerType, TriggerSeverity, TriggerStatus
from models.claim import ClaimStatus
from workers.signal_poller import TRIGGER_CONFIG

router = APIRouter(prefix="/admin", tags=["admin"])


# Request/Response Models
class TriggerEventResponse(BaseModel):
    id: str
    trigger_id: str
    trigger_type: str
    severity: str
    title: str
    description: str
    source_system: str
    status: str
    created_at: str
    related_darkstore_id: Optional[str] = None
    related_claim_id: Optional[str] = None


class ClaimResponse(BaseModel):
    id: str
    claim_number: str
    claim_type: str
    description: str
    status: str
    priority: str
    claimed_amount: float
    settled_amount: Optional[float] = None
    incident_date: str
    created_at: str
    fraud_score: Optional[float] = None
    is_flagged: bool
    related_worker_id: Optional[str] = None


class ReviewRequest(BaseModel):
    action: str = Field(..., pattern="^(approve|reject)$", description="Action: approve or reject")
    notes: Optional[str] = Field(None, description="Admin review notes")


class ReviewResponse(BaseModel):
    claim_id: str
    status: str
    message: str
    reviewed_by: str
    reviewed_at: str


class SimulateRequest(BaseModel):
    store_id: str = Field(..., description="Dark Store ID to simulate trigger for")
    signal_type: str = Field(..., pattern="^(rainfall|extreme_heat|aqi|traffic|civic)$", description="Signal type to simulate")


class SimulateResponse(BaseModel):
    message: str
    store_id: str
    signal_type: str
    simulated_value: float
    threshold: float
    trigger_key_set: str


async def get_redis_client():
    """Get Redis client instance"""
    try:
        return redis.from_url(
            settings.REDIS_URL,
            max_connections=5,
            decode_responses=True
        )
    except Exception as e:
        logging.error(f"Failed to connect to Redis: {e}")
        return None


@router.get("/trigger-events", response_model=List[TriggerEventResponse])
async def get_trigger_events(
    limit: int = Query(20, ge=1, le=100, description="Number of events to return"),
    db: AsyncSession = Depends(get_db)
):
    """
    Get the last N trigger events for monitoring
    """
    try:
        query = (
            select(TriggerEvent)
            .order_by(desc(TriggerEvent.created_at))
            .limit(limit)
        )
        
        result = await db.execute(query)
        events = result.scalars().all()
        
        return [
            TriggerEventResponse(
                id=str(event.id),
                trigger_id=event.trigger_id,
                trigger_type=event.trigger_type.value,
                severity=event.severity.value,
                title=event.title,
                description=event.description,
                source_system=event.source_system,
                status=event.status.value,
                created_at=event.created_at.isoformat(),
                related_darkstore_id=event.related_darkstore_id,
                related_claim_id=event.related_claim_id
            )
            for event in events
        ]
        
    except Exception as e:
        logging.error(f"Error fetching trigger events: {e}")
        raise HTTPException(status_code=500, detail="Failed to fetch trigger events")


@router.get("/claims", response_model=List[ClaimResponse])
async def get_claims(
    status: Optional[str] = Query(None, description="Filter by claim status"),
    limit: int = Query(50, ge=1, le=200, description="Number of claims to return"),
    db: AsyncSession = Depends(get_db)
):
    """
    Get claims with optional status filter
    """
    try:
        query = select(Claim).order_by(desc(Claim.created_at)).limit(limit)
        
        if status:
            # Validate status
            valid_statuses = [s.value for s in ClaimStatus]
            if status not in valid_statuses:
                raise HTTPException(
                    status_code=400,
                    detail=f"Invalid status. Valid options: {', '.join(valid_statuses)}"
                )
            
            query = query.where(Claim.status == ClaimStatus(status))
        
        result = await db.execute(query)
        claims = result.scalars().all()
        
        return [
            ClaimResponse(
                id=str(claim.id),
                claim_number=claim.claim_number,
                claim_type=claim.claim_type,
                description=claim.description,
                status=claim.status.value,
                priority=claim.priority,
                claimed_amount=claim.claimed_amount,
                settled_amount=claim.settled_amount,
                incident_date=claim.incident_date.isoformat(),
                created_at=claim.created_at.isoformat(),
                fraud_score=claim.fraud_score,
                is_flagged=claim.is_flagged,
                related_worker_id=claim.related_worker_id
            )
            for claim in claims
        ]
        
    except HTTPException:
        raise
    except Exception as e:
        logging.error(f"Error fetching claims: {e}")
        raise HTTPException(status_code=500, detail="Failed to fetch claims")


@router.patch("/claims/{claim_id}/review", response_model=ReviewResponse)
async def review_claim(
    claim_id: str = Path(..., description="Claim ID to review"),
    review_data: ReviewRequest = Body(...),
    db: AsyncSession = Depends(get_db)
):
    """
    Approve or reject a claim manually (admin override)
    """
    try:
        # Fetch claim
        query = select(Claim).where(Claim.id == claim_id)
        result = await db.execute(query)
        claim = result.scalar_one_or_none()
        
        if not claim:
            raise HTTPException(status_code=404, detail="Claim not found")
        
        # Check if claim is in a reviewable state
        reviewable_statuses = [
            ClaimStatus.UNDER_REVIEW,
            ClaimStatus.INVESTIGATION,
            ClaimStatus.PENDING
        ]
        
        if claim.status not in reviewable_statuses:
            raise HTTPException(
                status_code=400,
                detail=f"Claim with status '{claim.status.value}' cannot be reviewed"
            )
        
        # Apply review action
        if review_data.action == "approve":
            claim.status = ClaimStatus.SETTLED
            claim.settled_amount = claim.claimed_amount
            claim.actual_settlement_date = datetime.utcnow()
            message = "Claim approved and settled"
        else:  # reject
            claim.status = ClaimStatus.REJECTED
            claim.settled_amount = 0
            message = "Claim rejected"
        
        # Add review notes
        if review_data.notes:
            claim.internal_notes = f"Admin Review: {review_data.notes}\n{claim.internal_notes or ''}"
        
        claim.updated_at = datetime.utcnow()
        
        await db.commit()
        
        logging.info(
            f"Claim {claim_id} {review_data.action} by admin. "
            f"Amount: ₹{claim.settled_amount or 0}"
        )
        
        return ReviewResponse(
            claim_id=claim_id,
            status=claim.status.value,
            message=message,
            reviewed_by="admin",
            reviewed_at=datetime.utcnow().isoformat()
        )
        
    except HTTPException:
        raise
    except Exception as e:
        await db.rollback()
        logging.error(f"Error reviewing claim {claim_id}: {e}")
        raise HTTPException(status_code=500, detail="Failed to review claim")


@router.post("/simulate", response_model=SimulateResponse)
async def simulate_trigger(
    request: SimulateRequest,
    db: AsyncSession = Depends(get_db)
):
    """
    Simulate a trigger by setting signal readings to threshold+20
    and creating a test trigger_start Redis key set to 90 minutes ago
    """
    try:
        # Validate store exists
        store_query = select(DarkStore).where(DarkStore.id == request.store_id)
        store_result = await db.execute(store_query)
        store = store_result.scalar_one_or_none()
        
        if not store:
            raise HTTPException(status_code=404, detail="Dark store not found")
        
        # Get threshold for signal type
        threshold = TRIGGER_CONFIG.get(request.signal_type)
        if not threshold:
            raise HTTPException(
                status_code=400,
                detail=f"Invalid signal type. Valid: {list(TRIGGER_CONFIG.keys())}"
            )
        
        threshold_value = threshold['threshold']
        simulated_value = threshold_value + 20
        
        # Create a simulated signal reading
        signal_type_map = {
            'rainfall': 'weather',
            'extreme_heat': 'weather',
            'aqi': 'aqi',
            'traffic': 'traffic',
            'civic': 'news'
        }
        
        signal_type = signal_type_map.get(request.signal_type, 'weather')
        
        # Build signal data based on type
        signal_data = {}
        if request.signal_type in ['rainfall', 'extreme_heat']:
            signal_data['weather_data'] = {
                request.signal_type: simulated_value
            }
        elif request.signal_type == 'aqi':
            signal_data['aqi_value'] = simulated_value
        elif request.signal_type == 'traffic':
            signal_data['traffic_data'] = {
                'congestion': simulated_value
            }
        
        # Create signal reading
        signal_reading = SignalReading(
            signal_id=f"SIM-{datetime.utcnow().strftime('%Y%m%d%H%M%S')}-{store.id[:8]}",
            signal_type=signal_type,
            source='admin_simulation',
            title=f"Simulated {request.signal_type} trigger for {store.name}",
            description=f"Admin simulation: {request.signal_type} value set to {simulated_value}",
            latitude=store.latitude,
            longitude=store.longitude,
            location_name=store.name,
            related_darkstore_id=request.store_id,
            signal_timestamp=datetime.utcnow(),
            **signal_data
        )
        
        db.add(signal_reading)
        await db.commit()
        
        # Set trigger_start Redis key to 90 minutes ago
        redis_client = await get_redis_client()
        if redis_client:
            trigger_start_key = f"trigger_start:{request.signal_type}:{request.store_id}"
            ninety_minutes_ago = datetime.utcnow() - timedelta(minutes=90)
            
            await redis_client.set(
                trigger_start_key,
                ninety_minutes_ago.isoformat(),
                ex=10800  # 3 hour expiry
            )
            
            logging.info(
                f"Set Redis key {trigger_start_key} to 90 minutes ago. "
                f"Next poll should trigger immediately."
            )
        else:
            logging.warning("Redis not available - trigger_start key not set")
        
        logging.info(
            f"Simulated {request.signal_type} trigger for store {request.store_id}. "
            f"Value: {simulated_value}, Threshold: {threshold_value}"
        )
        
        return SimulateResponse(
            message=f"Simulated {request.signal_type} trigger created successfully",
            store_id=request.store_id,
            signal_type=request.signal_type,
            simulated_value=simulated_value,
            threshold=threshold_value,
            trigger_key_set=f"trigger_start:{request.signal_type}:{request.store_id}"
        )
        
    except HTTPException:
        raise
    except Exception as e:
        await db.rollback()
        logging.error(f"Error simulating trigger: {e}")
        raise HTTPException(status_code=500, detail="Failed to simulate trigger")
