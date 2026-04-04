"""
Isolation Forest-based Fraud Detection for KavachAI
Detects coordinated fraud and behavioral anomalies in claims
"""

import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from typing import Dict, List, Tuple, Optional
import logging
from sklearn.ensemble import IsolationForest
from sklearn.preprocessing import StandardScaler
import joblib
from pathlib import Path
import hashlib

logger = logging.getLogger(__name__)


class FraudDetectionModel:
    """Isolation Forest-based fraud detection with behavioral fingerprinting"""
    
    def __init__(self, model_path: Optional[str] = None):
        self.model = None
        self.scaler = None
        self.is_trained = False
        self.feature_names = [
            # Location-based features
            'gps_accuracy_radius', 'cell_tower_delta_km', 'location_consistency_score',
            
            # Device fingerprinting
            'device_fingerprint_score', 'screen_resolution_variance', 'os_version_consistency',
            
            # Behavioral patterns
            'claim_velocity_per_minute', 'account_age_days', 'claims_per_week_ratio',
            'time_since_last_claim_hours', 'claim_hour_of_day', 'claim_day_of_week',
            
            # Platform activity
            'platform_session_active', 'recent_delivery_count', 'app_last_active_hours',
            
            # Network and timing
            'network_latency_ms', 'request_pattern_score', 'batch_claim_indicator',
            
            # Historical patterns
            'worker_avg_claim_amount', 'worker_claim_frequency', 'node_avg_claim_frequency',
            
            # Geospatial patterns
            'distance_from_dark_store_km', 'location_history_entropy', 'movement_pattern_score'
        ]
        
        if model_path and Path(model_path).exists():
            self.load_model(model_path)
        else:
            self.initialize_model()
    
    def initialize_model(self):
        """Initialize Isolation Forest model"""
        self.model = IsolationForest(
            n_estimators=100,
            max_samples='auto',
            contamination=0.1,  # Assume 10% of claims are fraudulent initially
            max_features=0.8,
            random_state=42,
            n_jobs=-1
        )
        
        self.scaler = StandardScaler()
        logger.info("Initialized Isolation Forest fraud detection model")
    
    def load_model(self, model_path: str):
        """Load pre-trained model and scaler"""
        try:
            model_data = joblib.load(model_path)
            self.model = model_data['model']
            self.scaler = model_data['scaler']
            self.is_trained = True
            logger.info(f"Loaded fraud detection model from {model_path}")
        except Exception as e:
            logger.error(f"Failed to load model: {e}")
            self.initialize_model()
    
    def save_model(self, model_path: str):
        """Save trained model and scaler"""
        try:
            if self.is_trained:
                model_data = {
                    'model': self.model,
                    'scaler': self.scaler
                }
                joblib.dump(model_data, model_path)
                logger.info(f"Saved fraud detection model to {model_path}")
        except Exception as e:
            logger.error(f"Failed to save model: {e}")
    
    def extract_behavioral_fingerprint(self, claim_data: Dict, worker_data: Dict) -> Dict:
        """Extract behavioral fingerprint for fraud detection"""
        
        # Device fingerprinting
        device_info = claim_data.get('device_info', {})
        device_fingerprint = self._generate_device_fingerprint(device_info)
        
        # Location analysis
        location_data = claim_data.get('location_data', {})
        location_score = self._analyze_location_patterns(location_data, worker_data)
        
        # Timing patterns
        timing_data = claim_data.get('timing_data', {})
        timing_score = self._analyze_timing_patterns(timing_data, worker_data)
        
        # Network analysis
        network_data = claim_data.get('network_data', {})
        network_score = self._analyze_network_patterns(network_data)
        
        return {
            'device_fingerprint': device_fingerprint,
            'location_score': location_score,
            'timing_score': timing_score,
            'network_score': network_score,
            'overall_behavioral_score': (device_fingerprint + location_score + timing_score + network_score) / 4
        }
    
    def prepare_features(self, claim_data: Dict, worker_data: Dict, 
                        node_data: Dict, recent_claims: List[Dict]) -> pd.DataFrame:
        """Prepare feature matrix for fraud detection"""
        
        # Extract behavioral fingerprint
        behavioral_fingerprint = self.extract_behavioral_fingerprint(claim_data, worker_data)
        
        # Location-based features
        gps_accuracy = claim_data.get('gps_accuracy_radius', 50)
        cell_tower_delta = claim_data.get('cell_tower_delta_km', 0.5)
        location_consistency = self._calculate_location_consistency(claim_data, worker_data)
        
        # Device fingerprinting
        device_fingerprint_score = behavioral_fingerprint['device_fingerprint']
        screen_variance = claim_data.get('screen_resolution_variance', 0)
        os_consistency = claim_data.get('os_version_consistency', 1.0)
        
        # Behavioral patterns
        claim_velocity = self._calculate_claim_velocity(recent_claims)
        account_age = worker_data.get('account_age_days', 30)
        claims_ratio = worker_data.get('total_claims', 0) / max(1, account_age / 7)  # claims per week
        time_since_last_claim = self._time_since_last_claim(worker_data.get('last_claim_date'))
        claim_hour = datetime.utcnow().hour
        claim_day = datetime.utcnow().weekday()
        
        # Platform activity
        platform_active = claim_data.get('platform_session_active', False)
        recent_deliveries = claim_data.get('recent_delivery_count', 0)
        app_last_active = claim_data.get('app_last_active_hours', 24)
        
        # Network and timing
        network_latency = claim_data.get('network_latency_ms', 100)
        request_pattern = claim_data.get('request_pattern_score', 0.5)
        batch_indicator = claim_data.get('batch_claim_indicator', 0)
        
        # Historical patterns
        worker_avg_claim = worker_data.get('avg_claim_amount', 300)
        worker_claim_freq = worker_data.get('claim_frequency', 0.1)
        node_avg_freq = node_data.get('avg_claim_frequency', 0.05)
        
        # Geospatial patterns
        distance_from_node = self._calculate_distance_from_node(
            claim_data.get('claim_latitude', 0),
            claim_data.get('claim_longitude', 0),
            node_data.get('latitude', 0),
            node_data.get('longitude', 0)
        )
        location_entropy = claim_data.get('location_history_entropy', 0.5)
        movement_score = claim_data.get('movement_pattern_score', 0.5)
        
        features = {
            'gps_accuracy_radius': gps_accuracy,
            'cell_tower_delta_km': cell_tower_delta,
            'location_consistency_score': location_consistency,
            'device_fingerprint_score': device_fingerprint_score,
            'screen_resolution_variance': screen_variance,
            'os_version_consistency': os_consistency,
            'claim_velocity_per_minute': claim_velocity,
            'account_age_days': account_age,
            'claims_per_week_ratio': claims_ratio,
            'time_since_last_claim_hours': time_since_last_claim,
            'claim_hour_of_day': claim_hour,
            'claim_day_of_week': claim_day,
            'platform_session_active': 1 if platform_active else 0,
            'recent_delivery_count': recent_deliveries,
            'app_last_active_hours': app_last_active,
            'network_latency_ms': network_latency,
            'request_pattern_score': request_pattern,
            'batch_claim_indicator': batch_indicator,
            'worker_avg_claim_amount': worker_avg_claim,
            'worker_claim_frequency': worker_claim_freq,
            'node_avg_claim_frequency': node_avg_freq,
            'distance_from_dark_store_km': distance_from_node,
            'location_history_entropy': location_entropy,
            'movement_pattern_score': movement_score
        }
        
        # Ensure all features are present
        for feature in self.feature_names:
            if feature not in features:
                features[feature] = 0
        
        return pd.DataFrame([features])
    
    def detect_fraud(self, claim_data: Dict, worker_data: Dict, 
                    node_data: Dict, recent_claims: List[Dict]) -> Dict:
        """Detect fraud in a claim and return detailed analysis"""
        
        try:
            # Prepare features
            X = self.prepare_features(claim_data, worker_data, node_data, recent_claims)
            
            # Scale features
            if self.is_trained:
                X_scaled = self.scaler.transform(X)
            else:
                X_scaled = X.values
            
            # Get fraud score (negative score = anomaly, positive = normal)
            fraud_score_raw = self.model.decision_function(X_scaled)[0]
            fraud_prediction = self.model.predict(X_scaled)[0]
            
            # Convert to 0-100 fraud score (higher = more suspicious)
            fraud_score = max(0, min(100, (1 - fraud_score_raw) * 50))
            
            # Analyze specific fraud indicators
            fraud_indicators = self._analyze_fraud_indicators(
                claim_data, worker_data, node_data, recent_claims
            )
            
            # Syndicate detection
            syndicate_risk = self._detect_syndicate_patterns(
                claim_data, recent_claims
            )
            
            # Determine processing tier
            processing_tier = self._determine_processing_tier(
                fraud_score, fraud_indicators, syndicate_risk
            )
            
            return {
                'fraud_score': float(fraud_score),
                'is_fraudulent': fraud_prediction == -1,
                'processing_tier': processing_tier,
                'confidence': float(abs(fraud_score_raw)),
                'fraud_indicators': fraud_indicators,
                'syndicate_risk_score': syndicate_risk,
                'behavioral_fingerprint': self.extract_behavioral_fingerprint(claim_data, worker_data),
                'recommendation': self._generate_recommendation(fraud_score, processing_tier),
                'feature_importance': self._get_feature_importance(X)
            }
            
        except Exception as e:
            logger.error(f"Fraud detection failed: {e}")
            return self._fallback_fraud_analysis(claim_data, worker_data)
    
    def _analyze_fraud_indicators(self, claim_data: Dict, worker_data: Dict, 
                                 node_data: Dict, recent_claims: List[Dict]) -> Dict:
        """Analyze specific fraud indicators"""
        
        indicators = {}
        
        # GPS accuracy anomaly
        gps_accuracy = claim_data.get('gps_accuracy_radius', 50)
        indicators['gps_too_precise'] = gps_accuracy < 5  # Too precise suggests spoofing
        indicators['gps_too_imprecise'] = gps_accuracy > 100  # Too imprecise suggests fake location
        
        # Account age risk
        account_age = worker_data.get('account_age_days', 30)
        indicators['new_account'] = account_age < 14
        indicators['very_new_account'] = account_age < 7
        
        # Claim velocity risk
        recent_claim_count = len([c for c in recent_claims if 
                                 (datetime.utcnow() - c.get('created_at', datetime.utcnow())).days <= 1])
        indicators['high_claim_velocity'] = recent_claim_count > 3
        indicators['excessive_claim_velocity'] = recent_claim_count > 10
        
        # Location consistency
        worker_lat = worker_data.get('current_latitude')
        worker_lon = worker_data.get('current_longitude')
        claim_lat = claim_data.get('claim_latitude')
        claim_lon = claim_data.get('claim_longitude')
        
        if all([worker_lat, worker_lon, claim_lat, claim_lon]):
            distance = self._calculate_distance_from_node(worker_lat, worker_lon, claim_lat, claim_lon)
            indicators['location_inconsistent'] = distance > 50  # 50km away from usual location
        
        # Platform activity
        indicators['no_platform_activity'] = not claim_data.get('platform_session_active', False)
        indicators['app_inactive'] = claim_data.get('app_last_active_hours', 0) > 24
        
        # Network patterns
        network_latency = claim_data.get('network_latency_ms', 100)
        indicators['suspicious_latency'] = network_latency < 20  # Too fast suggests VPN/proxy
        
        return indicators
    
    def _detect_syndicate_patterns(self, claim_data: Dict, recent_claims: List[Dict]) -> float:
        """Detect potential syndicate fraud patterns"""
        
        syndicate_score = 0.0
        
        # Check for batch claims from same area
        recent_hour_claims = [c for c in recent_claims if 
                            (datetime.utcnow() - c.get('created_at', datetime.utcnow())).seconds <= 3600]
        
        if len(recent_hour_claims) > 12:
            syndicate_score += 30
        
        # Check for similar device fingerprints
        current_fingerprint = claim_data.get('device_fingerprint', '')
        similar_fingerprints = len([c for c in recent_hour_claims 
                                   if c.get('device_fingerprint', '') == current_fingerprint])
        
        if similar_fingerprints > 8:
            syndicate_score += 25
        
        # Check for new accounts clustering
        new_account_claims = len([c for c in recent_hour_claims 
                                if c.get('account_age_days', 0) < 14])
        
        if new_account_claims > len(recent_hour_claims) * 0.6:
            syndicate_score += 20
        
        # Check for identical timing patterns
        current_time = datetime.utcnow().replace(second=0, microsecond=0)
        same_time_claims = len([c for c in recent_hour_claims 
                              if c.get('created_at', datetime.utcnow()).replace(second=0, microsecond=0) == current_time])
        
        if same_time_claims > 5:
            syndicate_score += 15
        
        return min(100, syndicate_score)
    
    def _determine_processing_tier(self, fraud_score: float, 
                                  fraud_indicators: Dict, syndicate_risk: float) -> str:
        """Determine claim processing tier based on fraud analysis"""
        
        # High fraud indicators
        high_risk_indicators = sum([
            fraud_indicators.get('gps_too_precise', False),
            fraud_indicators.get('very_new_account', False),
            fraud_indicators.get('excessive_claim_velocity', False),
            fraud_indicators.get('location_inconsistent', False)
        ])
        
        # Auto-approve tier
        if (fraud_score < 30 and 
            high_risk_indicators == 0 and 
            syndicate_risk < 30):
            return "auto"
        
        # Soft hold tier
        elif (fraud_score < 60 and 
              high_risk_indicators <= 1 and 
              syndicate_risk < 50):
            return "hold"
        
        # Manual review tier
        else:
            return "manual"
    
    def _generate_recommendation(self, fraud_score: float, processing_tier: str) -> str:
        """Generate processing recommendation"""
        
        if processing_tier == "auto":
            return "Auto-approve claim - low fraud risk"
        elif processing_tier == "hold":
            return "Place claim on 2-hour soft hold for corroboration"
        else:
            return "Route to manual review - high fraud risk detected"
    
    def _get_feature_importance(self, features: pd.DataFrame) -> Dict:
        """Get feature importance for explainability"""
        
        if not self.is_trained:
            return {}
        
        try:
            # For Isolation Forest, we can use feature contribution to anomaly score
            # This is a simplified version
            feature_contributions = {}
            
            for feature in self.feature_names:
                if feature in features.columns:
                    value = features[feature].iloc[0]
                    # Simple contribution based on deviation from mean
                    contribution = abs(value - features[feature].mean())
                    feature_contributions[feature] = float(contribution)
            
            # Normalize contributions
            total = sum(feature_contributions.values())
            if total > 0:
                feature_contributions = {k: v/total for k, v in feature_contributions.items()}
            
            return feature_contributions
            
        except Exception as e:
            logger.error(f"Feature importance calculation failed: {e}")
            return {}
    
    def _generate_device_fingerprint(self, device_info: Dict) -> float:
        """Generate device fingerprint score"""
        
        fingerprint_elements = [
            device_info.get('user_agent', ''),
            str(device_info.get('screen_width', 0)),
            str(device_info.get('screen_height', 0)),
            device_info.get('os_version', ''),
            device_info.get('browser_version', ''),
            device_info.get('timezone', '')
        ]
        
        fingerprint_string = '|'.join(fingerprint_elements)
        fingerprint_hash = hashlib.md5(fingerprint_string.encode()).hexdigest()
        
        # Return a normalized score based on fingerprint uniqueness
        return float(int(fingerprint_hash[:8], 16)) / 4294967295
    
    def _analyze_location_patterns(self, location_data: Dict, worker_data: Dict) -> float:
        """Analyze location patterns for consistency"""
        
        # Simple location consistency score
        worker_lat = worker_data.get('current_latitude', 0)
        worker_lon = worker_data.get('current_longitude', 0)
        claim_lat = location_data.get('latitude', 0)
        claim_lon = location_data.get('longitude', 0)
        
        if worker_lat and worker_lon and claim_lat and claim_lon:
            distance = self._calculate_distance_from_node(worker_lat, worker_lon, claim_lat, claim_lon)
            # Lower distance = higher consistency score
            return max(0, 1 - distance / 100)
        
        return 0.5  # Neutral score if location data missing
    
    def _analyze_timing_patterns(self, timing_data: Dict, worker_data: Dict) -> float:
        """Analyze timing patterns for anomalies"""
        
        # Check if claim timing is consistent with worker patterns
        current_hour = datetime.utcnow().hour
        worker_active_hours = worker_data.get('active_hours', list(range(8, 22)))  # Default 8 AM - 10 PM
        
        if current_hour in worker_active_hours:
            return 0.8  # High consistency
        else:
            return 0.3  # Low consistency
    
    def _analyze_network_patterns(self, network_data: Dict) -> float:
        """Analyze network patterns for suspicious activity"""
        
        latency = network_data.get('latency_ms', 100)
        
        # Very low latency might indicate VPN/proxy
        if latency < 20:
            return 0.2  # Suspicious
        elif latency > 500:
            return 0.4  # Poor connection but not necessarily suspicious
        else:
            return 0.8  # Normal
    
    def _calculate_claim_velocity(self, recent_claims: List[Dict]) -> float:
        """Calculate claim velocity (claims per minute)"""
        
        if not recent_claims:
            return 0.0
        
        # Count claims in last hour
        one_hour_ago = datetime.utcnow() - timedelta(hours=1)
        recent_hour_claims = [c for c in recent_claims if c.get('created_at', datetime.utcnow()) > one_hour_ago]
        
        return len(recent_hour_claims) / 60.0  # claims per minute
    
    def _time_since_last_claim(self, last_claim_date: Optional[datetime]) -> float:
        """Calculate hours since last claim"""
        
        if not last_claim_date:
            return 8760.0  # 1 year in hours (no previous claim)
        
        return (datetime.utcnow() - last_claim_date).total_seconds() / 3600
    
    def _calculate_distance_from_node(self, lat1: float, lon1: float, 
                                    lat2: float, lon2: float) -> float:
        """Calculate distance between two coordinates in km"""
        
        from math import radians, cos, sin, asin, sqrt
        
        # Convert decimal degrees to radians
        lat1, lon1, lat2, lon2 = map(radians, [lat1, lon1, lat2, lon2])
        
        # Haversine formula
        dlat = lat2 - lat1
        dlon = lon2 - lon1
        a = sin(dlat/2)**2 + cos(lat1) * cos(lat2) * sin(dlon/2)**2
        c = 2 * asin(sqrt(a))
        
        # Radius of earth in kilometers
        r = 6371
        
        return c * r
    
    def _calculate_location_consistency(self, claim_data: Dict, worker_data: Dict) -> float:
        """Calculate location consistency score"""
        
        worker_lat = worker_data.get('current_latitude')
        worker_lon = worker_data.get('current_longitude')
        claim_lat = claim_data.get('claim_latitude')
        claim_lon = claim_data.get('claim_longitude')
        
        if all([worker_lat, worker_lon, claim_lat, claim_lon]):
            distance = self._calculate_distance_from_node(worker_lat, worker_lon, claim_lat, claim_lon)
            # Consistency score decreases with distance
            return max(0, 1 - distance / 50)  # 50km threshold
        
        return 0.5  # Neutral if data missing
    
    def _fallback_fraud_analysis(self, claim_data: Dict, worker_data: Dict) -> Dict:
        """Fallback fraud analysis when model is unavailable"""
        
        # Simple rule-based analysis
        risk_score = 0.0
        
        # New account risk
        account_age = worker_data.get('account_age_days', 30)
        if account_age < 7:
            risk_score += 30
        elif account_age < 30:
            risk_score += 15
        
        # GPS precision risk
        gps_accuracy = claim_data.get('gps_accuracy_radius', 50)
        if gps_accuracy < 5:
            risk_score += 25
        
        # Platform activity risk
        if not claim_data.get('platform_session_active', False):
            risk_score += 20
        
        return {
            'fraud_score': min(100, risk_score),
            'is_fraudulent': risk_score > 50,
            'processing_tier': 'manual' if risk_score > 60 else 'auto',
            'confidence': 0.5,
            'fraud_indicators': {},
            'syndicate_risk_score': 0.0,
            'behavioral_fingerprint': {'overall_behavioral_score': 0.5},
            'recommendation': 'Basic rule-based analysis - model unavailable',
            'feature_importance': {},
            'method': 'fallback_analysis'
        }
    
    def train_model(self, training_data: pd.DataFrame, target_column: str = 'is_fraud'):
        """Train the Isolation Forest model"""
        try:
            X = training_data[self.feature_names]
            
            # Scale features
            X_scaled = self.scaler.fit_transform(X)
            
            # Train model
            self.model.fit(X_scaled)
            self.is_trained = True
            
            logger.info("Successfully trained fraud detection model")
            
        except Exception as e:
            logger.error(f"Model training failed: {e}")
            raise


# Singleton instance for global use
fraud_detection_model = FraudDetectionModel()
