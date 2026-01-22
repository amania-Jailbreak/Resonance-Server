from fastapi import APIRouter, Depends, HTTPException
from typing import List, Optional
from library.database import Database
from models.track import Playlist, PlaylistBase, Track
from dependencies import get_db, get_current_user
from models.user import User
from bson.objectid import ObjectId
from pydantic import BaseModel

router = APIRouter(prefix="/playlists", tags=["playlists"])

class AddTrackRequest(BaseModel):
    trackId: str

class PlaylistDetail(Playlist):
    tracks_details: List[Track] = []

def map_track_doc(doc):
    return {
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

@router.get("", response_model=List[Playlist])
async def list_playlists(
    db: Database = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    playlists_collection = db.get_collection("playlists")
    cursor = playlists_collection.find({"ownerId": current_user.id})
    results = []
    for doc in cursor:
        doc["id"] = str(doc["_id"])
        results.append(doc)
    return results

@router.get("/{playlist_id}", response_model=PlaylistDetail)
async def get_playlist(
    playlist_id: str,
    db: Database = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    playlists_collection = db.get_collection("playlists")
    try:
        oid = ObjectId(playlist_id)
    except:
        raise HTTPException(status_code=400, detail="Invalid ID")
        
    playlist = playlists_collection.find_one({"_id": oid})
    if not playlist:
        raise HTTPException(status_code=404, detail="Playlist not found")
    
    # Allow viewing if owner? Or public? Assuming private for now.
    if playlist.get("ownerId") != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized")
        
    playlist["id"] = str(playlist["_id"])
    
    # Expand tracks
    track_ids = playlist.get("tracks", [])
    tracks_details = []
    if track_ids:
        tracks_collection = db.get_collection("tracks")
        # Mixed types query again
        query_ids = []
        for tid in track_ids:
            try:
                query_ids.append(int(tid))
            except:
                pass
            query_ids.append(tid)
            
        docs = list(tracks_collection.find({"trackId": {"$in": query_ids}}))
        
        # Map for ordering
        doc_map = {str(d.get("trackId")): d for d in docs}
        
        for tid in track_ids:
            d = doc_map.get(str(tid))
            if d:
                tracks_details.append(map_track_doc(d))
                
    playlist["tracks_details"] = tracks_details
    return playlist

@router.post("", response_model=Playlist)
async def create_playlist(
    playlist: PlaylistBase,
    db: Database = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    playlists_collection = db.get_collection("playlists")
    new_playlist = {
        "name": playlist.name,
        "ownerId": current_user.id,
        "tracks": []
    }
    result = playlists_collection.insert_one(new_playlist)
    new_playlist["id"] = str(result.inserted_id)
    return new_playlist

@router.delete("/{playlist_id}", status_code=204)
async def delete_playlist(
    playlist_id: str,
    db: Database = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    playlists_collection = db.get_collection("playlists")
    try:
        oid = ObjectId(playlist_id)
    except:
        raise HTTPException(status_code=400, detail="Invalid ID")

    result = playlists_collection.delete_one({"_id": oid, "ownerId": current_user.id})
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Playlist not found or not authorized")
    return

@router.post("/{playlist_id}/tracks", status_code=204)
async def add_track_to_playlist(
    playlist_id: str,
    req: AddTrackRequest,
    db: Database = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    playlists_collection = db.get_collection("playlists")
    try:
        oid = ObjectId(playlist_id)
    except:
         raise HTTPException(status_code=400, detail="Invalid ID format")

    playlist = playlists_collection.find_one({"_id": oid})
    if not playlist:
        raise HTTPException(status_code=404, detail="Playlist not found")
    if playlist.get("ownerId") != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized")
        
    playlists_collection.update_one(
        {"_id": oid},
        {"$push": {"tracks": req.trackId}}
    )
    return

@router.delete("/{playlist_id}/tracks/{track_id}", status_code=204)
async def remove_track_from_playlist(
    playlist_id: str,
    track_id: str,
    db: Database = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    playlists_collection = db.get_collection("playlists")
    try:
        oid = ObjectId(playlist_id)
    except:
        raise HTTPException(status_code=400, detail="Invalid ID")

    # Use $pull to remove item
    result = playlists_collection.update_one(
        {"_id": oid, "ownerId": current_user.id},
        {"$pull": {"tracks": track_id}}
    )
    if result.matched_count == 0:
        raise HTTPException(status_code=404, detail="Playlist not found or not authorized")
    return
