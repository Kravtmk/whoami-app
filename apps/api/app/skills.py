"""Каталог тестов на всех языках. Порядок задаёт номер в имени файла.

skill_tests/en — эталон: проценты, источники, цепочки. В остальных папках только тексты.
"""

from pathlib import Path

from .catalog import SkillTest
from .i18n import DEFAULT_LANGUAGE, Language
from .mdtests import MdError, load, translate

FOLDER = Path(__file__).parent / "skill_tests"


def _read(language: Language) -> dict[str, str]:
    files = sorted((FOLDER / language).glob("*.md"))
    return {p.name: p.read_text(encoding="utf-8") for p in files}


def _load_all() -> dict[Language, tuple[SkillTest, ...]]:
    base = {name: load(text, name) for name, text in _read(DEFAULT_LANGUAGE).items()}
    catalogs = {DEFAULT_LANGUAGE: tuple(base.values())}
    for language in Language:
        if language == DEFAULT_LANGUAGE:
            continue
        texts = _read(language)
        if texts.keys() != base.keys():
            names = ", ".join(sorted(texts.keys() ^ base.keys()))
            raise MdError(f"{language}: набор файлов не такой, как в {DEFAULT_LANGUAGE}: {names}")
        catalogs[language] = tuple(
            translate(base[name], text, f"{language}/{name}") for name, text in texts.items()
        )
    return catalogs


CATALOGS = _load_all()
CATALOG = CATALOGS[DEFAULT_LANGUAGE]
TESTS = {language: {t.id: t for t in tests} for language, tests in CATALOGS.items()}
