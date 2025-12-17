from security import *
from models import get_db, User
from datetime import datetime
from sqlalchemy.orm import Session
from fastapi import HTTPException, Depends, APIRouter
from fastapi.security import HTTPBearer
from schemas import *

router = APIRouter()
security = HTTPBearer()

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




@router.post("/register", response_model=TokenResponse)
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

@router.post("/login", response_model=TokenResponse)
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



@router.post("/verify")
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



@router.get("/verify_token", response_model=dict)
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

# @app.get("/me", response_model=UserResponse)
# def get_current_user_info(current_user: User = Depends(get_current_user)):
#     print("LDJDFJ")


#     return current_user



@router.get("/users", response_model=list[UserResponse])
def get_users(
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):

    users = db.query(User).filter(User.is_active == True).offset(skip).limit(limit).all()
    return users