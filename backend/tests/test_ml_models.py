"""
Tests for ML models
"""

import pytest
import numpy as np
import pandas as pd
from unittest.mock import Mock, patch

from ..ml.pricing_model import PricingModel
from ..ml.fraud_detection import FraudDetector
from ..ml.income_loss_predictor import IncomeLossPredictor

class TestPricingModel:
    """Test the pricing model"""
    
    @pytest.fixture
    def pricing_model(self):
        return PricingModel()
    
    def test_model_initialization(self, pricing_model):
        """Test model initializes correctly"""
        assert pricing_model.model is not None
        assert pricing_model.scaler is not None
        assert pricing_model.feature_columns is not None
    
    def test_risk_score_calculation(self, pricing_model):
        """Test risk score calculation"""
        risk_score = pricing_model.calculate_risk_score(
            dark_store_id="test-node",
            city="bangalore",
            platform="blinkit",
            latitude=12.9716,
            longitude=77.5946
        )
        
        assert isinstance(risk_score, float)
        assert 0 <= risk_score <= 100
    
    def test_premium_calculation(self, pricing_model):
        """Test premium calculation"""
        weekly_premium = pricing_model.calculate_weekly_premium(
            risk_score=50.0,
            weekly_earnings=5000.0,
            platform="blinkit"
        )
        
        assert isinstance(weekly_premium, float)
        assert weekly_premium > 0
        assert weekly_premium < 5000  # Should be less than earnings
    
    def test_coverage_cap_calculation(self, pricing_model):
        """Test coverage cap calculation"""
        coverage_cap = pricing_model.calculate_coverage_cap(
            weekly_earnings=5000.0,
            risk_tier="medium"
        )
        
        assert isinstance(coverage_cap, float)
        assert coverage_cap > 0
        assert coverage_cap <= 5000  # Should not exceed weekly earnings
    
    def test_risk_tier_classification(self, pricing_model):
        """Test risk tier classification"""
        # Test different risk scores
        assert pricing_model.get_risk_tier(10.0) == "low"
        assert pricing_model.get_risk_tier(35.0) == "medium"
        assert pricing_model.get_risk_tier(75.0) == "high"
        assert pricing_model.get_risk_tier(90.0) == "critical"
    
    def test_feature_engineering(self, pricing_model):
        """Test feature engineering"""
        features = pricing_model._engineer_features(
            city="bangalore",
            platform="blinkit",
            latitude=12.9716,
            longitude=77.5946,
            historical_claims=2,
            avg_delivery_time=25.5
        )
        
        assert isinstance(features, dict)
        assert "city_encoded" in features
        assert "platform_encoded" in features
        assert "latitude" in features
        assert "longitude" in features

class TestFraudDetector:
    """Test the fraud detection model"""
    
    @pytest.fixture
    def fraud_detector(self):
        return FraudDetector()
    
    def test_model_initialization(self, fraud_detector):
        """Test model initializes correctly"""
        assert fraud_detector.model is not None
        assert fraud_detector.scaler is not None
    
    def test_fraud_score_calculation(self, fraud_detector):
        """Test fraud score calculation"""
        claim_features = {
            "claim_amount": 2500.0,
            "time_since_last_claim": 30,
            "device_fingerprint_match": True,
            "location_consistency": True,
            "claim_frequency": 2,
            "avg_claim_amount": 2000.0
        }
        
        fraud_score = fraud_detector.calculate_fraud_score(claim_features)
        
        assert isinstance(fraud_score, float)
        assert 0 <= fraud_score <= 100
    
    def test_fraud_classification(self, fraud_detector):
        """Test fraud classification"""
        # Test low risk
        low_risk_score = fraud_detector.calculate_fraud_score({
            "claim_amount": 500.0,
            "time_since_last_claim": 180,
            "device_fingerprint_match": True,
            "location_consistency": True,
            "claim_frequency": 1,
            "avg_claim_amount": 500.0
        })
        assert fraud_detector.classify_fraud(low_risk_score) == "low_risk"
        
        # Test high risk
        high_risk_score = fraud_detector.calculate_fraud_score({
            "claim_amount": 10000.0,
            "time_since_last_claim": 1,
            "device_fingerprint_match": False,
            "location_consistency": False,
            "claim_frequency": 10,
            "avg_claim_amount": 2000.0
        })
        assert fraud_detector.classify_fraud(high_risk_score) == "high_risk"
    
    def test_anomaly_detection(self, fraud_detector):
        """Test anomaly detection"""
        normal_behavior = {
            "avg_daily_deliveries": 25,
            "avg_delivery_time": 20.5,
            "avg_earnings_per_day": 750.0,
            "working_hours_per_day": 8.0
        }
        
        current_behavior = {
            "daily_deliveries": 50,  # Double normal
            "delivery_time": 15.2,
            "earnings_per_day": 1500.0,  # Double normal
            "working_hours_per_day": 8.0
        }
        
        anomaly_score = fraud_detector.detect_behavioral_anomaly(
            normal_behavior, current_behavior
        )
        
        assert isinstance(anomaly_score, float)
        assert 0 <= anomaly_score <= 100
    
    def test_coordinated_fraud_detection(self, fraud_detector):
        """Test coordinated fraud detection"""
        multiple_claims = [
            {"worker_id": f"worker_{i}", "timestamp": f"2024-01-01 10:00:00", 
             "amount": 2500.0, "location": "same_location"}
            for i in range(10)
        ]
        
        coordination_score = fraud_detector.detect_coordinated_fraud(multiple_claims)
        
        assert isinstance(coordination_score, float)
        assert 0 <= coordination_score <= 100

class TestIncomeLossPredictor:
    """Test the income loss predictor"""
    
    @pytest.fixture
    def loss_predictor(self):
        return IncomeLossPredictor()
    
    def test_model_initialization(self, loss_predictor):
        """Test model initializes correctly"""
        assert loss_predictor.model is not None
        assert loss_predictor.scaler is not None
    
    def test_income_loss_prediction(self, loss_predictor):
        """Test income loss prediction"""
        disruption_data = {
            "disruption_type": "heavy_rain",
            "duration_hours": 4.0,
            "hourly_rate": 150.0,
            "working_hours_per_day": 8.0,
            "historical_earnings": [1200, 1300, 1250, 1400, 1100],
            "day_of_week": 2,  # Tuesday
            "month": 6,  # June
            "platform": "blinkit"
        }
        
        predicted_loss = loss_predictor.predict_income_loss(disruption_data)
        
        assert isinstance(predicted_loss, float)
        assert predicted_loss >= 0
        # Should be reasonable (not more than possible daily earnings)
        assert predicted_loss <= 150.0 * 8.0
    
    def test_confidence_interval(self, loss_predictor):
        """Test confidence interval calculation"""
        disruption_data = {
            "disruption_type": "heavy_rain",
            "duration_hours": 4.0,
            "hourly_rate": 150.0,
            "working_hours_per_day": 8.0,
            "historical_earnings": [1200, 1300, 1250, 1400, 1100],
            "day_of_week": 2,
            "month": 6,
            "platform": "blinkit"
        }
        
        prediction = loss_predictor.predict_with_confidence(disruption_data)
        
        assert "predicted_loss" in prediction
        assert "lower_bound" in prediction
        assert "upper_bound" in prediction
        assert "confidence_level" in prediction
        
        # Bounds should make sense
        assert prediction["lower_bound"] <= prediction["predicted_loss"]
        assert prediction["predicted_loss"] <= prediction["upper_bound"]
    
    def test_disruption_impact_factors(self, loss_predictor):
        """Test different disruption types have different impacts"""
        base_data = {
            "duration_hours": 4.0,
            "hourly_rate": 150.0,
            "working_hours_per_day": 8.0,
            "historical_earnings": [1200, 1300, 1250, 1400, 1100],
            "day_of_week": 2,
            "month": 6,
            "platform": "blinkit"
        }
        
        # Test different disruption types
        rain_loss = loss_predictor.predict_income_loss({
            **base_data,
            "disruption_type": "heavy_rain"
        })
        
        aqi_loss = loss_predictor.predict_income_loss({
            **base_data,
            "disruption_type": "high_aqi"
        })
        
        traffic_loss = loss_predictor.predict_income_loss({
            **base_data,
            "disruption_type": "severe_traffic"
        })
        
        # All should be positive
        assert rain_loss > 0
        assert aqi_loss > 0
        assert traffic_loss > 0
        
        # They should be different (different disruption types have different impacts)
        assert len({rain_loss, aqi_loss, traffic_loss}) > 1
    
    def test_seasonal_adjustment(self, loss_predictor):
        """Test seasonal adjustment factors"""
        base_data = {
            "disruption_type": "heavy_rain",
            "duration_hours": 4.0,
            "hourly_rate": 150.0,
            "working_hours_per_day": 8.0,
            "historical_earnings": [1200, 1300, 1250, 1400, 1100],
            "day_of_week": 2,
            "platform": "blinkit"
        }
        
        # Test different months
        summer_loss = loss_predictor.predict_income_loss({
            **base_data,
            "month": 6  # June (summer)
        })
        
        winter_loss = loss_predictor.predict_income_loss({
            **base_data,
            "month": 12  # December (winter)
        })
        
        # Both should be positive
        assert summer_loss > 0
        assert winter_loss > 0
        
        # They might be different due to seasonal patterns
        # (this depends on the training data)

class TestMLModelIntegration:
    """Test integration between ML models"""
    
    def test_end_to_end_pricing_flow(self):
        """Test complete pricing flow"""
        pricing_model = PricingModel()
        
        # Calculate risk score
        risk_score = pricing_model.calculate_risk_score(
            dark_store_id="test-node",
            city="bangalore",
            platform="blinkit",
            latitude=12.9716,
            longitude=77.5946
        )
        
        # Calculate premium
        weekly_premium = pricing_model.calculate_weekly_premium(
            risk_score=risk_score,
            weekly_earnings=5000.0,
            platform="blinkit"
        )
        
        # Calculate coverage
        risk_tier = pricing_model.get_risk_tier(risk_score)
        coverage_cap = pricing_model.calculate_coverage_cap(
            weekly_earnings=5000.0,
            risk_tier=risk_tier
        )
        
        # Verify the flow makes sense
        assert 0 <= risk_score <= 100
        assert weekly_premium > 0
        assert coverage_cap > 0
        assert weekly_premium < coverage_cap  # Premium should be less than coverage
    
    def test_fraud_and_loss_prediction_integration(self):
        """Test integration between fraud detection and loss prediction"""
        fraud_detector = FraudDetector()
        loss_predictor = IncomeLossPredictor()
        
        # Simulate a claim
        claim_data = {
            "claim_amount": 2500.0,
            "disruption_duration": 4.0,
            "hourly_rate": 150.0,
            "worker_behavior": {
                "avg_daily_deliveries": 25,
                "avg_delivery_time": 20.5,
                "avg_earnings_per_day": 750.0
            }
        }
        
        # Calculate fraud score
        fraud_score = fraud_detector.calculate_fraud_score({
            "claim_amount": claim_data["claim_amount"],
            "time_since_last_claim": 30,
            "device_fingerprint_match": True,
            "location_consistency": True,
            "claim_frequency": 2,
            "avg_claim_amount": 2000.0
        })
        
        # Predict income loss
        predicted_loss = loss_predictor.predict_income_loss({
            "disruption_type": "heavy_rain",
            "duration_hours": claim_data["disruption_duration"],
            "hourly_rate": claim_data["hourly_rate"],
            "working_hours_per_day": 8.0,
            "historical_earnings": [1200, 1300, 1250, 1400, 1100],
            "day_of_week": 2,
            "month": 6,
            "platform": "blinkit"
        })
        
        # Verify integration makes sense
        assert 0 <= fraud_score <= 100
        assert predicted_loss > 0
        
        # If fraud score is high, claim should be scrutinized
        # If predicted loss is close to claim amount, it's more legitimate

if __name__ == "__main__":
    pytest.main([__file__])
