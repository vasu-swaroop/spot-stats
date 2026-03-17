import asyncio
import os
import sqlite3
from unittest.mock import MagicMock
from services.spotify import SpotifyService

async def test_caching():
    db_path = "test_spotify_cache.db"
    if os.path.exists(db_path):
        os.remove(db_path)
    
    service = SpotifyService(db_path=db_path)
    mock_sp = MagicMock()
    
    track_ids = ["track1", "track2"]
    mock_features = [
        {"id": "track1", "energy": 0.5, "valence": 0.6},
        {"id": "track2", "energy": 0.8, "valence": 0.2}
    ]
    
    # 1. First call - should call API
    mock_sp.audio_features.return_value = mock_features
    print("Running first fetch (expecting API call)...")
    features1 = await service.fetch_audio_features(mock_sp, track_ids)
    
    assert features1 == mock_features
    assert mock_sp.audio_features.called
    print("First fetch successful.")
    
    # 2. Verify database content
    with sqlite3.connect(db_path) as conn:
        rows = conn.execute("SELECT track_id, features_json FROM audio_features").fetchall()
        assert len(rows) == 2
        print(f"Verified {len(rows)} entries in database.")

    # 3. Second call - should use cache
    mock_sp.audio_features.reset_mock()
    print("Running second fetch (expecting cache hit)...")
    features2 = await service.fetch_audio_features(mock_sp, track_ids)
    
    assert features2 == mock_features
    assert not mock_sp.audio_features.called
    print("Second fetch successful (no API call).")
    
    # 4. Partial cache hit
    new_track_ids = ["track1", "track3"]
    mock_sp.audio_features.return_value = [{"id": "track3", "energy": 0.3, "valence": 0.9}]
    print("Running partial fetch (expecting 1 API call for track3)...")
    features3 = await service.fetch_audio_features(mock_sp, new_track_ids)
    
    assert len(features3) == 2
    assert features3[0]["id"] == "track1"
    assert features3[1]["id"] == "track3"
    assert mock_sp.audio_features.call_count == 1
    mock_sp.audio_features.assert_called_with(["track3"])
    print("Partial fetch successful.")

    if os.path.exists(db_path):
        os.remove(db_path)
    print("All tests passed!")

if __name__ == "__main__":
    asyncio.run(test_caching())
