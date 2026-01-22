from fastapi import APIRouter, Depends, HTTPException
from typing import List
from library.database import Database
from dependencies import get_db, get_current_user
from models.user import User
from models.track import Track
from pydantic import BaseModel
from datetime import datetime

router = APIRouter(prefix="/player", tags=["player"])

class QueueResponse(BaseModel):
    tracks: List[Track]

class QueueRequest(BaseModel):
    trackIds: List[str]

class PlayerStateRequest(BaseModel):
    trackId: str
    positionMs: int
    isPlaying: bool
    deviceId: str

@router.get("/queue", response_model=QueueResponse)
async def get_queue(
    db: Database = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    queue_collection = db.get_collection("play_queue")
    user_queue = queue_collection.find_one({"user_id": ObjectId(current_user.id)})
    
    tracks_list = []
    if user_queue and "tracks" in user_queue:
        # Fetch track details for each ID
        # This is inefficient for many tracks (N+1 query), but okay for MVP
        tracks_collection = db.get_collection("tracks")
        for tid in user_queue["tracks"]:
            try:
                # Try int first (iTunes ID)
                t_doc = tracks_collection.find_one({"trackId": int(tid)})
            except ValueError:
                t_doc = tracks_collection.find_one({"trackId": tid})
            
            if t_doc:
                # Map to Track model (Same logic as tracks.py, should be refactored to a helper)
                tracks_list.append({
                    "id": str(t_doc.get("trackId")),
                    "title": t_doc.get("trackName"),
                    "durationMs": t_doc.get("trackTimeMillis"),
                    "genre": t_doc.get("primaryGenreName"),
                    "artist": {
                        "id": str(t_doc.get("artistId")),
                        "name": t_doc.get("artistName")
                    },
                    "album": {
                        "id": str(t_doc.get("collectionId")),
                        "title": t_doc.get("collectionName"),
                        "artworkUrl": t_doc.get("artworkUrl100")
                    }
                })
    
    return {"tracks": tracks_list}

@router.post("/queue", status_code=204)
async def update_queue(
    req: QueueRequest,
    db: Database = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    queue_collection = db.get_collection("play_queue")
    queue_collection.update_one(
        {"user_id": ObjectId(current_user.id)},
        {"$set": {"tracks": req.trackIds, "updated_at": datetime.utcnow()}},
        upsert=True
    )
    return

@router.post("/state", status_code=204)
async def sync_state(
    req: PlayerStateRequest,
    db: Database = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    state_collection = db.get_collection("player_state")
    state_collection.update_one(
        {"user_id": ObjectId(current_user.id), "device_id": req.deviceId},
        {"$set": {
            "track_id": req.trackId,
            "position_ms": req.positionMs,
            "is_playing": req.isPlaying,
            "updated_at": datetime.utcnow()
        }},
        upsert=True
    )
    return
