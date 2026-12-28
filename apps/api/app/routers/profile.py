"""Профиль: фигура, дымка и лучшие навыки. Колесо вокруг фигуры сайт берёт из /wheel."""

from fastapi import APIRouter
from sqlalchemy import func, select

from ..catalog import TestKind
from ..deps import DB, CurrentUser, ViewedUser
from ..models import DayLog, Segment, SkillAnswer, User
from ..schemas import ProfileOut, ProfilePatch, ProfileSkill
from ..skills import CATALOGS
from .tests import answers_of, render

router = APIRouter(prefix="/profile", tags=["profile"])

# Эти тесты в профиль не попадают никогда, даже в свой: его могут смотреть через плечо
PRIVATE_TESTS = {"income"}

# Сколько нужно, чтобы дымка разошлась. Считаем за всё время, а не за последние дни:
# если человек перестал вносить, дымка не возвращается. Это не стрик
CLEAR_DAYS = 14
CLEAR_TESTS = 4


def _logged_days(db: DB, user_id: int) -> int:
    query = (
        select(func.count(func.distinct(DayLog.day)))
        .join(Segment, Segment.day_log_id == DayLog.id)
        .where(DayLog.user_id == user_id)
    )
    return db.scalar(query) or 0


def best_skills(viewer: User, answers: dict[str, SkillAnswer]) -> list[ProfileSkill]:
    """Одна лучшая ступень из каждой лестницы: проверенная, а если её нет — на словах."""
    skills = []
    for test in CATALOGS[viewer.language]:
        if test.kind is not TestKind.ladder or test.id in PRIVATE_TESTS:
            continue
        result = render(test, answers)
        best_id = result.best_proven or result.best_claimed
        best = next((i for i in result.items if i.id == best_id), None)
        if best is None or best.status is None:
            continue
        skills.append(
            ProfileSkill(
                test_id=test.id,
                test_title=test.title,
                category=test.category,
                title=f"{best.group}: {best.title}" if best.pick else best.title,
                share=best.reach if best.pick else best.share,
                source=best.source,
                status=best.status,
            )
        )
    return skills


def _profile(db: DB, viewer: User, user: User) -> ProfileOut:
    days = min(_logged_days(db, user.id) / CLEAR_DAYS, 1)
    if user.id != viewer.id and not user.skills_shared:
        # Навыки закрыты: дымка только по дням, чтобы не выдавала, заполнял ли человек тесты
        clarity, skills = days, None
    else:
        answers = answers_of(db, user.id)
        started = sum(
            any(i.id in answers for i in test.items)
            for test in CATALOGS[viewer.language]
            if test.id not in PRIVATE_TESTS
        )
        clarity = (days + min(started / CLEAR_TESTS, 1)) / 2
        skills = best_skills(viewer, answers)
    if user.kids_view:
        clarity = days  # тестов в детском виде нет, без них дымка застряла бы на половине
    return ProfileOut(
        user_id=user.id,
        name=user.name,
        figure=user.figure,
        clarity=round(clarity, 2),
        skills_shared=user.skills_shared,
        skills=skills,
    )


@router.get("", response_model=ProfileOut)
def get_profile(user: ViewedUser, me: CurrentUser, db: DB) -> ProfileOut:
    return _profile(db, me, user)


@router.patch("", response_model=ProfileOut)
def update_profile(body: ProfilePatch, me: CurrentUser, db: DB) -> ProfileOut:
    """Выбрать фигуру, открыть или закрыть навыки для семьи. Только в своём профиле."""
    if body.figure is not None:
        me.figure = body.figure
    if body.skills_shared is not None:
        me.skills_shared = body.skills_shared
    db.commit()
    return _profile(db, me, me)
