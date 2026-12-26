"""
Қаржылық логика: санаттар, қазақша хабарламаларды талдау (парсинг),
күнделікті лимитті есептеу және жеке үнемдеу кеңестері.
"""

from __future__ import annotations

import re
from datetime import date
from typing import Any

CATEGORIES: dict[str, dict[str, str]] = {
    "тамақтану": {
        "key": "тамақтану",
        "name": "Тамақтану",
        "name_kk": "Тамақтану",
        "name_ru": "Еда",
        "icon": "🍽️",
        "color": "#f97316",
    },
    "көлік": {
        "key": "көлік",
        "name": "Көлік",
        "name_kk": "Көлік",
        "name_ru": "Транспорт",
        "icon": "🚌",
        "color": "#3b82f6",
    },
    "ойын-сауық": {
        "key": "ойын-сауық",
        "name": "Ойын-сауық",
        "name_kk": "Ойын-сауық",
        "name_ru": "Развлечения",
        "icon": "🎮",
        "color": "#a855f7",
    },
    "киім-кешек": {
        "key": "киім-кешек",
        "name": "Киім-кешек",
        "name_kk": "Киім-кешек",
        "name_ru": "Одежда",
        "icon": "👕",
        "color": "#ec4899",
    },
    "оқу": {
        "key": "оқу",
        "name": "Оқу",
        "name_kk": "Оқу",
        "name_ru": "Учёба",
        "icon": "📚",
        "color": "#10b981",
    },
    "аударымдар": {
        "key": "аударымдар",
        "name": "Аударымдар",
        "name_kk": "Аударымдар",
        "name_ru": "Переводы",
        "icon": "💸",
        "color": "#06b6d4",
    },
    "басқа": {
        "key": "басқа",
        "name": "Басқа",
        "name_kk": "Басқа",
        "name_ru": "Другое",
        "icon": "📦",
        "color": "#64748b",
    },
}

CATEGORY_KEYWORDS: dict[str, tuple[str, ...]] = {
    "тамақтану": (
        "тамақ",
        "тамақтану",
        "ас",
        "асхана",
        "кофе",
        "шәй",
        "шай",
        "нан",
        "су",
        "сусын",
        "донер",
        "дөнер",
        "шаурма",
        "бургер",
        "пицца",
        "суши",
        "кафе",
        "ресторан",
        "түскі",
        "кешкі",
        "таңғы",
        "азық",
        "азық-түлік",
        "дүкен",
        "маркет",
        "магнум",
        "magnum",
        "small",
        "самса",
        "палау",
        "лагман",
        "лағман",
        "тәтті",
        "балмұздақ",
        "шоколад",
        "кола",
        "сок",
        "шырын",
        "сэндвич",
        "бауырсақ",
        "манты",
        "бәліш",
        "еда",
        "обед",
        "ужин",
        "завтрак",
        "столовая",
        "galmart",
        "anvar",
        "анвар",
        "skif",
        "dina",
        "дина",
        "arbuz",
        "wolt",
        "glovo",
        "yandex.eda",
        "yandex eda",
        "chocofood",
        "kfc",
        "burger",
        "hardees",
        "bahandi",
        "баханди",
        "salam bro",
        "dodo",
        "додо",
        "starbucks",
        "coffee",
        "urbo",
        "zebra",
        "kulikov",
        "куликов",
        "supermarket",
        "minimarket",
        "produkt",
        "продукт",
        "bakery",
        "doner",
        "sushi",
        "pizza",
        "cafe",
        "restoran",
        "bistro",
    ),
    "көлік": (
        "көлік",
        "такси",
        "автобус",
        "жол",
        "жолақы",
        "метро",
        "яндекс",
        "yandex.go",
        "yandex go",
        "yandex.taxi",
        "yandex",
        "индрайв",
        "indrive",
        "uber",
        "оңай",
        "onai",
        "onay",
        "on-ay",
        "avtobys",
        "transcard",
        "cts",
        "almaty metro",
        "whoosh",
        "bolt",
        "проезд",
        "проездной",
        "бензин",
        "жанармай",
        "helios",
        "qazaq oil",
        "sinooil",
        "royal petrol",
        "kazmunaygas",
        "самокат",
        "велосипед",
        "билет",
        "пойыз",
        "поезд",
        "ұшақ",
        "air astana",
        "flyarystan",
        "scat",
        "ktz",
        "aviata",
        "chocotravel",
        "транспорт",
    ),
    "ойын-сауық": (
        "ойын-сауық",
        "ойын",
        "кино",
        "kinopark",
        "kinoplexx",
        "chaplin",
        "kino.kz",
        "ticketon",
        "тикетон",
        "демалыс",
        "достар",
        "караоке",
        "karaoke",
        "боулинг",
        "bowling",
        "бильярд",
        "billiard",
        "концерт",
        "театр",
        "клуб",
        "club",
        "бар",
        "pub",
        "кальян",
        "netflix",
        "spotify",
        "youtube",
        "yandex plus",
        "kinopoisk",
        "megogo",
        "discord",
        "twitch",
        "жазылым",
        "подписка",
        "steam",
        "комп",
        "компьютер",
        "ps5",
        "playstation",
        "xbox",
        "парк",
        "саябақ",
        "серуен",
        "сыйлық",
        "гүл",
    ),
    "киім-кешек": (
        "киім-кешек",
        "киім",
        "кешек",
        "аяқ киім",
        "кроссовка",
        "бәтеңке",
        "күрте",
        "куртка",
        "жейде",
        "шалбар",
        "джинсы",
        "футболка",
        "жемпір",
        "кофта",
        "сөмке",
        "рюкзак",
        "бас киім",
        "шұлық",
        "аксессуар",
        "косметика",
        "әтір",
        "парфюм",
        "шаш",
        "барбершоп",
        "barbershop",
        "barber",
        "салон",
        "salon",
        "zara",
        "bershka",
        "pull&bear",
        "stradivarius",
        "waikiki",
        "defacto",
        "koton",
        "nike",
        "adidas",
        "puma",
        "reebok",
        "sportmaster",
        "спортмастер",
        "intertop",
        "kimex",
        "lamoda",
        "wildberries",
        "ozon",
        "goldapple",
        "mon amie",
    ),
    "оқу": (
        "оқу",
        "кітап",
        "дәптер",
        "қалам",
        "курс",
        "курстар",
        "принтер",
        "баспа",
        "распечатка",
        "көшірме",
        "ксерокс",
        "конспект",
        "репетитор",
        "емтихан",
        "университет",
        "university",
        "aitu",
        "kbtu",
        "sdu",
        "kaznu",
        "колледж",
        "кеңсе",
        "канцтовары",
        "meloman",
        "меломан",
        "marwin",
        "марвин",
        "flip.kz",
        "abdi",
        "абди",
        "coursera",
        "udemy",
        "stepik",
        "openai",
        "chatgpt",
        "claude",
        "notion",
        "github",
        "флешка",
        "интернет",
        "тариф",
        "байланыс",
        "beeline",
        "kcell",
        "activ",
        "tele2",
        "altel",
        "kazakhtelecom",
    ),
    "аударымдар": (
        "аударым",
        "аударымдар",
        "аудардым",
        "аударды",
        "перевод",
        "переводы",
        "перевел",
        "перевёл",
        "перевела",
        "скинул",
        "скинула",
        "отправил",
        "отправила",
        "жібердім",
        "жіберді",
        "пришло",
        "түсті",
        "маған",
        "қарыз",
        "долг",
    ),
    "басқа": (
        "басқа",
        "дәрі",
        "дәріхана",
        "коммунал",
        "пәтер",
        "жатақхана",
        "өзге",
    ),
}

CATEGORY_ADVICE: dict[str, list[dict[str, str]]] = {
    "тамақтану": [
        {
            "title": "Үйден тамақ дайындап алып жүріңіз",
            "text": "Асхана мен кафеге күнде бару айлық бюджеттің үлкен бөлігін жейді. Ланчбокспен үйден тамақ алып жүрсеңіз, айына 15 000–25 000 ₸ үнемдеуге болады.",
        },
        {
            "title": "Кофе мен сусындарды бақылаңыз",
            "text": "Күніне 900 ₸ тұратын кофе айына ~27 000 ₸ болады. Термосқа үйде дайындалған шай немесе кофе құйып алыңыз.",
        },
        {
            "title": "Азық-түлікті тізіммен сатып алыңыз",
            "text": "Дүкенге аш күйде кірмеңіз және алдын ала апталық тізім жасап алыңыз — бұл импульсивті сатып алуларды 30%-ға азайтады.",
        },
    ],
    "көлік": [
        {
            "title": "Такси орнына қоғамдық көлік пен жол жүру билетін қолданыңыз",
            "text": "Студенттік жол жүру билеті (проездной) немесе автобус таксиден 5–10 есе арзан. Таксиді тек шұғыл жағдайда ғана шақырыңыз.",
        },
        {
            "title": "Жол уақытын алдын ала жоспарлаңыз",
            "text": "Кешігіп қалмау үшін 15 минут ерте шықсаңыз, қымбат таксиге тапсырыс берудің қажеті болмайды.",
        },
        {
            "title": "Жақын қашықтыққа жаяу жүріңіз",
            "text": "1–2 аялдаманы жаяу жүріп өту денсаулыққа да пайдалы, ай соңында көлік шығынын да айтарлықтай азайтады.",
        },
    ],
    "ойын-сауық": [
        {
            "title": "Ойын-сауыққа апталық лимит қойыңыз",
            "text": "Достармен кездесу мен демалысқа айлық бюджеттің 15%-ынан артық жұмсамауға тырысыңыз.",
        },
        {
            "title": "Студенттік жеңілдіктерді пайдаланыңыз",
            "text": "Кинотеатрларда, мұражайларда және мәдени орындарда студенттік билетпен 20–50% жеңілдіктер жиі беріледі.",
        },
        {
            "title": "Артық жазылымдарды (подписка) тексеріңіз",
            "text": "Қолданбайтын сервистер мен жазылымдарды өшіріңіз немесе достармен отбасылық тарифке бірігіңіз.",
        },
    ],
    "киім-кешек": [
        {
            "title": "«24 сағат ережесін» қолданыңыз",
            "text": "Ұнаған киімді бірден алмай, бір тәулік ойланыңыз. Көп жағдайда импульсивті қалау басылып, ақшаңыз үнемделеді.",
        },
        {
            "title": "Маусымдық жеңілдіктерді күтіңіз",
            "text": "Негізгі киімдерді маусым соңындағы жеңілдіктер кезінде алу бюджеттің 30–40%-ын сақтауға көмектеседі.",
        },
        {
            "title": "Капсулалық гардероб жинаңыз",
            "text": "Бір-бірімен оңай үйлесетін сапалы базалық киімдер артық сатып алулардан қорғайды.",
        },
    ],
    "оқу": [
        {
            "title": "Электронды оқулықтар мен кітапхананы пайдаланыңыз",
            "text": "Қымбат кітаптарды сатып алмас бұрын университет кітапханасынан немесе электронды нұсқасын іздеп көріңіз.",
        },
        {
            "title": "Қағазға шығаруды оңтайландырыңыз",
            "text": "Конспектілер мен оқу материалдарын планшет/ноутбукта сақтау немесе екі жақты басып шығару ақшаны үнемдейді.",
        },
        {
            "title": "Тегін білім беру ресурстарын қолданыңыз",
            "text": "Coursera (Financial Aid), Stepik және студенттерге арналған GitHub Student Pack сияқты тегін мүмкіндіктерді пайдаланыңыз.",
        },
    ],
    "аударымдар": [
        {
            "title": "Адамдарға аударымдарды қадағалаңыз",
            "text": "Ұсақ аударымдар (100–2000 ₸) ай соңында үлкен сомаға жиналады. «Аударымдар» бөлімінен кімге қанша жібергеніңізді тексеріп отырыңыз.",
        },
        {
            "title": "Ортақ шығындарды белгілеп отырыңыз",
            "text": "Достармен түскі ас немесе таксиге аударғанда алушының атын жазып қойсаңыз, бюджетті талдау оңай болады.",
        },
    ],
    "басқа": [
        {
            "title": "Ұсақ шығындарды нақтылап жазыңыз",
            "text": "«Басқа» санатына кететін ұсақ ақшалар ай соңында үлкен сомаға айналады. Әр тратаға қысқаша түсініктеме жазып отырыңыз.",
        },
        {
            "title": "Ай сайын 10% қор жинаңыз",
            "text": "Стипендия немесе табыс түскен күні бірден 10%-ын бөлек шотқа аударып қою — қаржылық қауіпсіздіктің негізі.",
        },
        {
            "title": "Аптасына бір рет «шығынсыз күн» өткізіңіз",
            "text": "Аптаның бір күні ештеңе сатып алмауды әдетке айналдырсаңыз, өзін-өзі бақылау дағдысы тез қалыптасады.",
        },
    ],
}

GENERAL_TIPS: list[dict[str, str]] = [
    {
        "title": "50 / 30 / 20 ережесін байқап көріңіз",
        "text": "Бюджеттің 50%-ын қажеттіліктерге (тамақ, жол), 30%-ын қалауларға, ал 20%-ын жинаққа немесе оқуға бөліңіз.",
    },
    {
        "title": "Шығынды сол сәтте тіркеңіз",
        "text": "Чатқа «Кофе 900» немесе «Такси 1200» деп 2 секундта жазып қойсаңыз, ай соңында ақшаның қайда кеткенін анық көресіз.",
    },
]

CATEGORY_ADVICE_RU: dict[str, list[dict[str, str]]] = {
    "тамақтану": [
        {
            "title": "Готовьте дома и берите еду с собой",
            "text": "Ежедневные походы в столовую и кафе съедают большую часть бюджета. Ланчбокс из дома экономит 15 000–25 000 ₸ в месяц.",
        },
        {
            "title": "Контролируйте кофе и напитки",
            "text": "Кофе за 900 ₸ каждый день — это ~27 000 ₸ в месяц. Попробуйте брать чай или кофе в термосе.",
        },
        {
            "title": "Покупайте продукты по списку",
            "text": "Не ходите в магазин голодным и составляйте список на неделю — это снижает импульсивные покупки на 30%.",
        },
    ],
    "көлік": [
        {
            "title": "Используйте проездной вместо такси",
            "text": "Студенческий проездной и автобус в 5–10 раз дешевле такси. Оставляйте такси только на срочные случаи.",
        },
        {
            "title": "Выходите на 15 минут раньше",
            "text": "Запас времени избавляет от необходимости вызывать дорогое такси из-за опоздания.",
        },
        {
            "title": "Проходите 1–2 остановки пешком",
            "text": "Это полезно для здоровья и заметно снижает расходы на транспорт к концу месяца.",
        },
    ],
    "ойын-сауық": [
        {
            "title": "Поставьте недельный лимит на отдых",
            "text": "Старайтесь тратить на развлечения и встречи с друзьями не более 15% месячного бюджета.",
        },
        {
            "title": "Пользуйтесь студенческими скидками",
            "text": "По студенческому билету в кино, музеях и на мероприятиях часто действуют скидки 20–50%.",
        },
        {
            "title": "Проверьте активные подписки",
            "text": "Отключите сервисы, которыми редко пользуетесь, или объединитесь с друзьями в семейный тариф.",
        },
    ],
    "киім-кешек": [
        {
            "title": "Используйте «правило 24 часов»",
            "text": "Не покупайте понравившуюся вещь сразу — подождите сутки. Часто импульсивное желание проходит.",
        },
        {
            "title": "Ждите сезонных распродаж",
            "text": "Покупка базовых вещей на распродажах помогает сохранить 30–40% бюджета.",
        },
        {
            "title": "Собирайте капсульный гардероб",
            "text": "Базовые вещи, которые легко сочетаются друг с другом, избавляют от лишних трат.",
        },
    ],
    "оқу": [
        {
            "title": "Используйте электронные учебники и библиотеку",
            "text": "Перед покупкой дорогих книг проверьте университетскую библиотеку или электронную версию.",
        },
        {
            "title": "Экономьте на печати",
            "text": "Храните конспекты на ноутбуке/планшете или используйте двустороннюю печать.",
        },
        {
            "title": "Пользуйтесь бесплатными ресурсами",
            "text": "Coursera Financial Aid, Stepik и GitHub Student Pack дают студентам множество бесплатных инструментов.",
        },
    ],
    "аударымдар": [
        {
            "title": "Контролируйте переводы людям",
            "text": "Мелкие переводы по 100–2000 ₸ незаметно складываются в крупную сумму. Проверяйте раздел «Переводы», чтобы видеть, кому и сколько вы отправили.",
        },
        {
            "title": "Подписывайте переводы друзьям",
            "text": "Указывайте имя получателя — так проще отслеживать долги и совместные траты.",
        },
    ],
    "басқа": [
        {
            "title": "Уточняйте мелкие траты",
            "text": "Мелкие покупки в категории «Другое» незаметно складываются в крупную сумму. Добавляйте короткий комментарий.",
        },
        {
            "title": "Откладывайте 10% сразу",
            "text": "В день получения стипендии или дохода переводите 10% в резерв — это основа финансовой подушки.",
        },
        {
            "title": "Устраивайте «день без трат»",
            "text": "Один день в неделю без покупок отлично тренирует финансовую дисциплину.",
        },
    ],
}

GENERAL_TIPS_RU: list[dict[str, str]] = [
    {
        "title": "Попробуйте правило 50 / 30 / 20",
        "text": "50% бюджета — на базовые нужды (еда, транспорт), 30% — на желания, 20% — в накопления или учёбу.",
    },
    {
        "title": "Записывайте траты сразу",
        "text": "Напишите в чат «Кофе 900» или «Такси 1200» за 2 секунды — к концу месяца вы точно увидите, куда уходят деньги.",
    },
]


def format_tenge(amount: float) -> str:
    """Соманы әдемі форматтау: 80 000 ₸"""
    rounded = round(amount)
    return f"{rounded:,}".replace(",", " ") + " ₸"


def get_category_info(category_key: str, lang: str = "kk") -> dict[str, str]:
    base = CATEGORIES.get(category_key, CATEGORIES["басқа"])
    localized_name = base["name_ru"] if lang == "ru" else base["name_kk"]
    return {
        "key": base["key"],
        "name": localized_name,
        "name_kk": base["name_kk"],
        "name_ru": base["name_ru"],
        "icon": base["icon"],
        "color": base["color"],
    }


def get_categories_list(lang: str = "kk") -> list[dict[str, str]]:
    return [get_category_info(key, lang) for key in CATEGORIES]


def detect_category(text: str) -> str:
    """Мәтін ішіндегі кілт сөздер арқылы санатты анықтайды."""
    lowered = text.lower().strip()
    if not lowered:
        return "басқа"

    # Алдымен нақты санат атауымен салыстыру
    for cat_key, meta in CATEGORIES.items():
        if cat_key == lowered or meta["name"].lower() == lowered:
            return cat_key

    # Көп сөзді тіркестерді тексеру (мысалы: "аяқ киім", "бас киім")
    for cat_key, keywords in CATEGORY_KEYWORDS.items():
        for kw in keywords:
            if " " in kw and kw in lowered:
                return cat_key

    # Мәтіндегі сөздерді ретімен тексеру (алғашқы негізгі сөз басым)
    tokens = re.findall(r"[а-яәіңғүұқөһa-z0-9-]+", lowered)
    for token in tokens:
        for cat_key, keywords in CATEGORY_KEYWORDS.items():
            if token in keywords:
                return cat_key
        for cat_key, keywords in CATEGORY_KEYWORDS.items():
            for kw in keywords:
                if " " not in kw and len(kw) >= 4 and token.startswith(kw):
                    return cat_key
    return "басқа"


INCOMING_TRANSFER_RE = re.compile(
    r"(?:^|\s)(?:маған\s+(?:аударды|жіберді|түсті)|түсті(?:\s+от)?|мне\s+(?:перев[её]л[аи]?|скинул[аи]?|отправил[аи]?)|пришло\s+от|перевод\s+от|от\s+)(?=\s|$)",
    re.IGNORECASE,
)

TRANSFER_PREFIX_RE = re.compile(
    r"^(?:маған\s+(?:аударды|жіберді|түсті)|мне\s+(?:перев[её]л[аи]?|скинул[аи]?|отправил[аи]?)|пришло\s+от|перевод\s+от|аударым(?:дар)?|аудардым?|жібердім?|түсті|перевод(?:ы)?|перев[её]л[аи]?|скинул[аи]?|отправил[аи]?|от)\s+",
    re.IGNORECASE,
)


def extract_transfer_info(category: str, desc: str) -> tuple[str, str]:
    """
    'аударымдар' санаты үшін (recipient, direction) қайтарады:
      - 'Перевод Еркебулан Т' -> ('Еркебулан Т', 'out')
      - 'Мне перевел Еркебулан Т' / 'Маған жіберді Еркебулан Т' -> ('Еркебулан Т', 'in')
    """
    if category != "аударымдар":
        return "", "out"
    direction = "in" if INCOMING_TRANSFER_RE.search(desc.strip()) else "out"
    cleaned = desc.strip()
    for _ in range(3):
        updated = TRANSFER_PREFIX_RE.sub("", cleaned).strip(" -–—:,.!?")
        if updated == cleaned:
            break
        cleaned = updated
    return cleaned[:80], direction


def extract_transfer_recipient(category: str, desc: str) -> str:
    """Егер санат 'аударымдар' болса, мәтіннен алушының/жіберушінің атын бөліп алады."""
    recipient, _ = extract_transfer_info(category, desc)
    return recipient


def parse_quick_expense(text: str) -> tuple[str, float, str] | None:
    """
    Бір хабарламадан шығынды таниды:
      - 'Тамақ 1500' -> ('тамақтану', 1500.0, 'Тамақ')
      - 'Такси 1 200 тг' -> ('көлік', 1200.0, 'Такси')
      - '1500 кофе' -> ('тамақтану', 1500.0, 'кофе')
      - 'Асханадан түскі ас 1450' -> ('тамақтану', 1450.0, 'Асханадан түскі ас')
    """
    cleaned = text.strip()
    if not cleaned:
        return None

    # Соманы табу (соңында немесе басында тұрған сан, мысалы: 1500, 1 500, 1500.5, 1500₸, 1500 тг)
    amount_pattern = re.compile(
        r"(?<!\w)(\d{1,3}(?:[ \u00a0]\d{3})+|\d+(?:[.,]\d{1,2})?)\s*(?:₸|тг|тенге|теңге|kzt)?(?!\w)",
        re.IGNORECASE,
    )
    matches = list(amount_pattern.finditer(cleaned))
    if not matches:
        return None

    # Әдетте сома хабарламаның соңында не басында болады; соңғы санды аламыз
    chosen = matches[-1]
    raw_num = chosen.group(1).replace(" ", "").replace("\u00a0", "").replace(",", ".")
    try:
        amount = float(raw_num)
    except ValueError:
        return None

    if amount <= 0 or amount > 100_000_000:
        return None

    # Соманы мәтіннен алып тастап, сипаттама/санат бөлігін қалдырамыз
    desc = (cleaned[: chosen.start()] + " " + cleaned[chosen.end() :]).strip()
    desc = re.sub(r"\s+", " ", desc).strip(" -–—,.:;")

    if not desc:
        # Тек сан жазылса, тез енгізу емес (бюджет немесе басқа енгізу болуы мүмкін)
        return None

    category = detect_category(desc)
    return category, amount, desc


def calculate_budget_metrics(
    monthly_budget: float,
    month_spent: float,
    today_spent: float,
    today_date: date | None = None,
) -> dict[str, Any]:
    """
    Айлық қалдық пен күнделікті лимитті есептейді.
    Формула:
      - Қалған бюджет = Айлық бюджет - Осы айда жұмсалған
      - Күнделікті лимит (бүгінге) = (Бүгінгі күнге дейін қалған бюджет) / (Ай соңына дейінгі күндер)
      - Бүгінгі қалдық = Бүгінгі лимит - Бүгін жұмсалған
    """
    today = today_date or date.today()
    next_month = (
        date(today.year + 1, 1, 1)
        if today.month == 12
        else date(today.year, today.month + 1, 1)
    )
    days_left = max(1, (next_month - today).days)

    remaining_budget = monthly_budget - month_spent
    spent_before_today = max(0.0, month_spent - today_spent)
    budget_start_of_today = monthly_budget - spent_before_today

    if monthly_budget > 0:
        daily_limit = max(0.0, budget_start_of_today / days_left)
        raw_daily_limit = max(0.0, remaining_budget / days_left)
        today_remaining = daily_limit - today_spent
        daily_progress = min(100.0, (today_spent / daily_limit * 100.0)) if daily_limit > 0 else (100.0 if today_spent > 0 else 0.0)
        month_progress = min(100.0, (month_spent / monthly_budget * 100.0))
    else:
        daily_limit = 0.0
        raw_daily_limit = 0.0
        today_remaining = 0.0
        daily_progress = 0.0
        month_progress = 0.0

    return {
        "monthly_budget": round(monthly_budget, 2),
        "month_spent": round(month_spent, 2),
        "remaining_budget": round(remaining_budget, 2),
        "days_left": days_left,
        "daily_limit": round(daily_limit, 2),
        "raw_daily_limit": round(raw_daily_limit, 2),
        "today_spent": round(today_spent, 2),
        "today_remaining": round(today_remaining, 2),
        "daily_progress": round(daily_progress, 1),
        "month_progress": round(month_progress, 1),
        "is_over_daily": monthly_budget > 0 and today_spent > daily_limit,
        "is_over_monthly": monthly_budget > 0 and remaining_budget < 0,
    }


def generate_personalized_advice(
    category_totals: dict[str, float],
    metrics: dict[str, Any],
    lang: str = "kk",
) -> dict[str, Any]:
    """
    Пайдаланушының ең көп шығын жұмсаған санатын талдап,
    таңдалған тілде (kk/ru) жеке үнемдеу кеңестерін құрастырады.
    """
    is_ru = lang == "ru"
    total_spent = sum(category_totals.values())
    tips: list[dict[str, str]] = []
    top_category: str | None = None
    top_share = 0.0

    # 1. Бюджет жағдайына байланысты шұғыл кеңес
    if metrics["monthly_budget"] <= 0:
        tips.append(
            {
                "type": "info",
                "title": "Установите месячный бюджет" if is_ru else "Айлық бюджетіңізді орнатыңыз",
                "text": (
                    "Укажите месячный бюджет (например, 80 000 ₸), чтобы точно рассчитывать дневной лимит."
                    if is_ru
                    else "Күнделікті лимитті дәл есептеу үшін айлық бюджетіңізді (мысалы, 80 000 ₸) енгізіңіз."
                ),
            }
        )
    elif metrics["is_over_monthly"]:
        tips.append(
            {
                "type": "warning",
                "title": "Превышен месячный бюджет" if is_ru else "Айлық бюджеттен асып кеттіңіз",
                "text": (
                    f"Вы превысили бюджет на {format_tenge(abs(metrics['remaining_budget']))}. До конца месяца оставьте только самые необходимые траты."
                    if is_ru
                    else f"Бюджеттен {format_tenge(abs(metrics['remaining_budget']))} артық жұмсалды. Ай соңына дейін тек ең қажетті шығындарды қалдырыңыз."
                ),
            }
        )
    elif metrics["is_over_daily"]:
        tips.append(
            {
                "type": "warning",
                "title": "Превышен дневной лимит" if is_ru else "Бүгінгі лимиттен асып кеттіңіз",
                "text": (
                    f"Сегодня потрачено на {format_tenge(abs(metrics['today_remaining']))} больше лимита. Постарайтесь уложиться в лимит завтра."
                    if is_ru
                    else f"Бүгінгі лимиттен {format_tenge(abs(metrics['today_remaining']))} артық кетті. Ертеңгі күннің лимитін сақтап, теңгерімді қалпына келтіріңіз."
                ),
            }
        )
    elif metrics["month_progress"] >= 80:
        tips.append(
            {
                "type": "warning",
                "title": "Израсходовано более 80% бюджета" if is_ru else "Бюджеттің 80%-дан астамы жұмсалды",
                "text": (
                    f"До конца месяца осталось {metrics['days_left']} дн. Распределяйте оставшиеся {format_tenge(metrics['remaining_budget'])} экономно."
                    if is_ru
                    else f"Ай соңына дейін {metrics['days_left']} күн қалды. Қалған {format_tenge(metrics['remaining_budget'])} соманы үнемдеп жұмсаңыз."
                ),
            }
        )

    # 2. Ең көп шығын кеткен санат бойынша жеке кеңестер
    advice_map = CATEGORY_ADVICE_RU if is_ru else CATEGORY_ADVICE
    general_map = GENERAL_TIPS_RU if is_ru else GENERAL_TIPS

    if total_spent > 0 and category_totals:
        top_category, top_amount = max(category_totals.items(), key=lambda item: item[1])
        top_share = round((top_amount / total_spent) * 100, 1)
        cat_info = get_category_info(top_category, lang)
        summary = (
            f"В этом месяце больше всего потрачено на «{cat_info['icon']} {cat_info['name']}» — "
            f"{format_tenge(top_amount)} ({top_share:.0f}% всех расходов)."
            if is_ru
            else f"Осы айда ең көп шығын «{cat_info['icon']} {cat_info['name']}» санатына кетті — "
            f"{format_tenge(top_amount)} (барлық шығынның {top_share:.0f}%-ы)."
        )
        for item in advice_map.get(top_category, advice_map["басқа"]):
            tips.append({"type": "category", **item})
    else:
        summary = (
            "В этом месяце пока нет расходов. Добавьте первую трату, чтобы получить персональный анализ!"
            if is_ru
            else "Осы айда әзірге шығындар тіркелмеген. Алғашқы шығыныңызды қосып, жеке талдау алыңыз!"
        )
        for item in general_map:
            tips.append({"type": "general", **item})

    return {
        "summary": summary,
        "top_category": top_category,
        "top_category_name": get_category_info(top_category, lang)["name"] if top_category else None,
        "top_share": top_share,
        "tips": tips,
    }
