# Adaptive Music Recommendation Engine (Session-Based, LLM-Controlled)

## Overview

We are building an online, session-based music recommendation system that dynamically adapts to user preferences in real time.

The system:
- Starts from seed inputs (tracks, artists, genres, or text prompt)
- Maintains a running taste profile
- Expands candidates via a graph of recommendations
- Uses controls ("knobs") [llms can also suggest changes in it, but the goal is to come up with a logic for this]
- Continuously updates based on user feedback

## Goal

Build an interactive system where users steer music dynamically using language + feedback.

## Key Insight

This system is equivalent to reinforcement learning without explicit training:
- State = session vector
- Action = next track
- Reward = user feedback

---
## Further Reading

- [Core Concepts](core_concepts.md)
- [Pipeline Flow & Data Structures](pipeline_and_data.md)
- [Implementation Details & MVP](implementation.md)
