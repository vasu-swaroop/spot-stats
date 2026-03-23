"""Main routes - root endpoint, OAuth login/callback."""

from fastapi import Request, HTTPException
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from typing import Optional

from services.spotify import SpotifyService


router = None  # Will be set during app initialization


def get_router():
    """Initialize and return the router."""
    global router
    if router is None:
        from fastapi import APIRouter
        router_instance = APIRouter()

        spotify_service = SpotifyService()

        @router_instance.get("/", response_class=HTMLResponse)
        async def root():
            with open("static/index.html", "r") as f:
                return f.read()

        @router_instance.get("/radio.html", response_class=HTMLResponse)
        async def radio_page():
            with open("static/radio.html", "r") as f:
                return f.read()

        @router_instance.get("/api/v1/login")
        async def login(request: Request, redirect: bool = False):
            auth_manager = spotify_service.get_auth_manager()
            auth_url = auth_manager.get_authorize_url()
            if redirect:
                return RedirectResponse(auth_url)
            return JSONResponse({"auth_url": auth_url})

        @router_instance.get("/callback")
        async def callback(code: Optional[str] = None, error: Optional[str] = None):
            if error:
                return HTMLResponse(content=f"<h1>Error: {error}</h1>")
            if not code:
                raise HTTPException(status_code=400, detail="Missing authorization code.")
            auth_manager = spotify_service.get_auth_manager()
            token_info = auth_manager.get_access_token(code)
            # Temporary debug to help user find their ID
            import spotipy
            sp = spotipy.Spotify(auth=token_info['access_token'])
            user_profile = sp.current_user()
            print(f"\n\n🚀 YOUR SPOTIFY USER ID IS: {user_profile.get('id')}\n\n")
            
            return RedirectResponse(url=f"/?token={token_info['access_token']}")

        @router_instance.get("/api/v1/me")
        async def get_me(token: str):
            profile = spotify_service.get_user_profile(token)
            if not profile:
                raise HTTPException(status_code=401, detail="Invalid token or profile not found")
            
            # Extract display name and photo
            display_name = profile.get("display_name", "Spotify User")
            images = profile.get("images", [])
            image_url = images[0].get("url") if images else "https://www.gravatar.com/avatar/00000000000000000000000000000000?d=mp&f=y"
            
            return JSONResponse({
                "display_name": display_name,
                "image_url": image_url,
                "id": profile.get("id")
            })

        router = router_instance
    return router
