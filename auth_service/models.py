import logging
from sqlalchemy import create_engine, Column, Integer, String, BigInteger, DateTime, Boolean
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.sql import func
from sqlalchemy.orm import sessionmaker
from config import settings

logger = logging.getLogger("auth_service")

DATABASE_URL = settings.database_url

try:
    logger.info(f"Попытка подключения к БД по URL: {DATABASE_URL.replace(settings.db_password, '***') if settings.db_password else DATABASE_URL}")
    engine = create_engine(DATABASE_URL, pool_pre_ping=True, echo=False)

    with engine.connect() as conn:
        logger.info("Тестовое подключение к БД выполнено успешно")
    logger.info("Подключение к БД установлено и настроено")
except Exception as e:
    logger.error(f"Ошибка подключения к БД: {e}", exc_info=True)
    logger.error(f"URL подключения: {DATABASE_URL.replace(settings.db_password, '***') if hasattr(settings, 'db_password') and settings.db_password else DATABASE_URL}")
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
        try:
            logger.info("Начало инициализации базы данных (создание таблиц)...")

            existing_tables = engine.table_names()
            logger.info(f"Существующие таблицы в БД: {existing_tables}")
            
            Base.metadata.create_all(bind=engine)
            
            created_tables = engine.table_names()
            new_tables = [table for table in created_tables if table not in existing_tables]
            
            if new_tables:
                logger.info(f"Созданы новые таблицы: {new_tables}")
            else:
                logger.info("Все таблицы уже существуют, создание не требуется")
                
            logger.info("Инициализация базы данных завершена успешно")
        except Exception as e:
            logger.error(f"Ошибка при инициализации базы данных: {e}", exc_info=True)
            raise
    else:
        logger.error("Невозможно инициализировать БД: engine не создан")

def get_db():
    if engine is None:
        logger.error("Попытка получить сессию БД при отсутствующем подключении")
        raise Exception("Нет подключения к БД")
    
    db = SessionLocal()
    try:
        logger.debug("Создана новая сессия БД")
        yield db
    except Exception as e:
        logger.error(f"Ошибка в сессии БД: {e}", exc_info=True)
        db.rollback()
        raise
    finally:
        logger.debug("Закрытие сессии БД")
        db.close()