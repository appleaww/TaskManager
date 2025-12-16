from fastapi import FastAPI, HTTPException, Depends
from fastapi.security import HTTPBearer
from pydantic import BaseModel, Field
from datetime import datetime, timedelta
from typing import Optional
from jose import JWTError, jwt
from sqlalchemy.orm import Session
import hashlib  
import secrets
import os
from dotenv import load_dotenv
from pydantic_settings import BaseSettings
from models import get_db, User, init_db
from config import settings

SECRET_KEY = settings.secret_key
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 30


app = FastAPI(title="Auth Service", version="1.0.0")
security = HTTPBearer()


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

def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    hashed = hashlib.sha256(f"{password}{salt}".encode()).hexdigest()
    return f"{hashed}:{salt}"

def verify_password(plain_password: str, stored_hash: str) -> bool:
    if ":" not in stored_hash:
        return False
    
    stored_hashed_password, salt = stored_hash.split(":", 1)

    hashed_input = hashlib.sha256(f"{plain_password}{salt}".encode()).hexdigest()
    return secrets.compare_digest(hashed_input, stored_hashed_password)

def create_access_token(data: dict, expires_delta: Optional[timedelta] = None):
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    
    to_encode.update({"exp": expire, "iat": datetime.utcnow()})
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt

def verify_token(token: str) -> Optional[dict]:

    print(str)
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        return payload
    except JWTError:
        return None

def get_current_user(token: str = Depends(security), db: Session = Depends(get_db)):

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


@app.on_event("startup")
def startup():
    try:
        init_db()
        print(f"Auth Service запущен")
    except Exception as e:
        print(f"Ошибка инициализации: {e}")


@app.post("/register", response_model=TokenResponse)
def register(user_data: UserCreate, db: Session = Depends(get_db)):
    # print( "???")
    try:
        existing_user = db.query(User).filter(User.login == user_data.login).count()
        print(existing_user)
     
        if existing_user != 0:
            raise HTTPException(status_code=400, detail="логин уже занят")
        
        # if user_data.telegram_id:
        #     existing_tg = db.query(User).filter(User.telegram_id == user_data.telegram_id).first()
        #     if existing_tg:
        #         raise HTTPException(status_code=400, detail="Telegram ID уже используется")
        
        hashed_password = hash_password(user_data.password)
        
       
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
        
    except HTTPException as e:
        db.rollback()
        raise HTTPException(status_code=e.status_code, detail="Ошибка: " + e.detail)
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail="Ошибка сервера: " + str(e))

@app.post("/login", response_model=TokenResponse)
def login(credentials: UserLogin, db: Session = Depends(get_db)):

    try:
        user = db.query(User).filter(User.login == credentials.login).first()
        
        if not user:
            raise HTTPException(status_code=401, detail="Неверный логин или пароль")
        
        if not user.is_active:
            raise HTTPException(status_code=401, detail="Пользователь неактивен")
        
     
        if not verify_password(credentials.password, user.password_hash):
            raise HTTPException(status_code=401, detail="Неверный логин или пароль")
        
       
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

class VerifyTokenRequest(BaseModel):
    token: str

@app.post("/verify")
def verify_token_endpoint(token_request: VerifyTokenRequest):
    token = token_request.token    
    payload = verify_token(token)
    if not payload:
        raise HTTPException(status_code=401, detail="Невалидный токен")
 
    if payload.get("type") != "access":
        raise HTTPException(status_code=401, detail="Неверный тип токена")
    
    return {
        "valid": True,
        "user_id": payload.get("sub"),
        "login": payload.get("login"),
        "username": payload.get("username"),
        "expires": datetime.fromtimestamp(payload.get("exp")).isoformat() if payload.get("exp") else None
    }



@app.get("/verify_token", response_model=dict)
def verify_token_get(token: str = Depends(security)):
    payload = verify_token(token.credentials)
    if not payload:
        raise HTTPException(status_code=401, detail="Невалидный токен")

    if payload.get("type") != "access":
        raise HTTPException(status_code=401, detail="Неверный тип токена")

    return {
        "id": int(payload.get("sub")),
        "login": payload.get("login"),
        "username": payload.get("username")
    }

@app.get("/me", response_model=UserResponse)
def get_current_user_info(current_user: User = Depends(get_current_user)):
    print("LDJDFJ")


#     return current_user



@app.get("/users", response_model=list[UserResponse])
def get_users(
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):

    users = db.query(User).filter(User.is_active == True).offset(skip).limit(limit).all()
    return users

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host=settings.host, port=settings.port, reload=False)

# class TelegramRegister(BaseModel):
#     telegram_id: int
#     username: str

# class TelegramLogin(BaseModel):
#     telegram_id: int

# class TelegramBind(BaseModel):
#     login: str
#     password: str
#     telegram_id: int


# @app.post("/telegram/register")
# def telegram_register(data: TelegramRegister, db: Session = Depends(get_db)):
#     try:
#         login = f"tg_{data.telegram_id}"
        
#         existing_user = db.query(User).filter(User.telegram_id == data.telegram_id).first()
#         if existing_user:
#             raise HTTPException(status_code=400, detail="Telegram ID уже зарегистрирован")
        
#         existing_login = db.query(User).filter(User.login == login).first()
#         if existing_login:
#             raise HTTPException(status_code=400, detail="Логин уже занят")
        
#         password = str(data.telegram_id) + "_temp_pass"
#         hashed_password = hash_password(password)
        
#         db_user = User(
#             username=data.username,
#             login=login,
#             password_hash=hashed_password,
#             telegram_id=data.telegram_id,
#             is_active=True
#         )
        
#         db.add(db_user)
#         db.commit()
#         db.refresh(db_user)
        
#         access_token = create_access_token(
#             data={
#                 "sub": str(db_user.id), 
#                 "login": db_user.login, 
#                 "username": db_user.username,
#                 "type": "access"
#             }
#         )
        
#         return {
#             "access_token": access_token,
#             "token_type": "bearer",
#             "user_id": db_user.id,
#             "username": db_user.username,
#             "login": db_user.login
#         }
        
#     except Exception as e:
#         db.rollback()
#         raise HTTPException(status_code=500, detail=f"Ошибка сервера: {str(e)}")

# @app.post("/telegram/login")
# def telegram_login(data: TelegramLogin, db: Session = Depends(get_db)):
#     try:
#         user = db.query(User).filter(User.telegram_id == data.telegram_id).first()
        
#         if not user:
#             raise HTTPException(status_code=404, detail="Пользователь не найден")
        
#         if not user.is_active:
#             raise HTTPException(status_code=401, detail="Пользователь неактивен")
        
#         access_token = create_access_token(
#             data={
#                 "sub": str(user.id), 
#                 "login": user.login, 
#                 "username": user.username,
#                 "type": "access"
#             }
#         )
        
#         return {
#             "access_token": access_token,
#             "token_type": "bearer",
#             "user_id": user.id,
#             "username": user.username,
#             "login": user.login
#         }
        
#     except Exception as e:
#         raise HTTPException(status_code=500, detail=f"Ошибка сервера: {str(e)}")



# @app.post("/telegram/bind")
# def telegram_bind(data: TelegramBind, db: Session = Depends(get_db)):
#     try:
#         user = db.query(User).filter(User.login == data.login).first()
        
#         if not user:
#             raise HTTPException(status_code=404, detail="Пользователь не найден")
        
#         if not verify_password(data.password, user.password_hash):
#             raise HTTPException(status_code=401, detail="Неверный пароль")
        
#         existing_tg = db.query(User).filter(
#             User.telegram_id == data.telegram_id,
#             User.id != user.id
#         ).first()
        
#         if existing_tg:
#             raise HTTPException(status_code=400, detail="Telegram ID уже используется другим пользователем")
        
#         user.telegram_id = data.telegram_id
#         db.commit()
        
#         access_token = create_access_token(
#             data={
#                 "sub": str(user.id), 
#                 "login": user.login, 
#                 "username": user.username,
#                 "type": "access"
#             }
#         )
        
#         return {
#             "access_token": access_token,
#             "token_type": "bearer",
#             "user_id": user.id,
#             "username": user.username,
#             "login": user.login
#         }
        
#     except Exception as e:
#         db.rollback()
#         raise HTTPException(status_code=500, detail=f"Ошибка сервера: {str(e)}")



# @app.get("/health")
# def health_check(db: Session = Depends(get_db)):

#     try:

#         db.execute("SELECT 1")
        
       
#         user_count = db.query(User).count()
        
#         return {
#             "status": "healthy",
#             "service": "auth",
#             "database": "connected",
#             "users_count": user_count,
#             "timestamp": datetime.now().isoformat()
#         }
#     except Exception as e:
#         return {
#             "status": "unhealthy",
#             "service": "auth",
#             "database": f"error: {str(e)}",
#             "timestamp": datetime.now().isoformat()
#         }