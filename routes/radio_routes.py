"""
Radio routes — /api/v1/radio/* endpoints.

Implements a feedback-driven recommendation loop that:
  - Maintains RadioState per session (in-memory)
  - Fetches recommendations from Spotify /recommendations (or cache fallback)
  - Allows users to push tracks to their Spotify queue or sync a managed playlist
  - Applies real-time feedback to steer future recommendations
"""

from __future__ import annotations

import uuid
from typing import Dict

from fastapi import HTTPException
from fastapi.responses import JSONResponse

from models.radio_models import (
    FeedbackRequest,
    RadioQueueResponse,
    RadioSessionResponse,
    RadioStateSummary,
    RadioTrack,
    StartRadioRequest,
    TargetFeatures,
)

router = None  # lazy-init pattern used across this project


def _track_to_model(t: dict) -> RadioTrack:
    """Convert a raw Spotify track dict to a RadioTrack Pydantic model."""
    artists = t.get("artists") or []
    artist_name = artists[0].get("name", "Unknown Artist") if artists else "Unknown Artist"
    artist_id = artists[0].get("id") if artists else None

    album = t.get("album") or {}
    images = album.get("images") or []
    image_url = images[0].get("url") if images else None

    ext_urls = t.get("external_urls") or {}
    spotify_url = ext_urls.get("spotify")

    return RadioTrack(
        id=t.get("id", ""),
        name=t.get("name", "Unknown Track"),
        artist=artist_name,
        artist_id=artist_id,
        album=album.get("name", "Unknown Album"),
        image_url=image_url,
        preview_url=t.get("preview_url"),
        duration_ms=t.get("duration_ms", 0),
        spotify_url=spotify_url,
    )


def _state_to_summary(state) -> RadioStateSummary:
    return RadioStateSummary(
        seed_tracks=state.seed_tracks[:],
        seed_artists=state.seed_artists[:],
        liked_tracks=list(state.liked_tracks),
        disliked_tracks=list(state.disliked_tracks),
        target_features=TargetFeatures(
            energy=state.energy,
            valence=state.valence,
            tempo=state.tempo,
            danceability=state.danceability,
        ),
        feedback_count=state.feedback_count,
    )


def get_router():
    """Initialize and return the radio router (lazy singleton)."""
    global router
    if router is not None:
        return router

    from fastapi import APIRouter
    from services.spotify import SpotifyService
    from logic.radio import RadioEngine, RadioState

    router_instance = APIRouter()
    spotify_service = SpotifyService()
    radio_engine = RadioEngine()

    # In-memory session store: session_id -> RadioState
    # In production this could be Redis/DB; for single-user local use, RAM is fine.
    sessions: Dict[str, RadioState] = {}

    # ------------------------------------------------------------------
    # POST /api/v1/radio/start
    # ------------------------------------------------------------------
    @router_instance.post("/api/v1/radio/start", response_model=RadioSessionResponse)
    async def start_radio(body: StartRadioRequest, token: str):
        """
        Begin a new radio session.
        Seed can be a track ID, artist ID, or genre string.
        Returns an initial queue of recommended tracks.
        """
        import spotipy

        sp = spotipy.Spotify(auth=token)
        state = RadioState(session_id=str(uuid.uuid4()))

        # Seed initial state
        if body.seed_track_id:
            state.seed_tracks.append(body.seed_track_id)
            # Optionally look up the track to also seed its artist
            track = spotify_service.get_track_by_id(sp, body.seed_track_id)
            if track:
                artists = track.get("artists") or []
                if artists and artists[0].get("id"):
                    state.seed_artists.append(artists[0]["id"])

        if body.seed_artist_id and body.seed_artist_id not in state.seed_artists:
            state.seed_artists.append(body.seed_artist_id)

        if not state.seed_tracks and not state.seed_artists:
            # No seeds provided — use top tracks/artists from cache as defaults
            cached_tracks = spotify_service.get_cached_tracks(limit=5)
            for ct in cached_tracks[:2]:
                if ct.get("id"):
                    state.seed_tracks.append(ct["id"])
            cached_artists = spotify_service.get_cached_artists(limit=5)
            for ca in cached_artists[:2]:
                if ca.get("id"):
                    state.seed_artists.append(ca["id"])

        # Fetch initial recommendations
        raw_tracks, fallback = radio_engine.get_recommendations(
            state, spotify_service, sp, limit=20
        )

        sessions[state.session_id] = state

        queue = [_track_to_model(t) for t in raw_tracks]

        return RadioSessionResponse(
            session_id=state.session_id,
            queue=queue,
            state=_state_to_summary(state),
            fallback_mode=fallback,
        )

    # ------------------------------------------------------------------
    # POST /api/v1/radio/take-over-player
    # ------------------------------------------------------------------
    @router_instance.post("/api/v1/radio/take-over-player", response_model=RadioSessionResponse)
    async def take_over_player(token: str):
        """
        Take over the current Spotify player.
        Fetches currently playing track, uses it as a seed,
        generates a new queue, and replaces the Spotify active queue.
        """
        import spotipy

        sp = spotipy.Spotify(auth=token)
        playback = spotify_service.get_current_playback(sp)

        if not playback or not playback.get("is_playing") or not playback.get("item"):
            raise HTTPException(status_code=400, detail="No active playback found. Play a track on Spotify first.")

        current_item = playback["item"]
        if current_item.get("type") != "track":
            raise HTTPException(status_code=400, detail="Can only take over when playing a track.")

        track_id = current_item["id"]
        progress_ms = playback.get("progress_ms", 0)

        # Seed RadioState with current track and artists
        state = RadioState(session_id=str(uuid.uuid4()))
        state.seed_tracks.append(track_id)
        
        artists = current_item.get("artists") or []
        for a in artists:
            if a.get("id") and a["id"] not in state.seed_artists:
                state.seed_artists.append(a["id"])

        # Create session
        sessions[state.session_id] = state

        # Fetch recommendations
        raw_tracks, fallback = radio_engine.get_recommendations(
            state, spotify_service, sp, limit=20
        )

        # Override the player setup
        queue_uris = [current_item["uri"]] + [f"spotify:track:{t['id']}" for t in raw_tracks if t.get("id")]
        ok = spotify_service.replace_player_context(sp, queue_uris, progress_ms)
        if not ok:
            print("[RadioRoutes] Warning: Failed to replace player context during takeover.")

        queue = [_track_to_model(t) for t in raw_tracks]

        return RadioSessionResponse(
            session_id=state.session_id,
            queue=queue,
            state=_state_to_summary(state),
            fallback_mode=fallback,
        )

    # ------------------------------------------------------------------
    # GET /api/v1/radio/{session_id}/queue
    # ------------------------------------------------------------------
    @router_instance.get("/api/v1/radio/{session_id}/queue", response_model=RadioQueueResponse)
    async def get_queue(session_id: str, token: str, remaining: int = 20):
        """
        Return the current server-side recommended queue.
        If `remaining` is below REFILL_THRESHOLD, auto-fetches more recommendations.
        Caller tracks how many tracks have been played/consumed.
        """
        state = sessions.get(session_id)
        if not state:
            raise HTTPException(status_code=404, detail="Session not found")

        import spotipy
        from logic.radio import REFILL_THRESHOLD

        fallback = False

        # Refill if client signals queue is running low
        tracks = []
        if remaining < REFILL_THRESHOLD:
            sp = spotipy.Spotify(auth=token)
            tracks, fallback = radio_engine.get_recommendations(
                state, spotify_service, sp, limit=20
            )

        queue = [_track_to_model(t) for t in tracks]

        return RadioQueueResponse(
            session_id=session_id,
            queue=queue,
            queue_size=len(queue),
            fallback_mode=fallback,
        )

    # ------------------------------------------------------------------
    # POST /api/v1/radio/{session_id}/feedback
    # ------------------------------------------------------------------
    @router_instance.post("/api/v1/radio/{session_id}/feedback", response_model=RadioSessionResponse)
    async def post_feedback(session_id: str, body: FeedbackRequest, token: str):
        """
        Apply user feedback and return a refreshed queue based on new state.
        """
        state = sessions.get(session_id)
        if not state:
            raise HTTPException(status_code=404, detail="Session not found")

        import spotipy

        radio_engine.apply_feedback(
            state=state,
            feedback=body.feedback.value,
            track_id=body.track_id,
            artist_id=body.artist_id,
            track_name=body.track_name or "",
            artist_name=body.artist_name or "",
        )

        sp = spotipy.Spotify(auth=token)
        raw_tracks, fallback = radio_engine.get_recommendations(
            state, spotify_service, sp, limit=20
        )

        if getattr(body, "auto_override", False):
            try:
                playback = spotify_service.get_current_playback(sp)
                if playback and playback.get("is_playing") and playback.get("item"):
                    current_item = playback["item"]
                    if current_item.get("type") == "track":
                        progress_ms = playback.get("progress_ms", 0)
                        queue_uris = [current_item["uri"]] + [f"spotify:track:{t['id']}" for t in raw_tracks if t.get("id")]
                        spotify_service.replace_player_context(sp, queue_uris, progress_ms)
            except Exception as e:
                print(f"[RadioRoutes] Auto-override failed: {e}")

        queue = [_track_to_model(t) for t in raw_tracks]

        return RadioSessionResponse(
            session_id=session_id,
            queue=queue,
            state=_state_to_summary(state),
            fallback_mode=fallback,
        )

    # ------------------------------------------------------------------
    # POST /api/v1/radio/{session_id}/add-to-queue
    # ------------------------------------------------------------------
    @router_instance.post("/api/v1/radio/{session_id}/add-to-queue")
    async def add_to_spotify_queue(session_id: str, track_id: str, token: str):
        """
        Push a single track into the user's active Spotify player queue.
        Requires an active device and Premium account.
        """
        state = sessions.get(session_id)
        if not state:
            raise HTTPException(status_code=404, detail="Session not found")

        import spotipy

        sp = spotipy.Spotify(auth=token)
        track_uri = f"spotify:track:{track_id}"
        ok = spotify_service.add_track_to_queue(sp, track_uri)

        if not ok:
            raise HTTPException(
                status_code=503,
                detail="Could not add to queue. Ensure Spotify is open and playing on an active device.",
            )

        return JSONResponse({"success": True, "track_id": track_id})

    # ------------------------------------------------------------------
    # POST /api/v1/radio/{session_id}/queue-all
    # ------------------------------------------------------------------
    @router_instance.post("/api/v1/radio/{session_id}/queue-all")
    async def queue_all_tracks(session_id: str, token: str, track_ids: list[str]):
        """
        Add a list of track IDs to the Spotify queue in order.
        """
        state = sessions.get(session_id)
        if not state:
            raise HTTPException(status_code=404, detail="Session not found")

        import spotipy

        sp = spotipy.Spotify(auth=token)
        added = 0
        failed = 0
        for tid in track_ids:
            ok = spotify_service.add_track_to_queue(sp, f"spotify:track:{tid}")
            if ok:
                added += 1
            else:
                failed += 1

        return JSONResponse({"added": added, "failed": failed})

    # ------------------------------------------------------------------
    # POST /api/v1/radio/{session_id}/sync-playlist
    # ------------------------------------------------------------------
    @router_instance.post("/api/v1/radio/{session_id}/sync-playlist")
    async def sync_playlist(session_id: str, token: str, track_ids: list[str]):
        """
        Create (or update) the '🎙 SpotStats Radio' playlist with the given track IDs.
        Returns the playlist URL so the user can open it in Spotify.
        """
        state = sessions.get(session_id)
        if not state:
            raise HTTPException(status_code=404, detail="Session not found")

        import spotipy

        sp = spotipy.Spotify(auth=token)

        # Get user ID
        profile = spotify_service.get_user_profile(token)
        user_id = profile.get("id")
        if not user_id:
            raise HTTPException(status_code=401, detail="Could not resolve user ID from token")

        try:
            playlist = spotify_service.create_or_get_radio_playlist(sp, user_id)
            playlist_id = playlist["id"]
            track_uris = [f"spotify:track:{tid}" for tid in track_ids if tid]
            spotify_service.sync_playlist_tracks(sp, playlist_id, track_uris)
            external_url = playlist.get("external_urls", {}).get("spotify", "")
            return JSONResponse({
                "success": True,
                "playlist_id": playlist_id,
                "playlist_url": external_url,
                "track_count": len(track_uris),
            })
        except Exception as e:
            raise HTTPException(status_code=500, detail=str(e))

    # ------------------------------------------------------------------
    # GET /api/v1/radio/{session_id}/state
    # ------------------------------------------------------------------
    @router_instance.get("/api/v1/radio/{session_id}/state")
    async def get_state(session_id: str):
        """Return the current RadioState summary for a session."""
        state = sessions.get(session_id)
        if not state:
            raise HTTPException(status_code=404, detail="Session not found")
        return _state_to_summary(state).model_dump()

    # ------------------------------------------------------------------
    # DELETE /api/v1/radio/{session_id}
    # ------------------------------------------------------------------
    @router_instance.delete("/api/v1/radio/{session_id}")
    async def end_session(session_id: str):
        """Terminate a radio session and clean up server state."""
        sessions.pop(session_id, None)
        return JSONResponse({"success": True, "session_id": session_id})

    # ------------------------------------------------------------------
    # GET /api/v1/radio/search-seed
    # ------------------------------------------------------------------
    @router_instance.get("/api/v1/radio/search-seed")
    async def search_seed(token: str, query: str = "", limit: int = 10):
        """
        Search cached tracks and artists for use as radio seeds.
        Returns matching tracks and artists from local cache.
        """
        import spotipy

        results: dict = {"tracks": [], "artists": []}

        if not query:
            # Return recently cached tracks/artists as suggestions
            cached_tracks = spotify_service.get_cached_tracks(limit=limit)
            cached_artists = spotify_service.get_cached_artists(limit=limit)
        else:
            q_lower = query.lower()
            all_tracks = spotify_service.get_cached_tracks(limit=200)
            all_artists = spotify_service.get_cached_artists(limit=100)

            cached_tracks = [
                t for t in all_tracks
                if q_lower in (t.get("name") or "").lower()
                or any(q_lower in (a.get("name") or "").lower() for a in (t.get("artists") or []))
            ][:limit]

            cached_artists = [
                a for a in all_artists
                if q_lower in (a.get("name") or "").lower()
            ][:limit]

            # If nothing in cache and not in prefer-cache mode, try live search
            if not cached_tracks and not cached_artists and not spotify_service.prefer_cache:
                try:
                    sp = spotipy.Spotify(auth=token)
                    live = sp.search(q=query, type="track,artist", limit=limit)
                    cached_tracks = (live.get("tracks") or {}).get("items") or []
                    cached_artists = (live.get("artists") or {}).get("items") or []
                except Exception as e:
                    print(f"[RadioSearch] Live search failed: {e}")

        for t in cached_tracks:
            artists = t.get("artists") or []
            album = t.get("album") or {}
            images = album.get("images") or []
            results["tracks"].append({
                "id": t.get("id"),
                "name": t.get("name"),
                "artist": artists[0].get("name") if artists else "Unknown",
                "artist_id": artists[0].get("id") if artists else None,
                "image_url": images[0].get("url") if images else None,
            })

        for a in cached_artists:
            images = a.get("images") or []
            results["artists"].append({
                "id": a.get("id"),
                "name": a.get("name"),
                "genres": a.get("genres") or [],
                "image_url": images[0].get("url") if images else None,
            })

        return JSONResponse(results)

    router = router_instance
    return router
