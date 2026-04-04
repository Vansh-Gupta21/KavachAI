"""
Payout Service for KavachAI
Handles claim processing, fraud detection, and payouts
"""

from datetime import datetime, timedelta
from sqlalchemy import select, and_, text
from sqlalchemy.ext.asyncio import AsyncSession
import logging
import uuid

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.date import DateTrigger

from config import settings
from models import Claim, Worker, Policy
from models.claim import ClaimStatus
from ml import FraudDetector

# Scheduler for soft_hold rechecks
_scheduler: AsyncIOScheduler = None


def get_scheduler() -> AsyncIOScheduler:
    """Get or create scheduler for soft_hold rechecks"""
    global _scheduler
    if _scheduler is None:
        _scheduler = AsyncIOScheduler()
        _scheduler.start()
    return _scheduler


async def process_payout(claim: Claim, worker: Worker, policy: Policy, db_session: AsyncSession):
    """
    Process payout for a claim with fraud detection and tier-based handling.
    
    STEPS:
    1. Dedup check - prevent duplicate payouts
    2. Fraud score - run ML fraud detection
    3. Tier decision - auto_approved / soft_hold / manual_review
    4. Payout processing (simulated - no actual Razorpay)
    5. Update database status
    6. Generate Gemini message
    7. Broadcast to worker via Supabase Realtime
    """
    
    try:
        # STEP 1 — Dedup check
        dedup_query = text("""
            SELECT id FROM claims 
            WHERE related_worker_id = :worker_id 
            AND claim_data->>'trigger_type' = :trigger_type
            AND status = 'paid' 
            AND created_at > NOW() - INTERVAL '4 hours'
            LIMIT 1
        """)
        
        result = await db_session.execute(dedup_query, {
            'worker_id': str(worker.id),
            'trigger_type': claim.claim_data.get('trigger_type', 'unknown')
        })
        
        if result.scalar():
            logging.info(f"Duplicate payout blocked for claim {claim.id}")
            claim.status = ClaimStatus.REJECTED  # Using REJECTED as duplicate_blocked
            claim.internal_notes = "Duplicate blocked: similar claim paid in last 4 hours"
            await db_session.commit()
            return
        
        # STEP 2 — Fraud score
        detector = FraudDetector(db_session)
        score, score_details = await detector.score(claim, worker)
        
        # Store fraud signals in claim
        claim.fraud_indicators = score_details
        claim.fraud_score = score
        
        logging.info(f"Fraud score for claim {claim.id}: {score:.4f}")
        
        # STEP 3 — Tier decision
        if score >= 0.85:
            # auto_approved → proceed to payout
            await _process_auto_approved(claim, worker, policy, db_session)
            
        elif score >= 0.50:
            # soft_hold → schedule recheck in 2 hours
            claim.status = ClaimStatus.UNDER_REVIEW  # Using UNDER_REVIEW as soft_hold
            claim.internal_notes = f"Soft hold: fraud score {score:.2f}, scheduled for recheck"
            await db_session.commit()
            
            # Schedule recheck
            scheduler = get_scheduler()
            run_date = datetime.utcnow() + timedelta(hours=2)
            scheduler.add_job(
                _recheck_soft_hold_claim,
                trigger=DateTrigger(run_date=run_date),
                args=[claim.id, worker.id, policy.id],
                id=f"recheck_claim_{claim.id}",
                replace_existing=True
            )
            logging.info(f"Scheduled recheck for claim {claim.id} at {run_date}")
            return
            
        else:
            # manual_review → generate fraud summary and return
            claim.status = ClaimStatus.INVESTIGATION  # Using INVESTIGATION as manual_review
            claim.is_flagged = True
            
            # Generate fraud summary with Gemini (placeholder)
            try:
                fraud_summary = await _generate_fraud_summary(claim, score_details)
                claim.claimant_notes = fraud_summary
            except Exception as e:
                logging.error(f"Failed to generate fraud summary: {e}")
                claim.claimant_notes = f"Fraud score: {score:.2f}. Manual review required."
            
            await db_session.commit()
            logging.info(f"Claim {claim.id} flagged for manual review (score: {score:.2f})")
            return
            
    except Exception as e:
        logging.error(f"Error in process_payout for claim {claim.id}: {e}")
        claim.status = ClaimStatus.PENDING
        claim.internal_notes = f"Processing error: {str(e)}"
        await db_session.commit()
        raise


async def _process_auto_approved(claim: Claim, worker: Worker, policy: Policy, db_session: AsyncSession):
    """Process auto-approved claim with simulated payout"""
    
    try:
        # STEP 4 — Simulated Razorpay payout (no actual API call)
        payout_amount = claim.claimed_amount or 0
        
        # Simulate payout success
        simulated_payout_id = f"SIMULATED_{uuid.uuid4().hex[:12]}"
        
        logging.info(
            f"PAYOUT SIMULATED for claim {claim.id}: "
            f"Amount: ₹{payout_amount}, "
            f"Worker: {worker.id}, "
            f"Simulated Payout ID: {simulated_payout_id}"
        )
        
        # STEP 5 — Update DB
        claim.status = ClaimStatus.SETTLED  # Using SETTLED as 'paid'
        claim.settled_amount = payout_amount
        claim.actual_settlement_date = datetime.utcnow()
        claim.additional_data = {
            **(claim.additional_data or {}),
            'simulated_payout_id': simulated_payout_id,
            'payout_mode': 'UPI',
            'payout_status': 'simulated_success',
            'processed_at': datetime.utcnow().isoformat()
        }
        
        await db_session.commit()
        
        # STEP 6 — Generate Gemini message (placeholder)
        try:
            gemini_message = await _generate_payout_explanation(claim, worker)
            claim.claimant_notes = gemini_message
            await db_session.commit()
        except Exception as e:
            logging.error(f"Failed to generate payout explanation: {e}")
        
        # STEP 7 — Supabase Realtime broadcast (placeholder)
        try:
            await _broadcast_payout_approved(worker.id, payout_amount, claim)
        except Exception as e:
            logging.error(f"Failed to broadcast payout: {e}")
        
        logging.info(f"Auto-approved claim {claim.id} processed successfully")
        
    except Exception as e:
        logging.error(f"Error in _process_auto_approved for claim {claim.id}: {e}")
        claim.status = ClaimStatus.PENDING
        claim.internal_notes = f"Payout processing error: {str(e)}"
        await db_session.commit()
        raise


async def _recheck_soft_hold_claim(claim_id: str, worker_id: str, policy_id: str):
    """Recheck a soft_hold claim after 2 hours"""
    logging.info(f"Rechecking soft_hold claim {claim_id}")
    
    async with AsyncSessionLocal() as db_session:
        try:
            # Fetch claim
            result = await db_session.execute(
                select(Claim).where(Claim.id == claim_id)
            )
            claim = result.scalar_one_or_none()
            
            if not claim or claim.status != ClaimStatus.UNDER_REVIEW:
                logging.info(f"Claim {claim_id} no longer in soft_hold, skipping recheck")
                return
            
            # Fetch worker and policy
            worker_result = await db_session.execute(
                select(Worker).where(Worker.id == worker_id)
            )
            worker = worker_result.scalar_one_or_none()
            
            policy_result = await db_session.execute(
                select(Policy).where(Policy.id == policy_id)
            )
            policy = policy_result.scalar_one_or_none()
            
            if not worker or not policy:
                logging.error(f"Missing worker or policy for claim {claim_id}")
                return
            
            # Re-run fraud detection
            detector = FraudDetector(db_session)
            new_score, new_details = await detector.score(claim, worker)
            
            # Update fraud indicators
            claim.fraud_indicators = {
                **claim.fraud_indicators,
                'recheck_score': new_score,
                'recheck_details': new_details,
                'rechecked_at': datetime.utcnow().isoformat()
            }
            
            if new_score >= 0.85:
                # Now auto-approved
                logging.info(f"Claim {claim_id} promoted to auto_approved after recheck")
                await _process_auto_approved(claim, worker, policy, db_session)
            elif new_score >= 0.50:
                # Still soft_hold, schedule another recheck
                claim.internal_notes = f"Still soft_hold after recheck (score: {new_score:.2f})"
                await db_session.commit()
                
                scheduler = get_scheduler()
                run_date = datetime.utcnow() + timedelta(hours=2)
                scheduler.add_job(
                    _recheck_soft_hold_claim,
                    trigger=DateTrigger(run_date=run_date),
                    args=[claim_id, worker_id, policy_id],
                    id=f"recheck_claim_{claim_id}",
                    replace_existing=True
                )
            else:
                # Dropped to manual_review
                logging.info(f"Claim {claim_id} demoted to manual_review after recheck")
                claim.status = ClaimStatus.INVESTIGATION
                claim.is_flagged = True
                claim.internal_notes = f"Demoted to manual review after recheck (score: {new_score:.2f})"
                await db_session.commit()
                
        except Exception as e:
            logging.error(f"Error rechecking claim {claim_id}: {e}")


async def _generate_fraud_summary(claim: Claim, score_details: dict) -> str:
    """Generate fraud summary using Gemini (placeholder)"""
    # Placeholder - would call gemini_service.generate_fraud_summary()
    score = score_details.get('final_score', 0)
    
    summary = f"""Fraud Analysis Summary (Score: {score:.2f}):
- Account Age Score: {score_details.get('account_age_score', 'N/A')}
- Claim Frequency Score: {score_details.get('claim_freq_score', 'N/A')}
- Batch Velocity Score: {score_details.get('batch_velocity_score', 'N/A')}
- Policy Age Score: {score_details.get('policy_age_score', 'N/A')}

Low score indicates elevated fraud risk. Manual review required before payout approval."""
    
    return summary


async def _generate_payout_explanation(claim: Claim, worker: Worker) -> str:
    """Generate payout explanation using Gemini (placeholder)"""
    # Placeholder - would call gemini_service.generate_payout_explanation()
    amount = claim.settled_amount or claim.claimed_amount or 0
    trigger_type = claim.claim_data.get('trigger_type', 'unknown') if claim.claim_data else 'unknown'
    
    explanation = f"""Payout Approved!

Amount: ₹{amount:.2f}
Trigger: {trigger_type}
Worker: {worker.name}
Payout ID: {claim.additional_data.get('simulated_payout_id', 'N/A') if claim.additional_data else 'N/A'}
Processed at: {datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S')} UTC

Your income protection claim has been approved and processed. The amount will be credited to your registered UPI ID shortly."""
    
    return explanation


async def _broadcast_payout_approved(worker_id: str, amount: float, claim: Claim):
    """Broadcast payout approval via Supabase Realtime (placeholder)"""
    # Placeholder - would use supabase realtime API
    trigger_type = claim.claim_data.get('trigger_type', 'unknown') if claim.claim_data else 'unknown'
    
    message = f"Payout of ₹{amount:.2f} for {trigger_type} approved"
    
    logging.info(
        f"[Supabase Realtime Broadcast] Channel: worker-{worker_id}, "
        f"Event: payout_approved, "
        f"Data: {{amount: {amount}, trigger: '{trigger_type}', message: '{message}'}}"
    )
    
    # Actual implementation would be:
    # supabase_client.channel(f'worker-{worker_id}').send(
    #     type='broadcast',
    #     event='payout_approved',
    #     payload={'amount': amount, 'trigger': trigger_type, 'message': message}
    # )
