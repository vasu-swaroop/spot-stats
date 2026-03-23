import pandas as pd
import numpy as np
from typing import List, Dict, Any
from sklearn.cluster import KMeans
from datetime import datetime

class VibeEngine:
    def __init__(self):
        self.archetypes = {
            "midnight_thinker": {
                "name": "The Midnight Thinker", 
                "desc": "Low energy, low valence. Deep, introspective vibes for quiet contemplation.",
                "traits": ["Introspective", "Calm", "Melancholic"],
                "color": "#4A90E2"
            },
            "neon_sprinter": {
                "name": "The Neon Sprinter", 
                "desc": "High energy, high valence. Peak productivity and vibrant joy.",
                "traits": ["Energetic", "Optimistic", "Driven"],
                "color": "#FFD700"
            },
            "calm_ocean": {
                "name": "The Calm Ocean", 
                "desc": "Low energy, high valence. Peaceful, content, and emotionally balanced.",
                "traits": ["Serene", "Balanced", "Harmonious"],
                "color": "#50E3C2"
            },
            "storm_rider": {
                "name": "The Storm Rider", 
                "desc": "High energy, low valence. Intense, focused, and emotionally raw.",
                "traits": ["Intense", "Focused", "Raw"],
                "color": "#E94E77"
            },
            "acoustic_soul": {
                "name": "The Acoustic Soul",
                "desc": "High acousticness. You prefer the raw, organic warmth of real instruments.",
                "traits": ["Organic", "Warm", "Authentic"],
                "color": "#D4AF37"
            },
            "rhythmic_nomad": {
                "name": "The Rhythmic Nomad",
                "desc": "High danceability. You move to the beat of an ever-changing drum.",
                "traits": ["Rhythmic", "Fluid", "Vibrant"],
                "color": "#BD10E0"
            },
            "chillwave_dreamer": {
                "name": "The Chillwave Dreamer",
                "desc": "High valence, mid-low energy. Dreaming in technicolor lofi.",
                "traits": ["Dreamy", "Lofi", "Ethereal"],
                "color": "#F8BBD0"
            },
            "cyberpunk_rebel": {
                "name": "The Cyberpunk Rebel",
                "desc": "High energy, high speechiness. Sharp, edgy, and full of conviction.",
                "traits": ["Edgy", "Bold", "Commanding"],
                "color": "#00F2FF"
            }
        }

    def _generate_insights(self, stats: Dict[str, float], artists: List[Dict[str, Any]] = None, tracks: List[Dict[str, Any]] = None) -> List[str]:
        insights = []
        
        # Analyze top artist if available
        top_artist_name = None
        if artists:
            # Assumes artists list has some frequency order or we just pick the first few
            # We can get the most common artist from tracks if tracks is provided
            if tracks:
                from collections import Counter
                artist_names = []
                for t in tracks:
                    track_obj = t.get('track', t)
                    if track_obj and track_obj.get('artists'):
                        artist_names.append(track_obj['artists'][0].get('name', 'Unknown'))
                if artist_names:
                    top_artist_name = Counter(artist_names).most_common(1)[0][0]
            elif artists:
                top_artist_name = artists[0].get('name')

        # Energy Insights
        if stats["energy"] > 0.8:
            if top_artist_name:
                insights.append(f"Your energy levels are peaking. High-octane tracks from artists like {top_artist_name} are dominating your feed.")
            else:
                insights.append("Your energy levels are peaking. You're in a high-octane state of mind.")
        elif stats["energy"] < 0.2:
            insights.append("You're in a deep recharge phase. Minimalist textures are dominating.")
        else:
            insights.append("You're maintaining a balanced neural steady-state.")
            
        # Valence Insights
        if stats["valence"] > 0.7:
            insights.append("There's a noticeable euphoria and positive drift in your current rotation.")
        elif stats["valence"] < 0.3:
            insights.append("You're exploring deeper, more sombre emotional landscapes.")
        else:
            insights.append("Your emotional output is currently in a state of equilibrium.")
            
        # Diversity/Focus
        if stats["dance"] > 0.75:
            if top_artist_name:
                insights.append(f"Rhythm is your primary language right now. Heavy syncopation detected, driven by {top_artist_name}.")
            else:
                insights.append("Rhythm is your primary language right now. Heavy syncopation detected.")
        elif stats["dance"] < 0.3:
            insights.append("Structural complexity is outweighing rhythmic drive in your feed.")

        # Acoustic/Industrial
        if stats["acoustic"] > 0.7:
            insights.append("You are craving unplugged, visceral sonic experiences.")
        elif stats["acoustic"] < 0.2:
            insights.append("Industrial textures and synthetic layers are your current focus.")

        if stats["speech"] > 0.4:
            insights.append("You're leaning into lyrical complexity and spoken-word textures.")
            
        return insights[:4]

    def _empty_profile(self) -> Dict[str, Any]:
        return {
            "archetype": "Unknown",
            "energy_level": 0.0,
            "valence_level": 0.0,
            "danceability_level": 0.0,
            "tempo": 0.0,
            "acousticness_level": 0.0,
            "speechiness_level": 0.0,
            "description": "No music data found. Try playing some tracks on Spotify first!",
            "insights": [],
            "traits": [],
            "track_count": 0,
            "color": "#1DB954",
            "genres": [],
            "niche_factor": None,
            "discovery_score": 50,
            "neural_palette": ["#1DB954", "#191414", "#FFFFFF"],
            "chronobiology": []
        }

    def process_genres(self, artists: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        if not artists:
            return []
        
        genre_count = {}
        for artist in artists:
            for genre in artist.get('genres', []):
                genre_count[genre] = genre_count.get(genre, 0) + 1
        
        if not genre_count:
            # Synthetic Fallback if Spotify has no Genre data for these specific artists
            # This ensures the UI is never empty
            return [{"name": "Spectral Flow", "value": 1, "percent": 100.0}]
        
        sorted_genres = sorted(genre_count.items(), key=lambda x: x[1], reverse=True)
        total = sum(genre_count.values()) or 1
        
        return [
            {"name": name.title(), "value": count, "percent": round((count / total) * 100, 1)}
            for name, count in sorted_genres[:5]
        ]

    def calculate_niche_factor(self, tracks: List[Dict[str, Any]], artists: List[Dict[str, Any]] = None) -> int:
        """
        Calculates how 'obscure' or 'popular' the listening habits are.
        Uses a non-linear scale to reward truly underground/niche discovery.
        """
        popularities = []
        if tracks:
            for t in tracks:
                track_obj = t.get('track', t)
                p = track_obj.get('popularity')
                if p is not None:
                    popularities.append(p)
                elif 'track' in t and t['track'].get('popularity') is not None:
                    popularities.append(t['track']['popularity'])
        
        # Fallback to artists if tracks missing popularity
        if not popularities and artists:
            for a in artists:
                if 'popularity' in a:
                    popularities.append(a['popularity'])
        
        if not popularities:
            return None
            
        # Non-linear scaling: Obscurity is more significant than popularity.
        # We take the mean of squared distances from 100 to emphasize the 'niche' tail.
        # This makes a few very obscure tracks have more impact than a few very popular ones.
        niche_values = [100 - p for p in popularities]
        
        # We use a quadratic mean (RMS) of the obscurity values to emphasize outliers
        rms_niche = np.sqrt(np.mean(np.square(niche_values)))
        
        # Adjusting the score to feel more "correct" for average users
        # 0-20: Mainstream, 20-50: Balanced, 50-80: Underground, 80+: Deeply Obscure
        final_score = rms_niche * 1.1 # Slight boost to feel more "rewarding"
        
        return int(max(0, min(100, final_score)))

    def analyze_chronobiology(self, tracks: List[Dict[str, Any]], features: List[Dict[str, Any]], stats: Dict[str, float] = None) -> List[Dict[str, Any]]:
        """Maps audio features to time of day or generates vibe-based rhythm."""
        buckets = [[] for _ in range(24)]
        
        if tracks:
            feat_map = {f['id']: f for f in features if f}
            for t in tracks:
                played_at = t.get('played_at')
                if not played_at:
                    continue
                
                try:
                    dt = datetime.fromisoformat(played_at.replace('Z', '+00:00'))
                    hour = dt.hour
                    track_id = t.get('track', {}).get('id')
                    if track_id in feat_map:
                        buckets[hour].append(feat_map[track_id]['energy'])
                except Exception:
                    continue
                    
        chrono = []
        real_data_count = len([b for b in buckets if b])
        
        # If we have real data for at least 3 distinct hours, use it purely
        if real_data_count >= 3:
            for h in range(24):
                avg_energy = sum(buckets[h]) / len(buckets[h]) if buckets[h] else 0.0
                chrono.append({"hour": h, "energy": float(avg_energy)})
        elif stats:
            # Not enough data for a real clock, generate a "Hypothetical Neural Cycle"
            # but keep it very simple and smooth so it's clearly a 'profile' result
            base_energy = stats.get("energy", 0.5)
            peak_hour = 20 if base_energy > 0.6 else 10 # Workday vs Late Night
            for h in range(24):
                dist = min(abs(h - peak_hour), 24 - abs(h - peak_hour))
                # Smooth bell curve
                sim_energy = base_energy * np.exp(-(dist**2) / (2 * 5**2))
                sim_energy = max(0.1, min(0.9, sim_energy))
                chrono.append({"hour": h, "energy": float(sim_energy)})
        else:
            chrono = [{"hour": h, "energy": 0.5} for h in range(24)]
            
        return chrono

    def calculate_discovery_score(self, tracks: List[Dict[str, Any]], top_artist_ids: set = None) -> int:
        """Calculates discovery based on how many tracks are from new (not in baseline top) artists."""
        if not tracks or not top_artist_ids:
            # Fallback to diversity ratio if no baseline
            artists = set()
            for t in tracks:
                track_obj = t.get('track', t)
                if track_obj and track_obj.get('artists'):
                    artists.add(track_obj['artists'][0].get('id'))
            diversity = (len(artists) / max(1, len(tracks))) * 100
            return min(max(int(diversity), 10), 100)
        
        discovery_count = 0
        current_artists = set()
        for t in tracks:
            track_obj = t.get('track', t)
            if track_obj and track_obj.get('artists'):
                aid = track_obj['artists'][0].get('id')
                current_artists.add(aid)
                if aid not in top_artist_ids:
                    discovery_count += 1
        
        # Discovery is the % of tracks from artists NOT in your all-time top list
        score = (discovery_count / len(tracks)) * 100
        # If score is suspiciously high (95+), and we have a lot of tracks, 
        # it might be a library shuffle. Cap it to something interesting but not 'broken-looking'.
        real_score = min(max(int(score), 10), 98)
        return real_score

    def generate_neural_palette(self, features: List[Dict[str, Any]], artists: List[Dict[str, Any]]) -> List[str]:
        """Generates a 3-color palette based on the vibe."""
        if not features:
            return ["#1DB954", "#191414", "#FFFFFF"]
            
        df = pd.DataFrame(features)
        avg_energy = df['energy'].mean()
        avg_valence = df['valence'].mean()
        
        # Base color 1: Derived from Valence/Energy
        # High Energy + High Valence = Bright Gold/Yellow
        # Low Energy + Low Valence = Deep Blue
        # High Energy + Low Valence = Aggressive Red/Pink
        # Low Energy + High Valence = Calm Turquoise
        
        if avg_energy > 0.6:
            c1 = "#FFD700" if avg_valence > 0.5 else "#E94E77"
        else:
            c1 = "#50E3C2" if avg_valence > 0.5 else "#4A90E2"
            
        # Base color 2: Inverted or Complementary
        c2 = "#BD10E0" if avg_energy > 0.5 else "#00F2FF"
        
        # Base color 3: Accent from genres (simulated)
        c3 = "#FFFFFF" 
        
        return [c1, c2, c3]

    def calculate_vibe_drift(self, features: List[Dict[str, Any]]) -> float:
        """
        Calculates how much the current mood (most recent tracks) has shifted 
        compared to the general vibe of the provided dataset.
        """
        if len(features) < 10:
            return 0.0
            
        df = pd.DataFrame(features)
        
        # We assume the first items in the feature list are the most recent (Recently Played)
        # We compare the top 15% (recent pulse) to the entire 100% (baseline vibe)
        split = max(3, int(len(df) * 0.15))
        
        recent_energy = df.iloc[:split]['energy'].mean()
        recent_valence = df.iloc[:split]['valence'].mean()
        
        base_energy = df['energy'].mean()
        base_valence = df['valence'].mean()
        
        # Drift = Weighted combination of Energy shift and Valence shift
        # This shows if you are currently 'higher' or 'lower' energy/valence than usual.
        energy_drift = (recent_energy - base_energy)
        valence_drift = (recent_valence - base_valence)
        
        # Combined drift: We want to show the magnitude of the "vibe shift"
        # but keep it signed so + means more energetic/happier, - means chiller/sadder
        total_drift = (energy_drift + valence_drift) / 2 * 100
        
        return round(total_drift, 1)

    def generate_musical_signature(self, stats: Dict[str, float]) -> str:
        """Generates a short poetic summary of the acoustics."""
        sig = []
        if stats["energy"] > 0.7:
            sig.append("High-Octane")
        else:
            sig.append("Atmospheric")
        
        if stats["valence"] > 0.6:
            sig.append("Radiant")
        else:
            sig.append("Submerged")
        
        if stats["acoustic"] > 0.6:
            sig.append("Organic")
        else:
            sig.append("Industrial")
        
        return " // ".join(sig)

    def process_vibe(self, features: List[Dict[str, Any]], artists: List[Dict[str, Any]] = None, tracks: List[Dict[str, Any]] = None, top_artist_ids: set = None) -> Dict[str, Any]:
        if not features:
            return self._empty_profile()

        valid_features = [f for f in features if f is not None]
        if not valid_features:
            return self._empty_profile()

        df = pd.DataFrame(valid_features)
        
        try:
            cluster_data = df[['energy', 'valence', 'danceability']].values
            n_clusters = min(len(valid_features), 4)
            if n_clusters > 1:
                kmeans = KMeans(n_clusters=n_clusters, random_state=42, n_init='auto')
                clusters = kmeans.fit_predict(cluster_data)
                df['cluster'] = clusters
            else:
                df['cluster'] = 0
        except Exception as e:
            print(f"ML Clustering failed: {e}")
            df['cluster'] = 0

        stats = {
            "energy": float(df['energy'].mean()) if 'energy' in df.columns else 0.5,
            "valence": float(df['valence'].mean()) if 'valence' in df.columns else 0.5,
            "dance": float(df['danceability'].mean()) if 'danceability' in df.columns else 0.5,
            "tempo": float(df['tempo'].mean()) if 'tempo' in df.columns else 120.0,
            "acoustic": float(df['acousticness'].mean()) if 'acousticness' in df.columns else 0.5,
            "speech": float(df['speechiness'].mean()) if 'speechiness' in df.columns else 0.1,
        }

        ideals = {
            "midnight_thinker": [0.2, 0.2, 0.3],
            "neon_sprinter": [0.9, 0.9, 0.7],
            "calm_ocean": [0.2, 0.8, 0.4],
            "storm_rider": [0.9, 0.2, 0.5],
            "acoustic_soul": [0.4, 0.5, 0.3],
            "rhythmic_nomad": [0.7, 0.6, 0.9],
            "chillwave_dreamer": [0.4, 0.8, 0.5],
            "cyberpunk_rebel": [0.8, 0.5, 0.6]
        }
        
        current_vec = np.array([stats["energy"], stats["valence"], stats["dance"]])
        best_archetype = "midnight_thinker"
        min_dist = float('inf')
        
        for name, ideal_vec in ideals.items():
            dist = np.linalg.norm(current_vec - np.array(ideal_vec))
            if dist < min_dist:
                min_dist = dist
                best_archetype = name
        
        # Calculate new metrics
        niche_factor = self.calculate_niche_factor(tracks or [], artists)
        chronobiology = self.analyze_chronobiology(tracks or [], valid_features, stats)
        discovery_score = self.calculate_discovery_score(tracks or [], top_artist_ids)
        vibe_drift = self.calculate_vibe_drift(valid_features)
        musical_signature = self.generate_musical_signature(stats)

        if stats["acoustic"] > 0.7:
            best_archetype = "acoustic_soul"
        elif stats["speech"] > 0.4 and stats["energy"] > 0.6:
            best_archetype = "cyberpunk_rebel"

        archetype = self.archetypes[best_archetype]
        
        return {
            "archetype": archetype["name"],
            "energy_level": stats["energy"],
            "valence_level": stats["valence"],
            "danceability_level": stats["dance"],
            "tempo": stats["tempo"],
            "acousticness_level": stats["acoustic"],
            "speechiness_level": stats["speech"],
            "description": archetype["desc"],
            "musical_signature": musical_signature,
            "insights": self._generate_insights(stats, artists=artists, tracks=tracks),
            "traits": archetype["traits"],
            "track_count": len(valid_features),
            "color": archetype["color"],
            "genres": self.process_genres(artists) if artists else [],
            "niche_factor": niche_factor,
            "discovery_score": discovery_score,
            "vibe_drift": vibe_drift,
            "neural_palette": self.generate_neural_palette(valid_features, artists),
            "chronobiology": chronobiology
        }
