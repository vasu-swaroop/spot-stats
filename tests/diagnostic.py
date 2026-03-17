import os
import spotipy
import asyncio
from spotipy.oauth2 import SpotifyOAuth
from dotenv import load_dotenv
from services.spotify import SpotifyService

load_dotenv()

async def diagnostic():
    client_id = os.getenv("SPOTIPY_CLIENT_ID")
    client_secret = os.getenv("SPOTIPY_CLIENT_SECRET")
    redirect_uri = os.getenv("SPOTIPY_REDIRECT_URI")
    
    scope = "user-read-recently-played user-top-read"
    sp_oauth = SpotifyOAuth(
        client_id=client_id,
        client_secret=client_secret,
        redirect_uri=redirect_uri,
        scope=scope
    )
    
    token_info = sp_oauth.get_cached_token()
    if not token_info:
        print("No cached token found. Cannot run diagnostic.")
        return

    sp = spotipy.Spotify(auth=token_info['access_token'])
    service = SpotifyService()
    
    print("Testing 'recently-played'...")
    try:
        recent = await service.fetch_recent_tracks(sp, limit=1)
        print("✅ recently-played: SUCCESS")
        track_id = recent[0]['track']['id']
    except Exception as e:
        print(f"❌ recently-played: FAILED ({e})")
        return

    print(f"Testing 'audio-features' (with mock fallback) for track {track_id}...")
    try:
        features = await service.fetch_audio_features(sp, [track_id])
        if features and features[0] and 'energy' in features[0]:
            print("✅ audio-features: SUCCESS (Mock or Real)")
        else:
            print("❌ audio-features: FAILED (Empty result)")
    except Exception as e:
        print(f"❌ audio-features: FAILED ({e})")

    print(f"Testing 'audio-analysis' for track {track_id}...")
    try:
        # We haven't mocked audio-analysis yet, so this will likely still fail 403
        sp.audio_analysis(track_id)
        print("✅ audio-analysis: SUCCESS")
    except Exception as e:
        print(f"❌ audio-analysis: FAILED ({e})")

    print("Testing 'me'...")
    try:
        me = sp.current_user()
        print(f"✅ me: SUCCESS (User: {me['display_name']})")
    except Exception as e:
        print(f"❌ me: FAILED ({e})")

if __name__ == "__main__":
    asyncio.run(diagnostic())
