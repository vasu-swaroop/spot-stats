import asyncio
import os
import time
import spotipy
import sqlite3
import json
import logging
from contextlib import contextmanager
from spotipy.oauth2 import SpotifyOAuth
from typing import List, Dict, Any, Optional


class SpotifyService:
    def __init__(self, db_path: str = "spotify_cache.db"):
        import asyncio

        self.scope = (
            "user-read-recently-played user-top-read user-read-playback-state "
            "user-library-read user-modify-playback-state "
            "playlist-modify-private playlist-modify-public playlist-read-private"
        )
        self.db_path = db_path
        self._historical_cache = None
        self._user_cache = {}  # token -> user_id
        self._queue_cache = {}  # token -> {"data": ..., "timestamp": float}
        self._playback_cache = {}  # token -> {"data": ..., "timestamp": float}
        self.prefer_cache = os.getenv("PREFER_CACHE", "true").lower() == "true"
        self._rate_limits = {}  # token -> list of call timestamps
        self._init_db()

    def _init_db(self):
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS audio_features (
                    track_id TEXT PRIMARY KEY,
                    features_json TEXT,
                    timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
                )
            """)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS track_metadata (
                    track_id TEXT PRIMARY KEY,
                    meta_json TEXT,
                    timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
                )
            """)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS artist_metadata (
                    artist_id TEXT PRIMARY KEY,
                    meta_json TEXT,
                    timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
                )
            """)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS llm_enrichment (
                    entity_id TEXT PRIMARY KEY,
                    entity_type TEXT,
                    metadata_json TEXT,
                    timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
                )
            """)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS list_cache (
                    cache_key TEXT PRIMARY KEY,
                    data_json TEXT,
                    timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
                )
            """)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS streaming_history (
                    ts TEXT,
                    ms_played INTEGER,
                    track_name TEXT,
                    artist_name TEXT,
                    album_name TEXT,
                    track_uri TEXT,
                    skipped BOOLEAN,
                    reason_start TEXT,
                    reason_end TEXT,
                    shuffle BOOLEAN,
                    offline BOOLEAN
                )
            """)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS radio_sessions (
                    session_id TEXT PRIMARY KEY,
                    state_json TEXT,
                    timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
                )
            """)
            conn.commit()

    def _get_db_connection(self, timeout=30.0):
        """Get a database connection with retry logic for lock issues."""
        conn = None
        max_retries = 3

        for attempt in range(max_retries):
            try:
                conn = sqlite3.connect(self.db_path, timeout=timeout)
                return conn
            except sqlite3.OperationalError as e:
                if "database is locked" in str(e) and attempt < max_retries - 1:
                    time.sleep(0.1 * (attempt + 1))  # Exponential backoff
                    continue
                raise

        return conn

    @contextmanager
    def _get_db_connection_context(self, timeout=30.0):
        """Context manager wrapper for getting database connection."""
        conn = self._get_db_connection(timeout)
        try:
            yield conn
        finally:
            if conn:
                conn.close()

    def save_radio_session(self, session_id: str, state: Dict[str, Any]):
        """Persist a radio session state to SQLite."""
        try:
            with self._get_db_connection_context() as conn:
                conn.execute(
                    "INSERT OR REPLACE INTO radio_sessions (session_id, state_json, timestamp) VALUES (?, ?, CURRENT_TIMESTAMP)",
                    (session_id, json.dumps(state)),
                )
                conn.commit()
        except Exception as e:
            if isinstance(e, sqlite3.OperationalError):
                print(f"⚠️ Database locked for radio session save: {e}")
            else:
                logging.exception(f"Failed to save radio session {session_id}")
            raise

    def get_radio_session(self, session_id: str) -> Optional[Dict[str, Any]]:
        """Retrieve a persisted radio session state."""
        try:
            with self._get_db_connection_context() as conn:
                row = conn.execute(
                    "SELECT state_json FROM radio_sessions WHERE session_id = ?",
                    (session_id,),
                ).fetchone()
                if row:
                    return json.loads(row[0])
        except sqlite3.OperationalError as e:
            print(f"⚠️ Database locked for radio session load: {e}")
            raise
        return None

    def delete_radio_session(self, session_id: str):
        """Purge a radio session from both RAM and SQL via service layer."""
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                "DELETE FROM radio_sessions WHERE session_id = ?", (session_id,)
            )
            conn.commit()

    def cache_tracks(self, tracks: List[Dict[str, Any]]):
        if not tracks:
            return
        with sqlite3.connect(self.db_path) as conn:
            for t in tracks:
                track_obj = t.get("track", t)
                tid = track_obj.get("id")
                if tid:
                    conn.execute(
                        "INSERT OR REPLACE INTO track_metadata (track_id, meta_json) VALUES (?, ?)",
                        (tid, json.dumps(track_obj)),
                    )
            conn.commit()

    def cache_artists(self, artists: List[Dict[str, Any]]):
        if not artists:
            return
        with sqlite3.connect(self.db_path) as conn:
            for a in artists:
                aid = a.get("id")
                if aid:
                    conn.execute(
                        "INSERT OR REPLACE INTO artist_metadata (artist_id, meta_json) VALUES (?, ?)",
                        (aid, json.dumps(a)),
                    )
            conn.commit()

    def get_cached_tracks(self, limit: int = 20) -> List[Dict[str, Any]]:
        with sqlite3.connect(self.db_path) as conn:
            rows = conn.execute(
                "SELECT meta_json FROM track_metadata ORDER BY timestamp DESC LIMIT ?",
                (limit,),
            ).fetchall()
            return [json.loads(row[0]) for row in rows]

    def get_cached_artists(self, limit: int = 20) -> List[Dict[str, Any]]:
        with sqlite3.connect(self.db_path) as conn:
            rows = conn.execute(
                "SELECT meta_json FROM artist_metadata ORDER BY timestamp DESC LIMIT ?",
                (limit,),
            ).fetchall()
            return [json.loads(row[0]) for row in rows]

    def get_auth_manager(self):
        client_id = os.getenv("SPOTIPY_CLIENT_ID", "").strip()
        client_secret = os.getenv("SPOTIPY_CLIENT_SECRET", "").strip()
        redirect_uri = os.getenv("SPOTIPY_REDIRECT_URI", "").strip()

        return SpotifyOAuth(
            client_id=client_id,
            client_secret=client_secret,
            redirect_uri=redirect_uri,
            scope=self.scope,
            # No open_browser for automated system
            open_browser=False,
        )

    def get_validated_token(self, token: str) -> (str, bool):
        """
        Takes an access token, checks if it is expired, and refreshes it if needed.
        Returns (new_access_token, was_refreshed).
        Implements 3 retries for refresh operation specifically if requested by user.
        """
        import time

        auth_manager = self.get_auth_manager()

        # 1. Simple check: is THIS specific token expired?
        # spotipy check is via token_info dict
        # We try to find it in cache
        token_info = auth_manager.get_cached_token()

        # If the input token is current, use it.
        if token_info and token_info["access_token"] == token:
            if not auth_manager.is_token_expired(token_info):
                return token, False

        # 2. Else, try refreshing from cache.
        # We retry 3 times in case of transient network/api issues during refresh
        for attempt in range(3):
            try:
                # get_cached_token with refresh_access_token=True is the standard way
                refreshed_info = auth_manager.validate_token(token_info)
                if refreshed_info:
                    return refreshed_info["access_token"], True

                # If no cache or validate failed, try explicit refresh if we have info
                if token_info and "refresh_token" in token_info:
                    refreshed_info = auth_manager.refresh_access_token(
                        token_info["refresh_token"]
                    )
                    if refreshed_info:
                        return refreshed_info["access_token"], True
            except Exception as e:
                print(
                    f"[SpotifyService] Token refresh attempt {attempt + 1} failed: {e}"
                )
                if attempt < 2:
                    time.sleep(1)
                else:
                    raise e

        return token, False  # Fallback to original, likely will fail with 401

    def get_client(self, token: str):
        """Creates a spotipy client directly with the given token."""
        sp = spotipy.Spotify(auth=token)
        sp.auth = token  # Attach token for caching/invalidation logic
        return sp

    async def _enforce_spotify_rate_limit(self, sp: spotipy.Spotify):
        """Enforce Spotify API rate limits (~180 req/min = 3/sec)."""
        token = getattr(sp, "auth", None) or getattr(sp, "_auth", None)
        if not token:
            return

        import asyncio
        import time

        now = time.time()
        method_calls = self._rate_limits.setdefault(token, [])

        # Remove calls older than 60 seconds
        while method_calls and (now - method_calls[0]) > 60:
            method_calls.pop(0)

        # If hit near limit (>150 in last minute), wait until oldest request ages out
        if len(method_calls) >= 150:
            oldest_timestamp = method_calls[0]
            wait_seconds = max(1.0, 60 - (now - oldest_timestamp))
            print(
                f"[SpotifyService] Rate limit approaching, waiting {wait_seconds:.1f}s"
            )
            await asyncio.sleep(wait_seconds)

        # Record this call
        method_calls.append(now)

    def _get_cached_list(
        self, cache_key: str, ttl_minutes: int = 10
    ) -> Optional[List[Dict[str, Any]]]:
        """Retrieves a cached list if it exists and is within TTL."""
        try:
            with sqlite3.connect(self.db_path) as conn:
                if ttl_minutes is None or self.prefer_cache:
                    query = "SELECT data_json FROM list_cache WHERE cache_key = ?"
                    row = conn.execute(query, (cache_key,)).fetchone()
                else:
                    query = """
                        SELECT data_json FROM list_cache 
                        WHERE cache_key = ? 
                        AND (strftime('%s', 'now') - strftime('%s', timestamp)) < ?
                    """
                    row = conn.execute(query, (cache_key, ttl_minutes * 60)).fetchone()
                if row:
                    return json.loads(row[0])
        except Exception as e:
            print(f"ERROR reading list cache: {e}")
        return None

    def _save_cached_list(self, cache_key: str, data: List[Dict[str, Any]]):
        """Saves a list to the persistent cache."""
        try:
            with sqlite3.connect(self.db_path) as conn:
                conn.execute(
                    "INSERT OR REPLACE INTO list_cache (cache_key, data_json, timestamp) VALUES (?, ?, CURRENT_TIMESTAMP)",
                    (cache_key, json.dumps(data)),
                )
                conn.commit()
        except Exception as e:
            print(f"ERROR saving to list cache: {e}")

    def get_user_profile(self, token: str) -> Dict[str, Any]:
        """Fetches the current user's profile."""
        try:
            sp = spotipy.Spotify(auth=token)
            profile = sp.current_user()
            if profile and "id" in profile:
                self._user_cache[token] = profile["id"]
            return profile
        except Exception as e:
            print(f"ERROR fetching user profile: {e}")
            return {}

    def is_owner(self, token: str) -> bool:
        """Checks if the user associated with the token is the owner."""
        profile = self.get_user_profile(token)
        owner_id = os.getenv("OWNER_SPOTIFY_ID")
        return profile.get("id") == owner_id if owner_id else False

    def fetch_recent_tracks(
        self, sp: spotipy.Spotify, limit: int = 20, use_cache: bool = True
    ) -> List[Dict[str, Any]]:
        cache_key = f"recent_{limit}"
        if use_cache or self.prefer_cache:
            cached = self._get_cached_list(cache_key)
            if cached:
                print(
                    f"DEBUG: Returning {len(cached)} recent tracks from cache (Aggressive)."
                )
                return cached

        results = sp.current_user_recently_played(limit=limit)
        items = results["items"] if results else []
        if items:
            self._save_cached_list(cache_key, items)
        return items

    async def fetch_audio_features(
        self, sp: spotipy.Spotify, track_ids: List[str], force_refresh: bool = False
    ) -> List[Dict[str, Any]]:
        if not track_ids:
            return []

        cached_features = {}
        missing_ids = []

        # Check cache unless force refresh is requested
        if not force_refresh:
            with sqlite3.connect(self.db_path) as conn:
                # Chunked SQL query to avoid parameter limits (though usually 999, 100 is safer/neater)
                for i in range(0, len(track_ids), 100):
                    chunk = track_ids[i : i + 100]
                    query = f"SELECT track_id, features_json FROM audio_features WHERE track_id IN ({','.join(['?'] * len(chunk))})"
                    rows = conn.execute(query, chunk).fetchall()
                    for row in rows:
                        cached_features[row[0]] = json.loads(row[1])

        for tid in track_ids:
            if tid not in cached_features:
                missing_ids.append(tid)

        if missing_ids:
            if self.prefer_cache:
                print(
                    f"DEBUG: Cache miss for {len(missing_ids)} tracks in Prefer-Cache mode. Using mock data."
                )
                api_features = [
                    self._generate_mock_features(tid) for tid in missing_ids
                ]
            else:
                print(
                    f"DEBUG: Cache miss for {len(missing_ids)} tracks. Fetching from Spotify API..."
                )
                api_features = []
                try:
                    # Spotify API allows up to 100 IDs per request for audio features
                    for i in range(0, len(missing_ids), 100):
                        chunk = missing_ids[i : i + 100]
                        res = sp.audio_features(chunk)
                        if res:
                            api_features.extend(res)
                except Exception as e:
                    if "403" in str(e) or "Forbidden" in str(e):
                        print(
                            f"WARNING: Spotify API restricted (403). Using deterministic mock data for {len(missing_ids)} tracks."
                        )
                        api_features = [
                            self._generate_mock_features(tid) for tid in missing_ids
                        ]
                    else:
                        raise e

            if len(api_features) > 0:
                with sqlite3.connect(self.db_path) as conn:
                    for tid, feat in zip(missing_ids, api_features):
                        if feat:
                            cached_features[tid] = feat
                            conn.execute(
                                "INSERT OR REPLACE INTO audio_features (track_id, features_json) VALUES (?, ?)",
                                (tid, json.dumps(feat)),
                            )
                    conn.commit()
        else:
            print("DEBUG: All tracks found in cache.")

        # Ensure return order matches track_ids
        return [cached_features.get(tid) for tid in track_ids]

    def fetch_top_tracks(
        self,
        sp: spotipy.Spotify,
        limit: int = 50,
        time_range: str = "medium_term",
        use_cache: bool = True,
    ) -> List[Dict[str, Any]]:
        cache_key = f"top_tracks_{time_range}_{limit}"
        if use_cache or self.prefer_cache:
            cached = self._get_cached_list(cache_key)
            if cached:
                print(
                    f"DEBUG: Returning {len(cached)} top tracks from cache ({time_range}) (Aggressive)."
                )
                return cached

        all_items = []
        try:
            # Paginate to get more than 50
            for offset in range(0, min(limit, 150), 50):
                results = sp.current_user_top_tracks(
                    limit=50, offset=offset, time_range=time_range
                )
                if results and "items" in results:
                    all_items.extend(results["items"])
                    if len(results["items"]) < 50:
                        break
            if all_items:
                self._save_cached_list(cache_key, all_items)
            return all_items
        except Exception as e:
            print(f"ERROR fetching top tracks: {e}")
            return []

    def fetch_top_artists(
        self,
        sp: spotipy.Spotify,
        limit: int = 20,
        time_range: str = "medium_term",
        use_cache: bool = True,
    ) -> List[Dict[str, Any]]:
        cache_key = f"top_artists_{time_range}_{limit}"
        if use_cache or self.prefer_cache:
            cached = self._get_cached_list(cache_key)
            if cached:
                print(
                    f"DEBUG: Returning {len(cached)} top artists from cache ({time_range}) (Aggressive)."
                )
                return cached

        results = sp.current_user_top_artists(limit=limit, time_range=time_range)
        items = results["items"] if results else []
        if items:
            self._save_cached_list(cache_key, items)
        return items

    def fetch_saved_tracks(
        self, sp: spotipy.Spotify, limit: int = 150, use_cache: bool = True
    ) -> List[Dict[str, Any]]:
        cache_key = f"saved_tracks_{limit}"
        if use_cache or self.prefer_cache:
            cached = self._get_cached_list(cache_key)
            if cached:
                print(
                    f"DEBUG: Returning {len(cached)} saved tracks from cache (Aggressive)."
                )
                return cached

        all_items = []
        try:
            # Paginate deeper into library
            for offset in range(0, min(limit, 150), 50):
                results = sp.current_user_saved_tracks(limit=50, offset=offset)
                if results and "items" in results:
                    all_items.extend(results["items"])
                    if len(results["items"]) < 50:
                        break
            if all_items:
                self._save_cached_list(cache_key, all_items)
            return all_items
        except Exception as e:
            print(f"ERROR fetching saved tracks: {e}")
            return []

    async def fetch_artists(
        self, sp: spotipy.Spotify, artist_ids: List[str]
    ) -> List[Dict[str, Any]]:
        """Fetches artist details in batches, with caching and fallback."""
        if not artist_ids:
            return []

        # Remove duplicates
        unique_ids = list(dict.fromkeys(artist_ids))

        # 1. Check Cache first
        cached_results = {}
        missing_ids = []

        with sqlite3.connect(self.db_path) as conn:
            for aid in unique_ids:
                row = conn.execute(
                    "SELECT meta_json FROM artist_metadata WHERE artist_id = ?", (aid,)
                ).fetchone()
                if row:
                    cached_results[aid] = json.loads(row[0])
                else:
                    missing_ids.append(aid)

        if not missing_ids:
            return list(cached_results.values())

        # 2. Fetch missing from API in batches (Skip if PREFER_CACHE)
        fetched_results = []
        if missing_ids and self.prefer_cache:
            print(
                f"DEBUG: Missing {len(missing_ids)} artists in Prefer-Cache mode. Generating mocks."
            )
            fetched_results = [self._generate_mock_artist(aid) for aid in missing_ids]
        elif missing_ids:
            for i in range(0, len(missing_ids), 50):
                chunk = missing_ids[i : i + 50]
                try:
                    resp = sp.artists(chunk)
                    if resp and "artists" in resp:
                        # Filter out None results (can happen if ID is invalid)
                        valid_artists = [a for a in resp["artists"] if a]
                        fetched_results.extend(valid_artists)
                        # Cache them immediately
                        self.cache_artists(valid_artists)
                except Exception as e:
                    # If chunk fails (likely 403), try individual artists
                    if "403" in str(e) or "Forbidden" in str(e):
                        print(
                            f"⚠️ Batch fetch for {len(chunk)} artists failed with 403. Trying individual fallback..."
                        )
                        for aid in chunk:
                            artist = await self.get_artist_details(sp, aid)
                            fetched_results.append(artist)
                    else:
                        print(
                            f"ERROR: Batch fetch for artists failed: {e}. Falling back to mock for this chunk."
                        )
                        fetched_results.extend(
                            [self._generate_mock_artist(aid) for aid in chunk]
                        )

        # 3. Combine and return in original order (optional, but nice)
        final_results = []
        fetched_map = {a["id"]: a for a in fetched_results if a.get("id")}
        for aid in unique_ids:
            if aid in cached_results:
                final_results.append(cached_results[aid])
            elif aid in fetched_map:
                final_results.append(fetched_map[aid])
            else:
                # Last resort mock
                final_results.append(self._generate_mock_artist(aid))

        return final_results

    async def get_artist_details(
        self, sp: spotipy.Spotify, artist_id: str
    ) -> Dict[str, Any]:
        """Gets artist details with cache-first logic."""
        # Check cache
        with sqlite3.connect(self.db_path) as conn:
            row = conn.execute(
                "SELECT meta_json FROM artist_metadata WHERE artist_id = ?",
                (artist_id,),
            ).fetchone()
            if row:
                return json.loads(row[0])

        # Fetch from API (Skip if PREFER_CACHE)
        if self.prefer_cache:
            return self._generate_mock_artist(artist_id)

        try:
            artist = sp.artist(artist_id)
            if artist:
                self.cache_artists([artist])
                return artist
        except Exception as e:
            print(f"❌ Individual fetch for artist {artist_id} failed: {e}")

        return self._generate_mock_artist(artist_id)

    def _generate_mock_artist(self, artist_id: str) -> Dict[str, Any]:
        import hashlib

        h = int(hashlib.md5(artist_id.encode()).hexdigest(), 16)
        # Deterministic mock artist
        return {
            "id": artist_id,
            "name": f"Unknown Artist ({artist_id[:4]})",
            "popularity": 30 + (h % 50),  # 30 to 80
            "genres": ["Neural Flow", "Acoustic Drift"]
            if h % 2 == 0
            else ["Ambience", "Syncopation"],
            "images": [{"url": f"https://picsum.photos/200?random={h % 1000}"}],
        }

    def _generate_mock_features(self, track_id: str) -> Dict[str, Any]:
        """Generates deterministic mock features based on track_id string."""
        import hashlib

        # Use MD5 to get a stable numeric seed from the track_id
        h = int(hashlib.md5(track_id.encode()).hexdigest(), 16)

        # Scale values to 0-1 range using the hash
        return {
            "id": track_id,
            "energy": (h % 100) / 100.0,
            "valence": ((h >> 7) % 100) / 100.0,
            "danceability": ((h >> 14) % 100) / 100.0,
            "acousticness": ((h >> 21) % 100) / 100.0,
            "tempo": 60 + (h % 120),  # 60 to 180 BPM
            "speechiness": ((h >> 28) % 100) / 200.0,  # 0 to 0.5
            "instrumentalness": ((h >> 5) % 100) / 100.0,
            "liveness": ((h >> 10) % 100) / 300.0,  # 0 to 0.33
        }

    def load_historical_data(
        self, history_dir: str = "data/Spotify Extended Streaming History"
    ) -> List[Dict[str, Any]]:
        """
        Loads streaming history. Tries database first, falls back to JSON import if DB is empty.
        """
        if self._historical_cache is not None:
            return self._historical_cache

        # 1. Try Loading from DB
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute(
                "SELECT * FROM streaming_history ORDER BY ts DESC"
            ).fetchall()
            if rows:
                print(
                    f"DEBUG: Loaded {len(rows)} records from streaming_history DB table."
                )
                data = [dict(row) for row in rows]
                # Map DB columns back to the expected "History Format" for the AnalyticsEngine
                formatted_data = []
                for d in data:
                    formatted_data.append(
                        {
                            "ts": d["ts"],
                            "ms_played": d["ms_played"],
                            "master_metadata_track_name": d["track_name"],
                            "master_metadata_album_artist_name": d["artist_name"],
                            "master_metadata_album_album_name": d["album_name"],
                            "spotify_track_uri": d["track_uri"],
                            "skipped": bool(d["skipped"]),
                            "reason_start": d["reason_start"],
                            "reason_end": d["reason_end"],
                            "shuffle": bool(d["shuffle"]),
                            "offline": bool(d["offline"]),
                        }
                    )
                self._historical_cache = formatted_data
                return formatted_data

        # 2. If DB empty, import from JSON
        print("DEBUG: Historical DB empty. Importing from JSON files...")
        self.import_historical_data(history_dir)

        # Recursive call will now hit the DB path or return cached
        return self.load_historical_data(history_dir)

    def import_historical_data(
        self, history_dir: str = "data/Spotify Extended Streaming History"
    ):
        """
        Parses JSON files and inserts them into the SQLite database.
        """
        import glob

        if not os.path.isabs(history_dir):
            base_path = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
            history_dir = os.path.join(base_path, history_dir)

        pattern = os.path.join(history_dir, "Streaming_History_Audio_*.json")
        files = sorted(glob.glob(pattern))

        if not files:
            print(f"WARNING: No historical files found in {history_dir}")
            return

        total_inserted = 0
        with sqlite3.connect(self.db_path) as conn:
            for file_path in files:
                try:
                    with open(file_path, "r", encoding="utf-8") as f:
                        data = json.load(f)
                        if not isinstance(data, list):
                            continue

                        insert_data = []
                        for item in data:
                            # Skip items without track name (podcasts are often handled differently)
                            track_name = item.get("master_metadata_track_name")
                            if not track_name:
                                continue

                            insert_data.append(
                                (
                                    item.get("ts"),
                                    item.get("ms_played"),
                                    track_name,
                                    item.get("master_metadata_album_artist_name"),
                                    item.get("master_metadata_album_album_name"),
                                    item.get("spotify_track_uri"),
                                    item.get("skipped"),
                                    item.get("reason_start"),
                                    item.get("reason_end"),
                                    item.get("shuffle"),
                                    item.get("offline"),
                                )
                            )

                        if insert_data:
                            conn.executemany(
                                """
                                INSERT OR IGNORE INTO streaming_history (
                                    ts, ms_played, track_name, artist_name, album_name, 
                                    track_uri, skipped, reason_start, reason_end, shuffle, offline
                                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                            """,
                                insert_data,
                            )
                            total_inserted += len(insert_data)
                            print(
                                f"DEBUG: Parsed and queued {len(insert_data)} items from {os.path.basename(file_path)}"
                            )
                except Exception as e:
                    print(f"ERROR: Failed to import {file_path}: {e}")
            conn.commit()
        print(
            f"COMPLETED: Imported total {total_inserted} historical records into database."
        )

    # -----------------------------------------------------------------------
    # Radio-specific methods
    # -----------------------------------------------------------------------

    def fetch_recommendations(
        self,
        sp: spotipy.Spotify,
        seed_tracks: List[str] = None,
        seed_artists: List[str] = None,
        seed_genres: List[str] = None,
        limit: int = 20,
        **target_features,
    ) -> List[Dict[str, Any]]:
        """
        Wrapper around Spotify /recommendations.
        Returns a list of track objects (same schema as top-tracks).
        Raises exception on failure so caller can fall back.
        """
        kwargs = {k: v for k, v in target_features.items() if v is not None}
        result = sp.recommendations(
            seed_tracks=seed_tracks or [],
            seed_artists=seed_artists or [],
            seed_genres=seed_genres or [],
            limit=limit,
            **kwargs,
        )
        if not result or "tracks" not in result:
            return []
        tracks = result["tracks"]
        # Cache them for future fallback
        self.cache_tracks(tracks)
        return tracks

    def create_or_get_radio_playlist(
        self, sp: spotipy.Spotify, user_id: str
    ) -> Dict[str, Any]:
        """
        Find (or create) the SpotStats Radio playlist for this user.
        Returns the playlist object.
        """
        target_name = "🎙 SpotStats Radio"
        # Search existing playlists
        try:
            offset = 0
            while True:
                resp = sp.current_user_playlists(limit=50, offset=offset)
                if not resp or not resp.get("items"):
                    break
                for pl in resp["items"]:
                    if pl and pl.get("name") == target_name:
                        return pl
                if resp.get("next") is None:
                    break
                offset += 50
        except Exception as e:
            print(f"[SpotifyService] Error searching playlists: {e}")

        # Create new
        try:
            pl = sp.user_playlist_create(
                user=user_id,
                name=target_name,
                public=False,
                description="Auto-managed by SpotStats Radio. Feedback shapes your music.",
            )
            return pl
        except Exception as e:
            raise RuntimeError(f"Could not create radio playlist: {e}")

    def sync_playlist_tracks(
        self,
        sp: spotipy.Spotify,
        playlist_id: str,
        track_uris: List[str],
    ) -> None:
        """
        Replace all tracks in the playlist with the given URIs.
        Handles batching (Spotify allows max 100 per request).
        """
        if not track_uris:
            return
        try:
            # Replace first 100 (overwrites existing)
            sp.playlist_replace_items(playlist_id, track_uris[:100])
            # Append remaining in batches
            for i in range(100, len(track_uris), 100):
                sp.playlist_add_items(playlist_id, track_uris[i : i + 100])
        except Exception as e:
            print(f"[SpotifyService] Error syncing playlist: {e}")
            raise

    def add_track_to_queue(self, sp: spotipy.Spotify, track_uri: str) -> bool:
        """
        Add a single track to the user's active Spotify player queue.
        Requires user-modify-playback-state scope and an active device.
        Returns True on success, False otherwise.
        """
        try:
            sp.add_to_queue(track_uri)
            token = getattr(sp, "auth", getattr(sp, "_auth", None))
            if token:
                self.invalidate_player_cache(token)
            return True
        except Exception as e:
            print(f"[SpotifyService] Error adding to queue: {e}")
            return False

    def get_track_by_id(
        self, sp: spotipy.Spotify, track_id: str
    ) -> Optional[Dict[str, Any]]:
        """Fetch a single track by ID, cache-first."""
        # Check cache
        import sqlite3
        import json

        with sqlite3.connect(self.db_path) as conn:
            row = conn.execute(
                "SELECT meta_json FROM track_metadata WHERE track_id = ?", (track_id,)
            ).fetchone()
            if row:
                return json.loads(row[0])
        # Fetch from API
        if self.prefer_cache:
            return None
        try:
            track = sp.track(track_id)
            if track:
                self.cache_tracks([track])
            return track
        except Exception as e:
            print(f"[SpotifyService] Error fetching track {track_id}: {e}")
            return None

    def get_current_playback(self, sp: spotipy.Spotify) -> Optional[Dict[str, Any]]:
        """Fetch the current playback state, including currently playing track and progress."""
        import time

        token = getattr(sp, "auth", getattr(sp, "_auth", None))
        if not token:
            # Fallback if no token found on client
            return sp.current_playback()

        now = time.time()

        # Cache for 5 seconds (playback progress changes fast, but status doesn't need <5s resolution)
        if token in self._playback_cache:
            entry = self._playback_cache[token]
            if now - entry["timestamp"] < 5:
                return entry["data"]

        try:
            data = sp.current_playback()
            self._playback_cache[token] = {"data": data, "timestamp": now}
            return data
        except Exception as e:
            print(f"[SpotifyService] Error fetching current playback: {e}")
            return None

    def get_player_queue(self, sp: spotipy.Spotify) -> Optional[Dict[str, Any]]:
        """Fetch the user's upcoming player queue."""
        import time

        token = getattr(sp, "auth", getattr(sp, "_auth", None))
        if not token:
            return sp.queue()

        now = time.time()

        # Cache for 10 seconds
        if token in self._queue_cache:
            entry = self._queue_cache[token]
            if now - entry["timestamp"] < 10:
                return entry["data"]

        try:
            data = sp.queue()
            self._queue_cache[token] = {"data": data, "timestamp": now}
            return data
        except Exception as e:
            print(f"[SpotifyService] Error fetching player queue: {e}")
            return None

    def replace_player_context(
        self, sp: spotipy.Spotify, uris: List[str], position_ms: int = 0
    ) -> bool:
        """
        Replace the current active playback queue with a new list of URIs.
        To make it seamless for the current track, pass the current track as the first URI
        along with its current progress as position_ms.
        """
        if not uris:
            return False
        try:
            # Spotify start_playback allows up to 100 URIs
            sp.start_playback(uris=uris[:100], position_ms=position_ms)
            print(f"[SpotifyService] Replaced context with {len(uris)} items.")
            # Invalidate cache so next fetch gets fresh data
            token = getattr(sp, "auth", getattr(sp, "_auth", None))
            if token:
                self.invalidate_player_cache(token)
            return True
        except Exception as e:
            print(f"[SpotifyService] Error replacing player context: {e}")
            return False

    def invalidate_player_cache(self, token: str):
        """Manually clear queue and playback caches for a token."""
        self._queue_cache.pop(token, None)
        self._playback_cache.pop(token, None)

    def skip_player_track(self, sp: spotipy.Spotify) -> bool:
        """Skip the currently playing track in Spotify."""
        try:
            sp.next_track()
            token = getattr(sp, "auth", getattr(sp, "_auth", None))
            if token:
                self.invalidate_player_cache(token)
            return True
        except Exception as e:
            print(f"[SpotifyService] Error skipping track: {e}")
            return False
