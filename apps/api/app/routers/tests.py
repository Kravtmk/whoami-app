"""Тесты: что могу и какая доля людей может так же.

Ответы видит только их автор. Лучшие навыки можно открыть семье в профиле (profile.py).
"""

from fastapi import APIRouter, status
from sqlalchemy import select

from ..catalog import Item, SkillTest, TestKind
from ..deps import DB, CurrentUser
from ..i18n import Problem
from ..metrics import TEST_ANSWERS
from ..models import SkillAnswer, SkillStatus, User
from ..schemas import AnswerIn, SkillItemOut, SkillTestOut, SourceOut
from ..skills import CATALOGS, TESTS

router = APIRouter(prefix="/tests", tags=["tests"])


def answers_of(db: DB, user_id: int) -> dict[str, SkillAnswer]:
    rows = db.scalars(select(SkillAnswer).where(SkillAnswer.user_id == user_id))
    return {a.item_id: a for a in rows}


def _rarest(items: list[Item]) -> Item | None:
    """Пункты без доли с остальными не сравнить, поэтому в итоге они не участвуют."""
    known = [i for i in items if i.can is not None]
    return min(known, key=lambda i: i.can or 0, default=None)


def render(test: SkillTest, answers: dict[str, SkillAnswer]) -> SkillTestOut:
    def having(wanted: SkillStatus) -> list[Item]:
        return [i for i in test.items if i.id in answers and answers[i.id].status == wanted]

    proven = claimed = None
    if test.kind is TestKind.ladder:
        proven = _rarest(having(SkillStatus.proven))
        claimed = _rarest(having(SkillStatus.claimed))
        if proven and claimed and (claimed.can or 0) >= (proven.can or 0):
            claimed = None

    return SkillTestOut(
        id=test.id,
        title=test.title,
        category=test.category,
        kind=test.kind,
        about=test.about,
        items=[
            SkillItemOut(
                id=i.id,
                title=i.title,
                share=i.share,
                source=SourceOut.model_validate(i.source) if i.source else None,
                note=i.note,
                group=i.group,
                pick=i.pick,
                reach=i.reach,
                status=answers[i.id].status if i.id in answers else None,
                updated_at=answers[i.id].updated_at if i.id in answers else None,
            )
            for i in test.items
        ],
        best_proven=proven.id if proven else None,
        best_claimed=claimed.id if claimed else None,
    )


def _affected(test: SkillTest, item: Item, new: SkillStatus | None) -> list[Item]:
    """Пункт и его соседи по цепочке: «могу» тянет за собой более лёгкие, «нет» — более трудные."""
    if item.chain is None:
        return [item]
    chain = [i for i in test.items if i.chain == item.chain]
    at = chain.index(item)
    if new in (SkillStatus.claimed, SkillStatus.proven):
        return chain[: at + 1]
    return chain[at:]


@router.get("", response_model=list[SkillTestOut])
def list_tests(user: CurrentUser, db: DB) -> list[SkillTestOut]:
    answers = answers_of(db, user.id)
    return [render(t, answers) for t in CATALOGS[user.language]]


@router.put("/{test_id}/items/{item_id}", response_model=SkillTestOut)
def answer(test_id: str, item_id: str, body: AnswerIn, user: CurrentUser, db: DB) -> SkillTestOut:
    test = TESTS[user.language].get(test_id)
    item = next((i for i in test.items if i.id == item_id), None) if test else None
    if test is None or item is None:
        raise Problem(status.HTTP_404_NOT_FOUND, "item_not_found")
    if item.pick and body.status is SkillStatus.no:
        raise Problem(422, "choice_only")
    if test.kind is not TestKind.ladder and body.status is SkillStatus.proven:
        raise Problem(422, "choice_only" if item.pick else "yes_no_only")

    # Блокируем человека: два быстрых нажатия не должны вставить одну строку дважды
    db.execute(select(User.id).where(User.id == user.id).with_for_update())
    answers = answers_of(db, user.id)
    if item.pick and body.status:  # новый выбор заменяет прежний
        for i in test.items:
            if i.group == item.group and i is not item and i.id in answers:
                db.delete(answers.pop(i.id))
    for i in _affected(test, item, body.status):
        old = answers.get(i.id)
        if body.status is None:
            if old:
                db.delete(answers.pop(i.id))
        elif old is None:
            answers[i.id] = SkillAnswer(user_id=user.id, item_id=i.id, status=body.status)
            db.add(answers[i.id])
        elif i is not item and body.status is SkillStatus.claimed and old.status == "proven":
            continue  # проверенное более лёгкое не понижаем
        else:
            old.status = body.status
    db.commit()
    TEST_ANSWERS.labels(test.id, body.status or "cleared").inc()
    return render(test, answers_of(db, user.id))
