import logging
from datetime import datetime
from fastapi import FastAPI
from schemas import *
from config import settings
from models import init_db
from routers import router

def setup_logging():
    logger = logging.getLogger("auth_service")
    logger.setLevel(logging.INFO)
    
    if not logger.handlers:
        formatter = logging.Formatter(
            '%(asctime)s - %(name)s - %(levelname)s - %(message)s',
            datefmt='%Y-%m-%d %H:%M:%S'
        )
        
        file_handler = logging.FileHandler('auth_service.log')
        file_handler.setLevel(logging.INFO)
        file_handler.setFormatter(formatter)
        
        console_handler = logging.StreamHandler()
        console_handler.setLevel(logging.INFO)
        console_handler.setFormatter(formatter)
        
        logger.addHandler(file_handler)
        logger.addHandler(console_handler)
    
    return logger

logger = setup_logging()

app = FastAPI(title="Auth Service", version="1.0.0")
app.include_router(router)

@app.on_event("startup")
def startup():
    try:
        logger.info("Запуск инициализации базы данных...")
        init_db()
        logger.info(f"Auth Service успешно запущен на {settings.host}:{settings.port}")
    except Exception as e:
        logger.error(f"Ошибка инициализации: {e}", exc_info=True)
        raise

if __name__ == "__main__":
    logger.info(f"Запуск приложения через uvicorn на {settings.host}:{settings.port}")
    import uvicorn
    uvicorn.run(app, host=settings.host, port=settings.port, reload=False)