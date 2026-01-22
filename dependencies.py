from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from jose import JWTError, jwt
from library.database import Database
from config import get_settings
from auth import settings
from models.user import User, TokenData
import sys
import os

# Add library to path if needed, though standard import should work if running from root
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="auth/login")

def get_db():
    # Returns the pymongo database instance
    # Reusing the library's Database class
    db = Database(uri=settings.mongodb_url, db_name=settings.database_name)
    return db

async def get_current_user(token: str = Depends(oauth2_scheme), db: Database = Depends(get_db)):
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, settings.secret_key, algorithms=[settings.algorithm])
        email: str = payload.get("sub")
        if email is None:
            raise credentials_exception
        token_data = TokenData(email=email)
    except JWTError:
        raise credentials_exception
    
    user_data = db.get_collection("users").find_one({"email": token_data.email})
    if user_data is None:
        raise credentials_exception
    
    # Map _id to id for Pydantic model
    user_data["_id"] = str(user_data["_id"])
    return User(**user_data)
