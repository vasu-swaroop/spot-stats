# Song Flow Graph Design

## Problem

The current "Neural Vibe Pulse (Synaptic Flow)" visualization feels abstract and machine-centric. It emphasizes node taxonomy and neural jargon over what the user actually cares about: songs and feelings over time.

## Goals

- Make the visualization song-centered and human-readable.
- Preserve emotional trend context across time.
- Keep rich hover tooltip interactions.
- Support a multi-node graphical interface where nodes are songs and edges are meaningful.

## Non-Goals

- Building a full force-directed physics simulator with unlimited edges.
- Replacing every analytics card on the dashboard.
- Adding server-side ML beyond current vibe metrics.

## Chosen Direction

Replace the current pulse mesh card with **Song Flow Graph (Feelings Over Time)**.

- Primary interaction model: network graph of songs.
- Default timeline unit: **session blocks**.
- Tooltip model: song-centric and edge-reason-centric.
- Time remains visible through clustering and directional flow.

## Information Architecture

Within the existing `vibe-pulse-card` area:

1. Control row
   - Scope: `This Session`, `Today`, `Last 7 Days`, `All Loaded`
   - Connection mode: `Balanced`, `Time-First`, `Feeling-First`
   - Optional search/highlight input
2. Graph canvas
   - Nodes = songs
   - Edges = intentional relationships
3. Pinned detail panel
   - Appears on node click
   - Shows song details and neighborhood context

## Data Model

Node fields:

- `id`
- `track_name`
- `artist`
- `played_at`
- `session_id`
- `energy`
- `valence`
- `danceability`
- `tempo_norm`

Edge fields:

- `source`
- `target`
- `type` (`sequence`, `feeling_similarity`, `artist_bridge`, `session_bridge`)
- `score` (0-1)
- `reasons` (human-readable explanation fragments)

## Connection Logic

Weighted edge score:

- 45% sequence proximity (same-session adjacency)
- 35% feeling similarity
- 15% artist/genre bridge
- 5% tempo closeness

Pruning rules:

- Keep chronological chain edges always.
- Cap max edges per node (target 4-6).
- Drop edges below score threshold.

## UX and Language

- Rename card label to **Song Flow Graph (Feelings Over Time)**.
- Remove neural taxonomy legend/decoder copy from this card.
- Keep tooltips, but in plain language:
  - Node tooltip: song, artist, session time, feeling contribution.
  - Edge tooltip: why connected and strength.

## Interaction Design

- Hover node: transient tooltip.
- Click node: pin details and highlight 1-hop neighborhood.
- Hover edge: show connection reason tooltip.
- Scope and mode controls recompute/render graph deterministically.

## Mobile Behavior

- Wrap control row onto multiple lines.
- Reduce graph height while maintaining pan/drag.
- Tap node opens pinned details as bottom-sheet style panel.

## Fallback States

- Low data: render minimal chronological chain.
- No data: show actionable text prompt.

## Files Expected to Change

- `static/index.html`
- `static/css/style.css`
- `static/js/app.js`
- `routes/analytics_routes.py`
- `models/analytics_models.py`
- `logic/analytics.py`

## Risks

- Overly dense edge graph if pruning is weak.
- Canvas interaction complexity on small screens.
- Performance with large windows if unbounded node count.

## Mitigations

- Hard edge caps and score thresholding.
- Node limits per scope.
- Stable layout strategy and incremental rendering.
