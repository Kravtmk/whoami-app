"""Аватарка: своё фото рядом с именем. Меняет только сам человек, видит его семья.

Фото хранится в базе, как и у достижений. Сайт вырезает квадрат и заново сохраняет его в JPEG,
поэтому координат съёмки в нём нет.
"""

from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Body, Response, status
from sqlalchemy import delete

from ..deps import DB, CurrentUser, viewed_user
from ..i18n import Problem
from ..models import UserAvatar
from ..schemas import UserOut
from .achievements import check_jpeg, jpeg_response
from .auth import user_out

router = APIRouter(tags=["avatar"])


@router.put("/me/avatar", response_model=UserOut)
def put_avatar(
    data: Annotated[bytes, Body(media_type="image/jpeg")], me: CurrentUser, db: DB
) -> UserOut:
    check_jpeg(data)
    db.merge(UserAvatar(user_id=me.id, data=data))
    me.avatar_at = datetime.now(UTC)
    db.commit()
    return user_out(me)


@router.delete("/me/avatar", status_code=204)
def delete_avatar(me: CurrentUser, db: DB) -> Response:
    db.execute(delete(UserAvatar).where(UserAvatar.user_id == me.id))
    me.avatar_at = None
    db.commit()
    return Response(status_code=204)


@router.get("/household/members/{member_id}/avatar")
def get_avatar(member_id: int, me: CurrentUser, db: DB) -> Response:
    """Аватарка члена своей семьи. Чужая семья получает 404, как и на несуществующего человека."""
    avatar = db.get(UserAvatar, viewed_user(db, me, member_id).id)
    if avatar is None:
        raise Problem(status.HTTP_404_NOT_FOUND, "avatar_not_found")
    return jpeg_response(avatar.data)
