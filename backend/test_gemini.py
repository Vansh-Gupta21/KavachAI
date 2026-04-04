"""
Test script for Gemini Service
"""

import asyncio
import sys
from datetime import datetime, timedelta

# Add backend to path
sys.path.insert(0, 'c:\\Users\\Vansh\\OneDrive\\Documents\\Web Dev 2.0\\KavachAI\\backend')

from services.gemini_service import generate_payout_explanation, generate_fraud_summary
from models import Claim, Worker


def create_mock_worker(city: str = "delhi") -> Worker:
    """Create a mock worker for testing"""
    return Worker(
        name="Test Worker",
        email="test@example.com",
        phone="+919999999999",
        employee_id="EMP001",
        role="delivery",
        profile_data={
            'city': city,
            'hourly_rate': 200
        },
        created_at=datetime.utcnow() - timedelta(days=45)  # 45 days ago
    )


def create_mock_claim(trigger_type: str = "rainfall", amount: float = 500) -> Claim:
    """Create a mock claim for testing"""
    return Claim(
        claim_number=f"CLM-{datetime.utcnow().strftime('%Y%m%d%H%M%S')}",
        policy_id="test-policy-id",
        claim_type=trigger_type,
        description=f"Test claim for {trigger_type}",
        incident_date=datetime.utcnow(),
        claimed_amount=amount,
        settled_amount=amount,
        claim_data={
            'trigger_type': trigger_type,
            'store_id': 'test-store-001'
        },
        fraud_indicators={
            'account_age_score': 1.0,
            'claim_freq_score': 1.0,
            'batch_velocity_score': 1.0,
            'policy_age_score': 1.0,
            'final_score': 0.95
        }
    )


async def test_payout_explanation():
    """Test generate_payout_explanation function"""
    print("\n" + "="*60)
    print("Testing generate_payout_explanation()")
    print("="*60)
    
    # Test for different cities/languages
    test_cities = ['delhi', 'bangalore', 'chennai', 'mumbai', 'hyderabad']
    
    for city in test_cities:
        worker = create_mock_worker(city=city)
        claim = create_mock_claim(trigger_type="rainfall", amount=750)
        
        print(f"\n--- Testing for {city.capitalize()} ---")
        
        try:
            result = await generate_payout_explanation(claim, worker)
            print(f"Language: {city}")
            print(f"Generated message:\n{result}")
            print("✓ Success")
        except Exception as e:
            print(f"✗ Error: {e}")


async def test_fraud_summary():
    """Test generate_fraud_summary function"""
    print("\n" + "="*60)
    print("Testing generate_fraud_summary()")
    print("="*60)
    
    # Test with different fraud scores
    test_scores = [
        {'account_age_score': 0.2, 'claim_freq_score': 0.1, 'batch_velocity_score': 0.1, 'policy_age_score': 0.3, 'final_score': 0.15},
        {'account_age_score': 0.6, 'claim_freq_score': 0.5, 'batch_velocity_score': 0.6, 'policy_age_score': 0.7, 'final_score': 0.60},
        {'account_age_score': 1.0, 'claim_freq_score': 0.8, 'batch_velocity_score': 1.0, 'policy_age_score': 1.0, 'final_score': 0.95},
    ]
    
    for i, signals in enumerate(test_scores, 1):
        claim = create_mock_claim(trigger_type="rainfall", amount=500)
        claim.fraud_indicators = signals
        
        print(f"\n--- Test {i}: Score = {signals['final_score']} ---")
        
        try:
            result = await generate_fraud_summary(claim)
            print(f"Fraud Signals: {signals}")
            print(f"Generated summary:\n{result}")
            print("✓ Success")
        except Exception as e:
            print(f"✗ Error: {e}")


async def main():
    """Run all tests"""
    print("="*60)
    print("GEMINI SERVICE TEST SUITE")
    print("="*60)
    
    await test_payout_explanation()
    await test_fraud_summary()
    
    print("\n" + "="*60)
    print("TEST SUITE COMPLETED")
    print("="*60)


if __name__ == "__main__":
    asyncio.run(main())
