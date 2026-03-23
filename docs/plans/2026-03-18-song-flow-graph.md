# Song Flow Graph Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Replace the current neural mesh card with a song-centered network graph that explains feelings over time with session-aware connections and plain-language tooltips.

**Architecture:** Add a backend endpoint that converts listening history into graph-ready nodes and weighted edges, then replace the existing frontend canvas renderer with a deterministic song graph renderer plus controls, tooltips, and pin panel. Keep the implementation constrained by edge caps and node limits to prevent visual and runtime noise.

**Tech Stack:** FastAPI, Pydantic, Python analytics engine, vanilla JS canvas rendering, existing CSS/HTML dashboard.

---

### Task 1: Add graph response models

**Files:**
- Modify: `models/analytics_models.py`
- Test: `tests/test_song_flow_graph.py`

**Step 1: Write the failing test**

```python
from models.analytics_models import SongGraphResponse


def test_song_graph_response_model_shape():
    payload = SongGraphResponse(nodes=[], edges=[], sessions=[])
    assert payload.nodes == []
    assert payload.edges == []
    assert payload.sessions == []
```

**Step 2: Run test to verify it fails**

Run: `pytest tests/test_song_flow_graph.py::test_song_graph_response_model_shape -v`
Expected: FAIL with import/model-not-found error.

**Step 3: Write minimal implementation**

```python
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
    start_time: str
    end_time: str
    track_count: int


class SongGraphResponse(BaseModel):
    nodes: List[SongGraphNode]
    edges: List[SongGraphEdge]
    sessions: List[SongGraphSession]
```

**Step 4: Run test to verify it passes**

Run: `pytest tests/test_song_flow_graph.py::test_song_graph_response_model_shape -v`
Expected: PASS.

**Step 5: Commit**

```bash
git add models/analytics_models.py tests/test_song_flow_graph.py
git commit -m "feat: add typed song flow graph response models"
```

### Task 2: Build backend graph generation logic

**Files:**
- Modify: `logic/analytics.py`
- Test: `tests/test_song_flow_graph.py`

**Step 1: Write the failing test**

```python
from logic.analytics import AnalyticsEngine


def test_build_song_graph_preserves_sequence_edges(sample_processed_tracks):
    engine = AnalyticsEngine()
    graph = engine.build_song_graph(sample_processed_tracks, scope="all", mode="balanced")
    edge_types = {e["type"] for e in graph["edges"]}
    assert "sequence" in edge_types
```
```

**Step 2: Run test to verify it fails**

Run: `pytest tests/test_song_flow_graph.py::test_build_song_graph_preserves_sequence_edges -v`
Expected: FAIL with missing `build_song_graph`.

**Step 3: Write minimal implementation**

```python
def build_song_graph(self, processed_tracks, scope="all", mode="balanced"):
    # 1) filter to scope
    # 2) sessionize
    # 3) build nodes
    # 4) build weighted candidate edges
    # 5) prune edges per node + threshold
    # 6) return nodes/edges/sessions
    return {"nodes": nodes, "edges": edges, "sessions": sessions}
```

Implement helper methods in the same file:

- `_scope_tracks(...)`
- `_tempo_norm(...)`
- `_edge_score(...)`
- `_prune_edges(...)`

**Step 4: Run tests to verify they pass**

Run: `pytest tests/test_song_flow_graph.py -v`
Expected: PASS for new graph tests.

**Step 5: Commit**

```bash
git add logic/analytics.py tests/test_song_flow_graph.py
git commit -m "feat: generate session-aware song flow graph edges"
```

### Task 3: Expose graph endpoint

**Files:**
- Modify: `routes/analytics_routes.py`
- Modify: `models/analytics_models.py`
- Test: `tests/test_song_flow_graph.py`

**Step 1: Write the failing test**

```python
def test_song_flow_endpoint_returns_graph_shape(client):
    resp = client.get("/api/v1/analytics/song-flow?token=local&scope=all&mode=balanced")
    assert resp.status_code == 200
    body = resp.json()
    assert "nodes" in body and "edges" in body and "sessions" in body
```
```

**Step 2: Run test to verify it fails**

Run: `pytest tests/test_song_flow_graph.py::test_song_flow_endpoint_returns_graph_shape -v`
Expected: FAIL with 404.

**Step 3: Write minimal implementation**

```python
@router_instance.get("/api/v1/analytics/song-flow", response_model=SongGraphResponse)
async def get_analytics_song_flow(token: str, scope: str = "all", mode: str = "balanced"):
    historical = spotify_service.load_historical_data()
    processed = analytics_engine.preprocess_listening_data(historical)
    graph = analytics_engine.build_song_graph(processed, scope=scope, mode=mode)
    return graph
```

**Step 4: Run tests to verify it passes**

Run: `pytest tests/test_song_flow_graph.py::test_song_flow_endpoint_returns_graph_shape -v`
Expected: PASS.

**Step 5: Commit**

```bash
git add routes/analytics_routes.py models/analytics_models.py tests/test_song_flow_graph.py
git commit -m "feat: add analytics song flow graph endpoint"
```

### Task 4: Replace pulse card markup and controls

**Files:**
- Modify: `static/index.html`

**Step 1: Write the failing test**

Create a lightweight DOM assertion test if frontend test harness exists; otherwise use manual acceptance checklist:

```text
- Card title is "Song Flow Graph (Feelings Over Time)"
- Scope and mode controls render
- Canvas id is song-flow-canvas
- Legacy legend/decoder content removed from this card
```

**Step 2: Run check to verify it fails**

Run: `python -m pytest tests/test_spotify_response.py -v` (placeholder smoke) and manual inspect current HTML.
Expected: Manual check fails before markup changes.

**Step 3: Write minimal implementation**

Replace `#vibe-pulse-card` internals with:

```html
<span class="label">Song Flow Graph (Feelings Over Time)</span>
<div class="song-flow-controls">...</div>
<div class="song-flow-canvas-container"><canvas id="song-flow-canvas"></canvas></div>
<div id="song-flow-pinned" class="song-flow-pinned hidden"></div>
```

**Step 4: Run check to verify it passes**

Run: manual browser check on dashboard.
Expected: New controls and canvas visible; old mesh legend absent.

**Step 5: Commit**

```bash
git add static/index.html
git commit -m "feat: replace vibe pulse card with song flow graph shell"
```

### Task 5: Implement frontend graph fetch/render/tooltip behavior

**Files:**
- Modify: `static/js/app.js`
- Modify: `static/css/style.css`

**Step 1: Write the failing test**

Use manual behavior checklist (no current JS unit harness):

```text
- Graph fetch called after dashboard load
- Nodes render and are hoverable
- Node tooltip shows song/artist/session/feeling contribution
- Edge tooltip shows reason and score
- Click node pins detail panel
```

**Step 2: Run check to verify it fails**

Run dashboard manually; confirm none of the above exist yet.

**Step 3: Write minimal implementation**

In `static/js/app.js`:

- Add `fetchAnalyticsSongFlow(token, scope, mode)`.
- Add `renderSongFlowGraph(graphData)` canvas renderer.
- Add hit-testing for nodes/edges and tooltip wiring.
- Add pinned-panel state and control listeners.
- Disable/remove `renderUltraTerrain()` path from `updateUI`.

In `static/css/style.css`:

- Add `.song-flow-controls`, `.song-flow-canvas-container`, `.song-flow-tooltip`, `.song-flow-pinned` styles.
- Add responsive rules for mobile control wrapping and pinned panel.

**Step 4: Run checks to verify it passes**

Run: manual browser validation for all checklist items on desktop + mobile viewport.

**Step 5: Commit**

```bash
git add static/js/app.js static/css/style.css
git commit -m "feat: render interactive song flow graph with tooltips and pin panel"
```

### Task 6: Add backend verification tests and run full checks

**Files:**
- Modify: `tests/test_song_flow_graph.py`

**Step 1: Write the failing tests**

```python
def test_edge_pruning_caps_edges_per_node(sample_processed_tracks):
    engine = AnalyticsEngine()
    graph = engine.build_song_graph(sample_processed_tracks, scope="all", mode="balanced")
    # assert max-degree <= configured cap


def test_mode_weights_change_edge_order(sample_processed_tracks):
    engine = AnalyticsEngine()
    a = engine.build_song_graph(sample_processed_tracks, scope="all", mode="time-first")
    b = engine.build_song_graph(sample_processed_tracks, scope="all", mode="feeling-first")
    assert a["edges"] != b["edges"]
```

**Step 2: Run tests to verify they fail**

Run: `pytest tests/test_song_flow_graph.py -v`
Expected: FAIL until pruning/mode behavior is implemented.

**Step 3: Write minimal implementation fixes**

Adjust `logic/analytics.py` weighting/pruning and deterministic sort behavior.

**Step 4: Run all relevant tests**

Run:

- `pytest tests/test_song_flow_graph.py -v`
- `pytest tests/test_vibe.py tests/test_cache.py tests/test_spotify_response.py -v`

Expected: PASS.

**Step 5: Commit**

```bash
git add tests/test_song_flow_graph.py logic/analytics.py
git commit -m "test: verify song flow graph weighting and pruning behavior"
```

### Task 7: Final UX polish and terminology cleanup

**Files:**
- Modify: `static/index.html`
- Modify: `static/js/app.js`
- Modify: `static/css/style.css`

**Step 1: Write failing acceptance criteria**

```text
- No "neural" jargon in the new graph card title, tooltips, or helper text
- Edge reasons are plain-language and concise
- Empty/low-data states are actionable
```

**Step 2: Run check to verify failures**

Manual text audit before cleanup.

**Step 3: Write minimal implementation**

- Replace remaining jargon strings in the new graph card path.
- Ensure empty states and low-data fallback messages are clear.

**Step 4: Run verification**

- Manual visual QA (desktop + mobile)
- Optional smoke run: `python main.py` and open dashboard

Expected: language and behavior align with design goals.

**Step 5: Commit**

```bash
git add static/index.html static/js/app.js static/css/style.css
git commit -m "chore: polish song graph UX copy and fallback states"
```
