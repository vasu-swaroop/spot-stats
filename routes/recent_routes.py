"""Recent tracks routes - /api/v1/recent endpoint."""


router = None  # Will be set during app initialization


def get_router():
    """Initialize and return the router."""
    global router
    if router is None:
        from fastapi import APIRouter
        from services.spotify import SpotifyService

        router_instance = APIRouter()
        spotify_service = SpotifyService()

        @router_instance.get("/api/v1/recent")
        async def get_recent_tracks(token: str, limit: int = 50):
            import spotipy
            sp = spotify_service.get_client(token)

            tracks = spotify_service.fetch_recent_tracks(sp, limit=limit)
            if tracks:
                spotify_service.cache_tracks(tracks)
            else:
                # Fallback to cache
                cached = spotify_service.get_cached_tracks(limit=limit)
                tracks = [{"track": t} for t in cached]

            return tracks

        router = router_instance
    return router
