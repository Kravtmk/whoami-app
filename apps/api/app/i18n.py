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
        "registration_closed": "Sign-up is closed. Ask your family admin to add you",
        "login_taken": "This login is already taken",
        "bad_credentials": "Wrong login or password",
        "admin_only": "Only an admin can add family members",
        "admin_only_password": "Only an admin can set a password for someone else",
        "admin_only_kids": "Only an admin can turn the kids’ view on or off",
        "admin_only_invite": "Only an admin can invite to Telegram",
        "telegram_already_linked": "This person already has Telegram linked",
        "kids_view_for_admin": "An admin needs the full view",
        "wrong_password": "Wrong password",
        "bad_password_code": "The code is wrong or has expired",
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
        "choice_only": "In this test you can only pick your group or remove the choice",
        "achievement_not_found": "Achievement not found",
        "photo_not_found": "This achievement has no photo",
        "avatar_not_found": "This person has no photo",
        "photo_too_big": "The photo is too large, 4 MB at most",
        "photo_not_jpeg": "The photo must be a JPEG",
        "date_in_future": "This date has not come yet",
        "month_without_year": "A month needs a year",
        "greater_than_equal": "at least {ge}",
        "less_than_equal": "at most {le}",
        "bot_token_missing": "BOT_API_TOKEN is not set",
        "bad_bot_token": "Wrong X-Bot-Token",
        "app_token_missing": "CHALLENGES_TOKEN is not set",
        "bad_app_token": "Wrong X-App-Token",
        "code_not_found": "The code is wrong or has expired",
        "telegram_taken": "This Telegram is already linked to another account",
        "telegram_not_linked": "Telegram is not linked",
        "telegram_login_off": "Sign-in through Telegram is turned off",
        "bad_telegram_login": "Telegram did not confirm the sign-in. Reopen the app from the bot",
        # проверка полей: ключ — тип ошибки pydantic, в скобках её параметры
        "string_too_short": "at least {min_length} characters",
        "string_too_long": "at most {max_length} characters",
        "string_pattern_mismatch": "contains characters that are not allowed",
        "unknown_timezone": "unknown time zone",
        "role_or_category": "pick either a role or a category",
        "calendar_bad_url": (
            "This is not a secret calendar address. Copy it "
            "in Google Calendar: Settings, your calendar, “Integrate calendar”"
        ),
        "calendar_gone": "Google does not know this address. Copy the secret address again",
        "calendar_too_many": "That is a lot of calendars. Disconnect one first",
        "calendar_not_found": "This calendar is not connected",
        "calendar_silent": "Google Calendar is not answering. Try again a bit later",
        "calendar_unreadable": "This is not a calendar Who Am I can read",
        "event_not_found": "This event is no longer in the calendar",
        "bad_event_time": "the end must be later than the start",
    },
    Language.ru: {
        "registration_closed": "Регистрация закрыта. Попроси админа семьи добавить тебя",
        "login_taken": "Такой логин уже занят",
        "bad_credentials": "Неверный логин или пароль",
        "admin_only": "Добавлять членов семьи может только админ",
        "admin_only_password": "Задать пароль другому может только админ",
        "admin_only_kids": "Детский вид включает и выключает только админ",
        "admin_only_invite": "Звать в Telegram может только админ",
        "telegram_already_linked": "У этого человека Telegram уже привязан",
        "kids_view_for_admin": "Админу нужен полный вид",
        "wrong_password": "Неверный пароль",
        "bad_password_code": "Код неверный или истёк",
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
        "choice_only": "В этом тесте можно только выбрать свою группу или убрать выбор",
        "achievement_not_found": "Достижение не найдено",
        "photo_not_found": "У этого достижения нет фото",
        "avatar_not_found": "У этого человека нет фото",
        "photo_too_big": "Фото слишком большое, можно до 4 МБ",
        "photo_not_jpeg": "Фото должно быть в формате JPEG",
        "date_in_future": "Эта дата ещё не наступила",
        "month_without_year": "К месяцу нужен год",
        "greater_than_equal": "не меньше {ge}",
        "less_than_equal": "не больше {le}",
        "bot_token_missing": "BOT_API_TOKEN не настроен",
        "bad_bot_token": "Неверный X-Bot-Token",
        "app_token_missing": "CHALLENGES_TOKEN не настроен",
        "bad_app_token": "Неверный X-App-Token",
        "code_not_found": "Код не найден или истёк",
        "telegram_taken": "Этот Telegram уже привязан к другому аккаунту",
        "telegram_not_linked": "Telegram не привязан",
        "telegram_login_off": "Вход через Telegram выключен",
        "bad_telegram_login": "Telegram не подтвердил вход. Закрой и открой приложение заново",
        "string_too_short": "минимум символов: {min_length}",
        "string_too_long": "максимум символов: {max_length}",
        "string_pattern_mismatch": "есть недопустимые символы",
        "unknown_timezone": "неизвестный часовой пояс",
        "role_or_category": "нужна либо роль, либо категория",
        "calendar_bad_url": (
            "Это не закрытый адрес календаря. Скопируй его в "
            "Гугл Календаре: «Настройки», твой календарь, «Интеграция календаря»"
        ),
        "calendar_gone": "Google не знает такого адреса. Скопируй закрытый адрес заново",
        "calendar_too_many": "Календарей уже слишком много. Сначала отключи какой-нибудь",
        "calendar_not_found": "Этот календарь не подключён",
        "calendar_silent": "Гугл Календарь не отвечает. Попробуй чуть позже",
        "calendar_unreadable": "Такой календарь прочитать не получилось",
        "event_not_found": "Этого события больше нет в календаре",
        "bad_event_time": "конец должен быть позже начала",
    },
    Language.it: {
        "registration_closed": "Registrazione chiusa. Chiedi all’amministratore della famiglia",
        "login_taken": "Questo nome utente è già in uso",
        "bad_credentials": "Nome utente o password errati",
        "admin_only": "Solo un amministratore può aggiungere familiari",
        "admin_only_password": "Solo un amministratore può impostare la password di un altro",
        "admin_only_kids": "Solo un amministratore può attivare o disattivare la vista bambini",
        "admin_only_invite": "Solo un amministratore può invitare su Telegram",
        "telegram_already_linked": "Questa persona ha già Telegram collegato",
        "kids_view_for_admin": "A un amministratore serve la vista completa",
        "wrong_password": "Password errata",
        "bad_password_code": "Il codice è errato o scaduto",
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
        "choice_only": "In questo test puoi solo scegliere il tuo gruppo o togliere la scelta",
        "achievement_not_found": "Traguardo non trovato",
        "photo_not_found": "Questo traguardo non ha una foto",
        "avatar_not_found": "Questa persona non ha una foto",
        "photo_too_big": "La foto è troppo grande, al massimo 4 MB",
        "photo_not_jpeg": "La foto deve essere un JPEG",
        "date_in_future": "Questa data non è ancora arrivata",
        "month_without_year": "Per il mese serve l’anno",
        "greater_than_equal": "almeno {ge}",
        "less_than_equal": "al massimo {le}",
        "bot_token_missing": "BOT_API_TOKEN non è impostato",
        "bad_bot_token": "X-Bot-Token errato",
        "app_token_missing": "CHALLENGES_TOKEN non è impostato",
        "bad_app_token": "X-App-Token errato",
        "code_not_found": "Il codice è errato o scaduto",
        "telegram_taken": "Questo Telegram è già collegato a un altro account",
        "telegram_not_linked": "Telegram non è collegato",
        "telegram_login_off": "L’accesso tramite Telegram è disattivato",
        "bad_telegram_login": "Telegram non ha confermato l’accesso. Riapri l’app dal bot",
        "string_too_short": "almeno {min_length} caratteri",
        "string_too_long": "al massimo {max_length} caratteri",
        "string_pattern_mismatch": "contiene caratteri non ammessi",
        "unknown_timezone": "fuso orario sconosciuto",
        "role_or_category": "serve un ruolo oppure una categoria",
        "calendar_bad_url": (
            "Non è un indirizzo segreto del calendario. Copialo in "
            "Google Calendar: Impostazioni, il tuo calendario, «Integra calendario»"
        ),
        "calendar_gone": (
            "Google non riconosce questo indirizzo. Copia di nuovo l’indirizzo segreto"
        ),
        "calendar_too_many": "I calendari sono già troppi. Prima scollegane uno",
        "calendar_not_found": "Questo calendario non è collegato",
        "calendar_silent": "Google Calendar non risponde. Riprova tra poco",
        "calendar_unreadable": "Questo calendario non si può leggere",
        "event_not_found": "Questo evento non è più nel calendario",
        "bad_event_time": "la fine deve essere dopo l’inizio",
    },
}


# Сообщения, которые api сам отправляет в привязанный Telegram (notify.py)
NOTICES: dict[Language, dict[str, str]] = {
    Language.en: {
        "password_code": (
            "Code for a new password on the site: {code}\n\n"
            "Login: {login}. The code works for {minutes} minutes.\n"
            "Do not give it to anyone. If you did not ask for it, just ignore this message."
        ),
        "password_changed": (
            "The password for your account was changed. All other devices are signed out.\n\n"
            "If it was not you, ask your family admin to set a new password."
        ),
        "password_changed_by_admin": (
            "{admin} set a new password for your account. All your devices are signed out."
        ),
    },
    Language.ru: {
        "password_code": (
            "Код для нового пароля на сайте: {code}\n\n"
            "Логин: {login}. Код действует минут: {minutes}.\n"
            "Никому его не говори. Если код запрашивал не ты, ничего делать не нужно."
        ),
        "password_changed": (
            "Пароль от твоего аккаунта изменён. На других устройствах выполнен выход.\n\n"
            "Если это не ты, попроси админа семьи задать новый пароль."
        ),
        "password_changed_by_admin": (
            "Новый пароль для твоего аккаунта задан админом семьи: {admin}. "
            "На всех твоих устройствах выполнен выход."
        ),
    },
    Language.it: {
        "password_code": (
            "Codice per la nuova password sul sito: {code}\n\n"
            "Nome utente: {login}. Il codice vale {minutes} minuti.\n"
            "Non darlo a nessuno. Se non l’hai chiesto tu, ignora questo messaggio."
        ),
        "password_changed": (
            "La password del tuo account è stata cambiata. "
            "Gli altri dispositivi sono stati disconnessi.\n\n"
            "Se non sei stato tu, chiedi all’amministratore della famiglia una nuova password."
        ),
        "password_changed_by_admin": (
            "{admin} ha impostato una nuova password per il tuo account. "
            "Tutti i tuoi dispositivi sono stati disconnessi."
        ),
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
