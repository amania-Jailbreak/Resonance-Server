from pydantic_settings import BaseSettings
from functools import lru_cache

class Settings(BaseSettings):
    app_name: str = "Resonance Server"
    mongodb_url: str = "mongodb://192.168.1.11:27017/"
    database_name: str = "resonance"
    secret_key: str = "your-super-secret-key-change-this-in-production"
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 30
    refresh_token_expire_days: int = 7

    class Config:
        env_file = ".env"

@lru_cache()
def get_settings():
    return Settings()
