"""
Signal Poller Worker for KavachAI
Parametric trigger engine using APScheduler
"""

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.interval import IntervalTrigger
from datetime import datetime, timedelta
import httpx
import logging
import redis.asyncio as redis
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from config import settings
from database import AsyncSessionLocal
from models import DarkStore, SignalReading, TriggerEvent, Policy, Worker, Claim
from models.signal_reading import SignalType, SignalSeverity
from models.trigger_event import TriggerType, TriggerSeverity, TriggerStatus
from models.claim import ClaimStatus

# Import our new services
from services.signal_integrations import signal_manager
from services.trigger_engine import trigger_engine

# Scheduler instance
scheduler: AsyncIOScheduler = None

# Redis client
redis_client = None

# TRIGGER CONFIG
TRIGGER_CONFIG = {
    'rainfall':     {'threshold': 40,  'duration_min': 60,  'unit': 'mm_per_hr'},
    'extreme_heat': {'threshold': 45,  'duration_min': 120, 'unit': 'celsius'},
    'aqi':          {'threshold': 350, 'duration_min': 90,  'unit': 'aqi_index'},
    'traffic':      {'threshold': 80,  'duration_min': 45,  'unit': 'congestion_pct'},
    'civic':        {'threshold': 60,  'duration_min': 30,  'unit': 'score_0_to_100'},
    'platform':     {'threshold': 0,   'duration_min': 30,  'unit': 'orders_per_30min'},
}

DURATION_DEFAULTS = {
    'rainfall': 2.5,
    'extreme_heat': 4.0,
    'aqi': 6.0,
    'traffic': 1.5,
    'civic': 5.0,
    'platform': 1.0
}


async def init_redis():
    """Initialize Redis client"""
    global redis_client
    if redis_client is None:
        redis_client = redis.from_url(
            settings.REDIS_URL,
            max_connections=5,
            decode_responses=True
        )
    return redis_client


async def get_db_session() -> AsyncSession:
    """Get database session"""
    async with AsyncSessionLocal() as session:
        return session


def estimate_payout(signal_type: str, elapsed_min: float, hourly_rate: float, coverage_cap: float) -> float:
    """Calculate estimated payout based on duration and rate"""
    estimated_hours = min(elapsed_min / 60, DURATION_DEFAULTS[signal_type])
    payout = round(estimated_hours * hourly_rate, 2)
    return min(payout, coverage_cap)


async def check_duration_trigger(store_id: str, signal_type: str, value: float):
    """Check if trigger duration threshold is met and fire payout"""
    config = TRIGGER_CONFIG[signal_type]
    start_key = f'trigger_start:{signal_type}:{store_id}'
    fired_key = f'trigger_fired:{signal_type}:{store_id}'
    
    r = await init_redis()
    
    if value > config['threshold']:
        start_time_str = await r.get(start_key)
        if start_time_str is None:
            # First time crossing threshold — record start
            await r.set(start_key, datetime.utcnow().isoformat(), ex=10800)
            return  # not long enough yet
        
        elapsed_min = (datetime.utcnow() - datetime.fromisoformat(start_time_str)).total_seconds() / 60
        
        if elapsed_min >= config['duration_min']:
            already_fired = await r.get(fired_key)
            if already_fired is None:
                await r.set(fired_key, '1', ex=10800)
                await fire_payout_for_node(store_id, signal_type, value, elapsed_min)
    else:
        # Condition cleared — reset timer
        await r.delete(start_key)
        await r.delete(fired_key)


async def fire_payout_for_node(store_id: str, signal_type: str, trigger_value: float, elapsed_min: float):
    """Process payout for affected workers"""
    async with AsyncSessionLocal() as session:
        try:
            # 1. Dedup check - query trigger_events
            from sqlalchemy import text
            dedup_query = text("""
                SELECT id FROM trigger_events 
                WHERE dark_store_id = :store_id 
                AND trigger_type = :signal_type 
                AND created_at > NOW() - INTERVAL '4 hours'
                LIMIT 1
            """)
            result = await session.execute(dedup_query, {
                'store_id': store_id,
                'signal_type': signal_type
            })
            if result.scalar():
                logging.info(f"Payout already fired for {store_id}/{signal_type} in last 4 hours")
                return
            
            # 2. Query active policy holders
            query = select(Policy, Worker).join(
                Worker, Policy.worker_id == Worker.id
            ).where(
                Policy.dark_store_id == store_id,
                Policy.status == 'active',
                Policy.is_active == True,
                Worker.is_active == True
            )
            
            result = await session.execute(query)
            policies_workers = result.all()
            
            for policy, worker in policies_workers:
                # 3. Calculate payout
                hourly_rate = worker.hourly_rate or 150.0
                coverage_cap = policy.coverage_cap
                
                payout_amount = estimate_payout(
                    signal_type, elapsed_min, hourly_rate, coverage_cap
                )
                
                # 4. Create claim
                claim = Claim(
                    claim_number=Claim.generate_claim_number(),
                    policy_id=policy.id,
                    worker_id=worker.id,
                    dark_store_id=store_id,
                    claim_type=signal_type,
                    description=f"Auto-generated claim for {signal_type} trigger at store {store_id}",
                    incident_date=datetime.utcnow(),
                    claimed_amount=payout_amount,
                    status=ClaimStatus.PENDING,
                    priority='high' if signal_type in ['rainfall', 'extreme_heat'] else 'normal',
                    incident_location=f"DarkStore {store_id}",
                    claim_data={
                        'trigger_type': signal_type,
                        'trigger_value': trigger_value,
                        'elapsed_minutes': elapsed_min,
                        'store_id': store_id
                    }
                )
                session.add(claim)
                await session.flush()
                
                # 5. Process payout (call payout_service)
                try:
                    from services.payout_service import process_payout
                    await process_payout(claim, worker, policy, session)
                except ImportError:
                    logging.warning("payout_service not available, skipping payout processing")
                
                # 6. Insert trigger event
                trigger_event = TriggerEvent(
                    trigger_id=TriggerEvent.generate_trigger_id(signal_type, store_id, datetime.utcnow()),
                    trigger_type=TriggerType(signal_type) if signal_type in [t.value for t in TriggerType] else TriggerType.CLAIM_SUBMITTED,
                    severity=TriggerSeverity.HIGH if signal_type in ['rainfall', 'extreme_heat'] else TriggerSeverity.WARNING,
                    title=f"{signal_type.upper()} Trigger Fired",
                    description=f"Trigger fired for {signal_type} with value {trigger_value} lasting {elapsed_min:.1f} minutes",
                    source_system='signal_poller',
                    related_darkstore_id=store_id,
                    related_claim_id=claim.id,
                    trigger_conditions=TRIGGER_CONFIG[signal_type],
                    trigger_data={
                        'value': trigger_value,
                        'elapsed_min': elapsed_min,
                        'payout_amount': payout_amount
                    }
                )
                session.add(trigger_event)
            
            await session.commit()
            logging.info(f"Payout processed for {len(policies_workers)} workers at store {store_id}")
            
        except Exception as e:
            await session.rollback()
            logging.error(f"Error in fire_payout_for_node: {e}")
            raise


async def poll_all_signals():
    """Main polling job using the new signal integration manager"""
    async with AsyncSessionLocal() as session:
        try:
            # Fetch all active dark stores
            result = await session.execute(select(DarkStore).where(DarkStore.is_active == True))
            stores = result.scalars().all()
            
            logging.info(f"Polling signals for {len(stores)} dark stores")
            
            for store in stores:
                try:
                    # Collect all signals for this dark store
                    signals = await signal_manager.collect_all_signals(store)
                    
                    # Store signals in database
                    for signal in signals:
                        session.add(signal)
                    
                    # Evaluate each signal against trigger engine
                    for signal in signals:
                        trigger_events = await trigger_engine.evaluate_signal(signal, session)
                        
                        # Log any new triggers
                        for trigger in trigger_events:
                            logging.info(f"New trigger fired: {trigger.trigger_id} for store {store.id}")
                    
                    await session.commit()
                    
                except Exception as e:
                    logging.error(f"Error processing signals for store {store.id}: {e}")
                    await session.rollback()
                    continue
            
            # Cleanup expired triggers
            await trigger_engine.cleanup_expired_triggers(session)
            
            logging.info("Signal polling completed successfully")
            
        except Exception as e:
            logging.error(f"Error in poll_all_signals: {e}")
            await session.rollback()


async def poll_weather():
    """Legacy weather polling - replaced by poll_all_signals but kept for compatibility"""
    await poll_all_signals()


async def poll_aqi():
    """Legacy AQI polling - replaced by poll_all_signals but kept for compatibility"""
    await poll_all_signals()


async def poll_traffic():
    """Legacy traffic polling - replaced by poll_all_signals but kept for compatibility"""
    await poll_all_signals()


async def poll_civic():
    """Legacy civic polling - replaced by poll_all_signals but kept for compatibility"""
    await poll_all_signals()


async def cleanup_old_signals():
    """Cleanup job to remove old signal readings"""
    async with AsyncSessionLocal() as session:
        try:
            # Delete signals older than 24 hours
            from sqlalchemy import text
            cleanup_query = text("""
                DELETE FROM signal_readings 
                WHERE created_at < NOW() - INTERVAL '24 hours'
            """)
            
            result = await session.execute(cleanup_query)
            deleted_count = result.rowcount
            
            await session.commit()
            logging.info(f"Cleaned up {deleted_count} old signal readings")
            
        except Exception as e:
            logging.error(f"Error in cleanup_old_signals: {e}")
            await session.rollback()


async def update_ml_models():
    """Weekly job to update ML models with new data"""
    async with AsyncSessionLocal() as session:
        try:
            # This would retrain the ML models with recent data
            # For now, just log that the job ran
            logging.info("Weekly ML model update job completed")
            
        except Exception as e:
            logging.error(f"Error in update_ml_models: {e}")


def start_polling_scheduler():
    """Create and start the APScheduler"""
    global scheduler
    
    scheduler = AsyncIOScheduler()
    
    # Main job: poll_all_signals - every 5 minutes
    scheduler.add_job(
        poll_all_signals,
        trigger=IntervalTrigger(minutes=5),
        id='poll_all_signals',
        name='Poll All Signal Data',
        replace_existing=True
    )
    
    # Legacy jobs for compatibility (but they all call poll_all_signals)
    scheduler.add_job(
        poll_weather,
        trigger=IntervalTrigger(minutes=5),
        id='poll_weather',
        name='Poll Weather Data',
        replace_existing=True
    )
    
    scheduler.add_job(
        poll_aqi,
        trigger=IntervalTrigger(minutes=15),
        id='poll_aqi',
        name='Poll AQI Data',
        replace_existing=True
    )
    
    scheduler.add_job(
        poll_traffic,
        trigger=IntervalTrigger(minutes=30),
        id='poll_traffic',
        name='Poll Traffic Data',
        replace_existing=True
    )
    
    scheduler.add_job(
        poll_civic,
        trigger=IntervalTrigger(minutes=30),
        id='poll_civic',
        name='Poll Civic News',
        replace_existing=True
    )
    
    # Cleanup job - every 6 hours
    scheduler.add_job(
        cleanup_old_signals,
        trigger=IntervalTrigger(hours=6),
        id='cleanup_signals',
        name='Cleanup Old Signals',
        replace_existing=True
    )
    
    # ML model update - every Monday at 2 AM
    scheduler.add_job(
        update_ml_models,
        trigger='cron',
        day_of_week='mon',
        hour=2,
        minute=0,
        id='update_ml_models',
        name='Update ML Models',
        replace_existing=True
    )
    
    scheduler.start()
    logging.info("Signal polling scheduler started with jobs:")
    logging.info("  - poll_all_signals: every 5 minutes")
    logging.info("  - cleanup_signals: every 6 hours")
    logging.info("  - update_ml_models: every Monday 2 AM")
    return scheduler


def stop_scheduler():
    """Stop the scheduler"""
    global scheduler
    if scheduler:
        scheduler.shutdown(wait=False)
        logging.info("Signal polling scheduler stopped")
