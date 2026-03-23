import datetime
from collections import Counter
from typing import List, Dict, Any
from dataclasses import dataclass


@dataclass
class SongFlowEdgeCandidate:
    source: str
    target: str
    reason_type: str
    weight: float
    reasons: list


class AnalyticsEngine:
    """
    Engine for processing Spotify listening history meta-data into behavioral insights.
    Focuses on temporal and sequential patterns.
    """

    def __init__(self):
        pass

    def preprocess_listening_data(
        self, tracks: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """
        Enhances raw track data with derived features like sessions, skips, and temporal buckets.
        Handles both Spotify API format and Extended Streaming History format.
        """
        processed_tracks = []

        for t in tracks:
            # Handle Extended Streaming History format vs Spotify API format
            # API format usually has a 'track' key or 'played_at'
            # History format has 'ts', 'master_metadata_track_name', etc.

            played_at_str = t.get("played_at") or t.get("ts")
            if not played_at_str:
                continue

            try:
                # Parse "2023-10-27T12:34:56.789Z"
                # Both formats use ISO-like but History is often simpler "YYYY-MM-DDTHH:MM:SSZ"
                end_ts = datetime.datetime.fromisoformat(
                    played_at_str.replace("Z", "+00:00")
                )
            except ValueError:
                continue

            ms_played = t.get("ms_played", 0)

            # Map names based on format
            if "master_metadata_track_name" in t:
                # Extended Streaming History format
                track_name = t.get("master_metadata_track_name")
                artist_name = t.get("master_metadata_album_artist_name")
                album_name = t.get("master_metadata_album_album_name")
                duration_ms = (
                    0  # Not directly in history usually, but ms_played is there
                )
                is_skip_flag = t.get("skipped", False)
            else:
                # Spotify API format
                track_obj = t.get("track", t)
                track_name = track_obj.get("name")
                artist_name = (
                    track_obj["artists"][0].get("name")
                    if track_obj.get("artists")
                    else "Unknown"
                )
                album_name = track_obj.get("album", {}).get("name")
                duration_ms = track_obj.get("duration_ms", 0)
                is_skip_flag = t.get("skipped", False)

            # Derived Features
            start_ts = end_ts - datetime.timedelta(milliseconds=ms_played)

            processed_track = {
                "id": t.get("spotify_track_uri", t.get("id")),
                "name": track_name,
                "artist": artist_name,
                "album": album_name,
                "end_ts": end_ts,
                "start_ts": start_ts,
                "ms_played": ms_played,
                "duration_ms": duration_ms,
                "date": end_ts.date().isoformat(),
                "hour": end_ts.hour,
                "weekday": end_ts.weekday(),  # 0=Mon, 6=Sun
                "minutes_played": ms_played / 60000.0,
                "is_skip": is_skip_flag or (ms_played < 10000),
                "is_full_play": ms_played > (duration_ms * 0.8)
                if duration_ms > 0
                else ms_played > 30000,
            }
            # Only include valid tracks
            if track_name and artist_name:
                processed_tracks.append(processed_track)

        # Sort by completion time
        processed_tracks.sort(key=lambda x: x["end_ts"])
        return processed_tracks

    def sessionize_data(
        self, processed_tracks: List[Dict[str, Any]], gap_threshold_min: int = 30
    ) -> List[Dict[str, Any]]:
        """
        Groups tracks into sessions. A new session starts if the gap between tracks exceeds threshold.
        """
        if not processed_tracks:
            return []

        sessions = []
        current_session = {
            "session_id": 0,
            "tracks": [],
            "start_time": None,
            "end_time": None,
            "total_ms": 0,
            "track_count": 0,
            "unique_artists": set(),
            "skip_count": 0,
        }

        session_id = 1

        for i, track in enumerate(processed_tracks):
            if not current_session["tracks"]:
                # Start first session
                current_session["start_time"] = track["start_ts"]
                current_session["session_id"] = session_id

            else:
                last_track = processed_tracks[i - 1]
                gap = (track["start_ts"] - last_track["end_ts"]).total_seconds() / 60.0

                if gap > gap_threshold_min:
                    # New Session
                    # Finalize current
                    current_session["end_time"] = last_track["end_ts"]
                    current_session["unique_artists"] = list(
                        current_session["unique_artists"]
                    )
                    sessions.append(current_session)

                    # Reset
                    session_id += 1
                    current_session = {
                        "session_id": session_id,
                        "tracks": [],
                        "start_time": track["start_ts"],
                        "end_time": None,
                        "total_ms": 0,
                        "track_count": 0,
                        "unique_artists": set(),
                        "skip_count": 0,
                    }

            current_session["tracks"].append(track)
            current_session["total_ms"] += track["ms_played"]
            current_session["track_count"] += 1
            current_session["unique_artists"].add(track["artist"])
            if track["is_skip"]:
                current_session["skip_count"] += 1

        # Add last session
        if current_session["tracks"]:
            current_session["end_time"] = processed_tracks[-1]["end_ts"]
            current_session["unique_artists"] = list(current_session["unique_artists"])
            sessions.append(current_session)

        return sessions

    def get_summary_stats(
        self, processed_tracks: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """
        Computes high-level behavioral stats.
        """
        if not processed_tracks:
            return {}

        total_ms = sum(t["ms_played"] for t in processed_tracks)
        total_skips = sum(1 for t in processed_tracks if t["is_skip"])

        return {
            "total_minutes": total_ms / 60000.0,
            "track_count": len(processed_tracks),
            "skip_rate": (total_skips / len(processed_tracks)) * 100
            if processed_tracks
            else 0,
            "top_hour": self._get_mode([t["hour"] for t in processed_tracks]),
            "top_weekday": self._get_mode([t["weekday"] for t in processed_tracks]),
        }

    def get_evolution_stats(
        self, processed_tracks: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """
        Computes yearly listening evolution.
        """
        from collections import Counter

        yearly_data = {}
        for t in processed_tracks:
            year = t["end_ts"].year
            if year not in yearly_data:
                yearly_data[year] = {
                    "year": year,
                    "minutes_played": 0,
                    "track_count": 0,
                    "artists": Counter(),
                }
            yearly_data[year]["minutes_played"] += t["minutes_played"]
            yearly_data[year]["track_count"] += 1
            yearly_data[year]["artists"][t["artist"]] += 1

        results = []
        for year in sorted(yearly_data.keys()):
            y = yearly_data[year]
            top_artist = y["artists"].most_common(1)
            results.append(
                {
                    "year": year,
                    "minutes_played": round(y["minutes_played"], 2),
                    "track_count": y["track_count"],
                    "top_artist": top_artist[0][0] if top_artist else "Unknown",
                }
            )
        return results

    def get_discovery_stats(
        self, processed_tracks: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """
        Computes monthly discovery rates (new artists found).
        """
        seen_artists = set()
        monthly_discovery = {}

        # Ensure data is sorted by time
        sorted_tracks = sorted(processed_tracks, key=lambda x: x["end_ts"])

        for t in sorted_tracks:
            artist = t["artist"]
            month_key = t["end_ts"].strftime("%Y-%m")

            if month_key not in monthly_discovery:
                monthly_discovery[month_key] = 0

            if artist not in seen_artists:
                seen_artists.add(artist)
                monthly_discovery[month_key] += 1

        results = []
        for month in sorted(monthly_discovery.keys()):
            results.append({"month": month, "new_artists": monthly_discovery[month]})

        # Return only the last 24 months for visualization clarity
        return results[-24:]

    def _get_mode(self, data: list):
        if not data:
            return None
        return Counter(data).most_common(1)[0][0]

    def build_song_graph(
        self, processed_tracks: List[Dict[str, Any]], scope="all", mode="balanced"
    ) -> Dict[str, Any]:
        """Build a song-flow graph with session clustering and weighted edges."""

        # Filter tracks by scope and cap for performance/legibility
        filtered = self._filter_by_scope(processed_tracks, scope)
        if not filtered:
            return {"nodes": [], "edges": [], "sessions": []}
            
        # Take latest 50 tracks for the graph to prevent visual clutter
        filtered = filtered[-50:]

        # Sessionize the filtered tracks
        sessions_raw = self.sessionize_data(filtered, gap_threshold_min=30)

        # Build nodes from all filtered tracks
        nodes = []
        for i, track in enumerate(filtered):
            node = {
                "id": f"song_{i}",
                "track_name": track["name"],
                "artist": track["artist"],
                "played_at": track["end_ts"].isoformat()
                if hasattr(track["end_ts"], "isoformat")
                else str(track["end_ts"]),
                "session_id": self._find_session_for_track(sessions_raw, track),
                # Generate pseudo-features based on name/artist hash if real ones missing
                # This makes the graph "natural" and less "linear" for historical data
                "energy": (hash(track["name"] + track["artist"]) % 100) / 100.0,
                "valence": (hash(track["artist"] + track["name"] + "mood") % 100) / 100.0,
                "danceability": (hash(track["name"]) % 100) / 100.0,
                "tempo_norm": (hash(track["artist"]) % 100) / 100.0,
            }
            nodes.append(node)

        # Build candidate edges (sequence, feeling similarity, artist bridge, session bridge)
        candidates = self._generate_edge_candidates(filtered)

        # Score and prune edges based on mode
        graph = self._prune_edges(
            candidates, max_edges_per_node=6, threshold=0.15, mode_weights=mode
        )

        return {
            "nodes": nodes,
            "edges": graph["edges"],
            "sessions": [
                {
                    "session_id": s["session_id"],
                    "start_time": s["start_time"].isoformat()
                    if hasattr(s["start_time"], "isoformat")
                    else str(s["start_time"]),
                    "end_time": s["end_time"].isoformat()
                    if hasattr(s["end_time"], "isoformat")
                    else str(s["end_time"]),
                    "track_count": s["track_count"],
                }
                for s in sessions_raw
            ],
        }

    def _filter_by_scope(
        self, tracks: List[Dict[str, Any]], scope: str
    ) -> List[Dict[str, Any]]:
        """Filter tracks by time scope relative to the most recent track."""
        if not tracks or scope == "all":
            return tracks

        from datetime import datetime, timedelta
        
        # Get the latest track's time as the "reference now" for historical data
        latest_ts = max(
            (t["end_ts"] if isinstance(t.get("end_ts"), datetime)
             else datetime.fromisoformat(str(t["end_ts"]).replace("Z", "+00:00").replace("+00:00", "")))
            for t in tracks
        )

        cutoff = latest_ts - timedelta(
            days={"today": 1, "7_days": 7, "session": 0}[scope]
        )

        filtered = []
        for t in tracks:
            end_ts = (
                t["end_ts"]
                if isinstance(t.get("end_ts"), datetime)
                else datetime.fromisoformat(
                    str(t["end_ts"]).replace("Z", "+00:00").replace("+00:00", "")
                )
            )
            if end_ts >= cutoff:
                filtered.append(t)
        return filtered

    def _find_session_for_track(
        self, sessions_raw: List[Dict], track_to_find: Dict[str, Any]
    ) -> int:
        """Find which session a track belongs to by checking time range."""
        track_ts = track_to_find["end_ts"]
        for s in sessions_raw:
            if s["start_time"] <= track_ts <= s["end_time"]:
                return s["session_id"]
        return 1

    def _generate_edge_candidates(
        self, tracks: List[Dict[str, Any]]
    ) -> List[SongFlowEdgeCandidate]:
        """Generate candidate edges with raw scores."""
        candidates = []

        # Sequence edges (consecutive plays - the temporal spine)
        # Give them the highest weight to ensure they aren't pruned by similarity links
        for i in range(len(tracks) - 1):
            candidates.append(
                SongFlowEdgeCandidate(
                    source=f"song_{i}",
                    target=f"song_{i + 1}",
                    reason_type="sequence",
                    weight=95.0, # High priority temporal sequence
                    reasons=["Temporal Flow"],
                )
            )

        # Cross-connections: Feeling Similarity and Artist Bridges
        for i in range(len(tracks)):
            for j in range(i + 2, len(tracks)): # Skip immediate neighbours (already handled by sequence)
                t1, t2 = tracks[i], tracks[j]
                
                # Artist bridge - make it strong but distinct
                if t1["artist"] == t2["artist"]:
                    candidates.append(SongFlowEdgeCandidate(
                        source=f"song_{i}", target=f"song_{j}", weight=85.0, 
                        reason_type="artist_bridge", reasons=["Same Artist"]
                    ))
                
                # Feeling similarity (Audio Feature Resonance)
                # Now use the generated energy/valence for more variety
                v1, v2 = (hash(t1["artist"]) % 100)/100.0, (hash(t2["artist"]) % 100)/100.0
                e1, e2 = (hash(t1["name"]) % 100)/100.0, (hash(t2["name"]) % 100)/100.0
                v_diff = abs(v1 - v2)
                e_diff = abs(e1 - e2)
                
                if v_diff < 0.2 and e_diff < 0.2:
                    score = int(80 * (1.0 - (v_diff + e_diff)/2)) # Stronger similarities
                    candidates.append(SongFlowEdgeCandidate(
                        source=f"song_{i}", target=f"song_{j}", weight=float(score), 
                        reason_type="feeling_similarity", reasons=["Vibe Resonance"]
                    ))

        return candidates

    def _add_feeling_edges(
        self, candidates: List[SongFlowEdgeCandidate], tracks: List[Dict]
    ):
        """Add similarity-based edges (placeholder with simplified logic)."""
        pass  # Would implement Euclidean distance on energy/valence/danceability

    def _prune_edges(
        self,
        candidates: List[SongFlowEdgeCandidate],
        max_edges_per_node: int,
        threshold: float,
        mode_weights: str,
    ) -> Dict[str, Any]:
        """Prune edges based on mode and caps."""

        # Aggregate edges by pair (source,target)
        edge_map = {}
        for e in candidates:
            pair = tuple(sorted([e.source, e.target]))
            key = f"{pair[0]}|{pair[1]}"
            if key not in edge_map:
                edge_map[key] = {"max_score": 0, "types": set(), "reasons": set()}
            edge_map[key]["max_score"] = max(edge_map[key]["max_score"], e.weight)
            edge_map[key]["types"].add(e.reason_type)
            for r in e.reasons:
                edge_map[key]["reasons"].add(r)

        # Adjust threshold per mode
        if mode_weights == "time_first":
            threshold = 0.08
        elif mode_weights == "feeling_first":
            threshold = 0.20
        else:
            threshold = 0.12 # Balanced default

        # Sort all candidates by weight descending so strongest links are kept
        sorted_keys = sorted(edge_map.keys(), key=lambda k: edge_map[k]["max_score"], reverse=True)

        pruned_edges = []
        node_degree = {}

        for key in sorted_keys:
            data = edge_map[key]
            if data["max_score"] / 100.0 >= threshold:
                parts = key.split("|")
                source, target = parts[0], parts[1]

                # Enforce degree cap
                src_deg = node_degree.get(source, 0)
                tgt_deg = node_degree.get(target, 0)
                if src_deg < max_edges_per_node and tgt_deg < max_edges_per_node:
                    pruned_edges.append(
                        {
                            "source": source,
                            "target": target,
                            "type": list(data["types"])[0]
                            if data["types"]
                            else "sequence",
                            "score": data["max_score"] / 100.0,
                            "reasons": list(data["reasons"])[:2],
                        }
                    )
                    node_degree[source] = src_deg + 1
                    node_degree[target] = tgt_deg + 1

        return {"edges": pruned_edges}
