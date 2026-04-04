"""
External API Integrations for Real-Time Signal Data
Weather, AQI, Traffic, News, and Platform Webhooks
"""

import httpx
import asyncio
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple
import logging
from urllib.parse import urlencode

from config import settings
from models import SignalReading, SignalType, SignalSeverity, DarkStore

logger = logging.getLogger(__name__)


class WeatherIntegration:
    """Open-Meteo Weather API Integration"""
    
    BASE_URL = "https://api.open-meteo.com/v1"
    
    def __init__(self):
        self.client = httpx.AsyncClient(timeout=30.0)
    
    async def get_current_weather(self, latitude: float, longitude: float) -> Dict:
        """Get current weather data for coordinates"""
        
        try:
            params = {
                "latitude": latitude,
                "longitude": longitude,
                "current": "temperature_2m,relativehumidity_2m,precipitation,windspeed_10m",
                "forecast_minutes": 60,
                "timezone": "auto"
            }
            
            response = await self.client.get(f"{self.BASE_URL}/forecast", params=params)
            response.raise_for_status()
            
            data = response.json()
            current = data.get("current", {})
            forecast = data.get("forecast", {})
            
            # Calculate rainfall rate (mm/hr) from precipitation data
            precipitation = current.get("precipitation", 0)
            rainfall_mm_per_hour = precipitation * 60  # Convert to mm/hr
            
            return {
                "temperature_celsius": current.get("temperature_2m"),
                "humidity_percent": current.get("relativehumidity_2m"),
                "rainfall_mm_per_hour": rainfall_mm_per_hour,
                "wind_speed_kmh": current.get("windspeed_10m"),
                "raw_data": data
            }
            
        except Exception as e:
            logger.error(f"Weather API call failed: {e}")
            return {}
    
    async def create_signal_reading(self, dark_store: DarkStore) -> Optional[SignalReading]:
        """Create weather signal reading for dark store"""
        
        try:
            weather_data = await self.get_current_weather(
                dark_store.latitude, dark_store.longitude
            )
            
            if not weather_data:
                return None
            
            # Determine severity based on conditions
            severity = SignalSeverity.LOW
            rainfall = weather_data.get("rainfall_mm_per_hour", 0)
            temperature = weather_data.get("temperature_celsius", 20)
            
            if rainfall > 40 or temperature > 45:
                severity = SignalSeverity.CRITICAL
            elif rainfall > 20 or temperature > 35:
                severity = SignalSeverity.HIGH
            elif rainfall > 10 or temperature > 30:
                severity = SignalSeverity.MEDIUM
            
            signal = SignalReading(
                signal_id=SignalReading.generate_signal_id(
                    "weather", dark_store.id, datetime.utcnow()
                ),
                signal_type=SignalType.WEATHER,
                source="open_meteo",
                dark_store_id=dark_store.id,
                latitude=dark_store.latitude,
                longitude=dark_store.longitude,
                rainfall_mm_per_hour=weather_data.get("rainfall_mm_per_hour"),
                temperature_celsius=weather_data.get("temperature_celsius"),
                humidity_percent=weather_data.get("humidity_percent"),
                wind_speed_kmh=weather_data.get("wind_speed_kmh"),
                severity=severity,
                confidence_score=0.9,  # Open-Meteo is reliable
                signal_timestamp=datetime.utcnow(),
                expires_at=datetime.utcnow() + timedelta(minutes=5),  # 5-minute TTL
                raw_data=weather_data
            )
            
            return signal
            
        except Exception as e:
            logger.error(f"Failed to create weather signal: {e}")
            return None
    
    async def close(self):
        await self.client.aclose()


class AQIIntegration:
    """World Air Quality Index API Integration"""
    
    BASE_URL = "https://api.waqi.info/feed"
    
    def __init__(self):
        self.client = httpx.AsyncClient(timeout=30.0)
        self.api_token = settings.WAQI_TOKEN
    
    async def get_current_aqi(self, latitude: float, longitude: float) -> Dict:
        """Get current AQI data for coordinates"""
        
        try:
            params = {
                "token": self.api_token
            }
            
            # WAQI uses lat;lon format
            coordinates = f"{latitude:.3f};{longitude:.3f}"
            url = f"{self.BASE_URL}/{coordinates}"
            
            response = await self.client.get(url, params=params)
            response.raise_for_status()
            
            data = response.json()
            
            if data.get("status") != "ok":
                logger.error(f"AQI API error: {data}")
                return {}
            
            station_data = data.get("data", {})
            aqi = station_data.get("aqi", 0)
            iaqi = station_data.get("iaqi", {})
            
            return {
                "aqi_value": aqi,
                "pm25_level": iaqi.get("pm25", {}).get("v", 0),
                "pm10_level": iaqi.get("pm10", {}).get("v", 0),
                "no2_level": iaqi.get("no2", {}).get("v", 0),
                "station_name": station_data.get("city", {}).get("name", ""),
                "raw_data": data
            }
            
        except Exception as e:
            logger.error(f"AQI API call failed: {e}")
            return {}
    
    async def create_signal_reading(self, dark_store: DarkStore) -> Optional[SignalReading]:
        """Create AQI signal reading for dark store"""
        
        try:
            aqi_data = await self.get_current_aqi(
                dark_store.latitude, dark_store.longitude
            )
            
            if not aqi_data:
                return None
            
            # Determine severity based on AQI
            aqi = aqi_data.get("aqi_value", 0)
            
            if aqi > 350:
                severity = SignalSeverity.CRITICAL
            elif aqi > 200:
                severity = SignalSeverity.HIGH
            elif aqi > 100:
                severity = SignalSeverity.MEDIUM
            else:
                severity = SignalSeverity.LOW
            
            signal = SignalReading(
                signal_id=SignalReading.generate_signal_id(
                    "aqi", dark_store.id, datetime.utcnow()
                ),
                signal_type=SignalType.AQI,
                source="waqi",
                dark_store_id=dark_store.id,
                latitude=dark_store.latitude,
                longitude=dark_store.longitude,
                aqi_value=aqi_data.get("aqi_value"),
                pm25_level=aqi_data.get("pm25_level"),
                pm10_level=aqi_data.get("pm10_level"),
                no2_level=aqi_data.get("no2_level"),
                severity=severity,
                confidence_score=0.85,  # WAQI is reliable
                signal_timestamp=datetime.utcnow(),
                expires_at=datetime.utcnow() + timedelta(minutes=10),  # 10-minute TTL
                raw_data=aqi_data
            )
            
            return signal
            
        except Exception as e:
            logger.error(f"Failed to create AQI signal: {e}")
            return None
    
    async def close(self):
        await self.client.aclose()


class TrafficIntegration:
    """Google Maps Routes API Integration"""
    
    BASE_URL = "https://routes.googleapis.com/directions/v2:computeRoutes"
    
    def __init__(self):
        self.client = httpx.AsyncClient(timeout=30.0)
        self.api_key = settings.GOOGLE_MAPS_KEY
    
    async def get_traffic_data(self, latitude: float, longitude: float) -> Dict:
        """Get traffic congestion data for area"""
        
        try:
            # Create a small route around the dark store to check traffic
            # We'll check traffic in multiple directions
            base_coords = f"{latitude},{longitude}"
            
            # Define test points around the dark store (1km radius)
            test_points = [
                f"{latitude + 0.009},{longitude}",  # North
                f"{latitude - 0.009},{longitude}",  # South
                f"{latitude},{longitude + 0.009}",  # East
                f"{latitude},{longitude - 0.009}",  # West
            ]
            
            traffic_data = []
            
            for point in test_points:
                try:
                    headers = {
                        "Content-Type": "application/json",
                        "X-Goog-Api-Key": self.api_key,
                        "X-Goog-FieldMask": "routes.duration,routes.distance,routes.trafficStatus"
                    }
                    
                    body = {
                        "origin": {
                            "latLng": {"latitude": latitude, "longitude": longitude}
                        },
                        "destination": {
                            "latLng": {"latitude": float(point.split(",")[0]), 
                                     "longitude": float(point.split(",")[1])}
                        },
                        "travelMode": "DRIVE",
                        "routingPreference": "TRAFFIC_AWARE"
                    }
                    
                    response = await self.client.post(
                        self.BASE_URL, json=body, headers=headers
                    )
                    
                    if response.status_code == 200:
                        route_data = response.json()
                        routes = route_data.get("routes", [])
                        
                        if routes:
                            route = routes[0]
                            duration = route.get("duration", {}).get("seconds", 0)
                            distance = route.get("distance", {}).get("meters", 0)
                            
                            # Calculate speed and congestion
                            if distance > 0 and duration > 0:
                                speed_kmh = (distance / 1000) / (duration / 3600)
                                # Congestion index based on speed vs expected urban speed (30 km/h)
                                congestion_index = max(0, min(100, (30 - speed_kmh) / 30 * 100))
                                
                                traffic_data.append({
                                    "direction": point,
                                    "duration_seconds": duration,
                                    "distance_meters": distance,
                                    "speed_kmh": speed_kmh,
                                    "congestion_index": congestion_index
                                })
                
                except Exception as e:
                    logger.warning(f"Traffic check failed for point {point}: {e}")
                    continue
            
            if not traffic_data:
                return {}
            
            # Calculate average congestion
            avg_congestion = sum(t["congestion_index"] for t in traffic_data) / len(traffic_data)
            avg_speed = sum(t["speed_kmh"] for t in traffic_data) / len(traffic_data)
            
            return {
                "congestion_index": avg_congestion,
                "traffic_speed_kmh": avg_speed,
                "incidents_count": 0,  # Would need separate API call
                "sample_points": traffic_data,
                "raw_data": traffic_data
            }
            
        except Exception as e:
            logger.error(f"Traffic API call failed: {e}")
            return {}
    
    async def create_signal_reading(self, dark_store: DarkStore) -> Optional[SignalReading]:
        """Create traffic signal reading for dark store"""
        
        try:
            traffic_data = await self.get_traffic_data(
                dark_store.latitude, dark_store.longitude
            )
            
            if not traffic_data:
                return None
            
            # Determine severity based on congestion
            congestion = traffic_data.get("congestion_index", 0)
            
            if congestion > 80:
                severity = SignalSeverity.CRITICAL
            elif congestion > 60:
                severity = SignalSeverity.HIGH
            elif congestion > 40:
                severity = SignalSeverity.MEDIUM
            else:
                severity = SignalSeverity.LOW
            
            signal = SignalReading(
                signal_id=SignalReading.generate_signal_id(
                    "traffic", dark_store.id, datetime.utcnow()
                ),
                signal_type=SignalType.TRAFFIC,
                source="google_maps",
                dark_store_id=dark_store.id,
                latitude=dark_store.latitude,
                longitude=dark_store.longitude,
                congestion_index=traffic_data.get("congestion_index"),
                traffic_speed_kmh=traffic_data.get("traffic_speed_kmh"),
                incidents_count=traffic_data.get("incidents_count"),
                severity=severity,
                confidence_score=0.8,  # Google Maps is reliable
                signal_timestamp=datetime.utcnow(),
                expires_at=datetime.utcnow() + timedelta(minutes=5),  # 5-minute TTL
                raw_data=traffic_data
            )
            
            return signal
            
        except Exception as e:
            logger.error(f"Failed to create traffic signal: {e}")
            return None
    
    async def close(self):
        await self.client.aclose()


class NewsIntegration:
    """NewsData.io API Integration for Civic Disruption Detection"""
    
    BASE_URL = "https://newsdata.io/api/1"
    
    def __init__(self):
        self.client = httpx.AsyncClient(timeout=30.0)
        self.api_key = settings.NEWSDATA_API_KEY
        
        # Keywords for civic disruption in Indian languages
        self.civic_keywords = [
            "bandh", "curfew", "strike", "protest", "shutdown",
            "बंद", "कर्फ्यू", "हड़ताल", "विरोध", "बंदी",
            "முற்றுகை", "ஊர்வலம்", "போராட்டம்",
            "ಬಂದ್", "ಕರ್ಫ್ಯೂ", "ಮುಷ್ಕರ", "ಪ್ರತಿಭಟನೆ"
        ]
    
    async def search_civic_disruptions(self, city: str, state: str) -> List[Dict]:
        """Search for news about civic disruptions in specific area"""
        
        try:
            # Create search query with city/state and civic keywords
            location_terms = [city, state]
            search_terms = location_terms + self.civic_keywords
            
            params = {
                "apikey": self.api_key,
                "q": " OR ".join(search_terms[:10]),  # Limit to 10 terms
                "language": "en,hi,ta,kn",  # English, Hindi, Tamil, Kannada
                "country": "in",  # India
                "category": "politics,domestic",
                "size": 20  # Get recent articles
            }
            
            response = await self.client.get(f"{self.BASE_URL}/news", params=params)
            response.raise_for_status()
            
            data = response.json()
            
            if data.get("status") != "success":
                logger.error(f"News API error: {data}")
                return []
            
            articles = data.get("results", [])
            relevant_articles = []
            
            for article in articles:
                title = article.get("title", "").lower()
                description = article.get("description", "").lower()
                content = f"{title} {description}"
                
                # Check if article mentions civic disruption
                if any(keyword.lower() in content for keyword in self.civic_keywords):
                    # Calculate relevance score
                    keyword_matches = sum(1 for keyword in self.civic_keywords 
                                        if keyword.lower() in content)
                    relevance_score = min(1.0, keyword_matches / 3)  # Normalize to 0-1
                    
                    relevant_articles.append({
                        "title": article.get("title"),
                        "description": article.get("description"),
                        "published_at": article.get("pubDate"),
                        "source": article.get("source_name"),
                        "url": article.get("link"),
                        "relevance_score": relevance_score,
                        "keywords_found": [kw for kw in self.civic_keywords 
                                         if kw.lower() in content]
                    })
            
            # Sort by relevance and recency
            relevant_articles.sort(
                key=lambda x: (x["relevance_score"], x["published_at"]), 
                reverse=True
            )
            
            return relevant_articles[:5]  # Return top 5 most relevant
            
        except Exception as e:
            logger.error(f"News API call failed: {e}")
            return []
    
    async def create_signal_reading(self, dark_store: DarkStore) -> Optional[SignalReading]:
        """Create news signal reading for dark store"""
        
        try:
            articles = await self.search_civic_disruptions(
                dark_store.city, dark_store.state
            )
            
            if not articles:
                return None
            
            # Calculate overall confidence based on article relevance
            total_relevance = sum(article["relevance_score"] for article in articles)
            confidence_score = min(1.0, total_relevance / len(articles))
            
            # Determine severity based on number and relevance of articles
            if len(articles) >= 3 and total_relevance > 2.0:
                severity = SignalSeverity.CRITICAL
            elif len(articles) >= 2 and total_relevance > 1.0:
                severity = SignalSeverity.HIGH
            elif len(articles) >= 1:
                severity = SignalSeverity.MEDIUM
            else:
                severity = SignalSeverity.LOW
            
            # Extract civic event type
            event_types = []
            for article in articles:
                for keyword in article["keywords_found"]:
                    if keyword in ["bandh", "बंद", "முற்றுகை", "ಬಂದ್"]:
                        event_types.append("bandh")
                    elif keyword in ["curfew", "कर्फ्यू", "ஊர்வலம்", "ಕರ್ಫ್ಯೂ"]:
                        event_types.append("curfew")
                    elif keyword in ["strike", "हड़ताल", "போராட்டம்", "ಮುಷ್ಕರ"]:
                        event_types.append("strike")
                    elif keyword in ["protest", "विरोध", "ಪ್ರತಿಭಟನೆ"]:
                        event_types.append("protest")
            
            primary_event_type = max(set(event_types), key=event_types.count) if event_types else "unknown"
            
            signal = SignalReading(
                signal_id=SignalReading.generate_signal_id(
                    "news", dark_store.id, datetime.utcnow()
                ),
                signal_type=SignalType.NEWS,
                source="newsdata",
                dark_store_id=dark_store.id,
                latitude=dark_store.latitude,
                longitude=dark_store.longitude,
                news_keywords=[article["keywords_found"] for article in articles],
                civic_event_type=primary_event_type,
                affected_radius_km=10.0,  # News typically covers larger areas
                severity=severity,
                confidence_score=confidence_score,
                signal_timestamp=datetime.utcnow(),
                expires_at=datetime.utcnow() + timedelta(minutes=30),  # 30-minute TTL
                raw_data={"articles": articles}
            )
            
            return signal
            
        except Exception as e:
            logger.error(f"Failed to create news signal: {e}")
            return None
    
    async def close(self):
        await self.client.aclose()


class PlatformWebhookIntegration:
    """Mock Platform Webhook Integration"""
    
    def __init__(self):
        # This would integrate with actual platform APIs
        # For now, we'll simulate platform data
        pass
    
    async def get_platform_status(self, dark_store: DarkStore) -> Dict:
        """Get platform status for dark store"""
        
        try:
            # Mock platform data - in real implementation, this would call platform APIs
            import random
            
            # Simulate occasional platform suspensions
            is_suspended = random.random() < 0.05  # 5% chance of suspension
            
            if is_suspended:
                status = "suspended"
                orders_per_minute = 0
                active_partners = 0
                avg_delivery_time = 0
            else:
                status = "active"
                orders_per_minute = random.uniform(15, 25)
                active_partners = random.randint(10, 20)
                avg_delivery_time = random.randint(8, 12)
            
            return {
                "platform_status": status,
                "orders_per_minute": orders_per_minute,
                "active_delivery_partners": active_partners,
                "average_delivery_time": avg_delivery_time,
                "last_updated": datetime.utcnow().isoformat()
            }
            
        except Exception as e:
            logger.error(f"Platform status check failed: {e}")
            return {}
    
    async def create_signal_reading(self, dark_store: DarkStore) -> Optional[SignalReading]:
        """Create platform webhook signal reading"""
        
        try:
            platform_data = await self.get_platform_status(dark_store)
            
            if not platform_data:
                return None
            
            # Determine severity based on platform status
            status = platform_data.get("platform_status", "active")
            orders_per_min = platform_data.get("orders_per_minute", 20)
            
            if status == "suspended" or orders_per_min == 0:
                severity = SignalSeverity.CRITICAL
            elif orders_per_min < 5:
                severity = SignalSeverity.HIGH
            elif orders_per_min < 10:
                severity = SignalSeverity.MEDIUM
            else:
                severity = SignalSeverity.LOW
            
            signal = SignalReading(
                signal_id=SignalReading.generate_signal_id(
                    "platform", dark_store.id, datetime.utcnow()
                ),
                signal_type=SignalType.PLATFORM_WEBHOOK,
                source="platform_webhook",
                dark_store_id=dark_store.id,
                latitude=dark_store.latitude,
                longitude=dark_store.longitude,
                platform_status=status,
                orders_per_minute=orders_per_min,
                active_delivery_partners=platform_data.get("active_delivery_partners"),
                average_delivery_time=platform_data.get("average_delivery_time"),
                severity=severity,
                confidence_score=0.95,  # Platform data is highly reliable
                signal_timestamp=datetime.utcnow(),
                expires_at=datetime.utcnow() + timedelta(minutes=2),  # 2-minute TTL
                raw_data=platform_data
            )
            
            return signal
            
        except Exception as e:
            logger.error(f"Failed to create platform signal: {e}")
            return None


class SignalIntegrationManager:
    """Manages all signal integrations and coordinates data collection"""
    
    def __init__(self):
        self.weather = WeatherIntegration()
        self.aqi = AQIIntegration()
        self.traffic = TrafficIntegration()
        self.news = NewsIntegration()
        self.platform = PlatformWebhookIntegration()
    
    async def collect_all_signals(self, dark_store: DarkStore) -> List[SignalReading]:
        """Collect all signal types for a dark store"""
        
        signals = []
        
        try:
            # Collect all signal types concurrently
            tasks = [
                self.weather.create_signal_reading(dark_store),
                self.aqi.create_signal_reading(dark_store),
                self.traffic.create_signal_reading(dark_store),
                self.news.create_signal_reading(dark_store),
                self.platform.create_signal_reading(dark_store)
            ]
            
            results = await asyncio.gather(*tasks, return_exceptions=True)
            
            for result in results:
                if isinstance(result, SignalReading):
                    signals.append(result)
                elif isinstance(result, Exception):
                    logger.error(f"Signal collection error: {result}")
            
            logger.info(f"Collected {len(signals)} signals for dark store {dark_store.id}")
            return signals
            
        except Exception as e:
            logger.error(f"Signal collection failed: {e}")
            return []
    
    async def close_all(self):
        """Close all HTTP clients"""
        await asyncio.gather(
            self.weather.close(),
            self.aqi.close(),
            self.traffic.close(),
            self.news.close()
        )


# Singleton instance for global use
signal_manager = SignalIntegrationManager()
