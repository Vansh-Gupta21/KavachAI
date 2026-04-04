"""
Tests for authentication endpoints
"""

import pytest
import asyncio
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession
from unittest.mock import Mock, patch

from ..database import get_async_session
from ..models import Worker, DarkStore
from ..routers.auth import *

@pytest.fixture
async def client():
    """Test client fixture"""
    from ..main import app
    async with AsyncClient(app=app, base_url="http://test") as ac:
        yield ac

@pytest.fixture
async def db_session():
    """Database session fixture"""
    async with get_async_session() as session:
        yield session

@pytest.fixture
async def test_worker(db_session: AsyncSession):
    """Create test worker"""
    worker = Worker(
        name="Test Worker",
        phone="9876543210",
        email="test@example.com",
        platform="blinkit",
        average_weekly_earnings=5000.0,
        hourly_rate=150.0,
        is_verified=True
    )
    db_session.add(worker)
    await db_session.commit()
    await db_session.refresh(worker)
    return worker

@pytest.fixture
async def test_darkstore(db_session: AsyncSession):
    """Create test dark store"""
    darkstore = DarkStore(
        name="Test Store",
        platform="blinkit",
        city="Bangalore",
        state="Karnataka",
        address="Test Address",
        pincode="560001",
        latitude=12.9716,
        longitude=77.5946,
        delivery_radius_km=5.0,
        node_risk_score=50.0
    )
    db_session.add(darkstore)
    await db_session.commit()
    await db_session.refresh(darkstore)
    return darkstore

class TestAuthEndpoints:
    """Test authentication endpoints"""
    
    @pytest.mark.asyncio
    async def test_send_otp_success(self, client: AsyncClient):
        """Test successful OTP sending"""
        with patch('supabase_client.auth.sign_in_with_otp') as mock_supabase:
            mock_supabase.return_value = Mock(data=None, error=None)
            
            response = await client.post("/auth/send-otp", json={"phone": "9876543210"})
            
            assert response.status_code == 200
            data = response.json()
            assert "message" in data
    
    @pytest.mark.asyncio
    async def test_send_otp_invalid_phone(self, client: AsyncClient):
        """Test OTP sending with invalid phone"""
        response = await client.post("/auth/send-otp", json={"phone": "123"})
        
        assert response.status_code == 422  # Validation error
    
    @pytest.mark.asyncio
    async def test_verify_otp_success(self, client: AsyncClient):
        """Test successful OTP verification"""
        with patch('supabase_client.auth.verify_otp') as mock_verify, \
             patch('supabase_client.auth.get_user') as mock_get_user:
            
            # Mock successful verification
            mock_verify.return_value = Mock(
                data={"access_token": "test_token", "user": {"id": "test_user_id"}},
                error=None
            )
            mock_get_user.return_value = Mock(
                data={"user": {"phone": "9876543210"}},
                error=None
            )
            
            response = await client.post("/auth/verify-otp", 
                                     json={"phone": "9876543210", "otp": "123456"})
            
            assert response.status_code == 200
            data = response.json()
            assert "access_token" in data
            assert "worker_id" in data
    
    @pytest.mark.asyncio
    async def test_verify_otp_invalid_code(self, client: AsyncClient):
        """Test OTP verification with invalid code"""
        with patch('supabase_client.auth.verify_otp') as mock_verify:
            mock_verify.return_value = Mock(
                data=None,
                error={"message": "Invalid OTP"}
            )
            
            response = await client.post("/auth/verify-otp", 
                                     json={"phone": "9876543210", "otp": "000000"})
            
            assert response.status_code == 400
            data = response.json()
            assert "error" in data
    
    @pytest.mark.asyncio
    async def test_register_worker_success(self, client: AsyncClient, test_darkstore):
        """Test successful worker registration"""
        registration_data = {
            "phone": "9876543210",
            "name": "Test Worker",
            "email": "test@example.com",
            "platform": "blinkit",
            "dark_store_id": test_darkstore.id,
            "average_weekly_earnings": 5000.0,
            "hourly_rate": 150.0,
            "working_hours_per_day": 8,
            "working_days_per_week": 6,
            "preferred_language": "en"
        }
        
        with patch('supabase_client.auth.verify_otp') as mock_verify, \
             patch('supabase_client.auth.get_user') as mock_get_user:
            
            mock_verify.return_value = Mock(
                data={"access_token": "test_token", "user": {"id": "test_user_id"}},
                error=None
            )
            mock_get_user.return_value = Mock(
                data={"user": {"phone": "9876543210"}},
                error=None
            )
            
            response = await client.post("/auth/register", json=registration_data)
            
            assert response.status_code == 200
            data = response.json()
            assert "id" in data
            assert data["name"] == "Test Worker"
            assert data["phone"] == "9876543210"
    
    @pytest.mark.asyncio
    async def test_get_worker_profile_unauthorized(self, client: AsyncClient):
        """Test getting profile without authorization"""
        response = await client.get("/auth/profile")
        
        assert response.status_code == 401
    
    @pytest.mark.asyncio
    async def test_get_worker_profile_success(self, client: AsyncClient, test_worker):
        """Test getting worker profile with valid token"""
        # Mock token validation
        with patch('supabase_client.auth.get_user') as mock_get_user:
            mock_get_user.return_value = Mock(
                data={"user": {"id": test_worker.id}},
                error=None
            )
            
            headers = {"Authorization": "Bearer test_token"}
            response = await client.get("/auth/profile", headers=headers)
            
            assert response.status_code == 200
            data = response.json()
            assert data["id"] == test_worker.id
            assert data["name"] == test_worker.name
    
    @pytest.mark.asyncio
    async def test_update_worker_profile_success(self, client: AsyncClient, test_worker):
        """Test updating worker profile"""
        update_data = {"name": "Updated Name"}
        
        with patch('supabase_client.auth.get_user') as mock_get_user:
            mock_get_user.return_value = Mock(
                data={"user": {"id": test_worker.id}},
                error=None
            )
            
            headers = {"Authorization": "Bearer test_token"}
            response = await client.put("/auth/profile", json=update_data, headers=headers)
            
            assert response.status_code == 200
            data = response.json()
            assert data["name"] == "Updated Name"
    
    @pytest.mark.asyncio
    async def test_get_dark_stores_success(self, client: AsyncClient, test_darkstore):
        """Test getting dark stores list"""
        response = await client.get("/auth/dark-stores")
        
        assert response.status_code == 200
        data = response.json()
        assert "dark_stores" in data
        assert "count" in data
        assert len(data["dark_stores"]) >= 1
    
    @pytest.mark.asyncio
    async def test_get_dark_stores_filtered(self, client: AsyncClient, test_darkstore):
        """Test getting dark stores with filters"""
        response = await client.get("/auth/dark-stores?platform=blinkit&city=Bangalore")
        
        assert response.status_code == 200
        data = response.json()
        assert "dark_stores" in data
        # Should only return stores matching the filters
        for store in data["dark_stores"]:
            assert store["platform"] == "blinkit"
            assert store["city"] == "Bangalore"
    
    @pytest.mark.asyncio
    async def test_logout_success(self, client: AsyncClient):
        """Test successful logout"""
        with patch('supabase_client.auth.sign_out') as mock_sign_out:
            mock_sign_out.return_value = Mock(error=None)
            
            headers = {"Authorization": "Bearer test_token"}
            response = await client.post("/auth/logout", headers=headers)
            
            assert response.status_code == 200
            data = response.json()
            assert "message" in data

class TestAuthValidation:
    """Test input validation for auth endpoints"""
    
    @pytest.mark.asyncio
    @pytest.mark.parametrize("phone,expected_status", [
        ("", 422),
        ("123", 422),
        ("987654321", 422),  # 9 digits
        ("987654321012", 422),  # 12 digits
        ("abcdefghij", 422),  # non-numeric
        ("9876543210", 200),  # valid
    ])
    async def test_phone_validation(self, client: AsyncClient, phone, expected_status):
        """Test phone number validation"""
        response = await client.post("/auth/send-otp", json={"phone": phone})
        assert response.status_code == expected_status
    
    @pytest.mark.asyncio
    @pytest.mark.parametrize("otp,expected_status", [
        ("", 422),
        ("12345", 422),  # 5 digits
        ("1234567", 422),  # 7 digits
        ("abcdef", 422),  # non-numeric
        ("123456", 200),  # valid
    ])
    async def test_otp_validation(self, client: AsyncClient, otp, expected_status):
        """Test OTP validation"""
        response = await client.post("/auth/verify-otp", 
                                 json={"phone": "9876543210", "otp": otp})
        assert response.status_code == expected_status

class TestAuthSecurity:
    """Test security aspects of auth endpoints"""
    
    @pytest.mark.asyncio
    async def test_sql_injection_protection(self, client: AsyncClient):
        """Test protection against SQL injection"""
        malicious_phone = "9876543210'; DROP TABLE workers; --"
        
        response = await client.post("/auth/send-otp", json={"phone": malicious_phone})
        
        # Should either be rejected as invalid or handled safely
        assert response.status_code in [400, 422]
    
    @pytest.mark.asyncio
    async def test_rate_limiting(self, client: AsyncClient):
        """Test rate limiting on OTP endpoint"""
        # Make multiple rapid requests
        responses = []
        for _ in range(10):
            response = await client.post("/auth/send-otp", json={"phone": "9876543210"})
            responses.append(response.status_code)
        
        # Should eventually be rate limited
        assert any(status == 429 for status in responses)

if __name__ == "__main__":
    pytest.main([__file__])
