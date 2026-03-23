from datetime import datetime
from typing import List, Dict, Any, Optional
from pydantic import BaseModel


class AnalyticsSession(BaseModel):
    session_id: int
    start_time: datetime
    end_time: datetime
    total_ms: float
    track_count: int
    unique_artists: List[str]
    skip_count: int


class AnalyticsSummary(BaseModel):
    total_minutes: float
    track_count: int
    skip_rate: float
    top_hour: Optional[int]
    top_weekday: Optional[int]
    simulation_mode: bool = False


class HeatmapData(BaseModel):
    hour: int
    weekday: int
    count: int


class TransitionData(BaseModel):
    source: str
    target: str
    weight: int


class EvolutionData(BaseModel):
    year: int
    minutes_played: float
    track_count: int
    top_artist: str


class DiscoveryData(BaseModel):
    month: str
    new_artists: int


class SongGraphNode(BaseModel):
    id: str
    track_name: str
    artist: str
    played_at: str
    session_id: int
    energy: float
    valence: float
    danceability: float
    tempo_norm: float


class SongGraphEdge(BaseModel):
    source: str
    target: str
    type: str
    score: float
    reasons: List[str]


class SongGraphSession(BaseModel):
    session_id: int
    start_time: datetime
    end_time: datetime
    track_count: int


class SongGraphResponse(BaseModel):
    nodes: List[SongGraphNode]
    edges: List[SongGraphEdge]
    sessions: List[SongGraphSession]
