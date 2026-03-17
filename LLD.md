# Low-Level Design: Spotify Emotional Correlation Visualizer

## Subsystems & Components

### 1. Auth Module (`/src/lib/auth.ts`)
- **Functions**:
  - `getSpotifyAuthURL()`: Generates the login link.
  - `handleCallback()`: Exchanges code for Access & Refresh tokens.
  - `refreshToken()`: Ensures session continuity.

### 2. Data Fetcher (`/backend/services/spotify.py`)
- **Library**: Spotipy
- **Service Methods**:
  - `get_recent_tracks()`: Async fetch from Spotify.
  - `enrich_track_features(ids)`: Batch append acoustic features.

### 3. Vibe Intelligence Processor (`/backend/logic/vibe.py`)
- **Library**: Scikit-learn, Pandas
- **Logic**:
  - `calculate_archetype(data)`: Clusters listening history into 12 archetypes.
  - `predict_vibe_shift(history)`: Detects emotional pivots in listening data.


### 4. Specialized Visualization Components

#### **The Emotional Terrain (`/src/components/viz/Terrain.tsx`)**
- **Type**: Interactive Canvas/SVG.
- **Data Points**: `X: Time`, `Y: Energy`, `Color: Valence`.
- **Interaction**: Scrubbing through time reveals specific song "Emotional Anchors".

#### **The Vibe Radar (`/src/components/viz/VibeRadar.tsx`)**
- **Type**: Polar Area Chart.
- **Dimensions**: Danceability, Acousticness, Instrumentalness, Liveness, Valence, Speechiness.

#### **Premium Styling (`/src/styles/globals.css`)**
- **Theme**: Dark Mode only.
- **Glassmorphism**: `backdrop-filter: blur(10px); background: rgba(255, 255, 255, 0.05);`.
- **Animations**: Subtle fade-in for charts and hover scales for track cards.

## API Endpoints (Next.js Routes)
- `GET /api/me`: Returns current user stats.
- `GET /api/stats/correlation`: Returns processed data for the scatter plot.

## Error Handling
- **429 (Rate Limit)**: Implement backoff strategy in fetcher.
- **401 (Expired Token)**: Automatic trigger of `refreshToken()`.

## Validation Strategy
- User manually selects "Current Mood" via emoji picker.
- System compares "Selected Mood" with "Detected Mood" (from song stats).
- Accuracy score displayed to validate the thesis.
