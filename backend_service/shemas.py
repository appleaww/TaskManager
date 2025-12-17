# backend/schemas.py
from pydantic import BaseModel, Field
from typing import List, Optional
from datetime import datetime

class TaskBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=200)
    description: str = Field(..., min_length=1)

class SubTaskBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=200)
    description: str = Field(..., min_length=1)
    deadline: datetime

class TaskCreate(TaskBase):
    pass

class SubTaskCreate(SubTaskBase):
    pass

class SubTaskResponse(SubTaskBase):
    id: int
    task_id: int
    is_completed: bool
    created_at: datetime
    
    class Config:
        from_attributes = True

class TaskResponse(TaskBase):
    id: int
    user_id: int
    is_completed: bool
    created_at: datetime
    updated_at: datetime
    subtasks: List[SubTaskResponse] = []
    
    class Config:
        from_attributes = True

class TaskCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=200)
    description: str = Field(..., min_length=1)

class TaskUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=200)
    description: Optional[str] = Field(None, min_length=1)
    is_completed: Optional[bool] = None

class SubTaskCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=200)
    description: str = Field(..., min_length=1)
    deadline: datetime

class SubTaskUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=200)
    description: Optional[str] = Field(None, min_length=1)
    deadline: Optional[datetime] = None
    is_completed: Optional[bool] = None

class SubTaskResponse(BaseModel):
    id: int
    task_id: int
    name: str
    description: str
    deadline: datetime
    is_completed: bool
    created_at: datetime
    
    class Config:
        from_attributes = True

class TaskResponse(BaseModel):
    id: int
    name: str
    description: str
    user_id: int
    is_completed: bool
    created_at: datetime
    updated_at: datetime
    subtasks: List[SubTaskResponse] = []
    
    class Config:
        from_attributes = True

class UserResponse(BaseModel):
    id: int
    username: str
    login: str