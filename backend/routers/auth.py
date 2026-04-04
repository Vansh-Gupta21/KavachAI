from fastapi import APIRouter, HTTPException, status, Request, Depends
from pydantic import BaseModel, EmailStr
from typing import Optional
from supabase import create_client
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from datetime import datetime, timedelta
import logging

from config import settings
from database import get_db
from models import Worker, DarkStore
from ml.pricing_model import pricing_model

# Create Supabase client
supabase_client = create_client(settings.SUPABASE_URL, settings.SUPABASE_ANON_KEY)

router = APIRouter(tags=["auth"])


class SendOTPRequest(BaseModel):
    phone: str


class VerifyOTPRequest(BaseModel):
    phone: str
    otp: str


class WorkerRegistrationRequest(BaseModel):
    phone: str
    name: str
    email: Optional[EmailStr] = None
    platform: str  # blinkit, zepto, swiggy
    platform_worker_id: Optional[str] = None
    dark_store_id: str
    average_weekly_earnings: float = 1200.0
    hourly_rate: float = 150.0
    working_hours_per_day: int = 8
    working_days_per_week: int = 6
    preferred_language: str = "en"


class AuthResponse(BaseModel):
    access_token: str
    worker_id: str
    is_new_user: bool = False
    worker_data: Optional[dict] = None


class WorkerProfileResponse(BaseModel):
    id: str
    name: str
    phone: str
    email: Optional[str]
    platform: str
    dark_store: dict
    average_weekly_earnings: float
    hourly_rate: float
    is_verified: bool
    total_claims: int
    total_payout_received: float
    active_policy: Optional[dict] = None


@router.post("/send-otp", status_code=status.HTTP_200_OK)
async def send_otp(body: SendOTPRequest):
    """
    Send OTP to the provided phone number using Supabase.
    """
    try:
        # Format phone number if needed
        phone = body.phone.strip()
        if not phone.startswith("+"):
            phone = f"+{phone}"
        
        # Send OTP via Supabase Auth API
        response = supabase_client.auth.sign_in_with_otp(
            phone=phone
        )
        
        logging.info(f"OTP sent successfully to {phone}")
        
        return {
            "message": "OTP sent successfully",
            "phone": phone
        }
        
    except Exception as e:
        logging.error(f"Failed to send OTP: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to send OTP: {str(e)}"
        )


@router.post("/verify-otp", response_model=AuthResponse, status_code=status.HTTP_200_OK)
async def verify_otp(body: VerifyOTPRequest, db: AsyncSession = Depends(get_db)):
    """
    Verify OTP and return access token and worker information.
    """
    try:
        # Format phone number if needed
        phone = body.phone.strip()
        if not phone.startswith("+"):
            phone = f"+{phone}"
        
        # Verify OTP via Supabase Auth API
        response = supabase_client.auth.verify_otp(
            phone=phone,
            token=body.otp,
            type="sms"
        )
        
        if not response or not response.user:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid OTP or user not found"
            )
        
        # Get access token from response
        access_token = None
        if response.session:
            access_token = response.session.access_token
        
        if not access_token:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to generate access token"
            )
        
        # Get or create worker
        supabase_id = str(response.user.id)
        
        # Check if worker exists
        result = await db.execute(
            select(Worker).where(Worker.phone == phone)
        )
        worker = result.scalar_one_or_none()
        
        is_new_user = worker is None
        worker_data = None
        
        if worker:
            # Update worker's Supabase ID if not set
            if not worker.supabase_id:
                worker.supabase_id = supabase_id
                await db.commit()
            
            worker_data = {
                "id": str(worker.id),
                "name": worker.name,
                "phone": worker.phone,
                "email": worker.email,
                "platform": worker.platform,
                "is_verified": worker.is_verified,
                "total_claims": worker.total_claims,
                "total_payout_received": worker.total_payout_received
            }
        
        logging.info(f"OTP verified successfully for worker {supabase_id}")
        
        return AuthResponse(
            access_token=access_token,
            worker_id=supabase_id,
            is_new_user=is_new_user,
            worker_data=worker_data
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logging.error(f"Failed to verify OTP: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to verify OTP: {str(e)}"
        )


@router.post("/register", response_model=WorkerProfileResponse, status_code=status.HTTP_201_CREATED)
async def register_worker(
    body: WorkerRegistrationRequest,
    db: AsyncSession = Depends(get_db)
):
    """
    Register a new worker after OTP verification.
    """
    try:
        # Check if worker already exists
        result = await db.execute(
            select(Worker).where(Worker.phone == body.phone)
        )
        existing_worker = result.scalar_one_or_none()
        
        if existing_worker:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Worker with this phone number already exists"
            )
        
        # Verify dark store exists
        result = await db.execute(
            select(DarkStore).where(DarkStore.id == body.dark_store_id)
        )
        dark_store = result.scalar_one_or_none()
        
        if not dark_store:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Dark store not found"
            )
        
        # Create new worker
        worker = Worker(
            name=body.name,
            phone=body.phone,
            email=body.email,
            platform=body.platform,
            platform_worker_id=body.platform_worker_id,
            dark_store_id=body.dark_store_id,
            average_weekly_earnings=body.average_weekly_earnings,
            hourly_rate=body.hourly_rate,
            working_hours_per_day=body.working_hours_per_day,
            working_days_per_week=body.working_days_per_week,
            preferred_language=body.preferred_language,
            is_verified=True,  # Verified after OTP
            account_age_days=0,  # New account
            fraud_score=0.0,
            is_flagged=False
        )
        
        db.add(worker)
        await db.flush()
        
        # Get dark store data for response
        dark_store_data = {
            "id": str(dark_store.id),
            "name": dark_store.name,
            "platform": dark_store.platform,
            "city": dark_store.city,
            "address": dark_store.address,
            "latitude": dark_store.latitude,
            "longitude": dark_store.longitude
        }
        
        logging.info(f"Worker registered successfully: {worker.id}")
        
        return WorkerProfileResponse(
            id=str(worker.id),
            name=worker.name,
            phone=worker.phone,
            email=worker.email,
            platform=worker.platform,
            dark_store=dark_store_data,
            average_weekly_earnings=worker.average_weekly_earnings,
            hourly_rate=worker.hourly_rate,
            is_verified=worker.is_verified,
            total_claims=worker.total_claims,
            total_payout_received=worker.total_payout_received
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logging.error(f"Failed to register worker: {str(e)}")
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to register worker: {str(e)}"
        )


@router.get("/profile", response_model=WorkerProfileResponse)
async def get_worker_profile(
    request: Request,
    db: AsyncSession = Depends(get_db)
):
    """
    Get worker profile using Supabase token.
    """
    try:
        # Extract token from Authorization header
        auth_header = request.headers.get("Authorization")
        if not auth_header or not auth_header.startswith("Bearer "):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid or missing authorization header"
            )
        
        token = auth_header.split(" ")[1]
        
        # Verify token with Supabase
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
        
        # Get worker from database
        result = await db.execute(
            select(Worker, DarkStore)
            .join(DarkStore, Worker.dark_store_id == DarkStore.id)
            .where(Worker.supabase_id == user.user.id)
        )
        worker_data = result.first()
        
        if not worker_data:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Worker not found"
            )
        
        worker, dark_store = worker_data
        
        # Get active policy if any
        from models import Policy
        policy_result = await db.execute(
            select(Policy).where(
                Policy.worker_id == worker.id,
                Policy.status == "active",
                Policy.is_active == True,
                Policy.end_date > datetime.utcnow()
            )
        )
        active_policy = policy_result.scalar_one_or_none()
        
        active_policy_data = None
        if active_policy:
            active_policy_data = {
                "id": str(active_policy.id),
                "policy_number": active_policy.policy_number,
                "weekly_premium": active_policy.weekly_premium,
                "coverage_cap": active_policy.coverage_cap,
                "risk_tier": active_policy.risk_tier,
                "start_date": active_policy.start_date.isoformat(),
                "end_date": active_policy.end_date.isoformat(),
                "remaining_coverage": active_policy.remaining_coverage
            }
        
        # Get dark store data
        dark_store_data = {
            "id": str(dark_store.id),
            "name": dark_store.name,
            "platform": dark_store.platform,
            "city": dark_store.city,
            "address": dark_store.address,
            "latitude": dark_store.latitude,
            "longitude": dark_store.longitude
        }
        
        return WorkerProfileResponse(
            id=str(worker.id),
            name=worker.name,
            phone=worker.phone,
            email=worker.email,
            platform=worker.platform,
            dark_store=dark_store_data,
            average_weekly_earnings=worker.average_weekly_earnings,
            hourly_rate=worker.hourly_rate,
            is_verified=worker.is_verified,
            total_claims=worker.total_claims,
            total_payout_received=worker.total_payout_received,
            active_policy=active_policy_data
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logging.error(f"Failed to get worker profile: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get worker profile: {str(e)}"
        )


@router.put("/profile")
async def update_worker_profile(
    request: Request,
    update_data: dict,
    db: AsyncSession = Depends(get_db)
):
    """
    Update worker profile.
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
        result = await db.execute(
            select(Worker).where(Worker.supabase_id == user.user.id)
        )
        worker = result.scalar_one_or_none()
        
        if not worker:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Worker not found"
            )
        
        # Update allowed fields
        allowed_fields = [
            "name", "email", "hourly_rate", "average_weekly_earnings",
            "working_hours_per_day", "working_days_per_week", "preferred_language"
        ]
        
        for field, value in update_data.items():
            if field in allowed_fields and hasattr(worker, field):
                setattr(worker, field, value)
        
        worker.updated_at = datetime.utcnow()
        await db.commit()
        
        logging.info(f"Worker profile updated: {worker.id}")
        
        return {
            "message": "Profile updated successfully",
            "worker_id": str(worker.id)
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logging.error(f"Failed to update worker profile: {str(e)}")
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to update worker profile: {str(e)}"
        )


@router.post("/logout")
async def logout(request: Request):
    """
    Logout user by revoking the token.
    """
    try:
        # Extract token from Authorization header
        auth_header = request.headers.get("Authorization")
        if not auth_header or not auth_header.startswith("Bearer "):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid or missing authorization header"
            )
        
        token = auth_header.split(" ")[1]
        
        # Sign out from Supabase
        supabase_client.auth.sign_out(token)
        
        logging.info("User logged out successfully")
        
        return {"message": "Logged out successfully"}
        
    except Exception as e:
        logging.error(f"Failed to logout: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to logout: {str(e)}"
        )


@router.get("/dark-stores")
async def get_dark_stores(
    platform: Optional[str] = None,
    city: Optional[str] = None,
    db: AsyncSession = Depends(get_db)
):
    """
    Get list of dark stores for worker registration.
    """
    try:
        query = select(DarkStore).where(DarkStore.is_active == True)
        
        if platform:
            query = query.where(DarkStore.platform == platform.lower())
        
        if city:
            query = query.where(DarkStore.city.ilike(f"%{city}%"))
        
        result = await db.execute(query)
        dark_stores = result.scalars().all()
        
        stores_data = []
        for store in dark_stores:
            stores_data.append({
                "id": str(store.id),
                "name": store.name,
                "platform": store.platform,
                "city": store.city,
                "state": store.state,
                "address": store.address,
                "pincode": store.pincode,
                "latitude": store.latitude,
                "longitude": store.longitude,
                "delivery_radius_km": store.delivery_radius_km,
                "node_risk_score": store.node_risk_score
            })
        
        return {
            "dark_stores": stores_data,
            "count": len(stores_data)
        }
        
    except Exception as e:
        logging.error(f"Failed to get dark stores: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get dark stores: {str(e)}"
        )
