import os
import spotipy
import asyncio
import sqlite3
import json
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from typing import List, Optional, Dict, Any
from pydantic import BaseModel
from dotenv import load_dotenv
from services.spotify import SpotifyService
from logic.vibe import VibeEngine
from logic.analytics import AnalyticsEngine
from services.llm import LLMService
from logic.llm_analytics import LLMAnalyticsEngine

from fastapi.exceptions import RequestValidationError

load_dotenv(override=True)

app = FastAPI(title="Ultimate Spotify Analyzer API")

@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    exc_str = f'{exc}'.replace('\n', ' ').replace('   ', ' ')
    print(f"❌ VALIDATION ERROR: {exc_str}")
    return JSONResponse(
        status_code=422,
        content={"detail": exc.errors(), "body": exc_str}
    )

app.mount("/static", StaticFiles(directory="static"), name="static")
spotify_service = SpotifyService()
vibe_engine = VibeEngine()
analytics_engine = AnalyticsEngine()
llm_service = LLMService()
llm_analytics = LLMAnalyticsEngine()

print(f"DEBUG: Using Redirect URI: {os.getenv('SPOTIPY_REDIRECT_URI')}")

allowed_origins_env = os.getenv("ALLOWED_ORIGINS")
if allowed_origins_env:
    allowed_origins = [o.strip() for o in allowed_origins_env.split(",") if o.strip()]
    allow_credentials = True
    print(f"CORS configured for origins: {allowed_origins}")
else:
    allowed_origins = ["*"]
    allow_credentials = False
    print("CORS configured to allow all origins (ALLOWED_ORIGINS not set).")

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=allow_credentials,
    allow_methods=["*"],
    allow_headers=["*"],
)

class VibeProfile(BaseModel):
    archetype: str
    energy_level: float
    valence_level: float
    danceability_level: float
    tempo: float
    acousticness_level: float
    speechiness_level: float
    description: str
    musical_signature: str = ""
    insights: List[str]
    traits: List[str]
    track_count: int = 0
    color: str = "#1DB954"
    genres: Optional[List[Dict[str, Any]]] = []
    niche_factor: Optional[int] = None
    discovery_score: int = 50
    neural_palette: List[str] = ["#1DB954", "#191414", "#FFFFFF"]
    chronobiology: List[Dict[str, Any]] = []
    simulation_mode: bool = False

class AnalyticsSession(BaseModel):
    session_id: int
    start_time: str
    end_time: str
    total_ms: float
    track_count: int
    unique_artists: List[str]
    skip_count: int

class AnalyticsSummary(BaseModel):
    total_minutes: float
    track_count: int
    skip_rate: float
    top_hour: Optional[int]
    top_weekday: Optional[int]
    simulation_mode: bool = False

class HeatmapData(BaseModel):
    hour: int
    weekday: int
    count: int

class TransitionData(BaseModel):
    source: str
    target: str
    weight: int

class EvolutionData(BaseModel):
    year: int
    minutes_played: float
    track_count: int
    top_artist: str

class DiscoveryData(BaseModel):
    month: str
    new_artists: int

@app.get("/", response_class=HTMLResponse)
async def root():
    with open("static/index.html", "r") as f:
        return f.read()

@app.get("/api/v1/login")
async def login(request: Request, redirect: bool = False):
    auth_manager = spotify_service.get_auth_manager()
    auth_url = auth_manager.get_authorize_url()
    if redirect:
        return RedirectResponse(auth_url)
    return {"auth_url": auth_url}

@app.get("/callback")
async def callback(code: Optional[str] = None, error: Optional[str] = None):
    if error:
        return HTMLResponse(content=f"<h1>Error: {error}</h1>")
    if not code:
        raise HTTPException(status_code=400, detail="Missing authorization code.")
    auth_manager = spotify_service.get_auth_manager()
    token_info = auth_manager.get_access_token(code)
    return RedirectResponse(url=f"/?token={token_info['access_token']}")

@app.get("/api/v1/vibe/current", response_model=VibeProfile)
async def get_current_vibe(token: str, time_range: str = "recent", refresh: bool = False):
    sp = spotipy.Spotify(auth=token)
    try:
        all_tracks = []
        recent_data = sp.current_user_recently_played(limit=50)
        if recent_data and 'items' in recent_data:
            all_tracks.extend(recent_data['items'])
        
        for sp_range in ["short_term", "medium_term", "long_term"]:
            top_data = sp.current_user_top_tracks(limit=50, time_range=sp_range)
            if top_data and 'items' in top_data:
                all_tracks.extend(top_data['items'])
        
        saved = spotify_service.fetch_saved_tracks(sp, limit=150)
        if saved:
            all_tracks.extend(saved)

        top_artist_ids = set()
        long_term_artists = sp.current_user_top_artists(limit=50, time_range="long_term")
        if long_term_artists and 'items' in long_term_artists:
            top_artist_ids = {a['id'] for a in long_term_artists['items']}

        historical_raw = []
        if time_range == "long" or refresh:
            historical_raw = spotify_service.load_historical_data()
            if len(historical_raw) > 5000:
                import random
                historical_raw = random.sample(historical_raw, 5000)

        unique_tracks = {}
        for t in all_tracks:
            track_obj = t.get('track', t)
            tid = track_obj.get('id') if track_obj else None
            if tid and tid not in unique_tracks:
                unique_tracks[tid] = t
        
        tracks_for_vibe = list(unique_tracks.values())
        track_ids = list(unique_tracks.keys())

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

        artist_ids = []
        for item in tracks_for_vibe:
            track_obj = item.get('track', item)
            if track_obj and 'artists' in track_obj and track_obj['artists']:
                aid = track_obj['artists'][0].get('id')
                if aid: artist_ids.append(aid)
        if artist_ids:
            artist_ids = list(set(artist_ids))

        features, artists = await asyncio.gather(
            spotify_service.fetch_audio_features(sp, track_ids, force_refresh=refresh),
            spotify_service.fetch_artists(sp, artist_ids)
        )

        spotify_service.cache_tracks(tracks_for_vibe)
        if artists:
            spotify_service.cache_artists(artists)

        historical_processed = analytics_engine.preprocess_listening_data(historical_raw)
        historical_artists = []
        if historical_processed:
            from collections import Counter
            hist_artist_names = [t['artist'] for t in historical_processed if t.get('artist')]
            top_hist_artists = [name for name, count in Counter(hist_artist_names).most_common(20)]
            cached_artists = spotify_service.get_cached_artists(limit=100)
            artist_name_to_obj = {a['name']: a for a in cached_artists}
            for name in top_hist_artists:
                if name in artist_name_to_obj: historical_artists.append(artist_name_to_obj[name])
        
        all_vibe_artists = artists + [a for a in historical_artists if a['id'] not in [live['id'] for live in artists]]
        profile = vibe_engine.process_vibe(features, all_vibe_artists, tracks=tracks_for_vibe, top_artist_ids=top_artist_ids)
        
        # Detect Simulation Mode: Check if any artist names contain the mock indicator
        is_sim = any("Unknown Artist (" in a.get('name', '') for a in all_vibe_artists)
        profile['simulation_mode'] = is_sim

        if historical_processed:
            profile_h = vibe_engine.process_vibe(features, artists, tracks=historical_processed, top_artist_ids=top_artist_ids)
            profile['chronobiology'] = profile_h.get('chronobiology', [])
            profile['discovery_score'] = profile_h.get('discovery_score', 50)

        return VibeProfile(**profile)
    except Exception as e:
        print(f"⚠️ VIBE FETCH: Live API failed ({e}). Falling back to purely historical data.")
        try:
            historical_raw = spotify_service.load_historical_data()
            if not historical_raw:
                raise e
            
            # Process historical data as the primary source
            historical_processed = analytics_engine.preprocess_listening_data(historical_raw)
            
            # Sub-sample for vibe calculation to keep it fast
            vibe_tracks = historical_raw
            if len(vibe_tracks) > 2000:
                import random
                vibe_tracks = random.sample(vibe_tracks, 2000)
            
            # Since we don't have audio features for all historical tracks (unless cached),
            # the VibeEngine might return something limited. 
            # But the Analytics features (Heatmap, Discovery) will work.
            
            profile = vibe_engine.process_vibe([], tracks=historical_processed)
            profile['simulation_mode'] = True
            profile['description'] = "Historical Neural Link: Currently analyzing your offline archive. Connect live for real-time vibe tracking."
            
            return VibeProfile(**profile)
        except Exception as inner_e:
            import traceback
            traceback.print_exc()
            raise HTTPException(status_code=400, detail=f"Both live and historical data failed: {str(inner_e)}")

@app.get("/api/v1/top/{type}")
async def get_top_data(type: str, token: str, time_range: str = "medium_term", limit: int = 50):
    sp = spotipy.Spotify(auth=token)
    if type == "tracks":
        data = spotify_service.fetch_top_tracks(sp, limit=limit, time_range=time_range)
        if data:
            spotify_service.cache_tracks(data)
        else:
            data = spotify_service.get_cached_tracks(limit=limit)
    else:
        data = spotify_service.fetch_top_artists(sp, limit=limit, time_range=time_range)
        if data:
            spotify_service.cache_artists(data)
        else:
            data = spotify_service.get_cached_artists(limit=limit)
    return data

@app.get("/api/v1/recent")
async def get_recent_tracks(token: str, limit: int = 50):
    sp = spotipy.Spotify(auth=token)
    tracks = spotify_service.fetch_recent_tracks(sp, limit=limit)
    if tracks:
        spotify_service.cache_tracks(tracks)
    else:
        tracks = [{"track": t} for t in spotify_service.get_cached_tracks(limit=limit)]
    return tracks

@app.get("/api/v1/analytics/sessions", response_model=List[AnalyticsSession])
async def get_analytics_sessions(token: str, include_historical: bool = True):
    all_raw_tracks = []
    try:
        sp = spotipy.Spotify(auth=token)
        recent = sp.current_user_recently_played(limit=50)
        if recent and 'items' in recent:
            all_raw_tracks.extend(recent['items'])
    except Exception as e:
        print(f"⚠️ SESSIONS: Live API failed: {e}")

    if include_historical:
        historical = spotify_service.load_historical_data()
        if len(historical) > 10000:
            import random
            historical = random.sample(historical, 10000)
        all_raw_tracks.extend(historical)
    
    if not all_raw_tracks:
        return []
        
    processed = analytics_engine.preprocess_listening_data(all_raw_tracks)
    sessions = analytics_engine.sessionize_data(processed)
    results = []
    for s in sessions[-100:]:
        s_copy = s.copy()
        s_copy['start_time'] = s['start_time'].isoformat()
        s_copy['end_time'] = s['end_time'].isoformat()
        results.append(s_copy)
    return results

@app.get("/api/v1/analytics/summary", response_model=AnalyticsSummary)
async def get_analytics_summary(token: str, include_historical: bool = True):
    all_raw_tracks = []
    try:
        sp = spotipy.Spotify(auth=token)
        recent = sp.current_user_recently_played(limit=50)
        if recent and 'items' in recent:
            all_raw_tracks.extend(recent['items'])
    except Exception as e:
        print(f"⚠️ SUMMARY: Live API failed: {e}")

    if include_historical:
        historical = spotify_service.load_historical_data()
        if len(historical) > 20000:
            import random
            historical = random.sample(historical, 20000)
        all_raw_tracks.extend(historical)
    
    if not all_raw_tracks:
        return AnalyticsSummary(total_minutes=0, track_count=0, skip_rate=0, top_hour=0, top_weekday=0)
        
    processed = analytics_engine.preprocess_listening_data(all_raw_tracks)
    return analytics_engine.get_summary_stats(processed)

@app.get("/api/v1/analytics/heatmap", response_model=List[HeatmapData])
async def get_analytics_heatmap(token: str, include_historical: bool = True):
    all_raw_tracks = []
    try:
        sp = spotipy.Spotify(auth=token)
        recent = sp.current_user_recently_played(limit=50)
        if recent and 'items' in recent:
            all_raw_tracks.extend(recent['items'])
    except Exception as e:
        print(f"⚠️ ANALYTICS HEATMAP: Live check failed: {e}")

    if include_historical:
        historical = spotify_service.load_historical_data()
        if len(historical) > 20000:
            import random
            historical = random.sample(historical, 20000)
        all_raw_tracks.extend(historical)
        
    if not all_raw_tracks:
        return []
        
    processed = analytics_engine.preprocess_listening_data(all_raw_tracks)
    from collections import Counter
    counts = Counter([(t['hour'], t['weekday']) for t in processed])
    return [{"hour": h, "weekday": w, "count": c} for (h, w), c in counts.items()]

@app.get("/api/v1/analytics/transitions", response_model=List[TransitionData])
async def get_analytics_transitions(token: str, limit: int = 50):
    all_raw_tracks = []
    try:
        sp = spotipy.Spotify(auth=token)
        recent = sp.current_user_recently_played(limit=50)
        if recent and 'items' in recent:
            all_raw_tracks.extend(recent['items'])
    except Exception as e:
        print(f"⚠️ ANALYTICS TRANSITIONS: Live check failed: {e}")

    historical = spotify_service.load_historical_data()
    if len(historical) > 10000:
        import random
        historical = random.sample(historical, 10000)
    all_raw_tracks.extend(historical)
    
    if not all_raw_tracks:
        return []

    processed = analytics_engine.preprocess_listening_data(all_raw_tracks)
    transitions = []
    for i in range(len(processed) - 1):
        t1, t2 = processed[i], processed[i+1]
        if (t2['start_ts'] - t1['end_ts']).total_seconds() < 1800:
            transitions.append((f"{t1['artist']} - {t1['name']}", f"{t2['artist']} - {t2['name']}"))
    from collections import Counter
    top_transitions = Counter(transitions).most_common(limit)
    return [{"source": s, "target": t, "weight": c} for (s, t), c in top_transitions]

@app.get("/api/v1/analytics/evolution", response_model=List[EvolutionData])
async def get_analytics_evolution(token: str):
    historical = spotify_service.load_historical_data()
    processed = analytics_engine.preprocess_listening_data(historical)
    return analytics_engine.get_evolution_stats(processed)

@app.get("/api/v1/analytics/discovery", response_model=List[DiscoveryData])
async def get_analytics_discovery(token: str):
    historical = spotify_service.load_historical_data()
    processed = analytics_engine.preprocess_listening_data(historical)
    return analytics_engine.get_discovery_stats(processed)

@app.get("/api/v1/llm/session-intent")
async def get_llm_session_intent(token: str):
    all_raw_tracks = []
    try:
        sp = spotipy.Spotify(auth=token)
        recent = sp.current_user_recently_played(limit=50)
        if recent and 'items' in recent:
            all_raw_tracks.extend(recent['items'])
    except Exception:
        pass
    
    historical = spotify_service.load_historical_data()
    all_raw_tracks.extend(historical[:100]) # Sample for sessionizing
    
    processed = analytics_engine.preprocess_listening_data(all_raw_tracks)
    sessions = analytics_engine.sessionize_data(processed)
    
    if not sessions:
        return {"intent": "No active session detected", "classification": "unknown"}
    
    latest_session = sessions[-1]
    prompt = llm_analytics.create_session_intent_prompt(latest_session)
    response = await llm_service.generate(prompt)
    
    return llm_analytics.parse_llm_json(response.get("response", "{}"))

@app.get("/api/v1/llm/journal")
async def get_llm_journal(token: str):
    historical = spotify_service.load_historical_data()
    if not historical:
        return {"summary": "No history found to generate a journal."}
    
    # Sample last 500 tracks for summary
    sample = historical[:500]
    processed = analytics_engine.preprocess_listening_data(sample)
    
    prompt = llm_analytics.create_journal_prompt(processed)
    response = await llm_service.generate(prompt)
    
    return {"summary": response.get("response", "No journal generated.")}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=int(os.getenv("PORT", "5000")))
