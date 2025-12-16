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

# Настройка логирования с записью в файл и консоль
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler('app.log', encoding='utf-8')
    ]
)
logger = logging.getLogger(__name__)
logger.info("Инициализация приложения Task Management")

db_executor = ThreadPoolExecutor(max_workers=10)

def sync_split_task(task_id: int, task_name: str, task_description: str, user_id: int):
    logger.info(f"Начало разделения задачи ID={task_id}, название='{task_name}', пользователь={user_id}")
    from sqlalchemy.orm import Session
    db = SessionLocal()
    task_data = {
        "task_id": task_id,
        "name": task_name,
        "description": task_description,
        "user_id": user_id,
        "created_at": datetime.now().isoformat()
    }
    
    try:
        logger.info(f"Отправка запроса к микросервису разделения: {settings.task_splitter_service_url}")
        response = httpx.post(
            settings.task_splitter_service_url + "/split",
            json=task_data,
            headers={"Content-Type": "application/json"},
            timeout=60.0
        )
        
        if response.status_code == 200:
            result = response.json()
            subtasks_count = len(result.get("subtasks", []))
            logger.info(f"Получено {subtasks_count} подзадач от микросервиса для задачи {task_id}")
            
            for subtask_data in result.get("subtasks", []):
                deadline_str = subtask_data["deadline"]
                if "T" in deadline_str:
                    deadline = datetime.fromisoformat(deadline_str.replace("Z", "+00:00"))
                else:
                    deadline = datetime.fromisoformat(deadline_str + "T00:00:00")
                
                subtask = SubTask(
                    name=subtask_data["name"],
                    description=subtask_data["description"],
                    deadline=deadline,
                    task_id=task_id,
                    is_completed=False
                )
                db.add(subtask)
                logger.debug(f"Создана подзадача: '{subtask_data['name']}' с дедлайном {deadline}")
            
            db.commit()
            logger.info(f"Успешно созданы {subtasks_count} подзадач для задачи {task_id}")
            return True
        else:
            error_msg = f"Микросервис вернул ошибку: {response.status_code} - {response.text}"
            logger.error(error_msg)
            raise Exception(f"Split service error: {response.status_code}")
            
    except Exception as e:
        logger.error(f"Ошибка при разделении задачи {task_id}: {str(e)}")
        raise   
    finally:
        db.close()
        logger.debug(f"Завершение разделения задачи {task_id}")


import os
from dotenv import load_dotenv
load_dotenv()
logger.info("Загружены переменные окружения")


DATABASE_URL = settings.database_url
logger.info(f"URL базы данных: {DATABASE_URL}")

AUTH_SERVICE_URL = settings.auth_service_url
logger.info(f"URL сервиса аутентификации: {AUTH_SERVICE_URL}")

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
logger.info("Таблицы базы данных созданы/проверены")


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
    logger.debug("Создание новой сессии базы данных")
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
        logger.debug("Сессия базы данных закрыта")

async def get_current_user(
    token: str = Depends(HTTPBearer())
) -> Dict[str, Any]:
    logger.info("Запрос проверки аутентификации пользователя")
    try:
        async with httpx.AsyncClient() as client:
            logger.debug(f"Отправка токена на верификацию в {AUTH_SERVICE_URL}")
            response = await client.post(
                f"{AUTH_SERVICE_URL}/verify",
                json={"token": token.credentials},
                timeout=10.0
            )
            
            if response.status_code != 200:
                logger.warning(f"Токен не прошел верификацию: статус {response.status_code}")
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Невалидный токен"
                )
            
            data = response.json()
            if not data.get("valid"):
                logger.warning("Токен признан невалидным сервисом аутентификации")
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Токен невалиден"
                )
            
            logger.info(f"Успешная аутентификация пользователя ID={data['user_id']}, username={data['username']}")
            return {
                "id": int(data["user_id"]),
                "username": data["username"],
                "login": data["login"]
            }
            
    except httpx.RequestError:
        logger.error("Ошибка подключения к сервису аутентификации")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Сервис аутентификации недоступен"
        )

def get_or_create_user(db: Session, user_id: int) -> User:
    logger.debug(f"Поиск пользователя с ID={user_id}")
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        logger.info(f"Создание нового пользователя с ID={user_id}")
        user = User(id=user_id)
        db.add(user)
        db.commit()
        db.refresh(user)
    else:
        logger.debug(f"Пользователь {user_id} уже существует")
    return user

app = FastAPI(
    title="Task Management",
    description="API",
    version="1.0.0"
)

logger.info("FastAPI приложение инициализировано")

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

logger.info("CORS middleware добавлен")


@app.get("/")
def root():
    """Корневой эндпоинт"""
    logger.info("Запрос к корневому эндпоинту")
    return {
        "message": "Task Management Backend API",
        "version": "1.0.0",
        "docs": "/docs",
        "health": "/health"
    }

@app.get("/health")
def health_check(db: Session = Depends(get_db)):
    logger.info("Запрос проверки состояния сервиса")
    try:
        db.execute("SELECT 1")
        task_count = db.query(Task).count()
        user_count = db.query(User).count()
        
        logger.info(f"Проверка здоровья: tasks={task_count}, users={user_count}, состояние=healthy")
        return {
            "status": "healthy",
            "service": "backend",
            "database": "connected",
            "tasks_count": task_count,
            "users_count": user_count,
            "timestamp": datetime.now().isoformat()
        }
    except Exception as e:
        logger.error(f"Ошибка проверки здоровья базы данных: {str(e)}")
        return {
            "status": "unhealthy",
            "service": "backend",
            "database": f"error: {str(e)}",
            "timestamp": datetime.now().isoformat()
        }

# ============ ЗАДАЧИ ============
@app.get("/tasks", response_model=List[TaskResponse])
def get_tasks(
    skip: int = 0,
    limit: int = 100,
    completed: Optional[bool] = None,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    logger.info(f"Получение списка задач для пользователя {current_user['id']}, skip={skip}, limit={limit}, completed={completed}")
    query = db.query(Task).filter(Task.user_id == current_user["id"])
    
    if completed is not None:
        query = query.filter(Task.is_completed == completed)
    
    tasks = query.offset(skip).limit(limit).all()
    logger.info(f"Найдено {len(tasks)} задач для пользователя {current_user['id']}")
    return tasks




@app.post("/tasks", response_model=TaskResponse, status_code=status.HTTP_201_CREATED)
async def create_task(
    task: TaskCreate,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    logger.info(f"Создание новой задачи для пользователя {current_user['id']}: '{task.name}'")
    try:
        get_or_create_user(db, current_user["id"])
        db_task = Task(
            name=task.name,
            description=task.description,
            user_id=current_user["id"],
            is_completed=False
        )
        
        db.add(db_task)
        db.commit()
        db.refresh(db_task)
        logger.info(f"Задача создана с ID={db_task.id}")
        
        
        loop = asyncio.get_running_loop()
        await loop.run_in_executor(
            db_executor,
            sync_split_task,
            db_task.id, db_task.name, db_task.description, db_task.user_id
        )
        
        task_with_subtasks = db.query(Task).filter(Task.id == db_task.id).first()
        
        subtasks = db.query(SubTask).filter(SubTask.task_id == db_task.id).all()
        task_with_subtasks.subtasks = subtasks
        logger.info(f"Задача {db_task.id} успешно создана с {len(subtasks)} подзадачами")

        return task_with_subtasks
        
    except Exception as e:
        logger.error(f"Ошибка при создании задачи: {str(e)}")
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
    logger.info(f"Получение задачи {task_id} для пользователя {current_user['id']}")
    task = db.query(Task).filter(
        Task.id == task_id,
        Task.user_id == current_user["id"]
    ).first()
    
    if not task:
        logger.warning(f"Задача {task_id} не найдена для пользователя {current_user['id']}")
        raise HTTPException(status_code=404, detail="Задача не найдена")
    
    logger.info(f"Задача {task_id} успешно получена")
    return task

@app.put("/tasks/{task_id}", response_model=TaskResponse)
def update_task(
    task_id: int,
    task_update: TaskUpdate,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    logger.info(f"Обновление задачи {task_id} для пользователя {current_user['id']}")
    task = db.query(Task).filter(
        Task.id == task_id,
        Task.user_id == current_user["id"]
    ).first()
    
    if not task:
        logger.warning(f"Задача {task_id} не найдена при обновлении")
        raise HTTPException(status_code=404, detail="Задача не найдена")
    update_data = task_update.dict(exclude_unset=True)
    for field, value in update_data.items():
        setattr(task, field, value)
    
    db.commit()
    db.refresh(task)
    logger.info(f"Задача {task_id} успешно обновлена")
    
    return task

@app.delete("/tasks/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_task(
    task_id: int,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    logger.info(f"Удаление задачи {task_id} для пользователя {current_user['id']}")
    task = db.query(Task).filter(
        Task.id == task_id,
        Task.user_id == current_user["id"]
    ).first()
    
    if not task:
        logger.warning(f"Задача {task_id} не найдена при удалении")
        raise HTTPException(status_code=404, detail="Задача не найдена")
    
    db.delete(task)
    db.commit()
    logger.info(f"Задача {task_id} успешно удалена")
    

@app.post("/tasks/{task_id}/toggle", response_model=TaskResponse)
def toggle_task_completion(
    task_id: int,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    logger.info(f"Переключение статуса выполнения задачи {task_id}")
    task = db.query(Task).filter(
        Task.id == task_id,
        Task.user_id == current_user["id"]
    ).first()
    
    if not task:
        logger.warning(f"Задача {task_id} не найдена для переключения статуса")
        raise HTTPException(status_code=404, detail="Задача не найдена")
    
    task.is_completed = not task.is_completed
    db.commit()
    db.refresh(task)
    logger.info(f"Статус задачи {task_id} изменен на {task.is_completed}")
    
    return task

@app.post("/tasks/{task_id}/split")
async def split_task(
    task_id: int,
    background_tasks: BackgroundTasks,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    logger.info(f"Ручное разделение задачи {task_id} для пользователя {current_user['id']}")
    task = db.query(Task).filter(
        Task.id == task_id,
        Task.user_id == current_user["id"]
    ).first()
    
    if not task:
        logger.warning(f"Задача {task_id} не найдена для разделения")
        raise HTTPException(status_code=404, detail="Задача не найдена")
    
    
    now = datetime.now()
    subtasks_data = [
        {
            "name": f"Анализ: {task.name[:50]}",
            "description": f"Анализ задачи: {task.description[:100]}...",
            "deadline": now + timedelta(days=1)
        },
        {
            "name": f"Разработка: {task.name[:50]}",
            "description": "Разработка решения",
            "deadline": now + timedelta(days=3)
        },
        {
            "name": f"Тестирование: {task.name[:50]}",
            "description": "Тестирование и проверка",
            "deadline": now + timedelta(days=5)
        }
    ]
    
    created = []
    for subtask_data in subtasks_data:
        subtask = SubTask(
            name=subtask_data["name"],
            description=subtask_data["description"],
            deadline=subtask_data["deadline"],
            task_id=task_id,
            is_completed=False
        )
        db.add(subtask)
        created.append(subtask)
    
    db.commit()
    logger.info(f"Создано {len(created)} подзадач для задачи {task_id}")
    
    return {
        "message": f"Создано {len(created)} подзадач",
        "task_id": task_id,
        "subtasks": [{"id": s.id, "name": s.name} for s in created]
    }

@app.get("/tasks/{task_id}/subtasks", response_model=List[SubTaskResponse])
def get_subtasks(
    task_id: int,
    skip: int = 0,
    limit: int = 100,
    completed: Optional[bool] = None,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    logger.info(f"Получение подзадач для задачи {task_id}, skip={skip}, limit={limit}, completed={completed}")
    task = db.query(Task).filter(
        Task.id == task_id,
        Task.user_id == current_user["id"]
    ).first()
    
    if not task:
        logger.warning(f"Задача {task_id} не найдена при запросе подзадач")
        raise HTTPException(status_code=404, detail="Задача не найдена")
    
    query = db.query(SubTask).filter(SubTask.task_id == task_id)
    
    if completed is not None:
        query = query.filter(SubTask.is_completed == completed)
    
    subtasks = query.offset(skip).limit(limit).all()
    logger.info(f"Найдено {len(subtasks)} подзадач для задачи {task_id}")
    return subtasks

@app.post("/tasks/{task_id}/subtasks", response_model=SubTaskResponse, status_code=status.HTTP_201_CREATED)
def create_subtask(
    task_id: int,
    subtask: SubTaskCreate,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    logger.info(f"Создание подзадачи для задачи {task_id}")
    task = db.query(Task).filter(
        Task.id == task_id,
        Task.user_id == current_user["id"]
    ).first()
    
    if not task:
        logger.warning(f"Задача {task_id} не найдена при создании подзадачи")
        raise HTTPException(status_code=404, detail="Задача не найдена")
    
    db_subtask = SubTask(
        name=subtask.name,
        description=subtask.description,
        deadline=subtask.deadline,
        task_id=task_id,
        is_completed=False
    )
    
    db.add(db_subtask)
    db.commit()
    db.refresh(db_subtask)
    logger.info(f"Подзадача создана с ID={db_subtask.id} для задачи {task_id}")
    
    return db_subtask

@app.get("/tasks/{task_id}/subtasks/{subtask_id}", response_model=SubTaskResponse)
def get_subtask(
    task_id: int,
    subtask_id: int,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    logger.info(f"Получение подзадачи {subtask_id} для задачи {task_id}")
    task = db.query(Task).filter(
        Task.id == task_id,
        Task.user_id == current_user["id"]
    ).first()
    
    if not task:
        logger.warning(f"Задача {task_id} не найдена при запросе подзадачи {subtask_id}")
        raise HTTPException(status_code=404, detail="Задача не найдена")
    
    subtask = db.query(SubTask).filter(
        SubTask.id == subtask_id,
        SubTask.task_id == task_id
    ).first()
    
    if not subtask:
        logger.warning(f"Подзадача {subtask_id} не найдена для задачи {task_id}")
        raise HTTPException(status_code=404, detail="Подзадача не найдена")
    
    logger.info(f"Подзадача {subtask_id} успешно получена")
    return subtask

@app.put("/tasks/{task_id}/subtasks/{subtask_id}", response_model=SubTaskResponse)
def update_subtask(
    task_id: int,
    subtask_id: int,
    subtask_update: SubTaskUpdate,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    logger.info(f"Обновление подзадачи {subtask_id} для задачи {task_id}")
    task = db.query(Task).filter(
        Task.id == task_id,
        Task.user_id == current_user["id"]
    ).first()
    
    if not task:
        logger.warning(f"Задача {task_id} не найдена при обновлении подзадачи {subtask_id}")
        raise HTTPException(status_code=404, detail="Задача не найдена")
    
    subtask = db.query(SubTask).filter(
        SubTask.id == subtask_id,
        SubTask.task_id == task_id
    ).first()
    
    if not subtask:
        logger.warning(f"Подзадача {subtask_id} не найдена для обновления")
        raise HTTPException(status_code=404, detail="Подзадача не найдена")

    update_data = subtask_update.dict(exclude_unset=True)
    for field, value in update_data.items():
        setattr(subtask, field, value)
    
    db.commit()
    db.refresh(subtask)
    logger.info(f"Подзадача {subtask_id} успешно обновлена")
    
    return subtask

@app.delete("/tasks/{task_id}/subtasks/{subtask_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_subtask(
    task_id: int,
    subtask_id: int,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    logger.info(f"Удаление подзадачи {subtask_id} для задачи {task_id}")
    task = db.query(Task).filter(
        Task.id == task_id,
        Task.user_id == current_user["id"]
    ).first()
    
    if not task:
        logger.warning(f"Задача {task_id} не найдена при удалении подзадачи {subtask_id}")
        raise HTTPException(status_code=404, detail="Задача не найдена")
    
    subtask = db.query(SubTask).filter(
        SubTask.id == subtask_id,
        SubTask.task_id == task_id
    ).first()
    
    if not subtask:
        logger.warning(f"Подзадача {subtask_id} не найдена для удаления")
        raise HTTPException(status_code=404, detail="Подзадача не найдена")
    
    db.delete(subtask)
    db.commit()
    logger.info(f"Подзадача {subtask_id} успешно удалена")

@app.post("/tasks/{task_id}/subtasks/{subtask_id}/toggle", response_model=SubTaskResponse)
def toggle_subtask_completion(
    task_id: int,
    subtask_id: int,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    logger.info(f"Переключение статуса выполнения подзадачи {subtask_id} для задачи {task_id}")
    task = db.query(Task).filter(
        Task.id == task_id,
        Task.user_id == current_user["id"]
    ).first()
    
    if not task:
        logger.warning(f"Задача {task_id} не найдена при переключении подзадачи {subtask_id}")
        raise HTTPException(status_code=404, detail="Задача не найдена")
    
    subtask = db.query(SubTask).filter(
        SubTask.id == subtask_id,
        SubTask.task_id == task_id
    ).first()
    
    if not subtask:
        logger.warning(f"Подзадача {subtask_id} не найдена для переключения статуса")
        raise HTTPException(status_code=404, detail="Подзадача не найдена")
    
    subtask.is_completed = not subtask.is_completed
    db.commit()
    db.refresh(subtask)
    logger.info(f"Статус подзадачи {subtask_id} изменен на {subtask.is_completed}")
    
    return subtask


@app.get("/users/me", response_model=UserResponse)
def get_current_user_info(current_user: dict = Depends(get_current_user)):
    logger.info(f"Получение информации о текущем пользователе ID={current_user['id']}")
    return current_user

if __name__ == "__main__":
    import uvicorn
    
    logger.info(f"Запуск сервера на порту {settings.port}")
    uvicorn.run(
        app,
        host="0.0.0.0",
        port=settings.port,
        reload=False,
        log_level="info"
    )