"""Профиль: фигура, дымка и лучшие навыки. Колесо вокруг фигуры сайт берёт из /wheel."""

from fastapi import APIRouter
from sqlalchemy import func, select

from ..catalog import Item, SkillTest, TestKind
from ..deps import DB, CurrentUser, ViewedUser
from ..models import DayLog, Segment, SkillAnswer, SkillStatus, User
from ..schemas import ProfileOut, ProfilePatch, ProfileSkill, SourceOut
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


def _open_ladders(viewer: User) -> list[SkillTest]:
    return [
        t
        for t in CATALOGS[viewer.language]
        if t.kind is TestKind.ladder and t.id not in PRIVATE_TESTS
    ]


def _skill(test: SkillTest, item: Item, status: SkillStatus) -> ProfileSkill:
    return ProfileSkill(
        item_id=item.id,
        test_id=test.id,
        test_title=test.title,
        category=test.category,
        title=f"{item.group}: {item.title}" if item.pick else item.title,
        group="" if item.pick else item.group,
        share=item.can,
        source=SourceOut.model_validate(item.source) if item.source else None,
        status=status,
    )


def _exercise(item: Item) -> tuple[str, str]:
    """Что считать одним упражнением: группа на выбор, цепочка ступеней или сам пункт."""
    if item.pick:
        return "group", item.group
    if item.chain:
        return "chain", item.chain
    return "item", item.id


def best_skills(viewer: User, answers: dict[str, SkillAnswer]) -> list[ProfileSkill]:
    """Одна лучшая ступень из каждого теста: проверенная, а если её нет — на словах."""
    skills = []
    for test in _open_ladders(viewer):
        result = render(test, answers)
        best_id = result.best_proven or result.best_claimed
        best = next((i for i in test.items if i.id == best_id), None)
        if best:
            skills.append(_skill(test, best, answers[best.id].status))
    return skills


def main_skills(viewer: User, answers: dict[str, SkillAnswer]) -> list[ProfileSkill]:
    """Лучший результат в каждом упражнении. В тесте сначала проверенные, самые редкие сверху."""

    def rank(item: Item) -> tuple[bool, float]:
        return answers[item.id].status is not SkillStatus.proven, item.can or 0

    skills = []
    for test in _open_ladders(viewer):
        best: dict[tuple[str, str], Item] = {}
        for item in test.items:
            answer = answers.get(item.id)
            # без доли — это «ни разу»: не навык
            if answer is None or answer.status is SkillStatus.no or item.can is None:
                continue
            old = best.get(_exercise(item))
            if old is None or rank(item) < rank(old):
                best[_exercise(item)] = item
        skills += [_skill(test, i, answers[i.id].status) for i in sorted(best.values(), key=rank)]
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
        skills = main_skills(viewer, answers)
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
