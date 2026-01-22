from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, EmailStr, Field
from typing import Optional
from library.database import Database
from dependencies import get_db, get_current_user
from models.user import User
from auth import get_password_hash
from bson.objectid import ObjectId

router = APIRouter(prefix="/users", tags=["users"])

class UserUpdate(BaseModel):
    email: Optional[EmailStr] = None
    password: Optional[str] = Field(None, min_length=8, max_length=72)

@router.get("/me", response_model=User)
async def read_users_me(current_user: User = Depends(get_current_user)):
    return current_user

@router.patch("/me", response_model=User)
async def update_user_me(
    update_data: UserUpdate,
    db: Database = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    users_collection = db.get_collection("users")
    user_id = ObjectId(current_user.id)
    
    update_fields = {}
    if update_data.email:
        # Check uniqueness if email changes
        if update_data.email != current_user.email:
            if users_collection.find_one({"email": update_data.email}):
                raise HTTPException(status_code=400, detail="Email already taken")
            update_fields["email"] = update_data.email
            
    if update_data.password:
        update_fields["hashed_password"] = get_password_hash(update_data.password)
        
    if not update_fields:
        return current_user

    users_collection.update_one(
        {"_id": user_id},
        {"$set": update_fields}
    )
    
    # Return updated user
    updated_doc = users_collection.find_one({"_id": user_id})
    updated_doc["_id"] = str(updated_doc["_id"])
    return updated_doc
