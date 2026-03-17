"""Common utilities and helper functions for route handlers."""

import random
from typing import List, Dict, Any
from datetime import datetime

from logic.analytics import AnalyticsEngine
from services.spotify import SpotifyService
from services.llm import LLMService
from logic.llm_analytics import LLMAnalyticsEngine

# Global service instances - initialized at app startup
analytics_engine = AnalyticsEngine()


def get_historical_data(limit: int = 10000) -> List[Dict[str, Any]]:
    """Load historical data and sample if needed.

    Args:
        limit: Maximum number of records to return

    Returns:
        Sampled historical data list
    """
    from services.spotify import SpotifyService
    spotify_service = SpotifyService()
    historical = spotify_service.load_historical_data()
    if len(historical) > limit:
        historical = random.sample(historical, limit)
    return historical


def format_session_result(session: Dict[str, Any]) -> Dict[str, Any]:
    """Convert session dict to ISO format strings.

    Args:
        session: Session dictionary with datetime objects

    Returns:
        Session dict with ISO-formatted strings
    """
    s_copy = session.copy()
    if isinstance(s_copy.get('start_time'), datetime):
        s_copy['start_time'] = s_copy['start_time'].isoformat()
    if isinstance(s_copy.get('end_time'), datetime):
        s_copy['end_time'] = s_copy['end_time'].isoformat()
    return s_copy


def create_service_instances():
    """Initialize and return shared service instances.

    Called at app startup to ensure services are ready before route handlers.
    """
    from services.spotify import SpotifyService
    from services.llm import LLMService
    from logic.llm_analytics import LLMAnalyticsEngine

    spotify_service = SpotifyService()
    llm_service = LLMService()
    llm_analytics = LLMAnalyticsEngine()

    return {
        "spotify_service": spotify_service,
        "llm_service": llm_service,
        "llm_analytics": llm_analytics,
    }
