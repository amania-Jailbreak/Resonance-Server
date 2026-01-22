from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks, Request, Response
from fastapi.responses import StreamingResponse
from library.database import Database
from library.musickit import MusicKitAPI
from models.track import StreamUrlResponse
from dependencies import get_db, get_current_user
from models.user import User
from pydantic import BaseModel
from bson.objectid import ObjectId
from datetime import datetime, timedelta
import gridfs
import mimetypes

router = APIRouter(tags=["stream"])

class StreamRequest(BaseModel):
    trackId: str
    quality: str = "high"

def get_musickit():
    # Helper to get instance
    return MusicKitAPI()

@router.post("/stream", response_model=StreamUrlResponse)
def get_stream_url(
    req: StreamRequest,
    db: Database = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    # This is a synchronous function (def), so FastAPI runs it in a threadpool.
    # This prevents blocking the event loop during the long polling in musickit.
    
    tracks_collection = db.get_collection("tracks")
    
    # Check if track exists and has file
    try:
        track_id_int = int(req.trackId)
    except ValueError:
        track_id_int = req.trackId # Should be int for musickit but let's see

    existing = tracks_collection.find_one({"trackId": track_id_int})
    
    file_id = None
    if existing and existing.get("file_id"):
        file_id = existing["file_id"]
    else:
        # Not found or no file, trigger download
        # Note: musickit.track_download checks DB too, but we checked to save overhead
        musickit = get_musickit()
        # Ensure we pass the correct ID type
        result = musickit.track_download(req.trackId)
        if result and result.get("file_id"):
            file_id = result["file_id"]
        else:
            raise HTTPException(status_code=404, detail="Track not found or download failed")

    # Generate URL
    # In a real app, sign this URL or use a temporary token
    stream_url = f"/media/{file_id}" 
    # Use absolute URL if needed, but relative is fine for now or constructed via Request
    
    expires_at = datetime.utcnow() + timedelta(hours=1)
    
    return {
        "streamUrl": stream_url,
        "expiresAt": expires_at.isoformat()
    }

@router.get("/media/{file_id}")
async def stream_media(
    file_id: str,
    request: Request,
    db: Database = Depends(get_db)
):
    fs = gridfs.GridFS(db.db)
    try:
        grid_out = fs.get(ObjectId(file_id))
    except (gridfs.errors.NoFile, Exception):
        raise HTTPException(status_code=404, detail="File not found")

    content_type = mimetypes.guess_type(grid_out.filename)[0] or "application/octet-stream"
    file_size = grid_out.length

    # Basic Range support
    range_header = request.headers.get("range")
    if range_header:
        # Parse range (bytes=0-1024)
        try:
            start, end = range_header.replace("bytes=", "").split("-")
            start = int(start)
            end = int(end) if end else file_size - 1
            if start >= file_size:
                 raise HTTPException(status_code=416, detail="Range not satisfiable")
            
            chunk_size = end - start + 1
            grid_out.seek(start)
            
            def iterfile():
                yield grid_out.read(chunk_size)

            headers = {
                "Content-Range": f"bytes {start}-{end}/{file_size}",
                "Accept-Ranges": "bytes",
                "Content-Length": str(chunk_size),
                "Content-Type": content_type,
            }
            return StreamingResponse(iterfile(), status_code=206, headers=headers)
            
        except ValueError:
            pass # Fallback to full

    # Full content
    def iterfile():
        yield grid_out.read()
        
    return StreamingResponse(
        iterfile(), 
        media_type=content_type,
        headers={"Content-Length": str(file_size), "Accept-Ranges": "bytes"}
    )
