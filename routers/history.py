from fastapi import APIRouter, Depends, HTTPException
from typing import List
from library.database import Database
from dependencies import get_db, get_current_user
from models.user import User
from models.track import PlayHistoryCreate
from pydantic import BaseModel
from datetime import datetime
from bson.objectid import ObjectId

router = APIRouter(prefix="/history", tags=["history"])

class HistoryEntry(BaseModel):
    trackId: str
    playedMs: int
    playedAt: datetime

@router.post("", status_code=204)
async def record_history(
    entry: PlayHistoryCreate,
    db: Database = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    history_collection = db.get_collection("play_history")
    history_doc = {
        "user_id": ObjectId(current_user.id),
        "track_id": entry.trackId,
        "played_ms": entry.playedMs,
        "played_at": datetime.utcnow()
    }
    history_collection.insert_one(history_doc)
    return

@router.get("", response_model=List[HistoryEntry])
async def get_history(
    limit: int = 20,
    db: Database = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    history_collection = db.get_collection("play_history")
    cursor = history_collection.find(
        {"user_id": ObjectId(current_user.id)}
    ).sort("played_at", -1).limit(limit)
    
    history_list = []
    for doc in cursor:
        history_list.append({
            "trackId": doc["track_id"],
            "playedMs": doc["played_ms"],
            "playedAt": doc["played_at"]
        })
    return history_list
