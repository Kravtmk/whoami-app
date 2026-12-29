"""Тексты бота на трёх языках. Английский — эталон: в остальных те же поля, это следит dataclass.

Правило проекта: никаких оценок. Только факты: сколько, где, что осталось.
"""

from dataclasses import dataclass

from .i18n_game import GAME, GameTexts

DEFAULT_LANGUAGE = "en"


@dataclass(frozen=True)
class Texts:
    language_name: str
    btn_log: str
    btn_today: str
    btn_week: str
    btn_tests: str
    btn_roles: str
    btn_account: str
    btn_open_app: str
    hours: str
    minutes: str
    decimal: str
    periods: dict[str, str]

    start_unlinked: str
    start_linked: str
    link_usage: str
    link_failed: str
    linked: str
    failed: str
    api_down: str

    no_roles: str
    which_role: str
    which_role_for: str
    btn_no_role: str
    which_category: str
    without_role: str
    how_long: str
    bad_minutes: str
    unknown: str
    role: str
    logged: str

    nothing_today: str
    nothing_period: str
    tracked: str
    rest: str
    highlights: str
    asleep: str
    paused: str
    counted_days: str

    highlight_usage: str
    highlight_saved: str
    nothing_to_undo: str
    undone: str
    reminder: str
    choose_language: str
    language_set: str

    account_line: str
    account: str
    btn_sign_out: str
    btn_sign_out_yes: str
    btn_cancel: str
    sign_out_confirm: str
    signed_out: str
    signed_in_still: str

    roles_title: str
    no_own_roles: str
    roles_hint: str
    statuses: dict[str, str]
    status_help: dict[str, str]
    categories: dict[str, str]
    role_card: str
    btn_new_role: str
    btn_back: str
    btn_log_role: str
    ask_role_name: str
    role_name_long: str
    role_name_taken: str
    ask_category: str
    role_added: str

    tests_title: str
    tests_about: str
    tests_private: str
    tests_all: str
    tests_topics: str
    test_no_answers: str
    test_answers: dict[str, str]
    test_yes: str
    test_claimed: str
    test_nothing: str
    test_none_yet: str
    test_items: str
    test_yes_of: str
    test_yes_answered: str
    test_can_do: str
    test_have_it: str
    test_same: str
    test_estimate: str
    test_unknown_share: str
    test_pick_number: str
    test_pick_group: str
    test_not_chosen: str
    test_at_least: str
    test_saved: str
    test_cleared: str
    btn_test_go: str
    btn_test_clear: str
    btn_test_list: str

    commands: dict[str, str]
    game: GameTexts


EN = Texts(
    game=GAME["en"],
    language_name="English",
    btn_log="Log time",
    btn_today="Today",
    btn_week="Week",
    btn_tests="Tests",
    btn_roles="Roles",
    btn_account="Account",
    btn_open_app="Open the app",
    hours="h",
    minutes="min",
    decimal=".",
    periods={"day": "Day", "week": "Week", "month": "Month", "year": "Year"},
    start_unlinked=(
        "You are not signed in.\n\n"
        "This is “Who Am I”: it shows where your time goes, role by role.\n\n"
        "To start, link your account:\n"
        "1. Open {url} and sign in.\n"
        "2. In the “Family” tab, press “Get a code for the bot”.\n"
        "3. Send me: /link 12345678"
    ),
    start_linked=(
        "{account}\n\n"
        "“{log}”: log time for a role\n"
        "“{today}”: what is logged today\n"
        "“{week}”: the wheel for the week\n"
        "“{tests}”: what you can do, and how many people can too\n"
        "“{roles}”: your roles, add a new one\n"
        "“{account_btn}”: who is signed in, sign out\n\n"
        "Also: /month, /hl text for a highlight of the day, /undo to remove the last entry, "
        "/language to change the language."
    ),
    link_usage="Send the code like this: /link 12345678",
    link_failed="Could not link: {error}",
    linked="Done, Telegram is linked.\n{account}\n\nPress “{roles}” to see and add your roles.",
    failed="That did not work: {error}",
    api_down="the server is not responding, try again a bit later",
    no_roles="You have no roles turned on. Press “{roles}” to turn one on or add a new one.",
    which_role="Which role?",
    which_role_for="{time}: which role?",
    btn_no_role="No role fits",
    which_category="Which category?",
    without_role="{category}, no role",
    how_long="How long? Press a button or type it, for example: 40, 1:30, 2h, 1h15",
    bad_minutes="I did not get how long that is. Examples: 40, 1:30, 2h, 1h15",
    unknown="I did not get that. Press “{log}” or just type the minutes, for example 60 or 1:30.",
    role="Role",
    logged="Logged: {role}, {time}.\nToday: {tracked} logged, {rest} for the rest.",
    nothing_today="Nothing logged yet.",
    nothing_period="Nothing logged in this period.",
    tracked="Logged: {time}",
    rest="The rest",
    highlights="Highlights:",
    asleep="asleep",
    paused="In paused roles: {time}",
    counted_days="Days with entries: {counted} of {days}",
    highlight_usage="Write it like this: /hl 50 push-ups",
    highlight_saved="Highlight saved: {text}",
    nothing_to_undo="There is nothing to remove today.",
    undone="Removed: {role}, {time}.",
    reminder="Nothing logged today yet. If you like, press “{log}”.",
    choose_language="Which language?",
    language_set="The bot and the website are now in English.",
    account_line="Account: {name} (login {login})",
    account="You are signed in.\n\nName: {name}\nLogin: {login}\nFamily: {household}",
    btn_sign_out="Sign out",
    btn_sign_out_yes="Yes, sign out",
    btn_cancel="Cancel",
    sign_out_confirm=(
        "Sign out of {login}? Your entries stay. "
        "To come back you will need a new code from the website."
    ),
    signed_out="You are signed out of {login}.",
    signed_in_still="Nothing has changed.",
    roles_title="Your roles",
    no_own_roles="No roles of your own yet. Add them: for example Dad, Gamer, Student.",
    roles_hint="Press a role to turn it on, pause it or turn it off.",
    statuses={
        "on": "On",
        "paused": "Pause",
        "off": "Off",
    },
    status_help={
        "on": "it is in the wheel",
        "paused": "you can log time, but it is not in the wheel",
        "off": "not part of you now, no time is logged",
    },
    categories={
        "work": "Work",
        "growth": "Growth",
        "life": "Family and loved ones",
        "body": "Body",
        "sleep": "Sleep",
        "leisure": "Leisure",
        "home": "Home",
        "other": "Other",
    },
    role_card="{role}\nCategory: {category}\nNow: {status}",
    btn_new_role="+ New role",
    btn_back="Back to roles",
    btn_log_role="Log time for it",
    ask_role_name="What is the role called? Type it, for example: Dad, Gamer, Student.",
    role_name_long="That is too long: at most {max} characters. Type a shorter name.",
    role_name_taken="You already have the role “{role}”. Type another name.",
    ask_category="“{role}”: which category?",
    role_added="The role “{role}” is added and turned on.",
    tests_title="Tests",
    tests_about="What you can do, and how many people can do the same. Only you see your answers.",
    tests_private="Tests work only in our private chat: here everyone would see your answers.",
    tests_all="All tests",
    tests_topics="Topics",
    test_no_answers="No answers yet",
    test_answers={"no": "No", "claimed": "I can", "proven": "Proven"},
    test_yes="Yes",
    test_claimed="Not proven",
    test_nothing="nothing yet",
    test_none_yet="Not yet",
    test_items="Items: {n}",
    test_yes_of="Yes: {yes} of {all}",
    test_yes_answered="{yes} of {all} answered",
    test_can_do="{share} can do this",
    test_have_it="{share} have this much",
    test_same="true for {share}",
    test_estimate="An estimate, there is no survey",
    test_unknown_share="Share unknown",
    test_pick_number="Press an item’s number to answer or change the answer.",
    test_pick_group="Press the number of your group. A new choice replaces the old one.",
    test_not_chosen="Not chosen yet",
    test_at_least="This much or more: {share}",
    test_saved="Saved: {item} — {answer}",
    test_cleared="Answer removed: {item}",
    btn_test_go="Answer in order",
    btn_test_clear="Remove the answer",
    btn_test_list="To the list",
    commands={
        "start": "Start and show the buttons",
        "log": "Log time",
        "today": "What is logged today",
        "week": "Wheel for the week",
        "month": "Wheel for the month",
        "tests": "What you can do, and how many people can too",
        "roles": "Your roles, add a new one",
        "me": "Who is signed in, sign out",
        "hl": "Highlight of the day: /hl text",
        "undo": "Remove the last entry",
        "language": "Change the language",
        "link": "Link your account: /link CODE",
    },
)

RU = Texts(
    game=GAME["ru"],
    language_name="Русский",
    btn_log="Внести время",
    btn_today="Сегодня",
    btn_week="Неделя",
    btn_tests="Тесты",
    btn_roles="Роли",
    btn_account="Аккаунт",
    btn_open_app="Открыть приложение",
    hours="ч",
    minutes="мин",
    decimal=",",
    periods={"day": "День", "week": "Неделя", "month": "Месяц", "year": "Год"},
    start_unlinked=(
        "Вход не выполнен.\n\n"
        "Это «Кто Я»: здесь видно, на что уходит твоё время по ролям.\n\n"
        "Чтобы начать, привяжи аккаунт:\n"
        "1. Открой {url} и войди.\n"
        "2. Во вкладке «Семья» нажми «Получить код для бота».\n"
        "3. Пришли мне: /link 12345678"
    ),
    start_linked=(
        "{account}\n\n"
        "«{log}» — внести время по роли\n"
        "«{today}» — что уже внесено за день\n"
        "«{week}» — колесо за неделю\n"
        "«{tests}» — что ты можешь и у скольких людей так же\n"
        "«{roles}» — твои роли, добавить новую\n"
        "«{account_btn}» — кто сейчас в боте, выйти\n\n"
        "Ещё: /month, /hl текст — хайлайт дня, /undo — убрать последний отрезок, "
        "/language — сменить язык."
    ),
    link_usage="Пришли код так: /link 12345678",
    link_failed="Не получилось привязать: {error}",
    linked=(
        "Готово, Telegram привязан.\n{account}\n\nНажми «{roles}», чтобы увидеть и добавить роли."
    ),
    failed="Не получилось: {error}",
    api_down="API недоступно, попробуй чуть позже",
    no_roles="У тебя нет включённых ролей. Нажми «{roles}», чтобы включить или добавить.",
    which_role="Какая роль?",
    which_role_for="{time} — какая роль?",
    btn_no_role="Нет подходящей роли",
    which_category="Какая категория?",
    without_role="{category}, без роли",
    how_long="Сколько? Нажми кнопку или напиши, например: 40, 1:30, 2ч, 1ч15",
    bad_minutes="Не понял, сколько это. Примеры: 40, 1:30, 2ч, 1ч15",
    unknown="Не понял. Нажми «{log}» или просто напиши минуты, например 60 или 1:30.",
    role="Роль",
    logged="Записал: {role} — {time}.\nЗа день учтено {tracked}, остальное {rest}.",
    nothing_today="Пока ничего не внесено.",
    nothing_period="За период ничего не внесено.",
    tracked="Учтено: {time}",
    rest="Остальное",
    highlights="Хайлайты:",
    asleep="спит",
    paused="На ролях на паузе: {time}",
    counted_days="Дней с записями: {counted} из {days}",
    highlight_usage="Напиши так: /hl 50 отжиманий",
    highlight_saved="Хайлайт записан: {text}",
    nothing_to_undo="За сегодня нечего убирать.",
    undone="Убрал: {role} — {time}.",
    reminder="За сегодня пока ничего не внесено. Если хочешь, нажми «{log}».",
    choose_language="Какой язык?",
    language_set="Бот и сайт теперь на русском.",
    account_line="Аккаунт: {name} (логин {login})",
    account="Вход выполнен.\n\nИмя: {name}\nЛогин: {login}\nСемья: {household}",
    btn_sign_out="Выйти",
    btn_sign_out_yes="Да, выйти",
    btn_cancel="Отмена",
    sign_out_confirm=(
        "Выйти из аккаунта {login}? Записи сохранятся. "
        "Чтобы вернуться, понадобится новый код с сайта."
    ),
    signed_out="Готово, бот больше не привязан к аккаунту {login}.",
    signed_in_still="Ничего не изменилось.",
    roles_title="Твои роли",
    no_own_roles="Своих ролей пока нет. Добавь их: например, Папа, Геймер, Школьник.",
    roles_hint="Нажми на роль, чтобы включить её, поставить на паузу или выключить.",
    statuses={
        "on": "Вкл",
        "paused": "Пауза",
        "off": "Выкл",
    },
    status_help={
        "on": "роль в колесе",
        "paused": "время можно вносить, но в колесо не идёт",
        "off": "сейчас не часть тебя, время не вносится",
    },
    categories={
        "work": "Работа",
        "growth": "Развитие",
        "life": "Семья и близкие",
        "body": "Тело",
        "sleep": "Сон",
        "leisure": "Досуг",
        "home": "Дом",
        "other": "Другое",
    },
    role_card="{role}\nКатегория: {category}\nСейчас: {status}",
    btn_new_role="+ Новая роль",
    btn_back="К ролям",
    btn_log_role="Внести в неё время",
    ask_role_name="Как называется роль? Напиши, например: Папа, Геймер, Школьник.",
    role_name_long="Слишком длинно: максимум символов {max}. Напиши короче.",
    role_name_taken="Роль «{role}» у тебя уже есть. Напиши другое название.",
    ask_category="«{role}»: какая категория?",
    role_added="Роль «{role}» добавлена и включена.",
    tests_title="Тесты",
    tests_about="Что ты можешь и у скольких людей так же. Ответы видишь только ты.",
    tests_private="Тесты работают только в личном чате со мной: здесь твои ответы увидели бы все.",
    tests_all="Все тесты",
    tests_topics="К темам",
    test_no_answers="Ответов пока нет",
    test_answers={"no": "Нет", "claimed": "Могу", "proven": "Проверено"},
    test_yes="Да",
    test_claimed="На словах",
    test_nothing="пока ничего",
    test_none_yet="Пока нет",
    test_items="Пунктов: {n}",
    test_yes_of="Да: {yes} из {all}",
    test_yes_answered="{yes} из {all} отвеченных",
    test_can_do="так могут {share}",
    test_have_it="столько у {share}",
    test_same="так у {share}",
    test_estimate="Оценка, опроса нет",
    test_unknown_share="Доля неизвестна",
    test_pick_number="Нажми номер пункта, чтобы ответить или поменять ответ.",
    test_pick_group="Нажми номер своей группы. Новый выбор заменит прежний.",
    test_not_chosen="Пока не выбрано",
    test_at_least="Столько или больше: {share}",
    test_saved="Записал: {item} — {answer}",
    test_cleared="Ответ убран: {item}",
    btn_test_go="Отвечать по порядку",
    btn_test_clear="Убрать ответ",
    btn_test_list="К списку",
    commands={
        "start": "Начать и показать кнопки",
        "log": "Внести время",
        "today": "Что внесено за сегодня",
        "week": "Колесо за неделю",
        "month": "Колесо за месяц",
        "tests": "Что ты можешь и у скольких людей так же",
        "roles": "Твои роли, добавить новую",
        "me": "Кто сейчас в боте, выйти",
        "hl": "Хайлайт дня: /hl текст",
        "undo": "Убрать последний отрезок",
        "language": "Сменить язык",
        "link": "Привязать аккаунт: /link КОД",
    },
)

IT = Texts(
    game=GAME["it"],
    language_name="Italiano",
    btn_log="Registra tempo",
    btn_today="Oggi",
    btn_week="Settimana",
    btn_tests="Test",
    btn_roles="Ruoli",
    btn_account="Account",
    btn_open_app="Apri l’app",
    hours="h",
    minutes="min",
    decimal=",",
    periods={"day": "Giorno", "week": "Settimana", "month": "Mese", "year": "Anno"},
    start_unlinked=(
        "Accesso non effettuato.\n\n"
        "Questo è «Chi sono»: mostra dove va il tuo tempo, ruolo per ruolo.\n\n"
        "Per iniziare, collega il tuo account:\n"
        "1. Apri {url} e accedi.\n"
        "2. Nella scheda «Famiglia» premi «Ottieni il codice per il bot».\n"
        "3. Mandami: /link 12345678"
    ),
    start_linked=(
        "{account}\n\n"
        "«{log}»: registra il tempo per un ruolo\n"
        "«{today}»: cosa hai registrato oggi\n"
        "«{week}»: la ruota della settimana\n"
        "«{tests}»: cosa sai fare e quante persone come te\n"
        "«{roles}»: i tuoi ruoli, aggiungine uno\n"
        "«{account_btn}»: chi è collegato, esci\n\n"
        "Inoltre: /month, /hl testo per un momento del giorno, /undo per togliere l’ultima voce, "
        "/language per cambiare lingua."
    ),
    link_usage="Manda il codice così: /link 12345678",
    link_failed="Collegamento non riuscito: {error}",
    linked=(
        "Fatto, Telegram è collegato.\n{account}\n\nPremi «{roles}» per vedere e aggiungere ruoli."
    ),
    failed="Non ha funzionato: {error}",
    api_down="il server non risponde, riprova tra poco",
    no_roles="Non hai ruoli attivi. Premi «{roles}» per attivarne o aggiungerne uno.",
    which_role="Quale ruolo?",
    which_role_for="{time}: quale ruolo?",
    btn_no_role="Nessun ruolo adatto",
    which_category="Quale categoria?",
    without_role="{category}, senza ruolo",
    how_long="Quanto? Premi un pulsante o scrivi, per esempio: 40, 1:30, 2h, 1h15",
    bad_minutes="Non ho capito quanto tempo è. Esempi: 40, 1:30, 2h, 1h15",
    unknown="Non ho capito. Premi «{log}» o scrivi solo i minuti, per esempio 60 o 1:30.",
    role="Ruolo",
    logged="Registrato: {role}, {time}.\nOggi: {tracked} registrati, {rest} per il resto.",
    nothing_today="Ancora niente di registrato.",
    nothing_period="Niente di registrato in questo periodo.",
    tracked="Registrato: {time}",
    rest="Il resto",
    highlights="Momenti:",
    asleep="dorme",
    paused="Nei ruoli in pausa: {time}",
    counted_days="Giorni con voci: {counted} su {days}",
    highlight_usage="Scrivi così: /hl 50 flessioni",
    highlight_saved="Momento salvato: {text}",
    nothing_to_undo="Oggi non c’è niente da togliere.",
    undone="Tolto: {role}, {time}.",
    reminder="Oggi non hai ancora registrato niente. Se vuoi, premi «{log}».",
    choose_language="Quale lingua?",
    language_set="Il bot e il sito ora sono in italiano.",
    account_line="Account: {name} (nome utente {login})",
    account="Accesso effettuato.\n\nNome: {name}\nNome utente: {login}\nFamiglia: {household}",
    btn_sign_out="Esci",
    btn_sign_out_yes="Sì, esci",
    btn_cancel="Annulla",
    sign_out_confirm=(
        "Uscire da {login}? Le voci restano. Per rientrare servirà un nuovo codice dal sito."
    ),
    signed_out="Fatto: il bot non è più collegato a {login}.",
    signed_in_still="Non è cambiato niente.",
    roles_title="I tuoi ruoli",
    no_own_roles="Non hai ancora ruoli tuoi. Aggiungili: per esempio Papà, Gamer, Studente.",
    roles_hint="Premi un ruolo per attivarlo, metterlo in pausa o disattivarlo.",
    statuses={
        "on": "Attivo",
        "paused": "Pausa",
        "off": "Spento",
    },
    status_help={
        "on": "il ruolo è nella ruota",
        "paused": "puoi registrare il tempo, ma non entra nella ruota",
        "off": "ora non fa parte di te, il tempo non si registra",
    },
    categories={
        "work": "Lavoro",
        "growth": "Crescita",
        "life": "Famiglia e affetti",
        "body": "Corpo",
        "sleep": "Sonno",
        "leisure": "Tempo libero",
        "home": "Casa",
        "other": "Altro",
    },
    role_card="{role}\nCategoria: {category}\nOra: {status}",
    btn_new_role="+ Nuovo ruolo",
    btn_back="Ai ruoli",
    btn_log_role="Registra tempo qui",
    ask_role_name="Come si chiama il ruolo? Scrivilo, per esempio: Papà, Gamer, Studente.",
    role_name_long="È troppo lungo: al massimo {max} caratteri. Scrivi un nome più corto.",
    role_name_taken="Hai già il ruolo «{role}». Scrivi un altro nome.",
    ask_category="«{role}»: quale categoria?",
    role_added="Il ruolo «{role}» è aggiunto e attivo.",
    tests_title="Test",
    tests_about="Cosa sai fare e quante persone sanno fare lo stesso. Le risposte le vedi solo tu.",
    tests_private="I test funzionano solo nella nostra chat privata: qui li vedrebbero tutti.",
    tests_all="Tutti i test",
    tests_topics="Ai temi",
    test_no_answers="Ancora nessuna risposta",
    test_answers={"no": "No", "claimed": "Ci riesco", "proven": "Verificato"},
    test_yes="Sì",
    test_claimed="A parole",
    test_nothing="ancora niente",
    test_none_yet="Non ancora",
    test_items="Voci: {n}",
    test_yes_of="Sì: {yes} su {all}",
    test_yes_answered="{yes} su {all} con risposta",
    test_can_do="ci riesce il {share}",
    test_have_it="ce l’ha il {share}",
    test_same="vale per il {share}",
    test_estimate="Una stima, non c’è un sondaggio",
    test_unknown_share="Quota sconosciuta",
    test_pick_number="Premi il numero di una voce per rispondere o cambiare la risposta.",
    test_pick_group="Premi il numero del tuo gruppo. La nuova scelta sostituisce la precedente.",
    test_not_chosen="Non ancora scelto",
    test_at_least="Così o di più: {share}",
    test_saved="Salvato: {item} — {answer}",
    test_cleared="Risposta tolta: {item}",
    btn_test_go="Rispondi in ordine",
    btn_test_clear="Togli la risposta",
    btn_test_list="All’elenco",
    commands={
        "start": "Inizia e mostra i pulsanti",
        "log": "Registra tempo",
        "today": "Cosa hai registrato oggi",
        "week": "Ruota della settimana",
        "month": "Ruota del mese",
        "tests": "Cosa sai fare e quante persone come te",
        "roles": "I tuoi ruoli, aggiungine uno",
        "me": "Chi è collegato, esci",
        "hl": "Momento del giorno: /hl testo",
        "undo": "Togli l’ultima voce",
        "language": "Cambia lingua",
        "link": "Collega l’account: /link CODICE",
    },
)

LANGUAGES = {"en": EN, "ru": RU, "it": IT}


def pick(code: str | None) -> str:
    """Язык из кода Telegram («ru», «en-US»). Незнакомый — английский."""
    short = (code or "").lower().split("-")[0]
    return short if short in LANGUAGES else DEFAULT_LANGUAGE
