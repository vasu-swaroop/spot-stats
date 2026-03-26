"""Analytics routes - all /api/v1/analytics/* endpoints."""

from typing import List
import random
from collections import Counter

from models.analytics_models import (
    AnalyticsSession,
    AnalyticsSummary,
    HeatmapData,
    TransitionData,
    EvolutionData,
    DiscoveryData,
    SongGraphResponse,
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

        @router_instance.get(
            "/api/v1/analytics/sessions", response_model=List[AnalyticsSession]
        )
        async def get_analytics_sessions(token: str, include_historical: bool = True):
            """Get listening sessions with live data fallback."""
            all_raw_tracks = []

            # Try cached/live data
            try:
                import spotipy
                sp = spotify_service.get_client(token)
                recent_items = spotify_service.fetch_recent_tracks(sp, limit=50)
                if recent_items:
                    all_raw_tracks.extend(recent_items)
            except Exception as e:
                print(f"⚠️ SESSIONS: Live API failed: {e}")

            # Access control for historical data
            if include_historical and not spotify_service.is_owner(token):
                print("ℹ️ SESSIONS: Restricting historical data for non-owner user.")
                include_historical = False

            # Add historical data if requested and authorized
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

                if isinstance(s_copy.get("start_time"), datetime):
                    s_copy["start_time"] = s_copy["start_time"].isoformat()
                if isinstance(s_copy.get("end_time"), datetime):
                    s_copy["end_time"] = s_copy["end_time"].isoformat()
                results.append(s_copy)

            return results

        @router_instance.get(
            "/api/v1/analytics/summary", response_model=AnalyticsSummary
        )
        async def get_analytics_summary(token: str, include_historical: bool = True):
            """Get listening summary with live data fallback."""
            all_raw_tracks = []

            # Try cached/live data
            try:
                import spotipy
                sp = spotify_service.get_client(token)
                recent_items = spotify_service.fetch_recent_tracks(sp, limit=50)
                if recent_items:
                    all_raw_tracks.extend(recent_items)
            except Exception as e:
                print(f"⚠️ SUMMARY: Live API failed: {e}")

            # Access control for historical data
            if include_historical and not spotify_service.is_owner(token):
                print("ℹ️ SUMMARY: Restricting historical data for non-owner user.")
                include_historical = False

            # Add historical data if requested and authorized
            if include_historical:
                historical = spotify_service.load_historical_data()
                if len(historical) > 20000:
                    historical = random.sample(historical, 20000)
                all_raw_tracks.extend(historical)

            if not all_raw_tracks:
                return AnalyticsSummary(
                    total_minutes=0,
                    track_count=0,
                    skip_rate=0,
                    top_hour=0,
                    top_weekday=0,
                )

            processed = analytics_engine.preprocess_listening_data(all_raw_tracks)
            return analytics_engine.get_summary_stats(processed)

        @router_instance.get(
            "/api/v1/analytics/heatmap", response_model=List[HeatmapData]
        )
        async def get_analytics_heatmap(token: str, include_historical: bool = True):
            """Get listening heatmap with live data fallback."""
            all_raw_tracks = []

            # Try cached/live data
            try:
                import spotipy
                sp = spotify_service.get_client(token)
                recent_items = spotify_service.fetch_recent_tracks(sp, limit=50)
                if recent_items:
                    all_raw_tracks.extend(recent_items)
            except Exception as e:
                print(f"⚠️ ANALYTICS HEATMAP: Live check failed: {e}")

            # Access control for historical data
            if include_historical and not spotify_service.is_owner(token):
                print("ℹ️ HEATMAP: Restricting historical data for non-owner user.")
                include_historical = False

            # Add historical data if requested and authorized
            if include_historical:
                historical = spotify_service.load_historical_data()
                if len(historical) > 20000:
                    historical = random.sample(historical, 20000)
                all_raw_tracks.extend(historical)

            if not all_raw_tracks:
                return []

            processed = analytics_engine.preprocess_listening_data(all_raw_tracks)
            counts = Counter([(t["hour"], t["weekday"]) for t in processed])
            return [
                {"hour": h, "weekday": w, "count": c} for (h, w), c in counts.items()
            ]

        @router_instance.get(
            "/api/v1/analytics/transitions", response_model=List[TransitionData]
        )
        async def get_analytics_transitions(token: str, limit: int = 50):
            """Get track transition patterns with historical fallback."""
            all_raw_tracks = []

            # Try cached/live data
            try:
                import spotipy
                sp = spotify_service.get_client(token)
                recent_items = spotify_service.fetch_recent_tracks(sp, limit=50)
                if recent_items:
                    all_raw_tracks.extend(recent_items)
            except Exception as e:
                print(f"⚠️ ANALYTICS TRANSITIONS: Live check failed: {e}")

            # Access control for historical data
            include_historical = spotify_service.is_owner(token)
            if not include_historical:
                print("ℹ️ TRANSITIONS: Restricting historical data for non-owner user.")

            # Only include historical if authorized
            if include_historical:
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
                if (t2["start_ts"] - t1["end_ts"]).total_seconds() < 1800:
                    transitions.append(
                        (
                            f"{t1['artist']} - {t1['name']}",
                            f"{t2['artist']} - {t2['name']}",
                        )
                    )

            top_transitions = Counter(transitions).most_common(limit)
            return [
                {"source": s, "target": t, "weight": c} for (s, t), c in top_transitions
            ]

        @router_instance.get(
            "/api/v1/analytics/evolution", response_model=List[EvolutionData]
        )
        async def get_analytics_evolution(token: str):
            """Get evolution stats from historical data only (Owner only)."""
            if not spotify_service.is_owner(token):
                return []

            historical = spotify_service.load_historical_data()
            processed = analytics_engine.preprocess_listening_data(historical)
            return analytics_engine.get_evolution_stats(processed)

        @router_instance.get(
            "/api/v1/analytics/discovery", response_model=List[DiscoveryData]
        )
        async def get_analytics_discovery(token: str):
            """Get discovery stats from historical data only (Owner only)."""
            if not spotify_service.is_owner(token):
                return []

            historical = spotify_service.load_historical_data()
            processed = analytics_engine.preprocess_listening_data(historical)
            return analytics_engine.get_discovery_stats(processed)

        @router_instance.get(
            "/api/v1/analytics/song-flow", response_model=SongGraphResponse
        )
        async def get_analytics_song_flow(
            token: str, scope: str = "all", mode: str = "balanced"
        ):
            """Get song flow graph data from historical data."""
            from datetime import datetime

            historical = spotify_service.load_historical_data()
            processed = analytics_engine.preprocess_listening_data(historical)
            graph = analytics_engine.build_song_graph(processed, scope=scope, mode=mode)

            # Convert datetime objects to ISO strings for Pydantic validation
            sessions_formatted = []
            for s in graph.get("sessions", []):
                session_dict = dict(s)
                if isinstance(s.get("start_time"), datetime):
                    session_dict["start_time"] = s["start_time"].isoformat()
                if isinstance(s.get("end_time"), datetime):
                    session_dict["end_time"] = s["end_time"].isoformat()
                sessions_formatted.append(session_dict)

            from models.analytics_models import (
                SongGraphNode,
                SongGraphEdge,
                SongGraphSession,
            )

            return SongGraphResponse(
                nodes=[
                    SongGraphNode(**dict(n, played_at=str(n["played_at"])))
                    for n in graph.get("nodes", [])
                ],
                edges=[
                    SongGraphEdge(**dict(e, score=float(e["score"])))
                    for e in graph.get("edges", [])
                ],
                sessions=[SongGraphSession(**s) for s in sessions_formatted],
            )

        router = router_instance
    return router
