from fastapi import APIRouter, Depends, HTTPException, status
from library.database import Database
from dependencies import get_db, get_current_user
from models.user import User, UserStatus
from bson.objectid import ObjectId
from datetime import datetime

router = APIRouter(prefix="/privacy", tags=["privacy"])

@router.get("/export")
async def export_data(
    db: Database = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    # Gather all user data
    user_id = ObjectId(current_user.id)
    
    # 1. User Profile
    users_collection = db.get_collection("users")
    user_doc = users_collection.find_one({"_id": user_id})
    if user_doc:
        user_doc["_id"] = str(user_doc["_id"])
        if "hashed_password" in user_doc:
            del user_doc["hashed_password"]
            
    # 2. Play History
    history_collection = db.get_collection("play_history")
    history_cursor = history_collection.find({"user_id": user_id})
    history = []
    for doc in history_cursor:
        doc["_id"] = str(doc["_id"])
        doc["user_id"] = str(doc["user_id"])
        history.append(doc)
        
    # 3. Playlists
    playlists_collection = db.get_collection("playlists")
    playlists_cursor = playlists_collection.find({"ownerId": current_user.id}) # stored as str in playlists
    playlists = []
    for doc in playlists_cursor:
        doc["_id"] = str(doc["_id"])
        playlists.append(doc)

    return {
        "user": user_doc,
        "history": history,
        "playlists": playlists,
        "exported_at": datetime.utcnow()
    }

@router.delete("/account", status_code=204)
async def delete_account(
    db: Database = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    users_collection = db.get_collection("users")
    
    # Soft delete (as per spec: "scheduled for deletion")
    # or Physical delete? Spec says "Account scheduled for deletion" -> likely soft delete or separate deletion queue.
    # api.md says: "論理削除 → 物理削除, 猶予期間設定" (Logical delete -> Physical delete, grace period)
    
    users_collection.update_one(
        {"_id": ObjectId(current_user.id)},
        {"$set": {
            "status": UserStatus.deleted, 
            "deleted_at": datetime.utcnow()
        }}
    )
    return
