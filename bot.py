"""
Студенттерге арналған қаржылық Telegram-бот (aiogram 3).
Қазақ (әдепкі) және орыс тілдерін қолдайды.
Жылдам хабарламамен шығын тіркеу, күнделікті лимит, статистика,
жеке үнемдеу кеңестері және Telegram Mini App интеграциясы.
"""

from __future__ import annotations

import asyncio
import io
import logging
import os
import re
from html import escape

from aiogram import Bot, Dispatcher, F, Router
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.exceptions import TelegramBadRequest
from aiogram.filters import Command, CommandObject, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import (
    BotCommand,
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    MenuButtonWebApp,
    Message,
    ReplyKeyboardMarkup,
    WebAppInfo,
)
from dotenv import load_dotenv

from database import db
from services import (
    calculate_budget_metrics,
    extract_transfer_info,
    format_tenge,
    generate_personalized_advice,
    get_categories_list,
    get_category_info,
    parse_quick_expense,
)
from statement_parser import parse_bank_statement_pdf

load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger("finance_bot")

# Мәзір батырмалары (kk / ru)
MENU_LABELS = {
    "kk": {
        "open_app": "📱 Қосымшаны ашу",
        "add": "➕ Шығын қосу",
        "stats": "📊 Статистика",
        "limit": "💰 Күнделікті лимит",
        "budget": "🎯 Бюджет",
        "advice": "💡 Үнемдеу кеңестері",
        "today": "📅 Бүгін",
        "transfers": "💸 Аударымдар",
        "lang": "🌐 Тіл / Язык",
    },
    "ru": {
        "open_app": "📱 Открыть приложение",
        "add": "➕ Добавить расход",
        "stats": "📊 Статистика",
        "limit": "💰 Дневной лимит",
        "budget": "🎯 Бюджет",
        "advice": "💡 Советы по экономии",
        "today": "📅 Сегодня",
        "transfers": "💸 Переводы",
        "lang": "🌐 Тіл / Язык",
    },
}

ALL_BTN_ADD = {MENU_LABELS["kk"]["add"], MENU_LABELS["ru"]["add"]}
ALL_BTN_STATS = {MENU_LABELS["kk"]["stats"], MENU_LABELS["ru"]["stats"]}
ALL_BTN_LIMIT = {MENU_LABELS["kk"]["limit"], MENU_LABELS["ru"]["limit"]}
ALL_BTN_BUDGET = {MENU_LABELS["kk"]["budget"], MENU_LABELS["ru"]["budget"]}
ALL_BTN_ADVICE = {MENU_LABELS["kk"]["advice"], MENU_LABELS["ru"]["advice"]}
ALL_BTN_TODAY = {MENU_LABELS["kk"]["today"], MENU_LABELS["ru"]["today"]}
ALL_BTN_TRANSFERS = {MENU_LABELS["kk"]["transfers"], MENU_LABELS["ru"]["transfers"]}
ALL_BTN_LANG = {MENU_LABELS["kk"]["lang"], MENU_LABELS["ru"]["lang"]}

QUICK_AMOUNTS = [500, 1000, 1500, 2000, 3000, 5000]
QUICK_BUDGETS = [50_000, 80_000, 100_000, 150_000]


class ExpenseForm(StatesGroup):
    waiting_amount = State()


class BudgetForm(StatesGroup):
    waiting_budget = State()


router = Router()


def get_webapp_url() -> str:
    return os.getenv("WEBAPP_URL", "").strip().rstrip("/")


def is_valid_https_url(url: str) -> bool:
    return url.startswith("https://") and len(url) > len("https://")


def build_main_menu(lang: str = "kk") -> ReplyKeyboardMarkup:
    labels = MENU_LABELS.get(lang, MENU_LABELS["kk"])
    webapp_url = get_webapp_url()
    rows: list[list[KeyboardButton]] = []
    if is_valid_https_url(webapp_url):
        rows.append([KeyboardButton(text=labels["open_app"], web_app=WebAppInfo(url=webapp_url))])
    rows.extend(
        [
            [KeyboardButton(text=labels["add"]), KeyboardButton(text=labels["stats"])],
            [KeyboardButton(text=labels["limit"]), KeyboardButton(text=labels["budget"])],
            [KeyboardButton(text=labels["advice"]), KeyboardButton(text=labels["today"])],
            [KeyboardButton(text=labels["transfers"]), KeyboardButton(text=labels["lang"])],
        ]
    )
    return ReplyKeyboardMarkup(keyboard=rows, resize_keyboard=True)


def build_webapp_inline_kb(lang: str = "kk") -> InlineKeyboardMarkup | None:
    webapp_url = get_webapp_url()
    if not is_valid_https_url(webapp_url):
        return None
    label = MENU_LABELS.get(lang, MENU_LABELS["kk"])["open_app"]
    return InlineKeyboardMarkup(
        inline_keyboard=[[InlineKeyboardButton(text=label, web_app=WebAppInfo(url=webapp_url))]]
    )


def build_language_kb(current_lang: str = "kk") -> InlineKeyboardMarkup:
    kk_label = "• 🇰🇿 Қазақша •" if current_lang == "kk" else "🇰🇿 Қазақша"
    ru_label = "• 🇷🇺 Русский •" if current_lang == "ru" else "🇷🇺 Русский"
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text=kk_label, callback_data="lang:kk"),
                InlineKeyboardButton(text=ru_label, callback_data="lang:ru"),
            ]
        ]
    )


def build_categories_kb(lang: str = "kk") -> InlineKeyboardMarkup:
    items = get_categories_list(lang)
    rows: list[list[InlineKeyboardButton]] = []
    for i in range(0, len(items), 2):
        row = [
            InlineKeyboardButton(
                text=f"{cat['icon']} {cat['name']}",
                callback_data=f"cat:{cat['key']}",
            )
            for cat in items[i : i + 2]
        ]
        rows.append(row)
    cancel_text = "❌ Отмена" if lang == "ru" else "❌ Болдырмау"
    rows.append([InlineKeyboardButton(text=cancel_text, callback_data="cancel")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def build_quick_amounts_kb(lang: str = "kk") -> InlineKeyboardMarkup:
    back_text = "⬅️ К категориям" if lang == "ru" else "⬅️ Санатқа қайту"
    cancel_text = "❌ Отмена" if lang == "ru" else "❌ Болдырмау"
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text=format_tenge(a), callback_data=f"amt:{a}")
                for a in QUICK_AMOUNTS[:3]
            ],
            [
                InlineKeyboardButton(text=format_tenge(a), callback_data=f"amt:{a}")
                for a in QUICK_AMOUNTS[3:]
            ],
            [
                InlineKeyboardButton(text=back_text, callback_data="back_cat"),
                InlineKeyboardButton(text=cancel_text, callback_data="cancel"),
            ],
        ]
    )


def build_budget_presets_kb(lang: str = "kk") -> InlineKeyboardMarkup:
    cancel_text = "❌ Отмена" if lang == "ru" else "❌ Болдырмау"
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text=format_tenge(b), callback_data=f"set_budget:{b}")
                for b in QUICK_BUDGETS[:2]
            ],
            [
                InlineKeyboardButton(text=format_tenge(b), callback_data=f"set_budget:{b}")
                for b in QUICK_BUDGETS[2:]
            ],
            [InlineKeyboardButton(text=cancel_text, callback_data="cancel")],
        ]
    )


def build_stats_kb(active: str = "month", lang: str = "kk") -> InlineKeyboardMarkup:
    is_ru = lang == "ru"
    today_lbl = "• 📅 Сегодня •" if active == "today" else "📅 Сегодня"
    month_lbl = "• 📊 Этот месяц •" if active == "month" else "📊 Этот месяц"
    if not is_ru:
        today_lbl = "• 📅 Бүгін •" if active == "today" else "📅 Бүгін"
        month_lbl = "• 📊 Осы ай •" if active == "month" else "📊 Осы ай"

    del_lbl = "↩️ Удалить последний расход" if is_ru else "↩️ Соңғы шығынды өшіру"
    rows = [
        [
            InlineKeyboardButton(text=today_lbl, callback_data="view:today"),
            InlineKeyboardButton(text=month_lbl, callback_data="view:month"),
        ],
        [InlineKeyboardButton(text=del_lbl, callback_data="del_last")],
    ]
    webapp_url = get_webapp_url()
    if is_valid_https_url(webapp_url):
        chart_lbl = "📈 Графики (Приложение)" if is_ru else "📈 Толық диаграмма (Қосымша)"
        rows.append([InlineKeyboardButton(text=chart_lbl, web_app=WebAppInfo(url=webapp_url))])
    return InlineKeyboardMarkup(inline_keyboard=rows)


async def get_user_metrics(user_id: int) -> dict:
    budget = await db.get_user_budget(user_id)
    month_expenses = await db.get_month_expenses(user_id)
    today_expenses = await db.get_today_expenses(user_id)
    month_spent = sum(e["amount"] for e in month_expenses)
    today_spent = sum(e["amount"] for e in today_expenses)
    return calculate_budget_metrics(budget, month_spent, today_spent)


async def format_expense_saved_text(
    user_id: int,
    category_key: str,
    amount: float,
    comment: str = "",
    lang: str = "kk",
) -> str:
    is_ru = lang == "ru"
    cat = get_category_info(category_key, lang)
    metrics = await get_user_metrics(user_id)

    lines = [
        "✅ <b>Расход записан!</b>" if is_ru else "✅ <b>Шығын тіркелді!</b>",
        f"{cat['icon']} {'Категория' if is_ru else 'Санат'}: <b>{cat['name']}</b>",
        f"💸 {'Сумма' if is_ru else 'Сома'}: <b>{format_tenge(amount)}</b>",
    ]
    if comment and comment.lower() not in (cat["name"].lower(), category_key, cat["name_kk"].lower(), cat["name_ru"].lower()):
        lines.append(f"📝 {'Комментарий' if is_ru else 'Түсініктеме'}: <i>{escape(comment)}</i>")

    if metrics["monthly_budget"] > 0:
        lines.append("")
        if metrics["today_remaining"] >= 0:
            lines.append(
                f"📊 {'Остаток на сегодня' if is_ru else 'Бүгінгі лимиттен қалғаны'}: "
                f"<b>{format_tenge(metrics['today_remaining'])}</b>"
            )
        else:
            lines.append(
                f"⚠️ {'Дневной лимит превышен на' if is_ru else 'Бүгінгі лимиттен асып кетті:'} "
                f"<b>{format_tenge(abs(metrics['today_remaining']))}</b>!"
            )
        lines.append(
            f"💼 {'Остаток на месяц' if is_ru else 'Айлық қалдық'}: <b>{format_tenge(metrics['remaining_budget'])}</b> "
            f"({'дней до конца' if is_ru else 'қалған күндер'}: {metrics['days_left']})"
        )
    else:
        lines.append(
            "\n💡 Установите месячный бюджет через <b>🎯 Бюджет</b>, чтобы видеть дневной лимит."
            if is_ru
            else "\n💡 Күнделікті лимитті көру үшін <b>🎯 Бюджет</b> арқылы айлық бюджетті орнатыңыз."
        )

    return "\n".join(lines)


async def format_today_text(user_id: int, lang: str = "kk") -> str:
    is_ru = lang == "ru"
    expenses = await db.get_today_expenses(user_id)
    if not expenses:
        if is_ru:
            return (
                "📭 <b>Сегодня расходов пока нет.</b>\n\n"
                "Чтобы быстро добавить трату, напишите в чат:\n"
                "<code>Кофе 900</code> или <code>Такси 1200</code>"
            )
        return (
            "📭 <b>Бүгін әзірге шығын жоқ.</b>\n\n"
            "Шығынды тез қосу үшін чатқа жазыңыз, мысалы:\n"
            "<code>Тамақ 1500</code> немесе <code>Такси 1200</code>"
        )

    total = sum(e["amount"] for e in expenses)
    lines = ["📅 <b>Расходы за сегодня:</b>\n" if is_ru else "📅 <b>Бүгінгі шығындар:</b>\n"]
    for item in expenses:
        cat = get_category_info(item["category"], lang)
        time_str = item["created_at"][11:16] if len(item["created_at"]) >= 16 else ""
        comment_part = f" — <i>{escape(item['comment'])}</i>" if item["comment"] else ""
        lines.append(
            f"• {cat['icon']} {cat['name']}: <b>{format_tenge(item['amount'])}</b>{comment_part} ({time_str})"
        )
    lines.append(
        f"\n<b>{'Итого за сегодня' if is_ru else 'Бүгінгі жалпы шығын'}: {format_tenge(total)}</b>"
    )
    return "\n".join(lines)


async def format_month_stats_text(user_id: int, lang: str = "kk") -> str:
    is_ru = lang == "ru"
    totals = await db.get_category_totals(user_id)
    metrics = await get_user_metrics(user_id)

    if not totals:
        if is_ru:
            return (
                "📭 <b>В этом месяце пока нет расходов.</b>\n\n"
                "Напишите <code>Кофе 900</code> или нажмите <b>➕ Добавить расход</b>."
            )
        return (
            "📭 <b>Осы айда әзірге шығын тіркелмеген.</b>\n\n"
            "Алғашқы шығынды қосу үшін <code>Кофе 900</code> деп жазыңыз немесе <b>➕ Шығын қосу</b> батырмасын басыңыз."
        )

    total = sum(totals.values())
    lines = ["📊 <b>Статистика за месяц:</b>\n" if is_ru else "📊 <b>Осы айдың статистикасы:</b>\n"]
    for cat_key, amount in totals.items():
        cat = get_category_info(cat_key, lang)
        pct = (amount / total * 100) if total > 0 else 0
        filled = int(round(pct / 10))
        bar = "▓" * filled + "░" * (10 - filled)
        lines.append(f"{cat['icon']} <b>{cat['name']}</b>\n{bar} {format_tenge(amount)} ({pct:.0f}%)")

    lines.append(f"\n<b>{'Всего потрачено' if is_ru else 'Жалпы шығын'}: {format_tenge(total)}</b>")
    if metrics["monthly_budget"] > 0:
        lines.append(f"🎯 {'Месячный бюджет' if is_ru else 'Айлық бюджет'}: {format_tenge(metrics['monthly_budget'])}")
        if metrics["remaining_budget"] >= 0:
            lines.append(
                f"✅ {'Осталось' if is_ru else 'Қалған сома'}: <b>{format_tenge(metrics['remaining_budget'])}</b>"
            )
        else:
            lines.append(
                f"⚠️ {'Превышение' if is_ru else 'Асып кетті'}: <b>{format_tenge(abs(metrics['remaining_budget']))}</b>"
            )
    return "\n".join(lines)


async def format_limit_text(user_id: int, lang: str = "kk") -> str:
    is_ru = lang == "ru"
    metrics = await get_user_metrics(user_id)
    if metrics["monthly_budget"] <= 0:
        if is_ru:
            return (
                "🎯 <b>Месячный бюджет ещё не установлен.</b>\n\n"
                "Нажмите <b>🎯 Бюджет</b> или напишите <code>/budget 80000</code>."
            )
        return (
            "🎯 <b>Айлық бюджет әлі орнатылмаған.</b>\n\n"
            "Күнделікті лимитті есептеу үшін <b>🎯 Бюджет</b> батырмасын басыңыз "
            "немесе <code>/budget 80000</code> деп жазыңыз."
        )

    if is_ru:
        lines = [
            "💰 <b>Дневной лимит</b>\n",
            f"🎯 Месячный бюджет: <b>{format_tenge(metrics['monthly_budget'])}</b>",
            f"💸 Потрачено за месяц: <b>{format_tenge(metrics['month_spent'])}</b> ({metrics['month_progress']:.0f}%)",
            f"💼 Остаток бюджета: <b>{format_tenge(metrics['remaining_budget'])}</b>",
            f"📆 Дней до конца месяца: <b>{metrics['days_left']}</b>\n",
            f"📌 Лимит на сегодня: <b>{format_tenge(metrics['daily_limit'])}</b>",
            f"🧾 Потрачено сегодня: <b>{format_tenge(metrics['today_spent'])}</b>",
        ]
        if metrics["today_remaining"] >= 0:
            lines.append(f"✅ Можно ещё потратить сегодня: <b>{format_tenge(metrics['today_remaining'])}</b>")
        else:
            lines.append(f"⚠️ Дневной лимит превышен на <b>{format_tenge(abs(metrics['today_remaining']))}</b>!")
        return "\n".join(lines)

    lines = [
        "💰 <b>Күнделікті лимит</b>\n",
        f"🎯 Айлық бюджет: <b>{format_tenge(metrics['monthly_budget'])}</b>",
        f"💸 Осы айда жұмсалды: <b>{format_tenge(metrics['month_spent'])}</b> ({metrics['month_progress']:.0f}%)",
        f"💼 Қалған бюджет: <b>{format_tenge(metrics['remaining_budget'])}</b>",
        f"📆 Ай соңына дейін: <b>{metrics['days_left']} күн</b>\n",
        f"📌 Бүгінгі лимит: <b>{format_tenge(metrics['daily_limit'])}</b>",
        f"🧾 Бүгін жұмсалды: <b>{format_tenge(metrics['today_spent'])}</b>",
    ]
    if metrics["today_remaining"] >= 0:
        lines.append(f"✅ Бүгін тағы жұмсауға болады: <b>{format_tenge(metrics['today_remaining'])}</b>")
    else:
        lines.append(
            f"⚠️ Бүгінгі лимиттен <b>{format_tenge(abs(metrics['today_remaining']))}</b> асып кеттіңіз!"
        )
    return "\n".join(lines)


async def format_advice_text(user_id: int, lang: str = "kk") -> str:
    is_ru = lang == "ru"
    totals = await db.get_category_totals(user_id)
    metrics = await get_user_metrics(user_id)
    report = generate_personalized_advice(totals, metrics, lang=lang)

    title = "💡 <b>Персональные советы по экономии</b>\n" if is_ru else "💡 <b>Жеке үнемдеу кеңестері</b>\n"
    lines = [title, f"📌 {escape(report['summary'])}\n"]
    for idx, tip in enumerate(report["tips"][:4], start=1):
        prefix = "⚠️" if tip["type"] == "warning" else f"{idx}."
        lines.append(f"{prefix} <b>{escape(tip['title'])}</b>\n{escape(tip['text'])}\n")

    return "\n".join(lines).strip()


# ================== КОМАНДАЛАР ==================


@router.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext) -> None:
    await state.clear()
    user = message.from_user
    lang = "kk"
    if user:
        await db.ensure_user(user.id, user.first_name or "")
        lang = await db.get_user_language(user.id)
    first_name = escape(user.first_name) if user and user.first_name else ("друг" if lang == "ru" else "досым")

    if lang == "ru":
        text = (
            f"Привет, <b>{first_name}</b>! 👋\n\n"
            "Я — <b>финансовый помощник для студентов</b>.\n\n"
            "✨ <b>Что я умею?</b>\n"
            "• <b>Быстрый ввод одним сообщением:</b> просто напишите <code>Тамақ 1500</code>, <code>Такси 1200</code> или <code>Кофе 900</code>.\n"
            "• <b>Дневной лимит:</b> считаю, сколько можно тратить в день с учётом месячного бюджета.\n"
            "• <b>Советы по экономии:</b> анализирую ваши траты и даю персональные советы.\n"
            "• <b>Mini App:</b> графики, прогресс-бар лимита и история операций.\n\n"
            "Нажмите <b>«📱 Открыть приложение»</b> ниже или напишите первую трату!"
        )
        inline_hint = "👇 Нажмите, чтобы открыть Mini App:"
    else:
        text = (
            f"Сәлем, <b>{first_name}</b>! 👋\n\n"
            "Мен — студенттерге арналған <b>қаржылық көмекші ботпын</b>.\n\n"
            "✨ <b>Не істей аламын?</b>\n"
            "• <b>Бір хабарламамен шығын тіркеу:</b> жай ғана <code>Тамақ 1500</code>, <code>Такси 1200</code> немесе <code>Кофе 900</code> деп жазыңыз.\n"
            "• <b>Күнделікті лимит:</b> айлық бюджетіңізге қарай күніне қанша теңге жұмсауға болатынын есептеймін.\n"
            "• <b>Үнемдеу кеңестері:</b> ең көп шығын кететін санатты талдап, жеке кеңес беремін.\n"
            "• <b>Қосымша (Mini App):</b> әдемі диаграммалар, прогресс-бар және шығындар тарихы.\n\n"
            "Бастау үшін төмендегі <b>«📱 Қосымшаны ашу»</b> батырмасын басыңыз немесе алғашқы шығыныңызды жазыңыз!"
        )
        inline_hint = "👇 Толық интерфейсті ашу үшін батырманы басыңыз:"

    await message.answer(text, reply_markup=build_main_menu(lang))
    inline_kb = build_webapp_inline_kb(lang)
    if inline_kb:
        await message.answer(inline_hint, reply_markup=inline_kb)


@router.message(Command("lang"))
@router.message(F.text.in_(ALL_BTN_LANG))
async def cmd_language(message: Message, state: FSMContext) -> None:
    await state.clear()
    lang = await db.get_user_language(message.from_user.id) if message.from_user else "kk"
    await message.answer(
        "🌐 <b>Тілді таңдаңыз / Выберите язык:</b>",
        reply_markup=build_language_kb(lang),
    )


@router.callback_query(F.data.startswith("lang:"))
async def cb_set_language(callback: CallbackQuery) -> None:
    await callback.answer()
    new_lang = callback.data.split(":", 1)[1]
    user = callback.from_user
    await db.set_user_language(user.id, new_lang, user.first_name or "")

    confirm_text = (
        "✅ Язык изменён на <b>Русский 🇷🇺</b>.\nТеперь интерфейс бота и Mini App на русском языке."
        if new_lang == "ru"
        else "✅ Тіл <b>Қазақша 🇰🇿</b> болып орнатылды.\nЕнді бот пен Mini App қазақ тілінде жұмыс істейді."
    )
    if callback.message:
        try:
            await callback.message.edit_text(confirm_text, reply_markup=build_language_kb(new_lang))
        except TelegramBadRequest as exc:
            if "message is not modified" not in str(exc):
                raise
        await callback.message.answer(
            "Меню обновлено 👇" if new_lang == "ru" else "Мәзір жаңартылды 👇",
            reply_markup=build_main_menu(new_lang),
        )


@router.message(Command("help"))
async def cmd_help(message: Message) -> None:
    lang = await db.get_user_language(message.from_user.id) if message.from_user else "kk"
    if lang == "ru":
        text = (
            "📖 <b>Помощь</b>\n\n"
            "<b>1. Быстрый ввод расхода:</b>\n"
            "Просто напишите в чат:\n"
            "• <code>Тамақ 1500</code> или <code>Обед 1500</code>\n"
            "• <code>Такси 1200</code>\n"
            "• <code>Кофе 900</code>\n\n"
            "<b>2. Команды:</b>\n"
            "• /start — Запуск и Mini App\n"
            "• /budget 80000 — Установить месячный бюджет\n"
            "• /add — Добавить расход кнопками\n"
            "• /limit — Дневной лимит\n"
            "• /stats — Статистика за месяц\n"
            "• /today — Расходы за сегодня\n"
            "• /advice — Советы по экономии\n"
            "• /lang — Сменить язык (ҚАЗ / РУС)"
        )
    else:
        text = (
            "📖 <b>Қолдану нұсқаулығы</b>\n\n"
            "<b>1. Жылдам шығын енгізу:</b>\n"
            "Чатқа кез келген шығынды жазыңыз:\n"
            "• <code>Тамақ 1500</code>\n"
            "• <code>Такси 1200</code>\n"
            "• <code>Кофе 900</code>\n"
            "• <code>Кино достармен 3500</code>\n\n"
            "<b>2. Негізгі командалар:</b>\n"
            "• /start — Бастау және Mini App ашу\n"
            "• /budget 80000 — Айлық бюджетті орнату\n"
            "• /add — Батырмалар арқылы шығын қосу\n"
            "• /limit — Күнделікті лимитті көру\n"
            "• /stats — Айлық статистика\n"
            "• /today — Бүгінгі шығындар\n"
            "• /advice — Жеке үнемдеу кеңестері\n"
            "• /lang — Тілді ауыстыру (ҚАЗ / РУС)"
        )
    await message.answer(text, reply_markup=build_main_menu(lang))


@router.message(Command("cancel"))
async def cmd_cancel(message: Message, state: FSMContext) -> None:
    await state.clear()
    lang = await db.get_user_language(message.from_user.id) if message.from_user else "kk"
    await message.answer(
        "Действие отменено." if lang == "ru" else "Әрекет тоқтатылды.",
        reply_markup=build_main_menu(lang),
    )


# ================== БЮДЖЕТ ==================


@router.message(Command("budget"))
@router.message(F.text.in_(ALL_BTN_BUDGET))
async def cmd_budget(message: Message, state: FSMContext, command: CommandObject | None = None) -> None:
    await state.clear()
    user = message.from_user
    if not user:
        return
    lang = await db.get_user_language(user.id)
    is_ru = lang == "ru"

    if command and command.args:
        raw = re.sub(r"[^\d.,]", "", command.args).replace(",", ".")
        try:
            amount = float(raw)
            if amount <= 0:
                raise ValueError
            await db.set_user_budget(user.id, amount, user.first_name or "")
            limit_info = await format_limit_text(user.id, lang)
            await message.answer(
                f"✅ {'Месячный бюджет установлен' if is_ru else 'Айлық бюджет орнатылды'}: <b>{format_tenge(amount)}</b>\n\n{limit_info}",
                reply_markup=build_main_menu(lang),
            )
            return
        except ValueError:
            await message.answer(
                "⚠️ Введите корректную сумму, например: <code>/budget 80000</code>"
                if is_ru
                else "⚠️ Дұрыс сома жазыңыз, мысалы: <code>/budget 80000</code>"
            )
            return

    current = await db.get_user_budget(user.id)
    if is_ru:
        hint = f"Текущий бюджет: <b>{format_tenge(current)}</b>\n\n" if current > 0 else ""
        prompt = f"🎯 <b>Настройка месячного бюджета</b>\n\n{hint}Выберите вариант или напишите свою сумму (например: <code>80000</code>):"
    else:
        hint = f"Қазіргі айлық бюджетіңіз: <b>{format_tenge(current)}</b>\n\n" if current > 0 else ""
        prompt = f"🎯 <b>Айлық бюджетті баптау</b>\n\n{hint}Төмендегі дайын нұсқаны таңдаңыз немесе өз сомаңызды жазыңыз (мысалы: <code>80000</code>):"

    await state.set_state(BudgetForm.waiting_budget)
    await message.answer(prompt, reply_markup=build_budget_presets_kb(lang))


@router.callback_query(F.data.startswith("set_budget:"))
async def cb_set_budget(callback: CallbackQuery, state: FSMContext) -> None:
    await callback.answer()
    amount = float(callback.data.split(":", 1)[1])
    user = callback.from_user
    lang = await db.get_user_language(user.id)
    await db.set_user_budget(user.id, amount, user.first_name or "")
    await state.clear()
    limit_info = await format_limit_text(user.id, lang)
    if callback.message:
        prefix = "Месячный бюджет установлен" if lang == "ru" else "Айлық бюджет орнатылды"
        await callback.message.edit_text(f"✅ {prefix}: <b>{format_tenge(amount)}</b>\n\n{limit_info}")


@router.message(BudgetForm.waiting_budget)
async def process_budget_input(message: Message, state: FSMContext) -> None:
    if not message.text or not message.from_user:
        return
    lang = await db.get_user_language(message.from_user.id)
    raw = re.sub(r"[^\d.,]", "", message.text).replace(",", ".")
    try:
        amount = float(raw)
        if amount <= 0 or amount > 100_000_000:
            raise ValueError
    except ValueError:
        await message.answer(
            "⚠️ Введите корректное число (например: <code>80000</code>):"
            if lang == "ru"
            else "⚠️ Дұрыс сан енгізіңіз (мысалы: <code>80000</code>):"
        )
        return

    await db.set_user_budget(message.from_user.id, amount, message.from_user.first_name or "")
    await state.clear()
    limit_info = await format_limit_text(message.from_user.id, lang)
    prefix = "Месячный бюджет установлен" if lang == "ru" else "Айлық бюджет орнатылды"
    await message.answer(
        f"✅ {prefix}: <b>{format_tenge(amount)}</b>\n\n{limit_info}",
        reply_markup=build_main_menu(lang),
    )


# ================== ШЫҒЫН ҚОСУ (БАТЫРМАЛАРМЕН) ==================


@router.message(Command("add"))
@router.message(F.text.in_(ALL_BTN_ADD))
async def cmd_add(message: Message, state: FSMContext, command: CommandObject | None = None) -> None:
    await state.clear()
    if not message.from_user:
        return
    lang = await db.get_user_language(message.from_user.id)

    if command and command.args:
        parsed = parse_quick_expense(command.args)
        if parsed:
            cat_key, amount, comment = parsed
            created = await db.add_expense(
                message.from_user.id,
                cat_key,
                amount,
                comment,
                message.from_user.first_name or "",
            )
            reply_text = await format_expense_saved_text(message.from_user.id, cat_key, amount, comment, lang)
            del_lbl = "↩️ Удалить" if lang == "ru" else "↩️ Өшіру"
            await message.answer(
                reply_text,
                reply_markup=InlineKeyboardMarkup(
                    inline_keyboard=[[InlineKeyboardButton(text=del_lbl, callback_data=f"del_id:{created['id']}")]]
                ),
            )
            return

    await message.answer(
        "Выберите категорию расхода:" if lang == "ru" else "Шығын санатын таңдаңыз:",
        reply_markup=build_categories_kb(lang),
    )


@router.callback_query(F.data.startswith("cat:"))
async def cb_choose_category(callback: CallbackQuery, state: FSMContext) -> None:
    await callback.answer()
    lang = await db.get_user_language(callback.from_user.id)
    cat_key = callback.data.split(":", 1)[1]
    cat = get_category_info(cat_key, lang)
    await state.set_state(ExpenseForm.waiting_amount)
    await state.update_data(category=cat_key)
    if callback.message:
        prompt = (
            f"Категория: <b>{cat['icon']} {cat['name']}</b>\n\n"
            "Выберите сумму или введите свою (например: <code>1500</code> или <code>1500 обед</code>):"
            if lang == "ru"
            else f"Санат: <b>{cat['icon']} {cat['name']}</b>\n\n"
            "Соманы таңдаңыз немесе чатқа өзіңіз жазыңыз (мысалы: <code>1500</code> немесе <code>1500 түскі ас</code>):"
        )
        await callback.message.edit_text(prompt, reply_markup=build_quick_amounts_kb(lang))


@router.callback_query(F.data == "back_cat")
async def cb_back_categories(callback: CallbackQuery, state: FSMContext) -> None:
    await callback.answer()
    await state.clear()
    lang = await db.get_user_language(callback.from_user.id)
    if callback.message:
        await callback.message.edit_text(
            "Выберите категорию расхода:" if lang == "ru" else "Шығын санатын таңдаңыз:",
            reply_markup=build_categories_kb(lang),
        )


@router.callback_query(F.data.startswith("amt:"))
async def cb_quick_amount(callback: CallbackQuery, state: FSMContext) -> None:
    await callback.answer()
    lang = await db.get_user_language(callback.from_user.id)
    amount = float(callback.data.split(":", 1)[1])
    data = await state.get_data()
    cat_key = data.get("category", "басқа")
    await state.clear()

    created = await db.add_expense(
        callback.from_user.id,
        cat_key,
        amount,
        "",
        callback.from_user.first_name or "",
    )
    reply_text = await format_expense_saved_text(callback.from_user.id, cat_key, amount, "", lang)
    if callback.message:
        more_lbl = "➕ Добавить ещё" if lang == "ru" else "➕ Тағы қосу"
        del_lbl = "↩️ Удалить" if lang == "ru" else "↩️ Өшіру"
        await callback.message.edit_text(
            reply_text,
            reply_markup=InlineKeyboardMarkup(
                inline_keyboard=[
                    [
                        InlineKeyboardButton(text=more_lbl, callback_data="back_cat"),
                        InlineKeyboardButton(text=del_lbl, callback_data=f"del_id:{created['id']}"),
                    ]
                ]
            ),
        )


@router.message(ExpenseForm.waiting_amount)
async def process_amount_input(message: Message, state: FSMContext) -> None:
    if not message.text or not message.from_user:
        return
    lang = await db.get_user_language(message.from_user.id)
    match = re.search(r"(\d+(?:[ \u00a0]\d{3})*(?:[.,]\d{1,2})?)", message.text)
    if not match:
        await message.answer(
            "⚠️ Введите корректную сумму (например: <code>1500</code>):"
            if lang == "ru"
            else "⚠️ Дұрыс сома енгізіңіз (мысалы: <code>1500</code>):"
        )
        return

    amount = float(match.group(1).replace(" ", "").replace("\u00a0", "").replace(",", "."))
    if amount <= 0 or amount > 100_000_000:
        await message.answer(
            "⚠️ Сумма должна быть больше 0! Введите ещё раз:"
            if lang == "ru"
            else "⚠️ Сома 0-ден үлкен болуы керек! Қайта жазыңыз:"
        )
        return

    comment = (message.text[: match.start()] + " " + message.text[match.end() :]).strip(" -–—,.:;")
    data = await state.get_data()
    cat_key = data.get("category", "басқа")
    await state.clear()

    created = await db.add_expense(
        message.from_user.id,
        cat_key,
        amount,
        comment,
        message.from_user.first_name or "",
    )
    reply_text = await format_expense_saved_text(message.from_user.id, cat_key, amount, comment, lang)
    more_lbl = "➕ Добавить ещё" if lang == "ru" else "➕ Тағы қосу"
    del_lbl = "↩️ Удалить" if lang == "ru" else "↩️ Өшіру"
    await message.answer(
        reply_text,
        reply_markup=InlineKeyboardMarkup(
            inline_keyboard=[
                [
                    InlineKeyboardButton(text=more_lbl, callback_data="back_cat"),
                    InlineKeyboardButton(text=del_lbl, callback_data=f"del_id:{created['id']}"),
                ]
            ]
        ),
    )


# ================== ЛИМИТ, СТАТИСТИКА, КЕҢЕСТЕР ==================


@router.message(Command("limit"))
@router.message(F.text.in_(ALL_BTN_LIMIT))
async def cmd_limit(message: Message, state: FSMContext) -> None:
    await state.clear()
    if message.from_user:
        lang = await db.get_user_language(message.from_user.id)
        await message.answer(await format_limit_text(message.from_user.id, lang), reply_markup=build_main_menu(lang))


@router.message(Command("today"))
@router.message(F.text.in_(ALL_BTN_TODAY))
async def cmd_today(message: Message, state: FSMContext) -> None:
    await state.clear()
    if message.from_user:
        lang = await db.get_user_language(message.from_user.id)
        await message.answer(
            await format_today_text(message.from_user.id, lang),
            reply_markup=build_stats_kb(active="today", lang=lang),
        )


@router.message(Command("stats"))
@router.message(F.text.in_(ALL_BTN_STATS))
async def cmd_stats(message: Message, state: FSMContext) -> None:
    await state.clear()
    if message.from_user:
        lang = await db.get_user_language(message.from_user.id)
        await message.answer(
            await format_month_stats_text(message.from_user.id, lang),
            reply_markup=build_stats_kb(active="month", lang=lang),
        )


async def format_transfers_text(user_id: int, lang: str = "kk") -> str:
    is_ru = lang == "ru"
    data = await db.get_transfers_summary(user_id)
    if not data["history"]:
        if is_ru:
            return (
                "💸 <b>В этом месяце переводов людям пока нет.</b>\n\n"
                "Напишите в чат, например:\n"
                "• <code>Перевод Еркебулан Т 110</code> (я отправил)\n"
                "• <code>Мне перевел Еркебулан Т 500</code> (мне отправили)\n"
                "или загрузите PDF-выписку Kaspi / Halyk."
            )
        return (
            "💸 <b>Осы айда адамдармен аударымдар әзірге жоқ.</b>\n\n"
            "Чатқа жазыңыз, мысалы:\n"
            "• <code>Аударым Еркебулан Т 110</code> (мен жібердім)\n"
            "• <code>Маған жіберді Еркебулан Т 500</code> (маған түсті)\n"
            "немесе Kaspi / Halyk PDF-үзіндісін жіберіңіз."
        )

    net = data["net_balance"]
    net_sign = "+" if net > 0 else ""
    lines = [
        f"💸 <b>{'Переводы людям за месяц' if is_ru else 'Осы айдағы аударымдар'}</b>\n",
        f"↗️ {'Я отправил' if is_ru else 'Мен жібердім'}: <b>{format_tenge(data['total_outgoing'])}</b>",
        f"↙️ {'Мне отправили' if is_ru else 'Маған келді'}: <b>{format_tenge(data['total_incoming'])}</b>",
        f"⚖️ {'Итого баланс' if is_ru else 'Жалпы теңгерім'}: <b>{net_sign}{format_tenge(net)}</b>\n",
    ]
    lines.append("<b>" + ("По людям:" if is_ru else "Адамдар бойынша:") + "</b>")
    for person in data["by_recipient"][:10]:
        p_net = person["net"]
        p_sign = "+" if p_net > 0 else ""
        lines.append(
            f"• <b>{escape(person['recipient'])}</b>: "
            f"↗ {format_tenge(person['outgoing'])} | ↙ {format_tenge(person['incoming'])} "
            f"<i>({p_sign}{format_tenge(p_net)})</i>"
        )

    lines.append("\n<b>" + ("Последние переводы:" if is_ru else "Соңғы аударымдар:") + "</b>")
    for item in data["history"][:8]:
        d = item["created_at"][:10].split("-")
        date_fmt = f"{d[2]}.{d[1]}.{d[0]}" if len(d) == 3 else item["created_at"][:10]
        if item["direction"] == "in":
            lines.append(
                f"• ↙️ {escape(item['recipient'])} — <b>+{format_tenge(item['amount'])}</b> <i>({date_fmt})</i>"
            )
        else:
            lines.append(
                f"• ↗️ {escape(item['recipient'])} — <b>-{format_tenge(item['amount'])}</b> <i>({date_fmt})</i>"
            )
    return "\n".join(lines)


@router.message(Command("transfers"))
@router.message(F.text.in_(ALL_BTN_TRANSFERS))
async def cmd_transfers(message: Message, state: FSMContext) -> None:
    await state.clear()
    if message.from_user:
        lang = await db.get_user_language(message.from_user.id)
        await message.answer(
            await format_transfers_text(message.from_user.id, lang),
            reply_markup=build_webapp_inline_kb(lang) or build_main_menu(lang),
        )


@router.message(Command("advice"))
@router.message(F.text.in_(ALL_BTN_ADVICE))
async def cmd_advice(message: Message, state: FSMContext) -> None:
    await state.clear()
    if message.from_user:
        lang = await db.get_user_language(message.from_user.id)
        await message.answer(await format_advice_text(message.from_user.id, lang), reply_markup=build_main_menu(lang))


# ================== CALLBACK-ТЕР ==================


@router.callback_query(F.data == "cancel")
async def cb_cancel(callback: CallbackQuery, state: FSMContext) -> None:
    await callback.answer()
    await state.clear()
    lang = await db.get_user_language(callback.from_user.id)
    if callback.message:
        await callback.message.edit_text("Отменено." if lang == "ru" else "Болдырылмады.")


@router.callback_query(F.data == "view:today")
async def cb_view_today(callback: CallbackQuery) -> None:
    await callback.answer()
    lang = await db.get_user_language(callback.from_user.id)
    if callback.message:
        try:
            await callback.message.edit_text(
                await format_today_text(callback.from_user.id, lang),
                reply_markup=build_stats_kb(active="today", lang=lang),
            )
        except TelegramBadRequest as exc:
            if "message is not modified" not in str(exc):
                raise


@router.callback_query(F.data == "view:month")
async def cb_view_month(callback: CallbackQuery) -> None:
    await callback.answer()
    lang = await db.get_user_language(callback.from_user.id)
    if callback.message:
        try:
            await callback.message.edit_text(
                await format_month_stats_text(callback.from_user.id, lang),
                reply_markup=build_stats_kb(active="month", lang=lang),
            )
        except TelegramBadRequest as exc:
            if "message is not modified" not in str(exc):
                raise


@router.callback_query(F.data == "del_last")
async def cb_delete_last(callback: CallbackQuery) -> None:
    await callback.answer()
    lang = await db.get_user_language(callback.from_user.id)
    deleted = await db.delete_last_expense(callback.from_user.id)
    if callback.message:
        if deleted:
            cat = get_category_info(deleted["category"], lang)
            prefix = "Удалено" if lang == "ru" else "Өшірілді"
            await callback.message.edit_text(
                f"🗑 {prefix}: {cat['icon']} {cat['name']} — <b>{format_tenge(deleted['amount'])}</b>"
            )
        else:
            await callback.message.edit_text(
                "Нет расходов для удаления." if lang == "ru" else "Өшіретін шығын табылмады."
            )


@router.callback_query(F.data.startswith("del_id:"))
async def cb_delete_by_id(callback: CallbackQuery) -> None:
    await callback.answer()
    lang = await db.get_user_language(callback.from_user.id)
    expense_id = int(callback.data.split(":", 1)[1])
    deleted = await db.delete_expense(callback.from_user.id, expense_id)
    if callback.message:
        if deleted:
            cat = get_category_info(deleted["category"], lang)
            prefix = "Расход удалён" if lang == "ru" else "Шығын өшірілді"
            await callback.message.edit_text(
                f"🗑 {prefix}: {cat['icon']} {cat['name']} — <b>{format_tenge(deleted['amount'])}</b>"
            )
        else:
            await callback.message.edit_text(
                "Этот расход уже удалён." if lang == "ru" else "Бұл шығын бұрын өшірілген."
            )


# ================== PDF ҮЗІНДІНІ (KASPI / HALYK) ИМПОРТТАУ ==================


@router.message(F.document)
async def handle_pdf_document(message: Message, bot: Bot) -> None:
    if not message.document or not message.from_user:
        return

    user = message.from_user
    lang = await db.get_user_language(user.id)
    is_ru = lang == "ru"

    doc = message.document
    filename = (doc.file_name or "").lower()
    if not filename.endswith(".pdf") and doc.mime_type != "application/pdf":
        await message.answer(
            "📄 Отправьте выписку из Kaspi Gold или Halyk в формате <b>PDF</b>."
            if is_ru
            else "📄 Kaspi Gold немесе Halyk үзіндісін <b>PDF</b> форматында жіберіңіз.",
            reply_markup=build_main_menu(lang),
        )
        return

    if doc.file_size and doc.file_size > 10 * 1024 * 1024:
        await message.answer(
            "⚠️ Файл слишком большой (максимум 10 МБ)."
            if is_ru
            else "⚠️ Файл тым үлкен (ең көбі 10 МБ).",
            reply_markup=build_main_menu(lang),
        )
        return

    status_msg = await message.answer(
        "⏳ Читаю PDF-выписку и распределяю расходы по категориям..."
        if is_ru
        else "⏳ PDF-үзіндіні оқып, шығындарды санаттарға бөлудемін..."
    )

    buffer = io.BytesIO()
    await bot.download(doc, destination=buffer)
    pdf_bytes = buffer.getvalue()

    try:
        parsed = parse_bank_statement_pdf(pdf_bytes)
    except Exception:
        logger.exception("Ботта PDF оқу қатесі")
        await status_msg.edit_text(
            "⚠️ Не удалось прочитать PDF. Убедитесь, что файл не защищён паролем."
            if is_ru
            else "⚠️ PDF файлын оқу мүмкін болмады. Файл құпия сөзсіз екеніне көз жеткізіңіз."
        )
        return

    if not parsed.transactions:
        await status_msg.edit_text(
            "📭 В этой PDF-выписке не найдено расходных операций."
            if is_ru
            else "📭 Бұл PDF-үзіндіде шығыс операциялары табылмады."
        )
        return

    items = [
        {
            "date_iso": tx.date_iso,
            "amount": tx.amount,
            "category": tx.category,
            "comment": tx.comment,
            "recipient": tx.recipient,
            "direction": tx.direction,
            "external_hash": tx.external_hash,
        }
        for tx in parsed.transactions
    ]
    summary = await db.import_expenses_bulk(user.id, items, user.first_name or "")
    metrics = await get_user_metrics(user.id)

    lines = [
        f"📄 <b>{escape(parsed.bank_name)} — {'Импорт завершён!' if is_ru else 'Импорт аяқталды!'}</b>\n",
        f"✅ {'Добавлено операций' if is_ru else 'Қосылған операциялар'}: <b>{summary['imported_count']}</b>",
        f"💸 {'Расходы' if is_ru else 'Шығындар'}: <b>{format_tenge(summary['imported_total'])}</b>",
    ]
    if summary["imported_incoming_count"] > 0:
        lines.append(
            f"↙️ {'Входящие переводы' if is_ru else 'Келген аударымдар'}: "
            f"<b>{summary['imported_incoming_count']}</b> (+<b>{format_tenge(summary['imported_incoming_total'])}</b>)"
        )
    if summary["skipped_count"] > 0:
        lines.append(
            f"⏭ {'Пропущено дубликатов' if is_ru else 'Қайталанғандар өткізілді'}: <b>{summary['skipped_count']}</b>"
        )

    if summary["category_breakdown"]:
        lines.append("\n<b>" + ("По категориям:" if is_ru else "Санаттар бойынша:") + "</b>")
        for cat_key, amount in sorted(summary["category_breakdown"].items(), key=lambda x: -x[1]):
            cat = get_category_info(cat_key, lang)
            lines.append(f"• {cat['icon']} {cat['name']}: <b>{format_tenge(amount)}</b>")

    if metrics["monthly_budget"] > 0:
        lines.append(
            f"\n💼 {'Остаток месячного бюджета' if is_ru else 'Айлық бюджет қалдығы'}: "
            f"<b>{format_tenge(metrics['remaining_budget'])}</b>"
        )

    await status_msg.edit_text("\n".join(lines), reply_markup=build_webapp_inline_kb(lang))


# ================== ЖЫЛДАМ БІР ХАБАРЛАМАМЕН ШЫҒЫН ЕНГІЗУ ==================


@router.message(F.text)
async def handle_quick_expense_text(message: Message) -> None:
    if not message.text or not message.from_user:
        return
    if message.text.startswith("/"):
        return

    lang = await db.get_user_language(message.from_user.id)
    parsed = parse_quick_expense(message.text)
    if not parsed:
        if lang == "ru":
            fallback = (
                "🤔 Не удалось распознать трату.\n\n"
                "Напишите категорию и сумму вместе:\n"
                "• <code>Обед 1500</code>\n"
                "• <code>Такси 1200</code>\n"
                "• <code>Кофе 900</code>\n\n"
                "Или используйте кнопки меню ниже 👇"
            )
        else:
            fallback = (
                "🤔 Хабарламаны түсіне алмадым.\n\n"
                "Шығынды тез қосу үшін санат пен соманы бірге жазыңыз:\n"
                "• <code>Тамақ 1500</code>\n"
                "• <code>Такси 1200</code>\n"
                "• <code>Кофе 900</code>\n\n"
                "Немесе төмендегі мәзір батырмаларын пайдаланыңыз 👇"
            )
        await message.answer(fallback, reply_markup=build_main_menu(lang))
        return

    cat_key, amount, comment = parsed
    recipient, direction = extract_transfer_info(cat_key, comment)
    created = await db.add_expense(
        message.from_user.id,
        cat_key,
        amount,
        recipient or comment,
        message.from_user.first_name or "",
        recipient=recipient,
        direction=direction,
    )
    if direction == "in":
        sender_label = escape(recipient or comment)
        if lang == "ru":
            reply_text = (
                "↙️ <b>Входящий перевод записан!</b>\n"
                f"👤 От кого: <b>{sender_label}</b>\n"
                f"💰 Сумма: <b>+{format_tenge(amount)}</b>\n\n"
                "ℹ️ Входящий перевод не уменьшает ваш месячный бюджет и дневной лимит."
            )
        else:
            reply_text = (
                "↙️ <b>Аударым түсті!</b>\n"
                f"👤 Кімнен: <b>{sender_label}</b>\n"
                f"💰 Сома: <b>+{format_tenge(amount)}</b>\n\n"
                "ℹ️ Келген аударым айлық бюджет пен күнделікті лимитті азайтпайды."
            )
    else:
        reply_text = await format_expense_saved_text(message.from_user.id, cat_key, amount, comment, lang)

    del_lbl = "↩️ Удалить" if lang == "ru" else "↩️ Өшіру"
    app_lbl = "📱 Приложение" if lang == "ru" else "📱 Қосымша"
    buttons = [[InlineKeyboardButton(text=del_lbl, callback_data=f"del_id:{created['id']}")]]
    webapp_url = get_webapp_url()
    if is_valid_https_url(webapp_url):
        buttons[0].append(InlineKeyboardButton(text=app_lbl, web_app=WebAppInfo(url=webapp_url)))

    await message.answer(reply_text, reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons))


# ================== ІСКЕ ҚОСУ ==================


def create_bot_and_dispatcher() -> tuple[Bot, Dispatcher]:
    token = os.getenv("BOT_TOKEN", "").strip()
    if not token or token == "YOUR_BOT_TOKEN_HERE":
        raise RuntimeError(
            "BOT_TOKEN орнатылмаған! .env файлын ашып, @BotFather берген токенді енгізіңіз."
        )
    bot = Bot(token=token, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    dp = Dispatcher(storage=MemoryStorage())
    dp.include_router(router)
    return bot, dp


async def configure_bot_ui(bot: Bot) -> None:
    commands = [
        BotCommand(command="start", description="Бастау және қосымшаны ашу"),
        BotCommand(command="add", description="Шығын қосу"),
        BotCommand(command="limit", description="Күнделікті лимит"),
        BotCommand(command="stats", description="Айлық статистика"),
        BotCommand(command="today", description="Бүгінгі шығындар"),
        BotCommand(command="transfers", description="Адамдарға аударымдар / Переводы"),
        BotCommand(command="budget", description="Айлық бюджетті орнату"),
        BotCommand(command="advice", description="Үнемдеу кеңестері"),
        BotCommand(command="lang", description="Тілді ауыстыру / Сменить язык"),
        BotCommand(command="help", description="Көмек"),
    ]
    await bot.set_my_commands(commands)

    webapp_url = get_webapp_url()
    if is_valid_https_url(webapp_url):
        await bot.set_chat_menu_button(
            menu_button=MenuButtonWebApp(
                text="Қосымша",
                web_app=WebAppInfo(url=webapp_url),
            )
        )
        logger.info("Mini App мәзір батырмасы орнатылды: %s", webapp_url)
    else:
        logger.warning(
            "WEBAPP_URL HTTPS емес немесе бос ('%s'). Mini App батырмасы HTTPS сілтеме қойылған соң іске қосылады.",
            webapp_url,
        )


async def run_bot() -> None:
    await db.init()
    bot, dp = create_bot_and_dispatcher()
    await configure_bot_ui(bot)
    logger.info("Telegram-бот іске қосылды (polling)...")
    try:
        await dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types())
    finally:
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(run_bot())
