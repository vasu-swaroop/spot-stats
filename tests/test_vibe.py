from logic.vibe import VibeEngine

def test_vibe_engine_quadrants():
    engine = VibeEngine()
    
    # High Energy, High Valence -> Neon Sprinter
    neon_features = [{"energy": 0.8, "valence": 0.8}]
    result = engine.process_vibe(neon_features)
    assert result["archetype"] == "The Neon Sprinter"
    
    # Low Energy, Low Valence -> Midnight Thinker
    thinker_features = [{"energy": 0.2, "valence": 0.2}]
    result = engine.process_vibe(thinker_features)
    assert result["archetype"] == "The Midnight Thinker"
    
    # Low Energy, High Valence -> Calm Ocean
    calm_features = [{"energy": 0.2, "valence": 0.8}]
    result = engine.process_vibe(calm_features)
    assert result["archetype"] == "The Calm Ocean"
    
    # High Energy, Low Valence -> Storm Rider
    storm_features = [{"energy": 0.8, "valence": 0.2}]
    result = engine.process_vibe(storm_features)
    assert result["archetype"] == "The Storm Rider"

def test_vibe_engine_empty():
    engine = VibeEngine()
    result = engine.process_vibe([])
    assert result["archetype"] == "Unknown"

if __name__ == "__main__":
    test_vibe_engine_quadrants()
    test_vibe_engine_empty()
    print("VibeEngine tests passed!")
