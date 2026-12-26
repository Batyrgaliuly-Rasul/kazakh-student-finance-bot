"""
Деректер базасымен асинхронды жұмыс (SQLite + aiosqlite).
Пайдаланушылар, айлық бюджет және шығындар тарихы сақталады.
"""

from __future__ import annotations

import os
from datetime import date, datetime
from pathlib import Path
from typing import Any

import aiosqlite

DEFAULT_DB_PATH = os.getenv("DB_PATH", str(Path(__file__).resolve().parent / "finance.db"))


class Database:
    def __init__(self, db_path: str = DEFAULT_DB_PATH) -> None:
        self.db_path = db_path

    async def init(self) -> None:
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute("PRAGMA foreign_keys = ON;")
            await db.execute(
                """
                CREATE TABLE IF NOT EXISTS users (
                    user_id INTEGER PRIMARY KEY,
                    first_name TEXT DEFAULT '',
                    monthly_budget REAL DEFAULT 0,
                    language TEXT DEFAULT 'kk',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )
            # Бар деректер базасына language бағанын қауіпсіз қосу (миграция)
            async with db.execute("PRAGMA table_info(users)") as cursor:
                columns = {row[1] for row in await cursor.fetchall()}
            if "language" not in columns:
                await db.execute("ALTER TABLE users ADD COLUMN language TEXT DEFAULT 'kk'")
            await db.execute(
                """
                CREATE TABLE IF NOT EXISTS expenses (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    category TEXT NOT NULL,
                    amount REAL NOT NULL,
                    comment TEXT DEFAULT '',
                    recipient TEXT DEFAULT '',
                    direction TEXT DEFAULT 'out',
                    created_at TEXT NOT NULL,
                    external_hash TEXT DEFAULT '',
                    FOREIGN KEY (user_id) REFERENCES users (user_id) ON DELETE CASCADE
                )
                """
            )
            async with db.execute("PRAGMA table_info(expenses)") as cursor:
                exp_columns = {row[1] for row in await cursor.fetchall()}
            if "external_hash" not in exp_columns:
                await db.execute("ALTER TABLE expenses ADD COLUMN external_hash TEXT DEFAULT ''")
            if "recipient" not in exp_columns:
                await db.execute("ALTER TABLE expenses ADD COLUMN recipient TEXT DEFAULT ''")
            if "direction" not in exp_columns:
                await db.execute("ALTER TABLE expenses ADD COLUMN direction TEXT DEFAULT 'out'")
            await db.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_expenses_user_created
                ON expenses (user_id, created_at DESC)
                """
            )
            await db.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_expenses_user_hash
                ON expenses (user_id, external_hash)
                """
            )
            await db.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_expenses_user_recipient
                ON expenses (user_id, recipient)
                """
            )
            await db.commit()

    async def ensure_user(self, user_id: int, first_name: str = "") -> None:
        now = datetime.now().isoformat(timespec="seconds")
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                """
                INSERT INTO users (user_id, first_name, monthly_budget, created_at, updated_at)
                VALUES (?, ?, 0, ?, ?)
                ON CONFLICT(user_id) DO UPDATE SET
                    first_name = CASE WHEN excluded.first_name != '' THEN excluded.first_name ELSE users.first_name END,
                    updated_at = excluded.updated_at
                """,
                (user_id, first_name, now, now),
            )
            await db.commit()

    async def get_user_language(self, user_id: int) -> str:
        async with aiosqlite.connect(self.db_path) as db:
            async with db.execute(
                "SELECT language FROM users WHERE user_id = ?",
                (user_id,),
            ) as cursor:
                row = await cursor.fetchone()
                lang = str(row[0]) if row and row[0] else "kk"
                return lang if lang in ("kk", "ru") else "kk"

    async def set_user_language(self, user_id: int, language: str, first_name: str = "") -> str:
        lang = language if language in ("kk", "ru") else "kk"
        now = datetime.now().isoformat(timespec="seconds")
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                """
                INSERT INTO users (user_id, first_name, monthly_budget, language, created_at, updated_at)
                VALUES (?, ?, 0, ?, ?, ?)
                ON CONFLICT(user_id) DO UPDATE SET
                    language = excluded.language,
                    first_name = CASE WHEN excluded.first_name != '' THEN excluded.first_name ELSE users.first_name END,
                    updated_at = excluded.updated_at
                """,
                (user_id, first_name, lang, now, now),
            )
            await db.commit()
        return lang

    async def get_user_budget(self, user_id: int) -> float:
        async with aiosqlite.connect(self.db_path) as db:
            async with db.execute(
                "SELECT monthly_budget FROM users WHERE user_id = ?",
                (user_id,),
            ) as cursor:
                row = await cursor.fetchone()
                return float(row[0]) if row else 0.0

    async def set_user_budget(self, user_id: int, budget: float, first_name: str = "") -> float:
        now = datetime.now().isoformat(timespec="seconds")
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                """
                INSERT INTO users (user_id, first_name, monthly_budget, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(user_id) DO UPDATE SET
                    monthly_budget = excluded.monthly_budget,
                    first_name = CASE WHEN excluded.first_name != '' THEN excluded.first_name ELSE users.first_name END,
                    updated_at = excluded.updated_at
                """,
                (user_id, first_name, budget, now, now),
            )
            await db.commit()
        return budget

    async def add_expense(
        self,
        user_id: int,
        category: str,
        amount: float,
        comment: str = "",
        first_name: str = "",
        created_at: str | None = None,
        external_hash: str = "",
        recipient: str = "",
        direction: str = "out",
    ) -> dict[str, Any]:
        now = created_at or datetime.now().isoformat(timespec="seconds")
        clean_recipient = recipient.strip()
        clean_comment = comment.strip()
        clean_direction = "in" if direction == "in" else "out"
        if category == "аударымдар" and not clean_recipient and clean_comment:
            clean_recipient = clean_comment
        await self.ensure_user(user_id, first_name)
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute(
                """
                INSERT INTO expenses (user_id, category, amount, comment, recipient, direction, created_at, external_hash)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (user_id, category, amount, clean_comment, clean_recipient, clean_direction, now, external_hash),
            )
            expense_id = cursor.lastrowid
            await db.commit()
        return {
            "id": expense_id,
            "user_id": user_id,
            "category": category,
            "amount": float(amount),
            "comment": clean_comment,
            "recipient": clean_recipient,
            "direction": clean_direction,
            "created_at": now,
        }

    async def import_expenses_bulk(
        self,
        user_id: int,
        items: list[dict[str, Any]],
        first_name: str = "",
    ) -> dict[str, Any]:
        """
        PDF үзіндіден операцияларды топтап сақтайды (external_hash арқылы дубликаттарды өткізіп жібереді).
        """
        await self.ensure_user(user_id, first_name)
        imported_count = 0
        skipped_count = 0
        imported_total = 0.0
        imported_incoming_count = 0
        imported_incoming_total = 0.0
        category_breakdown: dict[str, float] = {}

        async with aiosqlite.connect(self.db_path) as db:
            async with db.execute(
                "SELECT external_hash FROM expenses WHERE user_id = ? AND external_hash != ''",
                (user_id,),
            ) as cursor:
                existing_hashes = {row[0] for row in await cursor.fetchall()}

            for item in items:
                ext_hash = item.get("external_hash", "")
                if ext_hash and ext_hash in existing_hashes:
                    skipped_count += 1
                    continue

                clean_recipient = str(item.get("recipient", "")).strip()
                clean_comment = str(item.get("comment", "")).strip()
                clean_direction = "in" if item.get("direction") == "in" else "out"
                amt = float(item["amount"])
                await db.execute(
                    """
                    INSERT INTO expenses (user_id, category, amount, comment, recipient, direction, created_at, external_hash)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        user_id,
                        item["category"],
                        amt,
                        clean_comment,
                        clean_recipient,
                        clean_direction,
                        item["date_iso"],
                        ext_hash,
                    ),
                )
                if ext_hash:
                    existing_hashes.add(ext_hash)
                imported_count += 1
                if clean_direction == "in":
                    imported_incoming_count += 1
                    imported_incoming_total += amt
                else:
                    imported_total += amt
                    cat = item["category"]
                    category_breakdown[cat] = category_breakdown.get(cat, 0.0) + amt

            await db.commit()

        return {
            "imported_count": imported_count,
            "skipped_count": skipped_count,
            "imported_total": round(imported_total, 2),
            "imported_incoming_count": imported_incoming_count,
            "imported_incoming_total": round(imported_incoming_total, 2),
            "category_breakdown": category_breakdown,
        }

    async def delete_expense(self, user_id: int, expense_id: int) -> dict[str, Any] | None:
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            async with db.execute(
                """
                SELECT id, user_id, category, amount, comment, created_at
                FROM expenses
                WHERE id = ? AND user_id = ?
                """,
                (expense_id, user_id),
            ) as cursor:
                row = await cursor.fetchone()
            if not row:
                return None
            await db.execute(
                "DELETE FROM expenses WHERE id = ? AND user_id = ?",
                (expense_id, user_id),
            )
            await db.commit()
            return dict(row)

    async def delete_last_expense(self, user_id: int) -> dict[str, Any] | None:
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            async with db.execute(
                """
                SELECT id, user_id, category, amount, comment, created_at
                FROM expenses
                WHERE user_id = ? AND COALESCE(direction, 'out') = 'out'
                ORDER BY id DESC
                LIMIT 1
                """,
                (user_id,),
            ) as cursor:
                row = await cursor.fetchone()
            if not row:
                return None
            await db.execute("DELETE FROM expenses WHERE id = ?", (row["id"],))
            await db.commit()
            return dict(row)

    async def get_today_expenses(self, user_id: int) -> list[dict[str, Any]]:
        today_str = date.today().isoformat()
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            async with db.execute(
                """
                SELECT id, user_id, category, amount, comment, recipient, direction, created_at
                FROM expenses
                WHERE user_id = ? AND COALESCE(direction, 'out') = 'out' AND date(created_at) = ?
                ORDER BY created_at DESC, id DESC
                """,
                (user_id, today_str),
            ) as cursor:
                rows = await cursor.fetchall()
                return [dict(r) for r in rows]

    async def get_month_expenses(
        self,
        user_id: int,
        year_month: str | None = None,
        limit: int | None = None,
    ) -> list[dict[str, Any]]:
        month_str = year_month or date.today().strftime("%Y-%m")
        query = """
            SELECT id, user_id, category, amount, comment, recipient, direction, created_at
            FROM expenses
            WHERE user_id = ? AND COALESCE(direction, 'out') = 'out' AND strftime('%Y-%m', created_at) = ?
            ORDER BY created_at DESC, id DESC
        """
        params: list[Any] = [user_id, month_str]
        if limit is not None:
            query += " LIMIT ?"
            params.append(limit)

        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            async with db.execute(query, params) as cursor:
                rows = await cursor.fetchall()
                return [dict(r) for r in rows]

    async def get_transfers_summary(
        self,
        user_id: int,
        year_month: str | None = None,
    ) -> dict[str, Any]:
        """Адамдармен екі жақты аударымдар (кімге жібердім және кім маған жіберді)."""
        month_str = year_month or date.today().strftime("%Y-%m")
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            async with db.execute(
                """
                SELECT id, amount, comment,
                       COALESCE(direction, 'out') AS direction,
                       CASE WHEN recipient != '' THEN recipient
                            WHEN comment != '' THEN comment
                            ELSE 'Алушы' END AS recipient,
                       created_at
                FROM expenses
                WHERE user_id = ?
                  AND (category = 'аударымдар' OR recipient != '')
                  AND strftime('%Y-%m', created_at) = ?
                ORDER BY created_at DESC, id DESC
                """,
                (user_id, month_str),
            ) as cursor:
                history = [dict(r) for r in await cursor.fetchall()]

        grouped: dict[str, dict[str, Any]] = {}
        total_outgoing = 0.0
        total_incoming = 0.0

        for row in history:
            name = str(row["recipient"]).strip() or "Алушы"
            amt = float(row["amount"])
            direction = "in" if row["direction"] == "in" else "out"
            if direction == "in":
                total_incoming += amt
            else:
                total_outgoing += amt

            if name not in grouped:
                grouped[name] = {
                    "recipient": name,
                    "outgoing": 0.0,
                    "incoming": 0.0,
                    "net": 0.0,
                    "total": 0.0,
                    "count": 0,
                    "out_count": 0,
                    "in_count": 0,
                    "last_date": row["created_at"],
                }
            if direction == "in":
                grouped[name]["incoming"] = round(grouped[name]["incoming"] + amt, 2)
                grouped[name]["in_count"] += 1
            else:
                grouped[name]["outgoing"] = round(grouped[name]["outgoing"] + amt, 2)
                grouped[name]["out_count"] += 1

            grouped[name]["count"] += 1
            grouped[name]["total"] = round(grouped[name]["outgoing"] + grouped[name]["incoming"], 2)
            grouped[name]["net"] = round(grouped[name]["incoming"] - grouped[name]["outgoing"], 2)

        by_recipient = sorted(grouped.values(), key=lambda x: -x["total"])
        return {
            "total_transferred": round(total_outgoing, 2),
            "total_outgoing": round(total_outgoing, 2),
            "total_incoming": round(total_incoming, 2),
            "net_balance": round(total_incoming - total_outgoing, 2),
            "by_recipient": by_recipient,
            "history": history[:120],
        }

    async def get_category_totals(
        self,
        user_id: int,
        year_month: str | None = None,
    ) -> dict[str, float]:
        month_str = year_month or date.today().strftime("%Y-%m")
        async with aiosqlite.connect(self.db_path) as db:
            async with db.execute(
                """
                SELECT category, SUM(amount) as total
                FROM expenses
                WHERE user_id = ? AND COALESCE(direction, 'out') = 'out' AND strftime('%Y-%m', created_at) = ?
                GROUP BY category
                ORDER BY total DESC
                """,
                (user_id, month_str),
            ) as cursor:
                rows = await cursor.fetchall()
                return {str(cat): float(total) for cat, total in rows}


db = Database()
