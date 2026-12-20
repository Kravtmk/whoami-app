"""Общие зависимости: текущий пользователь и доступ к данным членов семьи."""

from typing import Annotated

from fastapi import Depends, HTTPException, Query, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from .db import get_session
from .models import User
from .security import decode_token

oauth2 = OAuth2PasswordBearer(tokenUrl="/auth/login")

DB = Annotated[Session, Depends(get_session)]


def current_user(db: DB, token: Annotated[str, Depends(oauth2)]) -> User:
    user_id = decode_token(token)
    user = db.get(User, user_id) if user_id else None
    if user is None:
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED,
            "Неверный или просроченный токен",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user


CurrentUser = Annotated[User, Depends(current_user)]


def viewed_user(
    db: DB,
    me: CurrentUser,
    user_id: Annotated[int | None, Query(description="Член семьи; по умолчанию ты")] = None,
) -> User:
    """Чужие данные можно только читать и только внутри своей семьи."""
    if user_id is None or user_id == me.id:
        return me
    other = db.get(User, user_id)
    if other is None or other.household_id != me.household_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Пользователь не найден")
    return other


ViewedUser = Annotated[User, Depends(viewed_user)]
