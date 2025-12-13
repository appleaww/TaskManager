from fastapi import FastAPI, HTTPException, Depends
from fastapi.security import HTTPBearer
from pydantic import BaseModel, Field
from datetime import datetime, timedelta
from typing import Optional
from jose import JWTError, jwt
from sqlalchemy.orm import Session
import hashlib  # Используем SHA256 вместо bcrypt для простоты
import secrets
import os
from dotenv import load_dotenv

# Импортируем модели и БД
from models import get_db, User, init_db

# Загружаем переменные окружения
load_dotenv()

# Конфигурация
SECRET_KEY = os.getenv("SECRET_KEY", "super-secret-key-change-in-production")
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 30

# Инициализация
app = FastAPI(title="Auth Service", version="1.0.0")
security = HTTPBearer()

# Схемы Pydantic
class UserCreate(BaseModel):
    username: str = Field(..., min_length=2, max_length=50)
    login: str = Field(..., min_length=3, max_length=100)
    password: str = Field(..., min_length=6, max_length=100)
    telegram_id: Optional[int] = None

class UserLogin(BaseModel):
    login: str
    password: str

class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"

class UserResponse(BaseModel):
    id: int
    username: str
    login: str
    is_active: bool
    created_at: datetime
    
    class Config:
        from_attributes = True

# Утилиты с SHA256 (без ограничений длины)
def hash_password(password: str) -> str:
    """Хеширование пароля с SHA256 + соль"""
    # Генерируем соль
    salt = secrets.token_hex(16)
    # Хешируем пароль + соль
    hashed = hashlib.sha256(f"{password}{salt}".encode()).hexdigest()
    # Возвращаем в формате: хеш:соль
    return f"{hashed}:{salt}"

def verify_password(plain_password: str, stored_hash: str) -> bool:
    """Проверка пароля"""
    if ":" not in stored_hash:
        return False
    
    stored_hashed_password, salt = stored_hash.split(":", 1)
    # Хешируем введенный пароль с той же солью
    hashed_input = hashlib.sha256(f"{plain_password}{salt}".encode()).hexdigest()
    
    # Сравниваем безопасно (timing-safe)
    return secrets.compare_digest(hashed_input, stored_hashed_password)

def create_access_token(data: dict, expires_delta: Optional[timedelta] = None):
    """Создание JWT токена"""
    to_encode = data.copy()
    
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    
    to_encode.update({"exp": expire, "iat": datetime.utcnow()})
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt

def verify_token(token: str) -> Optional[dict]:
    """Проверка JWT токена"""
    print(str)
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        return payload
    except JWTError:
        return None

def get_current_user(token: str = Depends(security), db: Session = Depends(get_db)):
    """Получение текущего пользователя из токена"""
    payload = verify_token(token.credentials)
    if not payload:
        raise HTTPException(status_code=401, detail="Невалидный токен")
    
    user_id = payload.get("sub")
    if not user_id:
        raise HTTPException(status_code=401, detail="Токен не содержит идентификатор пользователя")
    
    user = db.query(User).filter(User.id == int(user_id)).first()
    if not user:
        raise HTTPException(status_code=404, detail="Пользователь не найден")
    
    return user

# Эндпоинты
@app.on_event("startup")
def startup():
    """Инициализация при запуске"""
    try:
        init_db()
        print(f"✅ Auth Service запущен на http://localhost:8001")
        print(f"📚 Документация: http://localhost:8001/docs")
    except Exception as e:
        print(f"❌ Ошибка инициализации: {e}")
        print("ℹ️ Проверь, что PostgreSQL запущен: docker ps | grep postgres")

@app.post("/register", response_model=TokenResponse)
def register(user_data: UserCreate, db: Session = Depends(get_db)):
    """Регистрация нового пользователя"""
    try:
        # Проверяем, существует ли пользователь
        existing_user = db.query(User).filter(User.login == user_data.login).first()
        
        if existing_user:
            raise HTTPException(status_code=400, detail="Логин уже занят")
        
        # Если указан telegram_id, проверяем что он уникален
        if user_data.telegram_id:
            existing_tg = db.query(User).filter(User.telegram_id == user_data.telegram_id).first()
            if existing_tg:
                raise HTTPException(status_code=400, detail="Telegram ID уже используется")
        
        # Хешируем пароль
        hashed_password = hash_password(user_data.password)
        
        # Создаем пользователя
        db_user = User(
            username=user_data.username,
            login=user_data.login,
            password_hash=hashed_password,
            telegram_id=user_data.telegram_id,
            is_active=True
        )
        
        db.add(db_user)
        db.commit()
        db.refresh(db_user)
        
        # Создаем токен
        access_token = create_access_token(
            data={
                "sub": str(db_user.id), 
                "login": db_user.login, 
                "username": db_user.username,
                "type": "access"
            }
        )
        
        return {
            "access_token": access_token,
            "token_type": "bearer"
        }
        
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Ошибка сервера: {str(e)}")

@app.post("/login", response_model=TokenResponse)
def login(credentials: UserLogin, db: Session = Depends(get_db)):
    """Аутентификация пользователя"""
    try:
        # Ищем пользователя
        user = db.query(User).filter(User.login == credentials.login).first()
        
        if not user:
            raise HTTPException(status_code=401, detail="Неверный логин или пароль")
        
        if not user.is_active:
            raise HTTPException(status_code=401, detail="Пользователь неактивен")
        
        # Проверяем пароль
        if not verify_password(credentials.password, user.password_hash):
            raise HTTPException(status_code=401, detail="Неверный логин или пароль")
        
        # Создаем токен
        access_token = create_access_token(
            data={
                "sub": str(user.id), 
                "login": user.login, 
                "username": user.username,
                "type": "access"
            }
        )
        
        return {
            "access_token": access_token,
            "token_type": "bearer"
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ошибка сервера: {str(e)}")

@app.post("/verify")
def verify_token_endpoint(token: str):
    """Проверка валидности токена"""
    print(str)
    payload = verify_token(token)
    if not payload:
        raise HTTPException(status_code=401, detail="Невалидный токен")
    
    # Проверяем тип токена
    if payload.get("type") != "access":
        raise HTTPException(status_code=401, detail="Неверный тип токена")
    
    return {
        "valid": True,
        "user_id": payload.get("sub"),
        "login": payload.get("login"),
        "username": payload.get("username"),
        "expires": datetime.fromtimestamp(payload.get("exp")).isoformat() if payload.get("exp") else None
    }

@app.get("/me", response_model=UserResponse)
def get_current_user_info(current_user: User = Depends(get_current_user)):
    """Получение информации о текущем пользователе"""
    return current_user

@app.get("/health")
def health_check(db: Session = Depends(get_db)):
    """Проверка работоспособности сервиса и БД"""
    try:
        # Проверяем подключение к БД
        db.execute("SELECT 1")
        
        # Считаем пользователей
        user_count = db.query(User).count()
        
        return {
            "status": "healthy",
            "service": "auth",
            "database": "connected",
            "users_count": user_count,
            "timestamp": datetime.now().isoformat()
        }
    except Exception as e:
        return {
            "status": "unhealthy",
            "service": "auth",
            "database": f"error: {str(e)}",
            "timestamp": datetime.now().isoformat()
        }

@app.get("/users", response_model=list[UserResponse])
def get_users(
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Получение списка пользователей"""
    users = db.query(User).filter(User.is_active == True).offset(skip).limit(limit).all()
    return users

# Запуск приложения
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8001, reload=True)