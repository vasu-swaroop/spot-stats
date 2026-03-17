import os
from dotenv import load_dotenv
from services.spotify import SpotifyService

load_dotenv()

def debug_auth():
    print("--- Spotify Auth Debugger ---")
    client_id = os.getenv("SPOTIPY_CLIENT_ID")
    client_secret = os.getenv("SPOTIPY_CLIENT_SECRET")
    redirect_uri = os.getenv("SPOTIPY_REDIRECT_URI")
    
    print(f"1. Client ID: {client_id}")
    print(f"2. Client Secret: {client_secret[:4]}...{client_secret[-4:]}")
    print(f"3. Redirect URI: {redirect_uri}")
    
    service = SpotifyService()
    auth_manager = service.get_auth_manager()
    auth_url = auth_manager.get_authorize_url()
    
    print("\n--- Generated Auth URL ---")
    print(auth_url)
    print("\n--- Analysis ---")
    import urllib.parse
    actual_redirect = urllib.parse.unquote(auth_url.split("redirect_uri=")[1].split("&")[0])
    print(f"Code is sending: {actual_redirect}")
    print(f"Env file has:    {redirect_uri}")
    
    if actual_redirect == redirect_uri:
        print("✅ SUCCESS: The strings match exactly.")
    else:
        print("❌ ERROR: They do not match!")
        print(f"\nACTION: Copy the Redirect URI above and ENSURE it is in your Spotify Dashboard at:")
        print("https://developer.spotify.com/dashboard/applications")

if __name__ == "__main__":
    debug_auth()
