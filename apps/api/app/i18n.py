"""Языки. Английский — эталон и значение по умолчанию, остальные словари повторяют его ключи.

Новый язык: значение в Language, перевод в MESSAGES и SLEEP_ROLE, папка с тестами
в app/skill_tests, словари на сайте (apps/web/src/i18n) и в боте (apps/bot/bot/i18n.py).
"""

import enum

from fastapi import HTTPException, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse


class Language(enum.StrEnum):
    en = "en"
    ru = "ru"
    it = "it"


DEFAULT_LANGUAGE = Language.en

# Роль «Сон» есть у каждого с первого дня. Пока человек её не переименовал, она меняет язык
# вместе с ним. Остальные роли люди называют сами, их не переводим.
SLEEP_ROLE = {Language.en: "Sleep", Language.ru: "Сон", Language.it: "Sonno"}

MESSAGES: dict[Language, dict[str, str]] = {
    Language.en: {
        "login_taken": "This login is already taken",
        "bad_credentials": "Wrong login or password",
        "admin_only": "Only an admin can add family members",
        "bad_token": "The session is invalid or has expired",
        "user_not_found": "User not found",
        "role_not_found": "Role not found",
        "role_name_taken": "You already have a role with this name",
        "role_has_time": "This role has time logged. Turn it off instead of deleting it",
        "role_is_off": "This role is off. Turn it on to log time",
        "bad_date": "The date must be YYYY-MM-DD or today",
        "day_is_full": "A day has only 1440 minutes",
        "segment_not_found": "Time entry not found",
        "highlight_not_found": "Highlight not found",
        "item_not_found": "Test item not found",
        "yes_no_only": "This test takes only “yes” or “no”",
        "bot_token_missing": "BOT_API_TOKEN is not set",
        "bad_bot_token": "Wrong X-Bot-Token",
        "code_not_found": "The code is wrong or has expired",
        "telegram_taken": "This Telegram is already linked to another account",
        "telegram_not_linked": "Telegram is not linked",
        # проверка полей: ключ — тип ошибки pydantic, в скобках её параметры
        "string_too_short": "at least {min_length} characters",
        "string_too_long": "at most {max_length} characters",
        "string_pattern_mismatch": "contains characters that are not allowed",
        "unknown_timezone": "unknown time zone",
    },
    Language.ru: {
        "login_taken": "Такой логин уже занят",
        "bad_credentials": "Неверный логин или пароль",
        "admin_only": "Добавлять членов семьи может только админ",
        "bad_token": "Неверный или просроченный токен",
        "user_not_found": "Пользователь не найден",
        "role_not_found": "Роль не найдена",
        "role_name_taken": "Роль с таким именем уже есть",
        "role_has_time": "У роли есть внесённое время. Выключи её вместо удаления",
        "role_is_off": "Роль выключена: включи её, чтобы вносить время",
        "bad_date": "Дата в формате YYYY-MM-DD или today",
        "day_is_full": "В сутках только 1440 минут",
        "segment_not_found": "Отрезок не найден",
        "highlight_not_found": "Хайлайт не найден",
        "item_not_found": "Пункт теста не найден",
        "yes_no_only": "В этом тесте только «да» или «нет»",
        "bot_token_missing": "BOT_API_TOKEN не настроен",
        "bad_bot_token": "Неверный X-Bot-Token",
        "code_not_found": "Код не найден или истёк",
        "telegram_taken": "Этот Telegram уже привязан к другому аккаунту",
        "telegram_not_linked": "Telegram не привязан",
        "string_too_short": "минимум символов: {min_length}",
        "string_too_long": "максимум символов: {max_length}",
        "string_pattern_mismatch": "есть недопустимые символы",
        "unknown_timezone": "неизвестный часовой пояс",
    },
    Language.it: {
        "login_taken": "Questo nome utente è già in uso",
        "bad_credentials": "Nome utente o password errati",
        "admin_only": "Solo un amministratore può aggiungere familiari",
        "bad_token": "La sessione non è valida o è scaduta",
        "user_not_found": "Utente non trovato",
        "role_not_found": "Ruolo non trovato",
        "role_name_taken": "Hai già un ruolo con questo nome",
        "role_has_time": "Questo ruolo ha del tempo registrato. Disattivalo invece di eliminarlo",
        "role_is_off": "Il ruolo è disattivato: attivalo per registrare il tempo",
        "bad_date": "La data deve essere AAAA-MM-GG oppure today",
        "day_is_full": "In un giorno ci sono solo 1440 minuti",
        "segment_not_found": "Voce di tempo non trovata",
        "highlight_not_found": "Momento non trovato",
        "item_not_found": "Voce del test non trovata",
        "yes_no_only": "In questo test si risponde solo «sì» o «no»",
        "bot_token_missing": "BOT_API_TOKEN non è impostato",
        "bad_bot_token": "X-Bot-Token errato",
        "code_not_found": "Il codice è errato o scaduto",
        "telegram_taken": "Questo Telegram è già collegato a un altro account",
        "telegram_not_linked": "Telegram non è collegato",
        "string_too_short": "almeno {min_length} caratteri",
        "string_too_long": "al massimo {max_length} caratteri",
        "string_pattern_mismatch": "contiene caratteri non ammessi",
        "unknown_timezone": "fuso orario sconosciuto",
    },
}


class Problem(HTTPException):
    """Ошибка с кодом из MESSAGES. Текст подставляется в ответе, на языке человека."""

    def __init__(self, status_code: int, code: str, headers: dict[str, str] | None = None):
        super().__init__(status_code, MESSAGES[DEFAULT_LANGUAGE][code], headers)
        self.code = code


def request_language(request: Request) -> Language:
    """Язык аккаунта, а пока человек не вошёл — первый знакомый из Accept-Language."""
    known: Language | None = getattr(request.state, "language", None)
    if known:
        return known
    for part in request.headers.get("accept-language", "").split(","):
        tag = part.split(";")[0].strip().lower().split("-")[0]
        if tag in Language:
            return Language(tag)
    return DEFAULT_LANGUAGE


async def problem_handler(request: Request, exc: Problem) -> JSONResponse:
    text = MESSAGES[request_language(request)][exc.code]
    return JSONResponse(
        {"detail": text, "code": exc.code}, status_code=exc.status_code, headers=exc.headers
    )


async def validation_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    """Формат как у FastAPI, но частые ошибки полей переведены."""
    messages = MESSAGES[request_language(request)]
    errors = [
        {**e, "msg": messages[e["type"]].format(**e.get("ctx", {}))} if e["type"] in messages else e
        for e in exc.errors()
    ]
    return JSONResponse({"detail": jsonable_encoder(errors)}, status_code=422)
