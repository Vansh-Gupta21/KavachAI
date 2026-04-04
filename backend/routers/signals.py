"""
Signals Router for KavachAI
Handles signal data retrieval with Redis caching
"""

from fastapi import APIRouter, Depends, HTTPException, Path
from pydantic import BaseModel, Field
from sqlalchemy import select, func, desc
from sqlalchemy.ext.asyncio import AsyncSession
from typing import Optional, Dict, Any
import json
import logging
import redis.asyncio as redis

from database import get_db
from config import settings
from models import SignalReading
from models.signal_reading import SignalType

router = APIRouter(prefix="/signals", tags=["signals"])


# Response Models
class SignalReadingResponse(BaseModel):
    signal_id: str
    signal_type: str
    source: str
    title: str
    description: str
    severity: str
    signal_timestamp: str
    location_name: Optional[str] = None
    aqi_value: Optional[int] = None
    weather_data: Optional[Dict[str, Any]] = None
    traffic_data: Optional[Dict[str, Any]] = None


class StoreSignalsResponse(BaseModel):
    store_id: str
    signals: Dict[str, SignalReadingResponse]
    cached: bool
    last_updated: str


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


async def get_cached_signals(store_id: str) -> Optional[Dict]:
    """Get cached signals from Redis"""
    try:
        redis_client = await get_redis_client()
        if not redis_client:
            return None
        
        cache_key = f"signals:{store_id}"
        cached_data = await redis_client.get(cache_key)
        
        if cached_data:
            logging.info(f"Cache hit for signals:{store_id}")
            return json.loads(cached_data)
        
        return None
        
    except Exception as e:
        logging.error(f"Error getting cached signals for {store_id}: {e}")
        return None


async def cache_signals(store_id: str, signals_data: Dict, ttl: int = 240):
    """Cache signals in Redis with TTL"""
    try:
        redis_client = await get_redis_client()
        if not redis_client:
            return
        
        cache_key = f"signals:{store_id}"
        await redis_client.setex(
            cache_key,
            ttl,
            json.dumps(signals_data, default=str)
        )
        
        logging.info(f"Cached signals for {store_id} with TTL {ttl}s")
        
    except Exception as e:
        logging.error(f"Error caching signals for {store_id}: {e}")


async def fetch_latest_signals_from_db(store_id: str, db: AsyncSession) -> Dict[str, Any]:
    """
    Fetch the most recent reading for each signal type for a specific store
    """
    signals = {}
    
    # Get all signal types
    signal_types = [signal_type.value for signal_type in SignalType]
    
    for signal_type in signal_types:
        try:
            # Query the most recent reading for this signal type and store
            query = (
                select(SignalReading)
                .where(
                    SignalReading.related_darkstore_id == store_id,
                    SignalReading.signal_type == signal_type
                )
                .order_by(desc(SignalReading.signal_timestamp))
                .limit(1)
            )
            
            result = await db.execute(query)
            signal_reading = result.scalar_one_or_none()
            
            if signal_reading:
                # Convert to response model
                signal_response = SignalReadingResponse(
                    signal_id=str(signal_reading.id),
                    signal_type=signal_reading.signal_type.value,
                    source=signal_reading.source,
                    title=signal_reading.title,
                    description=signal_reading.description,
                    severity=signal_reading.severity.value,
                    signal_timestamp=signal_reading.signal_timestamp.isoformat(),
                    location_name=signal_reading.location_name,
                    aqi_value=signal_reading.aqi_value,
                    weather_data=signal_reading.weather_data,
                    traffic_data=signal_reading.traffic_data
                )
                
                signals[signal_type] = signal_response.dict()
                
        except Exception as e:
            logging.error(f"Error fetching {signal_type} for store {store_id}: {e}")
            continue
    
    return signals


@router.get("/{store_id}", response_model=StoreSignalsResponse)
async def get_store_signals(
    store_id: str = Path(..., description="Dark Store ID"),
    db: AsyncSession = Depends(get_db)
):
    """
    Get the most recent reading for each signal type for a specific store.
    Results are cached in Redis for 240 seconds.
    """
    try:
        # Try to get from cache first
        cached_signals = await get_cached_signals(store_id)
        
        if cached_signals:
            return StoreSignalsResponse(
                store_id=store_id,
                signals=cached_signals['signals'],
                cached=True,
                last_updated=cached_signals['last_updated']
            )
        
        # Cache miss - fetch from database
        signals_data = await fetch_latest_signals_from_db(store_id, db)
        
        # Prepare response data
        response_data = {
            'signals': signals_data,
            'cached': False,
            'last_updated': str(func.now())
        }
        
        # Cache the result
        await cache_signals(store_id, {
            'signals': signals_data,
            'last_updated': str(func.now())
        })
        
        return StoreSignalsResponse(
            store_id=store_id,
            signals=signals_data,
            cached=False,
            last_updated=str(func.now())
        )
        
    except Exception as e:
        logging.error(f"Error getting signals for store {store_id}: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to retrieve signals: {str(e)}"
        )


@router.get("/{store_id}/{signal_type}", response_model=SignalReadingResponse)
async def get_store_signal_type(
    store_id: str = Path(..., description="Dark Store ID"),
    signal_type: str = Path(..., description="Signal type (weather, aqi, traffic, news, etc.)"),
    db: AsyncSession = Depends(get_db)
):
    """
    Get the most recent reading for a specific signal type for a store.
    """
    try:
        # Validate signal type
        valid_types = [st.value for st in SignalType]
        if signal_type not in valid_types:
            raise HTTPException(
                status_code=400,
                detail=f"Invalid signal type. Valid types: {', '.join(valid_types)}"
            )
        
        # Query the most recent reading
        query = (
            select(SignalReading)
            .where(
                SignalReading.related_darkstore_id == store_id,
                SignalReading.signal_type == signal_type
            )
            .order_by(desc(SignalReading.signal_timestamp))
            .limit(1)
        )
        
        result = await db.execute(query)
        signal_reading = result.scalar_one_or_none()
        
        if not signal_reading:
            raise HTTPException(
                status_code=404,
                detail=f"No {signal_type} signals found for store {store_id}"
            )
        
        return SignalReadingResponse(
            signal_id=str(signal_reading.id),
            signal_type=signal_reading.signal_type.value,
            source=signal_reading.source,
            title=signal_reading.title,
            description=signal_reading.description,
            severity=signal_reading.severity.value,
            signal_timestamp=signal_reading.signal_timestamp.isoformat(),
            location_name=signal_reading.location_name,
            aqi_value=signal_reading.aqi_value,
            weather_data=signal_reading.weather_data,
            traffic_data=signal_reading.traffic_data
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logging.error(f"Error getting {signal_type} signal for store {store_id}: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to retrieve signal: {str(e)}"
        )
