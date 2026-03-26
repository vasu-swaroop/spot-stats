import os
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from dotenv import load_dotenv

# Load environment variables
load_dotenv(override=True)

# Initialize FastAPI app
app = FastAPI(title="Ultimate Spotify Analyzer API")

# Exception handler for validation errors
@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    exc_str = f'{exc}'.replace('\n', ' ').replace('   ', ' ')
    print(f"❌ VALIDATION ERROR: {exc_str}")
    return JSONResponse(
        status_code=422,
        content={"detail": exc.errors(), "body": exc_str}
    )

# Mount static files
app.mount("/static", StaticFiles(directory="static"), name="static")

# Configure CORS from environment variable
allowed_origins_env = os.getenv("ALLOWED_ORIGINS")
if allowed_origins_env:
    allowed_origins = [o.strip() for o in allowed_origins_env.split(",") if o.strip()]
    allow_credentials = True
    print(f"CORS configured for origins: {allowed_origins}")
else:
    allowed_origins = ["*"]
    allow_credentials = False
    print("CORS configured to allow all origins (ALLOWED_ORIGINS not set).")

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=allow_credentials,
    allow_methods=["*"],
    allow_headers=["*"],
)

print(f"DEBUG: Using Redirect URI: {os.getenv('SPOTIPY_REDIRECT_URI')}")

# Initialize and include routers from each module
from routes.main_routes import get_router as main_router
from routes.vibe_routes import get_router as vibe_router
from routes.top_routes import get_router as top_router
from routes.recent_routes import get_router as recent_router
from routes.analytics_routes import get_router as analytics_router
from routes.llm_routes import get_router as llm_router
from routes.radio_routes import get_router as radio_router

app.include_router(main_router(), prefix="")
app.include_router(vibe_router(), prefix="")
app.include_router(top_router(), prefix="")
app.include_router(recent_router(), prefix="")
app.include_router(analytics_router(), prefix="")
app.include_router(llm_router(), prefix="")
app.include_router(radio_router(), prefix="")


if __name__ == "__main__":
    import uvicorn
    # Enable reload=True for development to ensure changes are picked up
    uvicorn.run("main:app", host="0.0.0.0", port=int(os.getenv("PORT", "5000")), reload=True)
