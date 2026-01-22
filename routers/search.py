from fastapi import APIRouter, Depends, HTTPException, Query
from typing import List, Optional
from library.musickit import MusicKitAPI
from models.track import Track
from dependencies import get_current_user
from models.user import User

router = APIRouter(tags=["search"])

def get_musickit():
    return MusicKitAPI()

@router.get("/search", response_model=List[Track])
def search_tracks(
    term: str,
    limit: int = 20,
    country: str = "jp",
    lang: str = "ja_jp",
    current_user: User = Depends(get_current_user)
):
    # Synchronous wrapper for MusicKit search
    musickit = get_musickit()
    try:
        results = musickit.search(term=term, limit=limit, country=country, lang=lang)
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Search provider error: {str(e)}")

    tracks = []
    if "results" in results:
        for item in results["results"]:
            if item.get("wrapperType") == "track" and item.get("kind") == "song":
                 # Map iTunes result to our Track model
                tracks.append({
                    "id": str(item.get("trackId")),
                    "title": item.get("trackName"),
                    "durationMs": item.get("trackTimeMillis"),
                    "genre": item.get("primaryGenreName"),
                    "artist": {
                        "id": str(item.get("artistId")),
                        "name": item.get("artistName")
                    },
                    "album": {
                        "id": str(item.get("collectionId")),
                        "title": item.get("collectionName"),
                        "artworkUrl": item.get("artworkUrl100")
                    }
                })
    return tracks
