"""
Gemini Service for KavachAI
Uses Google Generative AI SDK for generating payout explanations and fraud summaries
"""

import asyncio
import json
import logging
import time
from typing import Optional

import google.generativeai as genai

from config import settings
from models import Claim, Worker

# Configure Gemini API
genai.configure(api_key=settings.GEMINI_API_KEY)

# Model configuration - using gemini-1.5-flash only
MODEL_NAME = "gemini-1.5-flash"

# Semaphore to limit concurrent calls to 8
_semaphore = asyncio.Semaphore(8)

# City to language mapping
CITY_LANGUAGE_MAP = {
    'bangalore': 'Kannada',
    'chennai': 'Tamil',
    'delhi': 'Hindi',
    'mumbai': 'Hindi',
    'hyderabad': 'Telugu'
}


def _get_language_for_city(city: str) -> str:
    """Get language based on city name, default to Hindi"""
    city_lower = city.lower().strip()
    return CITY_LANGUAGE_MAP.get(city_lower, 'Hindi')


async def generate_payout_explanation(claim: Claim, worker: Worker) -> str:
    """
    Generate a payout notification message in the appropriate language.
    
    Args:
        claim: The claim object
        worker: The worker who will receive the payout
        
    Returns:
        str: Generated payout message or fallback message
    """
    async with _semaphore:
        start_time = time.time()
        
        # Get worker's city and determine language
        city = worker.profile_data.get('city', 'delhi') if worker.profile_data else 'delhi'
        language = _get_language_for_city(city)
        
        # Get claim data
        claim_data = claim.claim_data or {}
        trigger_type = claim_data.get('trigger_type', 'disruption')
        payout_amount = claim.settled_amount or claim.claimed_amount or 0
        
        # Build prompt
        prompt = (
            f"You are KavachAI, a friendly insurance assistant. "
            f"Write a payout notification (2-3 sentences max) in {language}. "
            f"A {trigger_type} disruption was detected near the worker's delivery zone. "
            f"They will receive Rs {payout_amount} in their UPI account within 10 minutes. "
            f"Be warm and simple. No insurance jargon."
        )
        
        input_length = len(prompt)
        
        try:
            # Initialize model
            model = genai.GenerativeModel(MODEL_NAME)
            
            # Generate content
            response = await model.generate_content_async(prompt)
            
            # Calculate latency
            latency = time.time() - start_time
            
            # Log the call
            logging.info(
                f"Gemini API Call - Model: {MODEL_NAME}, "
                f"Function: generate_payout_explanation, "
                f"Input Length: {input_length}, "
                f"Latency: {latency:.3f}s, "
                f"Language: {language}"
            )
            
            # Extract text from response
            if response and response.text:
                return response.text.strip()
            else:
                raise ValueError("Empty response from Gemini API")
                
        except Exception as e:
            latency = time.time() - start_time
            logging.error(
                f"Gemini API Error - Model: {MODEL_NAME}, "
                f"Function: generate_payout_explanation, "
                f"Input Length: {input_length}, "
                f"Latency: {latency:.3f}s, "
                f"Error: {str(e)}"
            )
            
            # Fallback message in Hindi
            fallback = f"KavachAI: Disruption detected. Rs {payout_amount} aapke UPI mein 10 minute mein aayega."
            return fallback


async def generate_fraud_summary(claim: Claim) -> str:
    """
    Generate a fraud analysis summary based on claim fraud signals.
    
    Args:
        claim: The claim object with fraud_signals
        
    Returns:
        str: Generated fraud summary or fallback message
    """
    async with _semaphore:
        start_time = time.time()
        
        # Get fraud signals
        fraud_signals = claim.fraud_indicators or {}
        
        # Build prompt
        prompt = (
            f"You are a fraud analyst for KavachAI insurance. "
            f"In under 80 words, explain why this claim was flagged based on these signals: "
            f"{json.dumps(fraud_signals, indent=2)}. "
            f"State risk level (High/Medium/Low) and recommended action."
        )
        
        input_length = len(prompt)
        
        try:
            # Initialize model
            model = genai.GenerativeModel(MODEL_NAME)
            
            # Generate content
            response = await model.generate_content_async(prompt)
            
            # Calculate latency
            latency = time.time() - start_time
            
            # Log the call
            logging.info(
                f"Gemini API Call - Model: {MODEL_NAME}, "
                f"Function: generate_fraud_summary, "
                f"Input Length: {input_length}, "
                f"Latency: {latency:.3f}s"
            )
            
            # Extract text from response
            if response and response.text:
                return response.text.strip()
            else:
                raise ValueError("Empty response from Gemini API")
                
        except Exception as e:
            latency = time.time() - start_time
            logging.error(
                f"Gemini API Error - Model: {MODEL_NAME}, "
                f"Function: generate_fraud_summary, "
                f"Input Length: {input_length}, "
                f"Latency: {latency:.3f}s, "
                f"Error: {str(e)}"
            )
            
            # Fallback message
            score = fraud_signals.get('final_score', 0)
            fallback = (
                f"Fraud Analysis (Score: {score:.2f}): "
                f"Risk Level: {'High' if score < 0.5 else 'Medium' if score < 0.85 else 'Low'}. "
                f"Recommended Action: {'Manual review required' if score < 0.5 else 'Proceed with standard verification' if score < 0.85 else 'Auto-approve eligible'}."
            )
            return fallback
