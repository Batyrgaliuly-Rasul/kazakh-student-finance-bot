"""
Telegram Mini App үшін FastAPI backend сервері.
Telegram WebApp `initData` HMAC-SHA256 тексеруі арқылы қауіпсіз авторизация
және шығындар, бюджет, статистика, кеңестер API-лары.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import time
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any
from urllib.parse import parse_qsl

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, Header, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from database import db
from services import (
    CATEGORIES,
    calculate_budget_metrics,
    generate_personalized_advice,
    get_category_info,
)

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent
WEBAPP_DIR = BASE_DIR / "webapp"

INIT_DATA_MAX_AGE_SECONDS = 86_400  # 24 сағат


class ExpenseCreate(BaseModel):
    category: str = Field(..., min_length=1, max_length=50)
    amount: float = Field(..., gt=0, le=100_000_000)
    comment: str = Field(default="", max_length=200)


class BudgetUpdate(BaseModel):
    monthly_budget: float = Field(..., gt=0, le=100_000_000)


class TelegramUser(BaseModel):
    id: int
    first_name: str = ""
    username: str = ""


def verify_telegram_init_data(init_data: str, bot_token: str) -> TelegramUser:
    """
    Telegram Mini App initData қолтаңбасын ресми HMAC-SHA256 алгоритмімен тексереді.
    https://core.telegram.org/bots/webapps#validating-data-received-via-the-mini-app
    """
    if not init_data:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Telegram авторизация деректері (initData) табылмады.",
        )

    parsed_pairs = dict(parse_qsl(init_data, keep_blank_values=True))
    received_hash = parsed_pairs.pop("hash", None)
    if not received_hash:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="initData ішінде hash табылмады.",
        )

    # Уақыт жарамдылығын тексеру
    auth_date_raw = parsed_pairs.get("auth_date")
    if auth_date_raw:
        try:
            auth_date = int(auth_date_raw)
            if abs(time.time() - auth_date) > INIT_DATA_MAX_AGE_SECONDS:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Сессия мерзімі аяқталды. Қосымшаны қайта ашыңыз.",
                )
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="auth_date форматы қате.",
            ) from exc

    data_check_string = "\n".join(f"{k}={v}" for k, v in sorted(parsed_pairs.items()))
    secret_key = hmac.new(b"WebAppData", bot_token.encode("utf-8"), hashlib.sha256).digest()
    expected_hash = hmac.new(
        secret_key,
        data_check_string.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()

    if not hmac.compare_digest(expected_hash, received_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Telegram қолтаңбасы расталмады.",
        )

    user_json = parsed_pairs.get("user")
    if not user_json:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Пайдаланушы деректері табылмады.",
        )

    try:
        user_data = json.loads(user_json)
        return TelegramUser(
            id=int(user_data["id"]),
            first_name=str(user_data.get("first_name", "")),
            username=str(user_data.get("username", "")),
        )
    except (ValueError, KeyError, TypeError) as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Пайдаланушы деректерін оқу мүмкін болмады.",
        ) from exc


async def get_current_user(
    x_telegram_init_data: str | None = Header(default=None, alias="X-Telegram-Init-Data"),
) -> TelegramUser:
    bot_token = os.getenv("BOT_TOKEN", "").strip()
    dev_mode = os.getenv("DEV_MODE", "false").strip().lower() == "true"

    if x_telegram_init_data:
        if not bot_token or bot_token == "YOUR_BOT_TOKEN_HERE":
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Серверде BOT_TOKEN бапталмаған.",
            )
        user = verify_telegram_init_data(x_telegram_init_data, bot_token)
        await db.ensure_user(user.id, user.first_name)
        return user

    if dev_mode:
        demo_user_id = int(os.getenv("DEV_USER_ID", "999999"))
        user = TelegramUser(id=demo_user_id, first_name="Студент")
        await db.ensure_user(user.id, user.first_name)
        return user

    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Қосымшаны Telegram ішінен ашыңыз.",
    )


async def build_dashboard_payload(user: TelegramUser) -> dict[str, Any]:
    budget = await db.get_user_budget(user.id)
    month_expenses = await db.get_month_expenses(user.id)
    today_expenses = await db.get_today_expenses(user.id)
    category_totals = await db.get_category_totals(user.id)

    month_spent = sum(e["amount"] for e in month_expenses)
    today_spent = sum(e["amount"] for e in today_expenses)
    metrics = calculate_budget_metrics(budget, month_spent, today_spent)
    advice = generate_personalized_advice(category_totals, metrics)

    category_stats = []
    for cat_key, total in category_totals.items():
        info = get_category_info(cat_key)
        percent = round((total / month_spent) * 100, 1) if month_spent > 0 else 0.0
        category_stats.append(
            {
                "key": info["key"],
                "name": info["name"],
                "icon": info["icon"],
                "color": info["color"],
                "total": round(total, 2),
                "percent": percent,
            }
        )

    enriched_recent = [
        {
            **item,
            "category_name": get_category_info(item["category"])["name"],
            "category_icon": get_category_info(item["category"])["icon"],
            "category_color": get_category_info(item["category"])["color"],
        }
        for item in month_expenses[:50]
    ]

    enriched_today = [
        {
            **item,
            "category_name": get_category_info(item["category"])["name"],
            "category_icon": get_category_info(item["category"])["icon"],
            "category_color": get_category_info(item["category"])["color"],
        }
        for item in today_expenses
    ]

    return {
        "user": {
            "id": user.id,
            "first_name": user.first_name or "Студент",
        },
        "metrics": metrics,
        "categories": list(CATEGORIES.values()),
        "category_stats": category_stats,
        "today_expenses": enriched_today,
        "recent_expenses": enriched_recent,
        "advice": advice,
    }


@asynccontextmanager
async def lifespan(_app: FastAPI):
    await db.init()
    yield


app = FastAPI(
    title="Қаржы Көмекші — Telegram Mini App API",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
async def health_check() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/dashboard")
async def get_dashboard(user: TelegramUser = Depends(get_current_user)) -> dict[str, Any]:
    return await build_dashboard_payload(user)


@app.post("/api/expenses", status_code=status.HTTP_201_CREATED)
async def create_expense(
    payload: ExpenseCreate,
    user: TelegramUser = Depends(get_current_user),
) -> dict[str, Any]:
    cat_key = payload.category.strip().lower()
    if cat_key not in CATEGORIES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Санат дұрыс таңдалмады.",
        )

    created = await db.add_expense(
        user_id=user.id,
        category=cat_key,
        amount=payload.amount,
        comment=payload.comment,
        first_name=user.first_name,
    )
    dashboard = await build_dashboard_payload(user)
    return {"expense": created, "dashboard": dashboard}


@app.delete("/api/expenses/{expense_id}")
async def remove_expense(
    expense_id: int,
    user: TelegramUser = Depends(get_current_user),
) -> dict[str, Any]:
    deleted = await db.delete_expense(user.id, expense_id)
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Шығын табылмады.",
        )
    dashboard = await build_dashboard_payload(user)
    return {"deleted": deleted, "dashboard": dashboard}


@app.put("/api/budget")
async def update_budget(
    payload: BudgetUpdate,
    user: TelegramUser = Depends(get_current_user),
) -> dict[str, Any]:
    await db.set_user_budget(user.id, payload.monthly_budget, user.first_name)
    dashboard = await build_dashboard_payload(user)
    return {"dashboard": dashboard}


# Mini App статикалық файлдарын тарату
if WEBAPP_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(WEBAPP_DIR)), name="static")


@app.get("/")
async def serve_webapp_index() -> FileResponse:
    index_file = WEBAPP_DIR / "index.html"
    if not index_file.exists():
        raise HTTPException(status_code=404, detail="webapp/index.html табылмады.")
    return FileResponse(index_file)
