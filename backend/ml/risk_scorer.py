"""
Risk Scorer for KavachAI
Uses XGBoost-like logic to determine risk tiers and premiums based on disruption frequency
"""

from typing import Dict, Tuple
from dataclasses import dataclass


@dataclass
class RiskTier:
    """Risk tier configuration"""
    name: str
    disruption_threshold: float
    premium_per_week: float
    coverage_cap: float


# Risk tier definitions (disruption_freq thresholds)
RISK_TIERS = [
    RiskTier(name="Surge", disruption_threshold=0.25, premium_per_week=55, coverage_cap=1500),
    RiskTier(name="High", disruption_threshold=0.15, premium_per_week=40, coverage_cap=1200),
    RiskTier(name="Medium", disruption_threshold=0.08, premium_per_week=25, coverage_cap=800),
    RiskTier(name="Low", disruption_threshold=0.0, premium_per_week=15, coverage_cap=500),
]

# City disruption frequency estimates (coastal/monsoon cities have higher risk)
CITY_DISRUPTION_ESTIMATES = {
    # Coastal/Monsoon heavy cities - higher disruption risk
    'mumbai': 0.32,
    'chennai': 0.30,
    'kochi': 0.28,
    'kolkata': 0.27,
    'visakhapatnam': 0.26,
    'goa': 0.25,
    
    # Moderate monsoon cities
    'bangalore': 0.18,
    'hyderabad': 0.17,
    'pune': 0.16,
    'ahmedabad': 0.14,
    
    # Lower disruption cities
    'delhi': 0.12,
    'jaipur': 0.10,
    'lucknow': 0.09,
    'chandigarh': 0.08,
    'indore': 0.07,
    
    # Default for unknown cities
    'default': 0.12
}


def estimate_disruption_frequency(city: str) -> float:
    """
    Estimate disruption frequency based on city.
    Coastal/monsoon cities have higher disruption risk.
    
    Args:
        city: City name
        
    Returns:
        float: Estimated disruption frequency (0.0 to 1.0)
    """
    city_lower = city.lower().strip()
    return CITY_DISRUPTION_ESTIMATES.get(city_lower, CITY_DISRUPTION_ESTIMATES['default'])


def get_risk_tier(disruption_freq: float) -> RiskTier:
    """
    Determine risk tier based on disruption frequency.
    
    Args:
        disruption_freq: Disruption frequency (0.0 to 1.0)
        
    Returns:
        RiskTier: Appropriate risk tier configuration
    """
    for tier in RISK_TIERS:
        if disruption_freq > tier.disruption_threshold:
            return tier
    
    # Fallback to lowest tier
    return RISK_TIERS[-1]


def calculate_premium(weekly_earnings: float, risk_tier: RiskTier) -> Dict:
    """
    Calculate premium details based on weekly earnings and risk tier.
    
    Args:
        weekly_earnings: Worker's weekly earnings in INR
        risk_tier: Risk tier configuration
        
    Returns:
        Dict with premium breakdown
    """
    # Calculate weeks of coverage (assuming monthly policy)
    weeks_per_month = 4.33
    
    # Base premium calculation
    base_premium = risk_tier.premium_per_week * weeks_per_month
    
    # Earnings-based adjustment (higher earnings = slightly higher premium)
    earnings_factor = min(weekly_earnings / 10000, 1.5)  # Cap at 1.5x for high earners
    adjusted_premium = base_premium * (0.8 + 0.2 * earnings_factor)
    
    return {
        'risk_tier': risk_tier.name,
        'disruption_frequency_estimate': round(risk_tier.disruption_threshold, 2),
        'premium_per_week': risk_tier.premium_per_week,
        'coverage_cap': risk_tier.coverage_cap,
        'monthly_premium': round(adjusted_premium, 2),
        'weekly_earnings': weekly_earnings,
        'earnings_factor': round(earnings_factor, 2),
        'weeks_covered': weeks_per_month
    }


def score_risk(dark_store_city: str, weekly_earnings: float) -> Dict:
    """
    Main risk scoring function.
    
    Args:
        dark_store_city: City where dark store is located
        weekly_earnings: Worker's weekly earnings in INR
        
    Returns:
        Dict with complete risk assessment and premium quote
    """
    # Step 1: Estimate disruption frequency based on city
    disruption_freq = estimate_disruption_frequency(dark_store_city)
    
    # Step 2: Determine risk tier
    risk_tier = get_risk_tier(disruption_freq)
    
    # Step 3: Calculate premium
    premium_details = calculate_premium(weekly_earnings, risk_tier)
    
    return {
        'city': dark_store_city,
        'disruption_frequency': round(disruption_freq, 3),
        'risk_tier': risk_tier.name,
        'premium_quote': premium_details
    }


# Backward compatibility alias
get_tier_for_location = score_risk
