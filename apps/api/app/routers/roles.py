"""Роли: у каждого свои, вкл / пауза / выкл. Идеал — своя желаемая доля, без оценки."""

from fastapi import APIRouter, Response, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from ..deps import DB, CurrentUser, ViewedUser
from ..i18n import Problem
from ..models import Role, Segment
from ..schemas import RoleIn, RoleOut, RolePatch

router = APIRouter(prefix="/roles", tags=["roles"])


def own_role(db: DB, user_id: int, role_id: int) -> Role:
    role = db.get(Role, role_id)
    if role is None or role.user_id != user_id:
        raise Problem(status.HTTP_404_NOT_FOUND, "role_not_found")
    return role


def _commit_or_conflict(db: DB) -> None:
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise Problem(status.HTTP_409_CONFLICT, "role_name_taken") from exc


@router.get("", response_model=list[RoleOut])
def list_roles(user: ViewedUser, me: CurrentUser, db: DB) -> list[RoleOut]:
    query = select(Role).where(Role.user_id == user.id).order_by(Role.sort, Role.id)
    roles = [RoleOut.model_validate(r) for r in db.scalars(query)]
    if user.id != me.id:  # время семья видит, а чего человек хотел бы — его дело
        roles = [r.model_copy(update={"ideal": None}) for r in roles]
    return roles


@router.post("", response_model=RoleOut, status_code=201)
def create_role(body: RoleIn, user: CurrentUser, db: DB) -> Role:
    known = select(Role).where(Role.user_id == user.id, Role.client_id == body.client_id)
    if body.client_id and (sent := db.scalar(known)):
        return sent  # повтор: в прошлый раз ответ не дошёл до телефона
    role = Role(user_id=user.id, **body.model_dump())
    db.add(role)
    _commit_or_conflict(db)
    return role


@router.patch("/{role_id}", response_model=RoleOut)
def update_role(role_id: int, body: RolePatch, user: CurrentUser, db: DB) -> Role:
    role = own_role(db, user.id, role_id)
    for field, value in body.model_dump(exclude_unset=True).items():
        if value is None and field not in ("color", "emoji", "ideal"):
            continue
        setattr(role, field, value)
    _commit_or_conflict(db)
    return role


@router.delete("/{role_id}", status_code=204)
def delete_role(role_id: int, user: CurrentUser, db: DB) -> Response:
    """Удалить можно только роль без фактов времени. Иначе её выключают (status=off)."""
    role = own_role(db, user.id, role_id)
    if db.scalar(select(Segment.id).where(Segment.role_id == role.id).limit(1)):
        raise Problem(
            status.HTTP_409_CONFLICT,
            "role_has_time",
        )
    db.delete(role)
    db.commit()
    return Response(status_code=204)
