import datetime
from typing import List, Dict, Any

class AnalyticsEngine:
    """
    Engine for processing Spotify listening history meta-data into behavioral insights.
    Focuses on temporal and sequential patterns.
    """
    
    def __init__(self):
        pass

    def preprocess_listening_data(self, tracks: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Enhances raw track data with derived features like sessions, skips, and temporal buckets.
        Handles both Spotify API format and Extended Streaming History format.
        """
        processed_tracks = []
        
        for t in tracks:
            # Handle Extended Streaming History format vs Spotify API format
            # API format usually has a 'track' key or 'played_at'
            # History format has 'ts', 'master_metadata_track_name', etc.
            
            played_at_str = t.get('played_at') or t.get('ts')
            if not played_at_str:
                continue
                
            try:
                # Parse "2023-10-27T12:34:56.789Z"
                # Both formats use ISO-like but History is often simpler "YYYY-MM-DDTHH:MM:SSZ"
                end_ts = datetime.datetime.fromisoformat(played_at_str.replace('Z', '+00:00'))
            except ValueError:
                continue

            ms_played = t.get('ms_played', 0)
            
            # Map names based on format
            if 'master_metadata_track_name' in t:
                # Extended Streaming History format
                track_name = t.get('master_metadata_track_name')
                artist_name = t.get('master_metadata_album_artist_name')
                album_name = t.get('master_metadata_album_album_name')
                duration_ms = 0 # Not directly in history usually, but ms_played is there
                is_skip_flag = t.get('skipped', False)
            else:
                # Spotify API format
                track_obj = t.get('track', t)
                track_name = track_obj.get('name')
                artist_name = track_obj['artists'][0].get('name') if track_obj.get('artists') else 'Unknown'
                album_name = track_obj.get('album', {}).get('name')
                duration_ms = track_obj.get('duration_ms', 0)
                is_skip_flag = t.get('skipped', False)

            # Derived Features
            start_ts = end_ts - datetime.timedelta(milliseconds=ms_played)
            
            processed_track = {
                'id': t.get('spotify_track_uri', t.get('id')),
                'name': track_name,
                'artist': artist_name,
                'album': album_name,
                'end_ts': end_ts,
                'start_ts': start_ts,
                'ms_played': ms_played,
                'duration_ms': duration_ms,
                'date': end_ts.date().isoformat(),
                'hour': end_ts.hour,
                'weekday': end_ts.weekday(), # 0=Mon, 6=Sun
                'minutes_played': ms_played / 60000.0,
                'is_skip': is_skip_flag or (ms_played < 10000),
                'is_full_play': ms_played > (duration_ms * 0.8) if duration_ms > 0 else ms_played > 30000,
            }
            # Only include valid tracks
            if track_name and artist_name:
                processed_tracks.append(processed_track)
            
        # Sort by completion time
        processed_tracks.sort(key=lambda x: x['end_ts'])
        return processed_tracks

    def sessionize_data(self, processed_tracks: List[Dict[str, Any]], gap_threshold_min: int = 30) -> List[Dict[str, Any]]:
        """
        Groups tracks into sessions. A new session starts if the gap between tracks exceeds threshold.
        """
        if not processed_tracks:
            return []
            
        sessions = []
        current_session = {
            'session_id': 0,
            'tracks': [],
            'start_time': None,
            'end_time': None,
            'total_ms': 0,
            'track_count': 0,
            'unique_artists': set(),
            'skip_count': 0
        }
        
        session_id = 1
        
        for i, track in enumerate(processed_tracks):
            if not current_session['tracks']:
                # Start first session
                current_session['start_time'] = track['start_ts']
                current_session['session_id'] = session_id
                
            else:
                last_track = processed_tracks[i-1]
                gap = (track['start_ts'] - last_track['end_ts']).total_seconds() / 60.0
                
                if gap > gap_threshold_min:
                    # New Session
                    # Finalize current
                    current_session['end_time'] = last_track['end_ts']
                    current_session['unique_artists'] = list(current_session['unique_artists'])
                    sessions.append(current_session)
                    
                    # Reset
                    session_id += 1
                    current_session = {
                        'session_id': session_id,
                        'tracks': [],
                        'start_time': track['start_ts'],
                        'end_time': None,
                        'total_ms': 0,
                        'track_count': 0,
                        'unique_artists': set(),
                        'skip_count': 0
                    }
            
            current_session['tracks'].append(track)
            current_session['total_ms'] += track['ms_played']
            current_session['track_count'] += 1
            current_session['unique_artists'].add(track['artist'])
            if track['is_skip']:
                current_session['skip_count'] += 1
                
        # Add last session
        if current_session['tracks']:
            current_session['end_time'] = processed_tracks[-1]['end_ts']
            current_session['unique_artists'] = list(current_session['unique_artists'])
            sessions.append(current_session)
            
        return sessions

    def get_summary_stats(self, processed_tracks: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Computes high-level behavioral stats.
        """
        if not processed_tracks:
            return {}
            
        total_ms = sum(t['ms_played'] for t in processed_tracks)
        total_skips = sum(1 for t in processed_tracks if t['is_skip'])
        
        return {
            'total_minutes': total_ms / 60000.0,
            'track_count': len(processed_tracks),
            'skip_rate': (total_skips / len(processed_tracks)) * 100 if processed_tracks else 0,
            'top_hour': self._get_mode([t['hour'] for t in processed_tracks]),
            'top_weekday': self._get_mode([t['weekday'] for t in processed_tracks])
        }

    def get_evolution_stats(self, processed_tracks: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Computes yearly listening evolution.
        """
        from collections import Counter
        yearly_data = {}
        for t in processed_tracks:
            year = t['end_ts'].year
            if year not in yearly_data:
                yearly_data[year] = {
                    'year': year,
                    'minutes_played': 0,
                    'track_count': 0,
                    'artists': Counter()
                }
            yearly_data[year]['minutes_played'] += t['minutes_played']
            yearly_data[year]['track_count'] += 1
            yearly_data[year]['artists'][t['artist']] += 1

        results = []
        for year in sorted(yearly_data.keys()):
            y = yearly_data[year]
            top_artist = y['artists'].most_common(1)
            results.append({
                'year': year,
                'minutes_played': round(y['minutes_played'], 2),
                'track_count': y['track_count'],
                'top_artist': top_artist[0][0] if top_artist else "Unknown"
            })
        return results

    def get_discovery_stats(self, processed_tracks: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Computes monthly discovery rates (new artists found).
        """
        from collections import Counter
        seen_artists = set()
        monthly_discovery = {}
        
        # Ensure data is sorted by time
        sorted_tracks = sorted(processed_tracks, key=lambda x: x['end_ts'])
        
        for t in sorted_tracks:
            artist = t['artist']
            month_key = t['end_ts'].strftime('%Y-%m')
            
            if month_key not in monthly_discovery:
                monthly_discovery[month_key] = 0
                
            if artist not in seen_artists:
                seen_artists.add(artist)
                monthly_discovery[month_key] += 1
        
        results = []
        for month in sorted(monthly_discovery.keys()):
            results.append({
                'month': month,
                'new_artists': monthly_discovery[month]
            })
        
        # Return only the last 24 months for visualization clarity
        return results[-24:]

    def _get_mode(self, data: list):
        if not data:
            return None
        from collections import Counter
        return Counter(data).most_common(1)[0][0]
