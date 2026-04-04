"""
Policies Router for KavachAI
Handles policy quoting, purchasing, and management
"""

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from datetime import datetime, timedelta
from typing import Optional, List
import logging

from database import get_db
from models import Policy, Worker, DarkStore
from ml.pricing_model import pricing_model
from config import settings
import razorpay

router = APIRouter(prefix="/policies", tags=["policies"])


# Request/Response Models
class QuoteRequest(BaseModel):
    dark_store_id: str = Field(..., description="ID of the dark store")
    weekly_earnings: float = Field(..., gt=0, description="Worker's weekly earnings in INR")


class QuoteResponse(BaseModel):
    dark_store_id: str
    dark_store_name: str
    city: str
    platform: str
    risk_score: float
    risk_tier: str
    weekly_premium: float
    coverage_cap: float
    pricing_factors: dict
    quote_valid_until: datetime
    covered_triggers: List[str]


class PurchaseRequest(BaseModel):
    dark_store_id: str = Field(..., description="ID of the dark store")
    weekly_earnings: float = Field(..., gt=0, description="Worker's weekly earnings in INR")
    worker_id: str = Field(..., description="Worker ID purchasing the policy")


class PurchaseResponse(BaseModel):
    policy_id: str
    policy_number: str
    status: str
    message: str
    weekly_premium: float
    coverage_cap: float
    risk_tier: str
    start_date: datetime
    end_date: datetime
    razorpay_order_id: Optional[str] = None


class PolicyResponse(BaseModel):
    id: str
    policy_number: str
    weekly_premium: float
    coverage_cap: float
    risk_tier: str
    risk_score: float
    start_date: datetime
    end_date: datetime
    status: str
    payment_status: str
    remaining_coverage: float
    total_claims_this_week: int
    total_payout_this_week: float
    covered_triggers: List[str]


class PolicyHistoryResponse(BaseModel):
    policies: List[PolicyResponse]
    total_policies: int
    active_policy: Optional[PolicyResponse] = None


# Initialize Razorpay client
if settings.RAZORPAY_KEY_ID and settings.RAZORPAY_KEY_SECRET:
    razorpay_client = razorpay.Client(auth=(settings.RAZORPAY_KEY_ID, settings.RAZORPAY_KEY_SECRET))
else:
    razorpay_client = None
    logging.warning("Razorpay credentials not configured, using mock client")


async def verify_razorpay_payment(payment_id: str, order_id: str) -> bool:
    """
    Verify Razorpay payment.
    """
    try:
        if not razorpay_client:
            # Mock verification for development
            logging.info(f"Mock Razorpay payment verification for payment_id: {payment_id}")
            return True
        
        # Actual Razorpay verification
        payment = razorpay_client.payment.fetch(payment_id)
        
        # Check if payment is successful and matches the order
        if payment['status'] == 'captured' and payment['order_id'] == order_id:
            return True
        
        return False
        
    except Exception as e:
        logging.error(f"Razorpay verification error: {e}")
        return False


@router.post("/quote", response_model=QuoteResponse)
async def get_policy_quote(
    request: QuoteRequest,
    db: AsyncSession = Depends(get_db)
):
    """
    Get a policy quote based on dark store location and worker earnings.
    Returns risk tier and premium using XGBoost pricing model.
    """
    try:
        # Fetch dark store
        store_result = await db.execute(
            select(DarkStore).where(DarkStore.id == request.dark_store_id)
        )
        store = store_result.scalar_one_or_none()
        
        if not store:
            raise HTTPException(status_code=404, detail="Dark store not found")
        
        # Prepare data for pricing model
        node_data = {
            "latitude": store.latitude,
            "longitude": store.longitude,
            "city": store.city,
            "node_risk_score": store.node_risk_score,
            "disruption_frequency": store.disruption_frequency,
            "orders_per_hour_baseline": store.orders_per_hour_baseline,
            "delivery_partners_active": store.delivery_partners_active
        }
        
        worker_data = {
            "average_weekly_earnings": request.weekly_earnings,
            "platform": store.platform,
            "account_age_days": 30,  # Default for quotes
            "total_claims": 0  # Default for quotes
        }
        
        historical_data = {
            "avg_rainfall": 100,  # Default Indian city values
            "max_temp": 40,
            "avg_aqi": 150
        }
        
        # Get pricing using ML model
        pricing_result = pricing_model.generate_pricing_factors(
            node_data, worker_data, historical_data
        )
        
        # Define covered triggers based on policy type
        covered_triggers = [
            "heavy_rainfall",
            "extreme_heat", 
            "severe_pollution",
            "traffic_gridlock",
            "civic_disruption",
            "platform_shutdown"
        ]
        
        quote_valid_until = datetime.utcnow() + timedelta(hours=24)
        
        return QuoteResponse(
            dark_store_id=request.dark_store_id,
            dark_store_name=store.name,
            city=store.city,
            platform=store.platform,
            risk_score=pricing_result["risk_score"],
            risk_tier=pricing_result["risk_tier"],
            weekly_premium=pricing_result["weekly_premium"],
            coverage_cap=pricing_result["coverage_cap"],
            pricing_factors=pricing_result["pricing_factors"],
            quote_valid_until=quote_valid_until,
            covered_triggers=covered_triggers
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logging.error(f"Error generating quote: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to generate quote: {str(e)}")


@router.post("/purchase", response_model=PurchaseResponse)
async def purchase_policy(
    request: PurchaseRequest,
    db: AsyncSession = Depends(get_db)
):
    """
    Purchase a policy by creating a Razorpay order.
    """
    try:
        # Fetch worker
        worker_result = await db.execute(
            select(Worker).where(Worker.id == request.worker_id)
        )
        worker = worker_result.scalar_one_or_none()
        
        if not worker:
            raise HTTPException(status_code=404, detail="Worker not found")
        
        # Fetch dark store
        store_result = await db.execute(
            select(DarkStore).where(DarkStore.id == request.dark_store_id)
        )
        store = store_result.scalar_one_or_none()
        
        if not store:
            raise HTTPException(status_code=404, detail="Dark store not found")
        
        # Get pricing using ML model
        node_data = {
            "latitude": store.latitude,
            "longitude": store.longitude,
            "city": store.city,
            "node_risk_score": store.node_risk_score,
            "disruption_frequency": store.disruption_frequency,
            "orders_per_hour_baseline": store.orders_per_hour_baseline,
            "delivery_partners_active": store.delivery_partners_active
        }
        
        worker_data = {
            "average_weekly_earnings": request.weekly_earnings,
            "platform": store.platform,
            "account_age_days": worker.account_age_days,
            "total_claims": worker.total_claims
        }
        
        historical_data = {
            "avg_rainfall": 100,
            "max_temp": 40,
            "avg_aqi": 150
        }
        
        pricing_result = pricing_model.generate_pricing_factors(
            node_data, worker_data, historical_data
        )
        
        weekly_premium = pricing_result["weekly_premium"]
        coverage_cap = pricing_result["coverage_cap"]
        risk_tier = pricing_result["risk_tier"]
        risk_score = pricing_result["risk_score"]
        
        # Check for existing active policy
        existing_policy_result = await db.execute(
            select(Policy).where(
                Policy.worker_id == worker.id,
                Policy.status == "active",
                Policy.is_active == True,
                Policy.end_date > datetime.utcnow()
            )
        )
        existing_policy = existing_policy_result.scalar_one_or_none()
        
        if existing_policy:
            raise HTTPException(
                status_code=400,
                detail="Worker already has an active policy"
            )
        
        # Create Razorpay order
        razorpay_order_id = None
        if razorpay_client:
            try:
                order_data = {
                    "amount": int(weekly_premium * 100),  # Convert to paise
                    "currency": "INR",
                    "receipt": f"policy_{worker.id}_{datetime.utcnow().strftime('%Y%m%d%H%M%S')}",
                    "notes": {
                        "worker_id": str(worker.id),
                        "dark_store_id": request.dark_store_id,
                        "policy_type": "weekly_parametric"
                    }
                }
                
                order = razorpay_client.order.create(data=order_data)
                razorpay_order_id = order["id"]
                
            except Exception as e:
                logging.error(f"Razorpay order creation failed: {e}")
                # Continue without Razorpay order for development
        
        # Create policy (active immediately for demo, in production would activate after payment)
        start_date = datetime.utcnow()
        end_date = start_date + timedelta(days=7)  # Weekly policy
        
        policy = Policy(
            policy_number=Policy.generate_weekly_policy_number(),
            worker_id=worker.id,
            dark_store_id=request.dark_store_id,
            policy_type="parametric",
            coverage_cap=coverage_cap,
            weekly_premium=weekly_premium,
            risk_tier=risk_tier,
            risk_score=risk_score,
            zone_risk_score=store.node_risk_score,
            start_date=start_date,
            end_date=end_date,
            status="active",
            is_active=True,
            payment_status="paid" if not razorpay_order_id else "pending",
            razorpay_order_id=razorpay_order_id,
            payment_date=datetime.utcnow() if not razorpay_order_id else None,
            remaining_coverage=coverage_cap,
            covered_triggers={
                "heavy_rainfall": {"threshold": 40, "unit": "mm/hr"},
                "extreme_heat": {"threshold": 45, "unit": "celsius"},
                "severe_pollution": {"threshold": 350, "unit": "aqi"},
                "traffic_gridlock": {"threshold": 80, "unit": "congestion_index"},
                "civic_disruption": {"threshold": 0.5, "unit": "confidence"},
                "platform_shutdown": {"threshold": 0, "unit": "orders_per_30min"}
            },
            pricing_factors=pricing_result["pricing_factors"]
        )
        
        db.add(policy)
        await db.commit()
        await db.refresh(policy)
        
        # Update worker
        worker.last_policy_purchase = datetime.utcnow()
        await db.commit()
        
        logging.info(
            f"Policy created: {policy.policy_number} for worker {worker.id}, "
            f"premium: ₹{weekly_premium}, tier: {risk_tier}"
        )
        
        return PurchaseResponse(
            policy_id=str(policy.id),
            policy_number=policy.policy_number,
            status="active",
            message="Policy created successfully" + (". Complete payment to activate." if razorpay_order_id else " (Demo mode)"),
            weekly_premium=weekly_premium,
            coverage_cap=coverage_cap,
            risk_tier=risk_tier,
            start_date=start_date,
            end_date=end_date,
            razorpay_order_id=razorpay_order_id
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logging.error(f"Error purchasing policy: {e}")
        await db.rollback()
        raise HTTPException(status_code=500, detail=f"Failed to purchase policy: {str(e)}")


@router.post("/verify-payment/{policy_id}")
async def verify_payment(
    policy_id: str,
    razorpay_payment_id: str,
    db: AsyncSession = Depends(get_db)
):
    """
    Verify Razorpay payment and activate policy.
    """
    try:
        # Fetch policy
        result = await db.execute(
            select(Policy).where(Policy.id == policy_id)
        )
        policy = result.scalar_one_or_none()
        
        if not policy:
            raise HTTPException(status_code=404, detail="Policy not found")
        
        if policy.payment_status == "paid":
            raise HTTPException(status_code=400, detail="Payment already verified")
        
        # Verify payment
        payment_verified = await verify_razorpay_payment(
            razorpay_payment_id, 
            policy.razorpay_order_id
        )
        
        if not payment_verified:
            raise HTTPException(
                status_code=400, 
                detail="Payment verification failed"
            )
        
        # Update policy
        policy.payment_status = "paid"
        policy.razorpay_payment_id = razorpay_payment_id
        policy.payment_date = datetime.utcnow()
        
        await db.commit()
        
        logging.info(f"Payment verified for policy {policy.policy_number}")
        
        return {
            "message": "Payment verified successfully",
            "policy_number": policy.policy_number,
            "status": "active"
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logging.error(f"Error verifying payment: {e}")
        await db.rollback()
        raise HTTPException(status_code=500, detail=f"Failed to verify payment: {str(e)}")


@router.get("/my-policies", response_model=PolicyHistoryResponse)
async def get_my_policies(
    request: Request,
    db: AsyncSession = Depends(get_db)
):
    """
    Get all policies for the authenticated worker.
    """
    try:
        # Extract and verify token
        auth_header = request.headers.get("Authorization")
        if not auth_header or not auth_header.startswith("Bearer "):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid or missing authorization header"
            )
        
        token = auth_header.split(" ")[1]
        
        # Get worker from token
        from supabase import create_client
        supabase_client = create_client(settings.SUPABASE_URL, settings.SUPABASE_ANON_KEY)
        
        try:
            user = supabase_client.auth.get_user(token)
            if not user:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Invalid token"
                )
        except Exception as e:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid token"
            )
        
        # Get worker
        worker_result = await db.execute(
            select(Worker).where(Worker.supabase_id == user.user.id)
        )
        worker = worker_result.scalar_one_or_none()
        
        if not worker:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Worker not found"
            )
        
        # Get all policies for worker
        policies_result = await db.execute(
            select(Policy)
            .where(Policy.worker_id == worker.id)
            .order_by(Policy.created_at.desc())
        )
        policies = policies_result.scalars().all()
        
        policy_responses = []
        active_policy = None
        
        for policy in policies:
            policy_response = PolicyResponse(
                id=str(policy.id),
                policy_number=policy.policy_number,
                weekly_premium=policy.weekly_premium,
                coverage_cap=policy.coverage_cap,
                risk_tier=policy.risk_tier,
                risk_score=policy.risk_score,
                start_date=policy.start_date,
                end_date=policy.end_date,
                status=policy.status,
                payment_status=policy.payment_status,
                remaining_coverage=policy.remaining_coverage,
                total_claims_this_week=policy.total_claims_this_week,
                total_payout_this_week=policy.total_payout_this_week,
                covered_triggers=list(policy.covered_triggers.keys()) if policy.covered_triggers else []
            )
            
            policy_responses.append(policy_response)
            
            # Identify active policy
            if (policy.status == "active" and 
                policy.is_active and 
                policy.end_date > datetime.utcnow() and 
                not active_policy):
                active_policy = policy_response
        
        return PolicyHistoryResponse(
            policies=policy_responses,
            total_policies=len(policy_responses),
            active_policy=active_policy
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logging.error(f"Error getting policies: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to get policies: {str(e)}")


@router.get("/{policy_id}", response_model=PolicyResponse)
async def get_policy_details(
    policy_id: str,
    request: Request,
    db: AsyncSession = Depends(get_db)
):
    """
    Get detailed information about a specific policy.
    """
    try:
        # Verify worker owns this policy
        auth_header = request.headers.get("Authorization")
        if not auth_header or not auth_header.startswith("Bearer "):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid or missing authorization header"
            )
        
        token = auth_header.split(" ")[1]
        
        from supabase import create_client
        supabase_client = create_client(settings.SUPABASE_URL, settings.SUPABASE_ANON_KEY)
        
        try:
            user = supabase_client.auth.get_user(token)
            if not user:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Invalid token"
                )
        except Exception as e:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid token"
            )
        
        # Get worker
        worker_result = await db.execute(
            select(Worker).where(Worker.supabase_id == user.user.id)
        )
        worker = worker_result.scalar_one_or_none()
        
        if not worker:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Worker not found"
            )
        
        # Get policy
        policy_result = await db.execute(
            select(Policy).where(
                Policy.id == policy_id,
                Policy.worker_id == worker.id
            )
        )
        policy = policy_result.scalar_one_or_none()
        
        if not policy:
            raise HTTPException(status_code=404, detail="Policy not found")
        
        return PolicyResponse(
            id=str(policy.id),
            policy_number=policy.policy_number,
            weekly_premium=policy.weekly_premium,
            coverage_cap=policy.coverage_cap,
            risk_tier=policy.risk_tier,
            risk_score=policy.risk_score,
            start_date=policy.start_date,
            end_date=policy.end_date,
            status=policy.status,
            payment_status=policy.payment_status,
            remaining_coverage=policy.remaining_coverage,
            total_claims_this_week=policy.total_claims_this_week,
            total_payout_this_week=policy.total_payout_this_week,
            covered_triggers=list(policy.covered_triggers.keys()) if policy.covered_triggers else []
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logging.error(f"Error getting policy details: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to get policy details: {str(e)}")
