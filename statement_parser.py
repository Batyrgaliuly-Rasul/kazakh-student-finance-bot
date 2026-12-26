"""
Kaspi Gold және Halyk Bank PDF-үзінділерін (выписка) талдау модулі.
Қазақша және орысша үзінділерден тек шығыс операцияларын ('-' белгісі бар) алады,
мерчант атауы бойынша санатты анықтайды және қайталанудан қорғайтын хэш жасайды.
"""

from __future__ import annotations

import hashlib
import io
import re
from collections import Counter
from dataclasses import dataclass
from datetime import datetime

from pypdf import PdfReader

from services import detect_category


@dataclass
class ParsedTransaction:
    date_iso: str  # YYYY-MM-DDT12:00:00
    amount: float
    category: str
    comment: str
    external_hash: str
    recipient: str = ""
    direction: str = "out"


@dataclass
class StatementParseResult:
    bank_name: str
    transactions: list[ParsedTransaction]
    total_pages: int


# Күн форматы: 25.12.26 немесе 25.12.2026
DATE_RE = re.compile(r"(?<!\d)(\d{2})\.(\d{2})\.(\d{2,4})(?!\d)")

# Теріс сома (шығын): "- 1 500,00 ₸", "-1500.00 KZT", "- 900 ₸", "−1 200,00"
NEGATIVE_AMOUNT_RE = re.compile(
    r"[-−–]\s*(\d{1,3}(?:[ \u00a0]\d{3})+|\d+)(?:[.,](\d{1,2}))?\s*(?:₸|тг|KZT|kzt|тенге|теңге)?",
)

# Оң сома (кіріс/толықтыру): "+ 50 000,00 ₸"
POSITIVE_AMOUNT_RE = re.compile(
    r"\+\s*(\d{1,3}(?:[ \u00a0]\d{3})+|\d+)(?:[.,](\d{1,2}))?\s*(?:₸|тг|KZT|kzt)?",
)

# Жол басындағы/ішіндегі қызметтік сөздерді тазалау (таза мерчант атауын қалдыру үшін)
OPERATION_PREFIXES = (
    "покупка",
    "сатып алу",
    "оплата услуг",
    "қызметтерді төлеу",
    "платежи",
    "төлем",
    "перевод",
    "аударым",
    "снятие",
    "қолма-қол алу",
    "разное",
    "басқа",
    "комиссия",
    "purchase",
    "payment",
    "transfer",
)

SKIP_LINE_MARKERS = (
    "итого",
    "всего",
    "барлығы",
    "остаток",
    "қалдық",
    "баланс",
    "доступно",
    "қолжетімді",
    "за период",
    "кезең ішінде",
    "выписка по",
    "үзінді көшірме",
    "возврат",
    "қайтару",
    "бонус",
)

NON_PERSON_INCOME_MARKERS = (
    "банкомат",
    "терминал",
    "депозит",
    "кэшбэк",
    "cashback",
    "бонус",
    "возврат",
    "қайтару",
    "зарплата",
    "жалақы",
    "стипендия",
    "stipend",
    "salary",
    "atm",
    "terminal",
    "deposit",
    "касса",
    "kaspi red",
    "кредит",
    "рассрочка",
)


def _detect_bank(full_text: str) -> str:
    lowered = full_text.lower()
    if "kaspi" in lowered or "каспи" in lowered:
        return "Kaspi Gold"
    if "halyk" in lowered or "халық" in lowered or "народный банк" in lowered:
        return "Halyk Bank"
    if "freedom" in lowered:
        return "Freedom Bank"
    if "jusan" in lowered or "alatau" in lowered:
        return "Jusan / Alatau Bank"
    if "bcc" in lowered or "центркредит" in lowered:
        return "Банк ЦентрКредит"
    return "Банк үзіндісі"


def _parse_date_to_iso(day: str, month: str, year: str) -> str | None:
    try:
        y = int(year)
        if y < 100:
            y += 2000
        dt = datetime(y, int(month), int(day), 12, 0, 0)
        return dt.isoformat(timespec="seconds")
    except ValueError:
        return None


def _clean_description(raw_text: str) -> str:
    # Артық бос орындар мен валюта/операция сөздерін тазалау
    text = re.sub(r"\s+", " ", raw_text).strip(" -–—|:;,.\t")
    # Екінші күн болса (Halyk-та операция күні + өңдеу күні қатар тұрады), алып тастау
    text = DATE_RE.sub("", text).strip(" -–—|:;,.\t")
    # Валюта белгілерін алып тастау
    text = re.sub(r"\b(?:KZT|USD|EUR|RUB|₸|тг)\b", "", text, flags=re.IGNORECASE).strip()

    lowered = text.lower()
    for prefix in OPERATION_PREFIXES:
        if lowered.startswith(prefix + " "):
            text = text[len(prefix) :].strip(" -–—|:;,.")
            lowered = text.lower()
            break

    text = re.sub(r"\s+", " ", text).strip()
    return text[:120] if text else "Банк операциясы"


def _extract_lines_from_pdf(pdf_bytes: bytes) -> tuple[list[str], int, str]:
    reader = PdfReader(io.BytesIO(pdf_bytes))
    pages_text: list[str] = []
    for page in reader.pages:
        try:
            pages_text.append(page.extract_text() or "")
        except Exception:
            continue

    full_text = "\n".join(pages_text)
    raw_lines = [line.strip() for line in full_text.splitlines() if line.strip()]

    # Кейбір PDF-терде бір транзакция 2 жолға бөлініп кетеді:
    # күнмен басталатын жолдарды біріктіреміз (егер келесі жолда күн жоқ болса)
    merged_lines: list[str] = []
    for line in raw_lines:
        if DATE_RE.search(line):
            merged_lines.append(line)
        elif merged_lines:
            # Егер алдыңғы жолда әлі сома болмаса немесе жалғасы болса, қосамыз
            if len(merged_lines[-1]) < 180 and not any(m in line.lower() for m in SKIP_LINE_MARKERS):
                merged_lines[-1] = f"{merged_lines[-1]} {line}"
    return merged_lines, len(reader.pages), full_text


TRANSFER_MARKERS = (
    "перевод",
    "аударым",
    "transfer",
    "p2p",
    "клиенту kaspi",
    "kaspi клиентіне",
    "на карту",
    "картаға",
)

INCOMING_PERSON_MARKERS = (
    "перевод",
    "аударым",
    "transfer",
    "p2p",
    "пополнение",
    "толықтыру",
    "от ",
    "клиента kaspi",
    "kaspi клиентінен",
)

RECIPIENT_NOISE_RE = re.compile(
    r"\b(?:перевод|аударым|transfer|p2p|пополнение|толықтыру|от|клиента\s+kaspi|kaspi\s+клиентінен|клиенту\s+kaspi|kaspi\s+клиентіне|kaspi\s+gold|на\s+карту|картаға|с\s+карты|картадан|по\s+номеру\s+телефона|телефон\s+нөмірі\s+бойынша|в\s+другой\s+банк|басқа\s+банкке)\b",
    re.IGNORECASE,
)


def _extract_recipient_from_transfer(desc_raw: str) -> str:
    text = DATE_RE.sub("", desc_raw)
    text = re.sub(r"\b(?:KZT|USD|EUR|RUB|₸|тг)\b", "", text, flags=re.IGNORECASE)
    text = RECIPIENT_NOISE_RE.sub("", text)
    text = re.sub(r"\s+", " ", text).strip(" -–—|:;,.\t")
    return text[:80] if text else "Алушы"


def parse_bank_statement_pdf(pdf_bytes: bytes) -> StatementParseResult:
    """
    PDF файлынан шығыс транзакцияларын ('-') және адамдардан түскен
    кіріс аударымдарды ('+') оқып шығады.
    """
    lines, total_pages, full_text = _extract_lines_from_pdf(pdf_bytes)
    bank_name = _detect_bank(full_text)

    transactions: list[ParsedTransaction] = []
    occurrence_counter: Counter[str] = Counter()

    for line in lines:
        lowered = line.lower()
        if any(marker in lowered for marker in SKIP_LINE_MARKERS):
            continue

        date_match = DATE_RE.search(line)
        if not date_match:
            continue

        date_iso = _parse_date_to_iso(date_match.group(1), date_match.group(2), date_match.group(3))
        if not date_iso:
            continue

        neg_match = NEGATIVE_AMOUNT_RE.search(line)
        pos_match = POSITIVE_AMOUNT_RE.search(line)

        if neg_match:
            chosen_match = neg_match
            direction = "out"
        elif pos_match:
            if any(marker in lowered for marker in NON_PERSON_INCOME_MARKERS):
                continue
            if not any(marker in lowered for marker in INCOMING_PERSON_MARKERS):
                continue
            chosen_match = pos_match
            direction = "in"
        else:
            continue

        whole = chosen_match.group(1).replace(" ", "").replace("\u00a0", "")
        frac = chosen_match.group(2) or "00"
        try:
            amount = float(f"{whole}.{frac}")
        except ValueError:
            continue

        if amount <= 0 or amount > 50_000_000:
            continue

        # Сипаттаманы бөліп алу (күн мен соманы алып тастаймыз)
        desc_raw = (
            line[: chosen_match.start()] + " " + line[chosen_match.end() :]
        )
        desc_raw = desc_raw.replace(date_match.group(0), " ", 1)

        if direction == "in":
            recipient = _extract_recipient_from_transfer(desc_raw)
            if not recipient or recipient == "Алушы":
                continue
            category = "аударымдар"
            comment = recipient
        else:
            comment = _clean_description(desc_raw)
            is_transfer = any(marker in lowered for marker in TRANSFER_MARKERS)
            recipient = ""
            if is_transfer:
                category = "аударымдар"
                recipient = _extract_recipient_from_transfer(desc_raw)
                comment = recipient
            else:
                category = detect_category(comment)
                if category == "басқа":
                    category = detect_category(line)

        # Қайталанудан қорғау хэші (direction + күн + сома + атау)
        base_sig = f"{direction}|{date_iso[:10]}|{amount:.2f}|{comment.lower()}"
        occurrence_counter[base_sig] += 1
        unique_sig = f"{bank_name}|{base_sig}|{occurrence_counter[base_sig]}"
        ext_hash = hashlib.sha256(unique_sig.encode("utf-8")).hexdigest()[:32]

        transactions.append(
            ParsedTransaction(
                date_iso=date_iso,
                amount=round(amount, 2),
                category=category,
                comment=comment,
                external_hash=ext_hash,
                recipient=recipient,
                direction=direction,
            )
        )

    return StatementParseResult(
        bank_name=bank_name,
        transactions=transactions,
        total_pages=total_pages,
    )
