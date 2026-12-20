"""Регистрация семьи, вход, члены семьи."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import select

from ..deps import DB, CurrentUser
from ..metrics import USERS_REGISTERED
from ..models import Household, User
from ..schemas import HouseholdOut, MemberIn, RegisterIn, TokenOut, UserOut
from ..security import create_token, verify_password
from ..services import create_user

router = APIRouter(tags=["auth"])


def user_out(u: User) -> UserOut:
    out = UserOut.model_validate(u)
    out.telegram_linked = u.telegram_id is not None
    return out


def _login_free(db: DB, login: str) -> None:
    if db.scalar(select(User.id).where(User.login == login.lower())):
        raise HTTPException(status.HTTP_409_CONFLICT, "Такой логин уже занят")


@router.post("/auth/register", response_model=TokenOut, status_code=201)
def register(body: RegisterIn, db: DB) -> TokenOut:
    """Создать семью и её первого взрослого (администратора)."""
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
        is_admin=True,
    )
    db.commit()
    USERS_REGISTERED.inc()
    return TokenOut(access_token=create_token(user.id))


@router.post("/auth/login", response_model=TokenOut)
def login(form: Annotated[OAuth2PasswordRequestForm, Depends()], db: DB) -> TokenOut:
    """Вход по логину и паролю. В Swagger работает через кнопку Authorize."""
    user = db.scalar(select(User).where(User.login == form.username.lower()))
    if user is None or not verify_password(form.password, user.password_hash):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Неверный логин или пароль")
    return TokenOut(access_token=create_token(user.id))


@router.get("/me", response_model=UserOut)
def me(user: CurrentUser) -> UserOut:
    return user_out(user)


@router.get("/household", response_model=HouseholdOut)
def household(user: CurrentUser) -> HouseholdOut:
    h = user.household
    return HouseholdOut(id=h.id, name=h.name, members=[user_out(m) for m in h.members])


@router.post("/household/members", response_model=UserOut, status_code=201)
def add_member(body: MemberIn, user: CurrentUser, db: DB) -> UserOut:
    """Добавить члена семьи со своим логином. Только для администратора семьи."""
    if not user.is_admin:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Добавлять членов семьи может только админ")
    _login_free(db, body.login)
    member = create_user(
        db,
        household_id=user.household_id,
        login=body.login,
        password=body.password,
        name=body.name,
        timezone=body.timezone,
        is_admin=body.is_admin,
    )
    db.commit()
    USERS_REGISTERED.inc()
    return user_out(member)
