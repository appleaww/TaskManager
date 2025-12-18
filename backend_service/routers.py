import logging
from concurrent.futures import ThreadPoolExecutor
import os
import sys
from datetime import datetime, timedelta
from typing import List, Optional, Dict, Any, Generator
import json
import asyncio
from config import settings
from models import *
from fastapi import FastAPI, HTTPException, Depends, status, BackgroundTasks, APIRouter
from fastapi.security import HTTPBearer
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
import httpx
from shemas import *

from sqlalchemy import create_engine, Column, Integer, String, Text, BigInteger, DateTime, ForeignKey, Boolean, and_
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, Session, relationship
from sqlalchemy.sql import func

logger = logging.getLogger(__name__)

router = APIRouter()

AUTH_SERVICE_URL = settings.auth_service_url

db_executor = ThreadPoolExecutor(max_workers=10)


def sync_split_task(task_id: int, task_name: str, task_description: str, user_id: int):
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
        logger.info(f"Отправка задачи на разделение: task_id={task_id}, user_id={user_id}")
        response = httpx.post(
            settings.task_splitter_service_url + "/split",
            json=task_data,
            headers={"Content-Type": "application/json"},
            timeout=60.0
        )
        
        if response.status_code == 200:
            result = response.json()
            logger.info(f"Успешный ответ от сервиса разделения задач: {len(result.get('subtasks', []))} подзадач")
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
            
            db.commit()
            logger.info(f"Подзадачи успешно созданы для задачи {task_id}")
            return True
        else:
            logger.error(f"Ошибка сервиса разделения задач: {response.status_code}")
            raise Exception(f"Split service error: {response.status_code}")
            
    except Exception as e:
        logger.error(f"Ошибка при разделении задачи {task_id}: {e}")
        raise   
    finally:
        db.close()




async def get_current_user(
    token: str = Depends(HTTPBearer())
) -> Dict[str, Any]:
    try:
        logger.info("Проверка токена пользователя")
        async with httpx.AsyncClient() as client:
            response = await client.post(
                f"{AUTH_SERVICE_URL}/verify",
                json={"token": token.credentials},
                timeout=10.0
            )
            
            if response.status_code != 200:
                logger.error("Невалидный токен")
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Невалидный токен"
                )
            
            data = response.json()
            if not data.get("valid"):
                logger.error("Токен невалиден")
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Токен невалиден"
                )
            
            logger.info(f"Пользователь {data.get('login')} успешно аутентифицирован")
            return {
                "id": int(data["user_id"]),
                "username": data["username"],
                "login": data["login"]
            }
            
    except httpx.RequestError:
        logger.error("Сервис аутентификации недоступен")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Сервис аутентификации недоступен"
        )

def get_or_create_user(db: Session, user_id: int) -> User:
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        logger.info(f"Создание нового пользователя с ID {user_id}")
        user = User(id=user_id)
        db.add(user)
        db.commit()
        db.refresh(user)
    return user


@router.get("/")
def root():
    """Корневой эндпоинт"""
    logger.info("Запрос корневого эндпоинта")
    return {
        "message": "Task Management Backend API",
        "version": "1.0.0",
        "docs": "/docs",
        "health": "/health"
    }

@router.get("/health")
def health_check(db: Session = Depends(get_db)):
    try:
        logger.info("Запрос health check")
        db.execute("SELECT 1")
        task_count = db.query(Task).count()
        user_count = db.query(User).count()
        
        logger.info(f"Health check успешен: tasks_count={task_count}, users_count={user_count}")
        return {
            "status": "healthy",
            "service": "backend",
            "database": "connected",
            "tasks_count": task_count,
            "users_count": user_count,
            "timestamp": datetime.now().isoformat()
        }
    except Exception as e:
        logger.error(f"Ошибка health check: {e}")
        return {
            "status": "unhealthy",
            "service": "backend",
            "database": f"error: {str(e)}",
            "timestamp": datetime.now().isoformat()
        }


@router.get("/tasks", response_model=List[TaskResponse])
def get_tasks(
    skip: int = 0,
    limit: int = 100,
    completed: Optional[bool] = None,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    logger.info(f"Запрос списка задач пользователя {current_user['id']}, skip={skip}, limit={limit}, completed={completed}")
    query = db.query(Task).filter(Task.user_id == current_user["id"])
    
    if completed is not None:
        query = query.filter(Task.is_completed == completed)
    
    tasks = query.offset(skip).limit(limit).all()
    logger.info(f"Найдено {len(tasks)} задач")
    return tasks




@router.post("/tasks", response_model=TaskResponse, status_code=status.HTTP_201_CREATED)
async def create_task(
    task: TaskCreate,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    try:
        logger.info(f"Создание задачи для пользователя {current_user['id']}: {task.name}")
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
        logger.info(f"Задача создана с ID {db_task.id}")
        
        
        loop = asyncio.get_running_loop()

       
        try:
            logger.info(f"Запуск разделения задачи {db_task.id} в отдельном потоке")
            await loop.run_in_executor(db_executor,sync_split_task,db_task.id, db_task.name, db_task.description, db_task.user_id)
            # sync_split_task(db_task.id, db_task.name, db_task.description, db_task.user_id)     
            task_with_subtasks = db.query(Task).filter(Task.id == db_task.id).first()       
            subtasks = db.query(SubTask).filter(SubTask.task_id == db_task.id).all()
            task_with_subtasks.subtasks = subtasks
            logger.info(f"Задача {db_task.id} успешно создана с подзадачами")
            return task_with_subtasks
        except:
            logger.error("EZXFDKFLDJFLDKAF")
            taska = db.query(Task).filter(Task.id == db_task.id).first()
            db.delete(taska)
            db.commit()
            logger.error(f"Задача {db_task.id} удалена из-за ошибки разделения")
            raise
        
    except Exception as e:
        db.rollback()
        logger.error(f"Ошибка создания задачи: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Ошибка создания задачи: {str(e)}"
        )
    

@router.get("/tasks/{task_id}", response_model=TaskResponse)
def get_task(
    task_id: int,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    logger.info(f"Запрос задачи {task_id} пользователем {current_user['id']}")
    task = db.query(Task).filter(
        Task.id == task_id,
        Task.user_id == current_user["id"]
    ).first()
    
    if not task:
        logger.error(f"Задача {task_id} не найдена для пользователя {current_user['id']}")
        raise HTTPException(status_code=404, detail="Задача не найдена")
    
    logger.info(f"Задача {task_id} найдена")
    return task

@router.put("/tasks/{task_id}", response_model=TaskResponse)
def task(
     task_id: int,
     task_update: TaskUpdate,
     current_user: dict = Depends(get_current_user),
     db: Session = Depends(get_db)
 ):
    logger.info(f"Обновление задачи {task_id} пользователем {current_user['id']}")
    task = db.query(Task).filter(
         Task.id == task_id,
         Task.user_id == current_user["id"]
     ).first()
    
    if not task:
        logger.error(f"Задача {task_id} не найдена для обновления")
        raise HTTPException(status_code=404, detail="Задача не найдена")
    
    update_data = task_update.dict(exclude_unset=True)
    for field, value in update_data.items():
         setattr(task, field, value)
    
    db.commit()
    db.refresh(task)
    logger.info(f"Задача {task_id} успешно обновлена")
    
    return task

@router.delete("/tasks/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_task(
    task_id: int,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    logger.info(f"Удаление задачи {task_id} пользователем {current_user['id']}")
    task = db.query(Task).filter(
        Task.id == task_id,
        Task.user_id == current_user["id"]
    ).first()
    
    if not task:
        logger.error(f"Задача {task_id} не найдена для удаления")
        raise HTTPException(status_code=404, detail="Задача не найдена")
    
    db.delete(task)
    db.commit()
    logger.info(f"Задача {task_id} успешно удалена")
    

@router.post("/tasks/{task_id}/toggle", response_model=TaskResponse)
def toggle_task_completion(
    task_id: int,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    logger.info(f"Переключение статуса задачи {task_id}")
    task = db.query(Task).filter(
        Task.id == task_id,
        Task.user_id == current_user["id"]
    ).first()
    
    if not task:
        logger.error(f"Задача {task_id} не найдена для переключения статуса")
        raise HTTPException(status_code=404, detail="Задача не найдена")
    
    task.is_completed = not task.is_completed
    db.commit()
    db.refresh(task)
    logger.info(f"Статус задачи {task_id} изменен на {task.is_completed}")
    
    return task


@router.get("/tasks/{task_id}/subtasks", response_model=List[SubTaskResponse])
def get_subtasks(
    task_id: int,
    # skip: int = 0,
    # limit: int = 100,
    completed: Optional[bool] = None,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    logger.info(f"Запрос подзадач для задачи {task_id}, completed={completed}")
    task = db.query(Task).filter(
        Task.id == task_id,
        Task.user_id == current_user["id"]
    ).first()
    
    if not task:
        logger.error(f"Задача {task_id} не найдена при запросе подзадач")
        raise HTTPException(status_code=404, detail="Задача не найдена")
    
    query = db.query(SubTask).filter(SubTask.task_id == task_id)
    
    if completed is not None:
        query = query.filter(SubTask.is_completed == completed)
    
    # subtasks = query.offset(skip).limit(limit).all()
    subtasks = query.all()
    logger.info(f"Найдено {len(subtasks)} подзадач для задачи {task_id}")
    return subtasks


@router.get("/tasks/{task_id}/subtasks/{subtask_id}", response_model=SubTaskResponse)
def get_subtask(
    task_id: int,
    subtask_id: int,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    logger.info(f"Запрос подзадачи {subtask_id} задачи {task_id}")
    task = db.query(Task).filter(
        Task.id == task_id,
        Task.user_id == current_user["id"]
    ).first()
    
    if not task:
        logger.error(f"Задача {task_id} не найдена при запросе подзадачи {subtask_id}")
        raise HTTPException(status_code=404, detail="Задача не найдена")
    
    subtask = db.query(SubTask).filter(
        SubTask.id == subtask_id,
        SubTask.task_id == task_id
    ).first()
    
    if not subtask:
        logger.error(f"Подзадача {subtask_id} не найдена в задаче {task_id}")
        raise HTTPException(status_code=404, detail="Подзадача не найдена")
    
    logger.info(f"Подзадача {subtask_id} найдена")
    return subtask



@router.delete("/tasks/{task_id}/subtasks/{subtask_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_subtask(
    task_id: int,
    subtask_id: int,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    logger.info(f"Удаление подзадачи {subtask_id} из задачи {task_id}")
    task = db.query(Task).filter(
        Task.id == task_id,
        Task.user_id == current_user["id"]
    ).first()
    
    if not task:
        logger.error(f"Задача {task_id} не найдена для удаления подзадачи {subtask_id}")
        raise HTTPException(status_code=404, detail="Задача не найдена")
    
    subtask = db.query(SubTask).filter(
        SubTask.id == subtask_id,
        SubTask.task_id == task_id
    ).first()
    
    if not subtask:
        logger.error(f"Подзадача {subtask_id} не найдена для удаления")
        raise HTTPException(status_code=404, detail="Подзадача не найдена")
    
    db.delete(subtask)
    db.commit()
    logger.info(f"Подзадача {subtask_id} успешно удалена")




@router.post("/tasks/{task_id}/subtasks/{subtask_id}/toggle", response_model=SubTaskResponse)
def toggle_subtask_completion(
    task_id: int,
    subtask_id: int,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    logger.info(f"Переключение статуса подзадачи {subtask_id} задачи {task_id}")
    task = db.query(Task).filter(
        Task.id == task_id,
        Task.user_id == current_user["id"]
    ).first()
    
    if not task:
        logger.error(f"Задача {task_id} не найдена для переключения статуса подзадачи {subtask_id}")
        raise HTTPException(status_code=404, detail="Задача не найдена")
    
    subtask = db.query(SubTask).filter(
        SubTask.id == subtask_id,
        SubTask.task_id == task_id
    ).first()
    
    if not subtask:
        logger.error(f"Подзадача {subtask_id} не найдена для переключения статуса")
        raise HTTPException(status_code=404, detail="Подзадача не найдена")
    
    subtask.is_completed = not subtask.is_completed
    db.commit()
    db.refresh(subtask)
    logger.info(f"Статус подзадачи {subtask_id} изменен на {subtask.is_completed}")
    
    return subtask