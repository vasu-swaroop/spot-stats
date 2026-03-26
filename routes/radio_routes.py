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
from typing import Dict, Optional

from fastapi import HTTPException, Body
from fastapi.responses import JSONResponse

from models.radio_models import (
    FeedbackRequest,
    RadioQueueResponse,
    RadioSessionResponse,
    RadioStateSummary,
    RadioTrack,
    StartRadioRequest,
    TargetFeatures,
    QueueRequest,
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
    # Augmented with SQLite persistence via spotify_service
    sessions: Dict[str, RadioState] = {}

    def _get_session(session_id: str) -> Optional[RadioState]:
        if session_id in sessions:
            return sessions[session_id]
        data = spotify_service.get_radio_session(session_id)
        if data:
            state = RadioState.from_dict(data)
            sessions[session_id] = state
            return state
        return None

    def _persist_session(state: RadioState):
        sessions[state.session_id] = state
        spotify_service.save_radio_session(state.session_id, state.to_dict())

    # ------------------------------------------------------------------
    # GET /api/v1/radio/spotify-queue
    # ------------------------------------------------------------------
    @router_instance.get("/api/v1/radio/spotify-queue")
    async def get_spotify_queue(token: str):
        """
        Fetch the user's actual Spotify playback queue.
        """
        token, refreshed = spotify_service.get_validated_token(token)
        sp = spotify_service.get_client(token)
        
        try:
            queue_data = spotify_service.get_player_queue(sp)
            if not queue_data:
                res_data = {"currently_playing": None, "queue": []}
                if refreshed: res_data["new_token"] = token
                return JSONResponse(res_data)
                
            currently_playing = queue_data.get("currently_playing")
            cp_model = _track_to_model(currently_playing) if currently_playing else None
            
            queue_list = queue_data.get("queue") or []
            queue_models = [_track_to_model(t) for t in queue_list]
            
            res_data = {
                "currently_playing": cp_model.model_dump() if cp_model else None,
                "queue": [t.model_dump() for t in queue_models]
            }
            if refreshed:
                res_data["new_token"] = token
            return JSONResponse(res_data)
        except Exception as e:
            print(f"ERROR in get_spotify_queue: {e}")
            raise HTTPException(status_code=500, detail=str(e))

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
        token, refreshed = spotify_service.get_validated_token(token)
        sp = spotify_service.get_client(token)
        state = RadioState(session_id=str(uuid.uuid4()))
        
        # Populate country from profile
        try:
            profile = spotify_service.get_user_profile(token)
            if profile and profile.get("country"):
                state.country = profile["country"]
        except Exception as profile_err:
            print(f"[RadioRoutes] Failed to fetch profile country: {profile_err}")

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

        try:
            # Fetch initial recommendations
            raw_tracks, fallback = await radio_engine.get_recommendations(
                state, spotify_service, sp, limit=20
            )

            state.pushed_track_ids = [t["id"] for t in raw_tracks if t.get("id")]
            _persist_session(state)

            queue = [_track_to_model(t) for t in raw_tracks]

            return RadioSessionResponse(
                session_id=state.session_id,
                queue=queue,
                state=_state_to_summary(state),
                fallback_mode=fallback,
                new_token=token if refreshed else None
            )
        except Exception as e:
            print(f"ERROR in start_radio: {e}")
            if isinstance(e, HTTPException):
                raise e
            
            # Map common errors or preserve status
            status_code = getattr(e, "http_status", 500)
            if status_code not in [400, 401, 403, 404, 429, 500, 503]:
                status_code = 500
            
            detail = str(e)
            if "Forbidden" in detail or "403" in detail:
                 detail = (f"Spotify API Forbidden (403): {detail}. Ensure your token has all required scopes "
                           "AND that your account is added as a tester in the Spotify Developer Dashboard if the app is in Development Mode.")
            
            raise HTTPException(status_code=status_code, detail=detail)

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
        token, refreshed = spotify_service.get_validated_token(token)
        sp = spotify_service.get_client(token)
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
        
        # Populate country from profile
        try:
            profile = spotify_service.get_user_profile(token)
            if profile and profile.get("country"):
                state.country = profile["country"]
        except Exception as profile_err:
            print(f"[RadioRoutes] Failed to fetch profile country: {profile_err}")

        state.seed_tracks.append(track_id)
        
        artists = current_item.get("artists") or []
        for a in artists:
            if a.get("id") and a["id"] not in state.seed_artists:
                state.seed_artists.append(a["id"])

        # Create session
        _persist_session(state)

        try:
            # Fetch recommendations
            raw_tracks, fallback = await radio_engine.get_recommendations(
                state, spotify_service, sp, limit=20
            )

            # Initial pushed IDs
            state.pushed_track_ids = [track_id] + [t["id"] for t in raw_tracks if t.get("id")]
            _persist_session(state)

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
                new_token=token if refreshed else None
            )
        except Exception as e:
            print(f"ERROR in take_over_player: {e}")
            if isinstance(e, HTTPException):
                raise e
                
            status_code = getattr(e, "http_status", 500)
            if status_code not in [400, 401, 403, 404, 429, 500, 503]:
                status_code = 500
            
            detail = str(e)
            if "Forbidden" in detail or "403" in detail:
                 detail = (f"Spotify API Forbidden (403): {detail}. Ensure your token has all required scopes "
                           "AND that your account is added as a tester in the Spotify Developer Dashboard if the app is in Development Mode.")
            
            raise HTTPException(status_code=status_code, detail=detail)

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
        state = _get_session(session_id)
        if not state:
            raise HTTPException(status_code=404, detail="Session not found")

        from logic.radio import REFILL_THRESHOLD

        token, refreshed = spotify_service.get_validated_token(token)
        fallback = False

        # Refill if client signals queue is running low
        tracks = []
        if remaining < REFILL_THRESHOLD:
            sp = spotify_service.get_client(token)
            tracks, fallback = await radio_engine.get_recommendations(
                state, spotify_service, sp, limit=20
            )
            _persist_session(state)

        queue = [_track_to_model(t) for t in tracks]

        # Try to get player queue size
        q_size = 0
        try:
            sp = spotify_service.get_client(token)
            q = spotify_service.get_player_queue(sp)
            if q and "queue" in q:
                q_size = len(q["queue"])
        except Exception:
            pass

        return RadioQueueResponse(
            session_id=session_id,
            queue=queue,
            queue_size=len(queue),
            fallback_mode=fallback,
            spotify_queue_size=q_size,
            new_token=token if refreshed else None
        )

    # ------------------------------------------------------------------
    # POST /api/v1/radio/{session_id}/feedback
    # ------------------------------------------------------------------
    @router_instance.post("/api/v1/radio/{session_id}/feedback", response_model=RadioSessionResponse)
    async def post_feedback(session_id: str, body: FeedbackRequest, token: str):
        """
        Apply user feedback and return a refreshed queue based on new state.
        """
        state = _get_session(session_id)
        if not state:
            raise HTTPException(status_code=404, detail="Session not found")


        radio_engine.apply_feedback(
            state=state,
            spotify_service=spotify_service,
            feedback=body.feedback.value,
            track_id=body.track_id,
            artist_id=body.artist_id,
            track_name=body.track_name or "",
            artist_name=body.artist_name or "",
        )

        token, refreshed = spotify_service.get_validated_token(token)
        sp = spotify_service.get_client(token)
        print(f"[RadioRoutes] Feedbk: session={session_id}, track={body.track_id}, auto_override={body.auto_override}")
        raw_tracks, fallback = await radio_engine.get_recommendations(
            state, spotify_service, sp, limit=20
        )
        _persist_session(state)

        if getattr(body, "auto_override", False):
            # Record newly recommended tracks as pushed
            new_ids = [t["id"] for t in raw_tracks if t.get("id")]
            # Don't duplicate in pushed history if they happen to appear again
            for nid in new_ids:
                if nid not in state.pushed_track_ids:
                    state.pushed_track_ids.append(nid)

            try:
                playback = spotify_service.get_current_playback(sp)
                if playback and playback.get("is_playing") and playback.get("item"):
                    current_item = playback["item"]
                    current_tid = current_item.get("id")
                    
                    if current_item.get("type") == "track":
                        progress_ms = playback.get("progress_ms", 0)
                        
                        # Sequential logic: find where we are in our pushed history
                        # We want the Spotify queue to be [Current] + [Remaining pushed IDs]
                        # We also prune the history to keep the list under 100 for start_playback
                        if current_tid in state.pushed_track_ids:
                            idx = state.pushed_track_ids.index(current_tid)
                            # Slide the window! We only care about current + future
                            state.pushed_track_ids = state.pushed_track_ids[idx:]
                            remaining_pushed_ids = state.pushed_track_ids[1:]
                        else:
                            # If current track was NOT part of our session (manual injection?),
                            # just use our new recommendations.
                            remaining_pushed_ids = new_ids

                        # Limit to ~80 future tracks to be safe (total 81 URIs)
                        queue_uris = [current_item["uri"]] + [f"spotify:track:{tid}" for tid in remaining_pushed_ids[:80]]
                        print(f"[RadioRoutes] sequential push: {len(queue_uris)} URIs starting from {current_tid}. Pruned history.")
                        spotify_service.replace_player_context(sp, queue_uris, progress_ms)
            except Exception as e:
                print(f"[RadioRoutes] Auto-override failed: {e}")

        queue = [_track_to_model(t) for t in raw_tracks]

        # Try to get player queue size
        q_size = 0
        try:
            q = spotify_service.get_player_queue(sp)
            if q and "queue" in q:
                q_size = len(q["queue"])
        except Exception:
            pass

        return RadioSessionResponse(
            session_id=session_id,
            queue=queue,
            state=_state_to_summary(state),
            fallback_mode=fallback,
            spotify_queue_size=q_size,
            new_token=token if refreshed else None
        )

    # ------------------------------------------------------------------
    # POST /api/v1/radio/{session_id}/add-to-queue
    # ------------------------------------------------------------------
    @router_instance.post("/api/v1/radio/{session_id}/add-to-queue")
    async def add_to_spotify_queue(
        session_id: str, 
        token: str, 
        body: Optional[QueueRequest] = Body(None),
        track_id: Optional[str] = None,
        preempt: bool = False
    ):
        """
        Push a single track into the user's active Spotify player queue.
        Supports preempting (play next) or appending at the end.
        Handles both JSON body (standard) and query params (as seen in some requests).
        """
        if body:
            tid = body.track_id
            is_preempt = body.preempt
        elif track_id:
            tid = track_id
            is_preempt = preempt
        else:
            raise HTTPException(status_code=422, detail="Missing track_id in body or query params")

        state = _get_session(session_id)
        if not state:
            raise HTTPException(status_code=404, detail="Session not found")

        token, refreshed = spotify_service.get_validated_token(token)
        sp = spotify_service.get_client(token)
        track_uri = f"spotify:track:{tid}"
        
        position = 0
        if is_preempt:
            # Preempt: Try to insert track at the top of the upcoming queue
            try:
                playback = spotify_service.get_current_playback(sp)
                queue_data = spotify_service.get_player_queue(sp)
                
                if playback and playback.get("is_playing") and playback.get("item"):
                    current_item = playback["item"]
                    progress_ms = playback.get("progress_ms", 0)
                    
                    # Upcoming tracks
                    upcoming_uris = []
                    if queue_data and "queue" in queue_data:
                        upcoming_uris = [t["uri"] for t in queue_data["queue"] if t.get("uri")]
                    
                    # New queue: [Current] + [New Track] + [Rest]
                    # Note: We filter out duplicates of the new track from the rest of the queue to avoid double playing
                    # (Spotify doesn't allow many URIs in start_playback anyway, limit to 50 for safety)
                    filtered_rest = [uri for uri in upcoming_uris if uri != track_uri]
                    new_uris = [current_item["uri"], track_uri] + filtered_rest
                    
                    ok = spotify_service.replace_player_context(sp, new_uris[:50], progress_ms)
                    if ok:
                        position = 1
                    else:
                        # Fallback to appending if replace fails
                        ok = spotify_service.add_track_to_queue(sp, track_uri)
                        position = len(upcoming_uris) + 1
                else:
                    # No active playback? Just add to queue then.
                    ok = spotify_service.add_track_to_queue(sp, track_uri)
                    position = 1
            except Exception as e:
                print(f"[RadioRoutes] Preempt failed: {e}")
                ok = spotify_service.add_track_to_queue(sp, track_uri)
                position = -1 # Unknown
        else:
            # Normal append
            ok = spotify_service.add_track_to_queue(sp, track_uri)
            # Try to get queue size for position
            try:
                q = spotify_service.get_player_queue(sp)
                if q and "queue" in q:
                    position = len(q["queue"]) # Already has the track added maybe? 
                    # Actually sp.add_to_queue appends. 
                    # If we just called it, the position is roughly the old queue length + 1.
            except Exception:
                position = -1

        if not ok:
            raise HTTPException(
                status_code=503,
                detail="Could not add to queue. Ensure Spotify is open and playing on an active device.",
            )

        res_data = {
            "success": True, 
            "track_id": tid, 
            "preempted": is_preempt,
            "position": position
        }
        if refreshed:
            res_data["new_token"] = token
        return JSONResponse(res_data)

    # ------------------------------------------------------------------
    # POST /api/v1/radio/{session_id}/queue-all
    # ------------------------------------------------------------------
    @router_instance.post("/api/v1/radio/{session_id}/queue-all")
    async def queue_all_tracks(session_id: str, token: str, track_ids: list[str] = Body(...)):
        """
        Add a list of track IDs to the Spotify queue in order.
        """
        print(f"[RadioRoutes] ENTER queue_all_tracks: session={session_id}")
        state = _get_session(session_id)
        if not state:
            raise HTTPException(status_code=404, detail="Session not found")


        token, refreshed = spotify_service.get_validated_token(token)
        sp = spotify_service.get_client(token)
        added = 0
        failed = 0
        print(f"[RadioRoutes] Queueing {len(track_ids)} tracks for session {session_id}")
        for tid in track_ids:
            uri = f"spotify:track:{tid}"
            ok = spotify_service.add_track_to_queue(sp, uri)
            if ok:
                added += 1
                print(f"  [+] Queued: {tid}")
            else:
                failed += 1
                print(f"  [!] Failed: {tid}")
        
        print(f"[RadioRoutes] Result: {added} added, {failed} failed.")
        res_data = {"added": added, "failed": failed}
        if refreshed:
            res_data["new_token"] = token
        return JSONResponse(res_data)

    # ------------------------------------------------------------------
    # POST /api/v1/radio/{session_id}/sync-playlist
    # ------------------------------------------------------------------
    @router_instance.post("/api/v1/radio/{session_id}/sync-playlist")
    async def sync_playlist(session_id: str, token: str, track_ids: list[str] = Body(...)):
        """
        Create (or update) the '🎙 SpotStats Radio' playlist with the given track IDs.
        Returns the playlist URL so the user can open it in Spotify.
        """
        state = _get_session(session_id)
        if not state:
            raise HTTPException(status_code=404, detail="Session not found")

        token, refreshed = spotify_service.get_validated_token(token)
        sp = spotify_service.get_client(token)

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
            res_data = {
                "success": True,
                "playlist_id": playlist_id,
                "playlist_url": external_url,
                "track_count": len(track_uris),
            }
            if refreshed:
                res_data["new_token"] = token
            return JSONResponse(res_data)
        except Exception as e:
            raise HTTPException(status_code=500, detail=str(e))

    # ------------------------------------------------------------------
    # GET /api/v1/radio/{session_id}/state
    # ------------------------------------------------------------------
    @router_instance.get("/api/v1/radio/{session_id}/state")
    async def get_state(session_id: str, token: str):
        """Return the current RadioState summary for a session."""
        state = _get_session(session_id)
        if not state:
            raise HTTPException(status_code=404, detail="Session not found")
        
        # Try to get player queue size
        q_size = 0
        try:
            token, refreshed = spotify_service.get_validated_token(token)
            sp = spotify_service.get_client(token)
            q = spotify_service.get_player_queue(sp)
            if q and "queue" in q:
                q_size = len(q["queue"])
        except Exception:
            pass

        data = _state_to_summary(state).model_dump()
        data["spotify_queue_size"] = q_size
        if refreshed:
            data["new_token"] = token
        return data

    # ------------------------------------------------------------------
    # POST /api/v1/radio/{session_id}/skip
    # ------------------------------------------------------------------
    @router_instance.post("/api/v1/radio/{session_id}/skip")
    async def skip_track(session_id: str, token: str):
        """
        Skip the currently playing track in Spotify.
        Used by Autopilot mode when user gives a 'less_like_this' / dislike signal.
        """
        state = _get_session(session_id)
        if not state:
            raise HTTPException(status_code=404, detail="Session not found")


        token, refreshed = spotify_service.get_validated_token(token)
        sp = spotify_service.get_client(token)
        try:
            ok = spotify_service.skip_player_track(sp)
            if not ok:
                raise Exception("Service skip failed")
            res_data = {"success": True}
            if refreshed:
                res_data["new_token"] = token
            return JSONResponse(res_data)
        except Exception as e:
            print(f"[RadioRoutes] Skip failed: {e}")
            raise HTTPException(status_code=503, detail=f"Could not skip track: {e}")

    # ------------------------------------------------------------------
    # DELETE /api/v1/radio/{session_id}
    # ------------------------------------------------------------------
    @router_instance.delete("/api/v1/radio/{session_id}")
    async def end_session(session_id: str):
        """Terminate a radio session and clean up server state."""
        sessions.pop(session_id, None)
        spotify_service.delete_radio_session(session_id)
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
        results: dict = {"tracks": [], "artists": []}
        refreshed = False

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
                    token, refreshed = spotify_service.get_validated_token(token)
                    sp = spotify_service.get_client(token)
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

        if refreshed:
            results["new_token"] = token
        return JSONResponse(results)


    router = router_instance
    return router
