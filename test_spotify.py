import os
import spotipy
from spotipy.oauth2 import SpotifyOAuth
from dotenv import load_dotenv

load_dotenv(override=True)

# Read token from .cache
import json
with open(".cache", "r") as f:
    token_info = json.load(f)

sp = spotipy.Spotify(auth=token_info['access_token'])

try:
    print("Fetching genre seeds...")
    seeds = sp.recommendation_genre_seeds()
    print(f"Success! Found {len(seeds.get('genres', []))} genres.")
    print(seeds.get('genres', [])[:5])
except Exception as e:
    print(f"Error fetching seeds: {e}")

try:
    print("\nFetching Artist 'The Beatles'...")
    artist = sp.artist('06HLR63u26ayzY0S39pwlp')
    print(f"Success! Name: {artist['name']}")
except Exception as e:
    print(f"Error fetching artist: {e}")

try:
    print("\nFetching Playlist 'Today's Top Hits'...")
    playlist = sp.playlist('37i9dQZF1DXcBWIGoPBH7p')
    print(f"Success! Name: {playlist['name']}")
except Exception as e:
    print(f"Error fetching playlist: {e}")
