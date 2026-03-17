import os
import spotipy
import sqlite3
import json
from spotipy.oauth2 import SpotifyOAuth
from typing import List, Dict, Any

class SpotifyService:
    def __init__(self, db_path: str = "spotify_cache.db"):
        self.scope = "user-read-recently-played user-top-read user-read-playback-state user-library-read"
        self.sp = None
        self.db_path = db_path
        self._historical_cache = None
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
            conn.commit()

    def cache_tracks(self, tracks: List[Dict[str, Any]]):
        if not tracks:
            return
        with sqlite3.connect(self.db_path) as conn:
            for t in tracks:
                track_obj = t.get('track', t)
                tid = track_obj.get('id')
                if tid:
                    conn.execute(
                        "INSERT OR REPLACE INTO track_metadata (track_id, meta_json) VALUES (?, ?)",
                        (tid, json.dumps(track_obj))
                    )
            conn.commit()

    def cache_artists(self, artists: List[Dict[str, Any]]):
        if not artists:
            return
        with sqlite3.connect(self.db_path) as conn:
            for a in artists:
                aid = a.get('id')
                if aid:
                    conn.execute(
                        "INSERT OR REPLACE INTO artist_metadata (artist_id, meta_json) VALUES (?, ?)",
                        (aid, json.dumps(a))
                    )
            conn.commit()

    def get_cached_tracks(self, limit: int = 20) -> List[Dict[str, Any]]:
        with sqlite3.connect(self.db_path) as conn:
            rows = conn.execute("SELECT meta_json FROM track_metadata ORDER BY timestamp DESC LIMIT ?", (limit,)).fetchall()
            return [json.loads(row[0]) for row in rows]

    def get_cached_artists(self, limit: int = 20) -> List[Dict[str, Any]]:
        with sqlite3.connect(self.db_path) as conn:
            rows = conn.execute("SELECT meta_json FROM artist_metadata ORDER BY timestamp DESC LIMIT ?", (limit,)).fetchall()
            return [json.loads(row[0]) for row in rows]

    def get_auth_manager(self):
        client_id = os.getenv("SPOTIPY_CLIENT_ID", "").strip()
        client_secret = os.getenv("SPOTIPY_CLIENT_SECRET", "").strip()
        redirect_uri = os.getenv("SPOTIPY_REDIRECT_URI", "").strip()
        
        return SpotifyOAuth(
            client_id=client_id,
            client_secret=client_secret,
            redirect_uri=redirect_uri,
            scope=self.scope
        )

    def get_client(self, token_info: Dict[str, Any]):
        return spotipy.Spotify(auth=token_info['access_token'])

    def fetch_recent_tracks(self, sp: spotipy.Spotify, limit: int = 20) -> List[Dict[str, Any]]:
        results = sp.current_user_recently_played(limit=limit)
        return results['items'] if results else []

    async def fetch_audio_features(self, sp: spotipy.Spotify, track_ids: List[str], force_refresh: bool = False) -> List[Dict[str, Any]]:
        if not track_ids:
            return []

        cached_features = {}
        missing_ids = []

        # Check cache unless force refresh is requested
        if not force_refresh:
            with sqlite3.connect(self.db_path) as conn:
                # Chunked SQL query to avoid parameter limits (though usually 999, 100 is safer/neater)
                for i in range(0, len(track_ids), 100):
                    chunk = track_ids[i:i+100]
                    query = f"SELECT track_id, features_json FROM audio_features WHERE track_id IN ({','.join(['?']*len(chunk))})"
                    rows = conn.execute(query, chunk).fetchall()
                    for row in rows:
                        cached_features[row[0]] = json.loads(row[1])

        for tid in track_ids:
            if tid not in cached_features:
                missing_ids.append(tid)

        if missing_ids:
            print(f"DEBUG: Cache miss for {len(missing_ids)} tracks. Fetching from Spotify API...")
            api_features = []
            try:
                # Spotify API allows up to 100 IDs per request for audio features
                for i in range(0, len(missing_ids), 100):
                    chunk = missing_ids[i:i+100]
                    res = sp.audio_features(chunk)
                    if res:
                        api_features.extend(res)
            except Exception as e:
                if "403" in str(e) or "Forbidden" in str(e):
                    print(f"WARNING: Spotify API restricted (403). Using deterministic mock data for {len(missing_ids)} tracks.")
                    api_features = [self._generate_mock_features(tid) for tid in missing_ids]
                else:
                    raise e
            
            if len(api_features) > 0:
                with sqlite3.connect(self.db_path) as conn:
                    for tid, feat in zip(missing_ids, api_features):
                        if feat:
                            cached_features[tid] = feat
                            conn.execute(
                                "INSERT OR REPLACE INTO audio_features (track_id, features_json) VALUES (?, ?)",
                                (tid, json.dumps(feat))
                            )
                    conn.commit()
        else:
            print("DEBUG: All tracks found in cache.")

        # Ensure return order matches track_ids
        return [cached_features.get(tid) for tid in track_ids]

    def fetch_top_tracks(self, sp: spotipy.Spotify, limit: int = 50, time_range: str = 'medium_term') -> List[Dict[str, Any]]:
        all_items = []
        try:
            # Paginate to get more than 50
            for offset in range(0, min(limit, 150), 50):
                results = sp.current_user_top_tracks(limit=50, offset=offset, time_range=time_range)
                if results and 'items' in results:
                    all_items.extend(results['items'])
                    if len(results['items']) < 50:
                        break
            return all_items
        except Exception as e:
            print(f"ERROR fetching top tracks: {e}")
            return []

    def fetch_top_artists(self, sp: spotipy.Spotify, limit: int = 20, time_range: str = 'medium_term') -> List[Dict[str, Any]]:
        results = sp.current_user_top_artists(limit=limit, time_range=time_range)
        return results['items'] if results else []

    def fetch_saved_tracks(self, sp: spotipy.Spotify, limit: int = 150) -> List[Dict[str, Any]]:
        all_items = []
        try:
            # Paginate deeper into library
            for offset in range(0, min(limit, 150), 50):
                results = sp.current_user_saved_tracks(limit=50, offset=offset)
                if results and 'items' in results:
                    all_items.extend(results['items'])
                    if len(results['items']) < 50:
                        break
            return all_items
        except Exception as e:
            print(f"ERROR fetching saved tracks: {e}")
            return []

    async def fetch_artists(self, sp: spotipy.Spotify, artist_ids: List[str]) -> List[Dict[str, Any]]:
        if not artist_ids:
            return []
        
        try:
            # Spotify allows up to 50 IDs per request
            results = []
            for i in range(0, len(artist_ids), 50):
                chunk = artist_ids[i:i+50]
                try:
                    resp = sp.artists(chunk)
                    if resp and 'artists' in resp:
                        results.extend(resp['artists'])
                except Exception as e:
                    print(f"ERROR: Batch fetch for artists failed: {e}. Falling back to mock for this chunk.")
                    results.extend([self._generate_mock_artist(aid) for aid in chunk])
            return results
        except Exception as e:
            print(f"CRITICAL ERROR: fetch_artists overall failure: {e}")
            return [self._generate_mock_artist(aid) for aid in artist_ids]

    def _generate_mock_artist(self, artist_id: str) -> Dict[str, Any]:
        import hashlib
        h = int(hashlib.md5(artist_id.encode()).hexdigest(), 16)
        # Deterministic mock artist
        return {
            "id": artist_id,
            "name": f"Unknown Artist ({artist_id[:4]})",
            "popularity": 30 + (h % 50), # 30 to 80
            "genres": ["Neural Flow", "Acoustic Drift"] if h % 2 == 0 else ["Ambience", "Syncopation"],
            "images": [{"url": f"https://picsum.photos/200?random={h%1000}"}]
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
            "tempo": 60 + (h % 120), # 60 to 180 BPM
            "speechiness": ((h >> 28) % 100) / 200.0, # 0 to 0.5
            "instrumentalness": ((h >> 5) % 100) / 100.0,
            "liveness": ((h >> 10) % 100) / 300.0, # 0 to 0.33
        }

    def load_historical_data(self, history_dir: str = "data/Spotify Extended Streaming History") -> List[Dict[str, Any]]:
        """
        Loads streaming history. Tries database first, falls back to JSON import if DB is empty.
        """
        if self._historical_cache is not None:
            return self._historical_cache

        # 1. Try Loading from DB
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute("SELECT * FROM streaming_history ORDER BY ts DESC").fetchall()
            if rows:
                print(f"DEBUG: Loaded {len(rows)} records from streaming_history DB table.")
                data = [dict(row) for row in rows]
                # Map DB columns back to the expected "History Format" for the AnalyticsEngine
                formatted_data = []
                for d in data:
                    formatted_data.append({
                        "ts": d['ts'],
                        "ms_played": d['ms_played'],
                        "master_metadata_track_name": d['track_name'],
                        "master_metadata_album_artist_name": d['artist_name'],
                        "master_metadata_album_album_name": d['album_name'],
                        "spotify_track_uri": d['track_uri'],
                        "skipped": bool(d['skipped']),
                        "reason_start": d['reason_start'],
                        "reason_end": d['reason_end'],
                        "shuffle": bool(d['shuffle']),
                        "offline": bool(d['offline'])
                    })
                self._historical_cache = formatted_data
                return formatted_data

        # 2. If DB empty, import from JSON
        print("DEBUG: Historical DB empty. Importing from JSON files...")
        self.import_historical_data(history_dir)
        
        # Recursive call will now hit the DB path or return cached
        return self.load_historical_data(history_dir)

    def import_historical_data(self, history_dir: str = "data/Spotify Extended Streaming History"):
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
                    with open(file_path, 'r', encoding='utf-8') as f:
                        data = json.load(f)
                        if not isinstance(data, list): continue
                        
                        insert_data = []
                        for item in data:
                            # Skip items without track name (podcasts are often handled differently)
                            track_name = item.get('master_metadata_track_name')
                            if not track_name: continue
                            
                            insert_data.append((
                                item.get('ts'),
                                item.get('ms_played'),
                                track_name,
                                item.get('master_metadata_album_artist_name'),
                                item.get('master_metadata_album_album_name'),
                                item.get('spotify_track_uri'),
                                item.get('skipped'),
                                item.get('reason_start'),
                                item.get('reason_end'),
                                item.get('shuffle'),
                                item.get('offline')
                            ))
                        
                        if insert_data:
                            conn.executemany("""
                                INSERT OR IGNORE INTO streaming_history (
                                    ts, ms_played, track_name, artist_name, album_name, 
                                    track_uri, skipped, reason_start, reason_end, shuffle, offline
                                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                            """, insert_data)
                            total_inserted += len(insert_data)
                            print(f"DEBUG: Parsed and queued {len(insert_data)} items from {os.path.basename(file_path)}")
                except Exception as e:
                    print(f"ERROR: Failed to import {file_path}: {e}")
            conn.commit()
        print(f"COMPLETED: Imported total {total_inserted} historical records into database.")

