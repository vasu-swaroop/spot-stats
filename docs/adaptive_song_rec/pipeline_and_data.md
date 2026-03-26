# Pipeline Flow & Data Structures

## Pipeline Flow

1. Initialization
2. Candidate Expansion
3. Feature Extraction
4. Ranking
5. Playback
6. Feedback Update
7. Repeat

---

## Data Structures

Track:
```python
track = {
    "id": str,
    "features": {...},
    "score": float
}
```

Graph:
```python
graph = {
    "nodes": set(),
    "edges": {}
}
```
