"""
Fraud Detector for KavachAI
ML-based fraud scoring for insurance claims
"""

from datetime import datetime, timedelta
from typing import Dict, Tuple
from sqlalchemy import select, func, and_
from sqlalchemy.ext.asyncio import AsyncSession

from models import Claim, Worker, Policy


class FraudDetector:
    """
    Fraud detection class that scores claims based on multiple risk factors.
    Returns a score between 0.0 and 1.0 (higher = cleaner/less fraudulent)
    """
    
    # Weights for each scoring factor
    WEIGHTS = {
        'account_age': 0.30,
        'claim_freq': 0.25,
        'batch_velocity': 0.25,
        'policy_age': 0.20
    }
    
    def __init__(self, db_session: AsyncSession):
        """
        Initialize fraud detector with database session
        """
        self.db = db_session
    
    async def score(self, claim: Claim, worker: Worker) -> Tuple[float, Dict]:
        """
        Calculate fraud score for a claim
        
        Returns:
            Tuple of (final_score, individual_scores_dict)
            final_score: float between 0.0 and 1.0 (higher = cleaner)
            individual_scores: dict with each component score
        """
        # Run all four checks
        s1 = await self._account_age_score(worker)
        s2 = await self._claim_freq_score(worker)
        s3 = await self._batch_velocity_score(claim)
        s4 = await self._policy_age_score(claim)
        
        # Calculate weighted final score
        final_score = (
            self.WEIGHTS['account_age'] * s1 +
            self.WEIGHTS['claim_freq'] * s2 +
            self.WEIGHTS['batch_velocity'] * s3 +
            self.WEIGHTS['policy_age'] * s4
        )
        
        # Compile individual scores for storage
        individual_scores = {
            'account_age_score': round(s1, 2),
            'claim_freq_score': round(s2, 2),
            'batch_velocity_score': round(s3, 2),
            'policy_age_score': round(s4, 2),
            'weights_used': self.WEIGHTS,
            'final_score': round(final_score, 4),
            'calculated_at': datetime.utcnow().isoformat()
        }
        
        return final_score, individual_scores
    
    async def _account_age_score(self, worker: Worker) -> float:
        """
        Score based on worker account age
        <7 days → 0.2
        7-30 days → 0.6
        >30 days → 1.0
        """
        account_age_days = (datetime.utcnow() - worker.created_at).days
        
        if account_age_days < 7:
            return 0.2
        elif account_age_days <= 30:
            return 0.6
        else:
            return 1.0
    
    async def _claim_freq_score(self, worker: Worker) -> float:
        """
        Score based on claim frequency in last 24 hours
        0 claims → 1.0
        1 claim → 0.8
        2 claims → 0.5
        3+ claims → 0.1
        """
        # Count claims by this worker in last 24 hours
        twenty_four_hours_ago = datetime.utcnow() - timedelta(hours=24)
        
        query = select(func.count(Claim.id)).where(
            and_(
                Claim.id == worker.id,  # Assuming claim has worker relation
                Claim.created_at >= twenty_four_hours_ago
            )
        )
        
        # Actually, we need to query by worker_id if claim has worker_id field
        # Let me check the claim model structure - claim has related_worker_id
        query = select(func.count(Claim.id)).where(
            and_(
                Claim.related_worker_id == str(worker.id),
                Claim.created_at >= twenty_four_hours_ago
            )
        )
        
        result = await self.db.execute(query)
        claim_count = result.scalar() or 0
        
        if claim_count == 0:
            return 1.0
        elif claim_count == 1:
            return 0.8
        elif claim_count == 2:
            return 0.5
        else:  # 3+
            return 0.1
    
    async def _batch_velocity_score(self, claim: Claim) -> float:
        """
        Score based on batch velocity (claims with same dark_store_id and trigger_type in last 90 seconds)
        <5 claims → 1.0
        5-12 claims → 0.6
        >12 claims → 0.1
        """
        ninety_seconds_ago = datetime.utcnow() - timedelta(seconds=90)
        
        # Get claim data for dark_store_id and trigger_type
        claim_data = claim.claim_data or {}
        dark_store_id = claim_data.get('store_id')
        trigger_type = claim_data.get('trigger_type')
        
        if not dark_store_id or not trigger_type:
            # If no data, assume safe
            return 1.0
        
        # Query claims with same dark_store_id and trigger_type in last 90 seconds
        query = select(func.count(Claim.id)).where(
            and_(
                Claim.claim_data['store_id'].astext == dark_store_id,
                Claim.claim_data['trigger_type'].astext == trigger_type,
                Claim.created_at >= ninety_seconds_ago
            )
        )
        
        result = await self.db.execute(query)
        batch_count = result.scalar() or 0
        
        if batch_count < 5:
            return 1.0
        elif batch_count <= 12:
            return 0.6
        else:
            return 0.1
    
    async def _policy_age_score(self, claim: Claim) -> float:
        """
        Score based on policy age
        <1 day → 0.3
        1-7 days → 0.7
        >7 days → 1.0
        
        Need to query policy based on claim.policy_id
        """
        # Query policy from database
        query = select(Policy).where(Policy.id == claim.policy_id)
        result = await self.db.execute(query)
        policy = result.scalar_one_or_none()
        
        if not policy:
            # If no policy found, return middle score
            return 0.7
        
        policy_age_days = (datetime.utcnow() - policy.start_date).days
        
        if policy_age_days < 1:
            return 0.3
        elif policy_age_days <= 7:
            return 0.7
        else:
            return 1.0


async def detect_fraud(claim: Claim, worker: Worker, db_session: AsyncSession) -> Tuple[float, Dict]:
    """
    Convenience function to run fraud detection
    
    Args:
        claim: Claim object to evaluate
        worker: Worker who submitted the claim
        db_session: Database session for queries
        
    Returns:
        Tuple of (fraud_score, detailed_scores)
    """
    detector = FraudDetector(db_session)
    return await detector.score(claim, worker)
