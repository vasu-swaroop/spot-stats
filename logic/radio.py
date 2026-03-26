"""
Radio Engine — Core logic for the feedback-driven interactive radio system.

RadioState tracks seeds, preferences, and target audio features.
RadioEngine applies feedback, manages seeds, scores tracks, and fetches recommendations.
"""

from __future__ import annotations

import hashlib  # noqa: F401  # reserved for future track-hashing utilities
import random
import uuid
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Set, Tuple

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

QUEUE_SIZE = 20  # Target queue length
REFILL_THRESHOLD = 5  # Refill when queue drops below this
MAX_SEEDS = 5  # Spotify API hard limit for total seeds per call
MAX_SEED_TRACKS = 3  # Max seed_tracks slots (leave room for artists/genres)
MAX_SEED_ARTISTS = 3  # Max seed_artists slots
FEATURE_STEP = 0.15  # How much to shift audio features per vibe feedback
FEATURE_MIN = 0.0
FEATURE_MAX = 1.0
TEMPO_STEP = 15.0  # BPM shift per energetic/chill feedback


# ---------------------------------------------------------------------------
# State
# ---------------------------------------------------------------------------


@dataclass
class RadioState:
    session_id: str = field(default_factory=lambda: str(uuid.uuid4()))

    # Ordered lists (most recent = most influence); deduped on add
    seed_tracks: List[str] = field(default_factory=list)  # track IDs
    seed_artists: List[str] = field(default_factory=list)  # artist IDs

    # Track/artist names for display (id -> name)
    track_names: Dict[str, str] = field(default_factory=dict)
    artist_names: Dict[str, str] = field(default_factory=dict)

    liked_tracks: Set[str] = field(default_factory=set)
    disliked_tracks: Set[str] = field(default_factory=set)
    disliked_artists: Set[str] = field(default_factory=set)

    # Target audio features (None = no constraint)
    energy: Optional[float] = None
    valence: Optional[float] = None
    tempo: Optional[float] = None
    danceability: Optional[float] = None

    feedback_count: int = 0

    # Tracks we've already served to the user (avoid repeats in UI)
    served_track_ids: Set[str] = field(default_factory=set)
    forbidden_count: int = 0
    country: str = "IN"  # Default fallback, will be updated from profile

    # All tracks pushed to Spotify in this session (in order)
    pushed_track_ids: List[str] = field(default_factory=list)

    # Running Mean of served tracks features
    running_mean: Dict[str, float] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        """Convert state to a JSON-serializable dict."""
        d = self.__dict__.copy()
        # Convert sets to lists for JSON
        d["liked_tracks"] = list(self.liked_tracks)
        d["disliked_tracks"] = list(self.disliked_tracks)
        d["disliked_artists"] = list(self.disliked_artists)
        d["served_track_ids"] = list(self.served_track_ids)
        return d

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> RadioState:
        """Hydrate state from a dict. Handles set reconversion."""
        d = d.copy()
        d["liked_tracks"] = set(d.get("liked_tracks", []))
        d["disliked_tracks"] = set(d.get("disliked_tracks", []))
        d["disliked_artists"] = set(d.get("disliked_artists", []))
        d["served_track_ids"] = set(d.get("served_track_ids", []))
        return cls(**d)

    def to_summary(self) -> Dict[str, Any]:
        return {
            "seed_tracks": self.seed_tracks[:],
            "seed_artists": self.seed_artists[:],
            "liked_tracks": list(self.liked_tracks),
            "disliked_tracks": list(self.disliked_tracks),
            "target_features": {
                "energy": self.energy,
                "valence": self.valence,
                "tempo": self.tempo,
                "danceability": self.danceability,
            },
            "feedback_count": self.feedback_count,
        }


# ---------------------------------------------------------------------------
# Engine
# ---------------------------------------------------------------------------


class RadioEngine:
    """Core recommendation and feedback logic for the interactive radio."""

    # ------------------------------------------------------------------
    # Feedback application
    # ------------------------------------------------------------------

    def apply_feedback(
        self,
        state: RadioState,
        spotify_service,
        feedback: str,
        track_id: str,
        artist_id: str,
        track_name: str = "",
        artist_name: str = "",
    ) -> None:
        """Mutate RadioState based on user feedback type."""
        state.feedback_count += 1

        # Store names for display
        if track_name:
            state.track_names[track_id] = track_name
        if artist_name:
            state.artist_names[artist_id] = artist_name

        # Fetch features for learning
        features = {}
        if track_id:
            import sqlite3
            import json

            try:
                with sqlite3.connect(spotify_service.db_path) as conn:
                    row = conn.execute(
                        "SELECT features_json FROM audio_features WHERE track_id = ?",
                        (track_id,),
                    ).fetchone()
                    if row:
                        features = json.loads(row[0])
            except Exception:
                pass

        def pull_feature(attr, alpha=0.3):
            if attr in features:
                track_val = features[attr]
                curr = getattr(state, attr)
                if curr is None:
                    setattr(state, attr, track_val)
                else:
                    setattr(state, attr, self._clamp(curr + alpha * (track_val - curr)))

        def push_feature(attr, beta=0.2):
            if attr in features:
                track_val = features[attr]
                curr = getattr(state, attr)
                if curr is not None:
                    # Push away from track_val
                    direction = -1 if track_val > curr else 1
                    setattr(state, attr, self._clamp(curr + beta * direction))

        if feedback == "more_like_track":
            state.seed_tracks = self._prepend_unique(
                state.seed_tracks, track_id, max_len=MAX_SEED_TRACKS
            )
            if artist_id and artist_id not in state.disliked_artists:
                state.seed_artists = self._prepend_unique(
                    state.seed_artists, artist_id, max_len=MAX_SEED_ARTISTS
                )
            state.liked_tracks.add(track_id)
            # Pull target vector toward track
            for f in ["energy", "valence", "danceability", "tempo"]:
                pull_feature(f, alpha=0.3)

        elif feedback == "more_like_artist":
            state.seed_artists = self._prepend_unique(
                state.seed_artists, artist_id, max_len=MAX_SEED_ARTISTS
            )
            state.liked_tracks.add(track_id)
            for f in ["energy", "valence", "danceability"]:
                pull_feature(f, alpha=0.1)

        elif feedback == "less_like_this":
            state.disliked_tracks.add(track_id)
            state.disliked_artists.add(artist_id)
            state.seed_tracks = [t for t in state.seed_tracks if t != track_id]
            state.seed_artists = [a for a in state.seed_artists if a != artist_id]
            # Push target vector away from this track
            for f in ["energy", "valence", "danceability", "tempo"]:
                push_feature(f, beta=0.2)

        elif feedback == "vibe_energetic":
            state.energy = self._clamp(
                (state.energy if state.energy is not None else 0.5) + FEATURE_STEP
            )
            state.tempo = (state.tempo or 120.0) + TEMPO_STEP

        elif feedback == "vibe_chill":
            state.energy = self._clamp(
                (state.energy if state.energy is not None else 0.5) - FEATURE_STEP
            )
            state.tempo = max(60.0, (state.tempo or 100.0) - TEMPO_STEP)

        elif feedback == "vibe_happy":
            state.valence = self._clamp(
                (state.valence if state.valence is not None else 0.5) + FEATURE_STEP
            )

        elif feedback == "vibe_sad":
            state.valence = self._clamp(
                (state.valence if state.valence is not None else 0.5) - FEATURE_STEP
            )

    # ------------------------------------------------------------------
    # Seed picking (respects 5-seed limit)
    # ------------------------------------------------------------------

    def pick_seeds(self, state: RadioState) -> Dict[str, List[str]]:
        """
        Select up to MAX_SEEDS total seeds from state.
        Priority: recent seed_tracks first, then seed_artists.
        Returns dict with 'seed_tracks', 'seed_artists'.
        """
        remaining = MAX_SEEDS
        chosen_tracks = state.seed_tracks[: min(MAX_SEED_TRACKS, remaining)]
        remaining -= len(chosen_tracks)
        chosen_artists = state.seed_artists[: min(MAX_SEED_ARTISTS, remaining)]
        return {
            "seed_tracks": chosen_tracks,
            "seed_artists": chosen_artists,
        }

    # ------------------------------------------------------------------
    # Track scoring (for cache-based fallback)
    # ------------------------------------------------------------------

    def score_tracks(
        self,
        tracks: List[Dict[str, Any]],
        state: RadioState,
        features_map: Optional[Dict[str, Dict[str, Any]]] = None,
    ) -> List[Tuple[float, Dict[str, Any]]]:
        """
        Score candidate tracks from cache. Higher = better.
        Weights:
          +2  track is liked
          +1  artist is a seed artist
          -10 track/artist is disliked
          ±   audio feature alignment
        """
        features_map = features_map or {}
        scored = []

        for track in tracks:
            tid = track.get("id") or track.get("track_id")
            if not tid:
                continue
            if tid in state.disliked_tracks:
                continue
            if tid in state.served_track_ids:
                continue

            # Resolve artist info
            artists = track.get("artists", [])
            artist_id = artists[0].get("id") if artists else None
            if artist_id and artist_id in state.disliked_artists:
                continue

            score = 0.0

            # Affinity bonuses
            if tid in state.liked_tracks:
                score += 2.0
            if artist_id and artist_id in state.seed_artists:
                score += 1.0

            # Audio feature alignment
            feat = features_map.get(tid)
            if feat:
                score += self._feature_alignment(feat, state)

            # Small random jitter to avoid always same ordering
            score += random.uniform(0, 0.3)

            scored.append((score, track))

        scored.sort(key=lambda x: x[0], reverse=True)
        return scored

    # ------------------------------------------------------------------
    # Recommendation fetch (live API → cache fallback)
    # ------------------------------------------------------------------

    async def get_recommendations(
        self,
        state: RadioState,
        spotify_service,
        sp_client,
        limit: int = QUEUE_SIZE,
    ) -> Tuple[List[Dict[str, Any]], bool]:
        """
        Fetch recommended tracks.
        Returns (tracks, fallback_mode).
        Tries Spotify /recommendations first; falls back to cache scoring.
        """
        # Build target feature kwargs (only non-None values)
        target_kwargs: Dict[str, Any] = {}
        if state.energy is not None:
            target_kwargs["target_energy"] = round(state.energy, 3)
        if state.valence is not None:
            target_kwargs["target_valence"] = round(state.valence, 3)
        if state.tempo is not None:
            target_kwargs["target_tempo"] = round(state.tempo, 1)
        if state.danceability is not None:
            target_kwargs["target_danceability"] = round(state.danceability, 3)

        # Attempt live recommendations
        tracks = []
        fallback = False

        try:
            if not sp_client or spotify_service.prefer_cache:
                raise Exception("Force fallback.")
            tracks = await self._expand_candidates(
                state, spotify_service, sp_client, limit, country=state.country
            )
            # If we got here, successfully reset forbidden count
            state.forbidden_count = 0
        except Exception as e:
            is_forbidden = "403" in str(e) or "Forbidden" in str(e)
            if is_forbidden:
                state.forbidden_count += 1
                # If hit less than 3 times, let it fail visibly (Forbidden)
                if state.forbidden_count < 3:
                    # Reraise so route can handle it
                    raise e

            # If count >= 3 or not forbidden, auto refresh from cache
            fallback = True
            tracks = self._fallback_from_cache(state, spotify_service, limit)

        # Filter disliked / already served
        filtered = [
            t
            for t in tracks
            if t.get("id") not in state.disliked_tracks
            and t.get("id") not in state.served_track_ids
            and t.get("artists", [{}])[0].get("id") not in state.disliked_artists
        ]

        # If too few tracks after filtering (pool exhausted), allow reuse of served tracks
        if len(filtered) < (limit // 2):
            print(
                f"⚠️ [RadioEngine] Recommendation pool exhausted ({len(filtered)} items left). Allowing reuse of served tracks."
            )
            reuse_pool = [
                t
                for t in tracks
                if t.get("id") not in state.disliked_tracks
                and t.get("id") not in [f.get("id") for f in filtered]
                and t.get("artists", [{}])[0].get("id") not in state.disliked_artists
            ]
            random.shuffle(reuse_pool)
            filtered += reuse_pool[: (limit - len(filtered))]

        # Mark as served
        for t in filtered:
            if t.get("id"):
                state.served_track_ids.add(t["id"])

        return filtered, fallback

    # ------------------------------------------------------------------
    # Candidate Graph Expansion
    # ------------------------------------------------------------------

    async def _expand_candidates(
        self,
        state: RadioState,
        spotify_service,
        sp_client,
        limit: int,
        country: str = "IN",
    ) -> List[Dict[str, Any]]:
        """
        Expands the candidate pool by grabbing top tracks for seed artists
        and their related artists.
        """
        target_artists = set(state.seed_artists)

        # Harvest artists from seed tracks
        for tid in state.seed_tracks:
            try:
                t = spotify_service.get_track_by_id(sp_client, tid)
                if t and t.get("artists"):
                    for a in t["artists"]:
                        if a.get("id"):
                            target_artists.add(a["id"])
            except Exception:
                pass

        # Expand to related artists (breadth-first)
        expanded_artists = set(target_artists)
        for aid in list(target_artists)[
            :3
        ]:  # Avoid expanding too many, just top 3 seeds
            try:
                related = sp_client.artist_related_artists(aid)
                if related and "artists" in related:
                    for rel_a in related["artists"][:3]:  # Top 3 related
                        if rel_a.get("id"):
                            expanded_artists.add(rel_a["id"])
            except Exception as e:
                print(f"⚠️ [RadioEngine] Expansion failed for artist {aid}: {e}")
            finally:
                await asyncio.sleep(0.5)

        # If completely empty, fallback
        if not expanded_artists:
            return self._fallback_from_cache(state, spotify_service, limit)

        # Harvest top tracks for every expanded artist
        candidate_tracks = []
        for aid in list(expanded_artists)[:8]:  # Max 8 artists to query to save time
            try:
                top = sp_client.artist_top_tracks(aid, country=country)
                if top and "tracks" in top:
                    candidate_tracks.extend(top["tracks"])
            except Exception as e:
                print(f"⚠️ [RadioEngine] Error fetching top tracks for {aid}: {e}")
            finally:
                await asyncio.sleep(0.5)

        if not candidate_tracks:
            return self._fallback_from_cache(state, spotify_service, limit)

        # Filter out disliked tracks before generating features map to save time
        candidate_tracks = [
            t
            for t in candidate_tracks
            if t.get("id") and t.get("id") not in state.disliked_tracks
        ]
        unique_tids = list(set([t["id"] for t in candidate_tracks]))

        # Cache track metadata
        spotify_service.cache_tracks(candidate_tracks)

        # Fetch missing audio features concurrently via spotify_service
        features_list = await spotify_service.fetch_audio_features(
            sp_client, unique_tids
        )
        features_map = {
            tid: feat for tid, feat in zip(unique_tids, features_list) if feat
        }

        # Score them exactly like the fallback does, but on our live candidates
        scored = self.score_tracks(candidate_tracks, state, features_map)

        # Epsilon-greedy exploration vs exploitation
        # As per docs: "8. Exploration vs Exploitation"
        EPSILON = 0.15

        final_tracks = []
        ordered_candidates = []
        seen = set()

        # Deduplicate while preserving order
        for _, track in scored:
            tid = track["id"]
            if tid not in seen:
                seen.add(tid)
                ordered_candidates.append(track)

        # Build final queue
        import random

        while ordered_candidates and len(final_tracks) < limit * 2:
            if random.random() < EPSILON:
                # Exploration: pick a random exploratory track
                idx = random.randint(0, len(ordered_candidates) - 1)
                final_tracks.append(ordered_candidates.pop(idx))
            else:
                # Exploitation: pick best-scoring track
                final_tracks.append(ordered_candidates.pop(0))

        return final_tracks[:limit]

    # ------------------------------------------------------------------
    # Cache-based fallback
    # ------------------------------------------------------------------

    def _fallback_from_cache(
        self, state: RadioState, spotify_service, limit: int
    ) -> List[Dict[str, Any]]:
        """Score cached tracks and return top-N as recommendations."""
        cached = spotify_service.get_cached_tracks(limit=200)
        if not cached:
            return []

        # Try to get audio features for scoring
        import sqlite3
        import json

        features_map: Dict[str, Any] = {}
        try:
            track_ids = [t.get("id") for t in cached if t.get("id")]
            with sqlite3.connect(spotify_service.db_path) as conn:
                for i in range(0, len(track_ids), 100):
                    chunk = track_ids[i : i + 100]
                    rows = conn.execute(
                        f"SELECT track_id, features_json FROM audio_features WHERE track_id IN ({','.join(['?'] * len(chunk))})",
                        chunk,
                    ).fetchall()
                    for tid, fj in rows:
                        features_map[tid] = json.loads(fj)
        except Exception:
            pass

        scored = self.score_tracks(cached, state, features_map)
        top_tracks = [track for _, track in scored[:limit]]

        # If fewer than limit, pad with random unserved cached tracks
        if len(top_tracks) < limit:
            remaining = [
                t
                for t in cached
                if t.get("id") not in state.served_track_ids
                and t.get("id") not in state.disliked_tracks
                and t not in top_tracks
            ]
            random.shuffle(remaining)
            top_tracks += remaining[: limit - len(top_tracks)]

        return top_tracks

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _clamp(value: float, lo: float = FEATURE_MIN, hi: float = FEATURE_MAX) -> float:
        return max(lo, min(hi, value))

    @staticmethod
    def _prepend_unique(lst: List[str], value: str, max_len: int) -> List[str]:
        """Prepend value to list (removing any existing occurrence) and clip."""
        lst = [x for x in lst if x != value]
        lst = [value] + lst
        return lst[:max_len]

    @staticmethod
    def _feature_alignment(feat: Dict[str, Any], state: RadioState) -> float:
        """Score 0-1 based on how well track features match state targets."""
        score = 0.0
        checks = 0
        for attr in ("energy", "valence", "danceability"):
            target = getattr(state, attr)
            if target is not None and attr in feat:
                diff = abs(feat[attr] - target)
                score += 1.0 - diff  # 0 diff → +1
                checks += 1
        if state.tempo is not None and "tempo" in feat:
            # Normalise tempo diff (scale 60-200 BPM → 0-1)
            diff = abs(feat["tempo"] - state.tempo) / 140.0
            score += max(0.0, 1.0 - diff)
            checks += 1
        return (score / checks) if checks else 0.0
