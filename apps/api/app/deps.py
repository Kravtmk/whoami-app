"""Общие зависимости: текущий пользователь и доступ к данным членов семьи."""

from typing import Annotated

from fastapi import Depends, Query, Request, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from .db import get_session
from .i18n import Problem
from .models import User
from .security import decode_token, verify_password

oauth2 = OAuth2PasswordBearer(tokenUrl="/auth/login")

DB = Annotated[Session, Depends(get_session)]


def current_user(request: Request, db: DB, token: Annotated[str, Depends(oauth2)]) -> User:
    data = decode_token(token)
    user = db.get(User, data.user_id) if data else None
    # токен бота и Mini App живёт, только пока привязан тот же Telegram:
    # после отвязки доступ пропадает сразу
    if user and data.telegram_id is not None and data.telegram_id != user.telegram_id:
        user = None
    # после смены пароля все прежние токены недействительны
    if user and data.version != user.token_version:
        user = None
    if user is None:
        raise Problem(
            status.HTTP_401_UNAUTHORIZED, "bad_token", headers={"WWW-Authenticate": "Bearer"}
        )
    request.state.token = data
    request.state.language = user.language  # на нём ответят обработчики ошибок
    return user


CurrentUser = Annotated[User, Depends(current_user)]


def check_password(user: User, password: str) -> None:
    """Подтвердить важное действие паролем. Не 401: по 401 сайт решил бы, что вход истёк."""
    if not verify_password(password, user.password_hash):
        raise Problem(status.HTTP_403_FORBIDDEN, "wrong_password")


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
        raise Problem(status.HTTP_404_NOT_FOUND, "user_not_found")
    return other


ViewedUser = Annotated[User, Depends(viewed_user)]
