import logging
from sqlalchemy import create_engine, Column, Integer, String, BigInteger, DateTime, Boolean
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.sql import func
from sqlalchemy.orm import sessionmaker
from config import settings

logger = logging.getLogger(__name__)

DATABASE_URL = settings.database_url

try:
    engine = create_engine(DATABASE_URL, pool_pre_ping=True, echo=False)
    logger.info("Подключение к БД установлено")
except Exception as e:
    logger.error(f"Ошибка подключения к БД: {e}")
    engine = None

Base = declarative_base()
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

class User(Base):
    __tablename__ = "users"
    
    id = Column(BigInteger, primary_key=True, index=True, autoincrement=True)
    username = Column(String(100), nullable=False)
    login = Column(String(100), unique=True, nullable=False, index=True)
    password_hash = Column(String(500), nullable=False)
    telegram_id = Column(BigInteger, unique=True, nullable=True)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())
    
    def __repr__(self):
        return f"User(id={self.id}, username='{self.username}', login='{self.login}')"

def init_db():
    if engine:
        logger.info("Инициализация базы данных: создание таблиц")
        Base.metadata.create_all(bind=engine)
        logger.info("Инициализация базы данных завершена")
    else:
        logger.error("Невозможно инициализировать БД: нет подключения к БД")

def get_db():
    if engine is None:
        logger.error("Попытка получить сессию БД без подключения")
        raise Exception("Нет подключения к БД")
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()