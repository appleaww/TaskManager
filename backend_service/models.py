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


logger = logging.getLogger(__name__)

DATABASE_URL = settings.database_url

try:
    engine = create_engine(DATABASE_URL, pool_pre_ping=True, echo=False)
    logger.info("Подключение к базе данных Task Management установлено")
except Exception as e:
    logger.error(f"Ошибка подключения к базе данных: {e}")
    engine = None

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


class User(Base):
    __tablename__ = "users"
    
    id = Column(BigInteger, primary_key=True, index=True)
    tasks = relationship("Task", back_populates="user", cascade="all, delete-orphan")
    
    def __repr__(self):
        return f"User(id={self.id})"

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
    
    def __repr__(self):
        return f"Task(id={self.id}, name='{self.name}', user_id={self.user_id})"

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
    
    def __repr__(self):
        return f"SubTask(id={self.id}, name='{self.name}', task_id={self.task_id})"


if engine:
    try:
        logger.info("Начало создания таблиц базы данных...")
        Base.metadata.create_all(bind=engine)
        logger.info("Таблицы базы данных успешно созданы")
    except Exception as e:
        logger.error(f"Ошибка при создании таблиц базы данных: {e}")
        raise


def get_db() -> Generator[Session, None, None]:
    try:
        db = SessionLocal()
        logger.debug("Создана новая сессия базы данных")
        yield db
    except Exception as e:
        logger.error(f"Ошибка при создании сессии базы данных: {e}")
        raise
    finally:
        db.close()
        logger.debug("Сессия базы данных закрыта")