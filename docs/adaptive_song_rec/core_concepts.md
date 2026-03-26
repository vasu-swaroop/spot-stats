# Core Concepts

### 1. Session State

Maintain a persistent session object:

```python
session = {
    "played_tracks": [],
    "liked_tracks": [],
    "skipped_tracks": [],
    "feature_history": [],
    "running_mean": {},
    "running_var": {},
    "target_vector": {},
}
```

---

### 2. Audio Feature Space (Knobs)

Each track has features:
- danceability
- energy
- valence
- tempo
- acousticness
- instrumentalness
- speechiness
- duration_ms
- popularity
- time_signature

Normalize all features to [0,1] except tempo and time signature.

---

### 3. LLM → Feature Delta Translator (Initially optional). Later we will use RL for this

User input (example):
"chill but slightly upbeat late night coding"

LLM outputs:

```json
{
  "energy": +0.1,
  "valence": -0.2,
  "tempo": -5,
  "instrumentalness": +0.3
}
```

Update:
`target_vector = running_mean + delta`

---

### 4. Candidate Generation (Graph / DAG)

For each seed:
Track A → 20 recommendations
Track B → 20 recommendations
Track C → 20 recommendations

Graph:
- Nodes = tracks
- Edges = recommendation links

---

### 5. Ranking Function. (The weights will be learnt using RL later, initially all are equally weighted)

```python
score = (
    w1 * centrality(track)
  - w2 * distance(track_features, target_vector)
  + w3 * novelty(track)
  + w4 * recency_penalty
)
```

Components:
- centrality: Personalized PageRank preferred
- distance: Euclidean or cosine
- novelty: penalize repeats
- recency_penalty: avoid recent tracks

---

### 6. Feedback Loop

Actions:
- Like → pull target toward track (add it to the seed set as well)
- Dislike → push away
- Skip → weak negative (Can be a future problem, as to a weighted turning down of knobs)
- Replay → strong positive

Update:

```python
# like
target_vector += alpha * (track_features - target_vector)

# dislike
target_vector -= beta * (track_features - target_vector)
```

---

### 7. Running Mean vs Target Vector

- Running Mean = what has been played
- Target Vector = where we want to go

Keep both separate.

---

### 8. Exploration vs Exploitation

```python
if random() < epsilon:
    pick exploratory track
else:
    pick best-scoring track
```

---

### 9. Initial Seed via LLM

Input:
"start a smooth jazz evening session"

LLM outputs:
- seed genres
- seed artists
- initial feature vector
