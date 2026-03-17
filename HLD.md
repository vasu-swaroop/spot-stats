# High-Level Design: The Ultimate Spotify Analyzer

## Overview
The "Ultimate Spotify Analyzer" is a premium, personalized visualization platform. It moves beyond simple stats to provide a deep, psychological profile of the user's relationship with music, correlating acoustic features with emotional states to create a "Listening Identity."

## Architecture
The system follows a typical Client-Server architecture using Next.js.

```mermaid
graph TD
    User([User]) --> Frontend[Next.js Frontend]
    Frontend --> Backend[FastAPI Backend - UV Managed]
    Backend --> SpotifyAPI[Spotify Web API]
    Backend --> ML[Scikit-learn / ML Logic]
    Frontend --> Auth[Spotify OAuth]
    Backend --> DB[(Local SQLite/Cache)]
    
    subgraph Statistics
        TrackData[Track Features]
        AudioAnalysis[Audio Analysis]
        ListeningHistory[Recent Tracks]
    end
    
    SpotifyAPI --> TrackData
    SpotifyAPI --> AudioAnalysis
    SpotifyAPI --> ListeningHistory
```

## Core Components
1. **Authentication Layer**: Handles Spotify OAuth 2.0 flow with expanded scopes for recent tracks and top items.
2. **Data Orchestrator**: Aggregates data from `recently-played`, `audio-features`, and `audio-analysis`.
3. **Advanced Visualization Engine**: Custom interactive charts built with SVGs to map audio features against time and user-input mood.
4. **Personalized Vibe Engine**: Algorithm to map listening patterns to psychological profiles.

## Advanced Analyzer Features
1. **The Vibe Engine**: A custom algorithm that processes audio features (Valence, Energy, Acousticness, etc.) to generate personalized "Vibe Archetypes" (e.g., "The Midnight Thinker", "The Neon Sprinter").
2. **Emotional Terrain Mapping**: Visualizes a week's worth of listening as a 3D terrain map where peaks represent Energy and color gradients represent Valence.
3. **Correlation Heatmaps**: Real-time cross-referencing between track features and user-logged emotional states to detect "Emotional Anchors".
4. **Contextual Intelligence**: Analyzes time-of-day listening patterns to predict the user's emotional needs.

## Data Schema
| Attribute | Description | Relevance to Emotion |
|-----------|-------------|----------------------|
| **Valence** | Musical positiveness conveyed by a track. | Primary metric for "Happiness" |
| **Energy** | Perceived intensity and activity level. | Correlates with arousal |
| **Tempo** | Beats per minute. | Influences mood intensity |
| **Danceability** | How suitable a track is for dancing. | Correlates with upliftment |
| **Mood (User)** | Self-reported emotional state. | Ground truth for correlation |

## Technology Stack
- **Backend**: Python (FastAPI) [Managed by UV]
- **Frontend**: Next.js (App Router)
- **Styling**: Vanilla CSS (Premium Glassmorphism Design)
- **Data Science**: Pandas, Scikit-learn, Numpy
- **Icons**: Lucide React
- **Hosting**: Vercel (recommended)

## Security
- Tokens are stored securely in HTTP-only cookies (if using NextAuth) or managed via client-side Auth sessions.
- Minimal data persistence to respect user privacy during the validation phase.
