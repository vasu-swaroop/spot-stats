import os
import spotipy
from spotipy.oauth2 import SpotifyOAuth
from dotenv import load_dotenv

load_dotenv(override=True)

client_id = os.getenv("SPOTIPY_CLIENT_ID")
client_secret = os.getenv("SPOTIPY_CLIENT_SECRET")
redirect_uri = os.getenv("SPOTIPY_REDIRECT_URI")
scope = (
    "user-read-recently-played user-top-read user-read-playback-state "
    "user-library-read user-modify-playback-state "
    "playlist-modify-private playlist-modify-public playlist-read-private"
)

auth_manager = SpotifyOAuth(
    client_id=client_id,
    client_secret=client_secret,
    redirect_uri=redirect_uri,
    scope=scope,
    open_browser=False
)

token_info = auth_manager.get_cached_token()

if token_info:
    if auth_manager.is_token_expired(token_info):
        print("Token is expired. Attempting refresh...")
        token_info = auth_manager.refresh_access_token(token_info['refresh_token'])
        print("\n--- NEW TOKEN INFO ---")
        print(f"Access Token: {token_info['access_token']}")
        print(f"Expires In: {token_info['expires_in']}")
        print("----------------------\n")
    else:
        print("Token is still valid.")
        print(f"Access Token: {token_info['access_token']}")
else:
    print("No cached token found. You need to run the login flow first.")
