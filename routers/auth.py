from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from datetime import datetime, timedelta
from library.database import Database
from models.user import UserCreate, User, Token, UserStatus
from auth import get_password_hash, verify_password, create_access_token, create_refresh_token
from dependencies import get_db, get_current_user
from config import get_settings
from jose import jwt, JWTError
from pydantic import BaseModel

router = APIRouter(prefix="/auth", tags=["auth"])
settings = get_settings()

class RefreshTokenRequest(BaseModel):
    refreshToken: str

class LogoutRequest(BaseModel):
    refreshToken: str

@router.post("/signup", response_model=User)
async def signup(user: UserCreate, db: Database = Depends(get_db)):
    users_collection = db.get_collection("users")
    if users_collection.find_one({"email": user.email}):
        raise HTTPException(status_code=400, detail="Email already registered")
    
    hashed_password = get_password_hash(user.password)
    user_doc = {
        "email": user.email,
        "hashed_password": hashed_password,
        "status": UserStatus.active,
        "created_at": datetime.utcnow()
    }
    result = users_collection.insert_one(user_doc)
    user_doc["_id"] = str(result.inserted_id)
    return user_doc

@router.post("/login", response_model=Token)
async def login(form_data: UserCreate, db: Database = Depends(get_db)):
    # Note: Using UserCreate for JSON body login, or use OAuth2PasswordRequestForm for form-data
    # The API spec says JSON body.
    users_collection = db.get_collection("users")
    user = users_collection.find_one({"email": form_data.email})
    if not user or not verify_password(form_data.password, user["hashed_password"]):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    access_token = create_access_token(data={"sub": user["email"]})
    refresh_token = create_refresh_token(data={"sub": user["email"]})
    
    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "expires_in": settings.access_token_expire_minutes * 60
    }

@router.post("/refresh", response_model=Token)
async def refresh_token(req: RefreshTokenRequest, db: Database = Depends(get_db)):
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(req.refreshToken, settings.secret_key, algorithms=[settings.algorithm])
        email: str = payload.get("sub")
        if email is None:
            raise credentials_exception
    except JWTError:
        raise credentials_exception
        
    users_collection = db.get_collection("users")
    user = users_collection.find_one({"email": email})
    if not user:
        raise credentials_exception
        
    access_token = create_access_token(data={"sub": user["email"]})
    new_refresh_token = create_refresh_token(data={"sub": user["email"]})
    
    return {
        "access_token": access_token,
        "refresh_token": new_refresh_token,
        "expires_in": settings.access_token_expire_minutes * 60
    }

@router.post("/logout", status_code=204)
async def logout(req: LogoutRequest, current_user: User = Depends(get_current_user)):
    # In a stateful system we would blacklist the refresh token here.
    # Since we are stateless (JWT), we can't truly invalidate without a blacklist DB.
    # For now, we accept the request as per spec.
    return
