from fastapi import APIRouter, Depends
from typing import List
from library.database import Database
from models.track import Track
from dependencies import get_db, get_current_user
from models.user import User

router = APIRouter(prefix="/discovery", tags=["discovery"])

def map_track_doc(doc):
    # Same helper - ideally shared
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

@router.get("/top-played", response_model=List[Track])
async def get_top_played(
    limit: int = 20,
    db: Database = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    history_collection = db.get_collection("play_history")
    
    # Aggregation: Group by track_id, count, sort desc
    pipeline = [
        {"$group": {"_id": "$track_id", "count": {"$sum": 1}}},
        {"$sort": {"count": -1}},
        {"$limit": limit}
    ]
    
    agg_results = list(history_collection.aggregate(pipeline))
    if not agg_results:
        return []
        
    track_ids = [item["_id"] for item in agg_results]
    
    # Fetch details
    tracks_collection = db.get_collection("tracks")
    query_ids = []
    for tid in track_ids:
        try:
            query_ids.append(int(tid))
        except:
            pass
        query_ids.append(tid)
        
    docs = list(tracks_collection.find({"trackId": {"$in": query_ids}}))
    doc_map = {str(d.get("trackId")): d for d in docs}
    
    results = []
    for tid in track_ids:
        d = doc_map.get(str(tid))
        if d:
            results.append(map_track_doc(d))
            
    return results
