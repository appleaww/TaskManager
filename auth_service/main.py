from fastapi import FastAPI
from schemas import *
from config import settings
from models import init_db
from routers import router
app = FastAPI(title="Auth Service", version="1.0.0")
app.include_router(router)

@app.on_event("startup")
def startup():
    try:
        init_db()
        print(f"Auth Service запущен")
    except Exception as e:
        print(f"Ошибка инициализации: {e}")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host=settings.host, port=settings.port, reload=False)