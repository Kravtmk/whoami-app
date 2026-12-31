"""Тексты «Челленджей» в боте. Английский — эталон, как и в i18n.py.

Названия занятий те же, что на сайте челленджей (web/src/i18n, plans):
по ним сайт подбирает картинку.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class GameTexts:
    btn_game: str
    btn_today: str
    btn_week: str
    btn_wallet: str
    btn_more: str

    coin: tuple[str, str, str]  # одна, две, пять
    weekdays: tuple[str, ...]
    lengths: dict[int, str]
    plans: dict[str, tuple[str, ...]]
    trainings: tuple[str, ...]
    shots: dict[str, str]
    statuses: dict[str, str]

    off: str
    invited_only: str
    private_only: str
    welcome: str
    menu_shown: str
    more_shown: str

    no_game: str
    rules: str
    can_join: str
    invited: str
    invited_task: str
    btn_play: str
    btn_own_choice: str
    btn_join: str
    btn_decline: str
    declined: str

    pick_activity: str
    btn_own: str
    ask_own: str
    own_long: str
    ask_length: str
    pick_days: str
    btn_days_ok: str
    no_days: str
    confirm: str
    btn_days: str
    btn_stake: str
    ask_stake: str
    bad_stake: str
    no_coins: str
    joined: str
    joined_later: str
    forgot: str

    today_title: str
    yesterday: str
    nothing_today: str
    all_sent: str
    send_photo: str
    btn_open: str
    lost: str
    send_shot: str
    next_task: str
    still_left: str
    how_to_send: str
    or_done: str
    in_app: str
    sets: str
    btn_done: str
    btn_undo: str
    btn_replace: str
    got: str
    got_part: str
    marked: str
    undone: str
    send_new: str
    which_task: str
    replace_which: str
    nothing_to_send: str
    too_big: str
    wrong_file: str

    week_title: str
    starts: str
    member_days: str
    waiting_answer: str
    btn_call: str
    btn_notices_on: str
    btn_notices_off: str
    notices_on: str
    notices_off: str
    who_to_call: str
    nobody_to_call: str
    call_warning: str
    btn_call_anyway: str
    btn_back: str
    forward_this: str
    invitation: str
    invitation_link: str
    btn_call_again: str
    not_answered: str
    no_game_to_call: str
    called: str
    forward_again: str
    forward_quiet: str
    invitation_again: str

    wallet: str
    wallet_in_game: str
    wallet_savings: str

    n_invited: str
    n_accepted: str
    n_accepted_coins: str
    n_rejected: str
    n_reviewer: str
    n_left: str
    n_day_done: str
    n_day_missed: str
    n_day_carried: str
    n_day_refund: str
    n_balance: str
    n_balance_last: str
    n_bonus: str

    problems: dict[str, str]
    problem: str


EN = GameTexts(
    btn_game="Challenges",
    btn_today="📷 Send photo",
    btn_week="🏁 How it is going",
    btn_wallet="🪙 My coins",
    btn_more="More",
    coin=("coin", "coins", "coins"),
    weekdays=("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"),
    lengths={15: "15 minutes", 30: "half an hour", 60: "1 hour"},
    plans={
        "steps": ("10,000 steps",),
        "walk": ("Walking",),
        "yoga": ("Yoga",),
        "dance": ("Dance",),
        "workout": ("Workout",),
        "run": ("Running",),
        "bike": ("Cycling",),
        "swim": ("Swimming",),
        "exercise": ("Morning exercise",),
    },
    trainings=("Steady workout", "Many sets", "Hard workout", "Test", "Light day"),
    shots={
        "proof": "a photo or a video",
        "plan": "a photo of the plan: what you are going to do",
        "process": "a photo of the workout with your watch or app in view",
        "result": "a photo of the result: the screen of your watch or app",
    },
    statuses={
        "draft": "not everything is sent yet",
        "pending": "being checked",
        "accepted": "accepted",
        "rejected": "try again",
    },
    off="Challenges are not connected to this bot.",
    invited_only=(
        "Playing in this chat is for those whom the family admin has invited. "
        "You can always play in the Challenges app."
    ),
    private_only="The game works only in our private chat.",
    welcome=(
        "Hi, {name}! You are in: no login or password needed.\nEverything happens in this chat."
    ),
    menu_shown="Send your photos right here. The main button is below: “{button}”.",
    more_shown="All other buttons are below. To come back, press “{game}”.",
    no_game="There is no game yet. When you are invited, I will write here.",
    rules=(
        "<b>How it works</b>\n"
        "Every day you do your activity and send a photo here.\n"
        "Day accepted: your coins for it come back.\n"
        "Day missed: those who did theirs share your coins for that day."
    ),
    can_join="<b>{title}</b>\nPlaying: {names}.\nYou can join with your own activity and stake.",
    invited="<b>You are invited: {title}</b>\nPlaying: {names}.",
    invited_task="Your activity: {tasks}\nStake: <b>{stake}</b>. In your wallet: {balance}.",
    btn_play="I’m in, staking {stake}",
    btn_own_choice="Choose another activity",
    btn_join="Choose an activity",
    btn_decline="Not this time",
    declined="All right. Your coins are untouched.",
    pick_activity="What will you do?",
    btn_own="My own activity",
    ask_own="What is your activity? Type it, for example: climbing",
    own_long="That is too long. Type a shorter name.",
    ask_length="How long each time?",
    pick_days="Which days? Press a day to add or remove it.",
    btn_days_ok="Done",
    no_days="Pick at least one day.",
    confirm=(
        "<b>{activity}</b>\nDays: {days}.\n\n"
        "Stake: <b>{stake}</b>, that is {per_day} a day.\n"
        "In your wallet: {balance}, {left} will stay."
    ),
    btn_days="Other days",
    btn_stake="Other stake",
    ask_stake="How many coins for all your days? Type a number. In your wallet: {balance}.",
    bad_stake="Type a number from 1 to {max}.",
    no_coins=(
        "Your wallet is empty, so there is nothing to stake. Ask the family admin to add coins."
    ),
    joined="You are in!",
    joined_later="You are in! The first day is {day}, I will remind you in the evening.",
    forgot="I lost track of what you chose. Let’s start again.",
    today_title="<b>What to do today</b>",
    yesterday="yesterday",
    nothing_today="Nothing for today, have a rest.",
    all_sent="✅ Everything for today is sent. Nothing more to do.",
    send_photo="Do it and send {shot} here.",
    btn_open="Take a look",
    lost="I understand photos and the buttons below.",
    send_shot="{all} photos are needed, one at a time. Now send {shot}.",
    next_task="Next: {day}, {task}.",
    still_left="Still to do today: <b>{tasks}</b>.",
    how_to_send="📎 How: tap the paper clip below, choose a photo and send it to this chat.",
    or_done="A photo is optional: send one or press “{done}”.",
    in_app="Send this test in the Challenges app: it needs your number of repetitions.",
    sets="Sets: {sets}",
    btn_done="Done: {task}",
    btn_undo="Take back: {task}",
    btn_replace="Replace the photo: {task}",
    got="Got it: {task}. It is on its way to be checked.",
    got_part="Got it, {n} of {all}. Now send {shot}.",
    marked="Marked: {task}. It is on its way to be checked.",
    undone="Taken back: {task}.",
    send_new="Send the new photo here.",
    which_task="What is this photo for?",
    replace_which="Everything is already sent. Replace a photo?",
    nothing_to_send="There is nothing to send right now.",
    too_big="Telegram lets me take files up to 20 MB. Send a photo or a shorter video.",
    wrong_file="I can take a photo or a video.",
    week_title="<b>{title}</b>, day {day} of 7",
    starts="<b>{title}</b>, starts {day}",
    member_days="{name}: {done} of {all} days done",
    waiting_answer="Not answered yet: {names}",
    btn_call="Invite to the game",
    btn_notices_on="Send reminders here",
    btn_notices_off="Stop messages",
    notices_on="Reminders and results will come here.",
    notices_off="No more messages about the game.",
    who_to_call="Whom do we invite?",
    nobody_to_call="The whole family is already in the game.",
    call_warning=(
        "⚠️⚠️⚠️ <b>WARNING</b> ⚠️⚠️⚠️\n\n"
        "Photos and videos of <b>{name}</b> will go <b>through Telegram’s servers</b>, "
        "not only through your home computer.\n\n"
        "🔴 <b>If this is a child, think twice:</b> in the app their photos stay at home."
    ),
    btn_call_anyway="I understand, invite",
    btn_back="Back",
    forward_this="Forward the next message to {name}. Whoever opens the link enters as {name}.",
    invitation=(
        "<b>{name}, you are invited to the game of the week.</b>\n"
        "No app needed, everything is in the chat with the bot.\n\n{link}\n\n"
        "The chat opens: press <b>Start</b> at the bottom.\n\n"
        "The link is personal: it works once and lasts 24 hours."
    ),
    invitation_link="Join the game",
    btn_call_again="🔔 Invite again: {name}",
    not_answered="{name}, no answer yet",
    no_game_to_call="There is no game to join right now. Start one in the Challenges app.",
    called="Done: {name} is getting the invitation in the chat with this bot.",
    forward_quiet="{name} has messages from this bot turned off. Forward the next message.",
    forward_again="If it goes unnoticed, forward the next message.",
    invitation_again=(
        "<b>{name}, you are invited to the game of the week.</b>\n"
        "Choose your activity in the chat with the bot.\n\n{link}\n\n"
        "The chat opens: press <b>“Start”</b> below."
    ),
    wallet="In your wallet: <b>{balance}</b>",
    wallet_in_game="Still in the game: {amount}",
    wallet_savings="In savings: {amount}",
    n_invited="You are invited to play: <b>{title}</b>",
    n_accepted="<b>Accepted!</b> {task}.",
    n_accepted_coins="{coins} will come back: {when}.",
    n_rejected="<b>Try again</b>: {task}.\nWhy: {reason}\n\nSend a new photo here.",
    n_reviewer="Checked by: {name}.",
    n_left="Still to do today: <b>{tasks}</b>.\nSend a photo here before midnight.",
    n_day_done="{day}: all done, <b>+{coins}</b>.",
    n_day_missed="{day}: not done. Your {stake} went to those who did theirs.",
    n_day_carried="{day}: nobody was done, the coins move to the next day.",
    n_day_refund="{day}: nobody was done, what was left is shared by everyone: +{coins}.",
    n_balance="In your wallet: {balance}, still in the game: {in_game}.",
    n_balance_last="The game is over. In your wallet: {balance}.",
    n_bonus="The whole team made it through the week! Your bonus: <b>{coins}</b>.",
    problems={
        "not_enough": "there are not enough coins in the wallet",
        "already_playing": "you are already in the game",
        "game_over": "this game is over",
        "not_open": "this game cannot be joined halfway",
        "day_passed": "one of the days has already passed, choose again",
        "too_late": "it is too late to answer this invitation",
        "not_today": "this day is over",
        "already_accepted": "this is already accepted",
        "proof_type": "I can take a photo or a video",
        "not_found": "it is no longer there",
        "network": "the challenges server is not responding, try again a bit later",
        "whoami_down": "the server is not responding, try again a bit later",
    },
    problem="That did not work: {error}.",
)

RU = GameTexts(
    btn_game="Челленджи",
    btn_today="📷 Сдать фото",
    btn_week="🏁 Как идёт игра",
    btn_wallet="🪙 Мои монеты",
    btn_more="Ещё",
    coin=("монета", "монеты", "монет"),
    weekdays=("пн", "вт", "ср", "чт", "пт", "сб", "вс"),
    lengths={15: "15 минут", 30: "полчаса", 60: "1 час"},
    plans={
        "steps": ("10 000 шагов",),
        "walk": ("Прогулка",),
        "yoga": ("Йога",),
        "dance": ("Танец",),
        "workout": ("Тренировка",),
        "run": ("Бег",),
        "bike": ("Велосипед",),
        "swim": ("Плавание",),
        "exercise": ("Зарядка",),
    },
    trainings=(
        "Ровная тренировка",
        "Много подходов",
        "Тяжёлая тренировка",
        "Контрольный тест",
        "Лёгкий день",
    ),
    shots={
        "proof": "фото или видео",
        "plan": "фото плана: что собираешься сделать",
        "process": "фото тренировки, чтобы было видно часы или приложение",
        "result": "фото итога: экран часов или приложения",
    },
    statuses={
        "draft": "сдано ещё не всё",
        "pending": "на проверке",
        "accepted": "зачёт",
        "rejected": "нужно ещё раз",
    },
    off="«Челленджи» к этому боту не подключены.",
    invited_only=(
        "В этом чате играют те, кого позвал админ семьи. "
        "В приложении «Челленджи» играть можно всегда."
    ),
    private_only="Игра работает только в личном чате со мной.",
    welcome="Привет, {name}! Логин и пароль не нужны.\nВся игра в этом чате.",
    menu_shown="Фото присылай прямо сюда. Главная кнопка внизу: «{button}».",
    more_shown="Остальные кнопки внизу. Вернуться к игре: «{game}».",
    no_game="Игры пока нет. Когда тебя позовут, я напишу сюда.",
    rules=(
        "<b>Как играем</b>\n"
        "Каждый день делаешь своё занятие и присылаешь сюда фото.\n"
        "День засчитан: монеты за него вернулись.\n"
        "Пропуск: монеты этого дня делят те, кто сделал."
    ),
    can_join="<b>{title}</b>\nИграют: {names}.\nМожно войти со своим занятием и ставкой.",
    invited="<b>Тебя зовут играть: {title}</b>\nИграют: {names}.",
    invited_task="Твоё занятие: {tasks}\nСтавка: <b>{stake}</b>. В кошельке: {balance}.",
    btn_play="Играю, ставлю {stake}",
    btn_own_choice="Выбрать другое занятие",
    btn_join="Выбрать занятие",
    btn_decline="Не в этот раз",
    declined="Хорошо. Монеты не тронуты.",
    pick_activity="Чем займёшься?",
    btn_own="Своё занятие",
    ask_own="Как называется твоё занятие? Напиши, например: скалолазание",
    own_long="Слишком длинно. Напиши короче.",
    ask_length="Сколько длится каждый раз?",
    pick_days="В какие дни? Нажми на день, чтобы добавить или убрать.",
    btn_days_ok="Готово",
    no_days="Выбери хотя бы один день.",
    confirm=(
        "<b>{activity}</b>\nДни: {days}.\n\n"
        "Ставка: <b>{stake}</b>, в день на кону {per_day}.\n"
        "В кошельке: {balance}, останется {left}."
    ),
    btn_days="Другие дни",
    btn_stake="Другая ставка",
    ask_stake="Сколько монет ставишь на все свои дни? Напиши число. В кошельке: {balance}.",
    bad_stake="Напиши число от 1 до {max}.",
    no_coins="В кошельке пусто, ставить пока нечего. Попроси админа семьи добавить монет.",
    joined="Ты в игре!",
    joined_later="Ты в игре! Первый день: {day}. Вечером напомню.",
    forgot="Я потерял, что было выбрано. Давай сначала.",
    today_title="<b>Что сделать сегодня</b>",
    yesterday="вчера",
    nothing_today="На сегодня дел нет, отдыхай.",
    all_sent="✅ За сегодня всё сдано. Больше ничего делать не нужно.",
    send_photo="Сделай и пришли сюда {shot}.",
    btn_open="Посмотреть",
    lost="Я понимаю фото и кнопки внизу.",
    send_shot="Всего нужно фото: {all}, присылай по одному. Сейчас пришли {shot}.",
    next_task="Дальше: {day}, {task}.",
    still_left="Ещё осталось: <b>{tasks}</b>.",
    how_to_send="📎 Как: нажми скрепку внизу, выбери фото и отправь в этот чат.",
    or_done="Фото по желанию: пришли его или нажми «{done}».",
    in_app="Этот тест сдай в приложении «Челленджи»: там нужно вписать число повторов.",
    sets="Подходы: {sets}",
    btn_done="Готово: {task}",
    btn_undo="Отменить: {task}",
    btn_replace="Заменить фото: {task}",
    got="Принял: {task}. Отправил на проверку.",
    got_part="Принял, {n} из {all}. Теперь пришли {shot}.",
    marked="Отметил: {task}. Отправил на проверку.",
    undone="Отменил: {task}.",
    send_new="Пришли сюда новое фото.",
    which_task="За что это фото?",
    replace_which="Всё уже сдано. Заменить фото?",
    nothing_to_send="Сейчас сдавать нечего.",
    too_big="Telegram отдаёт мне файлы до 20 МБ. Пришли фото или видео покороче.",
    wrong_file="Подойдёт фото или видео.",
    week_title="<b>{title}</b>, день {day} из 7",
    starts="<b>{title}</b>, старт {day}",
    member_days="{name}: сдано дней {done} из {all}",
    waiting_answer="Пока без ответа: {names}",
    btn_call="Позвать в игру",
    btn_notices_on="Присылать сюда напоминания",
    btn_notices_off="Не присылать сообщения",
    notices_on="Напоминания и результаты будут приходить сюда.",
    notices_off="Больше не пишу об игре.",
    who_to_call="Кого зовём?",
    nobody_to_call="Вся семья уже в игре.",
    call_warning=(
        "⚠️⚠️⚠️ <b>ВНИМАНИЕ</b> ⚠️⚠️⚠️\n\n"
        "Фото и видео, которые пришлёт <b>{name}</b>, пойдут <b>через серверы Telegram</b>, "
        "а не только через ваш домашний компьютер.\n\n"
        "🔴 <b>Если это ребёнок, подумай дважды:</b> в приложении его снимки остаются дома."
    ),
    btn_call_anyway="Понимаю, позвать",
    btn_back="Назад",
    forward_this=(
        "Перешли следующее сообщение. Имя: {name}. Кто откроет ссылку, войдёт под этим именем."
    ),
    invitation=(
        "<b>{name}, тебя зовут в игру недели.</b>\n"
        "Приложение ставить не нужно, всё в чате с ботом.\n\n{link}\n\n"
        "Откроется чат: нажми внизу <b>«Старт»</b> или «Запустить».\n\n"
        "Ссылка личная: сработает один раз и живёт сутки."
    ),
    invitation_link="Войти в игру",
    btn_call_again="🔔 Позвать снова: {name}",
    not_answered="{name}, ещё без ответа",
    no_game_to_call="Сейчас нет игры, в которую можно войти. Начни её в приложении «Челленджи».",
    called="Готово: {name} получит приглашение в чате с этим ботом.",
    forward_quiet="{name}: сообщения от бота выключены. Перешли следующее сообщение.",
    forward_again="Если его не заметят, перешли следующее сообщение.",
    invitation_again=(
        "<b>{name}, тебя зовут в игру недели.</b>\n"
        "Выбери своё занятие в чате с ботом.\n\n{link}\n\n"
        "Откроется чат: нажми внизу <b>«Старт»</b> или «Запустить»."
    ),
    wallet="В кошельке: <b>{balance}</b>",
    wallet_in_game="Ещё в игре: {amount}",
    wallet_savings="В копилке: {amount}",
    n_invited="Тебя зовут играть: <b>{title}</b>",
    n_accepted="<b>Зачёт!</b> {task}.",
    n_accepted_coins="Монеты за день, {coins}, вернутся: {when}.",
    n_rejected="<b>Нужно ещё раз</b>: {task}.\nПочему: {reason}\n\nПришли сюда новое фото.",
    n_reviewer="Кто проверил: {name}.",
    n_left="Осталось на сегодня: <b>{tasks}</b>.\nПришли фото сюда, до полуночи успеешь.",
    n_day_done="{day}: всё сделано, <b>+{coins}</b>.",
    n_day_missed="{day}: не сдано. Ставка дня, {stake}, ушла тем, кто сделал.",
    n_day_carried="{day}: никто не сдал, монеты переходят на следующий день.",
    n_day_refund="{day}: никто не сдал, остаток поделили на всех: +{coins}.",
    n_balance="В кошельке: {balance}, ещё в игре: {in_game}.",
    n_balance_last="Игра закончилась. В кошельке: {balance}.",
    n_bonus="Вся команда прошла неделю! Твой бонус: <b>{coins}</b>.",
    problems={
        "not_enough": "в кошельке не хватает монет",
        "already_playing": "ты уже в игре",
        "game_over": "эта игра уже закончилась",
        "not_open": "в эту игру посреди недели не войти",
        "day_passed": "один из дней уже прошёл, выбери заново",
        "too_late": "ответить на это приглашение уже нельзя",
        "not_today": "этот день уже закончился",
        "already_accepted": "это уже принято",
        "proof_type": "подойдёт фото или видео",
        "not_found": "этого уже нет",
        "network": "сервер челленджей не отвечает, попробуй чуть позже",
        "whoami_down": "сервер не отвечает, попробуй чуть позже",
    },
    problem="Не получилось: {error}.",
)

IT = GameTexts(
    btn_game="Sfide",
    btn_today="📷 Invia foto",
    btn_week="🏁 Come va il gioco",
    btn_wallet="🪙 Le mie monete",
    btn_more="Altro",
    coin=("moneta", "monete", "monete"),
    weekdays=("lun", "mar", "mer", "gio", "ven", "sab", "dom"),
    lengths={15: "15 minuti", 30: "mezz'ora", 60: "1 ora"},
    plans={
        "steps": ("10.000 passi",),
        "walk": ("Passeggiata",),
        "yoga": ("Yoga",),
        "dance": ("Danza",),
        "workout": ("Allenamento",),
        "run": ("Corsa",),
        "bike": ("Bicicletta",),
        "swim": ("Nuoto",),
        "exercise": ("Ginnastica",),
    },
    trainings=(
        "Allenamento regolare",
        "Tante serie",
        "Allenamento duro",
        "Test",
        "Giorno leggero",
    ),
    shots={
        "proof": "una foto o un video",
        "plan": "una foto del piano: cosa farai",
        "process": "una foto dell’allenamento con l’orologio o l’app in vista",
        "result": "una foto del risultato: lo schermo dell’orologio o dell’app",
    },
    statuses={
        "draft": "manca ancora qualcosa",
        "pending": "in verifica",
        "accepted": "accettato",
        "rejected": "da rifare",
    },
    off="Le sfide non sono collegate a questo bot.",
    invited_only=(
        "In questa chat gioca chi è stato invitato dall’amministratore della famiglia. "
        "Nell’app Sfide si può giocare sempre."
    ),
    private_only="Il gioco funziona solo nella nostra chat privata.",
    welcome="Ciao, {name}! Non servono nome utente né password.\nTutto il gioco è in questa chat.",
    menu_shown="Manda le foto direttamente qui. Il pulsante principale è in basso: «{button}».",
    more_shown="Gli altri pulsanti sono qui sotto. Per tornare al gioco: «{game}».",
    no_game="Per ora non c’è nessun gioco. Quando ti invitano, ti scrivo qui.",
    rules=(
        "<b>Come si gioca</b>\n"
        "Ogni giorno fai la tua attività e mandi qui una foto.\n"
        "Giorno accettato: le tue monete tornano.\n"
        "Giorno saltato: le tue monete vanno a chi ha fatto la sua parte."
    ),
    can_join=(
        "<b>{title}</b>\nGiocano: {names}.\nPuoi entrare con la tua attività e la tua puntata."
    ),
    invited="<b>Ti invitano a giocare: {title}</b>\nGiocano: {names}.",
    invited_task="La tua attività: {tasks}\nPuntata: <b>{stake}</b>. Nel portafoglio: {balance}.",
    btn_play="Gioco, punto {stake}",
    btn_own_choice="Scegli un’altra attività",
    btn_join="Scegli l’attività",
    btn_decline="Non questa volta",
    declined="Va bene. Le monete non sono state toccate.",
    pick_activity="Cosa farai?",
    btn_own="Un’attività mia",
    ask_own="Come si chiama la tua attività? Scrivila, per esempio: arrampicata",
    own_long="È troppo lungo. Scrivi un nome più corto.",
    ask_length="Quanto dura ogni volta?",
    pick_days="In quali giorni? Premi un giorno per aggiungerlo o toglierlo.",
    btn_days_ok="Fatto",
    no_days="Scegli almeno un giorno.",
    confirm=(
        "<b>{activity}</b>\nGiorni: {days}.\n\n"
        "Puntata: <b>{stake}</b>, al giorno {per_day}.\n"
        "Nel portafoglio: {balance}, resteranno {left}."
    ),
    btn_days="Altri giorni",
    btn_stake="Altra puntata",
    ask_stake=(
        "Quante monete per tutti i tuoi giorni? Scrivi un numero. Nel portafoglio: {balance}."
    ),
    bad_stake="Scrivi un numero da 1 a {max}.",
    no_coins=(
        "Il portafoglio è vuoto. Chiedi all’amministratore della famiglia di aggiungere monete."
    ),
    joined="Sei in gioco!",
    joined_later="Sei in gioco! Il primo giorno: {day}. La sera te lo ricordo.",
    forgot="Ho perso quello che avevi scelto. Ricominciamo.",
    today_title="<b>Cosa fare oggi</b>",
    yesterday="ieri",
    nothing_today="Oggi niente da fare, riposati.",
    all_sent="✅ Per oggi hai consegnato tutto. Non c’è altro da fare.",
    send_photo="Fallo e manda qui {shot}.",
    btn_open="Guarda",
    lost="Capisco le foto e i pulsanti in basso.",
    send_shot="Servono {all} foto, una alla volta. Adesso manda {shot}.",
    next_task="Poi: {day}, {task}.",
    still_left="Resta da fare: <b>{tasks}</b>.",
    how_to_send="📎 Come: tocca la graffetta in basso, scegli la foto e inviala in questa chat.",
    or_done="La foto è facoltativa: mandala o premi «{done}».",
    in_app="Questo test si consegna nell’app Sfide: serve il numero di ripetizioni.",
    sets="Serie: {sets}",
    btn_done="Fatto: {task}",
    btn_undo="Annulla: {task}",
    btn_replace="Cambia la foto: {task}",
    got="Ricevuto: {task}. L’ho mandato in verifica.",
    got_part="Ricevuto, {n} di {all}. Ora manda {shot}.",
    marked="Segnato: {task}. L’ho mandato in verifica.",
    undone="Annullato: {task}.",
    send_new="Manda qui la nuova foto.",
    which_task="Per cosa è questa foto?",
    replace_which="È già tutto consegnato. Cambiare una foto?",
    nothing_to_send="Adesso non c’è niente da consegnare.",
    too_big="Telegram mi dà file fino a 20 MB. Manda una foto o un video più corto.",
    wrong_file="Va bene una foto o un video.",
    week_title="<b>{title}</b>, giorno {day} di 7",
    starts="<b>{title}</b>, inizio {day}",
    member_days="{name}: giorni fatti {done} su {all}",
    waiting_answer="Ancora senza risposta: {names}",
    btn_call="Invita al gioco",
    btn_notices_on="Manda qui i promemoria",
    btn_notices_off="Non mandare messaggi",
    notices_on="Promemoria e risultati arriveranno qui.",
    notices_off="Non scriverò più del gioco.",
    who_to_call="Chi invitiamo?",
    nobody_to_call="Tutta la famiglia è già nel gioco.",
    call_warning=(
        "⚠️⚠️⚠️ <b>ATTENZIONE</b> ⚠️⚠️⚠️\n\n"
        "Le foto e i video di <b>{name}</b> passeranno <b>dai server di Telegram</b>, "
        "non solo dal vostro computer di casa.\n\n"
        "🔴 <b>Se è un bambino, pensaci due volte:</b> nell’app le sue foto restano a casa."
    ),
    btn_call_anyway="Ho capito, invita",
    btn_back="Indietro",
    forward_this=(
        "Inoltra il prossimo messaggio. Nome: {name}. Chi apre il link entra con questo nome."
    ),
    invitation=(
        "<b>{name}, ti invitano al gioco della settimana.</b>\n"
        "Non serve nessuna app, è tutto nella chat con il bot.\n\n{link}\n\n"
        "Si apre la chat: premi <b>Avvia</b> in basso.\n\n"
        "Il link è personale: funziona una volta e dura 24 ore."
    ),
    invitation_link="Entra nel gioco",
    btn_call_again="🔔 Invita di nuovo: {name}",
    not_answered="{name}, ancora senza risposta",
    no_game_to_call="Ora non c’è un gioco in cui entrare. Inizialo nell’app Sfide.",
    called="Fatto: {name} riceverà l’invito nella chat con questo bot.",
    forward_quiet="{name} ha disattivato i messaggi del bot. Inoltra il prossimo messaggio.",
    forward_again="Se passa inosservato, inoltra il prossimo messaggio.",
    invitation_again=(
        "<b>{name}, ti invitano al gioco della settimana.</b>\n"
        "Scegli la tua attività nella chat con il bot.\n\n{link}\n\n"
        "Si apre la chat: premi <b>«Avvia»</b> in basso."
    ),
    wallet="Nel portafoglio: <b>{balance}</b>",
    wallet_in_game="Ancora in gioco: {amount}",
    wallet_savings="Nel salvadanaio: {amount}",
    n_invited="Ti invitano a giocare: <b>{title}</b>",
    n_accepted="<b>Accettato!</b> {task}.",
    n_accepted_coins="Le monete del giorno, {coins}, tornano: {when}.",
    n_rejected="<b>Da rifare</b>: {task}.\nPerché: {reason}\n\nManda qui una nuova foto.",
    n_reviewer="Verifica di: {name}.",
    n_left="Manca per oggi: <b>{tasks}</b>.\nManda qui una foto entro mezzanotte.",
    n_day_done="{day}: tutto fatto, <b>+{coins}</b>.",
    n_day_missed="{day}: non consegnato. La puntata del giorno, {stake}, va a chi ce l’ha fatta.",
    n_day_carried="{day}: nessuno ha consegnato, le monete passano al giorno dopo.",
    n_day_refund="{day}: nessuno ha consegnato, il resto è diviso fra tutti: +{coins}.",
    n_balance="Nel portafoglio: {balance}, ancora in gioco: {in_game}.",
    n_balance_last="Il gioco è finito. Nel portafoglio: {balance}.",
    n_bonus="Tutta la squadra ha completato la settimana! Il tuo bonus: <b>{coins}</b>.",
    problems={
        "not_enough": "nel portafoglio non ci sono abbastanza monete",
        "already_playing": "sei già in gioco",
        "game_over": "questo gioco è finito",
        "not_open": "in questo gioco non si entra a metà settimana",
        "day_passed": "uno dei giorni è già passato, scegli di nuovo",
        "too_late": "è tardi per rispondere a questo invito",
        "not_today": "questo giorno è finito",
        "already_accepted": "è già accettato",
        "proof_type": "va bene una foto o un video",
        "not_found": "non c’è più",
        "network": "il server delle sfide non risponde, riprova tra poco",
        "whoami_down": "il server non risponde, riprova tra poco",
    },
    problem="Non ha funzionato: {error}.",
)

GAME = {"en": EN, "ru": RU, "it": IT}
