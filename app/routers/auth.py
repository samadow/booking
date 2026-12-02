from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.cache import blacklist_token, is_token_blacklisted
from app.core.deps import get_access_payload
from app.core.security import REFRESH, create_access_token, create_refresh_token, decode_token
from app.database import get_db
from app.models.user import User
from app.schemas.user import RefreshRequest, TokenResponse, UserCreate, UserLogin, UserResponse
from app.services.password import hash_password, verify_password

router = APIRouter(prefix="/auth", tags=["Authentication"])


def make_tokens(user: User) -> TokenResponse:
    return TokenResponse(
        access_token=create_access_token(user.id),
        refresh_token=create_refresh_token(user.id),
    )


@router.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
def register_user(data: UserCreate, db: Session = Depends(get_db)):
    email = data.email.lower()

    if db.query(User).filter(User.email == email).first():
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Этот email уже зарегистрирован")

    user = User(
        full_name=data.full_name,
        email=email,
        hashed_password=hash_password(data.password),
        phone=data.phone,
        role=data.role,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@router.post("/login", response_model=TokenResponse)
def login_user(data: UserLogin, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == data.email.lower()).first()

    if user is None or not verify_password(data.password, user.hashed_password):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Неверный email или пароль")

    if not user.is_active:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Аккаунт деактивирован")

    return make_tokens(user)


@router.post("/refresh", response_model=TokenResponse)
def refresh_tokens(data: RefreshRequest, db: Session = Depends(get_db)):
    payload = decode_token(data.refresh_token, REFRESH)

    if is_token_blacklisted(payload["jti"]):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Refresh токен уже использован")

    user = db.get(User, int(payload["sub"]))
    if user is None or not user.is_active:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Пользователь не найден или деактивирован")

    # Ротация: старый refresh больше нельзя использовать
    blacklist_token(payload["jti"], payload["exp"])
    return make_tokens(user)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(data: RefreshRequest, access_payload: dict = Depends(get_access_payload)):
    # Отзываем текущий access токен
    blacklist_token(access_payload["jti"], access_payload["exp"])

    # И refresh токен (если он валидный)
    try:
        refresh_payload = decode_token(data.refresh_token, REFRESH)
        blacklist_token(refresh_payload["jti"], refresh_payload["exp"])
    except HTTPException:
        pass
