import logging
from security import *
from models import get_db, User
from datetime import datetime
from sqlalchemy.orm import Session
from fastapi import HTTPException, Depends, APIRouter
from fastapi.security import HTTPBearer
from schemas import *

logger = logging.getLogger(__name__)

router = APIRouter()
security = HTTPBearer()

def get_current_user(token: str = Depends(security), db: Session = Depends(get_db)):
    payload = verify_token(token.credentials)
    if not payload:
        logger.error("Невалидный токен при попытке аутентификации")
        raise HTTPException(status_code=401, detail="Невалидный токен")
    
    user_id = payload.get("sub")
    if not user_id:
        logger.error("Токен не содержит идентификатор пользователя")
        raise HTTPException(status_code=401, detail="Токен не содержит идентификатор пользователя")
    
    user = db.query(User).filter(User.id == int(user_id)).first()
    if not user:
        logger.error(f"Пользователь с ID {user_id} не найден в БД")
        raise HTTPException(status_code=404, detail="Пользователь не найден")
    
    logger.info(f"Пользователь {user.username} успешно аутентифицирован")
    return user

@router.post("/register", response_model=TokenResponse)
def register(user_data: UserCreate, db: Session = Depends(get_db)):
    try:
        logger.info(f"Начало регистрации пользователя с логином: {user_data.login}")
        
        existing_user = db.query(User).filter(User.login == user_data.login).count()
        
        if existing_user != 0:
            logger.info(f"Попытка регистрации с занятым логином: {user_data.login}")
            raise HTTPException(status_code=400, detail="Логин уже занят")
        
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
        
        logger.info(f"Пользователь {user_data.username} успешно зарегистрирован с ID {db_user.id}")
        return {
            "access_token": access_token,
            "token_type": "bearer"
        }
        
    except HTTPException as e:
        db.rollback()
        logger.error(f"Ошибка регистрации: {e.detail}")
        raise HTTPException(status_code=e.status_code, detail="Ошибка: " + e.detail)
    except Exception as e:
        db.rollback()
        logger.error(f"Ошибка сервера при регистрации: {e}")
        raise HTTPException(status_code=500, detail="Ошибка сервера: " + str(e))

@router.post("/login", response_model=TokenResponse)
def login(credentials: UserLogin, db: Session = Depends(get_db)):
    try:
        logger.info(f"Попытка входа пользователя: {credentials.login}")
        
        user = db.query(User).filter(User.login == credentials.login).first()
        
        if not user:
            logger.info(f"Пользователь {credentials.login} не найден")
            raise HTTPException(status_code=401, detail="Неверный логин или пароль")
        
        if not user.is_active:
            logger.info(f"Пользователь {credentials.login} неактивен")
            raise HTTPException(status_code=401, detail="Пользователь неактивен")
        
        if not verify_password(credentials.password, user.password_hash):
            logger.info(f"Неверный пароль для пользователя {credentials.login}")
            raise HTTPException(status_code=401, detail="Неверный логин или пароль")
        
        access_token = create_access_token(
            data={
                "sub": str(user.id), 
                "login": user.login, 
                "username": user.username,
                "type": "access"
            }
        )
        
        logger.info(f"Пользователь {credentials.login} успешно вошел в систему")
        return {
            "access_token": access_token,
            "token_type": "bearer"
        }
        
    except HTTPException as e:
        logger.error(f"Ошибка входа: {e.detail}")
        raise
    except Exception as e:
        logger.error(f"Ошибка сервера при входе: {e}")
        raise HTTPException(status_code=500, detail=f"Ошибка сервера: {str(e)}")

@router.post("/verify")
def verify_token_endpoint(token_request: VerifyTokenRequest):
    token = token_request.token    
    payload = verify_token(token)
    if not payload:
        logger.error("Невалидный токен при верификации")
        raise HTTPException(status_code=401, detail="Невалидный токен")
 
    if payload.get("type") != "access":
        logger.error(f"Неверный тип токена: {payload.get('type')}")
        raise HTTPException(status_code=401, detail="Неверный тип токена")
    
    logger.info(f"Токен успешно верифицирован для пользователя {payload.get('login')}")
    return {
        "valid": True,
        "user_id": payload.get("sub"),
        "login": payload.get("login"),
        "username": payload.get("username"),
        "expires": datetime.fromtimestamp(payload.get("exp")).isoformat() if payload.get("exp") else None
    }

@router.get("/verify_token", response_model=dict)
def verify_token_get(token: str = Depends(security)):
    payload = verify_token(token.credentials)
    if not payload:
        logger.error("Невалидный токен при верификации")
        raise HTTPException(status_code=401, detail="Невалидный токен")

    if payload.get("type") != "access":
        logger.error(f"Неверный тип токена: {payload.get('type')}")
        raise HTTPException(status_code=401, detail="Неверный тип токена")

    logger.info(f"Токен успешно верифицирован для пользователя {payload.get('login')}")
    return {
        "id": int(payload.get("sub")),
        "login": payload.get("login"),
        "username": payload.get("username")
    }

@router.get("/users", response_model=list[UserResponse])
def get_users(
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    logger.info(f"Запрос списка пользователей от {current_user.username}")
    
    users = db.query(User).filter(User.is_active == True).offset(skip).limit(limit).all()
    
    logger.info(f"Возвращено {len(users)} пользователей")
    return users