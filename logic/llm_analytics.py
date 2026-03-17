import json
from typing import List, Dict, Any
from datetime import datetime

class LLMAnalyticsEngine:
    def __init__(self):
        pass

    def create_track_tagging_prompt(self, track: Dict[str, Any]) -> str:
        track_name = track.get('name', 'Unknown')
        artist_name = track.get('artist', 'Unknown')
        return f"""
        Analyze the following song and provide semantic tags:
        Song: {track_name}
        Artist: {artist_name}

        Provide the output in JSON format with these keys:
        - mood: (string)
        - energy: (string: low/medium/high)
        - context: (string: e.g., workout, focus, party, late night)
        - themes: (list of strings)
        """

    def create_session_intent_prompt(self, session: Dict[str, Any]) -> str:
        tracks = [f"{t['name']} by {t['artist']}" for t in session.get('tracks', [])]
        track_list = "\n".join(tracks[:10]) # Limit to top 10 for prompt brevity
        start_time = session.get('start_time', 'Unknown')
        
        return f"""
        The following music session occurred at {start_time}:
        {track_list}

        What is the likely intent of this listening session?
        Provide a concise one-sentence explanation and a classification (working, relaxing, emotional processing, exploration).
        Return in JSON format with keys: "intent" and "classification".
        """

    def create_journal_prompt(self, tracks: List[Dict[str, Any]], time_period: str = "this month") -> str:
        artist_counts = {}
        for t in tracks:
            artist = t.get('artist', 'Unknown')
            artist_counts[artist] = artist_counts.get(artist, 0) + 1
        
        top_artists = sorted(artist_counts.items(), key=lambda x: x[1], reverse=True)[:5]
        artist_str = ", ".join([f"{name} ({count} plays)" for name, count in top_artists])
        
        return f"""
        Summarize my music taste for {time_period} based on these top artists:
        {artist_str}

        Provide a narrative summary (3-4 sentences) that describes the "vibe" of this period and identifies recurring themes or moods.
        """

    def parse_llm_json(self, response: str) -> Dict[str, Any]:
        """
        Attempts to extract and parse JSON from LLM response.
        """
        try:
            # Handle potential markdown fencing
            if "```json" in response:
                json_str = response.split("```json")[1].split("```")[0].strip()
            elif "```" in response:
                json_str = response.split("```")[1].strip()
            else:
                json_str = response.strip()
            
            return json.loads(json_str)
        except Exception:
            # Fallback if parsing fails
            return {"raw_response": response}
