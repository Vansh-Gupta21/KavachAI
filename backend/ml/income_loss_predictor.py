"""
Meta Prophet-based Income Loss Estimation for KavachAI
Predicts financial impact of disruptions on gig worker earnings
"""

import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from typing import Dict, List, Tuple, Optional
import logging
from prophet import Prophet
import joblib
from pathlib import Path

logger = logging.getLogger(__name__)


class IncomeLossPredictor:
    """Prophet-based income loss estimation model"""
    
    def __init__(self, model_path: Optional[str] = None):
        self.model = None
        self.is_trained = False
        
        if model_path and Path(model_path).exists():
            self.load_model(model_path)
        else:
            self.initialize_model()
    
    def initialize_model(self):
        """Initialize Prophet model with Indian gig economy seasonality"""
        self.model = Prophet(
            yearly_seasonality=True,
            weekly_seasonality=True,
            daily_seasonality=False,  # Daily patterns not relevant for weekly policies
            changepoint_prior_scale=0.05,  # Less flexible to avoid overfitting
            seasonality_prior_scale=10.0,  # Strong seasonality for Indian climate
            holidays_prior_scale=15.0,  # Strong holiday effects
            seasonality_mode='multiplicative'  # Seasonal effects scale with base earnings
        )
        
        # Add Indian-specific seasonalities
        self.model.add_seasonality(
            name='monsoon',
            period=365.25,
            fourier_order=3,
            prior_scale=20.0
        )
        
        self.model.add_seasonality(
            name='summer_heat',
            period=365.25,
            fourier_order=2,
            prior_scale=15.0
        )
        
        self.model.add_seasonality(
            name='winter_pollution',
            period=365.25,
            fourier_order=2,
            prior_scale=12.0
        )
        
        # Add day-of-week seasonality (weekend vs weekday effects)
        self.model.add_seasonality(
            name='weekday_pattern',
            period=7,
            fourier_order=3,
            prior_scale=8.0
        )
        
        logger.info("Initialized Prophet income loss predictor")
    
    def load_model(self, model_path: str):
        """Load pre-trained Prophet model"""
        try:
            self.model = joblib.load(model_path)
            self.is_trained = True
            logger.info(f"Loaded income loss model from {model_path}")
        except Exception as e:
            logger.error(f"Failed to load model: {e}")
            self.initialize_model()
    
    def save_model(self, model_path: str):
        """Save trained Prophet model"""
        try:
            if self.is_trained:
                joblib.dump(self.model, model_path)
                logger.info(f"Saved income loss model to {model_path}")
        except Exception as e:
            logger.error(f"Failed to save model: {e}")
    
    def prepare_training_data(self, historical_earnings: List[Dict]) -> pd.DataFrame:
        """Prepare historical earnings data for Prophet training"""
        
        training_data = []
        for record in historical_earnings:
            # Prophet expects columns: ds (datetime) and y (value)
            training_data.append({
                'ds': pd.to_datetime(record['date']),
                'y': record['daily_earnings'],
                'disruption_hours': record.get('disruption_hours', 0),
                'trigger_type': record.get('trigger_type', 'none'),
                'day_of_week': pd.to_datetime(record['date']).dayofweek,
                'month': pd.to_datetime(record['date']).month,
                'is_weekend': pd.to_datetime(record['date']).dayofweek >= 5
            })
        
        return pd.DataFrame(training_data)
    
    def train_model(self, historical_data: pd.DataFrame):
        """Train Prophet model with historical earnings data"""
        try:
            # Prepare data for Prophet
            prophet_data = historical_data[['ds', 'y']].copy()
            
            # Add custom regressors
            if 'disruption_hours' in historical_data.columns:
                prophet_data['disruption_hours'] = historical_data['disruption_hours']
                self.model.add_regressor('disruption_hours')
            
            if 'day_of_week' in historical_data.columns:
                prophet_data['day_of_week'] = historical_data['day_of_week']
                self.model.add_regressor('day_of_week')
            
            # Fit the model
            self.model.fit(prophet_data)
            self.is_trained = True
            
            logger.info("Successfully trained income loss predictor")
            
        except Exception as e:
            logger.error(f"Model training failed: {e}")
            raise
    
    def predict_income_loss(self, 
                           worker_hourly_rate: float,
                           disruption_duration_minutes: int,
                           trigger_type: str,
                           start_time: datetime,
                           worker_data: Dict,
                           node_data: Dict) -> Dict:
        """Predict income loss for a specific disruption event"""
        
        if not self.is_trained:
            # Fallback to simple calculation if model not trained
            return self._fallback_calculation(
                worker_hourly_rate, disruption_duration_minutes, trigger_type
            )
        
        try:
            # Create prediction dataframe for disruption period
            disruption_hours = disruption_duration_minutes / 60.0
            prediction_periods = max(1, int(disruption_hours))  # At least 1 hour
            
            # Generate future dataframe for the disruption period
            future = self.model.make_future_dataframe(
                periods=prediction_periods,
                freq='H',  # Hourly predictions
                include_history=False
            )
            
            # Add regressors for prediction
            future['disruption_hours'] = disruption_hours
            future['day_of_week'] = start_time.dayofweek
            
            # Make prediction
            forecast = self.model.predict(future)
            
            # Calculate expected earnings vs actual during disruption
            expected_earnings = forecast['yhat'].sum()
            actual_earnings = 0  # No earnings during disruption
            
            income_loss = max(0, expected_earnings - actual_earnings)
            
            # Apply trigger-specific adjustments
            loss_multiplier = self._get_trigger_multiplier(trigger_type)
            adjusted_loss = income_loss * loss_multiplier
            
            # Apply worker-specific adjustments
            experience_factor = self._get_experience_factor(worker_data.get('account_age_days', 30))
            final_loss = adjusted_loss * experience_factor
            
            return {
                'predicted_loss': float(final_loss),
                'expected_earnings': float(expected_earnings),
                'disruption_hours': disruption_hours,
                'trigger_type': trigger_type,
                'confidence_interval': {
                    'lower': float(forecast['yhat_lower'].sum()),
                    'upper': float(forecast['yhat_upper'].sum())
                },
                'calculation_factors': {
                    'base_hourly_rate': worker_hourly_rate,
                    'trigger_multiplier': loss_multiplier,
                    'experience_factor': experience_factor,
                    'seasonal_adjustment': self._get_seasonal_adjustment(start_time)
                }
            }
            
        except Exception as e:
            logger.error(f"Income loss prediction failed: {e}")
            return self._fallback_calculation(
                worker_hourly_rate, disruption_duration_minutes, trigger_type
            )
    
    def _fallback_calculation(self, hourly_rate: float, duration_minutes: int, trigger_type: str) -> Dict:
        """Simple fallback calculation when Prophet model is unavailable"""
        
        disruption_hours = duration_minutes / 60.0
        base_loss = hourly_rate * disruption_hours
        
        # Apply trigger-specific multipliers
        loss_multiplier = self._get_trigger_multiplier(trigger_type)
        adjusted_loss = base_loss * loss_multiplier
        
        return {
            'predicted_loss': float(adjusted_loss),
            'expected_earnings': float(base_loss),
            'disruption_hours': disruption_hours,
            'trigger_type': trigger_type,
            'confidence_interval': {
                'lower': float(adjusted_loss * 0.8),
                'upper': float(adjusted_loss * 1.2)
            },
            'calculation_factors': {
                'base_hourly_rate': hourly_rate,
                'trigger_multiplier': loss_multiplier,
                'experience_factor': 1.0,
                'seasonal_adjustment': 1.0,
                'method': 'fallback_calculation'
            }
        }
    
    def _get_trigger_multiplier(self, trigger_type: str) -> float:
        """Get income loss multiplier for different trigger types"""
        
        multipliers = {
            'heavy_rainfall': 1.2,      # Rain reduces visibility and speed
            'extreme_heat': 1.3,        # Heat causes fatigue and breaks
            'severe_pollution': 1.15,   # Pollution reduces delivery capacity
            'traffic_gridlock': 1.4,     # Traffic severely impacts delivery time
            'civic_disruption': 1.5,     # Bandhs/civil unrest cause complete stoppage
            'platform_shutdown': 1.6     # Platform issues prevent all work
        }
        
        return multipliers.get(trigger_type, 1.0)
    
    def _get_experience_factor(self, account_age_days: int) -> float:
        """Adjust loss based on worker experience"""
        
        if account_age_days < 30:
            return 0.9  # New workers might earn less
        elif account_age_days < 90:
            return 0.95
        elif account_age_days > 365:
            return 1.1  # Experienced workers earn more
        return 1.0
    
    def _get_seasonal_adjustment(self, date_time: datetime) -> float:
        """Get seasonal earnings adjustment"""
        
        month = date_time.month
        hour = date_time.hour
        
        # Seasonal factors
        if month in [11, 12, 1, 2]:  # Winter - higher demand
            seasonal_factor = 1.1
        elif month in [6, 7, 8, 9]:  # Monsoon - variable demand
            seasonal_factor = 0.95
        elif month in [4, 5]:  # Summer - moderate demand
            seasonal_factor = 1.05
        else:
            seasonal_factor = 1.0
        
        # Time of day factors
        if 11 <= hour <= 14:  # Lunch peak
            time_factor = 1.2
        elif 19 <= hour <= 22:  # Dinner peak
            time_factor = 1.3
        elif 6 <= hour <= 10:  # Breakfast
            time_factor = 1.1
        else:  # Late night/early morning
            time_factor = 0.8
        
        return seasonal_factor * time_factor
    
    def predict_weekly_disruption_probability(self, node_data: Dict, 
                                            forecast_days: int = 7) -> Dict:
        """Predict probability of disruptions in the next week"""
        
        if not self.is_trained:
            return self._fallback_disruption_forecast(node_data, forecast_days)
        
        try:
            # Create future dataframe for next week
            future_dates = pd.date_range(
                start=datetime.utcnow(),
                periods=forecast_days * 24,  # Hourly predictions
                freq='H'
            )
            
            future = pd.DataFrame({'ds': future_dates})
            
            # Add basic regressors
            future['day_of_week'] = future['ds'].dt.dayofweek
            future['disruption_hours'] = 0  # No disruption in forecast
            
            # Make prediction
            forecast = self.model.predict(future)
            
            # Calculate disruption probability based on volatility
            forecast_std = forecast['yhat'].std()
            forecast_mean = forecast['yhat'].mean()
            
            # Higher volatility indicates higher disruption risk
            volatility_score = min(1.0, forecast_std / (forecast_mean + 1))
            
            # Adjust for node-specific risk
            node_risk_factor = node_data.get('node_risk_score', 50) / 100
            
            disruption_probability = volatility_score * node_risk_factor
            
            return {
                'weekly_disruption_probability': float(disruption_probability),
                'forecast_volatility': float(volatility_score),
                'node_risk_contribution': float(node_risk_factor),
                'daily_breakdown': self._calculate_daily_probabilities(forecast),
                'risk_factors': {
                    'historical_volatility': float(volatility_score),
                    'node_risk_score': node_data.get('node_risk_score', 50),
                    'seasonal_factor': self._get_seasonal_disruption_factor()
                }
            }
            
        except Exception as e:
            logger.error(f"Weekly disruption prediction failed: {e}")
            return self._fallback_disruption_forecast(node_data, forecast_days)
    
    def _fallback_disruption_forecast(self, node_data: Dict, days: int) -> Dict:
        """Simple disruption probability fallback"""
        
        base_probability = node_data.get('disruption_frequency', 0.12)  # 12% average
        
        # Seasonal adjustments
        month = datetime.utcnow().month
        if month in [7, 8, 9]:  # Monsoon
            seasonal_factor = 1.5
        elif month in [4, 5]:  # Summer
            seasonal_factor = 1.2
        elif month in [11, 12, 1, 2]:  # Winter pollution
            seasonal_factor = 1.3
        else:
            seasonal_factor = 1.0
        
        adjusted_probability = min(0.8, base_probability * seasonal_factor)
        
        return {
            'weekly_disruption_probability': float(adjusted_probability),
            'forecast_volatility': 0.3,
            'node_risk_contribution': node_data.get('node_risk_score', 50) / 100,
            'daily_breakdown': [adjusted_probability] * days,
            'risk_factors': {
                'historical_volatility': 0.3,
                'node_risk_score': node_data.get('node_risk_score', 50),
                'seasonal_factor': seasonal_factor,
                'method': 'fallback_forecast'
            }
        }
    
    def _calculate_daily_probabilities(self, forecast: pd.DataFrame) -> List[float]:
        """Calculate daily disruption probabilities from hourly forecast"""
        
        daily_probs = []
        for day in range(7):
            day_start = day * 24
            day_end = (day + 1) * 24
            day_forecast = forecast.iloc[day_start:day_end]
            
            # Calculate daily volatility
            day_std = day_forecast['yhat'].std()
            day_mean = day_forecast['yhat'].mean()
            
            daily_prob = min(1.0, day_std / (day_mean + 1))
            daily_probs.append(float(daily_prob))
        
        return daily_probs
    
    def _get_seasonal_disruption_factor(self) -> float:
        """Get seasonal disruption probability factor"""
        month = datetime.utcnow().month
        if month in [7, 8, 9]:
            return 1.5  # Monsoon season
        elif month in [4, 5]:
            return 1.2  # Summer heat
        elif month in [11, 12, 1, 2]:
            return 1.3  # Winter pollution
        return 1.0


# Singleton instance for global use
income_loss_predictor = IncomeLossPredictor()
