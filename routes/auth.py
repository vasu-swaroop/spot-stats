from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import HTMLResponse
from services.spotify import spotify_service

router = APIRouter()


@router.get("/callback")
async def callback(code: str = Query(..., description="OAuth code from Spotify")):
    """Handle OAuth callback from Spotify with proper error handling."""
    try:
        auth_manager = spotify_service.get_auth_manager()
        token_info = auth_manager.get_access_token(code)

        if not token_info or "access_token" not in token_info:
            raise HTTPException(
                status_code=400, detail="Failed to obtain access token from Spotify"
            )

        return HTMLResponse(
            content=f"""
            <script>
                window.location.href = "/?token={token_info["access_token"]}";
            </script>
        """
        )
    except Exception as e:
        import logging

        logging.exception(f"OAuth callback error: {e}")
        raise HTTPException(status_code=500, detail=f"Authentication failed: {str(e)}")
