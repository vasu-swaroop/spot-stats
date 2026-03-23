# Visualization Logic Overview

This document outlines the visualization logic implemented across the application's frontend files (`static/js/`), breaking down how data is transformed into user interfaces and visual graphics.

## Core Application 

### `app.js`
Acts as the central orchestrator for frontend visualizations and state management. 
- **HTML5 Canvas Visualizations**: 
    - **Vibe Radar (`renderVibeRadar`)**: Renders a custom radial/radar chart on a canvas translating audio features (energy, tempo, danceability) into a geographic polygon.
    - **Listening Clock (`renderListeningClock`)**: Draws a circular polar chart mapping the hours of the day to visualize peak listening times based on chronobiology data.
- **Song Flow Graph (`fetchAndRenderSongFlowGraph`)**: A complex graph visualization showing "Feelings Over Time". It dynamically renders DOM nodes for individual songs and calculates connecting edges to form a flow timeline based on sessions, mood continuity, and artist bridges. Handles deep interactivity including hover tooltips, click events, and pan/zoom transforms.
- **DOM Manipulations**: Dynamically generates grids and lists for textual/image data like top tracks and primary genres (`renderItemList`, `renderGenres`).

## Extensible Artifact System (Plugin Architecture)

### `artifact-system.js`
Provides a modular and isolated framework for rendering AI-generated insights.
- **`ArtifactRenderer` Base Class**: Defines the standard lifecycle (init, `canRender`, async `_doRender`, error handling, and destruction).
- **`ArtifactRegistry` Singleton**: Facilitates registering, instantiating, and orchestrating these visualizations when new LLM data payloads arrive without blocking the core app flow. Also handles injecting unified CSS keyframe animations.

### `insights-card.js`
- **Class Model**: `SummaryInsightsCard`
- **Logic**: Reads raw listening statistics (genres, top artists) and transforms them into an animated summary card UI (`insights-card`). Generates badge clusters for artists and stylized lists for genres.

### `intent-artifact.js`
- **Class Model**: `SessionIntentArtifact`, `ClassificationRing`
- **Logic**: Translates machine-classified session intents (e.g., `working`, `relaxing`, `exploration`) into rich visual metaphors. It maps strings to predefined emojis and generates an active "Classification Ring" visualization representing the current user context.

### `journal-artifact.js`
- **Class Model**: `NeuralJournalArtifact`
- **Logic**: Formats raw text strings (synthesized stories or histories) into an elegant, typographically clean "journal" reading card. Features custom drop-caps styling, markdown bullet stripping, and layout pacing optimized for reading.

### `neural-artifacts.js`
- **Logic**: A backward-compatibility shim. It aliases legacy `ArtifactRenderer.renderSessionIntent()` and similar static methods to the new asynchronous class plugin objects, ensuring old views seamlessly render without breaking visual state.
