"""Общие зависимости: текущий пользователь и доступ к данным членов семьи."""

from typing import Annotated

from fastapi import Depends, Query, Request, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from .db import get_session
from .i18n import Problem
from .models import User
from .security import decode_token

oauth2 = OAuth2PasswordBearer(tokenUrl="/auth/login")

DB = Annotated[Session, Depends(get_session)]


def current_user(request: Request, db: DB, token: Annotated[str, Depends(oauth2)]) -> User:
    data = decode_token(token)
    user = db.get(User, data.user_id) if data else None
    # токен бота живёт, только пока привязан тот же Telegram: после отвязки доступ пропадает сразу
    if user and data.telegram_id is not None and data.telegram_id != user.telegram_id:
        user = None
    if user is None:
        raise Problem(
            status.HTTP_401_UNAUTHORIZED, "bad_token", headers={"WWW-Authenticate": "Bearer"}
        )
    request.state.language = user.language  # на нём ответят обработчики ошибок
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
        raise Problem(status.HTTP_404_NOT_FOUND, "user_not_found")
    return other


ViewedUser = Annotated[User, Depends(viewed_user)]
