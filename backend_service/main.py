import os
import sys
from datetime import datetime, timedelta
from typing import List, Optional, Dict, Any, Generator
import json
import logging
import asyncio
from config import settings

from fastapi import FastAPI, HTTPException, Depends, status, BackgroundTasks
from fastapi.security import HTTPBearer
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
import httpx


from sqlalchemy import create_engine, Column, Integer, String, Text, BigInteger, DateTime, ForeignKey, Boolean, and_
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, Session, relationship
from sqlalchemy.sql import func

from concurrent.futures import ThreadPoolExecutor

db_executor = ThreadPoolExecutor(max_workers=10)


def sync_split_task(task_id: int, task_name: str, task_description: str, user_id: int):
    from sqlalchemy.orm import Session
    db = SessionLocal()

    try:
        # Добавляем логирование для отладки
        logger.info(f"Calling split service for task {task_id}")

        task_data = {
            "task_id": task_id,
            "name": task_name,
            "description": task_description,
            "user_id": user_id,
            "created_at": datetime.now().isoformat()
        }

        response = httpx.post(
            settings.task_splitter_service_url + "/split",
            json=task_data,
            headers={"Content-Type": "application/json"},
            timeout=60.0
        )

        if response.status_code == 200:
            result = response.json()
            logger.info(f"Received {len(result.get('subtasks', []))} subtasks from split service")

            for subtask_data in result.get("subtasks", []):
                try:
                    deadline_str = subtask_data["deadline"]
                    if deadline_str.endswith('Z'):
                        deadline = datetime.fromisoformat(deadline_str[:-1])
                    else:
                        for fmt in ["%Y-%m-%dT%H:%M:%S", "%Y-%m-%d"]:
                            try:
                                deadline = datetime.strptime(deadline_str, fmt)
                                break
                            except ValueError:
                                continue
                        else:
                            deadline = datetime.now() + timedelta(days=7)

                    subtask = SubTask(
                        name=subtask_data["name"],
                        description=subtask_data["description"],
                        deadline=deadline,
                        task_id=task_id,
                        is_completed=False
                    )
                    db.add(subtask)
                except Exception as e:
                    logger.error(f"Error creating subtask: {e}")
                    continue

            db.commit()
            return True
        else:
            logger.warning(f"Split service returned error: {response.status_code}, {response.text}")
            return False
    except Exception as e:
        logger.error(f"Error in sync_split_task: {e}")
        return False
    finally:
        db.close()


DATABASE_URL = settings.database_url
AUTH_SERVICE_URL = settings.auth_service_url

engine = create_engine(DATABASE_URL, pool_pre_ping=True, echo=False)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


class User(Base):
    __tablename__ = "users"
    
    id = Column(BigInteger, primary_key=True, index=True)
    tasks = relationship("Task", back_populates="user", cascade="all, delete-orphan")

class Task(Base):
    __tablename__ = "tasks"
    
    id = Column(BigInteger, primary_key=True, index=True)
    name = Column(String(200), nullable=False)
    description = Column(Text, nullable=False)
    user_id = Column(BigInteger, ForeignKey("users.id"), nullable=False)
    is_completed = Column(Boolean, default=False)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())
    
    user = relationship("User", back_populates="tasks")
    subtasks = relationship("SubTask", back_populates="task", cascade="all, delete-orphan")

class SubTask(Base):
    __tablename__ = "subtasks"
    
    id = Column(BigInteger, primary_key=True, index=True)
    name = Column(String(200), nullable=False)
    description = Column(Text, nullable=False)
    task_id = Column(BigInteger, ForeignKey("tasks.id"), nullable=False)
    deadline = Column(DateTime, nullable=False)
    is_completed = Column(Boolean, default=False)
    created_at = Column(DateTime, server_default=func.now())
    
    task = relationship("Task", back_populates="subtasks")


Base.metadata.create_all(bind=engine)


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

def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

async def get_current_user(
    token: str = Depends(HTTPBearer())
) -> Dict[str, Any]:
    try:
        async with httpx.AsyncClient() as client:
            response = await client.post(
                f"{AUTH_SERVICE_URL}/verify",
                json={"token": token.credentials},
                timeout=10.0
            )
            
            if response.status_code != 200:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Невалидный токен"
                )
            
            data = response.json()
            if not data.get("valid"):
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Токен невалиден"
                )
            
            return {
                "id": int(data["user_id"]),
                "username": data["username"],
                "login": data["login"]
            }
            
    except httpx.RequestError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Сервис аутентификации недоступен"
        )

def get_or_create_user(db: Session, user_id: int) -> User:
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        user = User(id=user_id)
        db.add(user)
        db.commit()
        db.refresh(user)
    return user

app = FastAPI(
    title="Task Management",
    description="API",
    version="1.0.0"
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
def root():
    """Корневой эндпоинт"""
    return {
        "message": "Task Management Backend API",
        "version": "1.0.0",
        "docs": "/docs",
        "health": "/health"
    }

@app.get("/health")
def health_check(db: Session = Depends(get_db)):
    try:
        db.execute("SELECT 1")
        task_count = db.query(Task).count()
        user_count = db.query(User).count()
        
        return {
            "status": "healthy",
            "service": "backend",
            "database": "connected",
            "tasks_count": task_count,
            "users_count": user_count,
            "timestamp": datetime.now().isoformat()
        }
    except Exception as e:
        return {
            "status": "unhealthy",
            "service": "backend",
            "database": f"error: {str(e)}",
            "timestamp": datetime.now().isoformat()
        }


@app.get("/tasks", response_model=List[TaskResponse])
def get_tasks(
    skip: int = 0,
    limit: int = 100,
    completed: Optional[bool] = None,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    query = db.query(Task).filter(Task.user_id == current_user["id"])
    
    if completed is not None:
        query = query.filter(Task.is_completed == completed)
    
    tasks = query.offset(skip).limit(limit).all()
    return tasks


@app.post("/tasks", response_model=TaskResponse, status_code=status.HTTP_201_CREATED)
async def create_task(
        task: TaskCreate,
        current_user: dict = Depends(get_current_user),
        db: Session = Depends(get_db)
):
    try:
        # get_or_create_user(db, current_user["id"])
        db_task = Task(
            name=task.name,
            description=task.description,
            user_id=current_user["id"],
            is_completed=False
        )

        db.add(db_task)
        db.commit()
        db.refresh(db_task)

        from datetime import timedelta

        default_subtasks = [
            {
                "name": f"Анализ: {task.name[:50]}",
                "description": f"Проанализировать задачу: {task.description[:200]}",
                "deadline": datetime.now() + timedelta(days=1)
            },
            {
                "name": f"Планирование: {task.name[:50]}",
                "description": "Составить план выполнения задачи",
                "deadline": datetime.now() + timedelta(days=3)
            },
            {
                "name": f"Реализация: {task.name[:50]}",
                "description": "Выполнить основную часть работы",
                "deadline": datetime.now() + timedelta(days=7)
            }
        ]

        for subtask_data in default_subtasks:
            subtask = SubTask(
                name=subtask_data["name"],
                description=subtask_data["description"],
                deadline=subtask_data["deadline"],
                task_id=db_task.id,
                is_completed=False
            )
            db.add(subtask)

        db.commit()
        task_with_subtasks = db.query(Task).filter(Task.id == db_task.id).first()
        subtasks = db.query(SubTask).filter(SubTask.task_id == db_task.id).all()
        task_with_subtasks.subtasks = subtasks

        return task_with_subtasks

    except Exception as e:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail=f"Ошибка создания задачи: {str(e)}"
        )

@app.get("/tasks/{task_id}", response_model=TaskResponse)
def get_task(
    task_id: int,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    task = db.query(Task).filter(
        Task.id == task_id,
        Task.user_id == current_user["id"]
    ).first()
    
    if not task:
        raise HTTPException(status_code=404, detail="Задача не найдена")
    
    return task

# @app.put("/tasks/{task_id}", response_model=TaskResponse)
# def update_task(
#     task_id: int,
#     task_update: TaskUpdate,
#     current_user: dict = Depends(get_current_user),
#     db: Session = Depends(get_db)
# ):
#     task = db.query(Task).filter(
#         Task.id == task_id,
#         Task.user_id == current_user["id"]
#     ).first()
    
#     if not task:
#         raise HTTPException(status_code=404, detail="Задача не найдена")
#     update_data = task_update.dict(exclude_unset=True)
#     for field, value in update_data.items():
#         setattr(task, field, value)
    
#     db.commit()
#     db.refresh(task)
    
#     return task

@app.delete("/tasks/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_task(
    task_id: int,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):

    task = db.query(Task).filter(
        Task.id == task_id,
        Task.user_id == current_user["id"]
    ).first()
    
    if not task:
        raise HTTPException(status_code=404, detail="Задача не найдена")
    
    db.delete(task)
    db.commit()
    

@app.post("/tasks/{task_id}/toggle", response_model=TaskResponse)
def toggle_task_completion(
    task_id: int,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    task = db.query(Task).filter(
        Task.id == task_id,
        Task.user_id == current_user["id"]
    ).first()
    
    if not task:
        raise HTTPException(status_code=404, detail="Задача не найдена")
    
    task.is_completed = not task.is_completed
    db.commit()
    db.refresh(task)
    
    return task

# @app.post("/tasks/{task_id}/split")
# async def split_task(
#     task_id: int,
#     background_tasks: BackgroundTasks,
#     current_user: dict = Depends(get_current_user),
#     db: Session = Depends(get_db)
# ):
#     task = db.query(Task).filter(
#         Task.id == task_id,
#         Task.user_id == current_user["id"]
#     ).first()
    
#     if not task:
#         raise HTTPException(status_code=404, detail="Задача не найдена")
    
    
#     now = datetime.now()
#     subtasks_data = [
#         {
#             "name": f"Анализ: {task.name[:50]}",
#             "description": f"Анализ задачи: {task.description[:100]}...",
#             "deadline": now + timedelta(days=1)
#         },
#         {
#             "name": f"Разработка: {task.name[:50]}",
#             "description": "Разработка решения",
#             "deadline": now + timedelta(days=3)
#         },
#         {
#             "name": f"Тестирование: {task.name[:50]}",
#             "description": "Тестирование и проверка",
#             "deadline": now + timedelta(days=5)
#         }
#     ]
    
#     created = []
#     for subtask_data in subtasks_data:
#         subtask = SubTask(
#             name=subtask_data["name"],
#             description=subtask_data["description"],
#             deadline=subtask_data["deadline"],
#             task_id=task_id,
#             is_completed=False
#         )
#         db.add(subtask)
#         created.append(subtask)
    
#     db.commit()
    
#     return {
#         "message": f"Создано {len(created)} подзадач",
#         "task_id": task_id,
#         "subtasks": [{"id": s.id, "name": s.name} for s in created]
#     }

@app.get("/tasks/{task_id}/subtasks", response_model=List[SubTaskResponse])
def get_subtasks(
    task_id: int,
    # skip: int = 0,
    # limit: int = 100,
    completed: Optional[bool] = None,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    task = db.query(Task).filter(
        Task.id == task_id,
        Task.user_id == current_user["id"]
    ).first()
    
    if not task:
        raise HTTPException(status_code=404, detail="Задача не найдена")
    
    query = db.query(SubTask).filter(SubTask.task_id == task_id)
    
    if completed is not None:
        query = query.filter(SubTask.is_completed == completed)
    
    # subtasks = query.offset(skip).limit(limit).all()
    subtasks = query.all()
    return subtasks

# @app.post("/tasks/{task_id}/subtasks", response_model=SubTaskResponse, status_code=status.HTTP_201_CREATED)
# def create_subtask(
#     task_id: int,
#     subtask: SubTaskCreate,
#     current_user: dict = Depends(get_current_user),
#     db: Session = Depends(get_db)
# ):
#     task = db.query(Task).filter(
#         Task.id == task_id,
#         Task.user_id == current_user["id"]
#     ).first()
    
#     if not task:
#         raise HTTPException(status_code=404, detail="Задача не найдена")
    
#     db_subtask = SubTask(
#         name=subtask.name,
#         description=subtask.description,
#         deadline=subtask.deadline,
#         task_id=task_id,
#         is_completed=False
#     )
    
#     db.add(db_subtask)
#     db.commit()
#     db.refresh(db_subtask)
    
#     return db_subtask

@app.get("/tasks/{task_id}/subtasks/{subtask_id}", response_model=SubTaskResponse)
def get_subtask(
    task_id: int,
    subtask_id: int,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    task = db.query(Task).filter(
        Task.id == task_id,
        Task.user_id == current_user["id"]
    ).first()
    
    if not task:
        raise HTTPException(status_code=404, detail="Задача не найдена")
    
    subtask = db.query(SubTask).filter(
        SubTask.id == subtask_id,
        SubTask.task_id == task_id
    ).first()
    
    if not subtask:
        raise HTTPException(status_code=404, detail="Подзадача не найдена")
    
    return subtask

# @app.put("/tasks/{task_id}/subtasks/{subtask_id}", response_model=SubTaskResponse)
# def update_subtask(
#     task_id: int,
#     subtask_id: int,
#     subtask_update: SubTaskUpdate,
#     current_user: dict = Depends(get_current_user),
#     db: Session = Depends(get_db)
# ):

#     task = db.query(Task).filter(
#         Task.id == task_id,
#         Task.user_id == current_user["id"]
#     ).first()
    
#     if not task:
#         raise HTTPException(status_code=404, detail="Задача не найдена")
    
#     subtask = db.query(SubTask).filter(
#         SubTask.id == subtask_id,
#         SubTask.task_id == task_id
#     ).first()
    
#     if not subtask:
#         raise HTTPException(status_code=404, detail="Подзадача не найдена")

#     update_data = subtask_update.dict(exclude_unset=True)
#     for field, value in update_data.items():
#         setattr(subtask, field, value)
    
#     db.commit()
#     db.refresh(subtask)
    
#     return subtask

@app.delete("/tasks/{task_id}/subtasks/{subtask_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_subtask(
    task_id: int,
    subtask_id: int,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):

    task = db.query(Task).filter(
        Task.id == task_id,
        Task.user_id == current_user["id"]
    ).first()
    
    if not task:
        raise HTTPException(status_code=404, detail="Задача не найдена")
    
    subtask = db.query(SubTask).filter(
        SubTask.id == subtask_id,
        SubTask.task_id == task_id
    ).first()
    
    if not subtask:
        raise HTTPException(status_code=404, detail="Подзадача не найдена")
    
    db.delete(subtask)
    db.commit()




@app.post("/tasks/{task_id}/subtasks/{subtask_id}/toggle", response_model=SubTaskResponse)
def toggle_subtask_completion(
    task_id: int,
    subtask_id: int,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):

    task = db.query(Task).filter(
        Task.id == task_id,
        Task.user_id == current_user["id"]
    ).first()
    
    if not task:
        raise HTTPException(status_code=404, detail="Задача не найдена")
    
    subtask = db.query(SubTask).filter(
        SubTask.id == subtask_id,
        SubTask.task_id == task_id
    ).first()
    
    if not subtask:
        raise HTTPException(status_code=404, detail="Подзадача не найдена")
    
    subtask.is_completed = not subtask.is_completed
    db.commit()
    db.refresh(subtask)
    
    return subtask

# @app.get("/users/me", response_model=UserResponse)
# def get_current_user_info(current_user: dict = Depends(get_current_user)):
#     return current_user

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        app,
        host="0.0.0.0",
        port=settings.port,
        reload=False,
        log_level="info"
    )