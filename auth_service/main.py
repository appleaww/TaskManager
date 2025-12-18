import logging
import sys
from fastapi import FastAPI
from schemas import *
from config import settings
from models import init_db
from routers import router

lvl = logging.ERROR
if settings.logging_level == "INFO":
    lvl = logging.INFO

logging.basicConfig(
    level=lvl,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S',
    handlers=[
        logging.FileHandler('auth_service.log'),
        logging.StreamHandler(sys.stdout)
    ]
)

logger = logging.getLogger(__name__)

app = FastAPI(title="Auth Service", version="1.0.0")
app.include_router(router)

@app.on_event("startup")
def startup():
    try:
        logger.info("Запуск инициализации базы данных...")
        init_db()
        logger.info(f"Auth Service успешно запущен на {settings.host}:{settings.port}")
    except Exception as e:
        logger.error(f"Ошибка инициализации: {e}")
        raise

if __name__ == "__main__":
    logger.info(f"Запуск приложения через uvicorn на {settings.host}:{settings.port}")
    import uvicorn
    uvicorn.run(app, host=settings.host, port=settings.port, reload=False,log_level="info")