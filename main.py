"""
Біріктірілген іске қосу файлы: FastAPI (Mini App API) + aiogram 3 Telegram-бот
бір процесте қатар жұмыс істейді.
"""

from __future__ import annotations

import asyncio
import logging
import os

import uvicorn
from dotenv import load_dotenv

from api import app
from bot import configure_bot_ui, create_bot_and_dispatcher
from database import db

load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger("main")


async def run_all() -> None:
    await db.init()

    host = os.getenv("HOST", "0.0.0.0")
    port = int(os.getenv("PORT", "8000"))

    config = uvicorn.Config(app=app, host=host, port=port, log_level="info")
    server = uvicorn.Server(config)

    bot, dp = create_bot_and_dispatcher()
    await configure_bot_ui(bot)

    logger.info("FastAPI сервері (http://%s:%s) және Telegram-бот іске қосылуда...", host, port)

    api_task = asyncio.create_task(server.serve(), name="fastapi-server")
    bot_task = asyncio.create_task(
        dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types()),
        name="telegram-bot",
    )

    try:
        done, pending = await asyncio.wait(
            {api_task, bot_task},
            return_when=asyncio.FIRST_COMPLETED,
        )
        for task in pending:
            task.cancel()
        for task in done:
            exc = task.exception()
            if exc:
                raise exc
    finally:
        await bot.session.close()


if __name__ == "__main__":
    try:
        asyncio.run(run_all())
    except KeyboardInterrupt:
        logger.info("Қосымша тоқтатылды.")
