"""Роли: у каждого человека свои. Без целевых процентов: только вкл / пауза / выкл."""

from fastapi import APIRouter, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from ..deps import DB, CurrentUser, ViewedUser
from ..models import Role, Segment
from ..schemas import RoleIn, RoleOut, RolePatch

router = APIRouter(prefix="/roles", tags=["roles"])


def own_role(db: DB, user_id: int, role_id: int) -> Role:
    role = db.get(Role, role_id)
    if role is None or role.user_id != user_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Роль не найдена")
    return role


def _commit_or_conflict(db: DB) -> None:
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "Роль с таким именем уже есть") from exc


@router.get("", response_model=list[RoleOut])
def list_roles(user: ViewedUser, db: DB) -> list[Role]:
    query = select(Role).where(Role.user_id == user.id).order_by(Role.sort, Role.id)
    return list(db.scalars(query))


@router.post("", response_model=RoleOut, status_code=201)
def create_role(body: RoleIn, user: CurrentUser, db: DB) -> Role:
    role = Role(user_id=user.id, **body.model_dump())
    db.add(role)
    _commit_or_conflict(db)
    return role


@router.patch("/{role_id}", response_model=RoleOut)
def update_role(role_id: int, body: RolePatch, user: CurrentUser, db: DB) -> Role:
    role = own_role(db, user.id, role_id)
    for field, value in body.model_dump(exclude_unset=True).items():
        if value is None and field not in ("color",):
            continue
        setattr(role, field, value)
    _commit_or_conflict(db)
    return role


@router.delete("/{role_id}", status_code=204)
def delete_role(role_id: int, user: CurrentUser, db: DB) -> Response:
    """Удалить можно только роль без фактов времени. Иначе её выключают (status=off)."""
    role = own_role(db, user.id, role_id)
    if db.scalar(select(Segment.id).where(Segment.role_id == role.id).limit(1)):
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "У роли есть внесённое время. Выключи её (status=off) вместо удаления",
        )
    db.delete(role)
    db.commit()
    return Response(status_code=204)
