"""Top tracks/artists routes - /api/v1/top/{type} endpoint."""

from typing import Optional


router = None  # Will be set during app initialization


def get_router():
    """Initialize and return the router."""
    global router
    if router is None:
        from fastapi import APIRouter
        from services.spotify import SpotifyService

        router_instance = APIRouter()
        spotify_service = SpotifyService()

        @router_instance.get("/api/v1/top/{type}")
        async def get_top_data(type: str, token: str, time_range: str = "medium_term", limit: int = 50):
            import spotipy
            sp = spotify_service.get_client(token)

            if type == "tracks":
                data = spotify_service.fetch_top_tracks(sp, limit=limit, time_range=time_range)
                if data:
                    spotify_service.cache_tracks(data)
            else:
                data = spotify_service.fetch_top_artists(sp, limit=limit, time_range=time_range)
                if data:
                    spotify_service.cache_artists(data)

            # Fallback to cache if no live data
            if type == "tracks":
                cached_data = spotify_service.get_cached_tracks(limit=limit)
                return data or cached_data
            else:
                cached_data = spotify_service.get_cached_artists(limit=limit)
                return data or cached_data

        router = router_instance
    return router
