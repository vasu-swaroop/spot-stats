from typing import List, Dict, Any, Optional
from pydantic import BaseModel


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
