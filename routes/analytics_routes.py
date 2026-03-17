"""Analytics routes - all /api/v1/analytics/* endpoints."""

from fastapi import HTTPException
from typing import List, Dict, Any, Optional
import random
from collections import Counter

from models.analytics_models import (
    AnalyticsSession,
    AnalyticsSummary,
    HeatmapData,
    TransitionData,
    EvolutionData,
    DiscoveryData,
)


router = None  # Will be set during app initialization


def get_router():
    """Initialize and return the router."""
    global router
    if router is None:
        from fastapi import APIRouter
        from services.spotify import SpotifyService
        from logic.analytics import AnalyticsEngine

        router_instance = APIRouter()
        spotify_service = SpotifyService()
        analytics_engine = AnalyticsEngine()

        @router_instance.get("/api/v1/analytics/sessions", response_model=List[AnalyticsSession])
        async def get_analytics_sessions(token: str, include_historical: bool = True):
            """Get listening sessions with live data fallback."""
            all_raw_tracks = []

            # Try live API first
            try:
                import spotipy
                sp = spotipy.Spotify(auth=token)
                recent = sp.current_user_recently_played(limit=50)
                if recent and 'items' in recent:
                    all_raw_tracks.extend(recent['items'])
            except Exception as e:
                print(f"⚠️ SESSIONS: Live API failed: {e}")

            # Add historical data if requested
            if include_historical:
                historical = spotify_service.load_historical_data()
                if len(historical) > 10000:
                    historical = random.sample(historical, 10000)
                all_raw_tracks.extend(historical)

            if not all_raw_tracks:
                return []

            processed = analytics_engine.preprocess_listening_data(all_raw_tracks)
            sessions = analytics_engine.sessionize_data(processed)

            # Format result with ISO timestamps
            results = []
            for s in sessions[-100:]:
                s_copy = s.copy()
                from datetime import datetime
                if isinstance(s_copy.get('start_time'), datetime):
                    s_copy['start_time'] = s_copy['start_time'].isoformat()
                if isinstance(s_copy.get('end_time'), datetime):
                    s_copy['end_time'] = s_copy['end_time'].isoformat()
                results.append(s_copy)

            return results

        @router_instance.get("/api/v1/analytics/summary", response_model=AnalyticsSummary)
        async def get_analytics_summary(token: str, include_historical: bool = True):
            """Get listening summary with live data fallback."""
            all_raw_tracks = []

            # Try live API first
            try:
                import spotipy
                sp = spotipy.Spotify(auth=token)
                recent = sp.current_user_recently_played(limit=50)
                if recent and 'items' in recent:
                    all_raw_tracks.extend(recent['items'])
            except Exception as e:
                print(f"⚠️ SUMMARY: Live API failed: {e}")

            # Add historical data if requested
            if include_historical:
                historical = spotify_service.load_historical_data()
                if len(historical) > 20000:
                    historical = random.sample(historical, 20000)
                all_raw_tracks.extend(historical)

            if not all_raw_tracks:
                return AnalyticsSummary(total_minutes=0, track_count=0, skip_rate=0, top_hour=0, top_weekday=0)

            processed = analytics_engine.preprocess_listening_data(all_raw_tracks)
            return analytics_engine.get_summary_stats(processed)

        @router_instance.get("/api/v1/analytics/heatmap", response_model=List[HeatmapData])
        async def get_analytics_heatmap(token: str, include_historical: bool = True):
            """Get listening heatmap with live data fallback."""
            all_raw_tracks = []

            # Try live API first
            try:
                import spotipy
                sp = spotipy.Spotify(auth=token)
                recent = sp.current_user_recently_played(limit=50)
                if recent and 'items' in recent:
                    all_raw_tracks.extend(recent['items'])
            except Exception as e:
                print(f"⚠️ ANALYTICS HEATMAP: Live check failed: {e}")

            # Add historical data if requested
            if include_historical:
                historical = spotify_service.load_historical_data()
                if len(historical) > 20000:
                    historical = random.sample(historical, 20000)
                all_raw_tracks.extend(historical)

            if not all_raw_tracks:
                return []

            processed = analytics_engine.preprocess_listening_data(all_raw_tracks)
            counts = Counter([(t['hour'], t['weekday']) for t in processed])
            return [{"hour": h, "weekday": w, "count": c} for (h, w), c in counts.items()]

        @router_instance.get("/api/v1/analytics/transitions", response_model=List[TransitionData])
        async def get_analytics_transitions(token: str, limit: int = 50):
            """Get track transition patterns with historical fallback."""
            all_raw_tracks = []

            # Try live API first
            try:
                import spotipy
                sp = spotipy.Spotify(auth=token)
                recent = sp.current_user_recently_played(limit=50)
                if recent and 'items' in recent:
                    all_raw_tracks.extend(recent['items'])
            except Exception as e:
                print(f"⚠️ ANALYTICS TRANSITIONS: Live check failed: {e}")

            # Always include historical for transitions
            historical = spotify_service.load_historical_data()
            if len(historical) > 10000:
                historical = random.sample(historical, 10000)
            all_raw_tracks.extend(historical)

            if not all_raw_tracks:
                return []

            processed = analytics_engine.preprocess_listening_data(all_raw_tracks)

            # Calculate transitions
            transitions = []
            for i in range(len(processed) - 1):
                t1, t2 = processed[i], processed[i + 1]
                if (t2['start_ts'] - t1['end_ts']).total_seconds() < 1800:
                    transitions.append((f"{t1['artist']} - {t1['name']}", f"{t2['artist']} - {t2['name']}"))

            top_transitions = Counter(transitions).most_common(limit)
            return [{"source": s, "target": t, "weight": c} for (s, t), c in top_transitions]

        @router_instance.get("/api/v1/analytics/evolution", response_model=List[EvolutionData])
        async def get_analytics_evolution(token: str):
            """Get evolution stats from historical data only."""
            historical = spotify_service.load_historical_data()
            processed = analytics_engine.preprocess_listening_data(historical)
            return analytics_engine.get_evolution_stats(processed)

        @router_instance.get("/api/v1/analytics/discovery", response_model=List[DiscoveryData])
        async def get_analytics_discovery(token: str):
            """Get discovery stats from historical data only."""
            historical = spotify_service.load_historical_data()
            processed = analytics_engine.preprocess_listening_data(historical)
            return analytics_engine.get_discovery_stats(processed)

        router = router_instance
    return router
