from sqlalchemy import create_engine, Column, Integer, String, BigInteger, DateTime, Boolean
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.sql import func
from sqlalchemy.orm import sessionmaker
import os
from dotenv import load_dotenv

load_dotenv()

# Подключение к БД
DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://taskuser:taskpassword@localhost:5433/taskdb")

try:
    engine = create_engine(DATABASE_URL, pool_pre_ping=True, echo=False)
    print(f"✅ Подключение к БД установлено")
except Exception as e:
    print(f"❌ Ошибка подключения к БД: {e}")
    engine = None

Base = declarative_base()
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

class User(Base):
    """Модель пользователя"""
    __tablename__ = "users"
    
    id = Column(BigInteger, primary_key=True, index=True, autoincrement=True)
    username = Column(String(100), nullable=False)
    login = Column(String(100), unique=True, nullable=False, index=True)
    password_hash = Column(String(500), nullable=False)  # Увеличиваем для хранения хеша:соли
    telegram_id = Column(BigInteger, unique=True, nullable=True)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())
    
    def __repr__(self):
        return f"<User(id={self.id}, username='{self.username}', login='{self.login}')>"

def init_db():
    """Создание таблиц в базе данных"""
    if engine:
        Base.metadata.create_all(bind=engine)
        print("✅ Таблицы созданы/проверены")

def get_db():
    """Генератор сессий БД"""
    if engine is None:
        raise Exception("Нет подключения к БД")
    
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()