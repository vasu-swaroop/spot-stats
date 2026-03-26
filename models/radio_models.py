"""Pydantic models for the interactive radio system."""

from pydantic import BaseModel
from typing import Optional, List
from enum import Enum


class FeedbackType(str, Enum):
    more_like_track = "more_like_track"
    more_like_artist = "more_like_artist"
    less_like_this = "less_like_this"
    vibe_energetic = "vibe_energetic"
    vibe_chill = "vibe_chill"
    vibe_happy = "vibe_happy"
    vibe_sad = "vibe_sad"


class StartRadioRequest(BaseModel):
    seed_track_id: Optional[str] = None
    seed_artist_id: Optional[str] = None
    seed_genre: Optional[str] = None


class FeedbackRequest(BaseModel):
    session_id: str
    track_id: str
    artist_id: str
    track_name: Optional[str] = ""
    artist_name: Optional[str] = ""
    feedback: FeedbackType
    auto_override: Optional[bool] = False


class RadioTrack(BaseModel):
    id: str
    name: str
    artist: str
    artist_id: Optional[str] = None
    album: str
    image_url: Optional[str] = None
    preview_url: Optional[str] = None
    duration_ms: int = 0
    spotify_url: Optional[str] = None


class TargetFeatures(BaseModel):
    energy: Optional[float] = None
    valence: Optional[float] = None
    tempo: Optional[float] = None
    danceability: Optional[float] = None


class RadioStateSummary(BaseModel):
    seed_tracks: List[str]
    seed_artists: List[str]
    liked_tracks: List[str]
    disliked_tracks: List[str]
    target_features: TargetFeatures
    feedback_count: int


class RadioSessionResponse(BaseModel):
    session_id: str
    queue: List[RadioTrack]
    state: RadioStateSummary
    fallback_mode: bool = False
    spotify_queue_size: Optional[int] = None
    new_token: Optional[str] = None


class RadioQueueResponse(BaseModel):
    session_id: str
    queue: List[RadioTrack]
    queue_size: int
    fallback_mode: bool = False
    spotify_queue_size: Optional[int] = None
    new_token: Optional[str] = None


class QueueRequest(BaseModel):
    track_id: str
    preempt: bool = False
