"""Main routes - root endpoint, OAuth login/callback."""

from fastapi import Request, HTTPException, Response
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
            return RedirectResponse(url=f"/?token={token_info['access_token']}")

        router = router_instance
    return router
