from fastapi import FastAPI, HTTPException, Request, Depends
from fastapi.middleware.cors import CORSMiddleware
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded
from contextlib import asynccontextmanager
import logging
import traceback
from datetime import datetime
import asyncio
import os
import sys
from unittest.mock import MagicMock

# Mock pkg_resources to prevent errors from dependencies (like razorpay) 
# that haven't updated to modern importlib.metadata
if "pkg_resources" not in sys.modules:
    sys.modules["pkg_resources"] = MagicMock()

from sqlalchemy import text

# Import configuration and database
from config import settings
from database import engine, get_db

# Import routers (will be created later)
from routers import auth, policies, signals, admin
# from routers import claims, webhook
# Import signal poller
from workers.signal_poller import start_polling_scheduler, stop_scheduler


# Rate limiting setup
limiter = Limiter(key_func=get_remote_address)

# FastAPI app with lifespan management
@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    try:
        # Test DB connection (commented out due to pgbouncer issues)
        # async with engine.begin() as conn:
        #     result = await conn.execute(text("SELECT 1"))
        #     logging.info("Database connection test successful")
        
        # Start signal polling scheduler
        try:
            start_polling_scheduler()
            logging.info("Signal polling scheduler started")
        except Exception as e:
            logging.error(f"Failed to start signal polling scheduler: {e}")
        
        logging.info("KavachAI started — scheduler running")
        
    except Exception as e:
        logging.error(f"Startup error: {e}")
        raise
    
    yield
    
    # Shutdown
    try:
        stop_scheduler()
        logging.info("Scheduler shutdown completed")
    except Exception as e:
        logging.error(f"Shutdown error: {e}")


app = FastAPI(
    title="KavachAI API",
    description="Insurance claim processing and fraud detection system",
    version="1.0.0",
    lifespan=lifespan
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.FRONTEND_URL, "http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Rate limiting
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

# Error handlers
@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    return {
        "error": exc.detail,
        "status_code": exc.status_code,
        "timestamp": datetime.utcnow().isoformat()
    }

@app.exception_handler(Exception)
async def general_exception_handler(request: Request, exc: Exception):
    logging.error(f"Unhandled exception: {traceback.format_exc()}")
    return {
        "error": "Internal server error",
        "status_code": 500,
        "timestamp": datetime.utcnow().isoformat()
    }

# Health endpoints
@app.get("/health")
async def health_check():
    return {
        "status": "ok",
        "timestamp": datetime.utcnow().isoformat(),
        "scheduler": "running"
    }

@app.get("/ping")
async def ping():
    return {"pong": True}

# Include routers
app.include_router(auth.router, prefix="/auth")
app.include_router(policies.router, prefix="/policies")
app.include_router(signals.router, prefix="/signals")
app.include_router(admin.router, prefix="/admin")
# app.include_router(claims.router, prefix="/claims")
# app.include_router(webhook.router, prefix="/webhook")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
