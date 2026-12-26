"""
Студенттерге арналған қазақ тіліндегі қаржылық Telegram-бот (aiogram 3).
Жылдам хабарламамен шығын тіркеу, күнделікті лимит, статистика,
жеке үнемдеу кеңестері және Telegram Mini App интеграциясы.
"""

from __future__ import annotations

import asyncio
import logging
import os
import re
from html import escape

from aiogram import Bot, Dispatcher, F, Router
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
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
    CATEGORIES,
    calculate_budget_metrics,
    format_tenge,
    generate_personalized_advice,
    get_category_info,
    parse_quick_expense,
)

load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger("finance_bot")

# Мәзір батырмалары (қазақ тілінде)
BTN_OPEN_APP = "📱 Қосымшаны ашу"
BTN_ADD = "➕ Шығын қосу"
BTN_STATS = "📊 Статистика"
BTN_LIMIT = "💰 Күнделікті лимит"
BTN_BUDGET = "🎯 Бюджет"
BTN_ADVICE = "💡 Үнемдеу кеңестері"
BTN_TODAY = "📅 Бүгін"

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


def build_main_menu() -> ReplyKeyboardMarkup:
    webapp_url = get_webapp_url()
    rows: list[list[KeyboardButton]] = []
    if is_valid_https_url(webapp_url):
        rows.append([KeyboardButton(text=BTN_OPEN_APP, web_app=WebAppInfo(url=webapp_url))])
    rows.extend(
        [
            [KeyboardButton(text=BTN_ADD), KeyboardButton(text=BTN_STATS)],
            [KeyboardButton(text=BTN_LIMIT), KeyboardButton(text=BTN_BUDGET)],
            [KeyboardButton(text=BTN_ADVICE), KeyboardButton(text=BTN_TODAY)],
        ]
    )
    return ReplyKeyboardMarkup(keyboard=rows, resize_keyboard=True)


def build_webapp_inline_kb() -> InlineKeyboardMarkup | None:
    webapp_url = get_webapp_url()
    if not is_valid_https_url(webapp_url):
        return None
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text=BTN_OPEN_APP, web_app=WebAppInfo(url=webapp_url))]
        ]
    )


def build_categories_kb() -> InlineKeyboardMarkup:
    items = list(CATEGORIES.values())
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
    rows.append([InlineKeyboardButton(text="❌ Болдырмау", callback_data="cancel")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def build_quick_amounts_kb() -> InlineKeyboardMarkup:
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
                InlineKeyboardButton(text="⬅️ Санатқа қайту", callback_data="back_cat"),
                InlineKeyboardButton(text="❌ Болдырмау", callback_data="cancel"),
            ],
        ]
    )


def build_budget_presets_kb() -> InlineKeyboardMarkup:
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
            [InlineKeyboardButton(text="❌ Болдырмау", callback_data="cancel")],
        ]
    )


def build_stats_kb(active: str = "month") -> InlineKeyboardMarkup:
    rows = [
        [
            InlineKeyboardButton(
                text="• 📅 Бүгін •" if active == "today" else "📅 Бүгін",
                callback_data="view:today",
            ),
            InlineKeyboardButton(
                text="• 📊 Осы ай •" if active == "month" else "📊 Осы ай",
                callback_data="view:month",
            ),
        ],
        [InlineKeyboardButton(text="↩️ Соңғы шығынды өшіру", callback_data="del_last")],
    ]
    webapp_url = get_webapp_url()
    if is_valid_https_url(webapp_url):
        rows.append(
            [InlineKeyboardButton(text="📈 Толық диаграмма (Қосымша)", web_app=WebAppInfo(url=webapp_url))]
        )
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
) -> str:
    cat = get_category_info(category_key)
    metrics = await get_user_metrics(user_id)

    lines = [
        "✅ <b>Шығын тіркелді!</b>",
        f"{cat['icon']} Санат: <b>{cat['name']}</b>",
        f"💸 Сома: <b>{format_tenge(amount)}</b>",
    ]
    if comment and comment.lower() != cat["name"].lower() and comment.lower() != category_key:
        lines.append(f"📝 Түсініктеме: <i>{escape(comment)}</i>")

    if metrics["monthly_budget"] > 0:
        lines.append("")
        if metrics["today_remaining"] >= 0:
            lines.append(
                f"📊 Бүгінгі лимиттен қалғаны: <b>{format_tenge(metrics['today_remaining'])}</b>"
            )
        else:
            lines.append(
                f"⚠️ Бүгінгі лимиттен <b>{format_tenge(abs(metrics['today_remaining']))}</b> асып кеттіңіз!"
            )
        lines.append(
            f"💼 Айлық қалдық: <b>{format_tenge(metrics['remaining_budget'])}</b> "
            f"(қалған күндер: {metrics['days_left']})"
        )
    else:
        lines.append("\n💡 Күнделікті лимитті көру үшін <b>🎯 Бюджет</b> арқылы айлық бюджетті орнатыңыз.")

    return "\n".join(lines)


async def format_today_text(user_id: int) -> str:
    expenses = await db.get_today_expenses(user_id)
    if not expenses:
        return (
            "📭 <b>Бүгін әзірге шығын жоқ.</b>\n\n"
            "Шығынды тез қосу үшін чатқа жазыңыз, мысалы:\n"
            "<code>Тамақ 1500</code> немесе <code>Такси 1200</code>"
        )

    total = sum(e["amount"] for e in expenses)
    lines = ["📅 <b>Бүгінгі шығындар:</b>\n"]
    for item in expenses:
        cat = get_category_info(item["category"])
        time_str = item["created_at"][11:16] if len(item["created_at"]) >= 16 else ""
        comment_part = f" — <i>{escape(item['comment'])}</i>" if item["comment"] else ""
        lines.append(
            f"• {cat['icon']} {cat['name']}: <b>{format_tenge(item['amount'])}</b>{comment_part} ({time_str})"
        )
    lines.append(f"\n<b>Бүгінгі жалпы шығын: {format_tenge(total)}</b>")
    return "\n".join(lines)


async def format_month_stats_text(user_id: int) -> str:
    totals = await db.get_category_totals(user_id)
    metrics = await get_user_metrics(user_id)

    if not totals:
        return (
            "📭 <b>Осы айда әзірге шығын тіркелмеген.</b>\n\n"
            "Алғашқы шығынды қосу үшін <code>Кофе 900</code> деп жазыңыз немесе <b>➕ Шығын қосу</b> батырмасын басыңыз."
        )

    total = sum(totals.values())
    lines = ["📊 <b>Осы айдың статистикасы:</b>\n"]
    for cat_key, amount in totals.items():
        cat = get_category_info(cat_key)
        pct = (amount / total * 100) if total > 0 else 0
        filled = int(round(pct / 10))
        bar = "▓" * filled + "░" * (10 - filled)
        lines.append(f"{cat['icon']} <b>{cat['name']}</b>\n{bar} {format_tenge(amount)} ({pct:.0f}%)")

    lines.append(f"\n<b>Жалпы шығын: {format_tenge(total)}</b>")
    if metrics["monthly_budget"] > 0:
        lines.append(f"🎯 Айлық бюджет: {format_tenge(metrics['monthly_budget'])}")
        if metrics["remaining_budget"] >= 0:
            lines.append(f"✅ Қалған сома: <b>{format_tenge(metrics['remaining_budget'])}</b>")
        else:
            lines.append(f"⚠️ Асып кетті: <b>{format_tenge(abs(metrics['remaining_budget']))}</b>")
    return "\n".join(lines)


async def format_limit_text(user_id: int) -> str:
    metrics = await get_user_metrics(user_id)
    if metrics["monthly_budget"] <= 0:
        return (
            "🎯 <b>Айлық бюджет әлі орнатылмаған.</b>\n\n"
            "Күнделікті лимитті есептеу үшін <b>🎯 Бюджет</b> батырмасын басыңыз "
            "немесе <code>/budget 80000</code> деп жазыңыз."
        )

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


async def format_advice_text(user_id: int) -> str:
    totals = await db.get_category_totals(user_id)
    metrics = await get_user_metrics(user_id)
    report = generate_personalized_advice(totals, metrics)

    lines = [
        "💡 <b>Жеке үнемдеу кеңестері</b>\n",
        f"📌 {escape(report['summary'])}\n",
    ]
    for idx, tip in enumerate(report["tips"][:4], start=1):
        prefix = "⚠️" if tip["type"] == "warning" else f"{idx}."
        lines.append(f"{prefix} <b>{escape(tip['title'])}</b>\n{escape(tip['text'])}\n")

    return "\n".join(lines).strip()


# ================== КОМАНДАЛАР ==================


@router.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext) -> None:
    await state.clear()
    user = message.from_user
    if user:
        await db.ensure_user(user.id, user.first_name or "")
    first_name = escape(user.first_name) if user and user.first_name else "досым"

    text = (
        f"Сәлем, <b>{first_name}</b>! 👋\n\n"
        "Мен — студенттерге арналған қазақ тіліндегі <b>қаржылық көмекші ботпын</b>.\n\n"
        "✨ <b>Не істей аламын?</b>\n"
        "• <b>Бір хабарламамен шығын тіркеу:</b> жай ғана <code>Тамақ 1500</code>, <code>Такси 1200</code> немесе <code>Кофе 900</code> деп жазыңыз.\n"
        "• <b>Күнделікті лимит:</b> айлық бюджетіңізге қарай күніне қанша теңге жұмсауға болатынын есептеймін.\n"
        "• <b>Үнемдеу кеңестері:</b> ең көп шығын кететін санатты талдап, жеке кеңес беремін.\n"
        "• <b>Қосымша (Mini App):</b> әдемі диаграммалар, прогресс-бар және шығындар тарихы.\n\n"
        "Бастау үшін төмендегі <b>«📱 Қосымшаны ашу»</b> батырмасын басыңыз немесе алғашқы шығыныңызды жазыңыз!"
    )

    await message.answer(text, reply_markup=build_main_menu())
    inline_kb = build_webapp_inline_kb()
    if inline_kb:
        await message.answer(
            "👇 Толық интерфейсті ашу үшін батырманы басыңыз:",
            reply_markup=inline_kb,
        )


@router.message(Command("help"))
async def cmd_help(message: Message) -> None:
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
        "• /advice — Жеке үнемдеу кеңестері"
    )
    await message.answer(text, reply_markup=build_main_menu())


@router.message(Command("cancel"))
async def cmd_cancel(message: Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer("Әрекет тоқтатылды.", reply_markup=build_main_menu())


# ================== БЮДЖЕТ ==================


@router.message(Command("budget"))
@router.message(F.text == BTN_BUDGET)
async def cmd_budget(message: Message, state: FSMContext, command: CommandObject | None = None) -> None:
    await state.clear()
    user = message.from_user
    if not user:
        return

    if command and command.args:
        raw = re.sub(r"[^\d.,]", "", command.args).replace(",", ".")
        try:
            amount = float(raw)
            if amount <= 0:
                raise ValueError
            await db.set_user_budget(user.id, amount, user.first_name or "")
            limit_info = await format_limit_text(user.id)
            await message.answer(
                f"✅ Айлық бюджет орнатылды: <b>{format_tenge(amount)}</b>\n\n{limit_info}",
                reply_markup=build_main_menu(),
            )
            return
        except ValueError:
            await message.answer("⚠️ Дұрыс сома жазыңыз, мысалы: <code>/budget 80000</code>")
            return

    current = await db.get_user_budget(user.id)
    hint = f"Қазіргі айлық бюджетіңіз: <b>{format_tenge(current)}</b>\n\n" if current > 0 else ""
    await state.set_state(BudgetForm.waiting_budget)
    await message.answer(
        f"🎯 <b>Айлық бюджетті баптау</b>\n\n{hint}"
        "Төмендегі дайын нұсқаны таңдаңыз немесе өз сомаңызды жазыңыз (мысалы: <code>80000</code>):",
        reply_markup=build_budget_presets_kb(),
    )


@router.callback_query(F.data.startswith("set_budget:"))
async def cb_set_budget(callback: CallbackQuery, state: FSMContext) -> None:
    await callback.answer()
    amount = float(callback.data.split(":", 1)[1])
    user = callback.from_user
    await db.set_user_budget(user.id, amount, user.first_name or "")
    await state.clear()
    limit_info = await format_limit_text(user.id)
    if callback.message:
        await callback.message.edit_text(
            f"✅ Айлық бюджет орнатылды: <b>{format_tenge(amount)}</b>\n\n{limit_info}"
        )


@router.message(BudgetForm.waiting_budget)
async def process_budget_input(message: Message, state: FSMContext) -> None:
    if not message.text or not message.from_user:
        return
    raw = re.sub(r"[^\d.,]", "", message.text).replace(",", ".")
    try:
        amount = float(raw)
        if amount <= 0 or amount > 100_000_000:
            raise ValueError
    except ValueError:
        await message.answer("⚠️ Дұрыс сан енгізіңіз (мысалы: <code>80000</code>):")
        return

    await db.set_user_budget(message.from_user.id, amount, message.from_user.first_name or "")
    await state.clear()
    limit_info = await format_limit_text(message.from_user.id)
    await message.answer(
        f"✅ Айлық бюджет орнатылды: <b>{format_tenge(amount)}</b>\n\n{limit_info}",
        reply_markup=build_main_menu(),
    )


# ================== ШЫҒЫН ҚОСУ (БАТЫРМАЛАРМЕН) ==================


@router.message(Command("add"))
@router.message(F.text == BTN_ADD)
async def cmd_add(message: Message, state: FSMContext, command: CommandObject | None = None) -> None:
    await state.clear()
    if command and command.args:
        parsed = parse_quick_expense(command.args)
        if parsed and message.from_user:
            cat_key, amount, comment = parsed
            created = await db.add_expense(
                message.from_user.id,
                cat_key,
                amount,
                comment,
                message.from_user.first_name or "",
            )
            reply_text = await format_expense_saved_text(message.from_user.id, cat_key, amount, comment)
            await message.answer(
                reply_text,
                reply_markup=InlineKeyboardMarkup(
                    inline_keyboard=[
                        [InlineKeyboardButton(text="↩️ Өшіру", callback_data=f"del_id:{created['id']}")]
                    ]
                ),
            )
            return

    await message.answer("Шығын санатын таңдаңыз:", reply_markup=build_categories_kb())


@router.callback_query(F.data.startswith("cat:"))
async def cb_choose_category(callback: CallbackQuery, state: FSMContext) -> None:
    await callback.answer()
    cat_key = callback.data.split(":", 1)[1]
    cat = get_category_info(cat_key)
    await state.set_state(ExpenseForm.waiting_amount)
    await state.update_data(category=cat_key)
    if callback.message:
        await callback.message.edit_text(
            f"Санат: <b>{cat['icon']} {cat['name']}</b>\n\n"
            "Соманы таңдаңыз немесе чатқа өзіңіз жазыңыз (мысалы: <code>1500</code> немесе <code>1500 түскі ас</code>):",
            reply_markup=build_quick_amounts_kb(),
        )


@router.callback_query(F.data == "back_cat")
async def cb_back_categories(callback: CallbackQuery, state: FSMContext) -> None:
    await callback.answer()
    await state.clear()
    if callback.message:
        await callback.message.edit_text("Шығын санатын таңдаңыз:", reply_markup=build_categories_kb())


@router.callback_query(F.data.startswith("amt:"))
async def cb_quick_amount(callback: CallbackQuery, state: FSMContext) -> None:
    await callback.answer()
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
    reply_text = await format_expense_saved_text(callback.from_user.id, cat_key, amount)
    if callback.message:
        await callback.message.edit_text(
            reply_text,
            reply_markup=InlineKeyboardMarkup(
                inline_keyboard=[
                    [
                        InlineKeyboardButton(text="➕ Тағы қосу", callback_data="back_cat"),
                        InlineKeyboardButton(text="↩️ Өшіру", callback_data=f"del_id:{created['id']}"),
                    ]
                ]
            ),
        )


@router.message(ExpenseForm.waiting_amount)
async def process_amount_input(message: Message, state: FSMContext) -> None:
    if not message.text or not message.from_user:
        return
    match = re.search(r"(\d+(?:[ \u00a0]\d{3})*(?:[.,]\d{1,2})?)", message.text)
    if not match:
        await message.answer("⚠️ Дұрыс сома енгізіңіз (мысалы: <code>1500</code>):")
        return

    amount = float(match.group(1).replace(" ", "").replace("\u00a0", "").replace(",", "."))
    if amount <= 0 or amount > 100_000_000:
        await message.answer("⚠️ Сома 0-ден үлкен болуы керек! Қайта жазыңыз:")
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
    reply_text = await format_expense_saved_text(message.from_user.id, cat_key, amount, comment)
    await message.answer(
        reply_text,
        reply_markup=InlineKeyboardMarkup(
            inline_keyboard=[
                [
                    InlineKeyboardButton(text="➕ Тағы қосу", callback_data="back_cat"),
                    InlineKeyboardButton(text="↩️ Өшіру", callback_data=f"del_id:{created['id']}"),
                ]
            ]
        ),
    )


# ================== ЛИМИТ, СТАТИСТИКА, КЕҢЕСТЕР ==================


@router.message(Command("limit"))
@router.message(F.text == BTN_LIMIT)
async def cmd_limit(message: Message, state: FSMContext) -> None:
    await state.clear()
    if message.from_user:
        await message.answer(await format_limit_text(message.from_user.id), reply_markup=build_main_menu())


@router.message(Command("today"))
@router.message(F.text == BTN_TODAY)
async def cmd_today(message: Message, state: FSMContext) -> None:
    await state.clear()
    if message.from_user:
        await message.answer(
            await format_today_text(message.from_user.id),
            reply_markup=build_stats_kb(active="today"),
        )


@router.message(Command("stats"))
@router.message(F.text == BTN_STATS)
async def cmd_stats(message: Message, state: FSMContext) -> None:
    await state.clear()
    if message.from_user:
        await message.answer(
            await format_month_stats_text(message.from_user.id),
            reply_markup=build_stats_kb(active="month"),
        )


@router.message(Command("advice"))
@router.message(F.text == BTN_ADVICE)
async def cmd_advice(message: Message, state: FSMContext) -> None:
    await state.clear()
    if message.from_user:
        await message.answer(await format_advice_text(message.from_user.id), reply_markup=build_main_menu())


# ================== CALLBACK-ТЕР ==================


@router.callback_query(F.data == "cancel")
async def cb_cancel(callback: CallbackQuery, state: FSMContext) -> None:
    await callback.answer()
    await state.clear()
    if callback.message:
        await callback.message.edit_text("Болдырылмады.")


@router.callback_query(F.data == "view:today")
async def cb_view_today(callback: CallbackQuery) -> None:
    await callback.answer()
    if callback.message:
        await callback.message.edit_text(
            await format_today_text(callback.from_user.id),
            reply_markup=build_stats_kb(active="today"),
        )


@router.callback_query(F.data == "view:month")
async def cb_view_month(callback: CallbackQuery) -> None:
    await callback.answer()
    if callback.message:
        await callback.message.edit_text(
            await format_month_stats_text(callback.from_user.id),
            reply_markup=build_stats_kb(active="month"),
        )


@router.callback_query(F.data == "del_last")
async def cb_delete_last(callback: CallbackQuery) -> None:
    await callback.answer()
    deleted = await db.delete_last_expense(callback.from_user.id)
    if callback.message:
        if deleted:
            cat = get_category_info(deleted["category"])
            await callback.message.edit_text(
                f"🗑 Өшірілді: {cat['icon']} {cat['name']} — <b>{format_tenge(deleted['amount'])}</b>"
            )
        else:
            await callback.message.edit_text("Өшіретін шығын табылмады.")


@router.callback_query(F.data.startswith("del_id:"))
async def cb_delete_by_id(callback: CallbackQuery) -> None:
    await callback.answer()
    expense_id = int(callback.data.split(":", 1)[1])
    deleted = await db.delete_expense(callback.from_user.id, expense_id)
    if callback.message:
        if deleted:
            cat = get_category_info(deleted["category"])
            await callback.message.edit_text(
                f"🗑 Шығын өшірілді: {cat['icon']} {cat['name']} — <b>{format_tenge(deleted['amount'])}</b>"
            )
        else:
            await callback.message.edit_text("Бұл шығын бұрын өшірілген.")


# ================== ЖЫЛДАМ БІР ХАБАРЛАМАМЕН ШЫҒЫН ЕНГІЗУ ==================


@router.message(F.text)
async def handle_quick_expense_text(message: Message) -> None:
    if not message.text or not message.from_user:
        return
    if message.text.startswith("/"):
        return

    parsed = parse_quick_expense(message.text)
    if not parsed:
        await message.answer(
            "🤔 Хабарламаны түсіне алмадым.\n\n"
            "Шығынды тез қосу үшін санат пен соманы бірге жазыңыз:\n"
            "• <code>Тамақ 1500</code>\n"
            "• <code>Такси 1200</code>\n"
            "• <code>Кофе 900</code>\n\n"
            "Немесе төмендегі мәзір батырмаларын пайдаланыңыз 👇",
            reply_markup=build_main_menu(),
        )
        return

    cat_key, amount, comment = parsed
    created = await db.add_expense(
        message.from_user.id,
        cat_key,
        amount,
        comment,
        message.from_user.first_name or "",
    )
    reply_text = await format_expense_saved_text(message.from_user.id, cat_key, amount, comment)

    buttons = [[InlineKeyboardButton(text="↩️ Өшіру", callback_data=f"del_id:{created['id']}")]]
    webapp_url = get_webapp_url()
    if is_valid_https_url(webapp_url):
        buttons[0].append(
            InlineKeyboardButton(text="📱 Қосымша", web_app=WebAppInfo(url=webapp_url))
        )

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
        BotCommand(command="budget", description="Айлық бюджетті орнату"),
        BotCommand(command="advice", description="Үнемдеу кеңестері"),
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
