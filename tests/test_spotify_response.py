import requests
import os
from dotenv import load_dotenv

load_dotenv()

client_id = os.getenv("SPOTIPY_CLIENT_ID")
redirect_uri = os.getenv("SPOTIPY_REDIRECT_URI")
scope = "user-read-recently-played user-top-read user-read-playback-state"

url = (
    "https://accounts.spotify.com/authorize?"
    f"client_id={client_id}&"
    "response_type=code&"
    f"redirect_uri={redirect_uri}&"
    f"scope={scope.replace(' ', '+')}"
)

print(f"Testing URL: {url}")

response = requests.get(url)
print(f"Status Code: {response.status_code}")

if "Invalid redirect URI" in response.text:
    print("❌ Spotify returned 'Invalid redirect URI' in the body.")
else:
    print("✅ Spotify did NOT return 'Invalid redirect URI' in the body.")
    # Check for other errors
    if "error" in response.text.lower():
        print("⚠️ Found some other potential error in the text:")
        print(response.text[:500])
    else:
        print("🚀 Look like the request might be valid from Spotify's perspective (at least it didn't show the error page immediately).")

# Save a snippet of the response for manual inspection
with open("static/spotify_response.html", "w") as f:
    f.write(response.text)
print("Saved full response to static/spotify_response.html")
