"""Vibe profiling routes - /api/v1/vibe/current endpoint."""

from fastapi import HTTPException
from typing import List, Dict, Any
import random
import sqlite3
import json
import asyncio

from models.vibe_models import VibeProfile


router = None  # Will be set during app initialization


def get_router():
    """Initialize and return the router."""
    global router
    if router is None:
        from fastapi import APIRouter
        from services.spotify import SpotifyService
        from logic.vibe import VibeEngine
        from logic.analytics import AnalyticsEngine

        router_instance = APIRouter()
        spotify_service = SpotifyService()
        vibe_engine = VibeEngine()
        analytics_engine = AnalyticsEngine()

        @router_instance.get("/api/v1/vibe/current", response_model=VibeProfile)
        async def get_current_vibe(token: str, time_range: str = "recent", refresh: bool = False):
            import spotipy
            sp = spotify_service.get_client(token)
            try:
                all_tracks = []

                # Fetch recent tracks using cached service method
                recent_data_items = spotify_service.fetch_recent_tracks(sp, limit=50)
                if recent_data_items:
                    all_tracks.extend(recent_data_items)

                # Add top tracks from all time ranges using cached service methods
                for sp_range in ["short_term", "medium_term", "long_term"]:
                    top_items = spotify_service.fetch_top_tracks(sp, limit=50, time_range=sp_range)
                    if top_items:
                        all_tracks.extend(top_items)

                # Add saved tracks
                saved = spotify_service.fetch_saved_tracks(sp, limit=150)
                if saved:
                    all_tracks.extend(saved)

                # Get long-term top artists
                top_artist_ids = set()
                long_term_artists = spotify_service.fetch_top_artists(sp, limit=50, time_range="long_term")
                if long_term_artists:
                    top_artist_ids = {a['id'] for a in long_term_artists}

                # Load historical data if needed (Owner only)
                historical_raw = []
                if (time_range == "long" or refresh) and spotify_service.is_owner(token):
                    historical_raw = spotify_service.load_historical_data()
                    if len(historical_raw) > 5000:
                        historical_raw = random.sample(historical_raw, 5000)
                elif time_range == "long" or refresh:
                    print("ℹ️ VIBE: Restricting historical data for non-owner user.")

                # Deduplicate tracks
                unique_tracks = {}
                for t in all_tracks:
                    track_obj = t.get('track', t)
                    tid = track_obj.get('id') if track_obj else None
                    if tid and tid not in unique_tracks:
                        unique_tracks[tid] = t

                tracks_for_vibe = list(unique_tracks.values())
                track_ids = list(unique_tracks.keys())

                # Handle empty track case with fallback to cached data
                if not track_ids:
                    with sqlite3.connect(spotify_service.db_path) as conn:
                        rows = conn.execute("SELECT features_json FROM audio_features ORDER BY timestamp DESC LIMIT 50").fetchall()
                        if rows:
                            fallback_features = [json.loads(row[0]) for row in rows]
                            cached_tracks = spotify_service.get_cached_tracks(limit=50)
                            cached_artists = spotify_service.get_cached_artists(limit=50)
                            profile = vibe_engine.process_vibe(fallback_features, cached_artists, cached_tracks, top_artist_ids=top_artist_ids)
                            return VibeProfile(**profile)
                    return vibe_engine.process_vibe([], top_artist_ids=top_artist_ids)

                # Extract artist IDs from tracks
                artist_ids = []
                for item in tracks_for_vibe:
                    track_obj = item.get('track', item)
                    if track_obj and 'artists' in track_obj and track_obj['artists']:
                        aid = track_obj['artists'][0].get('id')
                        if aid:
                            artist_ids.append(aid)
                if artist_ids:
                    artist_ids = list(set(artist_ids))

                # Fetch audio features and artists concurrently
                features, artists = await asyncio.gather(
                    spotify_service.fetch_audio_features(sp, track_ids, force_refresh=refresh),
                    spotify_service.fetch_artists(sp, artist_ids)
                )

                # Cache fetched data
                spotify_service.cache_tracks(tracks_for_vibe)
                if artists:
                    spotify_service.cache_artists(artists)

                # Process historical data for chronobiology
                historical_processed = analytics_engine.preprocess_listening_data(historical_raw)
                historical_artists = []
                if historical_processed:
                    from collections import Counter
                    hist_artist_names = [t['artist'] for t in historical_processed if t.get('artist')]
                    top_hist_artists = [name for name, count in Counter(hist_artist_names).most_common(20)]
                    cached_artists = spotify_service.get_cached_artists(limit=100)
                    artist_name_to_obj = {a['name']: a for a in cached_artists}
                    for name in top_hist_artists:
                        if name in artist_name_to_obj:
                            historical_artists.append(artist_name_to_obj[name])

                # Combine live and historical artists
                all_vibe_artists = artists + [a for a in historical_artists if a['id'] not in [live['id'] for live in artists]]
                profile = vibe_engine.process_vibe(features, all_vibe_artists, tracks=tracks_for_vibe, top_artist_ids=top_artist_ids)

                # Detect simulation mode based on artist names
                is_sim = any("Unknown Artist (" in a.get('name', '') for a in all_vibe_artists)
                profile['simulation_mode'] = is_sim

                # Get chronobiology from historical data if available
                if historical_processed:
                    profile_h = vibe_engine.process_vibe(features, artists, tracks=historical_processed, top_artist_ids=top_artist_ids)
                    profile['chronobiology'] = profile_h.get('chronobiology', [])
                    profile['discovery_score'] = profile_h.get('discovery_score', 50)

                return VibeProfile(**profile)

            except Exception as e:
                print(f"⚠️ VIBE FETCH: Live API failed ({e}). Falling back to purely historical data.")
                try:
                    # Fallback: use only historical data
                    historical_raw = spotify_service.load_historical_data()
                    if not historical_raw:
                        raise e

                    historical_processed = analytics_engine.preprocess_listening_data(historical_raw)

                    # Sub-sample for vibe calculation to keep it fast
                    vibe_tracks = historical_raw
                    if len(vibe_tracks) > 2000:
                        vibe_tracks = random.sample(vibe_tracks, 2000)

                    profile = vibe_engine.process_vibe([], tracks=historical_processed)
                    profile['simulation_mode'] = True
                    profile['description'] = "Historical Neural Link: Currently analyzing your offline archive. Connect live for real-time vibe tracking."

                    return VibeProfile(**profile)

                except Exception as inner_e:
                    import traceback
                    traceback.print_exc()
                    raise HTTPException(status_code=400, detail=f"Both live and historical data failed: {str(inner_e)}")

        router = router_instance
    return router
