@app.get("/callback")
async def callback(code: str):
    auth_manager = spotify_service.get_auth_manager()
    token_info = auth_manager.get_access_token(code)
    # Redirect back to frontend with the token
    return HTMLResponse(content=f"""
        <script>
            window.location.href = "/?token={token_info['access_token']}";
        </script>
    """)
