"""Достижения: свои настоящие результаты с датой в прошлом и фото. Видит только их автор.

Фото хранится в базе: одним бэкапом сохраняется всё, а реплики api остаются без общего диска.
Сайт перед отправкой уменьшает снимок и заново сохраняет в JPEG, поэтому координат съёмки в нём нет.
"""

from typing import Annotated

from fastapi import APIRouter, Body, Response, status
from sqlalchemy import delete, select

from ..deps import DB, CurrentUser
from ..i18n import Problem
from ..models import Achievement, AchievementPhoto, User
from ..schemas import AchievementIn, AchievementOut
from ..services import today_for

router = APIRouter(prefix="/achievements", tags=["achievements"])

# В nginx сайта предел чуть больше (client_max_body_size), чтобы ошибку назвал api
MAX_PHOTO_BYTES = 4 * 1024 * 1024


def check_jpeg(data: bytes) -> None:
    if len(data) > MAX_PHOTO_BYTES:
        raise Problem(413, "photo_too_big")
    if not data.startswith(b"\xff\xd8\xff"):
        raise Problem(415, "photo_not_jpeg")


def jpeg_response(data: bytes) -> Response:
    headers = {"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"}
    return Response(data, media_type="image/jpeg", headers=headers)


def _own(db: DB, user: User, achievement_id: int) -> Achievement:
    found = db.get(Achievement, achievement_id)
    if found is None or found.user_id != user.id:
        raise Problem(status.HTTP_404_NOT_FOUND, "achievement_not_found")
    return found


def _check_date(body: AchievementIn, user: User) -> None:
    today = today_for(user)
    if body.month and body.year is None:
        raise Problem(422, "month_without_year")
    if body.year and (body.year, body.month or 1) > (today.year, today.month):
        raise Problem(422, "date_in_future")


def _out(db: DB, a: Achievement) -> AchievementOut:
    at = select(AchievementPhoto.updated_at).where(AchievementPhoto.achievement_id == a.id)
    return AchievementOut.model_validate(a).model_copy(update={"photo_at": db.scalar(at)})


@router.get("", response_model=list[AchievementOut])
def list_achievements(me: CurrentUser, db: DB) -> list[AchievementOut]:
    """Сначала свежие; без года — в конце."""
    rows = db.execute(
        select(Achievement, AchievementPhoto.updated_at)
        .outerjoin(AchievementPhoto, AchievementPhoto.achievement_id == Achievement.id)
        .where(Achievement.user_id == me.id)
        .order_by(
            Achievement.year.desc().nulls_last(),
            Achievement.month.desc().nulls_last(),
            Achievement.id.desc(),
        )
    )
    return [AchievementOut.model_validate(a).model_copy(update={"photo_at": at}) for a, at in rows]


@router.post("", response_model=AchievementOut, status_code=201)
def add_achievement(body: AchievementIn, me: CurrentUser, db: DB) -> AchievementOut:
    _check_date(body, me)
    a = Achievement(user_id=me.id, **body.model_dump())
    db.add(a)
    db.commit()
    return _out(db, a)


@router.put("/{achievement_id}", response_model=AchievementOut)
def change_achievement(
    achievement_id: int, body: AchievementIn, me: CurrentUser, db: DB
) -> AchievementOut:
    a = _own(db, me, achievement_id)
    _check_date(body, me)
    for field, value in body.model_dump().items():
        setattr(a, field, value)
    db.commit()
    return _out(db, a)


@router.delete("/{achievement_id}", status_code=204)
def delete_achievement(achievement_id: int, me: CurrentUser, db: DB) -> Response:
    a = _own(db, me, achievement_id)
    db.execute(delete(AchievementPhoto).where(AchievementPhoto.achievement_id == a.id))
    db.delete(a)
    db.commit()
    return Response(status_code=204)


@router.put("/{achievement_id}/photo", response_model=AchievementOut)
def put_photo(
    achievement_id: int,
    data: Annotated[bytes, Body(media_type="image/jpeg")],
    me: CurrentUser,
    db: DB,
) -> AchievementOut:
    a = _own(db, me, achievement_id)
    check_jpeg(data)
    photo = db.get(AchievementPhoto, a.id)
    if photo is None:
        db.add(AchievementPhoto(achievement_id=a.id, data=data))
    else:
        photo.data = data
    db.commit()
    return _out(db, a)


@router.get("/{achievement_id}/photo")
def get_photo(achievement_id: int, me: CurrentUser, db: DB) -> Response:
    photo = db.get(AchievementPhoto, _own(db, me, achievement_id).id)
    if photo is None:
        raise Problem(status.HTTP_404_NOT_FOUND, "photo_not_found")
    return jpeg_response(photo.data)


@router.delete("/{achievement_id}/photo", status_code=204)
def delete_photo(achievement_id: int, me: CurrentUser, db: DB) -> Response:
    a = _own(db, me, achievement_id)
    db.execute(delete(AchievementPhoto).where(AchievementPhoto.achievement_id == a.id))
    db.commit()
    return Response(status_code=204)
