import asyncio
import logging
import random
import string
import sqlite3
import re
import math
import os
import html
from urllib.parse import quote

from aiogram import Bot, Dispatcher, types, F
from aiogram.exceptions import TelegramBadRequest
from aiogram.filters import Command, CommandObject
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import StatesGroup, State
from aiogram.utils.keyboard import InlineKeyboardBuilder
from aiogram.types import InlineKeyboardButton, FSInputFile, CallbackQuery, InputMediaVideo

logging.basicConfig(level=logging.INFO)

EMOJI = {
    "shield": "5118861066981344121", "check": "5931409969613116639",
    "gift": "5301192569114366400", "user": "5870994129244131212",
    "money": "5807465992363710697", "link": "5769289093221454192",
    "people": "5870772616305839506", "lang": "5105268517691720533",
    "phone": "5870994129244131212", "gram": "5318901904686754959",
    "card": "5936017305585586269", "star": "5874948844935974490",
    "back": "5877536313623711363", "warn": "5258474669769497337",
    "bell": "5920052658743283381", "cross": "5258226313285607065",
    "handshake": "5870772616305839506", "profile": "5870994129244131212",
    "balance": "5807465992363710697", "chart_up": "5807465992363710697",
    "star_plain": "5874948844935974490", "chart_down": "5807465992363710697",
    "briefcase": "5301192569114366400", "pencil": "5258420634785947640",
    "globe": "5769289093221454192", "share": "5769289093221454192",
}

FALLBACK = {
    "shield": "🛡", "check": "✅", "gift": "🎁", "user": "👤", "money": "💸",
    "link": "🔗", "people": "👥", "lang": "🔠", "phone": "📞", "gram": "💎",
    "card": "💳", "star": "⭐", "back": "⬅", "warn": "⚠", "bell": "🔔",
    "cross": "❌", "handshake": "🤝", "profile": "👤", "balance": "💸",
    "chart_up": "📈", "star_plain": "★", "chart_down": "📉", "briefcase": "💼",
    "pencil": "📝", "globe": "🌐", "share": "✈",
}


def em(key: str) -> str:
    eid = EMOJI.get(key, "")
    fb = FALLBACK.get(key, "")
    if not eid or not fb:
        return fb or ""
    if len(fb) > 2:
        return fb
    return f'<tg-emoji emoji-id="{eid}">{fb}</tg-emoji>'


DEAL_EMOJI = {
    "confirm": "5278411813468269386",
    "otc": "5276037216244624892",
    "amount": "5807465992363710697",
    "seller": "5278411813468269386",
    "buyer": "5278411813468269386",
    "status": "5931409969613116639",
    "action": "5206222720416643915",
    "warning": "5206222720416643915",
}

DEAL_FALLBACK = {
    "confirm": "✅", "otc": "📦", "amount": "💎", "seller": "👤",
    "buyer": "👤", "status": "🛡", "action": "🔔", "warning": "⚠",
}


def dem(key: str) -> str:
    eid = DEAL_EMOJI.get(key, "")
    fb = DEAL_FALLBACK.get(key, "")
    if not eid or not fb:
        return fb or ""
    if len(fb) > 2:
        return fb
    return f'<tg-emoji emoji-id="{eid}">{fb}</tg-emoji>'


BTN_ICONS = {
    "create_deal": "5301192569114366400",
    "profile": "5870994129244131212",
    "withdraw": "5769403330761593044",
    "details": "5134438483867206614",
    "referrals": "5870772616305839506",
    "lang": "5105268517691720533",
    "support": "5897938112654348733",
    "gram": "5318901904686754959",
    "card": "5927169041595634481",
    "star": "5874948844935974490",
    "back": "5877536313623711363",
    "confirm": "5920052658743283381",
    "cancel": "5877536313623711363",
    "share": "5832251986635920010",
}

BOT_TOKEN = "9236345331:AAGuDHVNWMmo0VadCfEj4eXcvfWFJWc0E44"
if not BOT_TOKEN:
    raise RuntimeError("Установите переменную окружения BOT_TOKEN.")
MAIN_VIDEO = "main.mp4"
DEAL_VIDEO = "main.mp4"
REKV_VIDEO = "main.mp4"

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()
DB_PATH = "database.db"

TON_WALLET_REGEX = re.compile(r'^(?:EQ|UQ)[A-Za-z0-9_-]{46}$')

CURRENCY_SYMBOLS = {"GRAM": "GRAM", "RUB": "RUB", "CNY": "CNY", "BYN": "BYN", "KZT": "KZT",
                    "UAH": "UAH", "AED": "AED", "STR": "⭐"}


def get_support_link() -> str:
    username = db_get_setting("admin_receiver", "BankRubUp").strip().lstrip("@")
    if not re.fullmatch(r"[A-Za-z0-9_]{5,32}", username):
        username = "BankRubUp"
    return f"https://t.me/{username}"


def init_db():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute('''CREATE TABLE IF NOT EXISTS users (user_id INTEGER PRIMARY KEY, username TEXT, first_name TEXT)''')
    cursor.execute('''CREATE TABLE IF NOT EXISTS details (user_id INTEGER, type TEXT, value TEXT, PRIMARY KEY (user_id, type))''')
    cursor.execute('''CREATE TABLE IF NOT EXISTS deals (
        deal_id TEXT PRIMARY KEY, creator_id INTEGER, creator_username TEXT, amount REAL, currency TEXT,
        description TEXT, buyer_id INTEGER, status TEXT DEFAULT 'pending_payment', role TEXT DEFAULT 'seller',
        item_link TEXT DEFAULT '', seller_username TEXT DEFAULT '', buyer_username TEXT DEFAULT '')''')
    cursor.execute('''CREATE TABLE IF NOT EXISTS stats (user_id INTEGER PRIMARY KEY, deals_count INTEGER DEFAULT 0, rating REAL DEFAULT 0.0, rating_count INTEGER DEFAULT 0)''')
    cursor.execute('''CREATE TABLE IF NOT EXISTS langs (user_id INTEGER PRIMARY KEY, lang TEXT)''')
    cursor.execute('''CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT)''')
    cursor.execute('''CREATE TABLE IF NOT EXISTS balances (user_id INTEGER, currency TEXT, amount REAL DEFAULT 0, PRIMARY KEY (user_id, currency))''')

    cursor.execute("PRAGMA table_info(deals)")
    cols = [c[1] for c in cursor.fetchall()]
    if "role" not in cols:
        cursor.execute("ALTER TABLE deals ADD COLUMN role TEXT DEFAULT 'seller'")
    if "item_link" not in cols:
        cursor.execute("ALTER TABLE deals ADD COLUMN item_link TEXT DEFAULT ''")
    if "seller_username" not in cols:
        cursor.execute("ALTER TABLE deals ADD COLUMN seller_username TEXT DEFAULT ''")
    if "buyer_username" not in cols:
        cursor.execute("ALTER TABLE deals ADD COLUMN buyer_username TEXT DEFAULT ''")
    conn.commit()
    conn.close()


init_db()


def fix_broken_deals():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("SELECT deal_id, creator_id, buyer_id FROM deals")
    for deal_id, creator_id, buyer_id in cursor.fetchall():
        if buyer_id and buyer_id == creator_id:
            cursor.execute("DELETE FROM deals WHERE deal_id = ?", (deal_id,))
            logging.warning(f"Удалена битая сделка {deal_id}: creator_id == buyer_id")
    conn.commit()
    conn.close()


fix_broken_deals()


def db_get_setting(key, default=""):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("SELECT value FROM settings WHERE key = ?", (key,))
    row = cursor.fetchone()
    conn.close()
    return row[0] if row else default


def db_set_setting(key, value):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)", (key, value))
    conn.commit()
    conn.close()


def db_save_user(user_id, username, first_name):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("INSERT OR REPLACE INTO users (user_id, username, first_name) VALUES (?, ?, ?)",
                   (user_id, username, first_name))
    conn.commit()
    conn.close()


def db_get_detail(user_id, detail_type):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("SELECT value FROM details WHERE user_id = ? AND type = ?", (user_id, detail_type))
    row = cursor.fetchone()
    conn.close()
    return row[0] if row else None


def db_save_detail(user_id, detail_type, value):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("INSERT OR REPLACE INTO details (user_id, type, value) VALUES (?, ?, ?)",
                   (user_id, detail_type, value))
    conn.commit()
    conn.close()


def db_save_deal(deal_id, creator_id, creator_username, amount, currency, description, role='seller',
                 item_link='', seller_username='', buyer_username=''):
    if not math.isfinite(float(amount)) or float(amount) <= 0:
        raise ValueError("Сумма сделки должна быть положительной и конечной.")
    if currency not in CURRENCY_SYMBOLS or role not in ("seller", "buyer"):
        raise ValueError("Некорректная валюта или роль сделки.")
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute(
        """INSERT INTO deals 
        (deal_id, creator_id, creator_username, amount, currency, description, role, item_link, seller_username, buyer_username) 
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (deal_id, creator_id, creator_username, amount, currency, description, role, item_link, seller_username,
         buyer_username))
    conn.commit()
    conn.close()


def db_get_deal(deal_id):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM deals WHERE deal_id = ?", (deal_id,))
    row = cursor.fetchone()
    conn.close()
    return row


def db_get_deal_full(deal_id):
    deal = db_get_deal(deal_id)
    if not deal:
        return None
    return {
        "deal_id": deal[0],
        "creator_id": deal[1],
        "creator_username": deal[2],
        "amount": deal[3],
        "currency": deal[4],
        "description": deal[5],
        "buyer_id": deal[6],
        "status": deal[7],
        "role": deal[8] if len(deal) > 8 and deal[8] else "seller",
        "item_link": deal[9] if len(deal) > 9 and deal[9] else "",
        "seller_username": deal[10] if len(deal) > 10 and deal[10] else "",
        "buyer_username": deal[11] if len(deal) > 11 and deal[11] else "",
    }


def resolve_parties(d):
    if d["role"] == "seller":
        seller_id = d["creator_id"]
        buyer_id = d["buyer_id"]
        seller_username = d["seller_username"] or d["creator_username"]
        buyer_username = d["buyer_username"]
    else:
        seller_id = d["buyer_id"]
        buyer_id = d["creator_id"]
        seller_username = d["seller_username"]
        buyer_username = d["buyer_username"] or d["creator_username"]
    return seller_id, buyer_id, seller_username, buyer_username


def is_party(d, user_id):
    seller_id, buyer_id, _, _ = resolve_parties(d)
    return user_id in (seller_id, buyer_id)


def db_update_deal_partner(deal_id, partner_id, partner_username=""):
    conn = sqlite3.connect(DB_PATH, timeout=15)
    try:
        conn.execute("BEGIN IMMEDIATE")
        row = conn.execute(
            "SELECT creator_id, buyer_id, role FROM deals WHERE deal_id = ?", (deal_id,)
        ).fetchone()
        if not row:
            conn.rollback()
            return False
        creator_id, buyer_id, role = row
        if partner_id == creator_id:
            conn.rollback()
            return False
        if buyer_id:
            conn.rollback()
            return buyer_id == partner_id

        if role == "seller":
            cursor = conn.execute(
                """UPDATE deals SET buyer_id = ?, buyer_username = ?
                   WHERE deal_id = ? AND buyer_id IS NULL""",
                (partner_id, partner_username, deal_id),
            )
        else:
            cursor = conn.execute(
                """UPDATE deals SET buyer_id = ?, seller_username = ?
                   WHERE deal_id = ? AND buyer_id IS NULL""",
                (partner_id, partner_username, deal_id),
            )
        conn.commit()
        return cursor.rowcount == 1
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def db_update_deal_status(deal_id, status):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("UPDATE deals SET status = ? WHERE deal_id = ?", (status, deal_id))
    conn.commit()
    conn.close()


def db_transition_deal_status(deal_id, expected_statuses, new_status):
    if not expected_statuses:
        return False
    placeholders = ",".join("?" for _ in expected_statuses)
    conn = sqlite3.connect(DB_PATH, timeout=15)
    try:
        cursor = conn.execute(
            f"UPDATE deals SET status = ? WHERE deal_id = ? AND status IN ({placeholders})",
            (new_status, deal_id, *expected_statuses),
        )
        conn.commit()
        return cursor.rowcount == 1
    finally:
        conn.close()


def db_complete_deal(deal_id, expected_buyer_id):
    conn = sqlite3.connect(DB_PATH, timeout=15)
    try:
        conn.execute("BEGIN IMMEDIATE")
        row = conn.execute("SELECT * FROM deals WHERE deal_id = ?", (deal_id,)).fetchone()
        if not row:
            conn.rollback()
            return None
        deal = {
            "deal_id": row[0], "creator_id": row[1], "creator_username": row[2],
            "amount": row[3], "currency": row[4], "description": row[5],
            "buyer_id": row[6], "status": row[7],
            "role": row[8] if len(row) > 8 and row[8] else "seller",
            "item_link": row[9] if len(row) > 9 and row[9] else "",
            "seller_username": row[10] if len(row) > 10 and row[10] else "",
            "buyer_username": row[11] if len(row) > 11 and row[11] else "",
        }
        seller_id, buyer_id, _, _ = resolve_parties(deal)
        if deal["status"] != "item_sent" or buyer_id != expected_buyer_id:
            conn.rollback()
            return None
        if not seller_id or not buyer_id or seller_id == buyer_id:
            conn.rollback()
            return None
        conn.execute(
            """INSERT INTO balances (user_id, currency, amount) VALUES (?, ?, ?)
               ON CONFLICT(user_id, currency) DO UPDATE SET amount = balances.amount + excluded.amount""",
            (seller_id, deal["currency"], deal["amount"]),
        )
        for user_id in (seller_id, buyer_id):
            conn.execute(
                """INSERT INTO stats (user_id, deals_count, rating, rating_count)
                   VALUES (?, 1, 0.0, 0)
                   ON CONFLICT(user_id) DO UPDATE SET deals_count = stats.deals_count + 1""",
                (user_id,),
            )
        deleted = conn.execute(
            "DELETE FROM deals WHERE deal_id = ? AND status = 'item_sent'", (deal_id,)
        )
        if deleted.rowcount != 1:
            conn.rollback()
            return None
        conn.commit()
        return deal
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def db_update_deal_buyer(deal_id, buyer_id, buyer_username=''):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("UPDATE deals SET buyer_id = ?, buyer_username = ? WHERE deal_id = ?",
                   (buyer_id, buyer_username, deal_id))
    conn.commit()
    conn.close()


def db_delete_deal(deal_id):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("DELETE FROM deals WHERE deal_id = ?", (deal_id,))
    conn.commit()
    conn.close()


def db_get_stats(user_id):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("SELECT deals_count, rating, rating_count FROM stats WHERE user_id = ?", (user_id,))
    row = cursor.fetchone()
    conn.close()
    if row:
        return {'deals': row[0], 'rating': row[1], 'rating_count': row[2]}
    return {'deals': 0, 'rating': 0.0, 'rating_count': 0}


def db_update_stats(user_id, deals_delta=0, rating=None):
    if rating is not None and (not math.isfinite(float(rating)) or not 0 <= float(rating) <= 5):
        raise ValueError("Рейтинг должен быть в диапазоне от 0 до 5.")
    conn = sqlite3.connect(DB_PATH, timeout=15)
    try:
        conn.execute("BEGIN IMMEDIATE")
        row = conn.execute(
            "SELECT deals_count, rating, rating_count FROM stats WHERE user_id = ?", (user_id,)
        ).fetchone()
        if row:
            deals = max(0, row[0] + deals_delta)
            old_rating, old_count = row[1], row[2]
            if rating is not None:
                new_count = old_count + 1
                new_rating = (old_rating * old_count + rating) / new_count if new_count else rating
            else:
                new_count, new_rating = old_count, old_rating
            conn.execute(
                "UPDATE stats SET deals_count = ?, rating = ?, rating_count = ? WHERE user_id = ?",
                (deals, new_rating, new_count, user_id),
            )
        else:
            new_rating = rating if rating is not None else 0.0
            new_count = 1 if rating is not None else 0
            conn.execute(
                "INSERT INTO stats (user_id, deals_count, rating, rating_count) VALUES (?, ?, ?, ?)",
                (user_id, max(0, deals_delta), new_rating, new_count),
            )
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def db_save_lang(user_id, lang):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("INSERT OR REPLACE INTO langs (user_id, lang) VALUES (?, ?)", (user_id, lang))
    conn.commit()
    conn.close()


def db_get_lang(user_id):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("SELECT lang FROM langs WHERE user_id = ?", (user_id,))
    row = cursor.fetchone()
    conn.close()
    return row[0] if row else None


def db_add_balance(user_id, currency, amount):
    if not math.isfinite(float(amount)) or float(amount) <= 0:
        raise ValueError("Сумма начисления должна быть положительной и конечной.")
    conn = sqlite3.connect(DB_PATH, timeout=15)
    try:
        conn.execute(
            """INSERT INTO balances (user_id, currency, amount) VALUES (?, ?, ?)
               ON CONFLICT(user_id, currency) DO UPDATE SET amount = balances.amount + excluded.amount""",
            (user_id, currency, amount),
        )
        conn.commit()
    finally:
        conn.close()


def db_get_balance(user_id):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("SELECT currency, amount FROM balances WHERE user_id = ?", (user_id,))
    rows = cursor.fetchall()
    conn.close()
    return {row[0]: row[1] for row in rows}


def format_balance(balance_dict):
    if not balance_dict:
        return "0"
    parts = []
    for cur, amt in balance_dict.items():
        if amt == 0:
            continue
        sym = CURRENCY_SYMBOLS.get(cur, cur)
        if cur == "GRAM":
            parts.append(f"{amt} GRAM")
        else:
            parts.append(f"{amt} {sym}")
    return ", ".join(parts) if parts else "0"


def generate_deal_code(length=8):
    return ''.join(random.choices(string.ascii_uppercase + string.digits, k=length))


def format_deal_card(deal_id, deal, viewer_role="buyer", paid=False):
    creator_id = deal[1]
    creator_username = deal[2]
    amount = deal[3]
    currency = deal[4]
    description = deal[5]
    buyer_id = deal[6]
    status = deal[7]
    role = deal[8] if len(deal) > 8 and deal[8] else 'seller'
    item_link = deal[9] if len(deal) > 9 and deal[9] else ''
    seller_username = deal[10] if len(deal) > 10 and deal[10] else ''
    buyer_username = deal[11] if len(deal) > 11 and deal[11] else ''

    parties = {
        "creator_id": creator_id,
        "buyer_id": buyer_id,
        "role": role,
        "creator_username": creator_username,
        "seller_username": seller_username,
        "buyer_username": buyer_username,
    }
    seller_id, real_buyer_id, seller_username, buyer_username = resolve_parties(parties)

    if seller_id and real_buyer_id and seller_id == real_buyer_id:
        return (
            f"{dem('warning')} <b>Ошибка сделки #{deal_id}</b>\n\n"
            f"Продавец и покупатель совпадают. Сделка повреждена."
        )

    seller_username = html.escape(str(seller_username or "—"))
    buyer_username = html.escape(str(buyer_username or "—"))
    description = html.escape(str(description or ""))
    item_link = html.escape(str(item_link or ""))

    cur_sym = CURRENCY_SYMBOLS.get(currency, currency)
    role_label = "покупатель" if viewer_role == "buyer" else "продавец"
    status_text = "Оплата подтверждена; ожидается актив" if paid else "Ожидается оплата"

    item_block = "NFT-Подарок / Подарок"
    if item_link:
        item_block += f"\n{item_link}"
    else:
        item_block += f"\n{description}"

    if paid:
        text = (
            f"{dem('confirm')} <b>Оплата сделки #{deal_id} подтверждена</b>\n\n"
            f"Сумма: {amount:g} {cur_sym}. Дождитесь актива и проверьте его перед подтверждением.\n\n"
            f"{dem('otc')} <b>OTC-сделка #{deal_id}</b>\n\n"
            f"<b>Предмет сделки:</b> {item_block}\n"
            f"{dem('amount')} <b>Сумма:</b> {amount:g} {cur_sym}\n\n"
            f"{dem('seller')} <b>Продавец:</b> @{seller_username}\n"
            f"{dem('buyer')} <b>Покупатель:</b> @{buyer_username}\n"
            f"<b>Ваша роль:</b> {role_label}\n\n"
            f"{dem('status')} <b>Статус:</b> {status_text}\n\n"
            f"{dem('action')} <b>Что делать сейчас:</b>\n"
            f"Оплата {cur_sym} подтверждена. Дождитесь и проверьте актив перед подтверждением. "
            f"Бот не хранит этот платёж."
        )
    else:
        text = (
            f"{dem('otc')} <b>OTC-сделка #{deal_id}</b>\n\n"
            f"<b>Предмет сделки:</b> {item_block}\n"
            f"{dem('amount')} <b>Сумма:</b> {amount:g} {cur_sym}\n\n"
            f"{dem('seller')} <b>Продавец:</b> @{seller_username}\n"
            f"{dem('buyer')} <b>Покупатель:</b> @{buyer_username}\n"
            f"<b>Ваша роль:</b> {role_label}\n\n"
            f"{dem('status')} <b>Статус:</b> {status_text}\n\n"
            f"{dem('warning')} <b>Что делать сейчас:</b>\n"
            f"Ожидается оплата. После подтверждения оплаты продавцу будет предложено передать NFT."
        )
    return text


LANG_TEXTS = {
    "ru": {
        "choose_lang": "Выберите язык:",
        "lang_set": "Язык успешно изменен на Русский!",
        "main_menu_title": f"{em('shield')} <b>Bot · Официальная OTC-платформа</b>\n\n"
                           f"{em('check')} Мы предоставляем полностью автоматизированный сервис гаранта для безопасного обмена цифровыми активами.\n\n"
                           f"{em('check')} Почему выбирают нас?\n\n"
                           "<blockquote>• Средства блокируются в блокчейне — прозрачно и безопасно\n"
                           "• Автоматическая проверка оплаты и передачи товара\n"
                           "• Система рейтинга покупателей и продавцов\n"
                           "• Поддержка 24/7</blockquote>\n\n"
                           f"{em('phone')} Поддержка: @{{support_username}}",
        "btn_create_deal": "Создать сделку",
        "btn_profile": "Профиль",
        "btn_withdraw": "Вывод",
        "btn_details": "Реквизиты",
        "btn_referrals": "Рефералы",
        "btn_lang": "Язык",
        "btn_support": "Поддержка",
        "btn_back": "Назад",
        "btn_share": "Поделиться ссылкой",
        "btn_cancel": "Отмена",
        "btn_confirm": "Подтвердить получение",
        "btn_not_received": "Не получил товар",
        "btn_send_nft": "Передать NFT",
        "btn_i_sent": "Я передал NFT",
        "choose_role": f"{em('handshake')} Выберите вашу роль в сделке:",
        "btn_role_seller": "🎁 Я Продавец",
        "btn_role_buyer": "💸 Я Покупатель",
        "profile_title": f"{em('profile')} Профиль:",
        "profile_balance": f"{em('balance')} Баланс:",
        "profile_deals": f"{em('chart_up')} Успешные сделки:",
        "profile_level": f"{em('star_plain')} Уровень: Новичок",
        "profile_rating": f"{em('chart_down')} Рейтинг:",
        "currency_choose": f"{em('money')} Выберите валюту сделки:",
        "card_currency_choose": f"{em('card')} Выберите валюту карты:",
        "enter_amount": "Введите сумму сделки",
        "enter_desc": "Что вы предлагаете за",
        "deal_created": f"{em('check')} Сделка создана!",
        "deal_code": "Номер сделки:",
        "deal_sum": "Сумма:",
        "deal_desc": "Описание:",
        "deal_link": "Ссылка для партнёра:",
        "deal_send_link": "<i>Отправьте эту ссылку партнёру для совершения сделки!</i>",
        "deal_finished_buyer": f"{em('check')} Вы подтвердили получение товара!",
        "deal_finished_seller": f"{em('check')} Покупатель подтвердил получение товара!",
        "deal_success": "успешно завершена.",
        "balance_added": f"{em('balance')} На ваш баланс зачислено:",
        "referral_title": f"{em('people')} Реферальная программа:",
        "referral_desc": "<i>Приглашайте друзей и получайте вознаграждение!</i>",
        "referral_link": f"{em('link')} Ваша ссылка:",
        "choose_wallet": f"{em('briefcase')} Выберите кошелёк для добавления:",
        "enter_gram": f"{em('pencil')} Укажите адрес кошелька GRAM:",
        "enter_card": f"{em('card')} Укажите реквизиты карты:\n\n<code>Банк - Номер карты</code>",
        "enter_star": f"{em('star')} Введите @username для получения звезд:",
        "gram_added": f"{em('check')} Кошелёк GRAM успешно добавлен!",
        "card_added": f"{em('check')} Реквизиты карты сохранены:",
        "star_added": f"{em('check')} Получатель звезд сохранен:",
        "invalid_ton": f"{em('cross')} Неверный формат кошелька TON.",
        "btn_add_gram": "Добавить GRAM",
        "btn_add_card": "Добавить карту",
        "btn_add_star": "Добавить звёзды",
        "btn_card": "Карта",
        "btn_stars": "Звёзды",
        "no_details_card": "У вас ещё не добавлен реквизит Карта!\n\nДобавьте его здесь: Главное меню → Реквизиты → Добавить карту",
        "no_details_gram": "У вас ещё не добавлен реквизит GRAM!\n\nДобавьте его здесь: Главное меню → Реквизиты → Добавить GRAM",
        "no_details_star": "У вас ещё не добавлен реквизит Звёзды!\n\nДобавьте его здесь: Главное меню → Реквизиты → Добавить звёзды",
        "enter_number": f"{em('cross')} Введите число!",
        "deal_cancelled": "Сделка отменена",
        "withdraw_no_deals": "Совершите хотя бы одну сделку!",
        "withdraw_one_deal": "Вывод доступен от двух сделок!",
        "withdraw_unavailable": "Вывод временно недоступен.",
        "buyer_joined": f"{em('user')} @{{buyer_username}} ({{buyer_id}}) присоединился к сделке #{{deal_id}}!\nУспешных сделок: {{deals}}\n\n{em('warn')} Не передавайте товар на @{{support_username}}, пока бот не уведомит об оплате!",
        "seller_joined": f"{em('user')} @{{seller_username}} ({{seller_id}}) присоединился к сделке #{{deal_id}}!\nУспешных сделок: {{deals}}\n\n{em('warn')} Проверьте реквизиты и оплатите сделку!",
        "deal_info": f"{em('handshake')} Сделка #{{deal_id}}:\n\n{{deal_sum}} {{amount}} {{cur_sym}}\n{{deal_desc}} {{description}}\n\n<b>Реквизиты для оплаты:</b>\n<code>{{seller_details}}</code>\n\n<i>После успешной оплаты статус сделки изменится!</i>",
        "buyer_paid": f"{em('money')} Покупатель оплатил сделку #{{deal_id}}!\n\nСумма: {{amount}} {{cur_sym}}\nОписание: {{description}}\n\n{em('warn')} Пожалуйста, передайте подарок приемке по кнопке ниже.\n\nПосле передачи обязательно нажмите «Я передал NFT».",
        "seller_sent": f"{em('bell')} Продавец передал NFT\n\nСделка: #{{deal_id}}\nПродавец: @{{creator_username}}\nСумма: {{amount}} {{cur_sym}}\nОписание: {{description}}\n\nПодтвердите получение товара:",
        "not_received_alert": "Уведомление отправлено поддержке.",
        "deal_not_found": "Сделка не найдена или уже завершена",
        "buyer_not_joined": "Партнёр еще не присоединился к сделке.",
        "request_sent": "Запрос на подтверждение отправлен покупателю!",
        "cannot_join_own": f"{em('cross')} Вы не можете войти в собственную сделку.",
        "join_ref": f"{em('check')} Вы присоединились по реферальной ссылке!",
        "choose_currency_card": f"{em('card')} Выберите валюту карты:",
        "ask_amount": f"{em('pencil')} Что вы предлагаете за",
        "offer_currency": {"GRAM": "GRAM", "RUB": "₽", "CNY": "¥", "BYN": "Br", "KZT": "₸", "UAH": "₴", "AED": "د.إ",
                           "STR": "⭐"},
    },
    "en": {
        "choose_lang": "Select language:",
        "lang_set": "Language successfully changed to English!",
        "main_menu_title": f"{em('shield')} <b>Bot · Official OTC Platform</b>\n\n"
                           f"{em('check')} We provide a fully automated escrow service for secure digital asset exchange.\n\n"
                           f"{em('check')} Why choose us?\n\n"
                           "<blockquote>• Funds are locked in the blockchain — transparent and secure\n"
                           "• Automatic payment and delivery verification\n"
                           "• Buyer and seller rating system\n"
                           "• 24/7 Support</blockquote>\n\n"
                           f"{em('phone')} Support: @{{support_username}}",
        "btn_create_deal": "Create Deal",
        "btn_profile": "Profile",
        "btn_withdraw": "Withdraw",
        "btn_details": "Details",
        "btn_referrals": "Referrals",
        "btn_lang": "Language",
        "btn_support": "Support",
        "btn_back": "Back",
        "btn_share": "Share link",
        "btn_cancel": "Cancel",
        "btn_confirm": "Confirm receipt",
        "btn_not_received": "Not received",
        "btn_send_nft": "Send NFT",
        "btn_i_sent": "I sent NFT",
        "choose_role": f"{em('handshake')} Choose your role in the deal:",
        "btn_role_seller": "🎁 I'm Seller",
        "btn_role_buyer": "💸 I'm Buyer",
        "profile_title": f"{em('profile')} Profile:",
        "profile_balance": f"{em('balance')} Balance:",
        "profile_deals": f"{em('chart_up')} Successful deals:",
        "profile_level": f"{em('star_plain')} Level: Beginner",
        "profile_rating": f"{em('chart_down')} Rating:",
        "currency_choose": f"{em('money')} Choose deal currency:",
        "card_currency_choose": f"{em('card')} Choose card currency:",
        "enter_amount": "Enter deal amount",
        "enter_desc": "What do you offer for",
        "deal_created": f"{em('check')} Deal created!",
        "deal_code": "Deal number:",
        "deal_sum": "Amount:",
        "deal_desc": "Description:",
        "deal_link": "Link for partner:",
        "deal_send_link": "<i>Send this link to the partner to proceed!</i>",
        "deal_finished_buyer": f"{em('check')} You confirmed receipt of the item!",
        "deal_finished_seller": f"{em('check')} Buyer confirmed receipt of the item!",
        "deal_success": "successfully completed.",
        "balance_added": f"{em('balance')} Added to your balance:",
        "referral_title": f"{em('people')} Referral program:",
        "referral_desc": "<i>Invite friends and get rewarded!</i>",
        "referral_link": f"{em('link')} Your link:",
        "choose_wallet": f"{em('briefcase')} Choose a wallet to add:",
        "enter_gram": f"{em('pencil')} Enter GRAM wallet address:",
        "enter_card": f"{em('card')} Enter card details:\n\n<code>Bank - Card number</code>",
        "enter_star": f"{em('star')} Enter @username to receive stars:",
        "gram_added": f"{em('check')} GRAM wallet successfully added!",
        "card_added": f"{em('check')} Card details saved:",
        "star_added": f"{em('check')} Star recipient saved:",
        "invalid_ton": f"{em('cross')} Invalid TON wallet format.",
        "btn_add_gram": "Add GRAM",
        "btn_add_card": "Add card",
        "btn_add_star": "Add stars",
        "btn_card": "Card",
        "btn_stars": "Stars",
        "no_details_card": "You haven't added card details yet!\n\nAdd them here: Main menu → Details → Add card",
        "no_details_gram": "You haven't added GRAM details yet!\n\nAdd them here: Main menu → Details → Add GRAM",
        "no_details_star": "You haven't added Stars details yet!\n\nAdd them here: Main menu → Details → Add stars",
        "enter_number": f"{em('cross')} Enter a number!",
        "deal_cancelled": "Deal cancelled",
        "withdraw_no_deals": "Make at least one deal!",
        "withdraw_one_deal": "Withdrawal available from two deals!",
        "withdraw_unavailable": "Withdrawal temporarily unavailable.",
        "buyer_joined": f"{em('user')} @{{buyer_username}} ({{buyer_id}}) joined the deal #{{deal_id}}!\nSuccessful deals: {{deals}}\n\n{em('warn')} Do not transfer goods to @{{support_username}} until the bot notifies of payment!",
        "seller_joined": f"{em('user')} @{{seller_username}} ({{seller_id}}) joined the deal #{{deal_id}}!\nSuccessful deals: {{deals}}\n\n{em('warn')} Check the details and pay for the deal!",
        "deal_info": f"{em('handshake')} Deal #{{deal_id}}:\n\n{{deal_sum}} {{amount}} {{cur_sym}}\n{{deal_desc}} {{description}}\n\n<b>Payment details:</b>\n<code>{{seller_details}}</code>\n\n<i>After successful payment, the deal status will change!</i>",
        "buyer_paid": f"{em('money')} Buyer paid for deal #{{deal_id}}!\n\nAmount: {{amount}} {{cur_sym}}\nDescription: {{description}}\n\n{em('warn')} Please transfer the gift to the receiver using the button below.\n\nAfter transfer, be sure to press «I sent NFT».",
        "seller_sent": f"{em('bell')} Seller sent the NFT\n\nDeal: #{{deal_id}}\nSeller: @{{creator_username}}\nAmount: {{amount}} {{cur_sym}}\nDescription: {{description}}\n\nConfirm receipt of the item:",
        "not_received_alert": "Notification sent to support.",
        "deal_not_found": "Deal not found or already completed",
        "buyer_not_joined": "Partner hasn't joined the deal yet.",
        "request_sent": "Confirmation request sent to the buyer!",
        "cannot_join_own": f"{em('cross')} You cannot join your own deal.",
        "join_ref": f"{em('check')} You joined via a referral link!",
        "choose_currency_card": f"{em('card')} Choose card currency:",
        "ask_amount": f"{em('pencil')} What do you offer for",
        "offer_currency": {"GRAM": "GRAM", "RUB": "₽", "CNY": "¥", "BYN": "Br", "KZT": "₸", "UAH": "₴", "AED": "د.إ",
                           "STR": "⭐"},
    },
    "cn": {
        "choose_lang": "选择语言:",
        "lang_set": "语言已成功更改为中文！",
        "main_menu_title": f"{em('shield')} <b>Bot · 官方OTC平台</b>\n\n"
                           f"{em('check')} 我们提供全自动担保服务，安全交换数字资产。\n\n"
                           f"{em('check')} 为什么选择我们？\n\n"
                           "<blockquote>• 资金在区块链中锁定——透明安全\n"
                           "• 自动验证付款和交付\n"
                           "• 买卖双方评分系统\n"
                           "• 24/7 支持</blockquote>\n\n"
                           f"{em('phone')} 支持: @{{support_username}}",
        "btn_create_deal": "创建交易",
        "btn_profile": "个人资料",
        "btn_withdraw": "提现",
        "btn_details": "详细信息",
        "btn_referrals": "推荐",
        "btn_lang": "语言",
        "btn_support": "支持",
        "btn_back": "返回",
        "btn_share": "分享链接",
        "btn_cancel": "取消",
        "btn_confirm": "确认收货",
        "btn_not_received": "未收到",
        "btn_send_nft": "发送NFT",
        "btn_i_sent": "我已发送NFT",
        "choose_role": f"{em('handshake')} 选择您的交易角色:",
        "btn_role_seller": "🎁 我是卖家",
        "btn_role_buyer": "💸 我是买家",
        "profile_title": f"{em('profile')} 个人资料:",
        "profile_balance": f"{em('balance')} 余额:",
        "profile_deals": f"{em('chart_up')} 成功交易:",
        "profile_level": f"{em('star_plain')} 等级: 新手",
        "profile_rating": f"{em('chart_down')} 评分:",
        "currency_choose": f"{em('money')} 选择交易货币:",
        "card_currency_choose": f"{em('card')} 选择卡货币:",
        "enter_amount": "输入交易金额",
        "enter_desc": "你提供什么换",
        "deal_created": f"{em('check')} 交易已创建！",
        "deal_code": "交易编号:",
        "deal_sum": "金额:",
        "deal_desc": "描述:",
        "deal_link": "合作伙伴链接:",
        "deal_send_link": "<i>将此链接发送给合作伙伴以继续交易！</i>",
        "deal_finished_buyer": f"{em('check')} 您已确认收到物品！",
        "deal_finished_seller": f"{em('check')} 买家已确认收到物品！",
        "deal_success": "成功完成。",
        "balance_added": f"{em('balance')} 已添加到您的余额:",
        "referral_title": f"{em('people')} 推荐计划:",
        "referral_desc": "<i>邀请朋友并获得奖励！</i>",
        "referral_link": f"{em('link')} 您的链接:",
        "choose_wallet": f"{em('briefcase')} 选择要添加的钱包:",
        "enter_gram": f"{em('pencil')} 输入 GRAM 钱包地址:",
        "enter_card": f"{em('card')} 输入卡详细信息:\n\n<code>银行 - 卡号</code>",
        "enter_star": f"{em('star')} 输入 @username 以接收星星:",
        "gram_added": f"{em('check')} GRAM 钱包已成功添加！",
        "card_added": f"{em('check')} 卡详细信息已保存:",
        "star_added": f"{em('check')} 星星接收者已保存:",
        "invalid_ton": f"{em('cross')} TON 钱包格式无效。",
        "btn_add_gram": "添加 GRAM",
        "btn_add_card": "添加卡",
        "btn_add_star": "添加星星",
        "btn_card": "卡",
        "btn_stars": "星星",
        "no_details_card": "您还没有添加卡详细信息！\n\n在此添加：主菜单 → 详细信息 → 添加卡",
        "no_details_gram": "您还没有添加 GRAM 详细信息！\n\n在此添加：主菜单 → 详细信息 → 添加 GRAM",
        "no_details_star": "您还没有添加星星详细信息！\n\n在此添加：主菜单 → 详细信息 → 添加星星",
        "enter_number": f"{em('cross')} 输入数字！",
        "deal_cancelled": "交易已取消",
        "withdraw_no_deals": "至少完成一笔交易！",
        "withdraw_one_deal": "两笔交易后可提现！",
        "withdraw_unavailable": "提现暂时不可用。",
        "buyer_joined": f"{em('user')} @{{buyer_username}} ({{buyer_id}}) 加入了交易 #{{deal_id}}！\n成功交易: {{deals}}\n\n{em('warn')} 在机器人通知付款之前，请勿将商品转移给 @{{support_username}}！",
        "seller_joined": f"{em('user')} @{{seller_username}} ({{seller_id}}) 加入了交易 #{{deal_id}}！\n成功交易: {{deals}}\n\n{em('warn')} 请检查详情并支付交易！",
        "deal_info": f"{em('handshake')} 交易 #{{deal_id}}:\n\n{{deal_sum}} {{amount}} {{cur_sym}}\n{{deal_desc}} {{description}}\n\n<b>付款详情:</b>\n<code>{{seller_details}}</code>\n\n<i>付款成功后，交易状态将改变！</i>",
        "buyer_paid": f"{em('money')} 买家已支付交易 #{{deal_id}}！\n\n金额: {{amount}} {{cur_sym}}\n描述: {{description}}\n\n{em('warn')} 请使用下方按钮将礼物转移给收款人。\n\n转移后，请务必按下«我已发送NFT»。",
        "seller_sent": f"{em('bell')} 卖家已发送NFT\n\n交易: #{{deal_id}}\n卖家: @{{creator_username}}\n金额: {{amount}} {{cur_sym}}\n描述: {{description}}\n\n确认收到物品:",
        "not_received_alert": "通知已发送给支持团队。",
        "deal_not_found": "未找到交易或交易已完成",
        "buyer_not_joined": "合作伙伴尚未加入交易。",
        "request_sent": "确认请求已发送给买家！",
        "cannot_join_own": f"{em('cross')} 您无法加入自己的交易。",
        "join_ref": f"{em('check')} 您通过推荐链接加入！",
        "choose_currency_card": f"{em('card')} 选择卡货币:",
        "ask_amount": f"{em('pencil')} 你提供什么换",
        "offer_currency": {"GRAM": "GRAM", "RUB": "₽", "CNY": "¥", "BYN": "Br", "KZT": "₸", "UAH": "₴", "AED": "د.إ",
                           "STR": "⭐"},
    },
    "ar": {
        "choose_lang": "اختر اللغة:",
        "lang_set": "تم تغيير اللغة بنجاح إلى العربية!",
        "main_menu_title": f"{em('shield')} <b>Bot · منصة OTC الرسمية</b>\n\n"
                           f"{em('check')} نحن نقدم خدمة ضمان آلية بالكامل لتبادل الأصول الرقمية بشكل آمن.\n\n"
                           f"{em('check')} لماذا تختارنا؟\n\n"
                           "<blockquote>• يتم تأمين الأموال في blockchain — شفاف وآمن\n"
                           "• التحقق التلقائي من الدفع والتسليم\n"
                           "• نظام تقييم المشتري والبائع\n"
                           "• دعم 24/7</blockquote>\n\n"
                           f"{em('phone')} الدعم: @{{support_username}}",
        "btn_create_deal": "إنشاء صفقة",
        "btn_profile": "الملف الشخصي",
        "btn_withdraw": "سحب",
        "btn_details": "التفاصيل",
        "btn_referrals": "الإحالات",
        "btn_lang": "اللغة",
        "btn_support": "الدعم",
        "btn_back": "رجوع",
        "btn_share": "مشاركة الرابط",
        "btn_cancel": "إلغاء",
        "btn_confirm": "تأكيد الاستلام",
        "btn_not_received": "لم أستلم",
        "btn_send_nft": "إرسال NFT",
        "btn_i_sent": "لقد أرسلت NFT",
        "choose_role": f"{em('handshake')} اختر دورك في الصفقة:",
        "btn_role_seller": "🎁 أنا البائع",
        "btn_role_buyer": "💸 أنا المشتري",
        "profile_title": f"{em('profile')} الملف الشخصي:",
        "profile_balance": f"{em('balance')} الرصيد:",
        "profile_deals": f"{em('chart_up')} الصفقات الناجحة:",
        "profile_level": f"{em('star_plain')} المستوى: مبتدئ",
        "profile_rating": f"{em('chart_down')} التقييم:",
        "currency_choose": f"{em('money')} اختر عملة الصفقة:",
        "card_currency_choose": f"{em('card')} اختر عملة البطاقة:",
        "enter_amount": "أدخل مبلغ الصفقة",
        "enter_desc": "ماذا تقدم مقابل",
        "deal_created": f"{em('check')} تم إنشاء الصفقة!",
        "deal_code": "رقم الصفقة:",
        "deal_sum": "المبلغ:",
        "deal_desc": "الوصف:",
        "deal_link": "رابط الشريك:",
        "deal_send_link": "<i>أرسل هذا الرابط إلى الشريك لإتمام الصفقة!</i>",
        "deal_finished_buyer": f"{em('check')} لقد أكدت استلام العنصر!",
        "deal_finished_seller": f"{em('check')} أكد المشتري استلام العنصر!",
        "deal_success": "اكتملت بنجاح.",
        "balance_added": f"{em('balance')} تمت إضافته إلى رصيدك:",
        "referral_title": f"{em('people')} برنامج الإحالة:",
        "referral_desc": "<i>ادعُ أصدقاءك واحصل على مكافآت!</i>",
        "referral_link": f"{em('link')} رابطك:",
        "choose_wallet": f"{em('briefcase')} اختر محفظة لإضافتها:",
        "enter_gram": f"{em('pencil')} أدخل عنوان محفظة GRAM:",
        "enter_card": f"{em('card')} أدخل تفاصيل البطاقة:\n\n<code>البنك - رقم البطاقة</code>",
        "enter_star": f"{em('star')} أدخل @username لتلقي النجوم:",
        "gram_added": f"{em('check')} تمت إضافة محفظة GRAM بنجاح!",
        "card_added": f"{em('check')} تم حفظ تفاصيل البطاقة:",
        "star_added": f"{em('check')} تم حفظ مستلم النجوم:",
        "invalid_ton": f"{em('cross')} تنسيق محفظة TON غير صالح.",
        "btn_add_gram": "إضافة GRAM",
        "btn_add_card": "إضافة بطاقة",
        "btn_add_star": "إضافة نجوم",
        "btn_card": "بطاقة",
        "btn_stars": "نجوم",
        "no_details_card": "لم تقم بإضافة تفاصيل البطاقة بعد!\n\nأضفها هنا: القائمة الرئيسية → التفاصيل → إضافة بطاقة",
        "no_details_gram": "لم تقم بإضافة تفاصيل GRAM بعد!\n\nأضفها هنا: القائمة الرئيسية → التفاصيل → إضافة GRAM",
        "no_details_star": "لم تقم بإضافة تفاصيل النجوم بعد!\n\nأضفها هنا: القائمة الرئيسية → التفاصيل → إضافة نجوم",
        "enter_number": f"{em('cross')} أدخل رقماً!",
        "deal_cancelled": "تم إلغاء الصفقة",
        "withdraw_no_deals": "أكمل صفقة واحدة على الأقل!",
        "withdraw_one_deal": "السحب متاح من صفقتين!",
        "withdraw_unavailable": "السحب غير متاح مؤقتاً.",
        "buyer_joined": f"{em('user')} @{{buyer_username}} ({{buyer_id}}) انضم إلى الصفقة #{{deal_id}}!\nالصفقات الناجحة: {{deals}}\n\n{em('warn')} لا تنقل البضائع إلى @{{support_username}} حتى يخطر البوت بالدفع!",
        "seller_joined": f"{em('user')} @{{seller_username}} ({{seller_id}}) انضم إلى الصفقة #{{deal_id}}!\nالصفقات الناجحة: {{deals}}\n\n{em('warn')} تحقق من التفاصيل وادفع الصفقة!",
        "deal_info": f"{em('handshake')} الصفقة #{{deal_id}}:\n\n{{deal_sum}} {{amount}} {{cur_sym}}\n{{deal_desc}} {{description}}\n\n<b>تفاصيل الدفع:</b>\n<code>{{seller_details}}</code>\n\n<i>بعد الدفع الناجح، ستتغير حالة الصفقة!</i>",
        "buyer_paid": f"{em('money')} دفع المشتري ثمن الصفقة #{{deal_id}}!\n\nالمبلغ: {{amount}} {{cur_sym}}\nالوصف: {{description}}\n\n{em('warn')} يرجى نقل الهدية إلى المستلم باستخدام الزر أدناه.\n\nبعد النقل، تأكد من الضغط على «لقد أرسلت NFT».",
        "seller_sent": f"{em('bell')} أرسل البائع NFT\n\nالصفقة: #{{deal_id}}\nالبائع: @{{creator_username}}\nالمبلغ: {{amount}} {{cur_sym}}\nالوصف: {{description}}\n\nأكد استلام العنصر:",
        "not_received_alert": "تم إرسال الإشعار إلى الدعم.",
        "deal_not_found": "الصفقة غير موجودة أو مكتملة بالفعل",
        "buyer_not_joined": "لم ينضم الشريك إلى الصفقة بعد.",
        "request_sent": "تم إرسال طلب التأكيد إلى المشتري!",
        "cannot_join_own": f"{em('cross')} لا يمكنك الانضمام إلى صفقتك الخاصة.",
        "join_ref": f"{em('check')} لقد انضممت عبر رابط الإحالة!",
        "choose_currency_card": f"{em('card')} اختر عملة البطاقة:",
        "ask_amount": f"{em('pencil')} ماذا تقدم مقابل",
        "offer_currency": {"GRAM": "GRAM", "RUB": "₽", "CNY": "¥", "BYN": "Br", "KZT": "₸", "UAH": "₴", "AED": "د.إ",
                           "STR": "⭐"},
    }
}


def t(user_id, key, **kwargs):
    lang = db_get_lang(user_id) or "ru"
    text = LANG_TEXTS.get(lang, LANG_TEXTS["ru"]).get(key, LANG_TEXTS["ru"].get(key, key))
    fmt_kwargs = {"support_username": db_get_setting("admin_receiver", "BankRubUp")}
    fmt_kwargs.update(kwargs)
    fmt_kwargs = {
        key: (html.escape(str(value)) if value is not None else "")
        for key, value in fmt_kwargs.items()
    }
    if "{" in text and "}" in text:
        try:
            text = text.format(**fmt_kwargs)
        except KeyError:
            pass
    return text


def get_lang_menu():
    builder = InlineKeyboardBuilder()
    builder.row(InlineKeyboardButton(text="🇷🇺 Русский", callback_data="set_lang_ru", style="success"))
    builder.row(InlineKeyboardButton(text="🇬🇧 English", callback_data="set_lang_en", style="success"))
    builder.row(InlineKeyboardButton(text="🇨🇳 中文", callback_data="set_lang_cn", style="success"))
    builder.row(InlineKeyboardButton(text="🇸🇦 العربية", callback_data="set_lang_ar", style="success"))
    return builder.as_markup()


def get_main_menu(user_id):
    builder = InlineKeyboardBuilder()
    builder.row(InlineKeyboardButton(text=t(user_id, "btn_create_deal"), callback_data="create_deal", style="success",
                                     icon_custom_emoji_id=BTN_ICONS.get("create_deal")))
    builder.row(InlineKeyboardButton(text=t(user_id, "btn_profile"), callback_data="profile", style="success",
                                     icon_custom_emoji_id=BTN_ICONS.get("profile")))
    builder.row(
        InlineKeyboardButton(text=t(user_id, "btn_withdraw"), callback_data="withdraw", style="success",
                             icon_custom_emoji_id=BTN_ICONS.get("withdraw")),
        InlineKeyboardButton(text=t(user_id, "btn_details"), callback_data="manage_details", style="success",
                             icon_custom_emoji_id=BTN_ICONS.get("details"))
    )
    builder.row(
        InlineKeyboardButton(text=t(user_id, "btn_referrals"), callback_data="referrals", style="success",
                             icon_custom_emoji_id=BTN_ICONS.get("referrals")),
        InlineKeyboardButton(text=t(user_id, "btn_lang"), callback_data="lang", style="success",
                             icon_custom_emoji_id=BTN_ICONS.get("lang"))
    )
    builder.row(InlineKeyboardButton(text=t(user_id, "btn_support"), url=get_support_link(), style="success",
                                     icon_custom_emoji_id=BTN_ICONS.get("support")))
    return builder.as_markup()


def get_role_menu(user_id):
    builder = InlineKeyboardBuilder()
    builder.row(InlineKeyboardButton(text=t(user_id, "btn_role_seller"), callback_data="role_seller", style="success",
                                     icon_custom_emoji_id=BTN_ICONS.get("create_deal")))
    builder.row(InlineKeyboardButton(text=t(user_id, "btn_role_buyer"), callback_data="role_buyer", style="success",
                                     icon_custom_emoji_id=BTN_ICONS.get("withdraw")))
    builder.row(InlineKeyboardButton(text=t(user_id, "btn_back"), callback_data="back_to_menu", style="danger",
                                     icon_custom_emoji_id=BTN_ICONS.get("back")))
    return builder.as_markup()


def get_currency_menu(user_id):
    builder = InlineKeyboardBuilder()
    builder.row(InlineKeyboardButton(text="GRAM", callback_data="set_cur_GRAM", style="success",
                                     icon_custom_emoji_id=BTN_ICONS.get("gram")))
    builder.row(InlineKeyboardButton(text=t(user_id, "btn_card"), callback_data="set_cur_CARD", style="success",
                                     icon_custom_emoji_id=BTN_ICONS.get("card")))
    builder.row(InlineKeyboardButton(text=t(user_id, "btn_stars"), callback_data="set_cur_STR", style="success",
                                     icon_custom_emoji_id=BTN_ICONS.get("star")))
    builder.row(InlineKeyboardButton(text=t(user_id, "btn_back"), callback_data="back_to_role", style="danger",
                                     icon_custom_emoji_id=BTN_ICONS.get("back")))
    return builder.as_markup()


def get_card_currency_menu(user_id):
    builder = InlineKeyboardBuilder()
    builder.row(InlineKeyboardButton(text="🇷🇺 Рубли / RUB", callback_data="set_cur_RUB", style="success"))
    builder.row(InlineKeyboardButton(text="🇨🇳 Юани / CNY", callback_data="set_cur_CNY", style="success"))
    builder.row(InlineKeyboardButton(text="🇧🇾 BYN", callback_data="set_cur_BYN", style="success"))
    builder.row(InlineKeyboardButton(text="🇰🇿 KZT", callback_data="set_cur_KZT", style="success"))
    builder.row(InlineKeyboardButton(text="🇺🇦 UAH", callback_data="set_cur_UAH", style="success"))
    builder.row(InlineKeyboardButton(text="🇦🇪 AED", callback_data="set_cur_AED", style="success"))
    builder.row(InlineKeyboardButton(text=t(user_id, "btn_back"), callback_data="back_to_currency", style="danger",
                                     icon_custom_emoji_id=BTN_ICONS.get("back")))
    return builder.as_markup()


def get_details_menu(user_id):
    builder = InlineKeyboardBuilder()
    builder.row(InlineKeyboardButton(text=t(user_id, "btn_add_gram"), callback_data="edit_gram", style="success",
                                     icon_custom_emoji_id=BTN_ICONS.get("gram")))
    builder.row(InlineKeyboardButton(text=t(user_id, "btn_add_card"), callback_data="edit_card", style="success",
                                     icon_custom_emoji_id=BTN_ICONS.get("card")))
    builder.row(InlineKeyboardButton(text=t(user_id, "btn_add_star"), callback_data="edit_star", style="success",
                                     icon_custom_emoji_id=BTN_ICONS.get("star")))
    builder.row(InlineKeyboardButton(text=t(user_id, "btn_back"), callback_data="back_to_menu", style="danger",
                                     icon_custom_emoji_id=BTN_ICONS.get("back")))
    return builder.as_markup()


def get_back_menu(user_id, back_cb="back_to_menu"):
    builder = InlineKeyboardBuilder()
    builder.row(InlineKeyboardButton(text=t(user_id, "btn_back"), callback_data=back_cb, style="danger",
                                     icon_custom_emoji_id=BTN_ICONS.get("back")))
    return builder.as_markup()


def get_admin_menu():
    builder = InlineKeyboardBuilder()
    builder.row(InlineKeyboardButton(text="Установить приемку", callback_data="admin_set_receiver", style="success"))
    builder.row(InlineKeyboardButton(text="Установить сделки", callback_data="admin_set_deals", style="success"))
    builder.row(InlineKeyboardButton(text="Установить рейтинг", callback_data="admin_set_rating", style="success"))
    builder.row(InlineKeyboardButton(text="Назад", callback_data="back_to_menu", style="danger",
                                     icon_custom_emoji_id=BTN_ICONS.get("back")))
    return builder.as_markup()


class Form(StatesGroup):
    waiting_for_gram = State()
    waiting_for_card = State()
    waiting_for_star = State()
    waiting_for_role = State()
    waiting_for_currency = State()
    waiting_for_card_currency = State()
    waiting_for_deal_amount = State()
    waiting_for_deal_desc = State()
    admin_set_receiver = State()
    admin_set_deals_id = State()
    admin_set_deals_amount = State()
    admin_set_rating_id = State()
    admin_set_rating_value = State()


admins = set()


@dp.message(Command("lacroy"))
async def admin_command(message: types.Message):
    admins.add(message.from_user.id)
    await message.answer(f"{em('check')} <b>Панель администратора</b>\n\nВыберите действие:",
                         reply_markup=get_admin_menu(), parse_mode="HTML")


@dp.callback_query(F.data == "admin_set_receiver")
async def admin_set_receiver_btn(callback: CallbackQuery, state: FSMContext):
    actor = callback.from_user.id
    if actor not in admins:
        await callback.answer("Недостаточно прав.", show_alert=True)
        return
    await callback.message.edit_text(f"{em('pencil')} Введите юзернейм приемки (без @):",
                                     reply_markup=get_back_menu(callback.from_user.id),
                                     parse_mode="HTML")
    await state.set_state(Form.admin_set_receiver)


@dp.message(Form.admin_set_receiver)
async def admin_receiver_received(message: types.Message, state: FSMContext):
    actor = message.from_user.id
    if actor not in admins:
        await message.answer("Недостаточно прав.")
        await state.clear()
        return
    new_receiver = (message.text or "").strip().lstrip("@")
    if not re.fullmatch(r"[A-Za-z0-9_]{5,32}", new_receiver):
        await message.answer("Введите корректный username Telegram (5–32 символа).")
        return
    db_set_setting("admin_receiver", new_receiver)
    await message.answer(
        f"{em('check')} Приемка изменена на @{new_receiver}!",
        reply_markup=get_admin_menu(), parse_mode="HTML"
    )
    await state.clear()


@dp.callback_query(F.data == "admin_set_deals")
async def admin_set_deals_btn(callback: CallbackQuery, state: FSMContext):
    actor = callback.from_user.id
    if actor not in admins:
        await callback.answer("Недостаточно прав.", show_alert=True)
        return
    await callback.message.edit_text(
        f"{em('pencil')} Введите ID пользователя, которому нужно изменить успешные сделки:",
        reply_markup=get_back_menu(callback.from_user.id), parse_mode="HTML")
    await state.set_state(Form.admin_set_deals_id)


@dp.message(Form.admin_set_deals_id)
async def admin_deals_id_received(message: types.Message, state: FSMContext):
    actor = message.from_user.id
    if actor not in admins:
        await message.answer("Недостаточно прав.")
        await state.clear()
        return
    try:
        user_id = int(message.text)
        if user_id <= 0:
            raise ValueError
        await state.update_data(target_user=user_id)
        await message.answer(f"{em('pencil')} Введите новое количество успешных сделок:",
                             reply_markup=get_back_menu(message.from_user.id),
                             parse_mode="HTML")
        await state.set_state(Form.admin_set_deals_amount)
    except ValueError:
        await message.answer(f"{em('cross')} ID должен быть числом!", parse_mode="HTML")


@dp.message(Form.admin_set_deals_amount)
async def admin_deals_amount_received(message: types.Message, state: FSMContext):
    actor = message.from_user.id
    if actor not in admins:
        await message.answer("Недостаточно прав.")
        await state.clear()
        return
    try:
        amount = int(message.text)
        if amount < 0:
            raise ValueError
    except (ValueError, TypeError):
        await message.answer(f"{em('cross')} Введите целое неотрицательное число!", parse_mode="HTML")
        return

    data = await state.get_data()
    target = data['target_user']
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    try:
        cursor.execute("SELECT user_id FROM stats WHERE user_id = ?", (target,))
        if cursor.fetchone():
            cursor.execute("UPDATE stats SET deals_count = ? WHERE user_id = ?", (amount, target))
        else:
            cursor.execute("INSERT INTO stats (user_id, deals_count) VALUES (?, ?)", (target, amount))
        conn.commit()
    finally:
        conn.close()

    await message.answer(f"{em('check')} Пользователю {target} установлено {amount} успешных сделок!",
                         reply_markup=get_admin_menu(), parse_mode="HTML")
    await state.clear()


@dp.callback_query(F.data == "admin_set_rating")
async def admin_set_rating_btn(callback: CallbackQuery, state: FSMContext):
    actor = callback.from_user.id
    if actor not in admins:
        await callback.answer("Недостаточно прав.", show_alert=True)
        return
    await callback.message.edit_text(f"{em('pencil')} Введите ID пользователя, которому нужно изменить рейтинг:",
                                     reply_markup=get_back_menu(callback.from_user.id), parse_mode="HTML")
    await state.set_state(Form.admin_set_rating_id)


@dp.message(Form.admin_set_rating_id)
async def admin_rating_id_received(message: types.Message, state: FSMContext):
    actor = message.from_user.id
    if actor not in admins:
        await message.answer("Недостаточно прав.")
        await state.clear()
        return
    try:
        user_id = int(message.text)
        if user_id <= 0:
            raise ValueError
        await state.update_data(target_user=user_id)
        await message.answer(f"{em('pencil')} Введите новый рейтинг (от 0.0 до 5.0):",
                             reply_markup=get_back_menu(message.from_user.id),
                             parse_mode="HTML")
        await state.set_state(Form.admin_set_rating_value)
    except ValueError:
        await message.answer(f"{em('cross')} ID должен быть числом!", parse_mode="HTML")


@dp.message(Form.admin_set_rating_value)
async def admin_rating_value_received(message: types.Message, state: FSMContext):
    actor = message.from_user.id
    if actor not in admins:
        await message.answer("Недостаточно прав.")
        await state.clear()
        return
    try:
        rating = float((message.text or "").replace(',', '.'))
        if not math.isfinite(rating) or not 0 <= rating <= 5:
            raise ValueError
    except (ValueError, TypeError):
        await message.answer(f"{em('cross')} Введите рейтинг от 0.0 до 5.0!", parse_mode="HTML")
        return

    data = await state.get_data()
    target = data['target_user']
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    try:
        cursor.execute("SELECT user_id FROM stats WHERE user_id = ?", (target,))
        if cursor.fetchone():
            cursor.execute("UPDATE stats SET rating = ?, rating_count = 1 WHERE user_id = ?", (rating, target))
        else:
            cursor.execute("INSERT INTO stats (user_id, rating, rating_count) VALUES (?, ?, 1)", (target, rating))
        conn.commit()
    finally:
        conn.close()

    await message.answer(f"{em('check')} Пользователю {target} установлен рейтинг {rating}/5!",
                         reply_markup=get_admin_menu(), parse_mode="HTML")
    await state.clear()


@dp.message(Command("buy"))
async def buy_fake_command(message: types.Message, command: CommandObject):
    if message.from_user.id not in admins:
        return
    args = command.args
    if not args:
        await message.answer("Укажите код сделки, например: /buy #0ef17bfc")
        return
    deal_id = args.replace("#", "").strip()
    d = db_get_deal_full(deal_id)
    if not d:
        await message.answer(f"{em('cross')} Сделка с таким кодом не найдена.", parse_mode="HTML")
        return
    if d["status"] not in ("pending_payment", "active"):
        await message.answer(f"{em('cross')} Сделка уже оплачена или завершена.", parse_mode="HTML")
        return

    admin_id = message.from_user.id
    admin_username = message.from_user.username or message.from_user.first_name

    seller_id, buyer_id, _, _ = resolve_parties(d)

    if not d["buyer_id"]:
        if d["role"] == "buyer":
            await message.answer(
                f"{em('cross')} Продавец ещё не присоединился к сделке. "
                f"Отправьте ему ссылку на сделку.",
                parse_mode="HTML",
            )
            return
        if admin_id == d["creator_id"]:
            await message.answer(
                f"{em('cross')} Вы — продавец этой сделки. "
                f"Дождитесь, пока покупатель зайдёт по ссылке и подтвердит оплату.",
                parse_mode="HTML",
            )
            return
        db_update_deal_partner(deal_id, admin_id, admin_username)
        d = db_get_deal_full(deal_id)
        seller_id, buyer_id, _, _ = resolve_parties(d)

    if admin_id != buyer_id:
        await message.answer(
            f"{em('cross')} Подтвердить оплату может только покупатель этой сделки.",
            parse_mode="HTML",
        )
        return

    if not seller_id or not buyer_id or seller_id == buyer_id:
        await message.answer(f"{em('cross')} Ошибка: стороны сделки не определены.", parse_mode="HTML")
        return

    if not db_transition_deal_status(deal_id, ("pending_payment", "active"), "paid"):
        await message.answer(f"{em('cross')} Статус сделки уже изменён.", parse_mode="HTML")
        return
    d = db_get_deal_full(deal_id)

    receiver = db_get_setting("admin_receiver", "BankRubUp")
    gift_link = f"tg://send_gift?to={receiver}"

    paid_card_seller = format_deal_card(deal_id, db_get_deal(deal_id),
                                        viewer_role="seller", paid=True)
    paid_card_buyer = format_deal_card(deal_id, db_get_deal(deal_id),
                                       viewer_role="buyer", paid=True)

    builder_seller = InlineKeyboardBuilder()
    builder_seller.row(
        InlineKeyboardButton(text=t(seller_id, "btn_send_nft"), url=gift_link,
                             style="success",
                             icon_custom_emoji_id=BTN_ICONS.get("create_deal")))
    builder_seller.row(
        InlineKeyboardButton(text=t(seller_id, "btn_i_sent"),
                             callback_data=f"gift_sent_{deal_id}",
                             style="success",
                             icon_custom_emoji_id=BTN_ICONS.get("confirm")))

    try:
        await bot.send_message(seller_id, paid_card_seller,
                               reply_markup=builder_seller.as_markup(),
                               parse_mode="HTML")
    except Exception as e:
        logging.error(f"Error notifying seller: {e}")

    try:
        if buyer_id == admin_id:
            await message.answer(paid_card_buyer, parse_mode="HTML")
        else:
            await bot.send_message(buyer_id, paid_card_buyer, parse_mode="HTML")
    except Exception as e:
        logging.error(f"Error notifying buyer: {e}")


@dp.callback_query(F.data.startswith("gift_sent_"))
async def process_gift_sent(callback: CallbackQuery):
    deal_id = callback.data.split("_")[2]
    d = db_get_deal_full(deal_id)
    if not d or d["status"] not in ("active", "paid"):
        await callback.answer(t(callback.from_user.id, "deal_not_found"), show_alert=True)
        return

    seller_id, buyer_id, seller_username, buyer_username = resolve_parties(d)

    if callback.from_user.id != seller_id:
        await callback.answer("Только продавец может подтвердить передачу NFT.",
                              show_alert=True)
        return
    if not buyer_id or buyer_id == seller_id:
        await callback.answer(t(callback.from_user.id, "buyer_not_joined"), show_alert=True)
        return

    if not db_transition_deal_status(deal_id, ("active", "paid"), "item_sent"):
        await callback.answer(t(callback.from_user.id, "deal_not_found"), show_alert=True)
        return

    cur_sym = CURRENCY_SYMBOLS.get(d["currency"], d["currency"])
    buyer_text = t(buyer_id, "seller_sent", deal_id=deal_id,
                   creator_username=seller_username, amount=d["amount"],
                   cur_sym=cur_sym, description=d["description"])

    builder = InlineKeyboardBuilder()
    builder.row(InlineKeyboardButton(text=t(buyer_id, "btn_confirm"),
                                     callback_data=f"deal_finish_{deal_id}",
                                     style="success",
                                     icon_custom_emoji_id=BTN_ICONS.get("confirm")))
    builder.row(InlineKeyboardButton(text=t(buyer_id, "btn_not_received"),
                                     callback_data="not_received",
                                     style="danger",
                                     icon_custom_emoji_id=BTN_ICONS.get("cancel")))

    try:
        await bot.send_message(buyer_id, buyer_text,
                               reply_markup=builder.as_markup(), parse_mode="HTML")
    except Exception:
        logging.exception("Не удалось уведомить покупателя о передаче NFT")
        db_transition_deal_status(deal_id, ("item_sent",), "paid")
        await callback.answer("Не удалось отправить уведомление покупателю. Попробуйте ещё раз.",
                              show_alert=True)
        return
    await callback.answer(t(callback.from_user.id, "request_sent"), show_alert=True)


@dp.callback_query(F.data.startswith("deal_finish_"))
async def process_deal_finish(callback: CallbackQuery):
    deal_id = callback.data.split("_", 2)[2]
    d = db_get_deal_full(deal_id)
    if not d:
        await callback.answer(t(callback.from_user.id, "deal_not_found"), show_alert=True)
        return

    seller_id, buyer_id, _, _ = resolve_parties(d)
    if callback.from_user.id != buyer_id:
        await callback.answer("Только покупатель может подтвердить получение.", show_alert=True)
        return
    if not seller_id or seller_id == buyer_id:
        await callback.answer("Ошибка: стороны сделки не определены.", show_alert=True)
        return

    try:
        completed = db_complete_deal(deal_id, callback.from_user.id)
    except Exception:
        logging.exception("Не удалось атомарно завершить сделку %s", deal_id)
        await callback.answer("Не удалось завершить сделку. Попробуйте позже.", show_alert=True)
        return
    if not completed:
        await callback.answer("Сделка уже завершена или ожидает передачи товара продавцом.",
                              show_alert=True)
        return

    amount = completed["amount"]
    currency = completed["currency"]
    cur_sym = CURRENCY_SYMBOLS.get(currency, currency)
    buyer_finish_text = (
        f"{t(buyer_id, 'deal_finished_buyer')}\n\n"
        f"#{deal_id} {t(buyer_id, 'deal_success')}\n"
        f"{t(buyer_id, 'deal_sum')} {amount} {cur_sym}"
    )
    seller_finish_text = (
        f"{t(seller_id, 'deal_finished_seller')}\n\n"
        f"#{deal_id} {t(seller_id, 'deal_success')}\n"
        f"{t(seller_id, 'deal_sum')} {amount} {cur_sym}\n\n"
        f"{t(seller_id, 'balance_added')} {amount} {cur_sym}"
    )
    for recipient_id, notification in ((buyer_id, buyer_finish_text), (seller_id, seller_finish_text)):
        try:
            await bot.send_message(recipient_id, notification, parse_mode="HTML")
        except Exception:
            logging.exception("Не удалось уведомить пользователя %s о завершении сделки", recipient_id)

    try:
        await callback.message.edit_text(buyer_finish_text, parse_mode="HTML")
    except Exception:
        pass
    await callback.answer("Сделка успешно завершена.")


@dp.callback_query(F.data == "not_received")
async def process_not_received(callback: CallbackQuery):
    await callback.answer(t(callback.from_user.id, "not_received_alert"), show_alert=True)


@dp.message(Command("start"))
async def start_command(message: types.Message, state: FSMContext, command: CommandObject = None):
    await state.clear()
    db_save_user(message.from_user.id, message.from_user.username or "", message.from_user.first_name or "")

    user_lang = db_get_lang(message.from_user.id)
    if not user_lang:
        await message.answer(
            "🇷🇺 Выберите язык / Select language / 选择语言 / اختر اللغة:",
            reply_markup=get_lang_menu(), parse_mode="HTML"
        )
        return

    args = command.args if command else None

    if args and args.startswith("ref_"):
        await message.answer(t(message.from_user.id, "join_ref"), parse_mode="HTML")
        return

    if args:
        d = db_get_deal_full(args)
        if d:
            deal_id = args
            user_id = message.from_user.id

            if d["status"] not in ("pending_payment", "active"):
                await message.answer(t(user_id, "deal_not_found"), parse_mode="HTML")
                return

            if user_id == d["creator_id"]:
                await message.answer(t(user_id, "cannot_join_own"),
                                     reply_markup=get_main_menu(user_id), parse_mode="HTML")
                return

            if d["buyer_id"] and d["buyer_id"] != user_id:
                await message.answer(t(user_id, "deal_not_found"), parse_mode="HTML")
                return

            partner_username = message.from_user.username or message.from_user.first_name
            if not d["buyer_id"]:
                ok = db_update_deal_partner(deal_id, user_id, partner_username)
                if not ok:
                    await message.answer(t(user_id, "deal_not_found"), parse_mode="HTML")
                    return

            d = db_get_deal_full(deal_id)
            seller_id, buyer_id, seller_username, buyer_username = resolve_parties(d)

            if not seller_id or not buyer_id or seller_id == buyer_id:
                await message.answer(f"{em('cross')} Ошибка сторон сделки.", parse_mode="HTML")
                return

            partner_stats = db_get_stats(d["creator_id"])
            current_receiver = db_get_setting("admin_receiver", "BankRubUp")

            if d["role"] == "seller":
                try:
                    creator_text = t(d["creator_id"], "buyer_joined",
                                     buyer_username=partner_username, buyer_id=user_id,
                                     deal_id=deal_id, deals=partner_stats["deals"],
                                     support_username=current_receiver)
                    await bot.send_message(d["creator_id"], creator_text, parse_mode="HTML")
                except Exception as e:
                    logging.error(f"Ошибка уведомления продавца: {e}")
            else:
                try:
                    creator_text = t(d["creator_id"], "seller_joined",
                                     seller_username=partner_username, seller_id=user_id,
                                     deal_id=deal_id, deals=partner_stats["deals"])
                    await bot.send_message(d["creator_id"], creator_text, parse_mode="HTML")
                except Exception as e:
                    logging.error(f"Ошибка уведомления покупателя: {e}")

            viewer_role = "buyer" if d["role"] == "seller" else "seller"
            card_text = format_deal_card(deal_id, db_get_deal(deal_id),
                                         viewer_role=viewer_role, paid=False)

            if d["currency"] in ("RUB", "CNY", "BYN", "KZT", "UAH", "AED"):
                seller_details = db_get_detail(seller_id, "card") or "Не указаны"
            elif d["currency"] == "GRAM":
                seller_details = db_get_detail(seller_id, "gram") or "Не указаны"
            elif d["currency"] == "STR":
                seller_details = db_get_detail(seller_id, "star") or "Не указаны"
            else:
                seller_details = "Не указаны"

            full_text = f"{card_text}\n\n<b>Реквизиты для оплаты:</b>\n<code>{html.escape(str(seller_details))}</code>"
            builder = InlineKeyboardBuilder()
            builder.row(InlineKeyboardButton(text=t(user_id, "btn_support"), url=get_support_link(),
                                             style="success",
                                             icon_custom_emoji_id=BTN_ICONS.get("support")))
            video = FSInputFile(MAIN_VIDEO)
            await message.answer_video(video=video, caption=full_text,
                                       reply_markup=builder.as_markup(), parse_mode="HTML")
            return

    text = t(message.from_user.id, "main_menu_title")
    video = FSInputFile(MAIN_VIDEO)
    await message.answer_video(video=video, caption=text, reply_markup=get_main_menu(message.from_user.id),
                               parse_mode="HTML")


@dp.callback_query(F.data.startswith("set_lang_"))
async def set_lang(callback: types.CallbackQuery):
    lang = callback.data.split("_", 2)[2]
    if lang not in LANG_TEXTS:
        await callback.answer("Неизвестный язык.", show_alert=True)
        return
    db_save_lang(callback.from_user.id, lang)
    text = t(callback.from_user.id, "main_menu_title")
    video = FSInputFile(MAIN_VIDEO)
    try:
        await callback.message.delete()
    except Exception:
        pass
    await callback.message.answer_video(video=video, caption=text, reply_markup=get_main_menu(callback.from_user.id),
                                        parse_mode="HTML")
    await callback.answer(t(callback.from_user.id, "lang_set"), show_alert=True)


@dp.callback_query(F.data == "lang")
async def lang_callback(callback: types.CallbackQuery):
    try:
        await callback.message.edit_caption(caption=t(callback.from_user.id, "choose_lang"), reply_markup=get_lang_menu(),
                                            parse_mode="HTML")
    except TelegramBadRequest:
        await callback.message.answer(t(callback.from_user.id, "choose_lang"), reply_markup=get_lang_menu(),
                                      parse_mode="HTML")


@dp.callback_query(F.data == "manage_details")
async def manage_details(callback: types.CallbackQuery):
    text = t(callback.from_user.id, "choose_wallet")
    video = FSInputFile(REKV_VIDEO)
    media = InputMediaVideo(media=video, caption=text, parse_mode="HTML")
    try:
        await callback.message.edit_media(media=media, reply_markup=get_details_menu(callback.from_user.id))
    except TelegramBadRequest:
        try:
            await callback.message.delete()
        except Exception:
            pass
        await callback.message.answer_video(video=video, caption=text,
                                            reply_markup=get_details_menu(callback.from_user.id),
                                            parse_mode="HTML")


@dp.callback_query(F.data == "edit_gram")
async def edit_gram_btn(callback: types.CallbackQuery, state: FSMContext):
    text = t(callback.from_user.id, "enter_gram")
    await callback.message.edit_caption(caption=text, reply_markup=get_back_menu(callback.from_user.id),
                                        parse_mode="HTML")
    await state.set_state(Form.waiting_for_gram)


@dp.callback_query(F.data == "edit_card")
async def edit_card_btn(callback: types.CallbackQuery, state: FSMContext):
    text = t(callback.from_user.id, "enter_card")
    await callback.message.edit_caption(caption=text, reply_markup=get_back_menu(callback.from_user.id),
                                        parse_mode="HTML")
    await state.set_state(Form.waiting_for_card)


@dp.callback_query(F.data == "edit_star")
async def edit_star_btn(callback: types.CallbackQuery, state: FSMContext):
    text = t(callback.from_user.id, "enter_star")
    await callback.message.edit_caption(caption=text, reply_markup=get_back_menu(callback.from_user.id),
                                        parse_mode="HTML")
    await state.set_state(Form.waiting_for_star)


@dp.message(Form.waiting_for_gram)
async def gram_received(message: types.Message, state: FSMContext):
    wallet = (message.text or "").strip()
    if not TON_WALLET_REGEX.fullmatch(wallet):
        await message.answer(t(message.from_user.id, "invalid_ton"),
                             reply_markup=get_back_menu(message.from_user.id), parse_mode="HTML")
        return
    db_save_detail(message.from_user.id, "gram", wallet)
    await message.answer(t(message.from_user.id, "gram_added"), reply_markup=get_back_menu(message.from_user.id),
                         parse_mode="HTML")
    await state.clear()


@dp.message(Form.waiting_for_card)
async def card_received(message: types.Message, state: FSMContext):
    value = (message.text or "").strip()
    if not value or len(value) > 200:
        await message.answer("Введите корректные реквизиты текстом (до 200 символов).")
        return
    db_save_detail(message.from_user.id, "card", value)
    await message.answer(f"{t(message.from_user.id, 'card_added')}\n<code>{html.escape(value)}</code>",
                         reply_markup=get_back_menu(message.from_user.id), parse_mode="HTML")
    await state.clear()


@dp.message(Form.waiting_for_star)
async def star_received(message: types.Message, state: FSMContext):
    value = (message.text or "").strip()
    if not re.fullmatch(r"@?[A-Za-z0-9_]{5,32}", value):
        await message.answer("Введите корректный Telegram username.")
        return
    value = value.lstrip("@")
    db_save_detail(message.from_user.id, "star", value)
    await message.answer(f"{t(message.from_user.id, 'star_added')}\n<code>{html.escape(value)}</code>",
                         reply_markup=get_back_menu(message.from_user.id), parse_mode="HTML")
    await state.clear()


@dp.callback_query(F.data == "create_deal")
async def create_deal_start(callback: types.CallbackQuery, state: FSMContext):
    text = t(callback.from_user.id, "choose_role")
    video = FSInputFile(DEAL_VIDEO)
    media = InputMediaVideo(media=video, caption=text, parse_mode="HTML")
    try:
        await callback.message.edit_media(media=media, reply_markup=get_role_menu(callback.from_user.id))
    except TelegramBadRequest:
        try:
            await callback.message.delete()
        except Exception:
            pass
        await callback.message.answer_video(video=video, caption=text,
                                            reply_markup=get_role_menu(callback.from_user.id),
                                            parse_mode="HTML")
    await state.set_state(Form.waiting_for_role)


@dp.callback_query(F.data == "role_seller", Form.waiting_for_role)
async def choose_role_seller(callback: types.CallbackQuery, state: FSMContext):
    await state.update_data(role='seller')
    text = t(callback.from_user.id, "currency_choose")
    video = FSInputFile(DEAL_VIDEO)
    media = InputMediaVideo(media=video, caption=text, parse_mode="HTML")
    await callback.message.edit_media(media=media, reply_markup=get_currency_menu(callback.from_user.id))
    await state.set_state(Form.waiting_for_currency)


@dp.callback_query(F.data == "role_buyer", Form.waiting_for_role)
async def choose_role_buyer(callback: types.CallbackQuery, state: FSMContext):
    await state.update_data(role='buyer')
    text = t(callback.from_user.id, "currency_choose")
    video = FSInputFile(DEAL_VIDEO)
    media = InputMediaVideo(media=video, caption=text, parse_mode="HTML")
    await callback.message.edit_media(media=media, reply_markup=get_currency_menu(callback.from_user.id))
    await state.set_state(Form.waiting_for_currency)


@dp.callback_query(F.data == "back_to_role")
async def back_to_role(callback: types.CallbackQuery, state: FSMContext):
    text = t(callback.from_user.id, "choose_role")
    video = FSInputFile(DEAL_VIDEO)
    media = InputMediaVideo(media=video, caption=text, parse_mode="HTML")
    await callback.message.edit_media(media=media, reply_markup=get_role_menu(callback.from_user.id))
    await state.set_state(Form.waiting_for_role)


@dp.callback_query(F.data == "back_to_currency")
async def back_to_currency(callback: types.CallbackQuery, state: FSMContext):
    text = t(callback.from_user.id, "currency_choose")
    video = FSInputFile(DEAL_VIDEO)
    media = InputMediaVideo(media=video, caption=text, parse_mode="HTML")
    await callback.message.edit_media(media=media, reply_markup=get_currency_menu(callback.from_user.id))
    await state.set_state(Form.waiting_for_currency)


@dp.callback_query(F.data == "set_cur_CARD", Form.waiting_for_currency)
async def process_card_currency(callback: types.CallbackQuery, state: FSMContext):
    text = t(callback.from_user.id, "card_currency_choose")
    await callback.message.edit_caption(caption=text, reply_markup=get_card_currency_menu(callback.from_user.id),
                                        parse_mode="HTML")
    await state.set_state(Form.waiting_for_card_currency)


@dp.callback_query(F.data.startswith("set_cur_"), Form.waiting_for_card_currency)
async def process_specific_card_currency(callback: types.CallbackQuery, state: FSMContext):
    currency = callback.data.split("_")[2]
    user_id = callback.from_user.id

    await state.update_data(currency=currency)
    label = t(user_id, "offer_currency").get(currency, currency)
    text = f"{em('card')} {t(user_id, 'enter_amount')} {label}:"

    try:
        await callback.message.edit_caption(caption=text, reply_markup=get_back_menu(user_id, "back_to_currency"),
                                            parse_mode="HTML")
    except TelegramBadRequest as e:
        logging.error(f"process_specific_card_currency HTML error: {e}")
        await callback.message.edit_caption(caption=re.sub(r"<[^>]+>", "", text),
                                            reply_markup=get_back_menu(user_id, "back_to_currency"))
    await state.set_state(Form.waiting_for_deal_amount)


@dp.callback_query(F.data.startswith("set_cur_"), Form.waiting_for_currency)
async def process_currency_choice(callback: types.CallbackQuery, state: FSMContext):
    currency = callback.data.split("_")[2]
    if currency == "CARD":
        return

    user_id = callback.from_user.id

    await state.update_data(currency=currency)
    label = t(user_id, "offer_currency").get(currency, currency)
    text = f"{em('money')} {t(user_id, 'enter_amount')} {label}:"

    try:
        await callback.message.edit_caption(caption=text, reply_markup=get_back_menu(user_id, "back_to_currency"),
                                            parse_mode="HTML")
    except TelegramBadRequest as e:
        logging.error(f"process_currency_choice HTML error: {e}")
        await callback.message.edit_caption(caption=re.sub(r"<[^>]+>", "", text),
                                            reply_markup=get_back_menu(user_id, "back_to_currency"))
    await state.set_state(Form.waiting_for_deal_amount)


@dp.message(Form.waiting_for_deal_amount)
async def process_deal_amount(message: types.Message, state: FSMContext):
    try:
        amount = float((message.text or "").replace(',', '.'))
    except (ValueError, AttributeError):
        await message.answer(t(message.from_user.id, "enter_number"), parse_mode="HTML")
        return
    if not math.isfinite(amount) or amount <= 0:
        await message.answer(t(message.from_user.id, "enter_number"), parse_mode="HTML")
        return

    data = await state.get_data()
    currency = data.get('currency')
    await state.update_data(amount=amount)
    cur_sym = CURRENCY_SYMBOLS.get(currency, currency)
    await message.answer(f"{t(message.from_user.id, 'ask_amount')} {amount} {cur_sym}?",
                         reply_markup=get_back_menu(message.from_user.id), parse_mode="HTML")
    await state.set_state(Form.waiting_for_deal_desc)


@dp.message(Form.waiting_for_deal_desc)
async def process_deal_desc(message: types.Message, state: FSMContext):
    description = (message.text or "").strip()
    if not description or len(description) > 500:
        await message.answer("Описание должно содержать от 1 до 500 символов.")
        return
    data = await state.get_data()
    amount = data.get('amount')
    currency = data.get('currency')
    role = data.get('role', 'seller')
    if not amount or not currency or role not in ("seller", "buyer"):
        await message.answer("Данные сделки потеряны. Начните создание сделки заново.")
        await state.clear()
        return
    deal_code = generate_deal_code()
    while db_get_deal(deal_code):
        deal_code = generate_deal_code()
    creator_id = message.from_user.id
    creator_username = message.from_user.username or message.from_user.first_name

    seller_username = creator_username if role == 'seller' else ''
    buyer_username = creator_username if role == 'buyer' else ''

    db_save_deal(deal_code, creator_id, creator_username, amount, currency, description, role,
                 item_link='', seller_username=seller_username, buyer_username=buyer_username)

    bot_info = await bot.get_me()
    deal_link = f"https://t.me/{bot_info.username}?start={deal_code}"
    share_text = "По этой ссылке можно перейти на сделку со мной 🤝"
    share_url = f"https://t.me/share/url?url={quote(deal_link)}&text={quote(share_text)}"
    cur_sym = CURRENCY_SYMBOLS.get(currency, currency)
    text = (
        f"{t(message.from_user.id, 'deal_created')}\n\n"
        f"{t(message.from_user.id, 'deal_code')} #{deal_code}\n"
        f"{t(message.from_user.id, 'deal_sum')} {amount} {cur_sym}\n"
        f"{t(message.from_user.id, 'deal_desc')} {html.escape(description)}\n\n"
        f"{t(message.from_user.id, 'deal_link')}\n<code>{deal_link}</code>\n\n"
        f"{t(message.from_user.id, 'deal_send_link')}"
    )
    builder = InlineKeyboardBuilder()
    builder.row(InlineKeyboardButton(text=t(message.from_user.id, "btn_share"), url=share_url, style="success",
                                     icon_custom_emoji_id=BTN_ICONS.get("share")))
    builder.row(InlineKeyboardButton(text=t(message.from_user.id, "btn_cancel"), callback_data=f"cancel_deal_{deal_code}",
                                     style="danger", icon_custom_emoji_id=BTN_ICONS.get("cancel")))
    video = FSInputFile(MAIN_VIDEO)
    await message.answer_video(video=video, caption=text, reply_markup=builder.as_markup(), parse_mode="HTML")
    await state.clear()


@dp.callback_query(F.data.startswith("cancel_deal_"))
async def cancel_deal(callback: types.CallbackQuery, state: FSMContext):
    deal_id = callback.data.split("_")[2]
    d = db_get_deal_full(deal_id)
    if d and callback.from_user.id != d["creator_id"]:
        await callback.answer("Отменить сделку может только её создатель.", show_alert=True)
        return
    db_delete_deal(deal_id)
    await state.clear()
    await callback.answer(t(callback.from_user.id, "deal_cancelled"), show_alert=True)
    await back_to_menu(callback, None)


@dp.callback_query(F.data == "profile")
async def profile_callback(callback: types.CallbackQuery):
    user_id = callback.from_user.id
    stats = db_get_stats(user_id)
    rating_int = max(0, min(5, int(round(stats['rating'] or 0))))
    stars = em('star') * rating_int + em('star_plain') * (5 - rating_int)
    balance_dict = db_get_balance(user_id)
    balance_str = format_balance(balance_dict)
    text = (
        f"{t(user_id, 'profile_title')}\n\n"
        f"{t(user_id, 'profile_balance')} {balance_str}\n\n"
        f"{t(user_id, 'profile_deals')} {stats['deals']}\n\n"
        f"{t(user_id, 'profile_level')}\n"
        f"{t(user_id, 'profile_rating')} {stars} {stats['rating']}/5 ({stats['rating_count']})"
    )
    builder = InlineKeyboardBuilder()
    builder.row(InlineKeyboardButton(text=t(user_id, "btn_withdraw"), callback_data="withdraw", style="success",
                                     icon_custom_emoji_id=BTN_ICONS.get("withdraw")))
    builder.row(InlineKeyboardButton(text=t(user_id, "btn_back"), callback_data="back_to_menu", style="danger",
                                     icon_custom_emoji_id=BTN_ICONS.get("back")))
    video = FSInputFile(MAIN_VIDEO)
    try:
        await callback.message.delete()
    except Exception:
        pass
    try:
        await callback.message.answer_video(video=video, caption=text, reply_markup=builder.as_markup(),
                                            parse_mode="HTML")
    except TelegramBadRequest as e:
        logging.error(f"profile_callback HTML error: {e}")
        await callback.message.answer_video(video=video, caption=re.sub(r"<[^>]+>", "", text),
                                            reply_markup=builder.as_markup())


@dp.callback_query(F.data == "withdraw")
async def withdraw_callback(callback: types.CallbackQuery):
    stats = db_get_stats(callback.from_user.id)
    deals_count = stats['deals']
    if deals_count == 0:
        await callback.answer(t(callback.from_user.id, "withdraw_no_deals"), show_alert=True)
    elif deals_count == 1:
        await callback.answer(t(callback.from_user.id, "withdraw_one_deal"), show_alert=True)
    else:
        await callback.answer(t(callback.from_user.id, "withdraw_unavailable"), show_alert=True)


@dp.callback_query(F.data == "referrals")
async def referrals_callback(callback: types.CallbackQuery):
    bot_info = await bot.get_me()
    ref_link = f"https://t.me/{bot_info.username}?start=ref_{callback.from_user.id}"
    text = (
        f"{t(callback.from_user.id, 'referral_title')}\n\n"
        f"{t(callback.from_user.id, 'referral_desc')}\n\n"
        f"{t(callback.from_user.id, 'referral_link')}\n<code>{ref_link}</code>"
    )
    builder = InlineKeyboardBuilder()
    builder.row(InlineKeyboardButton(text=t(callback.from_user.id, "btn_back"), callback_data="back_to_menu",
                                     style="danger", icon_custom_emoji_id=BTN_ICONS.get("back")))
    video = FSInputFile(MAIN_VIDEO)
    try:
        await callback.message.delete()
    except Exception:
        pass
    try:
        await callback.message.answer_video(video=video, caption=text, reply_markup=builder.as_markup(),
                                            parse_mode="HTML")
    except TelegramBadRequest as e:
        logging.error(f"referrals_callback HTML error: {e}")
        await callback.message.answer_video(video=video, caption=re.sub(r"<[^>]+>", "", text),
                                            reply_markup=builder.as_markup())


@dp.callback_query(F.data == "deal_history")
async def deal_history_callback(callback: types.CallbackQuery):
    text = (
        f"<b>История сделок</b>\n\n"
        f"У вас пока нет завершенных сделок."
    )
    builder = InlineKeyboardBuilder()
    builder.row(InlineKeyboardButton(text="Вернуться в меню", callback_data="back_to_menu", style="danger",
                                     icon_custom_emoji_id=BTN_ICONS.get("back")))
    await callback.message.edit_text(text, reply_markup=builder.as_markup(), parse_mode="HTML")


@dp.callback_query(F.data == "back_to_menu")
async def back_to_menu(callback: types.CallbackQuery, state: FSMContext = None):
    if state:
        try:
            await state.clear()
        except Exception:
            pass
    text = t(callback.from_user.id, "main_menu_title")
    video = FSInputFile(MAIN_VIDEO)
    media = InputMediaVideo(media=video, caption=text, parse_mode="HTML")
    try:
        await callback.message.edit_media(media=media, reply_markup=get_main_menu(callback.from_user.id))
    except Exception:
        try:
            await callback.message.delete()
        except Exception:
            pass
        await callback.message.answer_video(video=video, caption=text,
                                            reply_markup=get_main_menu(callback.from_user.id), parse_mode="HTML")


async def main():
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())