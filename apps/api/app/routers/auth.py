"""Регистрация семьи, вход, члены семьи."""

from typing import Annotated

from fastapi import APIRouter, Depends, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import select

from ..config import get_settings
from ..deps import DB, CurrentUser
from ..i18n import Problem
from ..metrics import USERS_REGISTERED
from ..models import Household, User
from ..schemas import (
    ClearedOut,
    HouseholdOut,
    MemberIn,
    MemberPatch,
    MePatch,
    RegisterIn,
    RegistrationOut,
    TokenOut,
    UserOut,
)
from ..security import NO_USER_HASH, create_token, verify_password
from ..services import change_language, clear_statistics, create_user

router = APIRouter(tags=["auth"])


def user_out(u: User) -> UserOut:
    out = UserOut.model_validate(u)
    out.telegram_linked = u.telegram_id is not None
    return out


def _login_free(db: DB, login: str) -> None:
    if db.scalar(select(User.id).where(User.login == login.lower())):
        raise Problem(status.HTTP_409_CONFLICT, "login_taken")


def _registration_open(db: DB) -> bool:
    return get_settings().registration_open or db.scalar(select(Household.id).limit(1)) is None


@router.get("/auth/registration", response_model=RegistrationOut)
def registration(db: DB) -> RegistrationOut:
    """Можно ли сейчас создать новую семью: от этого зависит кнопка на странице входа."""
    return RegistrationOut(open=_registration_open(db))


@router.post("/auth/register", response_model=TokenOut, status_code=201)
def register(body: RegisterIn, db: DB) -> TokenOut:
    """Создать семью и её первого взрослого (администратора)."""
    if not _registration_open(db):
        raise Problem(status.HTTP_403_FORBIDDEN, "registration_closed")
    _login_free(db, body.login)
    household = Household(name=body.household_name)
    db.add(household)
    db.flush()
    user = create_user(
        db,
        household_id=household.id,
        login=body.login,
        password=body.password,
        name=body.name,
        timezone=body.timezone,
        language=body.language,
        is_admin=True,
    )
    db.commit()
    USERS_REGISTERED.inc()
    return TokenOut(access_token=create_token(user.id, user.token_version))


@router.post("/auth/login", response_model=TokenOut)
def login(form: Annotated[OAuth2PasswordRequestForm, Depends()], db: DB) -> TokenOut:
    """Вход по логину и паролю. В Swagger работает через кнопку Authorize."""
    user = db.scalar(select(User).where(User.login == form.username.lower()))
    known = verify_password(form.password, user.password_hash if user else NO_USER_HASH)
    if user is None or not known:
        raise Problem(status.HTTP_401_UNAUTHORIZED, "bad_credentials")
    return TokenOut(access_token=create_token(user.id, user.token_version))


@router.get("/me", response_model=UserOut)
def me(user: CurrentUser) -> UserOut:
    return user_out(user)


@router.patch("/me", response_model=UserOut)
def update_me(body: MePatch, user: CurrentUser, db: DB) -> UserOut:
    """Сменить язык сайта и бота."""
    change_language(db, user, body.language)
    db.commit()
    return user_out(user)


@router.get("/household", response_model=HouseholdOut)
def household(user: CurrentUser) -> HouseholdOut:
    h = user.household
    return HouseholdOut(id=h.id, name=h.name, members=[user_out(m) for m in h.members])


@router.post("/household/members", response_model=UserOut, status_code=201)
def add_member(body: MemberIn, user: CurrentUser, db: DB) -> UserOut:
    """Добавить члена семьи со своим логином. Только для администратора семьи."""
    if not user.is_admin:
        raise Problem(status.HTTP_403_FORBIDDEN, "admin_only")
    _login_free(db, body.login)
    member = create_user(
        db,
        household_id=user.household_id,
        login=body.login,
        password=body.password,
        name=body.name,
        timezone=body.timezone,
        language=body.language or user.language,
        is_admin=body.is_admin,
    )
    db.commit()
    USERS_REGISTERED.inc()
    return user_out(member)


@router.patch("/household/members/{user_id}", response_model=UserOut)
def update_member(user_id: int, body: MemberPatch, user: CurrentUser, db: DB) -> UserOut:
    """Включить или выключить детский вид. Записи человека от этого не меняются."""
    if not user.is_admin:
        raise Problem(status.HTTP_403_FORBIDDEN, "admin_only_kids")
    member = db.get(User, user_id)
    if member is None or member.household_id != user.household_id:
        raise Problem(status.HTTP_404_NOT_FOUND, "user_not_found")
    # в детском виде нет вкладки «Семья»: админ не смог бы включить всё обратно
    if member.is_admin and body.kids_view:
        raise Problem(status.HTTP_409_CONFLICT, "kids_view_for_admin")
    member.kids_view = body.kids_view
    db.commit()
    return user_out(member)


@router.delete("/me/statistics", response_model=ClearedOut)
def clear_my_statistics(user: CurrentUser, db: DB, achievements: bool = False) -> ClearedOut:
    """Навсегда стереть свои дни и ответы в тестах, а если попросили — и достижения с фото.

    Аккаунт, роли, идеал и всё, что внесли другие члены семьи, остаётся.
    """
    cleared = clear_statistics(db, user, achievements=achievements)
    db.commit()
    return cleared
