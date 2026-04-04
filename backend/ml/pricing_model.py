"""
XGBoost Risk Scoring and Dynamic Pricing Model for KavachAI
Calculates weekly premiums based on node-level risk assessment
"""

import xgboost as xgb
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from typing import Dict, List, Tuple, Optional
import joblib
import logging
from pathlib import Path

logger = logging.getLogger(__name__)


class PricingModel:
    """XGBoost-based risk scoring and pricing model"""
    
    def __init__(self, model_path: Optional[str] = None):
        self.model = None
        self.feature_names = [
            # Node features
            'node_latitude', 'node_longitude', 'node_risk_score', 'disruption_frequency',
            'orders_per_hour_baseline', 'delivery_partners_active',
            
            # Historical weather patterns
            'avg_rainfall_mm_per_month', 'max_temperature_celsius', 'avg_aqi_value',
            'monsoon_risk_factor', 'summer_heat_factor', 'winter_pollution_factor',
            
            # Seasonal indices
            'is_monsoon_season', 'is_summer_peak', 'is_winter_pollution',
            'month_of_year', 'week_of_year',
            
            # Worker demographics
            'worker_experience_days', 'worker_claim_history', 'worker_avg_earnings',
            
            # Platform metrics
            'platform_type_blinkit', 'platform_type_zepto', 'platform_type_swiggy',
            'city_tier_tier1', 'city_tier_tier2', 'city_tier_tier3'
        ]
        
        if model_path and Path(model_path).exists():
            self.load_model(model_path)
        else:
            self.initialize_model()
    
    def initialize_model(self):
        """Initialize XGBoost model with default parameters"""
        self.model = xgb.XGBRegressor(
            n_estimators=100,
            max_depth=6,
            learning_rate=0.1,
            subsample=0.8,
            colsample_bytree=0.8,
            random_state=42,
            objective='reg:squarederror'
        )
        logger.info("Initialized new XGBoost pricing model")
    
    def load_model(self, model_path: str):
        """Load pre-trained model from disk"""
        try:
            self.model = joblib.load(model_path)
            logger.info(f"Loaded pricing model from {model_path}")
        except Exception as e:
            logger.error(f"Failed to load model: {e}")
            self.initialize_model()
    
    def save_model(self, model_path: str):
        """Save trained model to disk"""
        try:
            joblib.dump(self.model, model_path)
            logger.info(f"Saved pricing model to {model_path}")
        except Exception as e:
            logger.error(f"Failed to save model: {e}")
    
    def prepare_features(self, node_data: Dict, worker_data: Dict, 
                        historical_data: Dict) -> pd.DataFrame:
        """Prepare feature matrix for XGBoost prediction"""
        
        current_date = datetime.utcnow()
        month = current_date.month
        week = current_date.isocalendar()[1]
        
        # Seasonal flags
        is_monsoon = month in [6, 7, 8, 9]  # Jun-Sep for India
        is_summer = month in [4, 5]  # Apr-May for India
        is_winter = month in [11, 12, 1, 2]  # Nov-Feb for pollution
        
        # Platform one-hot encoding
        platform = worker_data.get('platform', 'unknown').lower()
        platform_blinkit = 1 if platform == 'blinkit' else 0
        platform_zepto = 1 if platform == 'zepto' else 0
        platform_swiggy = 1 if platform == 'swiggy' else 0
        
        # City tier (simplified - could be enhanced with actual city classification)
        city = node_data.get('city', '').lower()
        city_tier1 = 1 if any(metro in city for metro in ['mumbai', 'delhi', 'bangalore', 'chennai', 'kolkata', 'hyderabad', 'pune']) else 0
        city_tier2 = 1 if city_tier1 == 0 and any(state in city for state in ['jaipur', 'lucknow', 'indore', 'ahmedabad', 'surat']) else 0
        city_tier3 = 1 if city_tier1 == 0 and city_tier2 == 0 else 0
        
        features = {
            'node_latitude': node_data.get('latitude', 0),
            'node_longitude': node_data.get('longitude', 0),
            'node_risk_score': node_data.get('node_risk_score', 50),
            'disruption_frequency': node_data.get('disruption_frequency', 0.12),
            'orders_per_hour_baseline': node_data.get('orders_per_hour_baseline', 20),
            'delivery_partners_active': node_data.get('delivery_partners_active', 15),
            
            # Historical weather patterns (default values for Indian cities)
            'avg_rainfall_mm_per_month': historical_data.get('avg_rainfall', 100),
            'max_temperature_celsius': historical_data.get('max_temp', 40),
            'avg_aqi_value': historical_data.get('avg_aqi', 150),
            'monsoon_risk_factor': 1.5 if is_monsoon else 1.0,
            'summer_heat_factor': 1.3 if is_summer else 1.0,
            'winter_pollution_factor': 1.4 if is_winter else 1.0,
            
            # Seasonal indices
            'is_monsoon_season': 1 if is_monsoon else 0,
            'is_summer_peak': 1 if is_summer else 0,
            'is_winter_pollution': 1 if is_winter else 0,
            'month_of_year': month,
            'week_of_year': week,
            
            # Worker demographics
            'worker_experience_days': worker_data.get('account_age_days', 30),
            'worker_claim_history': worker_data.get('total_claims', 0),
            'worker_avg_earnings': worker_data.get('average_weekly_earnings', 1200),
            
            # Platform metrics
            'platform_type_blinkit': platform_blinkit,
            'platform_type_zepto': platform_zepto,
            'platform_type_swiggy': platform_swiggy,
            'city_tier_tier1': city_tier1,
            'city_tier_tier2': city_tier2,
            'city_tier_tier3': city_tier3
        }
        
        # Ensure all features are present
        for feature in self.feature_names:
            if feature not in features:
                features[feature] = 0
        
        return pd.DataFrame([features])
    
    def predict_risk_score(self, node_data: Dict, worker_data: Dict, 
                          historical_data: Dict) -> float:
        """Predict risk score (0-100) for pricing"""
        try:
            X = self.prepare_features(node_data, worker_data, historical_data)
            
            # Ensure feature order matches training
            X = X[self.feature_names]
            
            risk_score = self.model.predict(X)[0]
            # Clip to 0-100 range
            risk_score = max(0, min(100, risk_score))
            
            return float(risk_score)
            
        except Exception as e:
            logger.error(f"Risk prediction failed: {e}")
            return 50.0  # Default medium risk
    
    def calculate_weekly_premium(self, risk_score: float, coverage_cap: float) -> Tuple[float, str]:
        """Calculate weekly premium and risk tier based on risk score"""
        
        # Base premium calculation
        base_premium = 15.0  # Minimum weekly premium
        
        # Risk multiplier (0.5x to 3.5x based on risk)
        if risk_score <= 30:
            risk_multiplier = 0.8  # Low risk
            risk_tier = "low"
        elif risk_score <= 50:
            risk_multiplier = 1.0  # Medium risk
            risk_tier = "medium"
        elif risk_score <= 70:
            risk_multiplier = 1.6  # High risk
            risk_tier = "high"
        else:
            risk_multiplier = 2.2  # Surge risk
            risk_tier = "surge"
        
        # Seasonal adjustments
        current_month = datetime.utcnow().month
        if current_month in [7, 8, 9]:  # Monsoon season
            risk_multiplier *= 1.3
        elif current_month in [4, 5]:  # Summer peak
            risk_multiplier *= 1.2
        elif current_month in [11, 12, 1, 2]:  # Winter pollution
            risk_multiplier *= 1.15
        
        weekly_premium = base_premium * risk_multiplier
        
        # Coverage-based adjustments
        if coverage_cap > 1000:
            weekly_premium *= 1.2
        elif coverage_cap > 800:
            weekly_premium *= 1.1
        
        # Round to nearest 5 rupees
        weekly_premium = round(weekly_premium / 5) * 5
        
        return float(weekly_premium), risk_tier
    
    def get_coverage_cap(self, risk_tier: str, worker_earnings: float) -> float:
        """Determine coverage cap based on risk tier and worker earnings"""
        
        base_coverage = {
            "low": 500,
            "medium": 800,
            "high": 1200,
            "surge": 1500
        }
        
        cap = base_coverage.get(risk_tier, 800)
        
        # Adjust based on worker's weekly earnings (max 2x weekly earnings)
        max_cap = worker_earnings * 2
        cap = min(cap, max_cap)
        
        return float(cap)
    
    def generate_pricing_factors(self, node_data: Dict, worker_data: Dict, 
                               historical_data: Dict) -> Dict:
        """Generate detailed pricing factors for transparency"""
        
        risk_score = self.predict_risk_score(node_data, worker_data, historical_data)
        weekly_premium, risk_tier = self.calculate_weekly_premium(risk_score, 1000)
        coverage_cap = self.get_coverage_cap(risk_tier, worker_data.get('average_weekly_earnings', 1200))
        
        # Recalculate with actual coverage
        weekly_premium, _ = self.calculate_weekly_premium(risk_score, coverage_cap)
        
        return {
            "risk_score": risk_score,
            "risk_tier": risk_tier,
            "weekly_premium": weekly_premium,
            "coverage_cap": coverage_cap,
            "pricing_factors": {
                "node_risk": node_data.get('node_risk_score', 50),
                "disruption_frequency": node_data.get('disruption_frequency', 0.12),
                "seasonal_adjustment": self._get_seasonal_factor(),
                "platform_risk": self._get_platform_risk(worker_data.get('platform', 'unknown')),
                "worker_experience": worker_data.get('account_age_days', 30)
            }
        }
    
    def _get_seasonal_factor(self) -> float:
        """Get current seasonal adjustment factor"""
        month = datetime.utcnow().month
        if month in [7, 8, 9]:
            return 1.3  # Monsoon
        elif month in [4, 5]:
            return 1.2  # Summer
        elif month in [11, 12, 1, 2]:
            return 1.15  # Winter pollution
        return 1.0
    
    def _get_platform_risk(self, platform: str) -> float:
        """Get platform-specific risk factor"""
        platform_risk = {
            'blinkit': 1.0,
            'zepto': 1.05,
            'swiggy': 1.02
        }
        return platform_risk.get(platform.lower(), 1.0)
    
    def train_model(self, training_data: pd.DataFrame, target_column: str = 'risk_score'):
        """Train the XGBoost model with historical data"""
        try:
            X = training_data[self.feature_names]
            y = training_data[target_column]
            
            self.model.fit(X, y)
            logger.info("Successfully trained pricing model")
            
        except Exception as e:
            logger.error(f"Model training failed: {e}")
            raise


# Singleton instance for global use
pricing_model = PricingModel()
