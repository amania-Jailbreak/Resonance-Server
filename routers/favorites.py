from fastapi import APIRouter, Depends, HTTPException
from typing import List
from library.database import Database
from dependencies import get_db, get_current_user
from models.user import User
from models.track import Track
from datetime import datetime
from bson.objectid import ObjectId

router = APIRouter(prefix="/favorites", tags=["favorites"])

@router.get("/tracks", response_model=List[Track])
async def list_favorite_tracks(
    limit: int = 50,
    offset: int = 0,
    db: Database = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    fav_collection = db.get_collection("favorites")
    # Get favorite track IDs
    cursor = fav_collection.find(
        {"user_id": ObjectId(current_user.id)}
    ).sort("added_at", -1).skip(offset).limit(limit)
    
    track_ids = [doc["track_id"] for doc in cursor]
    if not track_ids:
        return []

    # Fetch track details from 'tracks' collection (local cache)
    # Ideally, if not in local DB, we might want to fetch from MusicKit? 
    # For now, we assume if you favorited it, you probably played it or saw it, 
    # but strictly speaking, we might need to query MusicKit if it's missing.
    # We will stick to local DB for performance.
    tracks_collection = db.get_collection("tracks")
    
    # We need to query with both int and str IDs because of legacy/inconsistency potential
    # Or just ensure consistency. Previous code handled both.
    
    # Efficient query using $in
    # Convert IDs to int/str mix
    query_ids = []
    for tid in track_ids:
        try:
            query_ids.append(int(tid))
        except:
            pass
        query_ids.append(tid)
        
    track_docs = list(tracks_collection.find({"trackId": {"$in": query_ids}}))
    
    # Map back to order of favorites? (Not strictly required but nice)
    # Map docs
    tracks_map = {}
    for doc in track_docs:
        # Normalize key to string
        key = str(doc.get("trackId"))
        tracks_map[key] = doc
        
    result_tracks = []
    for tid in track_ids:
        doc = tracks_map.get(str(tid))
        if doc:
             result_tracks.append({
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
            })
            
    return result_tracks

@router.post("/tracks/{track_id}", status_code=204)
async def add_favorite_track(
    track_id: str,
    db: Database = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    fav_collection = db.get_collection("favorites")
    # Upsert to prevent duplicates
    fav_collection.update_one(
        {"user_id": ObjectId(current_user.id), "track_id": track_id},
        {"$setOnInsert": {"added_at": datetime.utcnow()}},
        upsert=True
    )
    return

@router.delete("/tracks/{track_id}", status_code=204)
async def remove_favorite_track(
    track_id: str,
    db: Database = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    fav_collection = db.get_collection("favorites")
    fav_collection.delete_one(
        {"user_id": ObjectId(current_user.id), "track_id": track_id}
    )
    return

@router.get("/tracks/ids", response_model=List[str])
async def get_favorite_track_ids(
    db: Database = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Return all favorite track IDs for the user (lightweight)"""
    fav_collection = db.get_collection("favorites")
    cursor = fav_collection.find({"user_id": ObjectId(current_user.id)}, {"track_id": 1})
    return [doc["track_id"] for doc in cursor]
