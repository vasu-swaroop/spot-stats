import json
from typing import List, Dict, Any
from datetime import datetime


class LLMAnalyticsEngine:
    """Enhanced LLM analytics with Ollama backend support and structured output."""

    def __init__(self):
        self._structured_output_instructions = (
            "Return ONLY valid JSON without markdown fencing or explanations. Use double quotes for strings."
        )

    def create_track_tagging_prompt(self, track: Dict[str, Any]) -> str:
        """Create a prompt for semantic tagging of individual tracks."""
        track_name = track.get("name", "Unknown")
        artist_name = track.get("artist", "Unknown")

        return f"""Analyze the following song and provide semantic tags in JSON format.

Song: {track_name}
Artist: {artist_name}

Output must include these fields:
- mood: string describing the overall feeling (e.g., "melancholy", "upbeat", "introspective")
- energy: one of "low", "medium", or "high"
- context: best listening scenario (e.g., "workout", "focus", "party", "late night drive", "relaxation")
- themes: array of descriptive keywords (3-5 items)

{self._structured_output_instructions}"""

    def create_session_intent_prompt(self, session: Dict[str, Any]) -> str:
        """Create a prompt for classifying listening session intent."""
        tracks = [f"{t['name']} by {t['artist']}" for t in session.get("tracks", [])]
        track_list = "\n".join(tracks[:10])  # Limit to top 10 for prompt brevity
        start_time = session.get("start_time", "Unknown")

        return f"""You are a music listening behavior analyst. Analyze this session's intent based on the tracks played.

Session Time: {start_time}
Tracks ({len(tracks)} total, showing first 10):
{track_list}

Provide your analysis in JSON format with these fields:
- intent: string describing the likely purpose of this listening session (e.g., "The user is winding down after work with some chill beats")
- classification: one of "working", "relaxing", "emotional processing", "exploration", "energy boost", or "background noise"

Consider patterns like genre consistency, tempo changes, artist diversity, and emotional trajectory.

{self._structured_output_instructions}"""

    def create_journal_prompt(
        self, tracks: List[Dict[str, Any]], time_period: str = "this month"
    ) -> str:
        """Create a prompt for generating music listening journal summaries."""
        artist_counts = {}
        for t in tracks:
            artist = t.get("artist", "Unknown")
            artist_counts[artist] = artist_counts.get(artist, 0) + 1

        top_artists = sorted(artist_counts.items(), key=lambda x: x[1], reverse=True)[:5]
        artist_str = ", ".join([f"{name} ({count} plays)" for name, count in top_artists])

        return f"""You are a music taste analyst. Write a narrative summary of listening patterns.

Time Period: {time_period}
Top Artists (by play count):
{artist_str}

Write a 3-4 sentence narrative that:
1. Describes the overall "vibe" and emotional tone of this period
2. Identifies recurring themes, moods, or musical preferences
3. Notes any interesting patterns or surprises in the listening habits
4. Provides an encouraging conclusion

{self._structured_output_instructions}"""

    def create_deep_analysis_prompt(self, tracks: List[Dict[str, Any]]) -> str:
        """Create a prompt for deep music profile analysis."""
        artist_counts = {}
        track_moods = []

        for t in tracks:
            artist = t.get("artist", "Unknown")
            artist_counts[artist] = artist_counts.get(artist, 0) + 1
            mood = t.get("mood", "unknown")
            if mood:
                track_moods.append(mood)

        top_artists = sorted(artist_counts.items(), key=lambda x: x[1], reverse=True)[:5]
        most_common_moods = (
            dict((m, track_moods.count(m)) for m in set(track_moods)) or {"unknown": 1}
        )
        sorted_moods = sorted(
            most_common_moods.items(), key=lambda x: x[1], reverse=True
        )[:3]

        artist_str = ", ".join([f"{name} ({count} plays)" for name, count in top_artists])
        mood_str = ", ".join([f"{m} ({c})" for m, c in sorted_moods])

        return f"""You are an expert music profiler. Provide a deep analysis of this listener's musical identity.

Top Artists:
{artist_str}

Dominant Moods (from tagged tracks):
{mood_str}

Please provide analysis in JSON format with these fields:
- musical_identity: a concise "persona" description (e.g., "The Cinematic Wanderer - drawn to sweeping soundscapes and emotional depth")
- strengths: array of 3 core musical preferences that define this listener
- blind_spots: array of 1-2 genres or moods this listener rarely explores but might enjoy
- recommendations: array of 3 specific artist or playlist suggestions with brief reasoning
- coherence_score: integer 0-100 indicating how consistent their taste appears

{self._structured_output_instructions}"""

    def parse_llm_json(self, response: str) -> Dict[str, Any]:
        """
        Attempts to extract and parse JSON from LLM response.

        Handles both Ollama (raw text) and OpenAI (potentially formatted) outputs.
        Returns parsed JSON or fallback structure if parsing fails.
        """
        try:
            # Handle potential markdown fencing
            cleaned = self._clean_response(response)

            return json.loads(cleaned)
        except Exception as e:
            print(f"⚠️ JSON parse error, returning raw response")
            return {"raw_response": response, "error": str(e)}

    def _clean_response(self, response: str) -> str:
        """Clean LLM response by removing markdown fencing and extracting JSON."""
        cleaned = response.strip()

        # Handle ```json or ``` fenced code blocks
        for marker in ["```json", "```"]:
            if marker in cleaned:
                parts = cleaned.split(marker, 1)
                if len(parts) > 1:
                    json_part = parts[1].split("```")[0].strip()
                    if json_part:
                        return json_part

        # Return as-is if no fencing found
        return cleaned

    def create_structured_prompt(
        self, task_type: str, data: Dict[str, Any], schema: Dict[str, Any] = None
    ) -> tuple[str, Dict[str, Any]]:
        """
        Factory method for creating structured prompts with JSON mode enabled.

        Args:
            task_type: One of 'tagging', 'intent', 'journal', 'deep_analysis'
            data: Dictionary containing task-specific data (tracks, session info, etc.)
            schema: Optional JSON schema to describe expected output format

        Returns:
            Tuple of (prompt_string, metadata_dict)
        """
        task_prompts = {
            "tagging": self.create_track_tagging_prompt,
            "intent": self.create_session_intent_prompt,
            "journal": self.create_journal_prompt,
            "deep_analysis": self.create_deep_analysis_prompt,
        }

        if task_type not in task_prompts:
            raise ValueError(
                f"Unknown task_type '{task_type}'. Use: {list(task_prompts.keys())}"
            )

        prompt_func = task_prompts[task_type]
        prompt = prompt_func(**data)

        metadata = {
            "task_type": task_type,
            "expects_json": True,
            "model_instruction": "Output must be valid JSON with no markdown fencing.",
        }

        return prompt, metadata
