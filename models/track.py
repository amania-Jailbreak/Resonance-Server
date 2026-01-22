from pydantic import BaseModel, Field, HttpUrl
from typing import Optional, List

class Artist(BaseModel):
    id: str
    name: str

class Album(BaseModel):
    id: str
    title: str
    artworkUrl: Optional[HttpUrl] = None

class TrackBase(BaseModel):
    title: str
    durationMs: Optional[int] = None
    genre: Optional[str] = None

class Track(TrackBase):
    id: str
    artist: Optional[Artist] = None
    album: Optional[Album] = None

class TrackCreate(TrackBase):
    trackId: str  # iTunes ID
    artist_name: str
    artist_id: str
    album_title: str
    album_id: str
    artwork_url: Optional[str] = None

class PlaylistBase(BaseModel):
    name: str

class Playlist(PlaylistBase):
    id: str
    ownerId: str

class PlayHistoryCreate(BaseModel):
    trackId: str
    playedMs: int

class StreamUrlResponse(BaseModel):
    streamUrl: HttpUrl
    expiresAt: str
