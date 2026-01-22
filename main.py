from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from routers import auth, tracks, stream, playlists, player, history, privacy, search, favorites, users, discovery
from config import get_settings

settings = get_settings()

app = FastAPI(
    title=settings.app_name,
    version="1.0.0",
    description="Privacy-first music streaming API"
)

# CORS Configuration
origins = [
    "*", # Allow all for now, restrict in production
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include Routers
app.include_router(auth.router)
app.include_router(tracks.router)
app.include_router(stream.router)
app.include_router(playlists.router)
app.include_router(player.router)
app.include_router(history.router)
app.include_router(privacy.router)
app.include_router(search.router)
app.include_router(favorites.router)
app.include_router(users.router)
app.include_router(discovery.router)

@app.get("/")
def read_root():
    return {"message": f"Welcome to {settings.app_name}"}

@app.get("/health")
def health_check():
    return {"status": "ok"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
