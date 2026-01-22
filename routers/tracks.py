from fastapi import APIRouter, Depends, HTTPException, Query
from typing import List, Optional
from library.database import Database
from models.track import Track
from dependencies import get_db, get_current_user
from models.user import User

router = APIRouter(prefix="/tracks", tags=["tracks"])

@router.get("", response_model=List[Track])
async def list_tracks(
    limit: int = 20, 
    offset: int = 0, 
    db: Database = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    tracks_collection = db.get_collection("tracks")
    cursor = tracks_collection.find().skip(offset).limit(limit)
    tracks = []
    for doc in cursor:
        doc["id"] = str(doc.get("trackId") or doc.get("_id"))
        # Map fields if necessary, assuming DB stores match Pydantic model roughly
        # The musickit.py saves iTunes fields. We might need mapping.
        # Track model: id, title, artist, album, durationMs
        # iTunes: trackId, trackName, artistName, collectionName, trackTimeMillis
        
        # Simple mapping
        mapped_track = {
            "id": str(doc.get("trackId")),
            "title": doc.get("trackName"),
            "durationMs": doc.get("trackTimeMillis"),
            "genre": doc.get("primaryGenreName"),
            "artist": {
                "id": str(doc.get("artistId")),
                "name": doc.get("artistName")
            },
            "album": {
                "id": str(doc.get("collectionId")),
                "title": doc.get("collectionName"),
                "artworkUrl": doc.get("artworkUrl100")
            }
        }
        tracks.append(mapped_track)
    return tracks

@router.get("/{track_id}", response_model=Track)
async def get_track(
    track_id: str, 
    db: Database = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    tracks_collection = db.get_collection("tracks")
    # Try finding by trackId (iTunes ID) as int or str
    try:
        query_id = int(track_id)
    except ValueError:
        query_id = track_id
        
    doc = tracks_collection.find_one({"trackId": query_id})
    if not doc:
        # Fallback to _id search if needed? The spec implies trackId.
        raise HTTPException(status_code=404, detail="Track not found")
        
    mapped_track = {
        "id": str(doc.get("trackId")),
        "title": doc.get("trackName"),
        "durationMs": doc.get("trackTimeMillis"),
        "genre": doc.get("primaryGenreName"),
        "artist": {
            "id": str(doc.get("artistId")),
            "name": doc.get("artistName")
        },
        "album": {
            "id": str(doc.get("collectionId")),
            "title": doc.get("collectionName"),
            "artworkUrl": doc.get("artworkUrl100")
        }
    }
    return mapped_track
