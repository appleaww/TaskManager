from pydantic_settings import BaseSettings
from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime, timedelta

class UserCreate(BaseModel):
    username: str = Field(..., min_length=2, max_length=50)
    login: str = Field(..., min_length=3, max_length=100)
    password: str = Field(..., min_length=6, max_length=100)
    telegram_id: Optional[int] = None

class UserLogin(BaseModel):
    login: str
    password: str

class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"

class UserResponse(BaseModel):
    id: int
    username: str
    login: str
    is_active: bool
    created_at: datetime
    
    class Config:
        from_attributes = True

class VerifyTokenRequest(BaseModel):
    token: str