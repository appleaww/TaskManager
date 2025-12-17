import logging
from security import *
from models import get_db, User
from datetime import datetime
from sqlalchemy.orm import Session
from fastapi import HTTPException, Depends, APIRouter
from fastapi.security import HTTPBearer
from schemas import *

logger = logging.getLogger("auth_service")

router = APIRouter()
security = HTTPBearer()

def get_current_user(token: str = Depends(security), db: Session = Depends(get_db)):
    try:
        logger.info(f"Проверка токена аутентификации")
        payload = verify_token(token.credentials)
        if not payload:
            logger.warning("Попытка аутентификации с невалидным токеном")
            raise HTTPException(status_code=401, detail="Невалидный токен")
        
        user_id = payload.get("sub")
        if not user_id:
            logger.warning("Токен не содержит идентификатор пользователя")
            raise HTTPException(status_code=401, detail="Токен не содержит идентификатор пользователя")
        
        logger.info(f"Поиск пользователя с ID: {user_id}")
        user = db.query(User).filter(User.id == int(user_id)).first()
        if not user:
            logger.warning(f"Пользователь с ID {user_id} не найден в базе данных")
            raise HTTPException(status_code=404, detail="Пользователь не найден")
        
        logger.info(f"Пользователь {user.username} ({user.login}) успешно аутентифицирован")
        return user
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Ошибка при проверке текущего пользователя: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Ошибка сервера при аутентификации")

@router.post("/register", response_model=TokenResponse)
def register(user_data: UserCreate, db: Session = Depends(get_db)):
    try:
        logger.info(f"Попытка регистрации пользователя с логином: {user_data.login}")
        
        existing_user = db.query(User).filter(User.login == user_data.login).count()
        logger.debug(f"Найдено пользователей с логином {user_data.login}: {existing_user}")
        
        if existing_user != 0:
            logger.warning(f"Попытка регистрации с занятым логином: {user_data.login}")
            raise HTTPException(status_code=400, detail="Логин уже занят")
        
        logger.info("Создание хеша пароля")
        hashed_password = hash_password(user_data.password)
        
        logger.info("Создание нового пользователя в базе данных")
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
        logger.info(f"Пользователь {db_user.username} ({db_user.login}) успешно создан с ID: {db_user.id}")

        logger.info("Создание JWT токена для нового пользователя")
        access_token = create_access_token(
            data={
                "sub": str(db_user.id), 
                "login": db_user.login, 
                "username": db_user.username,
                "type": "access"
            }
        )
        
        logger.info(f"Регистрация успешно завершена для пользователя {user_data.login}")
        return {
            "access_token": access_token,
            "token_type": "bearer"
        }
        
    except HTTPException as e:
        db.rollback()
        logger.error(f"Ошибка при регистрации пользователя {user_data.login}: {e.detail}")
        raise HTTPException(status_code=e.status_code, detail="Ошибка: " + e.detail)
    except Exception as e:
        db.rollback()
        logger.error(f"Неожиданная ошибка при регистрации пользователя {user_data.login}: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Ошибка сервера: " + str(e))

@router.post("/login", response_model=TokenResponse)
def login(credentials: UserLogin, db: Session = Depends(get_db)):
    try:
        logger.info(f"Попытка входа пользователя с логином: {credentials.login}")
        
        user = db.query(User).filter(User.login == credentials.login).first()
        
        if not user:
            logger.warning(f"Попытка входа с несуществующим логином: {credentials.login}")
            raise HTTPException(status_code=401, detail="Неверный логин или пароль")
        
        if not user.is_active:
            logger.warning(f"Попытка входа неактивного пользователя: {credentials.login}")
            raise HTTPException(status_code=401, detail="Пользователь неактивен")
        
        logger.info(f"Проверка пароля для пользователя: {credentials.login}")
        if not verify_password(credentials.password, user.password_hash):
            logger.warning(f"Неверный пароль для пользователя: {credentials.login}")
            raise HTTPException(status_code=401, detail="Неверный логин или пароль")
        
        logger.info(f"Создание JWT токена для пользователя: {credentials.login}")
        access_token = create_access_token(
            data={
                "sub": str(user.id), 
                "login": user.login, 
                "username": user.username,
                "type": "access"
            }
        )
        
        logger.info(f"Успешный вход пользователя: {credentials.login}")
        return {
            "access_token": access_token,
            "token_type": "bearer"
        }
        
    except HTTPException as e:
        logger.error(f"Ошибка входа для пользователя {credentials.login}: {e.detail}")
        raise
    except Exception as e:
        logger.error(f"Неожиданная ошибка при входе пользователя {credentials.login}: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Ошибка сервера: {str(e)}")

@router.post("/verify")
def verify_token_endpoint(token_request: VerifyTokenRequest):
    try:
        logger.info("Запрос на верификацию токена через эндпоинт /verify")
        
        token = token_request.token    
        payload = verify_token(token)
        if not payload:
            logger.warning("Верификация токена не удалась: невалидный токен")
            raise HTTPException(status_code=401, detail="Невалидный токен")
        
        if payload.get("type") != "access":
            logger.warning(f"Неверный тип токена: {payload.get('type')}")
            raise HTTPException(status_code=401, detail="Неверный тип токена")
        
        user_id = payload.get("sub")
        logger.info(f"Токен успешно верифицирован для пользователя с ID: {user_id}")
        
        return {
            "valid": True,
            "user_id": user_id,
            "login": payload.get("login"),
            "username": payload.get("username"),
            "expires": datetime.fromtimestamp(payload.get("exp")).isoformat() if payload.get("exp") else None
        }
    except HTTPException as e:
        logger.error(f"Ошибка верификации токена: {e.detail}")
        raise
    except Exception as e:
        logger.error(f"Неожиданная ошибка при верификации токена: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Ошибка сервера: {str(e)}")

@router.get("/verify_token", response_model=dict)
def verify_token_get(token: str = Depends(security)):
    try:
        logger.info("Запрос на верификацию токена через эндпоинт /verify_token")
        
        payload = verify_token(token.credentials)
        if not payload:
            logger.warning("Верификация токена не удалась: невалидный токен")
            raise HTTPException(status_code=401, detail="Невалидный токен")

        if payload.get("type") != "access":
            logger.warning(f"Неверный тип токена: {payload.get('type')}")
            raise HTTPException(status_code=401, detail="Неверный тип токена")

        user_id = payload.get("sub")
        logger.info(f"Токен успешно верифицирован для пользователя с ID: {user_id}")
        
        return {
            "id": int(payload.get("sub")),
            "login": payload.get("login"),
            "username": payload.get("username")
        }
    except HTTPException as e:
        logger.error(f"Ошибка верификации токена: {e.detail}")
        raise
    except Exception as e:
        logger.error(f"Неожиданная ошибка при верификации токена: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Ошибка сервера: {str(e)}")


@router.get("/users", response_model=list[UserResponse])
def get_users(
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    try:
        logger.info(f"Запрос списка пользователей от {current_user.username}. skip={skip}, limit={limit}")
        
        users = db.query(User).filter(User.is_active == True).offset(skip).limit(limit).all()
        logger.info(f"Найдено {len(users)} активных пользователей")
        
        return users
    except HTTPException as e:
        logger.error(f"Ошибка при получении списка пользователей: {e.detail}")
        raise
    except Exception as e:
        logger.error(f"Неожиданная ошибка при получении списка пользователей: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Ошибка сервера: {str(e)}")