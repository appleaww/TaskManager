import os
import sys
import logging
from datetime import datetime, timedelta
from typing import List, Optional, Dict, Any, Generator
import json
import asyncio
from config import settings
from routers import router
from fastapi import FastAPI, HTTPException, Depends, status, BackgroundTasks
from fastapi.security import HTTPBearer
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
import httpx
from sqlalchemy import create_engine, Column, Integer, String, Text, BigInteger, DateTime, ForeignKey, Boolean, and_
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, Session, relationship
from sqlalchemy.sql import func
import uvicorn

lvl = logging.ERROR
if settings.logging_level == "INFO":
    lvl = logging.INFO

logging.basicConfig(
    level=lvl,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S',
    handlers=[
        logging.FileHandler('task_management.log'),
        logging.StreamHandler(sys.stdout)
    ]
)

logger = logging.getLogger(__name__)

app = FastAPI(
    title="Task Management",
    description="API",
    version="1.0.0"
)

app.include_router(router)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

if __name__ == "__main__":
    logger.info(f"Запуск Task Management API на порту {settings.port}")
    try:
        uvicorn.run(
            app,
            host="0.0.0.0",
            port=settings.port,
            reload=False,
            log_level="info"
        )
    except Exception as e:
        logger.error(f"Ошибка при запуске приложения: {e}")