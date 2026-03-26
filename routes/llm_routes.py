"""LLM-powered routes - /api/v1/llm/* endpoints."""

from typing import List

router = None  # Will be set during app initialization


def get_router():
    """Initialize and return the router."""
    global router
    if router is None:
        from fastapi import APIRouter
        from services.spotify import SpotifyService
        from services.llm import LLMService
        from logic.analytics import AnalyticsEngine
        from logic.llm_analytics import LLMAnalyticsEngine

        router_instance = APIRouter()
        spotify_service = SpotifyService()
        llm_service = LLMService()
        analytics_engine = AnalyticsEngine()
        llm_analytics = LLMAnalyticsEngine()

        @router_instance.get("/api/v1/llm/session-intent")
        async def get_llm_session_intent(token: str):
            """Get AI-powered session intent classification."""
            all_raw_tracks = []

            # Try live API first
            try:
                import spotipy
                sp = spotify_service.get_client(token)
                recent = sp.current_user_recently_played(limit=50)
                if recent and 'items' in recent:
                    all_raw_tracks.extend(recent['items'])
            except Exception:
                pass

            # Sample historical for sessionizing (Owner only)
            if spotify_service.is_owner(token):
                historical = spotify_service.load_historical_data()
                all_raw_tracks.extend(historical[:100])  # Sample for sessionizing
            else:
                print("ℹ️ LLM: Restricting historical data for non-owner user.")

            processed = analytics_engine.preprocess_listening_data(all_raw_tracks)
            sessions = analytics_engine.sessionize_data(processed)

            if not sessions:
                return {"intent": "No active session detected", "classification": "unknown"}

            latest_session = sessions[-1]
            prompt = llm_analytics.create_session_intent_prompt(latest_session)
            response = await llm_service.generate(prompt)

            return llm_analytics.parse_llm_json(response.get("response", "{}"))

        @router_instance.get("/api/v1/llm/journal")
        async def get_llm_journal(token: str):
            """Get AI-powered listening journal summary."""
            if not spotify_service.is_owner(token):
                return {"summary": "Historical journal analysis is restricted to the owner."}
                
            historical = spotify_service.load_historical_data()
            if not historical:
                return {"summary": "No history found to generate a journal."}

            # Sample last 500 tracks for summary
            sample = historical[:500]
            processed = analytics_engine.preprocess_listening_data(sample)

            prompt = llm_analytics.create_journal_prompt(processed)
            response = await llm_service.generate(prompt)

            return {"summary": response.get("response", "No journal generated.")}

        router = router_instance
    return router
