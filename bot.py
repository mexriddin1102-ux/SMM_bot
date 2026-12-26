import asyncio
import copy
import html
import inspect
import hashlib
import hmac
import json
import math
import logging
import os
import random
import re
import shutil
import sqlite3
import unicodedata
import tempfile
import time as _tm
import time
from datetime import datetime, timedelta, timezone
from urllib.parse import urlparse, quote, parse_qsl

import aiohttp
from aiohttp import web
from dotenv import load_dotenv
from aiogram import BaseMiddleware, Bot, Dispatcher, F, types
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.client.session.middlewares.base import BaseRequestMiddleware
from aiogram.exceptions import TelegramBadRequest, TelegramConflictError, TelegramNetworkError, TelegramUnauthorizedError
from aiogram.filters import CommandStart, Command, CommandObject, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import WebAppInfo
from aiogram.types import (
    ReplyKeyboardMarkup, KeyboardButton, InlineKeyboardMarkup,
    InlineKeyboardButton, BotCommand, FSInputFile, BufferedInputFile,
)

# ===================== CONFIG =====================
load_dotenv()
# Qiymatlar .env dan olinadi; .env bo'lmasa quyidagi standart qiymatlar ishlatiladi.
# Bot tokeni to'g'ridan-to'g'ri koddan olinadi (.env dagi eski qiymat ta'sir qilmaydi)
BOT_TOKEN = os.getenv("BOT_TOKEN", "")
OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY", "")
OPENROUTER_MODEL = os.getenv("OPENROUTER_MODEL", "openai/gpt-4o-mini")
ADMIN_ID = int(os.getenv("ADMIN_ID", "0"))
ORDER_CHANNEL = os.getenv("ORDER_CHANNEL", "")          # SMM buyurtmalar kanali: @kanal_nomi yoki -100...
CONTACT_CHANNEL = os.getenv("CONTACT_CHANNEL", "") or ORDER_CHANNEL  # "Admin bilan bog'lanish" xabarlari kanali
CARD_NUMBER = os.getenv("CARD_NUMBER", "")
_VOLUME = os.getenv("RAILWAY_VOLUME_MOUNT_PATH", "")   # Railway Volume (doimiy disk) ulangan bo'lsa, Railway o'zi qo'yadi
DB_PATH = os.getenv("DB_PATH") or (os.path.join(_VOLUME, "supreme_bot.db") if _VOLUME else "supreme_bot.db")
CLICK_PROVIDER_TOKEN = os.getenv("CLICK_PROVIDER_TOKEN", "")      # BotFather -> Payments -> CLICK dan olingan token
CLICK_MIN = int(os.getenv("CLICK_MIN", "1000"))                  # minimal summa (so'm)
CLICK_MAX = int(os.getenv("CLICK_MAX", "5000000"))               # maksimal summa (so'm)
SMM_API_URL = os.getenv("SMM_API_URL", "https://uzbek-seen.uz/api/v2")                         # SMM-panel API manzili, masalan: https://sayt.com/api/v2
SMM_API_KEY = os.getenv("SMM_API_KEY", "")
# Virtual raqamlar (Uzbek Seen num_api_v2)
NUM_API_URL = os.getenv("NUM_API_URL", "https://uzbek-seen.uz/num_api_v2/")
NUM_API_KEY = os.getenv("NUM_API_KEY", "")
NUM_MARKUP_MIN = int(os.getenv("NUM_MARKUP_MIN", "300"))     # ustama: kamida (so'm)
NUM_MARKUP_MAX = int(os.getenv("NUM_MARKUP_MAX", "1000"))    # ustama: ko'pi bilan (so'm)
NUM_MARKUP_PCT = int(os.getenv("NUM_MARKUP_PCT", "15"))      # ustama: provayder narxining foizi
DONAT_API_URL = os.getenv("DONAT_API_URL", "https://uzbek-seen.uz/api/v3")      # Stars / Premium / Donat API
DONAT_API_KEY = os.getenv("DONAT_API_KEY", "")
DONAT_MARKUP_PCT = int(os.getenv("DONAT_MARKUP_PCT", "10"))                     # donat ustamasi (%)
DONAT_MARKUP_MIN = int(os.getenv("DONAT_MARKUP_MIN", "1000"))                   # donat ustamasi kamida (so'm)
DONAT_LOW_BALANCE = int(os.getenv("DONAT_LOW_BALANCE", "100000"))               # provayder balansi shundan kam bo'lsa ogohlantiradi
HAMYON_URL = os.getenv("HAMYON_URL", "https://hamyon-api.uz")
HAMYON_SHOP_ID = os.getenv("HAMYON_SHOP_ID", "")
HAMYON_SHOP_KEY = os.getenv("HAMYON_SHOP_KEY", "")
HAMYON_MIN = int(os.getenv("HAMYON_MIN", "1000"))
HAMYON_MAX = int(os.getenv("HAMYON_MAX", "5000000"))
PROMO_STICKER = os.getenv("PROMO_STICKER", "")             # promokod e'loni uchun animatsiyali stiker file_id (ixtiyoriy)
WELCOME_STICKER = os.getenv("WELCOME_STICKER", "")   # animatsiyali stiker file_id (ixtiyoriy)
BANNER_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "banner.jpg")
REFERRAL_IMG = os.path.join(os.path.dirname(os.path.abspath(__file__)), "referral.jpg")
REFERRAL_FILE_ID = None
BANNER_FILE_ID = None  # birinchi yuborishdan keyin saqlanadi (tezroq ishlashi uchun)
VALID_PROMOCODE = os.getenv("VALID_PROMOCODE", "aiyordamchibor").strip().lower()
PROMOCODE_REWARD = int(os.getenv("PROMOCODE_REWARD", "1000"))
REFERRAL_BONUS = int(os.getenv("REFERRAL_BONUS", "300"))
GAME_WIN_REWARD_TIYIN = int(os.getenv("GAME_WIN_REWARD_TIYIN", "2000"))  # 2000 tiyin = 20 so'm (har g'alabaga)
GAME_DAILY_LIMIT = int(os.getenv("GAME_DAILY_LIMIT", "50"))           # kuniga nechta g'alabaga bonus (0 = cheksiz)
PREMIUM_DISCOUNT = int(os.getenv("PREMIUM_DISCOUNT", "100"))           # Telegram narxidan necha so'm arzon
PREMIUM_MARKUP = int(os.getenv("PREMIUM_MARKUP", "10000"))             # ustama (so'm)
PREMIUM_DISABLED_MONTHS = {int(x) for x in os.getenv("PREMIUM_DISABLED_MONTHS", "").split(",") if x.strip().isdigit()}  # hozircha ishlamaydigan muddatlar
# Ko'rinmas hikoya (tashqi API orqali, ochiq akkauntlar uchun). {username} o'rniga akkaunt nomi qo'yiladi.
STORY_API_URL = os.getenv("STORY_API_URL", "https://instagram-scraper-stable-api.p.rapidapi.com/get_ig_user_stories.php")
STORY_API_KEY = os.getenv("STORY_API_KEY", "")
STORY_API_KEY_HEADER = os.getenv("STORY_API_KEY_HEADER", "x-rapidapi-key")
STORY_API_HOST = os.getenv("STORY_API_HOST", "instagram-scraper-stable-api.p.rapidapi.com")
STORY_API_METHOD = os.getenv("STORY_API_METHOD", "POST").upper()      # POST (form-data) yoki GET
STORY_API_FIELD = os.getenv("STORY_API_FIELD", "username_or_url")     # form maydoni nomi
STORY_DAILY_LIMIT = int(os.getenv("STORY_DAILY_LIMIT", "3"))  # bepul, shuning uchun kuniga so'rovlar chegarasi (0 = cheksiz)
STORY_MAX_ITEMS = int(os.getenv("STORY_MAX_ITEMS", "10"))
logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")

if not BOT_TOKEN:
    raise RuntimeError("BOT_TOKEN topilmadi. .env faylga BOT_TOKEN=... deb yozing.")

bot = Bot(BOT_TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
dp = Dispatcher()
http_session: aiohttp.ClientSession | None = None


def chat_target(value: str):
    """'@kanal' yoki '-1001234567890' ni to'g'ri turga o'giradi."""
    value = (value or "").strip()
    if value.lstrip("-").isdigit():
        return int(value)
    return value


def fmt(n: int) -> str:
    return f"{int(n):,}".replace(",", " ")


UZ_TZ = timezone(timedelta(hours=5))  # Toshkent vaqti


def now_uz() -> str:
    return datetime.now(UZ_TZ).strftime("%d.%m.%Y %H:%M")


# ===================== ANIMATSIYALI (CUSTOM) EMOJI =====================
# Admin botga animatsiyali emoji yuborsa, bot ularning ID sini emoji_ids.json ga saqlaydi.
# Shundan keyin botning HAMMA xabarlaridagi mos emojilar avtomatik animatsiyali emojiga almashadi.
EMOJI_FILE = os.path.join(_VOLUME or os.path.dirname(os.path.abspath(__file__)), "emoji_ids.json")
if _VOLUME and not os.path.exists(EMOJI_FILE):
    _bundled = os.path.join(os.path.dirname(os.path.abspath(__file__)), "emoji_ids.json")
    if os.path.exists(_bundled):
        try:
            shutil.copyfile(_bundled, EMOJI_FILE)
        except OSError:
            pass
EMOJI_IDS: dict = {}      # {"✨": "5368324170671202286", ...}
BTN_ICON_OK = True       # tugma ikonkalari (icon_custom_emoji_id) rad etilsa, avtomatik o'chadi
EMOJI_OK = True           # Telegram rad etsa, avtomatik o'chadi (oddiy emojiga qaytadi)
EMOJI_OFF_UNTIL = 0.0     # emoji vaqtincha o'chirilgan bo'lsa, shu vaqtgacha (keyin o'zi qayta yoqiladi)
EMOJI_RETRY_SEC = int(os.getenv("EMOJI_RETRY_SEC", "1800"))
# Faqat shu so'zlar xatoda bo'lsa, animatsiyali emoji rad etilgan deb hisoblaymiz (boshqa xatolar emojini o'chirmaydi)
_EMOJI_ERR_WORDS = ("document_invalid", "custom emoji", "custom_emoji", "emoji", "entities", "entity")
_FE0F = "\ufe0f"
_EMOJI_RE = None
_TAG_RE = re.compile(r"(<[^>]*>)")


def _base(ch: str) -> str:
    return ch.replace(_FE0F, "")


EMOJI_DROPPED: list = []   # yuklashda tashlab yuborilgan noto'g'ri kalitlar (masalan «—»)


def _is_emoji_key(k: str) -> bool:
    """Kalit haqiqiy emoji bo'lishi kerak. «—», «•», harf yoki raqam emoji emas: ularni almashtirsa, Telegram rad etadi."""
    if not k or len(k) > 16:
        return False
    if "\u20e3" not in k and any(c.isascii() and c.isalnum() for c in k):
        return False
    return any(unicodedata.category(c) == "So" or ord(c) >= 0x1F000 or c == "\u20e3" for c in k)


NOCE = "\u2060"   # ko'rinmas belgi: emoji oldiga qo'yilsa, u oddiy emoji bo'lib qoladi (animatsiyali emojiga almashtirilmaydi)


def rebuild_emoji_re():
    global _EMOJI_RE
    keys = sorted(EMOJI_IDS, key=len, reverse=True)
    _EMOJI_RE = re.compile("(?<!" + NOCE + ")(" + "|".join(re.escape(k) for k in keys) + ")" + _FE0F + "?") if keys else None


def load_emoji_ids():
    global EMOJI_IDS
    try:
        with open(EMOJI_FILE, encoding="utf-8") as f:
            raw_ids = {_base(k): str(v) for k, v in json.load(f).items()}
        EMOJI_IDS = {k: v for k, v in raw_ids.items() if _is_emoji_key(k)}
        EMOJI_DROPPED[:] = [k for k in raw_ids if k not in EMOJI_IDS]
        if EMOJI_DROPPED:
            logging.warning("emoji_ids.json dagi noto'g'ri kalitlar tashlandi: %s", EMOJI_DROPPED)
    except FileNotFoundError:
        EMOJI_IDS = {}
    except Exception:
        logging.warning("emoji_ids.json o'qilmadi", exc_info=True)
        EMOJI_IDS = {}
    rebuild_emoji_re()
    if EMOJI_DROPPED:
        try:
            save_emoji_ids()
        except OSError:
            logging.warning("emoji_ids.json ni tozalab yozib bo'lmadi", exc_info=True)


def save_emoji_ids():
    with open(EMOJI_FILE, "w", encoding="utf-8") as f:
        json.dump(EMOJI_IDS, f, ensure_ascii=False, indent=2)
    rebuild_emoji_re()


def _has_icons(rm) -> bool:
    rows = getattr(rm, "inline_keyboard", None) or getattr(rm, "keyboard", None) or []
    return any(getattr(b, "icon_custom_emoji_id", None) for row in rows for b in row)


def _strip_icons(rm):
    """Tugma ikonkalarini olib tashlab, emojini matnga qaytaradi."""
    rev = {v: k for k, v in EMOJI_IDS.items()}

    def fix(b):
        icon = getattr(b, "icon_custom_emoji_id", None)
        if not icon:
            return b
        return b.model_copy(update={"text": f"{rev.get(icon, '')} {b.text}".strip(), "icon_custom_emoji_id": None})

    if hasattr(rm, "inline_keyboard"):
        return rm.model_copy(update={"inline_keyboard": [[fix(b) for b in row] for row in rm.inline_keyboard]})
    return rm.model_copy(update={"keyboard": [[fix(b) for b in row] for row in rm.keyboard]})


def apply_custom_emoji(text: str) -> str:
    if not _EMOJI_RE or "<tg-emoji" in text:
        return text
    parts = _TAG_RE.split(text)  # toq indekslar = HTML teglar
    for i in range(0, len(parts), 2):
        if parts[i]:
            parts[i] = _EMOJI_RE.sub(
                lambda m: f'<tg-emoji emoji-id="{EMOJI_IDS[_base(m.group(1))]}">{m.group(0)}</tg-emoji>',
                parts[i],
            )
    return "".join(parts)


def _emoji_active() -> bool:
    """Emoji o'chirilgan bo'lsa, belgilangan vaqt o'tgach o'zi qayta yoqiladi."""
    global EMOJI_OK, BTN_ICON_OK
    if (not EMOJI_OK or not BTN_ICON_OK) and EMOJI_OFF_UNTIL and _tm.time() >= EMOJI_OFF_UNTIL:
        EMOJI_OK = BTN_ICON_OK = True
    return EMOJI_OK


async def _notify_emoji_off(err: str):
    if not ADMIN_ID:
        return
    try:
        await bot.send_message(ADMIN_ID, f"⚠️ Animatsiyali emoji vaqtincha o‘chirildi ({EMOJI_RETRY_SEC // 60} daqiqaga).\n"
                                         f"Sabab: <code>{html.escape(err[:250])}</code>\nDarhol yoqish: /emojion")
    except Exception:
        pass


class CustomEmojiMiddleware(BaseRequestMiddleware):
    """HTML formatdagi barcha xabarlarda oddiy emojilarni animatsiyali emojiga almashtiradi."""

    async def __call__(self, make_request, bot, method):
        global EMOJI_OK, BTN_ICON_OK, EMOJI_OFF_UNTIL
        originals = {}
        if _emoji_active() and _EMOJI_RE:
            pm = getattr(method, "parse_mode", None)
            html_mode = pm is not None and (not isinstance(pm, str) or pm.upper() == "HTML")
            if html_mode:
                for attr in ("text", "caption"):
                    val = getattr(method, attr, None)
                    if isinstance(val, str) and val:
                        new = apply_custom_emoji(val)
                        if new != val:
                            originals[attr] = val
                            setattr(method, attr, new)
        try:
            return await make_request(bot, method)
        except TelegramBadRequest as e:
            rm = getattr(method, "reply_markup", None)
            icons = rm is not None and _has_icons(rm)
            if not originals and not icons:
                raise
            err = str(e)
            emoji_err = any(w in err.lower() for w in _EMOJI_ERR_WORDS)
            # oddiy ko'rinishda qayta yuboramiz
            for attr, val in originals.items():
                setattr(method, attr, val)
            if icons:
                method.reply_markup = _strip_icons(rm)
            result = await make_request(bot, method)
            if emoji_err:
                # emoji/ikonka rad etildi: vaqtincha o'chiramiz (keyin o'zi qaytadi), adminga bir marta xabar
                was_on = EMOJI_OK and BTN_ICON_OK
                if originals:
                    EMOJI_OK = False
                if icons:
                    BTN_ICON_OK = False
                EMOJI_OFF_UNTIL = _tm.time() + EMOJI_RETRY_SEC
                logging.warning("Animatsiyali emoji/tugma ikonkasi rad etildi: %s", err[:300])
                if was_on:
                    asyncio.create_task(_notify_emoji_off(err))
            else:
                logging.warning("Xabar emojisiz qayta yuborildi (emojiga aloqasiz xato): %s", err[:300])
            return result

load_emoji_ids()
bot.session.middleware(CustomEmojiMiddleware())


# ===================== DATABASE =====================
conn = sqlite3.connect(DB_PATH, check_same_thread=False, timeout=30)
conn.row_factory = sqlite3.Row
conn.execute("PRAGMA journal_mode=WAL")
conn.execute("PRAGMA busy_timeout=30000")

conn.execute('''CREATE TABLE IF NOT EXISTS users (
    user_id INTEGER PRIMARY KEY,
    username TEXT,
    full_name TEXT,
    balance INTEGER NOT NULL DEFAULT 0,
    last_reset TEXT,
    referred_by INTEGER,
    total_referred INTEGER NOT NULL DEFAULT 0,
    promocode_used INTEGER NOT NULL DEFAULT 0,
    joined_date TEXT
)''')
conn.execute('''CREATE TABLE IF NOT EXISTS orders (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    service_key TEXT NOT NULL,
    service_name TEXT NOT NULL,
    amount INTEGER NOT NULL,
    link TEXT NOT NULL,
    price INTEGER NOT NULL,
    status TEXT NOT NULL DEFAULT 'pending',
    created_at TEXT NOT NULL
)''')
conn.execute('''CREATE TABLE IF NOT EXISTS topups (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    amount INTEGER NOT NULL,
    photo_file_id TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'pending',
    created_at TEXT NOT NULL
)''')
conn.execute('''CREATE TABLE IF NOT EXISTS promocodes (
    code TEXT PRIMARY KEY,
    reward INTEGER NOT NULL,
    active INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL
)''')
conn.execute('''CREATE TABLE IF NOT EXISTS promo_uses (
    code TEXT NOT NULL,
    user_id INTEGER NOT NULL,
    used_at TEXT NOT NULL,
    PRIMARY KEY (code, user_id)
)''')
conn.execute('''CREATE TABLE IF NOT EXISTS appeals (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    text TEXT,
    created_at TEXT NOT NULL
)''')
conn.execute('''CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
)''')


def _ensure_column(table: str, col: str, ddl: str):
    cols = {r["name"] for r in conn.execute(f"PRAGMA table_info({table})")}
    if col not in cols:
        conn.execute(f"ALTER TABLE {table} ADD COLUMN {col} {ddl}")


_ensure_column("users", "game_tiyin", "INTEGER NOT NULL DEFAULT 0")
_ensure_column("users", "game_day", "TEXT")
_ensure_column("users", "game_wins", "INTEGER NOT NULL DEFAULT 0")
_ensure_column("orders", "provider_order_id", "TEXT")
_ensure_column("orders", "provider_cost", "INTEGER")
conn.commit()


def user_exists(user_id: int) -> bool:
    return conn.execute("SELECT 1 FROM users WHERE user_id=?", (user_id,)).fetchone() is not None


def ensure_user(user_id: int, username: str = "", full_name: str = "") -> int:
    today = datetime.now().strftime("%Y-%m-%d")
    with conn:
        conn.execute(
            "INSERT OR IGNORE INTO users(user_id, username, full_name, balance, last_reset, joined_date) VALUES(?,?,?,0,?,?)",
            (user_id, username or "", full_name or "", today, today),
        )
        conn.execute("UPDATE users SET username=?, full_name=? WHERE user_id=?",
                     (username or "", full_name or "", user_id))
        row = conn.execute("SELECT balance FROM users WHERE user_id=?", (user_id,)).fetchone()
        return int(row["balance"] if row else 0)


def get_balance(user_id: int) -> int:
    row = conn.execute("SELECT balance FROM users WHERE user_id=?", (user_id,)).fetchone()
    return int(row["balance"] if row else 0)


def add_balance(user_id: int, amount: int) -> None:
    if amount <= 0:
        raise ValueError("Miqdor musbat bo‘lishi kerak")
    with conn:
        conn.execute("UPDATE users SET balance=balance+? WHERE user_id=?", (amount, user_id))


def deduct_balance_if_sufficient(user_id: int, amount: int) -> bool:
    """Faqat mablag' yetarli bo'lsa, atomik ravishda yechadi."""
    if amount <= 0:
        return False
    with conn:
        cur = conn.execute(
            "UPDATE users SET balance=balance-? WHERE user_id=? AND balance>=?",
            (amount, user_id, amount),
        )
        return cur.rowcount == 1


def get_setting(key: str, default=None):
    row = conn.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
    return row["value"] if row else default


def set_setting(key: str, value) -> None:
    with conn:
        conn.execute(
            "INSERT INTO settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
            (key, str(value)),
        )


def game_reward_text(user_id: int) -> str:
    """O'yinda g'alaba uchun bonus beradi (standart: 20 so'm) va xabarga qo'shiladigan qatorni qaytaradi."""
    if GAME_WIN_REWARD_TIYIN <= 0:
        return ""
    today = datetime.now(UZ_TZ).strftime("%Y-%m-%d")
    converted = 0
    with conn:
        row = conn.execute("SELECT game_tiyin, game_day, game_wins FROM users WHERE user_id=?", (user_id,)).fetchone()
        if not row:
            return ""
        wins = row["game_wins"] if row["game_day"] == today else 0
        if GAME_DAILY_LIMIT and wins >= GAME_DAILY_LIMIT:
            return "\n\nℹ️ Bugungi o‘yin bonusi limiti tugadi. Ertaga yana davom eting!"
        total = row["game_tiyin"] + GAME_WIN_REWARD_TIYIN
        converted, rest = divmod(total, 100)
        conn.execute(
            "UPDATE users SET game_tiyin=?, game_day=?, game_wins=?, balance=balance+? WHERE user_id=?",
            (rest, today, wins + 1, converted, user_id),
        )
    _r = GAME_WIN_REWARD_TIYIN / 100
    _rtxt = fmt(int(_r)) if GAME_WIN_REWARD_TIYIN % 100 == 0 else f"{_r:.2f}"
    line = f"\n\n🎁 Bonus: +{_rtxt} so‘m"
    if converted:
        line += f"\n💰 Balansga {converted} so‘m qo‘shildi!"
    else:
        line += f" (to‘plangan: {rest / 100:.2f} so‘m)"
    return line


# ===================== CONSTANTS =====================
BTN_AI = "✨ AI Suhbatdosh"
BTN_TEXT = "📝 Matn va Tarjima"
BTN_ASSIST = "⚡️ Smart Asistent"
BTN_IMG = "🎨 Rasm generatori"
BTN_SMM = "📱 SMM Xizmatlari"
BTN_BAL = "💳 Balans va Pul ishlash"
BTN_GAMES = "🎮 Mini O'yinlar"
BTN_PROMO = "🎁 Promokod"
BTN_CONTACT = "📩 Admin bilan bog'lanish"
BTN_ADMIN = "⚙️ Admin Panel"
BTN_HOME = "🔙 Bosh Menyu"
BTN_PREMIUM = "⭐ Telegram Premium"
BTN_STORY = "👻 Ko‘rinmas hikoya"
BTN_APPS = "📲 Ilovalar"
BTN_DLGAMES = "📥 O‘yinlar"
BTN_BACK = "⬅️ Ortga"
BTN_NEWCHAT = "🧹 Yangi suhbat"
BTN_AISEC = "🤖 Sun‘iy intellekt"
BTN_PAGE2 = "➡️ 2-bo‘limga o‘tish"
BTN_PAGE1 = "⬅️ 1-bo‘limga qaytish"
BTN_PRANK = "😈 Prank"
BTN_STARS = "⭐ Telegram Stars"
BTN_NUMBERS = "📞 Raqam olish"
BTN_IG, BTN_TG, BTN_YT = "📸 Instagram", "✈️ Telegram", "🔴 YouTube"
BTN_TT = "🎵 TikTok"
BTN_FREE = "🎁 Bepul sinov"
BTN_DONAT = "🎮 O‘yin donati"
FREE_TRIAL_PER_DAY = int(os.getenv("FREE_TRIAL_PER_DAY", "3"))  # kuniga nechta bepul buyurtma
LEGACY_BUTTONS = {"✨ AI Suhbatdosh", "📝 Matn va Tarjima", "⚡️ Smart Asistent", "🎨 Rasm generatori", "📱 SMM Xizmatlari",
                  "💳 Balans va Pul ishlash", "🎮 Mini O'yinlar", "📩 Admin bilan bog'lanish", "⚙️ Admin Panel",
                  "⭐ Telegram Premium", "👻 Ko‘rinmas hikoya"}

MAIN_MENU_TEXTS = {
    BTN_AI, BTN_TEXT, BTN_ASSIST, BTN_IMG, BTN_SMM, BTN_BAL,
    BTN_GAMES, BTN_PROMO, BTN_CONTACT, BTN_ADMIN, BTN_HOME, BTN_PREMIUM, BTN_STORY, BTN_APPS, BTN_DLGAMES, BTN_BACK, BTN_NEWCHAT, BTN_AISEC, BTN_PAGE2, BTN_PAGE1, BTN_PRANK, BTN_STARS, BTN_NUMBERS, BTN_TT, BTN_DONAT,
    BTN_IG, BTN_TG, BTN_YT,
}

# Xizmatlar uzbek-seen.uz provayderidagi haqiqiy xizmatlardan tanlangan.
# sid = provayderdagi xizmat raqami, rate = provayder narxi (so'm / 1000 ta). Sotuv narxi smm_price() da hisoblanadi.
SMM_SERVICES = {
    "tg_sub_cheap": {"network": "Telegram", "name": "👥 Obunachi — arzon (7 kun kafolat)", "sid": 1840, "rate": 1990, "price": 4890, "min": 10, "max": 1000000, "ex": "tg_profile"},
    "tg_sub_90": {"network": "Telegram", "name": "👥 Obunachi — 90 kun kafolat", "sid": 1843, "rate": 3490, "price": 5240, "min": 500, "max": 100000, "ex": "tg_profile"},
    "tg_sub_365": {"network": "Telegram", "name": "👥 Obunachi — 1 yil kafolat", "sid": 1797, "rate": 7999, "price": 11200, "min": 500, "max": 60049, "ex": "tg_profile"},
    "tg_sub_uz30": {"network": "Telegram", "name": "🇺🇿 O‘zbek obunachi — 30 kun", "sid": 1760, "rate": 13999, "price": 19600, "min": 50, "max": 35000, "ex": "tg_profile"},
    "tg_sub_uz90": {"network": "Telegram", "name": "🇺🇿 O‘zbek obunachi — 90 kun", "sid": 1762, "rate": 29999, "price": 39000, "min": 50, "max": 35000, "ex": "tg_profile"},
    "tg_sub_uzhq": {"network": "Telegram", "name": "🇺🇿 O‘zbek obunachi — 100% sifatli", "sid": 1030, "rate": 85000, "price": 106250, "min": 400, "max": 50000, "ex": "tg_profile"},
    "tg_prem_15": {"network": "Telegram", "name": "⭐ Premium obunachi — 15 kun", "sid": 1849, "rate": 32039, "price": 41660, "min": 500, "max": 50000, "ex": "tg_profile"},
    "tg_prem_30": {"network": "Telegram", "name": "⭐ Premium obunachi — 30 kun", "sid": 1724, "rate": 78890, "price": 98620, "min": 500, "max": 300000, "ex": "tg_profile"},
    "tg_bot_start": {"network": "Telegram", "name": "🤖 Botga START (obunachi)", "sid": 1452, "rate": 6000, "price": 8400, "min": 100, "max": 10000, "ex": "tg_bot"},
    "tg_views": {"network": "Telegram", "name": "👁 Post ko‘rishlar — arzon", "sid": 1753, "rate": 41, "price": 4890, "min": 50, "max": 10000000, "ex": "tg_post"},
    "tg_views_fast": {"network": "Telegram", "name": "⚡ Post ko‘rishlar — tezkor", "sid": 1825, "rate": 55, "price": 4890, "min": 10, "max": 1000000, "ex": "tg_post"},
    "tg_views_uz": {"network": "Telegram", "name": "🇺🇿 Post ko‘rishlar — O‘zbekiston", "sid": 1123, "rate": 805, "price": 4890, "min": 50, "max": 50000, "ex": "tg_post"},
    "tg_react_mix": {"network": "Telegram", "name": "🔥 Aralash reaksiyalar (tezkor)", "sid": 1845, "rate": 725, "price": 4890, "min": 10, "max": 1000000, "ex": "tg_post"},
    "tg_react_prem": {"network": "Telegram", "name": "🌟 Premium reaksiyalar", "sid": 7, "rate": 1449, "price": 4890, "min": 50, "max": 1000000, "ex": "tg_post"},
    "tg_react_like": {"network": "Telegram", "name": "👍 Layk reaksiyasi", "sid": 1023, "rate": 1449, "price": 4890, "min": 10, "max": 1000000, "ex": "tg_post"},
    "tg_shares": {"network": "Telegram", "name": "↗️ Post ulashishlar", "sid": 1047, "rate": 483, "price": 4890, "min": 10, "max": 1000000, "ex": "tg_post"},
    "tg_poll": {"network": "Telegram", "name": "📊 So‘rovnoma ovozlari", "sid": 1852, "rate": 1990, "price": 4890, "min": 1, "max": 50000, "ex": "tg_post"},
    "tg_story": {"network": "Telegram", "name": "📖 Hikoya ko‘rishlar", "sid": 1284, "rate": 1449, "price": 4890, "min": 10, "max": 5000, "ex": "tg_post"},
    "ig_followers_uz": {"network": "Instagram", "name": "🇺🇿 O‘zbek obunachi", "sid": 1850, "rate": 64990, "price": 81240, "min": 300, "max": 20000, "ex": "ig_profile"},
    "ig_like_cheap": {"network": "Instagram", "name": "💜 Layk — arzon", "sid": 1860, "rate": 3220, "price": 4890, "min": 10, "max": 1000000, "ex": "ig_post"},
    "ig_like_fast": {"network": "Instagram", "name": "💞 Layk — 30 kun kafolat", "sid": 1855, "rate": 3422, "price": 5140, "min": 10, "max": 1000000, "ex": "ig_post"},
    "ig_like_guar": {"network": "Instagram", "name": "💝 Layk — 90 kun kafolat", "sid": 1857, "rate": 3824, "price": 5740, "min": 10, "max": 1000000, "ex": "ig_post"},
    "ig_views": {"network": "Instagram", "name": "👁 Reels/video ko‘rishlar", "sid": 1848, "rate": 17, "price": 4890, "min": 100, "max": 100000000, "ex": "ig_post"},
    "ig_story": {"network": "Instagram", "name": "👀 Hikoya ko‘rishlar", "sid": 1846, "rate": 1353, "price": 4890, "min": 10, "max": 300000, "ex": "ig_profile"},
    "ig_reach": {"network": "Instagram", "name": "📈 Qamrov (oxvat)", "sid": 1750, "rate": 722, "price": 4890, "min": 10, "max": 1000000, "ex": "ig_post"},
    "ig_reach_fast": {"network": "Instagram", "name": "📈 Qamrov — tezkor", "sid": 1644, "rate": 899, "price": 4890, "min": 100, "max": 200000, "ex": "ig_post"},
    "ig_saves": {"network": "Instagram", "name": "🔖 Saqlashlar", "sid": 1749, "rate": 38.64, "price": 4890, "min": 10, "max": 100000, "ex": "ig_post"},
    "ig_shares": {"network": "Instagram", "name": "↗️ Ulashishlar", "sid": 1441, "rate": 200, "price": 4890, "min": 100, "max": 10000000, "ex": "ig_post"},
    "ig_comments": {"network": "Instagram", "name": "💬 Emoji izohlar", "sid": 214, "rate": 38640, "price": 50240, "min": 20, "max": 100000, "ex": "ig_post"},
    "yt_views": {"network": "YouTube", "name": "▶️ Ko‘rishlar", "sid": 1429, "rate": 9459, "price": 13250, "min": 100, "max": 100000000, "ex": "yt_video"},
    "yt_subs": {"network": "YouTube", "name": "🔴 Obunachi", "sid": 1636, "rate": 35420, "price": 46050, "min": 10, "max": 20000, "ex": "yt_channel"},
    "yt_likes": {"network": "YouTube", "name": "👍 Layk (30 kun kafolat)", "sid": 1583, "rate": 9467, "price": 13260, "min": 10, "max": 100000, "ex": "yt_video"},
    "yt_live15": {"network": "YouTube", "name": "🎥 Jonli efir — 15 daqiqa", "sid": 1005, "rate": 9660, "price": 13530, "min": 50, "max": 10000, "ex": "yt_video"},
    "yt_live60": {"network": "YouTube", "name": "🎥 Jonli efir — 60 daqiqa", "sid": 1008, "rate": 38640, "price": 50240, "min": 50, "max": 10000, "ex": "yt_video"},
    "tt_followers": {"network": "TikTok", "name": "👤 Obunachi — arzon", "sid": 1834, "rate": 27612, "price": 35900, "min": 10, "max": 100000, "ex": "tt_profile"},
    "tt_followers_guar": {"network": "TikTok", "name": "👤 Obunachi — 30 kun kafolat", "sid": 1835, "rate": 35501, "price": 46160, "min": 10, "max": 100000, "ex": "tt_profile"},
    "tt_likes": {"network": "TikTok", "name": "❤️ Layk — eng arzon", "sid": 1743, "rate": 7625, "price": 10680, "min": 10, "max": 10000000, "ex": "tt_video"},
    "tt_likes_guar": {"network": "TikTok", "name": "❤️ Layk — 360 kun kafolat", "sid": 1746, "rate": 9702, "price": 13590, "min": 10, "max": 10000000, "ex": "tt_video"},
    "tt_views": {"network": "TikTok", "name": "👁 Ko‘rishlar — arzon", "sid": 1828, "rate": 70, "price": 4890, "min": 100, "max": 10000000, "ex": "tt_video"},
    "tt_views_fast": {"network": "TikTok", "name": "⚡ Ko‘rishlar — tezkor", "sid": 1829, "rate": 133, "price": 4890, "min": 100, "max": 2147483647, "ex": "tt_video"},
    "tt_live15": {"network": "TikTok", "name": "🎥 Jonli efir — 15 daqiqa", "sid": 1080, "rate": 8050, "price": 11270, "min": 50, "max": 100000, "ex": "tt_profile"},
    "free_tg_views": {"network": "Bepul", "link_net": "Telegram", "free": True, "name": "🎁 Telegram • 👁 Sifatli ko‘rishlar", "sid": 1831, "rate": 0, "min": 10, "max": 50, "ex": "tg_post"},
    "free_tg_react": {"network": "Bepul", "link_net": "Telegram", "free": True, "name": "🎁 Telegram • 🔥 Aralash reaksiyalar", "sid": 1803, "rate": 0, "min": 10, "max": 50, "ex": "tg_post"},
    "free_tg_prem_react": {"network": "Bepul", "link_net": "Telegram", "free": True, "name": "🎁 Telegram • 🌟 Premium reaksiya", "sid": 1832, "rate": 0, "min": 10, "max": 10, "ex": "tg_post"},
    "free_tg_shares": {"network": "Bepul", "link_net": "Telegram", "free": True, "name": "🎁 Telegram • ↗️ Post ulashish", "sid": 1847, "rate": 0, "min": 10, "max": 25, "ex": "tg_post"},
    "free_tg_sub": {"network": "Bepul", "link_net": "Telegram", "free": True, "name": "🎁 Telegram • 👥 Obunachi", "sid": 1381, "rate": 0, "min": 10, "max": 15, "ex": "tg_profile"},
    "free_ig_views": {"network": "Bepul", "link_net": "Instagram", "free": True, "name": "🎁 Instagram • 👁 Reels ko‘rishlar", "sid": 1809, "rate": 0, "min": 100, "max": 350, "ex": "ig_post"},
}
for _k, _v in SMM_SERVICES.items():
    _v["key"] = _k

# Tarjima tillari: kod -> (tugma matni, tilning inglizcha nomi)
LANGS = {
    "ru": ("🇷🇺 Rus tili", "Russian"),
    "en": ("🇬🇧 Ingliz tili", "English"),
    "zh": ("🇨🇳 Xitoy tili", "Chinese (Simplified)"),
    "uz": ("🇺🇿 O‘zbek tili", "Uzbek (Latin script)"),
    "tr": ("🇹🇷 Turk tili", "Turkish"),
    "ar": ("🇸🇦 Arab tili", "Arabic"),
}

# Smart Asistent rejimlari: kod -> (tugma, tavsif, system prompt)
ASSIST_MODES = {
    "code": (
        "💻 Kod yozish",
        "Qaysi tilda va nima ishlaydigan kod kerak? Xato bo‘lsa, kodni ham tashlang.",
        "Siz tajribali dasturchi yordamchisiz. Toza, ishlaydigan kod yozing, kod bloklarida bering va qisqa izoh qo‘shing. Xatolarni topib tuzating. Asosan o‘zbek tilida tushuntiring.",
    ),
    "plan": (
        "🗓 Reja tuzish",
        "Qaysi maqsad uchun reja kerak? (masalan: haftalik o‘qish rejasi, sport, loyiha)",
        "Siz reja tuzuvchi yordamchisiz. Aniq, bosqichma-bosqich, muddatlari bilan amaliy reja tuzing. O‘zbek tilida javob bering.",
    ),
    "study": (
        "📚 O‘qish va o‘rganish",
        "Qaysi mavzuni tushuntirib beray? Savol yoki mavzuni yozing.",
        "Siz sabrli o‘qituvchisiz. Mavzuni oddiy tilda, misollar bilan tushuntiring va oxirida qisqa xulosa bering. O‘zbek tilida javob bering.",
    ),
    "write": (
        "✍️ Matn yozish",
        "Qanday matn kerak? (maqola, post, ariza, tabrik...) Mavzu va uslubini yozing.",
        "Siz professional yozuvchisiz. So‘ralgan matnni chiroyli, ravon va maqsadga mos yozing. O‘zbek tilida javob bering.",
    ),
    "biz": (
        "💼 Biznes g‘oya",
        "Qaysi soha yoki byudjet bo‘yicha biznes g‘oya kerak?",
        "Siz biznes maslahatchisiz. Real, O‘zbekiston sharoitiga mos g‘oyalar va boshlash qadamlarini bering. O‘zbek tilida javob bering.",
    ),
    "any": (
        "🧩 Boshqa vazifa",
        "Vazifangizni yozing, birgalikda hal qilamiz.",
        "Siz amaliy vazifalarni bosqichma-bosqich hal qiladigan aqlli yordamchisiz. Asosan o‘zbek tilida javob bering.",
    ),
}


# ===================== RANGLI TUGMALAR (ko'k = primary, yashil = success) =====================
STYLE_BLUE, STYLE_GREEN = "primary", "success"
_GREEN_CB = ("topup_hamyon", "hmamt:", "hmchk:", "confirm_dn", "dn_p:", "numbuy", "numsms:", "confirm_stars", "stars:", "topup_click", "clickamt:", "cat_get:", "cat_add:", "promo_enter", "confirm_smm", "confirm_prem", "topup_start", "topup_ok", "ai_clear", "g:", "coin:", "admin_add_balance", "admin_promo_add")
_NO_STYLE_CB = ("hmcancel:", "cancel_dn", "nav_back_cb", "nav_home_cb", "numcancel", "numnoop", "cancel_stars", "cat_cancel", "cancel_smm", "cancel_prem", "topup_no")
_GREEN_TXT = {BTN_SMM, BTN_BAL, BTN_GAMES, BTN_PROMO, BTN_ADMIN, BTN_PREMIUM}


def IB(text, callback_data=None, style="auto", **kw):
    """Inline tugma: avtomatik ko'k yoki yashil rang."""
    if style == "auto":
        cb = callback_data or ""
        if cb.startswith(_NO_STYLE_CB):
            style = None
        elif cb.startswith(_GREEN_CB):
            style = STYLE_GREEN
        else:
            style = STYLE_BLUE
    extra = {}
    if BTN_ICON_OK and EMOJI_OK and _EMOJI_RE is not None and text:
        m = _EMOJI_RE.match(text)
        if m:
            icon = EMOJI_IDS.get(_base(m.group(1)))
            rest = text[m.end():].lstrip()
            if icon and rest:  # emoji matndan olinadi va tugma ikonkasi bo'ladi
                text = rest
                extra["icon_custom_emoji_id"] = icon
    return InlineKeyboardButton(text=text, callback_data=callback_data, style=style, **extra, **kw)


def KB(text, style="auto"):
    """Pastki (reply) menyu tugmasi: ko'k yoki yashil."""
    if style == "auto":
        if text in (BTN_HOME, BTN_BACK, BTN_NEWCHAT, BTN_PAGE1):
            style = None
        else:
            style = STYLE_GREEN if text in _GREEN_TXT else STYLE_BLUE
    return KeyboardButton(text=text, style=style)


MODERN_STYLE = (
    "Uslub: zamonaviy, samimiy va tabiiy gapiring — xuddi aqlli do‘stdek. "
    "Qisqa abzatslar, o‘rinli emojilar (1–3 ta), quruq rasmiy iboralardan qoching. "
    "Foydalanuvchi «sen» desa «sen», «siz» desa «siz» deb murojaat qiling. "
    "Javobni foydalanuvchi yozgan tilda bering (asosan o‘zbekcha)."
)

BOT_DESCRIPTION = (
    "⚡️ VerixUz — aqlli yordamchi va xizmatlar platformasi\n\n"
    "🤖 Sun‘iy intellekt — AI suhbat, tarjima, rasm, smart asistent\n"
    "📱 SMM — Instagram, Telegram, YouTube, TikTok\n"
    "⭐ Telegram Premium — 3, 6 va 12 oylik\n"
    "👻 Ko‘rinmas hikoya — bepul\n"
    "🎮 Mini o‘yinlar + bonus • 💳 Avto-balans • 👥 Referal\n"
    "⭐ Stars • 🎮 Donat • 📞 Raqam • 📲 Ilovalar • 📥 O‘yinlar • 😈 Prank\n\n"
    "Boshlash uchun /start ni bosing 👇"
)


class BotStates(StatesGroup):
    ai_chat = State()
    translate = State()
    assistant = State()
    smm_amount = State()
    smm_link = State()
    topup_amount = State()
    receipt_photo = State()
    promo = State()
    contact = State()
    game_guess = State()
    game_math = State()
    admin_add_user = State()
    admin_add_amount = State()
    admin_broadcast = State()
    admin_promo_code = State()
    premium_user = State()
    story_user = State()
    cat_name = State()
    cat_desc = State()
    cat_file = State()
    cat_delete = State()
    cat_browse = State()
    click_amount = State()
    stars_custom = State()
    stars_user = State()
    donat_pid = State()
    donat_zone = State()
    gift_peer = State()
    dn_player = State()
    dn_server = State()
    dn_search = State()
    gift_note = State()
    post_url = State()
    post_count = State()
    sub_link = State()
    hamyon_amount = State()
    admin_promo_reward = State()


# ===================== KEYBOARDS =====================
def main_menu(user_id: int):
    rows = [
        [KB(text=BTN_AISEC)],
        [KB(text=BTN_SMM), KB(text=BTN_PREMIUM)],
        [KB(text=BTN_BAL), KB(text=BTN_GAMES)],
        [KB(text=BTN_STORY), KB(text=BTN_PROMO)],
        [KB(text=BTN_CONTACT)],
    ]
    if user_id == ADMIN_ID:
        rows.append([KB(text=BTN_ADMIN)])
    rows.append([KB(text=BTN_PAGE2)])  # eng pastda
    return ReplyKeyboardMarkup(keyboard=rows, resize_keyboard=True, input_field_placeholder="👇 Bo‘limni tanlang")


def smm_menu():
    return ReplyKeyboardMarkup(keyboard=[
        [KB(text=BTN_IG), KB(text=BTN_TG)],
        [KB(text=BTN_YT), KB(text=BTN_TT)],
        [KB(text=BTN_FREE)],
        [KB(text=BTN_HOME)],
    ], resize_keyboard=True, input_field_placeholder="Platformani tanlang")


def service_keyboard(network: str):
    rows = []
    for key, s in SMM_SERVICES.items():
        if s["network"] == network and not smm_is_off(key):
            rows.append([IB(
                text=(f"{s['name']} • {fmt(s['min'])}–{fmt(s['max'])} ta — BEPUL" if s.get("free")
              else f"{s['name']} • {fmt(smm_q0(s))} ta — {fmt(smm_price(s, smm_q0(s)))} so‘m"),
                callback_data=f"smm:{key}",
            )])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def lang_keyboard():
    btns = [IB(text=v[0], callback_data=f"tr:{k}") for k, v in LANGS.items()]
    return InlineKeyboardMarkup(inline_keyboard=[btns[i:i + 2] for i in range(0, len(btns), 2)])


def change_lang_kb():
    return InlineKeyboardMarkup(inline_keyboard=[
        [IB(text="🔄 Tilni o‘zgartirish", callback_data="tr_change")]
    ])


def assist_keyboard():
    btns = [IB(text=v[0], callback_data=f"as:{k}") for k, v in ASSIST_MODES.items()]
    return InlineKeyboardMarkup(inline_keyboard=[btns[i:i + 2] for i in range(0, len(btns), 2)])


def change_mode_kb():
    return InlineKeyboardMarkup(inline_keyboard=[
        [IB(text="🔁 Rejimni almashtirish", callback_data="as_change")]
    ])


def ai_chat_kb():
    return InlineKeyboardMarkup(inline_keyboard=[
        [IB(text="🧹 Yangi suhbat", callback_data="ai_clear")]
    ])


def games_keyboard():
    """Mini o'yinlar bo'limida faqat «Kunlik bonus» tugmasi bor."""
    if WEBAPP_URL:
        btn = IB(text="🎁 Kunlik bonus", web_app=WebAppInfo(url=f"{WEBAPP_URL}/wheel"))
    else:  # mini ilova manzili sozlanmagan bo'lsa, baraban chatning o'zida aylanadi
        btn = IB(text="🎁 Kunlik bonus", callback_data="bonus:spin")
    return InlineKeyboardMarkup(inline_keyboard=[[btn]])


# ===================== OPENROUTER AI =====================
async def get_session():
    global http_session
    if http_session is None or http_session.closed:
        http_session = aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=120))
    return http_session


async def get_ai_response(prompt: str, system_instruction: str = "", history: list | None = None) -> str:
    if not OPENROUTER_API_KEY:
        return "⚠️ OpenRouter API kaliti sozlanmagan. .env fayliga OPENROUTER_API_KEY ni yozing."
    url = "https://openrouter.ai/api/v1/chat/completions"
    headers = {
        "Authorization": f"Bearer {OPENROUTER_API_KEY}",
        "Content-Type": "application/json",
        "HTTP-Referer": "https://localhost",
        "X-Title": "VerixUz Bot",
    }
    messages = []
    if system_instruction:
        messages.append({"role": "system", "content": system_instruction})
    if history:
        messages.extend(history)
    messages.append({"role": "user", "content": prompt})
    payload = {"model": OPENROUTER_MODEL, "messages": messages, "temperature": 0.7, "max_tokens": 1500}
    try:
        session = await get_session()
        async with session.post(url, headers=headers, json=payload) as resp:
            data = await resp.json(content_type=None)
            if resp.status != 200:
                logging.error("OpenRouter %s: %s", resp.status, str(data)[:1000])
                return "🌐 AI xizmatida xatolik. API kaliti, model nomi va hisobdagi limitni tekshiring."
            return data["choices"][0]["message"]["content"].strip()
    except Exception:
        logging.exception("OpenRouter so‘rovi bajarilmadi")
        return "🌐 Kechirasiz, hozir AI javob bera olmadi. Birozdan keyin urinib ko‘ring."


async def send_long_text(message: types.Message, text: str, reply_markup=None):
    # parse_mode=None: AI matnidagi < > & belgilari Telegram HTML'ni buzmasligi uchun
    text = text or "Javob bo‘sh qaytdi."
    chunks = [text[i:i + 4000] for i in range(0, len(text), 4000)]
    for idx, chunk in enumerate(chunks):
        last = idx == len(chunks) - 1
        await message.answer(chunk, parse_mode=None, reply_markup=reply_markup if last else None)


async def send_welcome_animation(message: types.Message):
    """Kirganda harakatlanuvchi stiker (yoki animatsiyali emoji) yuboradi."""
    try:
        if WELCOME_STICKER:
            await message.answer_sticker(WELCOME_STICKER)
        else:
            await message.answer("👋")  # faqat emoji bo'lsa, Telegram uni katta va animatsiyali ko'rsatadi
    except Exception:
        logging.warning("Salomlashuv animatsiyasi yuborilmadi", exc_info=True)


async def send_banner(message: types.Message, caption: str, reply_markup=None):
    """Banner rasm + izoh yuboradi; rasm bo'lmasa oddiy matn."""
    global BANNER_FILE_ID
    try:
        if BANNER_FILE_ID:
            await message.answer_photo(BANNER_FILE_ID, caption=caption, reply_markup=reply_markup)
            return
        if os.path.exists(BANNER_PATH):
            sent = await message.answer_photo(FSInputFile(BANNER_PATH), caption=caption, reply_markup=reply_markup)
            BANNER_FILE_ID = sent.photo[-1].file_id
            return
    except Exception:
        logging.warning("Banner yuborilmadi", exc_info=True)
    await message.answer(caption, reply_markup=reply_markup)


async def notify_channel(channel: str, text: str, **kw):
    """Kanalga yuboradi; bo'lmasa adminga. Muvaffaqiyatli manzilni qaytaradi (yoki None)."""
    targets = []
    if channel:
        targets.append(chat_target(channel))
    if ADMIN_ID:
        targets.append(ADMIN_ID)
    for t in targets:
        try:
            await bot.send_message(t, text, **kw)
            return t
        except Exception:
            logging.warning("Xabar %s ga yuborilmadi", t, exc_info=True)
    return None


async def setup_bot_profile():
    """Bot tavsifi va buyruqlarini avtomatik o'rnatadi."""
    try:
        await bot.set_my_description(BOT_DESCRIPTION)
        await bot.set_my_short_description("🤖 AI • 🌐 Tarjima • 📱 SMM • 🎮 O‘yinlar")
        await bot.set_my_commands([
            BotCommand(command="start", description="🚀 Botni ishga tushirish"),
            BotCommand(command="menu", description="🏠 Bosh menyu"),
        ])
    except Exception:
        logging.warning("Bot profilini o'rnatib bo'lmadi", exc_info=True)


# ===================== START / MENU =====================
@dp.message(CommandStart())
async def start_cmd(message: types.Message, state: FSMContext, command: CommandObject):
    await state.clear()
    user = message.from_user
    is_new = not user_exists(user.id)
    balance = ensure_user(user.id, user.username or "", user.full_name or "")

    # Referal faqat YANGI foydalanuvchi uchun hisoblanadi
    args = (command.args or "").strip()
    referrer_to_notify = None
    if is_new and args.startswith("ref_") and args[4:].isdigit():
        referrer = int(args[4:])
        if referrer != user.id and user_exists(referrer):
            with conn:
                conn.execute("UPDATE users SET referred_by=? WHERE user_id=?", (referrer, user.id))
                conn.execute(
                    "UPDATE users SET balance=balance+?, total_referred=total_referred+1 WHERE user_id=?",
                    (REFERRAL_BONUS, referrer),
                )
            referrer_to_notify = referrer
    if referrer_to_notify:
        try:
            await bot.send_message(referrer_to_notify, f"🎉 Taklifingiz uchun {fmt(REFERRAL_BONUS)} so‘m bonus berildi!")
        except Exception:
            pass

    caption = (
        f"✨ <b>Salom, {html.escape((user.first_name or '').strip() or 'do‘st')}!</b> VerixUz’ga xush kelibsiz\n\n"
        "⚡️ <b>Aqlli yordamchi va xizmatlar platformasi</b> — 24/7 avtomatik\n"
        "━━━━━━━━━━━━━━━\n"
        "🤖 <b>Sun‘iy intellekt</b> — AI suhbat, tarjima, rasm yaratish, smart asistent\n"
        "📱 <b>SMM</b> — Instagram • Telegram • YouTube • TikTok\n"
        "⭐ <b>Telegram Premium</b> — 3, 6 va 12 oylik\n"
        "👻 <b>Ko‘rinmas hikoya</b> — bepul\n"
        "🎮 <b>Mini o‘yinlar</b> — yuting va bonus oling\n"
        "💳 <b>Balans</b> — avto-to‘ldirish, referal, promokod\n"
        "━━━━━━━━━━━━━━━\n"
        "📂 <b>2-bo‘lim:</b> ⭐ Stars • 🎮 Donat • 📞 Raqam • 📲 Ilovalar • 📥 O‘yinlar • 😈 Prank\n"
        "━━━━━━━━━━━━━━━\n"
        f"💰 Balansingiz: <b>{fmt(balance)} so‘m</b>\n"
        "👇 Bo‘limni tanlang"
    )
    if user.id != ADMIN_ID and conn.execute("SELECT 1 FROM subs LIMIT 1").fetchone():
        missing = await subs_missing(user.id)
        if missing:
            await send_sub_gate(message, missing)
            return
    await send_welcome_animation(message)
    await send_banner(message, caption, main_menu(user.id))
    if args == "gift":            # reklama havolasi: t.me/<bot>?start=gift
        await _gift_list(message, user.id, 0, edit=False)
    elif args == "donat":         # t.me/<bot>?start=donat
        await message.answer(DONAT_HOME_TEXT, reply_markup=donat_home_kb())


@dp.message(Command("menu"))
@dp.message(F.text == BTN_HOME)
async def back_to_menu(message: types.Message, state: FSMContext):
    await state.clear()
    await message.answer("🏠 <b>Bosh menyu</b>\nBo‘limni tanlang 👇", reply_markup=main_menu(message.from_user.id))


# ===================== NAVIGATSIYA: pastki menyu + «Ortga» =====================
# Inline (xabar ichidagi) tugmalar avtomatik pastki menyu tugmalariga aylantiriladi,
# har bir menyuga «⬅️ Ortga» va «🔙 Bosh Menyu» qo'shiladi.
NAV_MENU: dict = {}        # {user_id: {tugma_matni: callback_data}}
NAV_HIST: dict = {}        # {user_id: [ekranlar tarixi]}
NAV_PENDING: dict = {}     # joriy yangilanishda ko'rsatilgan yangi ekran
NAV_LAST_TEXT: dict = {}   # oxirgi oddiy matn (yozish bosqichlari uchun)
NAV_SUPPRESS: set = set()  # «Ortga» ishlayotganda yozuv qilmaslik
NAV_MAX = 25
# Bu bo'limlarning tugmalari xabar ichida (ekranda) qoladi va «Ortga» qatori qo'shiladi:
_INLINE_SCREEN_CB = ("smm:", "smmq:", "confirm_smm", "cancel_smm", "stars", "confirm_stars", "cancel_stars", "num", "mynum:", "dn_", "confirm_dn", "cancel_dn", "hm")
_KEEP_INLINE_CB = ("sub_del:", "sub_check", "topup_ok:", "topup_no:", "cat_del:", "cat_delok:", "cat_cancel", "promo_del:", "promo_ann:", "promo_enter", "cat_get:")


def nav_kb():
    return ReplyKeyboardMarkup(
        keyboard=[[KB(text=BTN_BACK), KB(text=BTN_HOME)]],
        resize_keyboard=True, input_field_placeholder="✍️ Yozing...",
    )


def ai_nav_kb():
    return ReplyKeyboardMarkup(
        keyboard=[[KB(text=BTN_NEWCHAT)], [KB(text=BTN_BACK), KB(text=BTN_HOME)]],
        resize_keyboard=True, input_field_placeholder="✍️ Savolingizni yozing...",
    )


def _is_inline_screen(rm) -> bool:
    for row in rm.inline_keyboard:
        for b in row:
            if (b.callback_data or "").startswith(_INLINE_SCREEN_CB):
                return True
    return False


def _add_nav_row(rm):
    rows = rm.inline_keyboard
    if rows and rows[-1] and rows[-1][0].callback_data == "nav_back_cb":
        return
    rows.append([IB(text=BTN_BACK, callback_data="nav_back_cb"), IB(text=BTN_HOME, callback_data="nav_home_cb")])


def _keep_inline(rm) -> bool:
    for row in rm.inline_keyboard:
        for b in row:
            if not b.callback_data or b.callback_data.startswith(_KEEP_INLINE_CB):
                return True
    return False


def inline_to_reply(rm):
    rows, mapping = [], {}
    for row in rm.inline_keyboard:
        out = []
        for b in row:
            mapping[b.text] = b.callback_data
            icon = getattr(b, "icon_custom_emoji_id", None)
            extra = {"icon_custom_emoji_id": icon} if icon else {}
            out.append(KeyboardButton(text=b.text, style=getattr(b, "style", None), **extra))
        rows.append(out)
    rows.append([KB(text=BTN_BACK), KB(text=BTN_HOME)])
    kb = ReplyKeyboardMarkup(keyboard=rows, resize_keyboard=True, input_field_placeholder="👇 Tanlang")
    return kb, mapping


def _is_main_menu_kb(rm) -> bool:
    try:
        return rm.keyboard[0][0].text == BTN_AISEC
    except Exception:
        return False


class NavKeyboardMiddleware(BaseRequestMiddleware):
    """Chiquvchi xabarlardagi inline tugmalarni pastki menyuga aylantiradi."""

    async def __call__(self, make_request, bot, method):
        try:
            self._prepare(method)
        except Exception:
            logging.exception("Navigatsiya: tugmalarni aylantirib bo'lmadi")
        return await make_request(bot, method)

    def _prepare(self, method):
        name = type(method).__name__
        if name in ("EditMessageText", "EditMessageReplyMarkup"):
            rm = getattr(method, "reply_markup", None)
            if isinstance(rm, InlineKeyboardMarkup) and _is_inline_screen(rm):
                _add_nav_row(rm)
            return
        if not name.startswith("Send"):
            return
        chat_id = getattr(method, "chat_id", None)
        if not isinstance(chat_id, int) or chat_id <= 0 or chat_id in NAV_SUPPRESS:
            return
        rm = getattr(method, "reply_markup", None)
        text = getattr(method, "text", None) or getattr(method, "caption", None)
        if isinstance(rm, InlineKeyboardMarkup):
            if _is_inline_screen(rm):
                _add_nav_row(rm)
                NAV_PENDING[chat_id] = {"text": text or "👇", "kb": rm, "map": {}}
                return
            if _keep_inline(rm):
                return
            kb, mapping = inline_to_reply(rm)
            method.reply_markup = kb
            NAV_MENU[chat_id] = mapping
            NAV_PENDING[chat_id] = {"text": text or "👇", "kb": kb, "map": mapping}
        elif isinstance(rm, ReplyKeyboardMarkup):
            if NAV_PENDING.get(chat_id, {}).get("kb") is rm:
                return  # qayta urinish (xuddi shu klaviatura)
            if _is_main_menu_kb(rm):
                NAV_MENU[chat_id] = {}
                NAV_PENDING[chat_id] = {"home": True}
            else:
                NAV_MENU[chat_id] = {}
                NAV_PENDING[chat_id] = {"text": text or "👇", "kb": rm, "map": {}}
        elif rm is None and name == "SendMessage" and isinstance(text, str):
            NAV_LAST_TEXT[chat_id] = text


def _top_level_buttons() -> set:
    return {BTN_AISEC, BTN_SMM, BTN_BAL, BTN_GAMES, BTN_PROMO, BTN_CONTACT,
            BTN_ADMIN, BTN_PREMIUM, BTN_STORY, BTN_PAGE2}


class NavTrackMiddleware(BaseMiddleware):
    """Ekranlar tarixini yuritadi («Ortga» uchun)."""

    async def __call__(self, handler, event, data):
        user = getattr(event, "from_user", None)
        uid = user.id if user else None
        if uid is not None:
            NAV_PENDING.pop(uid, None)
            NAV_LAST_TEXT.pop(uid, None)
            if isinstance(event, types.Message) and event.text in _top_level_buttons():
                NAV_HIST[uid] = []
                NAV_MENU[uid] = {}
        result = await handler(event, data)
        if uid is not None:
            try:
                await self._finalize(uid, event, data)
            except Exception:
                logging.exception("Navigatsiya yozuvi saqlanmadi")
        return result

    async def _finalize(self, uid, event, data):
        pend = NAV_PENDING.pop(uid, None)
        last = NAV_LAST_TEXT.pop(uid, None)
        if isinstance(event, types.Message) and event.text == BTN_BACK:
            return
        if isinstance(event, types.CallbackQuery) and event.data == "nav_back_cb":
            return
        state = data.get("state")
        st = await state.get_state() if state else None
        hist = NAV_HIST.setdefault(uid, [])
        if pend:
            if pend.get("home"):
                NAV_HIST[uid] = []
                NAV_MENU[uid] = {}
                return
            d = copy.deepcopy(await state.get_data()) if state else {}
            entry = {"text": pend["text"], "kb": pend["kb"], "map": pend["map"], "state": st, "data": d}
            if hist and hist[-1]["state"] == st and hist[-1]["map"] and set(hist[-1]["map"]) == set(pend["map"]):
                hist[-1] = entry
            else:
                hist.append(entry)
        else:
            if st is None:
                return
            top_state = hist[-1]["state"] if hist else None
            if st != top_state:
                d = copy.deepcopy(await state.get_data()) if state else {}
                hist.append({"text": last or "✍️ Davom eting", "kb": None, "map": {}, "state": st, "data": d})
        del hist[:-NAV_MAX]


class _MsgProxy:
    """Callback handlerlari pastki menyu tugmasidan chaqirilganda: edit_* -> yangi xabar."""

    def __init__(self, msg):
        self._m = msg

    def __getattr__(self, name):
        return getattr(self._m, name)

    async def edit_text(self, text, reply_markup=None, **kw):
        return await self._m.answer(text, reply_markup=reply_markup, **kw)

    async def edit_caption(self, *a, **k):
        return None

    async def edit_reply_markup(self, *a, **k):
        return None

    async def delete(self, *a, **k):
        return None


class _FakeCb:
    def __init__(self, message, data):
        self.message = _MsgProxy(message)
        self.from_user = message.from_user
        self.data = data
        self.id = "nav"

    async def answer(self, text=None, show_alert=False, **kw):
        if text and show_alert:
            await self.message.answer(text)


_CB_TABLE = [
    ("tr_change", "translate_change"), ("tr:", "translate_lang_chosen"),
    ("as_change", "assistant_change"), ("as:", "assistant_mode_chosen"),
    ("ai_clear", "ai_clear"),
    ("smmq:", "smm_quick_amount"), ("smm:", "smm_service_chosen"),
    ("confirm_smm", "confirm_smm"), ("cancel_smm", "cancel_smm"),
    ("prem:", "premium_chosen"), ("confirm_prem", "confirm_prem"), ("cancel_prem", "cancel_prem"),
    ("topup_start", "topup_start"), ("topup_click", "topup_click_start"), ("clickamt:", "click_amount_chosen"),
    ("ref_link", "referral_link"),
    ("bonus:spin", "bonus_spin_cb"),
    ("admin_stats", "admin_stats"), ("admin_add_balance", "admin_add_balance_start"),
    ("admin_broadcast", "admin_broadcast_start"), ("admin_promo_add", "admin_promo_add_start"),
    ("numl:", "num_list_cb"), ("numc:", "num_country_chosen"), ("numbuy", "num_buy"), ("numcancel", "num_cancel"),
    ("numsms:", "num_sms_cb"), ("numhist", "num_history"), ("mynum:", "num_my_item"), ("numnoop", "num_noop"),
    ("topup_hamyon", "hamyon_start"), ("hmamt:", "hamyon_amount_chosen"),
    ("admin_subs", "admin_subs_menu"), ("sub_add", "sub_add_start"),
    ("stars_custom", "stars_custom_start"), ("stars:", "stars_chosen"),
    ("confirm_stars", "confirm_stars"), ("cancel_stars", "cancel_stars"),
    ("admin_promo_list", "admin_promo_list"), ("cat_add:", "cat_add_start"), ("cat_manage", "cat_manage"),
]


def _resolve_cb(data: str):
    for key, fname in _CB_TABLE:
        if data == key or (key.endswith(":") and data.startswith(key)):
            return globals().get(fname)
    return None


async def dispatch_menu_tap(message: types.Message, state: FSMContext, cb_data: str):
    uid = message.from_user.id
    fn = _resolve_cb(cb_data)
    if fn is None:
        await message.answer("⚠️ Tugma eskirgan. Bosh menyudan qaytadan tanlang.", reply_markup=main_menu(uid))
        return
    before = await state.get_state()
    fake = _FakeCb(message, cb_data)
    if "state" in inspect.signature(fn).parameters:
        await fn(fake, state)
    else:
        await fn(fake)
    after = await state.get_state()
    if before is not None and after is None and uid not in NAV_PENDING:
        await message.answer("🏠 <b>Bosh menyu</b>", reply_markup=main_menu(uid))


def _is_menu_tap(m: types.Message) -> bool:
    return bool(m.text) and m.from_user is not None and m.text in NAV_MENU.get(m.from_user.id, {})


@dp.message(_is_menu_tap)
async def nav_menu_tap(message: types.Message, state: FSMContext):
    await dispatch_menu_tap(message, state, NAV_MENU[message.from_user.id][message.text])


async def _do_nav_back(msg, uid: int, state: FSMContext):
    hist = NAV_HIST.get(uid, [])
    if len(hist) <= 1:
        NAV_HIST[uid] = []
        NAV_MENU[uid] = {}
        await state.clear()
        await msg.answer("🏠 <b>Bosh menyu</b>\nBo‘limni tanlang 👇", reply_markup=main_menu(uid))
        return
    hist.pop()
    entry = hist[-1]
    NAV_SUPPRESS.add(uid)
    try:
        await state.set_state(entry["state"])
        await state.set_data(copy.deepcopy(entry["data"]))
        NAV_MENU[uid] = dict(entry["map"])
        await msg.answer(entry["text"] or "👇", reply_markup=entry["kb"] or nav_kb())
    finally:
        NAV_SUPPRESS.discard(uid)


@dp.message(F.text == BTN_BACK)
async def nav_back(message: types.Message, state: FSMContext):
    await _do_nav_back(message, message.from_user.id, state)


@dp.callback_query(F.data == "nav_back_cb")
async def nav_back_cb(callback: types.CallbackQuery, state: FSMContext):
    await _do_nav_back(callback.message, callback.from_user.id, state)
    await callback.answer()


@dp.callback_query(F.data == "nav_home_cb")
async def nav_home_cb(callback: types.CallbackQuery, state: FSMContext):
    uid = callback.from_user.id
    NAV_HIST[uid] = []
    NAV_MENU[uid] = {}
    await state.clear()
    await callback.message.answer("🏠 <b>Bosh menyu</b>\nBo‘limni tanlang 👇", reply_markup=main_menu(uid))
    await callback.answer()


@dp.message(F.text == BTN_NEWCHAT)
async def ai_new_chat(message: types.Message, state: FSMContext):
    await state.set_state(BotStates.ai_chat)
    await state.update_data(history=[])
    await message.answer("🧹 Suhbat tozalandi. Yangi savolingizni yozing ✍️")


bot.session.middleware(NavKeyboardMiddleware())
# ===================== MAJBURIY OBUNA =====================
conn.execute('''CREATE TABLE IF NOT EXISTS subs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    kind TEXT NOT NULL,
    title TEXT NOT NULL,
    url TEXT NOT NULL,
    chat_id TEXT,
    verify INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
)''')
conn.execute('''CREATE TABLE IF NOT EXISTS sub_ok (
    user_id INTEGER NOT NULL,
    sub_id INTEGER NOT NULL,
    PRIMARY KEY (user_id, sub_id)
)''')
conn.commit()
_MEMBER_CACHE: dict = {}


def subs_all():
    return conn.execute("SELECT * FROM subs ORDER BY id").fetchall()


async def _is_member(chat, user_id: int):
    """True/False; tekshirib bo'lmasa None (masalan, bot kanalda admin emas)."""
    ts = _MEMBER_CACHE.get((chat, user_id))
    if ts and _tm.time() - ts < 600:
        return True
    try:
        m = await bot.get_chat_member(chat, user_id)
    except Exception:
        return None
    ok = m.status in ("member", "administrator", "creator") or (m.status == "restricted" and getattr(m, "is_member", False))
    if ok:
        _MEMBER_CACHE[(chat, user_id)] = _tm.time()
    return ok


async def subs_missing(user_id: int) -> list:
    missing = []
    for sub in subs_all():
        if sub["verify"]:
            if await _is_member(sub["chat_id"], user_id) is False:
                missing.append(sub)
        elif not conn.execute("SELECT 1 FROM sub_ok WHERE user_id=? AND sub_id=?", (user_id, sub["id"])).fetchone():
            missing.append(sub)
    return missing


async def send_sub_gate(target, missing: list):
    rows = [[IB(text=f"{'📢' if s['kind'] == 'tg' else '🔗'} {s['title']}", url=s["url"], style=STYLE_BLUE)] for s in missing]
    rows.append([IB(text="✅ Obuna bo‘ldim — tekshirish", callback_data="sub_check", style=STYLE_GREEN)])
    await target.answer(
        "🔒 <b>Botdan foydalanish uchun obuna bo‘ling</b>\n━━━━━━━━━━━━━━━\n"
        "Quyidagi sahifalarga obuna bo‘ling, keyin «✅ Obuna bo‘ldim» tugmasini bosing 👇",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=rows),
    )


class SubGateMiddleware(BaseMiddleware):
    """Majburiy obuna: obuna bo'lmaganlar botdan foydalana olmaydi (admin, /start va to'lovlardan tashqari)."""

    async def __call__(self, handler, event, data):
        user = getattr(event, "from_user", None)
        if user and not user.is_bot and user.id != ADMIN_ID:
            try:
                msg = event if isinstance(event, types.Message) else getattr(event, "message", None)
                private = msg is not None and msg.chat.type == "private"
                exempt = False
                if isinstance(event, types.Message):
                    exempt = bool(event.successful_payment) or (event.text or "").startswith("/start")
                elif isinstance(event, types.CallbackQuery):
                    exempt = event.data == "sub_check"
                if private and not exempt and conn.execute("SELECT 1 FROM subs LIMIT 1").fetchone():
                    missing = await subs_missing(user.id)
                    if missing:
                        await send_sub_gate(msg, missing)
                        if isinstance(event, types.CallbackQuery):
                            await event.answer()
                        return None
            except Exception:
                logging.exception("Obuna tekshiruvi xatosi")
        return await handler(event, data)


def parse_sub_link(text: str):
    t = (text or "").strip()
    low = t.lower()
    if "instagram.com" in low:
        url = t if low.startswith("http") else "https://" + t
        parts = [x for x in urlparse(url).path.split("/") if x]
        name = parts[0] if parts else ""
        return {"kind": "link", "title": f"Instagram: @{name}" if name else "Instagram", "url": url, "chat": None}
    m = re.match(r"^(?:https?://)?(?:www\.)?(?:t\.me|telegram\.me)/(\+[\w-]+|joinchat/[\w-]+|[A-Za-z]\w{3,31})/?(?:\?.*)?$", t)
    if m:
        part = m.group(1)
        if part.startswith("+") or part.startswith("joinchat"):
            return {"kind": "link", "title": "Telegram kanal", "url": f"https://t.me/{part}", "chat": None}
        return {"kind": "tg", "title": part, "url": f"https://t.me/{part}", "chat": f"@{part}"}
    m = re.match(r"^@([A-Za-z]\w{3,31})$", t)
    if m:
        return {"kind": "tg", "title": m.group(1), "url": f"https://t.me/{m.group(1)}", "chat": f"@{m.group(1)}"}
    if low.startswith(("http://", "https://")):
        host = urlparse(t).netloc.replace("www.", "")
        return {"kind": "link", "title": host or "Havola", "url": t, "chat": None}
    return None


dp.message.outer_middleware(SubGateMiddleware())
dp.callback_query.outer_middleware(SubGateMiddleware())
dp.message.outer_middleware(NavTrackMiddleware())
dp.callback_query.outer_middleware(NavTrackMiddleware())


# ===================== CLICK TO'LOVI (Telegram Payments) =====================
conn.execute('''CREATE TABLE IF NOT EXISTS payments (
    charge_id TEXT PRIMARY KEY,
    user_id INTEGER NOT NULL,
    amount INTEGER NOT NULL,
    provider_charge_id TEXT,
    payload TEXT,
    created_at TEXT NOT NULL
)''')
conn.commit()

CLICK_QUICK = (5000, 10000, 25000, 50000, 100000)


def click_amount_keyboard():
    btns = [IB(text=f"{fmt(a)} so‘m", callback_data=f"clickamt:{a}") for a in CLICK_QUICK if CLICK_MIN <= a <= CLICK_MAX]
    return InlineKeyboardMarkup(inline_keyboard=[btns[i:i + 2] for i in range(0, len(btns), 2)])


async def send_click_invoice(chat_id: int, user_id: int, amount: int):
    await bot.send_invoice(
        chat_id=chat_id,
        title="Balansni to‘ldirish",
        description=f"VerixUz balansiga +{fmt(amount)} so‘m",
        payload=f"topup:{user_id}:{amount}",
        provider_token=CLICK_PROVIDER_TOKEN,
        currency="UZS",
        prices=[types.LabeledPrice(label="Balans", amount=amount * 100)],  # Telegram summani tiyinlarda kutadi
    )


@dp.callback_query(F.data == "topup_click")
async def topup_click_start(callback: types.CallbackQuery, state: FSMContext):
    if not CLICK_PROVIDER_TOKEN:
        await callback.message.answer("🚧 <b>Tez orada!</b>\n\n💳 Click orqali avto-to‘ldirish yaqinda qo‘shiladi 🔜")
        await callback.answer()
        return
    await state.clear()
    await state.set_state(BotStates.click_amount)
    await callback.message.answer(
        "💳 <b>Click orqali to‘ldirish</b>\n━━━━━━━━━━━━━━━\n"
        f"Summani tanlang yoki o‘zingiz yozing ({fmt(CLICK_MIN)} – {fmt(CLICK_MAX)} so‘m) 👇",
        reply_markup=click_amount_keyboard(),
    )
    await callback.answer()


@dp.callback_query(F.data.startswith("clickamt:"))
async def click_amount_chosen(callback: types.CallbackQuery, state: FSMContext):
    try:
        amount = int(callback.data.split(":", 1)[1])
    except ValueError:
        await callback.answer()
        return
    if not CLICK_PROVIDER_TOKEN or not CLICK_MIN <= amount <= CLICK_MAX:
        await callback.answer("Summa noto‘g‘ri", show_alert=True)
        return
    await state.clear()
    await send_click_invoice(callback.message.chat.id, callback.from_user.id, amount)
    await callback.answer()


@dp.pre_checkout_query()
async def pre_checkout(q: types.PreCheckoutQuery):
    ok = (q.invoice_payload.startswith("topup:") and q.currency == "UZS"
          and CLICK_MIN * 100 <= q.total_amount <= CLICK_MAX * 100)
    await q.answer(ok=ok, error_message=None if ok else "To‘lov ma’lumotlari noto‘g‘ri. Qaytadan urinib ko‘ring.")


# Muhim: bu handler holat (state) ishlovchilaridan OLDIN turishi kerak — pul albatta hisobga tushsin
@dp.message(F.successful_payment)
async def successful_payment(message: types.Message, state: FSMContext):
    sp = message.successful_payment
    user = message.from_user
    uid = user.id
    ensure_user(uid, user.username or "", user.full_name or "")
    amount = sp.total_amount // 100
    with conn:
        ins = conn.execute(
            "INSERT OR IGNORE INTO payments(charge_id,user_id,amount,provider_charge_id,payload,created_at) VALUES(?,?,?,?,?,?)",
            (sp.telegram_payment_charge_id, uid, amount, sp.provider_payment_charge_id, sp.invoice_payload,
             datetime.now().isoformat(timespec="seconds")),
        )
        if ins.rowcount == 1:
            conn.execute("UPDATE users SET balance=balance+? WHERE user_id=?", (amount, uid))
    if ins.rowcount != 1:
        return  # bu to'lov allaqachon hisobga olingan
    await state.clear()
    await message.answer("🎉")
    await message.answer(
        f"✅ <b>To‘lov qabul qilindi!</b>\n💰 +{fmt(amount)} so‘m\n💳 Balansingiz: <b>{fmt(get_balance(uid))} so‘m</b>",
        reply_markup=main_menu(uid),
    )
    uname = f"@{html.escape(user.username)}" if user.username else "ko‘rsatilmagan"
    await notify_channel(
        ORDER_CHANNEL,
        "💳 <b>CLICK TO‘LOVI</b>\n━━━━━━━━━━━━━━━\n"
        f"👤 {html.escape(user.full_name or '—')} ({uname})\n🆔 <code>{uid}</code>\n"
        f"💰 Summa: <b>{fmt(amount)} so‘m</b>\n📅 {now_uz()}\n"
        f"🧾 <code>{html.escape(sp.telegram_payment_charge_id)}</code>",
    )


def _has_custom_emoji(m: types.Message) -> bool:
    return bool(m.entities) and any(e.type == "custom_emoji" for e in m.entities)


def _slice16(b: bytes, start: int, end: int) -> str:
    """Telegram offsetlari UTF-16 birlikda: shunga mos kesish."""
    return b[start * 2:end * 2].decode("utf-16-le", errors="ignore")


@dp.message(Command("emojilist"), F.from_user.id == ADMIN_ID)
async def admin_emoji_list(message: types.Message):
    """Admin: saqlangan emojilar ro'yxati (har biri o'zining animatsiyali ko'rinishida chiqadi)."""
    if not EMOJI_IDS:
        await message.answer("Ro‘yxat bo‘sh.")
        return
    lines = [f"{k} → <code>{v}</code>" for k, v in EMOJI_IDS.items()]
    for i in range(0, len(lines), 40):
        head = f"🎭 <b>Saqlangan emojilar: {len(lines)} ta</b>\n" if i == 0 else ""
        await message.answer(head + "\n".join(lines[i:i + 40]))
    await message.answer("O‘chirish: <code>/emojidel ✨</code> (bir nechtasini bo‘sh joy bilan yozing: <code>/emojidel ✨ 🎁</code>)")


@dp.message(Command("emojidel"), F.from_user.id == ADMIN_ID)
async def admin_emoji_del(message: types.Message):
    """
    Admin: animatsiyali emojini ro'yxatdan o'chiradi (oddiy ko'rinishga qaytadi).
      /emojidel ✨            - oddiy emoji yozsangiz, unga bog'langani o'chadi
      /emojidel <premium>     - premium emojining o'zini yuborsangiz, aynan o'sha o'chadi
    """
    text = message.text or ""
    b = text.encode("utf-16-le")
    ents = sorted((e for e in (message.entities or []) if e.type == "custom_emoji"), key=lambda e: e.offset)
    ids = {e.custom_emoji_id for e in ents}
    # premium emoji o'rnidagi zaxira belgilarni tashlab, qolgan matnni olamiz (tasodifan boshqasini o'chirmaslik uchun)
    rest, pos = "", 0
    for e in ents:
        rest += _slice16(b, pos, e.offset)
        pos = e.offset + e.length
    rest += _slice16(b, pos, len(b) // 2)
    rest = re.sub(r"^/emojidel(@\w+)?", "", rest.strip())
    plain = _base(rest)
    gone = [k for k, v in list(EMOJI_IDS.items()) if v in ids or k in plain]
    if not gone:
        await message.answer(
            "Ro‘yxatda bunday emoji topilmadi.\n\nFoydalanish:\n"
            "• <code>/emojidel ✨</code> (oddiy emoji)\n• <code>/emojidel</code> + o‘chirmoqchi bo‘lgan <b>premium emojining o‘zi</b>\n"
            "Ro‘yxat: /emojilist")
        return
    for k in gone:
        EMOJI_IDS.pop(k, None)
    save_emoji_ids()
    await message.answer(f"🗑 O‘chirildi: {len(gone)} ta ({' '.join(gone)})\nQolgan: {len(EMOJI_IDS)} ta. /start bilan tekshiring.")


@dp.message(Command("emojion"), F.from_user.id == ADMIN_ID)
async def admin_emoji_on(message: types.Message):
    """Admin: o'chib qolgan animatsiyali emojini qayta yoqadi (botni qayta ishga tushirmasdan)."""
    global EMOJI_OK, BTN_ICON_OK, EMOJI_OFF_UNTIL
    EMOJI_OK = BTN_ICON_OK = True
    EMOJI_OFF_UNTIL = 0.0
    await message.answer(f"✅ Animatsiyali emoji yoqildi. Saqlangan emojilar: {len(EMOJI_IDS)} ta.")


@dp.message(StateFilter(None), F.from_user.id == ADMIN_ID, _has_custom_emoji)
async def admin_collect_emoji(message: types.Message):
    """
    Admin animatsiyali emoji yuboradi. Ikki usul:
      1) Juftlik:  ✨ [ikonka]  🌐 [ikonka]  📱 [ikonka]  — har bir oddiy emoji o'zidan keyingi ikonkaga almashadi
      2) Faqat ikonka — u o'zining asl emojisiga almashadi
    """
    text = message.text or ""
    b = text.encode("utf-16-le")
    ents = [e for e in message.entities if e.type == "custom_emoji"]
    ranges = [(e.offset, e.offset + e.length) for e in ents]

    def in_custom(pos: int) -> bool:
        return any(r0 <= pos < r1 for r0, r1 in ranges)

    found = {}
    for e in ents:
        k = e.offset
        while k > 0 and _slice16(b, k - 1, k).isspace():
            k -= 1
        target = None
        if k > 0 and not in_custom(k - 1):
            t = k
            while t > 0 and not _slice16(b, t - 1, t).isspace() and not in_custom(t - 1):
                t -= 1
            target = _slice16(b, t, k)
        if not target or any(c.isalnum() for c in target) or not _is_emoji_key(_base(target)):
            target = _slice16(b, e.offset, e.offset + e.length)  # ikonkaning o'z emojisi
        found[_base(target)] = e.custom_emoji_id

    global EMOJI_OK
    EMOJI_OK = True
    EMOJI_IDS.update(found)
    save_emoji_ids()
    lines = "\n".join(f"{ch} → <code>{cid}</code>" for ch, cid in found.items())
    await message.answer(
        f"✅ {len(found)} ta animatsiyali emoji saqlandi (jami: {len(EMOJI_IDS)}):\n{lines}\n\n"
        "Yana yuborishingiz mumkin. Tayyor bo‘lgach /start bosib ko‘ring."
    )


EMOJI_SLOTS = ["✨", "🌐", "⚡", "📱", "🎮", "💳", "👥", "💰", "👇", "🤖", "👋", "🎉", "🏆", "📩", "✅", "❌", "⚠", "🔢", "🎲", "🪙", "🧠", "✊", "🎁", "📝", "📸", "✈", "🔴", "📊", "📌", "🔗", "🆔", "👤", "📅", "📨", "🧾", "⏳", "🎯", "🏠", "📋", "🗑", "➕", "📢", "⚙", "🔥", "❤", "👍", "👁", "🔄", "🔁", "🧹", "💻", "🗓", "📚", "✍", "💼", "🧩", "😎", "😔", "🤝", "🦅", "🪨", "📄", "✂"]


@dp.message(Command("emoji"), F.from_user.id == ADMIN_ID)
async def admin_emoji_info(message: types.Message):
    have = [e for e in EMOJI_SLOTS if _base(e) in EMOJI_IDS]
    missing = [e for e in EMOJI_SLOTS if _base(e) not in EMOJI_IDS]
    await message.answer(
        "🎞 <b>Animatsiyali emoji sozlash</b>\n\n"
        f"Saqlangan: {' '.join(have) if have else '—'}\n"
        f"Hali yo‘q: {' '.join(missing) if missing else '—'}\n\n"
        "<b>Qanday qo‘shiladi:</b>\n"
        "1) Premium akkauntingizdan shu botga xabar yozing.\n"
        "2) Avval oddiy emoji, keyin bo‘sh joy, keyin emoji panelidan tanlangan animatsiyali ikonka. "
        "Masalan: «✨ [ikonka] 🌐 [ikonka] 📱 [ikonka]».\n"
        "3) Bot hammasini saqlaydi. /start bosib tekshiring.\n\n"
        "/emojiclear — hammasini o‘chirish."
    )


EMOJI_PACK_RE = re.compile(r"t\.me/addemoji/([A-Za-z0-9_]+)")


def _has_pack_link(m: types.Message) -> bool:
    return bool(m.text) and bool(EMOJI_PACK_RE.search(m.text))


@dp.message(F.from_user.id == ADMIN_ID, _has_pack_link)
async def admin_emoji_pack(message: types.Message):
    """Admin emoji paketi havolasini (t.me/addemoji/NOM) yuborsa, bot paketdagi mos emojilarni avtomatik saqlaydi."""
    name = EMOJI_PACK_RE.search(message.text).group(1)
    try:
        pack_set = await bot.get_sticker_set(name)
    except Exception:
        logging.warning("Emoji paketi olinmadi: %s", name, exc_info=True)
        await message.answer("⚠️ Paket topilmadi. Havolani tekshiring (t.me/addemoji/...).")
        return
    slot_keys = {_base(e) for e in EMOJI_SLOTS}
    found = {}
    for st in pack_set.stickers:
        if st.custom_emoji_id and st.emoji:
            key = _base(st.emoji)
            if key in slot_keys and key not in found:  # har bir emojidan birinchisi
                found[key] = st.custom_emoji_id
    total = len(pack_set.stickers)
    if not found:
        await message.answer(
            f"ℹ️ «{html.escape(pack_set.title)}» paketida {total} ta emoji bor, lekin botda ishlatiladigan "
            "emojilarga (✨ 🌐 📱 🎮 💳 ...) mos keladigani topilmadi.\n\n"
            "Bu paket logotip/belgilar to‘plami bo‘lishi mumkin. Oddiy emoji to‘plami (Apple uslubidagi, "
            "animatsiyali) paketini yuboring, yoki ikonkalarni «✨ [ikonka]» juftligi ko‘rinishida yuboring."
        )
        return
    global EMOJI_OK
    EMOJI_OK = True
    EMOJI_IDS.update(found)
    save_emoji_ids()
    await message.answer(
        f"✅ «{html.escape(pack_set.title)}» paketidan {len(found)} ta emoji saqlandi "
        f"(paketda jami {total} ta):\n{' '.join(found)}\n\n"
        "/start bosib tekshiring. Yoqmasa: /emojiclear."
    )


@dp.message(Command("emojitest"), F.from_user.id == ADMIN_ID)
async def admin_emoji_test(message: types.Message):
    """Diagnostika: animatsiyali emoji nega ko'rinmayotganini aniqlash uchun."""
    if not EMOJI_IDS:
        await message.answer("ℹ️ Avval emoji saqlang (paket havolasi yoki «✨ [ikonka]» yuboring).")
        return
    ch, cid = next(iter(EMOJI_IDS.items()))
    # 1) Bot almashtirishni to'g'ri qilyaptimi? (kodni oddiy matn qilib ko'rsatamiz)
    await message.answer(f"1) Almashtirish natijasi (kod):\n{apply_custom_emoji(ch + ' Sinov')}", parse_mode=None)
    # 2) HTML usuli
    try:
        await bot.send_message(message.chat.id, f'2) <tg-emoji emoji-id="{cid}">{ch}</tg-emoji> HTML usuli')
    except Exception as e:
        await message.answer(f"2) HTML usuli xato berdi: {e}", parse_mode=None)
    # 3) Entity usuli
    try:
        length = len(ch.encode("utf-16-le")) // 2
        await bot.send_message(
            message.chat.id, f"{ch} 3) entity usuli", parse_mode=None,
            entities=[types.MessageEntity(type="custom_emoji", offset=0, length=length, custom_emoji_id=cid)],
        )
    except Exception as e:
        await message.answer(f"3) Entity usuli xato berdi: {e}", parse_mode=None)
    await message.answer(
        "ℹ️ 2- va 3-xabarda emoji <b>oddiy</b> ko‘rinsa, Telegram botingizga animatsiyali emoji "
        "yuborishga ruxsat bermayapti (kod to‘g‘ri ishlayapti). Animatsiyali bo‘lsa, ruxsat bor."
    )


@dp.message(Command("resetgames"), F.from_user.id == ADMIN_ID)
async def admin_reset_games(message: types.Message, command: CommandObject):
    """Admin: o'yin limitlarini tiklash (sinash uchun). /resetgames — o'zingiz, /resetgames 123456 — boshqa foydalanuvchi."""
    arg = (command.args or "").strip()
    uid = int(arg) if arg.isdigit() else message.from_user.id
    with conn:
        conn.execute("DELETE FROM game_plays WHERE user_id=?", (uid,))
    await message.answer(f"🔄 {uid} uchun o‘yin imkoniyatlari tiklandi.")


@dp.message(Command("resetlimit"), F.from_user.id == ADMIN_ID)
async def admin_reset_limit(message: types.Message, command: CommandObject):
    """Admin: o'yin limitini tiklash. /resetlimit (o'zingiz uchun) yoki /resetlimit 123456789"""
    arg = (command.args or "").strip()
    uid = int(arg) if arg.isdigit() else message.from_user.id
    with conn:
        conn.execute("DELETE FROM game_plays WHERE user_id=?", (uid,))
    await message.answer(f"✅ {uid} uchun o‘yin limiti tiklandi.")


@dp.message(Command("emojilist"), F.from_user.id == ADMIN_ID)
async def admin_emoji_list(message: types.Message):
    """Saqlangan animatsiyali emojilarni ko'rsatadi: chapda oddiy, o'ngda animatsiyali."""
    if not EMOJI_IDS:
        await message.answer("Saqlangan animatsiyali emoji yo‘q.")
        return
    items = list(EMOJI_IDS.items())
    for i in range(0, len(items), 40):
        text, ents = "", []
        for ch, cid in items[i:i + 40]:
            text += f"{ch}  →  "
            ents.append(types.MessageEntity(type="custom_emoji", offset=len(text.encode("utf-16-le")) // 2,
                                            length=len(ch.encode("utf-16-le")) // 2, custom_emoji_id=cid))
            text += ch + "\n"
        await bot.send_message(message.chat.id, text, entities=ents, parse_mode=None)
    await message.answer("Noto‘g‘ri ko‘ringanini o‘chirish: <code>/emojidel 📸 📞</code>\nHammasini: /emojiclear")


@dp.message(Command("emojidel"), F.from_user.id == ADMIN_ID)
async def admin_emoji_del(message: types.Message, command: CommandObject):
    arg = (command.args or "").replace("\ufe0f", "")
    removed = [k for k in list(EMOJI_IDS) if k in arg]
    for k in removed:
        EMOJI_IDS.pop(k, None)
    save_emoji_ids()
    await message.answer(f"🗑 O‘chirildi: {' '.join(removed) or '—'}\nQolgan: {len(EMOJI_IDS)} ta")


@dp.message(Command("emojiclear"), F.from_user.id == ADMIN_ID)
async def admin_emoji_clear(message: types.Message):
    EMOJI_IDS.clear()
    save_emoji_ids()
    await message.answer("🧹 Animatsiyali emojilar tozalandi (oddiy emoji ishlaydi).")


@dp.message(F.sticker, F.from_user.id == ADMIN_ID)
async def admin_sticker_id(message: types.Message):
    """Admin botga stiker yuborsa, uning file_id sini qaytaradi (WELCOME_STICKER uchun)."""
    await message.answer(
        "🎞 Stiker file_id:\n"
        f"<code>{message.sticker.file_id}</code>\n\n"
        "Buni .env ga qo‘ying:\n"
        f"<code>WELCOME_STICKER={message.sticker.file_id}</code>"
    )


# ----- menyu tugmalari: ular har doim holatdan (state) ustun turadi -----
# ===================== BO'LIMLAR: Sun'iy intellekt, 2-bo'lim, Prank =====================
PRANK_URL = "https://t.me/tuzoqchibot"
# Quyidagi izohni @tuzoqchibot vazifasiga qarab o'zingiz tahrirlang:
PRANK_DESC = (
    "Bu bot do‘stlaringiz bilan quvnoq hazil (prank) qilish uchun mo‘ljallangan. "
    "Havolani bosib botga kiring va ko‘rsatmalarga amal qiling. "
    "Hazil faqat yoqimli va zarar yetkazmaydigan bo‘lsin 😉"
)


def ai_section_kb():
    return ReplyKeyboardMarkup(
        keyboard=[
            [KB(text=BTN_AI), KB(text=BTN_TEXT)],
            [KB(text=BTN_IMG), KB(text=BTN_ASSIST)],
            [KB(text=BTN_HOME)],
        ],
        resize_keyboard=True, input_field_placeholder="👇 Xizmatni tanlang",
    )


def page2_kb():
    return ReplyKeyboardMarkup(
        keyboard=[
            [KB(text=BTN_STARS), KB(text=BTN_NUMBERS)],
            [KB(text=BTN_DONAT)],
            [KB(text=BTN_APPS), KB(text=BTN_DLGAMES)],
            [KB(text=BTN_PRANK)],
            [KB(text=BTN_PAGE1)],
        ],
        resize_keyboard=True, input_field_placeholder="👇 Tanlang",
    )


@dp.message(F.text == BTN_AISEC)
async def ai_section(message: types.Message, state: FSMContext):
    await state.clear()
    await message.answer(
        "🤖 <b>Sun‘iy intellekt</b>\n━━━━━━━━━━━━━━━\nKerakli xizmatni tanlang 👇",
        reply_markup=ai_section_kb(),
    )


@dp.message(F.text == BTN_PAGE2)
async def page2_menu(message: types.Message, state: FSMContext):
    await state.clear()
    await message.answer("📂 <b>2-bo‘lim</b>\n━━━━━━━━━━━━━━━\nKerakli bo‘limni tanlang 👇", reply_markup=page2_kb())


@dp.message(F.text == BTN_PAGE1)
async def page1_menu(message: types.Message, state: FSMContext):
    await state.clear()
    await message.answer("🏠 <b>1-bo‘lim</b>\nBo‘limni tanlang 👇", reply_markup=main_menu(message.from_user.id))


@dp.message(F.text == BTN_PRANK)
async def prank_menu(message: types.Message, state: FSMContext):
    await state.clear()
    kb = InlineKeyboardMarkup(inline_keyboard=[[IB(text="🔗 @tuzoqchibot ni ochish", url=PRANK_URL, style=STYLE_GREEN)]])
    await message.answer(
        "😈 <b>Prank</b>\n\n"
        f"🔗 {PRANK_URL}\n\n"
        f"ℹ️ {html.escape(PRANK_DESC)}",
        reply_markup=kb, disable_web_page_preview=True,
    )


@dp.message(F.text == BTN_AI)
async def ai_start(message: types.Message, state: FSMContext):
    await state.clear()
    await state.set_state(BotStates.ai_chat)
    await state.update_data(history=[])
    await message.answer(
        "🤖 <b>AI Suhbatdosh</b>\n"
        "Bu yerda menga <b>erkin yozishingiz</b> mumkin — istalgan savol bering.\n\n"
        "Yangi mavzu uchun «🧹 Yangi suhbat», chiqish uchun «🔙 Bosh Menyu» ni bosing.",
        reply_markup=ai_nav_kb(),
    )


@dp.message(F.text == BTN_TEXT)
async def translate_start(message: types.Message, state: FSMContext):
    await state.clear()
    await message.answer(
        "🌐 <b>Tarjimon</b>\nQaysi tilga tarjima qilamiz? 👇",
        reply_markup=lang_keyboard(),
    )


@dp.message(F.text == BTN_ASSIST)
async def assistant_start(message: types.Message, state: FSMContext):
    await state.clear()
    await message.answer(
        "⚡️ <b>Smart Asistent</b>\nQanday yordam kerak? Rejimni tanlang 👇",
        reply_markup=assist_keyboard(),
    )


@dp.message(F.text == BTN_IMG)
async def image_gen(message: types.Message, state: FSMContext):
    await state.clear()
    await message.answer("🎨 <b>Rasm generatori</b>\nBu bo‘lim hozircha ishlamayapti. Tez orada ishga tushadi! ⏳")


@dp.message(F.text == BTN_GAMES)
async def games_start(message: types.Message, state: FSMContext):
    await state.clear()
    lo, hi = min(p for p, _ in WHEEL_PRIZES), max(p for p, _ in WHEEL_PRIZES)
    await message.answer(
        "🎮 <b>Mini o‘yinlar</b>\n━━━━━━━━━━━━━━━\n"
        f"🎡 Har kuni bepul baraban aylantiring va <b>{fmt(lo)}–{fmt(hi)} so‘m</b> bonus yuting!\n"
        f"⏳ Bonus har {BONUS_COOLDOWN_H} soatda yangilanadi.\n\nBoshlash uchun tugmani bosing 👇",
        reply_markup=games_keyboard(),
    )


@dp.message(F.text == BTN_CONTACT)
async def contact_start(message: types.Message, state: FSMContext):
    await state.clear()
    await state.set_state(BotStates.contact)
    await message.answer(
        "📩 <b>Admin bilan bog‘lanish</b>\nXabaringizni yozing (matn, rasm yoki fayl) — adminga yetkazaman.\n"
        "Bekor qilish uchun «⬅️ Ortga» yoki «🔙 Bosh Menyu» ni bosing.",
        reply_markup=nav_kb(),
    )


@dp.message(F.text == BTN_PROMO)
async def promo_start(message: types.Message, state: FSMContext):
    await state.clear()
    await state.set_state(BotStates.promo)
    await message.answer("🎁 Promokodni yuboring:", reply_markup=nav_kb())


@dp.message(F.text == BTN_BAL)
async def balance_section(message: types.Message, state: FSMContext):
    await state.clear()
    balance = ensure_user(message.from_user.id, message.from_user.username or "", message.from_user.full_name or "")
    grow = conn.execute("SELECT game_tiyin FROM users WHERE user_id=?", (message.from_user.id,)).fetchone()
    extra = f"\n🎮 O‘yin bonusi: {grow['game_tiyin'] / 100:.2f} so‘m (1 so‘mga yetganda balansga qo‘shiladi)" if grow and grow["game_tiyin"] else ""
    await message.answer(
        f"💳 <b>Balansingiz:</b> {fmt(balance)} so‘m{extra}\n\nTo‘ldirish yoki do‘st taklif qilish uchun tugmani bosing 👇",
        reply_markup=balance_keyboard(),
    )


@dp.message(F.text == BTN_SMM)
async def smm_section(message: types.Message, state: FSMContext):
    await state.clear()
    await message.answer("📱 <b>SMM xizmatlari</b>\nQaysi platformani tanlaysiz?", reply_markup=smm_menu())


# ===================== TELEGRAM PREMIUM =====================
PREMIUM_MONTHS = (3, 6, 12)
# TAXMINIY narxlar (tekshirilmagan): 3 oy = sizning misolingiz (155 000); 6 va 12 oy Telegramning Stars nisbati
# (1000 : 1500 : 2500) bo'yicha hisoblangan. Haqiqiy so'm narxini Telegram ilovasida ko'rib, /setpremium bilan kiriting.
PREMIUM_DEFAULT_TG_PRICE = {3: 155000, 6: 232500, 12: 387500}
USERNAME_RE = re.compile(r"^@?([A-Za-z][A-Za-z0-9_]{4,31})$")


def premium_tg_price(months: int) -> int:
    v = get_setting(f"premium_tg_{months}")
    return int(v) if v and v.isdigit() else PREMIUM_DEFAULT_TG_PRICE[months]


def premium_price(months: int) -> int:
    """Bizning narx = Telegram narxi - PREMIUM_DISCOUNT + PREMIUM_MARKUP."""
    return max(1000, premium_tg_price(months) - PREMIUM_DISCOUNT + PREMIUM_MARKUP)


def premium_keyboard():
    rows = [[IB(text=f"⭐ {m} oylik — {fmt(premium_price(m))} so‘m" + (" 🔜" if m in PREMIUM_DISABLED_MONTHS else ""), callback_data=f"prem:{m}")] for m in PREMIUM_MONTHS]
    return InlineKeyboardMarkup(inline_keyboard=rows)


@dp.message(F.text == BTN_PREMIUM)
async def premium_menu(message: types.Message, state: FSMContext):
    await state.clear()
    await message.answer(
        "⭐ <b>Telegram Premium</b>\n\n"
        "Premium sovg‘a sifatida akkauntingizga ulanadi — parol kerak emas, faqat <b>@username</b> yetarli.\n"
        "Muddatni tanlang 👇",
        reply_markup=premium_keyboard(),
    )


@dp.callback_query(F.data.startswith("prem:"))
async def premium_chosen(callback: types.CallbackQuery, state: FSMContext):
    try:
        months = int(callback.data.split(":", 1)[1])
    except ValueError:
        months = 0
    if months not in PREMIUM_MONTHS:
        await callback.answer("Tarif topilmadi", show_alert=True)
        return
    if months in PREMIUM_DISABLED_MONTHS:
        await state.clear()
        await callback.message.answer(
            "🚧 <b>Tez orada!</b>\n\n"
            f"⭐ {months} oylik Telegram Premium hozircha ishlamayapti.\n"
            "🔜 Yaqinda qo‘shiladi — kuzatib boring!\n\n"
            "💡 Boshqa muddatlarni tanlashingiz mumkin 👇",
            reply_markup=premium_keyboard(),
        )
        await callback.answer()
        return
    price = premium_price(months)
    await state.clear()
    await state.update_data(prem_months=months, prem_price=price)
    await state.set_state(BotStates.premium_user)
    await callback.message.answer(
        f"⭐ <b>Telegram Premium — {months} oy</b>\nNarx: <b>{fmt(price)} so‘m</b>\n\n"
        "Premium ulanadigan akkauntning <b>@username</b> ini yuboring (masalan: @username):"
    )
    await callback.answer()


@dp.message(BotStates.premium_user)
async def premium_username(message: types.Message, state: FSMContext):
    m = USERNAME_RE.match((message.text or "").strip())
    if not m:
        await message.answer("⚠️ Username noto‘g‘ri. Masalan: @username (5–32 belgi: lotin harf, raqam, _).")
        return
    target = "@" + m.group(1)
    valid, _nm = await check_username_api(target)
    if valid is False:
        await message.answer("⚠️ Bu @username topilmadi yoki shaxsiy akkaunt emas (kanal/guruh bo‘lmasin). Qaytadan yozing.")
        return
    data = await state.get_data()
    months, price = data.get("prem_months"), data.get("prem_price")
    if months not in PREMIUM_MONTHS or not isinstance(price, int):
        await state.clear()
        await message.answer("Ma’lumot eskirgan. Qaytadan boshlang.", reply_markup=main_menu(message.from_user.id))
        return
    await state.update_data(prem_user=target)
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [IB(text="✅ Tasdiqlash va to‘lash", callback_data="confirm_prem")],
        [IB(text="❌ Bekor qilish", callback_data="cancel_prem")],
    ])
    await message.answer(
        "📋 <b>BUYURTMA TAFSILOTLARI</b>\n\n"
        f"⭐ Xizmat: Telegram Premium — {months} oy\n"
        f"👤 Akkaunt: {html.escape(target)}\n"
        f"💰 Narx: {fmt(price)} so‘m\n"
        f"💳 Balansingiz: {fmt(get_balance(message.from_user.id))} so‘m",
        reply_markup=kb,
    )


@dp.callback_query(F.data == "cancel_prem")
async def cancel_prem(callback: types.CallbackQuery, state: FSMContext):
    await state.clear()
    await callback.message.edit_text("❌ Buyurtma bekor qilindi.")
    await callback.answer()


@dp.callback_query(F.data == "confirm_prem")
async def confirm_prem(callback: types.CallbackQuery, state: FSMContext):
    user = callback.from_user
    data = await state.get_data()
    months, target, price = data.get("prem_months"), data.get("prem_user"), data.get("prem_price")
    if months not in PREMIUM_MONTHS or not target or not isinstance(price, int):
        await callback.answer("Buyurtma ma’lumotlari topilmadi. Qaytadan boshlang.", show_alert=True)
        await state.clear()
        return
    await state.clear()  # ikki marta bosishdan himoya
    if not purchase_rate_ok():
        await callback.message.answer("⏳ Hozir buyurtmalar ko‘p. 1 daqiqadan keyin qayta urinib ko‘ring.")
        await callback.answer()
        return
    if not deduct_balance_if_sufficient(user.id, price):
        await callback.message.answer(
            f"❌ Mablag‘ yetarli emas. Balans: {fmt(get_balance(user.id))} so‘m. Kerak: {fmt(price)} so‘m.\n"
            "💳 Balansni «💳 Balans» bo‘limidan to‘ldiring."
        )
        await callback.answer()
        return
    with conn:
        cur = conn.execute(
            "INSERT INTO orders(user_id,service_key,service_name,amount,link,price,status,created_at) VALUES(?,?,?,?,?,?,?,?)",
            (user.id, f"premium_{months}", f"⭐ Telegram Premium — {months} oy", months, target, price, "processing",
             datetime.now().isoformat(timespec="seconds")),
        )
        order_id = cur.lastrowid
    kind, info = await api_purchase("premium", f"vx-prem-{order_id}", user.id, username=target.lstrip("@"), months=months)
    await _finish_api_order(
        callback, user, order_id, price, kind, info, tag="⭐", title="Premium buyurtma",
        detail=f"⭐ <b>Xizmat:</b> Telegram Premium — {months} oy\n🎯 <b>Akkaunt:</b> {html.escape(target)}\n", sync=True,
        done_text=f"Telegram Premium ({months} oy) {target} akkauntiga ulandi!",
    )


@dp.message(Command("setpremium"), F.from_user.id == ADMIN_ID)
async def admin_set_premium(message: types.Message, command: CommandObject):
    """/setpremium 3 155000  -> 3 oylik Telegram narxi 155 000; bizda 154 900 bo'ladi."""
    args = (command.args or "").split()
    if len(args) == 2 and args[0] in ("3", "6", "12") and args[1].isdigit() and int(args[1]) >= 1000:
        set_setting(f"premium_tg_{args[0]}", int(args[1]))
        await message.answer(
            f"✅ {args[0]} oylik: Telegram narxi {fmt(int(args[1]))} so‘m → bizda {fmt(premium_price(int(args[0])))} so‘m"
        )
        return
    lines = "\n".join(
        f"• {m} oy: Telegram {fmt(premium_tg_price(m))} → bizda {fmt(premium_price(m))} so‘m" for m in PREMIUM_MONTHS
    )
    await message.answer(
        f"⭐ <b>Premium narxlari</b>\n{lines}\n\n"
        "O‘zgartirish: <code>/setpremium 3 155000</code>\n"
        "(Telegramdagi so‘m narxini yozing, bot unga " f"{fmt(PREMIUM_MARKUP - PREMIUM_DISCOUNT)} so‘m ustama qo‘shadi.)"
    )


# ===================== KO'RINMAS HIKOYA (bepul, faqat ochiq akkauntlar) =====================
conn.execute('''CREATE TABLE IF NOT EXISTS story_requests (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    ig_username TEXT NOT NULL,
    day TEXT NOT NULL,
    created_at TEXT NOT NULL
)''')
conn.commit()

_IG_RESERVED = {"stories", "p", "reel", "reels", "explore", "accounts", "tv", "direct", "about", "developer", "legal"}
_MEDIA_HINT = (".mp4", ".jpg", ".jpeg", ".png", ".webp", "cdninstagram", "fbcdn", "scontent")
_story_last_alert = 0.0
_STORY_LAST_ERR = ""   # oxirgi API xatosining sababi (admin ko'rishi uchun)


def parse_ig_username(text: str):
    """Instagram havolasi yoki @username dan akkaunt nomini ajratadi; noto'g'ri bo'lsa None."""
    t = (text or "").strip()
    if not t:
        return None
    if "instagram.com" in t.lower():
        if not t.lower().startswith("http"):
            t = "https://" + t
        parsed = urlparse(t)
        if not parsed.netloc.lower().endswith("instagram.com"):
            return None
        parts = [x for x in parsed.path.split("/") if x]
        if not parts:
            return None
        if parts[0].lower() == "stories" and len(parts) > 1:
            cand = parts[1]
        elif parts[0].lower() in _IG_RESERVED:
            return None
        else:
            cand = parts[0]
    else:
        cand = t.lstrip("@")
    return cand.lower() if re.fullmatch(r"[A-Za-z0-9._]{1,30}", cand) else None


def _is_media_url(v) -> bool:
    return isinstance(v, str) and v.startswith("http") and any(h in v.lower() for h in _MEDIA_HINT)


def extract_story_media(data, out=None, seen=None):
    """API javobidan (JSON) media havolalarini umumiy usulda yig'adi: [(tur, url), ...].
    Aniq provayder tanlangach, javob namunasiga qarab moslashtiriladi."""
    out = [] if out is None else out
    seen = set() if seen is None else seen
    if isinstance(data, dict):
        vv = data.get("video_versions")
        if isinstance(vv, list) and vv and isinstance(vv[0], dict) and _is_media_url(vv[0].get("url")):
            u = vv[0]["url"]
            if u not in seen:
                seen.add(u)
                out.append(("video", u))
            return out
        iv = data.get("image_versions2")
        cands = iv.get("candidates") if isinstance(iv, dict) else None
        if isinstance(cands, list) and cands and isinstance(cands[0], dict) and _is_media_url(cands[0].get("url")):
            u = cands[0]["url"]
            if u not in seen:
                seen.add(u)
                out.append(("photo", u))
            return out
        urls = [(k, v) for k, v in data.items() if _is_media_url(v)]
        if urls:
            vids = [v for k, v in urls if ".mp4" in v.lower() or "video" in k.lower()]
            pick = vids[0] if vids else urls[0][1]
            if pick not in seen:
                seen.add(pick)
                out.append(("video" if vids else "photo", pick))
        for v in data.values():
            if isinstance(v, (dict, list)):
                extract_story_media(v, out, seen)
    elif isinstance(data, list):
        for v in data:
            extract_story_media(v, out, seen)
    return out


async def _story_request(value: str):
    """API'ga bitta so'rov yuboradi: (status, data)."""
    headers = {STORY_API_KEY_HEADER: STORY_API_KEY}
    if STORY_API_HOST:
        headers["x-rapidapi-host"] = STORY_API_HOST
    session = await get_session()
    if STORY_API_METHOD == "POST":
        try:
            form = aiohttp.FormData(default_to_multipart=True)
        except TypeError:  # eski aiohttp
            form = aiohttp.FormData()
        form.add_field(STORY_API_FIELD, value)
        req = session.post(STORY_API_URL, data=form, headers=headers)
    else:
        req = session.get(STORY_API_URL.replace("{username}", quote(value)), headers=headers)
    async with req as resp:
        status = resp.status
        data = await resp.json(content_type=None)
    return status, data


async def fetch_public_stories(username: str):
    """(items, error) qaytaradi. error: None | 'not_configured' | 'service' | 'private'."""
    global _STORY_LAST_ERR
    if not STORY_API_URL or not STORY_API_KEY:
        return None, "not_configured"
    # Nuqtali nomlar (masalan school.11.b) ba'zan havola deb tushuniladi: avval to'liq havola bilan, keyin oddiy nom bilan sinaymiz
    attempts = [f"https://www.instagram.com/{username}/", username] if "." in username else [username]
    for value in attempts:
        try:
            status, data = await _story_request(value)
        except Exception as e:
            logging.exception("Hikoya API so'rovi bajarilmadi")
            _STORY_LAST_ERR = f"{type(e).__name__}: {e}"
            return None, "service"
        if status in (401, 402, 403, 429) or status >= 500:
            logging.error("Hikoya API xatosi: HTTP %s %s", status, str(data)[:300])
            _STORY_LAST_ERR = f"HTTP {status}: {str(data)[:250]}"
            return None, "service"
        if status == 404:
            logging.info("Hikoya API 404 (%s): %s", value, str(data)[:300])
            continue
        if isinstance(data, dict):
            msg = str(data.get("error") or data.get("message") or "").lower()
            if "private" in msg or "not found" in msg or "does not exist" in msg:
                logging.info("Hikoya API: akkaunt topilmadi/yopiq (%s): %s", value, str(data)[:300])
                continue
        items = extract_story_media(data)[:STORY_MAX_ITEMS]
        if not items:
            logging.info("Hikoya API javobida media topilmadi (%s): %s", value, str(data)[:600])
        return items, None
    return None, "private"


async def _download(url: str, limit: int = 45 * 1024 * 1024) -> bytes:
    session = await get_session()
    async with session.get(url) as r:
        if r.status != 200:
            raise RuntimeError(f"HTTP {r.status}")
        if r.content_length and r.content_length > limit:
            raise RuntimeError("fayl juda katta")
        data = await r.read()
    if len(data) > limit:
        raise RuntimeError("fayl juda katta")
    return data


async def send_story_item(message: types.Message, kind: str, url: str):
    send = message.answer_video if kind == "video" else message.answer_photo
    try:
        await send(url)
        return
    except Exception:
        logging.info("Havola orqali yuborilmadi, yuklab yuboriladi")
    data = await _download(url)
    await send(BufferedInputFile(data, filename="story.mp4" if kind == "video" else "story.jpg"))


@dp.message(F.text == BTN_STORY)
async def story_menu(message: types.Message, state: FSMContext):
    await state.clear()
    if not STORY_API_URL or not STORY_API_KEY:
        hint = "\n\n🛠 <i>Admin uchun: .env ga STORY_API_KEY=... ni yozing.</i>" if message.from_user.id == ADMIN_ID else ""
        await message.answer(
            "🚧 <b>Tez orada!</b>\n\n"
            "👻 «Ko‘rinmas hikoya» hozircha ishga tushirilmoqda.\n"
            "🔜 Yaqinda qo‘shiladi — kuzatib boring!" + hint
        )
        return
    await state.set_state(BotStates.story_user)
    limit = f"Kuniga {STORY_DAILY_LIMIT} ta so‘rov." if STORY_DAILY_LIMIT else ""
    await message.answer(
        "👻 <b>Ko‘rinmas hikoya</b> — <b>bepul</b>\n\n"
        "Instagram <b>ochiq</b> akkaunt havolasini yoki @username ni yuboring, faol hikoyalarini yuklab beraman.\n\n"
        "⚠️ Yopiq akkauntlar ishlamaydi. Hikoyalarni egasining ruxsatisiz tarqatmang.\n"
        f"📅 {limit}\n\n"
        "Masalan: <code>@username</code> yoki <code>https://instagram.com/username</code>",
        reply_markup=nav_kb(),
    )


@dp.message(BotStates.story_user)
async def story_process(message: types.Message, state: FSMContext):
    global _story_last_alert
    username = parse_ig_username(message.text or "")
    if not username:
        await message.answer("⚠️ Akkaunt nomi yoki Instagram havolasini yuboring. Masalan: @username")
        return
    if not STORY_API_URL or not STORY_API_KEY:
        await state.clear()
        await message.answer("🚧 <b>Tez orada!</b>\n\n👻 Bu xizmat hozircha ishga tushirilmoqda. Yaqinda qo‘shiladi 🔜", reply_markup=main_menu(message.from_user.id))
        return
    uid = message.from_user.id
    today = datetime.now(UZ_TZ).strftime("%Y-%m-%d")
    used = conn.execute("SELECT COUNT(*) AS n FROM story_requests WHERE user_id=? AND day=?", (uid, today)).fetchone()["n"]
    if STORY_DAILY_LIMIT and used >= STORY_DAILY_LIMIT and uid != ADMIN_ID:
        await message.answer("ℹ️ Bugungi bepul limit tugadi. Ertaga yana urinib ko‘ring.")
        return
    with conn:
        cur = conn.execute(
            "INSERT INTO story_requests(user_id,ig_username,day,created_at) VALUES(?,?,?,?)",
            (uid, username, today, datetime.now().isoformat(timespec="seconds")),
        )
        req_id = cur.lastrowid
    await message.answer(f"⏳ <b>@{html.escape(username)}</b> hikoyalari qidirilmoqda...")
    await bot.send_chat_action(message.chat.id, "upload_video")
    items, err = await fetch_public_stories(username)
    if err == "service":
        with conn:  # xizmat xatosida foydalanuvchi limitidan ayirmaymiz
            conn.execute("DELETE FROM story_requests WHERE id=?", (req_id,))
        _why = f"\n\n🛠 <b>Sabab (faqat admin):</b>\n<code>{html.escape(_STORY_LAST_ERR[:300])}</code>" if uid == ADMIN_ID and _STORY_LAST_ERR else ""
        await message.answer("⚠️ Xizmat vaqtincha ishlamayapti. Birozdan keyin urinib ko‘ring." + _why)
        import time as _t
        if ADMIN_ID and _t.time() - _story_last_alert > 3600:
            _story_last_alert = _t.time()
            await notify_channel("", "⚠️ «Ko‘rinmas hikoya» API xato qaytardi.\n"
                                     f"Sabab: <code>{html.escape(_STORY_LAST_ERR[:300])}</code>\n"
                                     "(kalit, limit yoki URL ni tekshiring)")
        return
    if err == "private" or items is None:
        await message.answer("🔒 Akkaunt topilmadi yoki yopiq. Faqat ochiq akkauntlar ishlaydi.")
        return
    if not items:
        await message.answer(f"ℹ️ <b>@{html.escape(username)}</b> da hozir faol hikoya yo‘q (hikoya 24 soat turadi).")
        return
    sent = 0
    for kind, url in items:
        try:
            await send_story_item(message, kind, url)
            sent += 1
        except Exception:
            logging.warning("Hikoya elementi yuborilmadi", exc_info=True)
    if sent:
        await message.answer(f"✅ {sent} ta hikoya yuborildi.\nYana akkaunt yuborishingiz mumkin yoki menyudan chiqing.")
    else:
        with conn:
            conn.execute("DELETE FROM story_requests WHERE id=?", (req_id,))
        await message.answer("⚠️ Hikoyalarni yuborib bo‘lmadi. Keyinroq urinib ko‘ring.")


# ===================== KATALOG: ILOVALAR va O'YINLAR (admin yuklaydi) =====================
conn.execute('''CREATE TABLE IF NOT EXISTS catalog (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    kind TEXT NOT NULL,
    name TEXT NOT NULL,
    description TEXT,
    file_id TEXT,
    url TEXT,
    file_name TEXT,
    file_size INTEGER,
    downloads INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
)''')
conn.commit()

CAT_META = {
    "app": {"icon": "📲", "title": "Ilovalar", "one": "Ilova"},
    "game": {"icon": "📥", "title": "O‘yinlar", "one": "O‘yin"},
}
CAT_PAGE = 6


def human_size(n) -> str:
    if not n:
        return ""
    n = float(n)
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            return f"{n:.0f} {unit}" if unit in ("B", "KB") else f"{n:.1f} {unit}"
        n /= 1024


async def show_catalog(message: types.Message, state: FSMContext, kind: str, page: int = 0):
    """Katalogni pastki (reply) tugmalar ko'rinishida ko'rsatadi — SMM bo'limidagi kabi."""
    meta = CAT_META[kind]
    uid = message.chat.id
    total = conn.execute("SELECT COUNT(*) AS n FROM catalog WHERE kind=?", (kind,)).fetchone()["n"]
    if total == 0:
        await state.clear()
        await message.answer(
            f"{meta['icon']} <b>{meta['title']}</b>\n\n🚧 Hozircha bo‘sh. Yaqinda qo‘shiladi 🔜",
            reply_markup=page2_kb(),
        )
        return
    max_page = (total - 1) // CAT_PAGE
    page = max(0, min(page, max_page))
    rows = conn.execute(
        "SELECT id,name FROM catalog WHERE kind=? ORDER BY id DESC LIMIT ? OFFSET ?",
        (kind, CAT_PAGE, page * CAT_PAGE),
    ).fetchall()
    mapping, btns = {}, []
    for r in rows:
        text = f"{meta['icon']} {r['name']}"
        if text in mapping:
            text = f"{text} #{r['id']}"
        mapping[text] = r["id"]
        btns.append(KB(text=text, style=STYLE_GREEN))
    keyboard = [btns[i:i + 2] for i in range(0, len(btns), 2)]
    nav = []
    if page > 0:
        nav.append(KB(text="⬅️ Oldingi"))
    if page < max_page:
        nav.append(KB(text="Keyingi ➡️"))
    if nav:
        keyboard.append(nav)
    keyboard.append([KB(text=BTN_BACK), KB(text=BTN_HOME)])
    await state.set_state(BotStates.cat_browse)
    await state.update_data(br_kind=kind, br_page=page, br_map=mapping)
    await message.answer(
        f"{meta['icon']} <b>{meta['title']}</b>\n"
        "━━━━━━━━━━━━━━━\n"
        f"📦 Jami: <b>{total} ta</b>\n"
        "👇 Pastdagi tugmalardan birini tanlang — fayl yuboriladi",
        reply_markup=ReplyKeyboardMarkup(keyboard=keyboard, resize_keyboard=True, input_field_placeholder="Tanlang 👇"),
    )


async def send_catalog_item(target: types.Message, item_id: int) -> bool:
    row = conn.execute("SELECT * FROM catalog WHERE id=?", (item_id,)).fetchone()
    if not row:
        return False
    meta = CAT_META.get(row["kind"], CAT_META["app"])
    caption = f"{meta['icon']} <b>{html.escape(row['name'])}</b>"
    if row["description"]:
        caption += f"\n\n{html.escape(row['description'])}"
    if row["file_size"]:
        caption += f"\n\n📦 Hajmi: {human_size(row['file_size'])}"
    try:
        if row["file_id"]:
            await bot.send_chat_action(target.chat.id, "upload_document")
            await target.answer_document(row["file_id"], caption=caption)
        else:
            kb = InlineKeyboardMarkup(inline_keyboard=[[IB(text="🔗 Ochish / Yuklab olish", url=row["url"], style=STYLE_GREEN)]])
            await target.answer(caption, reply_markup=kb)
    except Exception:
        logging.exception("Katalog elementi yuborilmadi")
        await target.answer("⚠️ Faylni yuborib bo‘lmadi. Admin bilan bog‘laning.")
        return True
    with conn:
        conn.execute("UPDATE catalog SET downloads=downloads+1 WHERE id=?", (item_id,))
    return True


@dp.message(F.text == BTN_APPS)
async def apps_menu(message: types.Message, state: FSMContext):
    await state.clear()
    await show_catalog(message, state, "app")


@dp.message(F.text == BTN_DLGAMES)
async def dlgames_menu(message: types.Message, state: FSMContext):
    await state.clear()
    await show_catalog(message, state, "game")


@dp.callback_query(F.data.startswith("cat_get:"))
async def cat_get(callback: types.CallbackQuery):
    """Eski inline tugmalar uchun (moslik)."""
    try:
        item_id = int(callback.data.split(":", 1)[1])
    except ValueError:
        await callback.answer()
        return
    if not await send_catalog_item(callback.message, item_id):
        await callback.answer("Topilmadi (o‘chirilgan bo‘lishi mumkin)", show_alert=True)
        return
    await callback.answer("Yuborildi")


# ===================== STARS / PREMIUM / DONAT API (uzbek-seen API v3) =====================
_PURCHASE_TIMES: list = []
_DONAT_UA = {"User-Agent": "Mozilla/5.0 (compatible; VerixUzBot/1.0)"}
_DONAT_CACHE = {"ts": 0.0, "data": []}
DONAT_GAME_NAMES = {"pubgm": "🔫 PUBG Mobile", "mlbb": "⚔️ Mobile Legends"}
DONAT_PAGE = 10


def purchase_rate_ok() -> bool:
    """Provayder chegarasi: 5 xarid / daqiqa (bitta IP). Pul yechishdan OLDIN tekshiriladi."""
    now = _tm.time()
    while _PURCHASE_TIMES and now - _PURCHASE_TIMES[0] > 60:
        _PURCHASE_TIMES.pop(0)
    if len(_PURCHASE_TIMES) >= 5:
        return False
    _PURCHASE_TIMES.append(now)
    return True


async def donat_api(action: str, **params) -> dict:
    payload = {"api_key": DONAT_API_KEY, "action": action, **params}
    session = await get_session()
    async with session.post(DONAT_API_URL, json=payload, headers=_DONAT_UA) as resp:
        text = await resp.text()
    try:
        data = json.loads(text)
    except ValueError:
        raise RuntimeError(f"JSON emas: {text[:150]}")
    if not isinstance(data, dict):
        raise RuntimeError(f"Kutilmagan javob: {text[:150]}")
    return data


def _donat_flatten(result) -> list:
    """Katalogni bir xil ko'rinishga keltiradi. Ikkala format qo'llab-quvvatlanadi:
    1) [{"game","display_name","need_server","products":[{product_sid,name,price_uzs,category}]}]  (haqiqiy javob)
    2) [{"game","product_sid","name","price_uzs",...}]  (hujjatdagi misol)."""
    items = []
    for g in result or []:
        if not isinstance(g, dict):
            continue
        group = [dict(x, game=g.get("game", x.get("game")), display_name=g.get("display_name"),
                      need_server=bool(g.get("need_server")))
                 for x in g["products"] if isinstance(x, dict)] if isinstance(g.get("products"), list) else [g]
        for x in group:
            try:
                price = int(float(x["price_uzs"]))
                if x.get("product_sid") and x.get("game") and price > 0:
                    items.append({**x, "price_uzs": price})
            except (KeyError, TypeError, ValueError):
                continue
    return items


async def donat_catalog(force: bool = False) -> list:
    if not force and _DONAT_CACHE["data"] and _tm.time() - _DONAT_CACHE["ts"] < 300:
        return _DONAT_CACHE["data"]
    try:
        session = await get_session()
        async with session.get(DONAT_API_URL, params={"action": "products", "key": DONAT_API_KEY}, headers=_DONAT_UA) as resp:
            status = resp.status
            text = await resp.text()
        try:
            data = json.loads(text)
        except ValueError:
            data = None
        if isinstance(data, dict) and data.get("ok") and isinstance(data.get("result"), list):
            items = _donat_flatten(data["result"])
            if items:
                _DONAT_CACHE.update(ts=_tm.time(), data=items, err="")
                return items
        _DONAT_CACHE["err"] = f"HTTP {status}: {text[:300]}"
        logging.warning("Donat katalogi bo'sh/xato: %s", _DONAT_CACHE["err"])
    except Exception as e:
        _DONAT_CACHE["err"] = f"{type(e).__name__}: {e}"
        logging.warning("Donat katalogi olinmadi", exc_info=True)
    return _DONAT_CACHE["data"]


def donat_sell_price(cost: int) -> int:
    markup = max(int(cost * DONAT_MARKUP_PCT / 100), DONAT_MARKUP_MIN)
    return ((int(cost) + markup + 99) // 100) * 100


async def check_username_api(username: str, quantity: int | None = None):
    """(True|False|None, ism). True = to'g'ri shaxsiy akkaunt; False = topilmadi/kanal/guruh; None = noma'lum."""
    try:
        params = {"username": username.lstrip("@")}
        if quantity:
            params["quantity"] = quantity
        res = await donat_api("check_username", **params)
    except Exception:
        return None, ""
    if res.get("ok"):
        r = res.get("result") or {}
        if r.get("valid"):
            return True, str(r.get("name") or "")
        if r.get("inconclusive"):
            return None, ""
        return False, ""
    return None, ""


async def api_purchase(action: str, idem: str, user_id: int, **params):
    """('ok', natija) | ('fail', (kod, izoh)) | ('unsure', matn). Tarmoq xatosida bir xil kalit bilan bir marta qayta uriniladi."""
    idem = f"{idem}-{int(_tm.time())}"  # eski kalitlar bilan to'qnashmasligi uchun (ikkala urinishda bir xil)
    for attempt in (1, 2):
        try:
            res = await donat_api(action, uid=ADMIN_ID, idempotency_key=idem, **params)
        except Exception as e:
            logging.warning("API xarid xatosi (%s, urinish %s): %s", action, attempt, e)
            if attempt == 1:
                await asyncio.sleep(2)
                continue
            return "unsure", str(e)
        if res.get("ok"):
            return "ok", res.get("result") or {}
        code = res.get("error_code")
        desc = str(res.get("description") or res.get("error") or "")
        err = str(res.get("error") or "")
        if err in _UZ_SAFE_FAIL:      # v5: pul yechilmagan yoki qaytarilgan aniq xatolar
            return "fail", (code, desc, err)
        if code == 409:
            low = desc.lower()
            if "status=success" in low or "status=completed" in low:
                m = re.search(r"order_id=([\w-]+)", desc)
                return "ok", {"order_id": m.group(1) if m else ""}
            return "unsure", f"{code} {desc}"
        if code == 500:
            return "unsure", f"{code} {desc}"
        return "fail", (code, desc)
    return "unsure", ""

async def _finish_api_order(callback, user, order_id: int, price: int, kind: str, info, *, tag: str, title: str,
                            detail: str, sync: bool, done_text: str, eta: str = "Odatda 1–5 daqiqa."):
    """Xarid natijasiga qarab: muvaffaqiyat / pulni qaytarish / tekshiruvga qoldirish."""
    uname = f"@{html.escape(user.username)}" if user.username else "ko‘rsatilmagan"
    if kind == "ok":
        res = info if isinstance(info, dict) else {}
        cost = res.get("price_uzs") if isinstance(res.get("price_uzs"), (int, float)) else None
        prov_id = str(res.get("order_id") or "")
        with conn:
            conn.execute("UPDATE orders SET status=?, provider_order_id=?, provider_cost=? WHERE id=?",
                         ("done" if sync else "processing", prov_id, int(cost) if cost is not None else None, order_id))
        line = "━━━━━━━━━━━━━━━\n"
        await notify_channel(
            ORDER_CHANNEL,
            f"{tag} <b>{html.escape(title.upper())} № {order_id}</b>\n" + line +
            f"👤 <b>Buyurtmachi:</b> {html.escape(user.full_name or '—')}\n🔗 <b>Username:</b> {uname}\n"
            f"🆔 <b>ID:</b> <code>{user.id}</code>\n📅 <b>Sana:</b> {now_uz()}\n" + line + detail +
            f"💰 <b>Summa:</b> {fmt(price)} so‘m\n" + line +
            ("📌 <b>Holat:</b> ✅ Bajarildi" if sync else "📌 <b>Holat:</b> ⚙️ Bajarilmoqda"),
        )
        bal_after = res.get("bal_after")
        admin_line = ""
        if cost is not None:
            profit = price - int(cost)
            admin_line = f"💹 № {order_id}: sotildi {fmt(price)} • tannarx {fmt(int(cost))} • foyda <b>{fmt(profit)}</b> so‘m"
            if profit < 0:
                admin_line += " ⚠️ ZARAR! Narxni tekshiring."
        if isinstance(bal_after, (int, float)):
            admin_line += f"\n🏦 Provayder balansi: <b>{fmt(int(bal_after))}</b> so‘m"
            if bal_after < DONAT_LOW_BALANCE:
                admin_line += " ⚠️ kam qoldi, to‘ldiring!"
        if admin_line:
            await notify_channel("", admin_line)
        await callback.message.edit_text(
            f"🎉 <b>{done_text}</b>\n\nBuyurtma raqami: <b>#{order_id}</b>\nYechildi: <b>{fmt(price)} so‘m</b>\n"
            f"Qolgan balans: <b>{fmt(get_balance(user.id))} so‘m</b>"
            + ("" if sync else f"\n\n⏱ {eta} Tugagach xabar beraman.")
        )
        await callback.message.answer("🎉")
        await callback.answer("Buyurtma qabul qilindi")
        return
    if kind == "fail":
        code, desc = info[0], info[1]
        err = info[2] if len(info) > 2 else ""
        if err == "PRICE_CHANGED":    # katalogni yangilab olamiz
            _UZ_GAME.clear()
            _UZ["games"]["ts"] = _UZ["cards"]["ts"] = 0.0
        with conn:
            conn.execute("UPDATE users SET balance=balance+? WHERE user_id=?", (price, user.id))
            conn.execute("UPDATE orders SET status='failed' WHERE id=?", (order_id,))
        if code in (401, 402):
            await notify_channel("", f"⚠️ <b>Provayder xatosi {code}</b> ({html.escape(title)} № {order_id})\n"
                                     f"<code>{html.escape(desc[:200])}</code>\n"
                                     + ("API kalit noto‘g‘ri." if code == 401 else "Provayder balansi yetarli emas — to‘ldiring!"))
        reason = _UZ_ERR_TEXT.get(err) or {400: "Ma’lumotlar noto‘g‘ri (username yoki ID). Tekshirib qayta urinib ko‘ring.",
                  429: "Hozir buyurtmalar ko‘p. 1 daqiqadan keyin urinib ko‘ring.",
                  502: "Provayder xatosi."}.get(code, "Xizmat vaqtincha mavjud emas.")
        await callback.message.edit_text(f"⚠️ Buyurtma bajarilmadi. {reason}\n💰 Pul balansingizga qaytarildi.")
        await callback.answer()
        return
    # unsure: pul holati noma'lum — avtomatik qaytarmaymiz (ikki marta yuborish xavfi)
    with conn:
        conn.execute("UPDATE orders SET status='review' WHERE id=?", (order_id,))
    await notify_channel("", f"🔎 <b>Tekshirish kerak:</b> {html.escape(title)} № {order_id}\n"
                             f"Foydalanuvchi: <code>{user.id}</code>, summa {fmt(price)} so‘m\n<code>{html.escape(str(info)[:200])}</code>\n"
                             f"Provayder tarixini tekshiring: kalit vx-…-{order_id}")
    await callback.message.edit_text("⏳ Buyurtma tekshirilmoqda. Natija haqida tez orada xabar beramiz. Pulingiz xavfsiz.")
    await callback.answer()


# ===================== HAMYON API: karta orqali avto-to'lov =====================
conn.execute('''CREATE TABLE IF NOT EXISTS hamyon_payments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    payment_id TEXT UNIQUE,
    order_id TEXT,
    user_id INTEGER NOT NULL,
    amount INTEGER NOT NULL,
    card TEXT,
    status TEXT NOT NULL DEFAULT 'pending',
    created_at TEXT NOT NULL,
    raw TEXT
)''')
conn.commit()

HM_QUICK = (5000, 10000, 20000, 50000, 100000)
_HM_PAID = {"paid", "success", "succeeded", "completed", "complete", "done", "confirmed", "approved", "ok"}
_HM_CANCEL = {"cancel", "canceled", "cancelled", "expired", "failed", "fail", "rejected", "timeout", "error"}
_HM_ALERT_TS = [0.0]


def _hm_dig(data, keys):
    """JSON ichidan (ichma-ich bo'lsa ham) birinchi mos kalit qiymatini topadi."""
    keys = [k.lower() for k in keys]
    if isinstance(data, dict):
        for k in keys:
            for dk, dv in data.items():
                if str(dk).lower() == k and isinstance(dv, (str, int, float)) and not isinstance(dv, bool) and str(dv) != "":
                    return dv
        for dv in data.values():
            r = _hm_dig(dv, keys)
            if r is not None:
                return r
    elif isinstance(data, list):
        for dv in data:
            r = _hm_dig(dv, keys)
            if r is not None:
                return r
    return None


def hm_parse_create(data):
    """To'lov yaratish javobidan kerakli maydonlarni oladi: (payment_id, karta, summa). Topilmasa None."""
    if not isinstance(data, dict):
        return None
    status = str(_hm_dig(data, ["status"]) or "").lower()
    if data.get("error") or data.get("ok") is False or data.get("success") is False or status in _HM_CANCEL:
        return None
    pid = _hm_dig(data, ["payment_id", "paymentid", "invoice_id", "transaction_id", "trans_id", "id"])
    card = _hm_dig(data, ["card_number", "cardnumber", "card", "card_num", "pan", "requisite", "number"])
    amount = _hm_dig(data, ["amount", "pay_amount", "total", "sum", "summa"])
    if pid is None or card is None:
        return None
    digits = "".join(c for c in str(card) if c.isdigit())
    card_txt = " ".join(digits[i:i + 4] for i in range(0, len(digits), 4)) if len(digits) in (16, 19) else str(card)
    try:
        amount = int(float(amount)) if amount is not None else None
    except (TypeError, ValueError):
        amount = None
    return {"payment_id": str(pid), "card": card_txt, "amount": amount}


def hm_parse_status(data):
    """('paid'|'cancel'|'pending', summa|None)"""
    if not isinstance(data, dict):
        return "pending", None
    if data.get("paid") is True:
        st = "paid"
    else:
        raw = str(_hm_dig(data, ["status", "state", "payment_status"]) or "").lower()
        st = "paid" if raw in _HM_PAID else ("cancel" if raw in _HM_CANCEL else "pending")
    amount = _hm_dig(data, ["amount", "paid_amount", "sum", "total"])
    try:
        amount = int(float(amount)) if amount is not None else None
    except (TypeError, ValueError):
        amount = None
    return st, amount


async def hamyon_request(method: str, path: str, params: dict):
    session = await get_session()
    url = HAMYON_URL.rstrip("/") + path
    if method == "POST":
        req = session.post(url, data=params, headers=_DONAT_UA)
    else:
        req = session.get(url, params=params, headers=_DONAT_UA)
    async with req as resp:
        text = await resp.text()
        status = resp.status
    try:
        data = json.loads(text)
    except ValueError:
        data = {"_raw": text[:300]}
    return status, data


async def hamyon_status_of(payment_id: str):
    st, data = await hamyon_request("GET", "/payment/status",
                                    {"payment_id": payment_id, "shop_id": HAMYON_SHOP_ID, "shop_key": HAMYON_SHOP_KEY})
    return hm_parse_status(data), st, data


def _hm_credit(row_id: int, user_id: int, amount: int) -> bool:
    """Bir marta (atomar) balansga qo'shadi."""
    with conn:
        cur = conn.execute("UPDATE hamyon_payments SET status='paid' WHERE id=? AND status='pending'", (row_id,))
        if cur.rowcount != 1:
            return False
        conn.execute("UPDATE users SET balance=balance+? WHERE user_id=?", (amount, user_id))
    return True


async def _hm_check_row(row, notify: bool = True) -> str:
    """Bitta to'lovni tekshiradi. 'paid' | 'cancel' | 'pending' | 'error'."""
    try:
        (state, paid_amount), http, data = await hamyon_status_of(row["payment_id"])
    except Exception:
        logging.warning("Hamyon status so'rovi bajarilmadi", exc_info=True)
        return "error"
    if http >= 400 and state == "pending":
        if _tm.time() - _HM_ALERT_TS[0] > 1800:
            _HM_ALERT_TS[0] = _tm.time()
            await notify_channel("", f"⚠️ <b>Hamyon status</b> HTTP {http}\n<code>{html.escape(str(data)[:300])}</code>")
        return "error"
    uid, amount = row["user_id"], row["amount"]
    if state == "paid":
        if paid_amount is not None and abs(paid_amount - amount) > 1:
            await notify_channel("", f"⚠️ <b>Hamyon: summa mos emas</b> (to‘lov #{row['id']})\nKutilgan {fmt(amount)}, keldi {fmt(paid_amount)}. Qo‘lda tekshiring.")
            return "error"
        if _hm_credit(row["id"], uid, amount):
            u = conn.execute("SELECT username, full_name FROM users WHERE user_id=?", (uid,)).fetchone()
            uname = f"@{html.escape(u['username'])}" if u and u["username"] else "ko‘rsatilmagan"
            if notify:
                await bot.send_message(uid, f"✅ <b>To‘lov qabul qilindi!</b>\n💰 +{fmt(amount)} so‘m\n💳 Balansingiz: <b>{fmt(get_balance(uid))} so‘m</b>")
            await notify_channel(ORDER_CHANNEL,
                                 f"💳 <b>KARTA TO‘LOVI № {row['id']}</b>\n━━━━━━━━━━━━━━━\n"
                                 f"👤 {html.escape((u['full_name'] if u else '') or '—')} ({uname}) • <code>{uid}</code>\n"
                                 f"💰 Summa: <b>{fmt(amount)} so‘m</b>\n📅 {now_uz()}")
        return "paid"
    if state == "cancel":
        with conn:
            cur = conn.execute("UPDATE hamyon_payments SET status='cancel' WHERE id=? AND status='pending'", (row["id"],))
        if cur.rowcount == 1 and notify:
            await bot.send_message(uid, "⚠️ To‘lov bekor qilindi yoki vaqti tugadi. Pul yechilgan bo‘lsa, admin bilan bog‘laning.")
        return "cancel"
    return "pending"


async def hamyon_status_worker():
    """Har 10 soniyada ochiq to'lovlarni tekshiradi (webhook va ochiq server kerak emas)."""
    await asyncio.sleep(20)
    while True:
        try:
            limit_ts = (datetime.now() - timedelta(minutes=30)).isoformat(timespec="seconds")
            with conn:
                conn.execute("UPDATE hamyon_payments SET status='expired' WHERE status='pending' AND created_at < ?", (limit_ts,))
            rows = conn.execute("SELECT * FROM hamyon_payments WHERE status='pending' ORDER BY id LIMIT 20").fetchall()
            for r in rows:
                await _hm_check_row(r)
                await asyncio.sleep(1)
        except Exception:
            logging.exception("Hamyon kuzatuvchisi xatosi")
        await asyncio.sleep(10)


def hamyon_amount_keyboard():
    btns = [IB(text=f"{fmt(a)} so‘m", callback_data=f"hmamt:{a}") for a in HM_QUICK if HAMYON_MIN <= a <= HAMYON_MAX]
    return InlineKeyboardMarkup(inline_keyboard=[btns[i:i + 2] for i in range(0, len(btns), 2)])


async def _hamyon_create(chat_target, user, amount: int):
    if not HAMYON_SHOP_ID or not HAMYON_SHOP_KEY:
        await chat_target.answer("🚧 <b>Tez orada!</b>\n\n💳 Karta orqali avto-to‘ldirish yaqinda qo‘shiladi 🔜")
        return
    if not HAMYON_MIN <= amount <= HAMYON_MAX:
        await chat_target.answer(f"⚠️ Summa {fmt(HAMYON_MIN)} dan {fmt(HAMYON_MAX)} so‘mgacha bo‘lsin.")
        return
    open_n = conn.execute("SELECT COUNT(*) AS n FROM hamyon_payments WHERE user_id=? AND status='pending'", (user.id,)).fetchone()["n"]
    if open_n >= 3:
        await chat_target.answer("⏳ Sizda yakunlanmagan to‘lovlar bor. Birozdan keyin qayta urinib ko‘ring.")
        return
    info, last = None, ""
    for attempt in range(4):
        # Hamyon bir xil summali ikkita ochiq to'lovni qabul qilmasligi mumkin: kerak bo'lsa 1–100 so'm qo'shamiz
        try_amount = amount + (random.randint(1, 100) if attempt else 0)
        order_id = f"vx{user.id}_{int(_tm.time())}_{random.randint(100, 999)}"
        try:
            http, data = await hamyon_request("POST", "/payment/create",
                                              {"shop_id": HAMYON_SHOP_ID, "shop_key": HAMYON_SHOP_KEY, "amount": try_amount, "order_id": order_id})
        except Exception as e:
            last = f"{type(e).__name__}: {e}"
            break
        last = f"HTTP {http}: {str(data)[:300]}"
        info = hm_parse_create(data)
        if info:
            info["asked"] = try_amount
            info["order_id"] = order_id
            info["raw"] = str(data)[:500]
            break
        if not any(w in last.lower() for w in ("amount", "summa", "open", "busy", "exist", "duplicate", "band", "mavjud", "ochiq")):
            break
    if not info:
        logging.warning("Hamyon to'lov yaratilmadi: %s", last)
        if _tm.time() - _HM_ALERT_TS[0] > 600:
            _HM_ALERT_TS[0] = _tm.time()
            await notify_channel("", f"⚠️ <b>Hamyon: to‘lov yaratilmadi</b>\n<code>{html.escape(last[:400])}</code>")
        await chat_target.answer("⚠️ Hozir kartani olib bo‘lmadi. Birozdan keyin urinib ko‘ring yoki boshqa usuldan foydalaning.")
        return
    pay_amount = info["amount"] or info["asked"]
    with conn:
        cur = conn.execute(
            "INSERT INTO hamyon_payments(payment_id,order_id,user_id,amount,card,status,created_at,raw) VALUES(?,?,?,?,?,'pending',?,?)",
            (info["payment_id"], info["order_id"], user.id, pay_amount, info["card"], datetime.now().isoformat(timespec="seconds"), info["raw"]),
        )
        row_id = cur.lastrowid
    kb = InlineKeyboardMarkup(inline_keyboard=[[IB(text="🔄 To‘lovni tekshirish", callback_data=f"hmchk:{row_id}")]])
    await chat_target.answer(
        "💳 <b>To‘lov kartasi</b>\n━━━━━━━━━━━━━━━\n"
        f"🏦 Karta: <code>{html.escape(info['card'])}</code>\n"
        f"💰 O‘tkazma summasi: <b>{fmt(pay_amount)} so‘m</b>\n"
        "⏱ Muddat: ~5 daqiqa\n━━━━━━━━━━━━━━━\n"
        "⚠️ Summani <b>aniq shu miqdorda</b> o‘tkazing, aks holda to‘lov topilmaydi.\n"
        "✅ To‘lov tushishi bilan balansingiz <b>avtomatik</b> to‘ladi.",
        reply_markup=kb,
    )


@dp.callback_query(F.data == "topup_hamyon")
async def hamyon_start(callback: types.CallbackQuery, state: FSMContext):
    await state.clear()
    await state.set_state(BotStates.hamyon_amount)
    await callback.message.answer(
        "💳 <b>Karta orqali to‘ldirish</b>\n━━━━━━━━━━━━━━━\n"
        "🤖 To‘lov avtomatik tasdiqlanadi.\n"
        f"Summani tanlang yoki o‘zingiz yozing ({fmt(HAMYON_MIN)} – {fmt(HAMYON_MAX)} so‘m) 👇",
        reply_markup=hamyon_amount_keyboard(),
    )
    await callback.answer()


@dp.callback_query(F.data.startswith("hmamt:"))
async def hamyon_amount_chosen(callback: types.CallbackQuery, state: FSMContext):
    try:
        amount = int(callback.data.split(":", 1)[1])
    except ValueError:
        await callback.answer()
        return
    await state.clear()
    await callback.answer()
    await _hamyon_create(callback.message, callback.from_user, amount)


@dp.callback_query(F.data.startswith("hmchk:"))
async def hamyon_check_cb(callback: types.CallbackQuery):
    try:
        rid = int(callback.data.split(":", 1)[1])
    except ValueError:
        await callback.answer()
        return
    row = conn.execute("SELECT * FROM hamyon_payments WHERE id=? AND user_id=?", (rid, callback.from_user.id)).fetchone()
    if not row:
        await callback.answer("To‘lov topilmadi", show_alert=True)
        return
    if row["status"] == "paid":
        await callback.answer("✅ Bu to‘lov allaqachon qabul qilingan", show_alert=True)
        return
    res = await _hm_check_row(row)
    if res == "pending":
        await callback.answer("⏳ To‘lov hali tushmadi. Summani aniq o‘tkazganingizni tekshiring.", show_alert=True)
    elif res == "error":
        await callback.answer("Hozir tekshirib bo‘lmadi, birozdan keyin qayta urinib ko‘ring.", show_alert=True)
    else:
        await callback.answer()


@dp.message(Command("hamyontest"), F.from_user.id == ADMIN_ID)
async def admin_hamyon_test(message: types.Message, command: CommandObject):
    """Admin: Hamyon API ning haqiqiy javobini ko'rish (balansga hech narsa qo'shilmaydi)."""
    arg = (command.args or "").strip()
    amount = int(arg) if arg.isdigit() else 1000
    try:
        http, data = await hamyon_request("POST", "/payment/create",
                                          {"shop_id": HAMYON_SHOP_ID, "shop_key": HAMYON_SHOP_KEY, "amount": amount,
                                           "order_id": f"test{int(_tm.time())}"})
    except Exception as e:
        await message.answer(f"⚠️ So‘rov bajarilmadi: {html.escape(str(e)[:300])}")
        return
    info = hm_parse_create(data)
    await message.answer(f"📤 <b>create</b> HTTP {http}\n<code>{html.escape(str(data)[:1200])}</code>\n\n"
                         f"🔎 Tushunilgan: <code>{html.escape(str(info))}</code>")
    if info:
        try:
            (st, amt), http2, d2 = await hamyon_status_of(info["payment_id"])
            await message.answer(f"📤 <b>status</b> HTTP {http2}\n<code>{html.escape(str(d2)[:800])}</code>\n\n🔎 Holat: <b>{st}</b>, summa: {amt}")
        except Exception as e:
            await message.answer(f"⚠️ Status so‘rovi bajarilmadi: {html.escape(str(e)[:300])}")


# ===================== TELEGRAM STARS =====================
STARS_PACKS = (50, 100, 300, 500, 1000)
STARS_MIN = int(os.getenv("STARS_MIN", "50"))
STARS_MAX = int(os.getenv("STARS_MAX", "10000"))
STARS_PRICE_100_DEFAULT = int(os.getenv("STARS_PRICE_100", "24000"))  # 100 stars narxi (so'm)


def stars_price_100() -> int:
    v = get_setting("stars_price_100")
    return int(v) if v and v.isdigit() else STARS_PRICE_100_DEFAULT


def stars_price(n: int) -> int:
    return (n * stars_price_100() + 99) // 100


def stars_keyboard():
    rows = [[IB(text="✍️ Miqdorni qo‘lda kiritish", callback_data="stars_custom")]]
    for n in STARS_PACKS:
        rows.append([IB(text=f"⭐ {fmt(n)} stars - {fmt(stars_price(n))} so‘m", callback_data=f"stars:{n}")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


@dp.message(F.text == BTN_STARS)
async def stars_menu(message: types.Message, state: FSMContext):
    await state.clear()
    await message.answer(
        "⭐ <b>Telegram Stars</b>\n━━━━━━━━━━━━━━━\n"
        f"💰 100 stars = <b>{fmt(stars_price(100))} so‘m</b>\n"
        "Kerakli stars miqdorini tanlang yoki o‘zingiz yozing 👇",
        reply_markup=stars_keyboard(),
    )


async def _stars_ask_user(message: types.Message, state: FSMContext, n: int):
    price = stars_price(n)
    await state.clear()
    await state.update_data(stars_n=n, stars_price=price)
    await state.set_state(BotStates.stars_user)
    await message.answer(
        f"⭐ <b>{fmt(n)} stars</b> — <b>{fmt(price)} so‘m</b>\n\n"
        "Stars yuboriladigan akkauntning <b>@username</b> ini yozing (masalan: @username):"
    )


@dp.callback_query(F.data == "stars_custom")
async def stars_custom_start(callback: types.CallbackQuery, state: FSMContext):
    await state.clear()
    await state.set_state(BotStates.stars_custom)
    await callback.message.answer(f"✍️ Stars miqdorini yozing ({STARS_MIN} – {fmt(STARS_MAX)}):")
    await callback.answer()


@dp.callback_query(F.data.startswith("stars:"))
async def stars_chosen(callback: types.CallbackQuery, state: FSMContext):
    try:
        n = int(callback.data.split(":", 1)[1])
    except ValueError:
        n = 0
    if not STARS_MIN <= n <= STARS_MAX:
        await callback.answer("Miqdor noto‘g‘ri", show_alert=True)
        return
    await _stars_ask_user(callback.message, state, n)
    await callback.answer()


@dp.callback_query(F.data == "cancel_stars")
async def cancel_stars(callback: types.CallbackQuery, state: FSMContext):
    await state.clear()
    await callback.message.edit_text("❌ Buyurtma bekor qilindi.")
    await callback.answer()


@dp.callback_query(F.data == "confirm_stars")
async def confirm_stars(callback: types.CallbackQuery, state: FSMContext):
    user = callback.from_user
    data = await state.get_data()
    n, target, price = data.get("stars_n"), data.get("stars_user"), data.get("stars_price")
    if not isinstance(n, int) or not target or not isinstance(price, int):
        await callback.answer("Buyurtma ma’lumotlari topilmadi. Qaytadan boshlang.", show_alert=True)
        await state.clear()
        return
    await state.clear()  # ikki marta bosishdan himoya
    if not purchase_rate_ok():
        await callback.message.answer("⏳ Hozir buyurtmalar ko‘p. 1 daqiqadan keyin qayta urinib ko‘ring.")
        await callback.answer()
        return
    if not deduct_balance_if_sufficient(user.id, price):
        await callback.message.answer(
            f"❌ Mablag‘ yetarli emas. Balans: {fmt(get_balance(user.id))} so‘m. Kerak: {fmt(price)} so‘m.\n"
            "💳 Balansni «💳 Balans va Pul ishlash» bo‘limidan to‘ldiring."
        )
        await callback.answer()
        return
    with conn:
        cur = conn.execute(
            "INSERT INTO orders(user_id,service_key,service_name,amount,link,price,status,created_at) VALUES(?,?,?,?,?,?,?,?)",
            (user.id, f"stars_{n}", f"⭐ Telegram Stars — {fmt(n)} ta", n, target, price, "processing",
             datetime.now().isoformat(timespec="seconds")),
        )
        order_id = cur.lastrowid
    kind, info = await api_purchase("stars", f"vx-stars-{order_id}", user.id, username=target.lstrip("@"), quantity=n)
    await _finish_api_order(
        callback, user, order_id, price, kind, info, tag="🌟", title="Stars buyurtma",
        detail=f"⭐ <b>Miqdor:</b> {fmt(n)} stars\n🎯 <b>Akkaunt:</b> {html.escape(target)}\n", sync=True,
        done_text=f"{fmt(n)} stars {target} akkauntiga yuborildi!",
    )


# ===================== SMM-PANEL API (xizmatlarni o'qish) =====================
_SMM_PLATFORMS = ("instagram", "telegram", "youtube", "tiktok", "facebook", "twitter", "spotify", "snapchat")


async def smm_api(action: str, **params):
    """Standart SMM-panel API v2: POST {key, action, ...}. JSON qaytaradi."""
    session = await get_session()
    async with session.post(SMM_API_URL, data={"key": SMM_API_KEY, "action": action, **params}) as resp:
        text = await resp.text()
    try:
        return json.loads(text)
    except ValueError:
        raise RuntimeError(f"JSON emas (HTTP {resp.status}): {text[:200]}")


def smm_platform_of(item: dict) -> str:
    t = f"{item.get('category', '')} {item.get('name', '')}".lower()
    if "stars" in t:
        return "stars"
    for p in _SMM_PLATFORMS:
        if p in t:
            return p
    return "boshqa"


@dp.message(Command("smmsync"), F.from_user.id == ADMIN_ID)
async def admin_smm_sync(message: types.Message):
    """Admin: provayderdagi xizmatlar ro'yxatini va balansni oladi, smm_services.json fayl qilib yuboradi (kalitsiz)."""
    if not SMM_API_URL:
        await message.answer(
            "⚠️ <b>SMM_API_URL</b> kiritilmagan.\n"
            "Panel saytidagi «API» sahifasidan manzilni oling (odatda <code>https://sayt.com/api/v2</code>) "
            "va kodda (yoki .env da) <code>SMM_API_URL</code> ga yozing."
        )
        return
    await message.answer("⏳ Provayderdan xizmatlar olinmoqda...")
    try:
        balance = await smm_api("balance")
        services = await smm_api("services")
    except Exception as e:
        logging.exception("SMM API so'rovi bajarilmadi")
        await message.answer(f"⚠️ So‘rov bajarilmadi: {html.escape(str(e)[:300])}")
        return
    if not isinstance(services, list):
        await message.answer(f"⚠️ Kutilmagan javob: {html.escape(str(services)[:400])}")
        return
    counts: dict = {}
    for it in services:
        if isinstance(it, dict):
            counts[smm_platform_of(it)] = counts.get(smm_platform_of(it), 0) + 1
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "smm_services.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(services, f, ensure_ascii=False, indent=1)
    bal_txt = html.escape(str(balance)[:120])
    summary = "\n".join(f"• {k}: {v} ta" for k, v in sorted(counts.items(), key=lambda x: -x[1]))
    await message.answer_document(
        FSInputFile(path),
        caption=(f"✅ Jami xizmat: <b>{len(services)}</b>\n💰 Balans: <code>{bal_txt}</code>\n\n{summary}\n\n"
                 "Bu faylni (kalit yo‘q) Claude'ga yuboring."),
    )


@dp.message(Command("smmbalance"), F.from_user.id == ADMIN_ID)
async def admin_smm_balance(message: types.Message):
    try:
        res = await smm_api("balance")
    except Exception as e:
        await message.answer(f"⚠️ So‘rov bajarilmadi: {html.escape(str(e)[:300])}")
        return
    await message.answer(f"💰 SMM provayder balansi:\n<code>{html.escape(str(res)[:200])}</code>")


@dp.message(Command("smmprices"), F.from_user.id == ADMIN_ID)
async def admin_smm_prices(message: types.Message):
    """Admin: barcha SMM xizmatlari narxlari ro'yxati (1000 ta uchun)."""
    parts, cur = [], f"💰 <b>SMM narxlari (1000 ta)</b> — eng kam narx: {fmt(smm_floor())} so‘m\n\n"
    for k, v in SMM_SERVICES.items():
        if v.get("free"):
            continue
        mark = " ✏️" if get_setting(f"smm_price_{k}") else ""
        row = f"<code>{k}</code> {html.escape(v['name'])}\n   tannarx {fmt(int(v['rate']))} → <b>{fmt(smm_per_1000(v))}</b>{mark}\n"
        if len(cur) + len(row) > 3500:
            parts.append(cur)
            cur = ""
        cur += row
    cur += ("\nO‘zgartirish:\n<code>/setsmm tg_views 6000</code> — bitta xizmat narxi\n"
            "<code>/setsmm tg_views reset</code> — avtomatik narxga qaytarish\n"
            "<code>/smmfloor 5000</code> — eng kam narxni o‘zgartirish (✏️ qo‘lda qo‘yilganlarga ta’sir qilmaydi)")
    parts.append(cur)
    for part in parts:
        await message.answer(part)


@dp.message(Command("setsmm"), F.from_user.id == ADMIN_ID)
async def admin_set_smm(message: types.Message, command: CommandObject):
    args = (command.args or "").split()
    if len(args) != 2 or args[0] not in SMM_SERVICES or SMM_SERVICES[args[0]].get("free"):
        await message.answer("Foydalanish: <code>/setsmm kalit narx</code> yoki <code>/setsmm kalit reset</code>\nKalitlar: /smmprices")
        return
    key, val = args
    if val.lower() == "reset":
        with conn:
            conn.execute("DELETE FROM settings WHERE key=?", (f"smm_price_{key}",))
        await message.answer(f"✅ {key}: avtomatik narxga qaytdi — {fmt(smm_per_1000(SMM_SERVICES[key]))} so‘m / 1000 ta")
        return
    if not val.isdigit() or int(val) < 100:
        await message.answer("⚠️ Narx butun son bo‘lsin (kamida 100).")
        return
    set_setting(f"smm_price_{key}", int(val))
    rate = int(SMM_SERVICES[key]["rate"])
    warn = "\n⚠️ Bu narx tannarxdan past — zarar bo‘ladi!" if int(val) < rate else ""
    await message.answer(f"✅ {key}: <b>{fmt(int(val))}</b> so‘m / 1000 ta (tannarx {fmt(rate)}){warn}")


@dp.message(Command("setsmmbulk"), F.from_user.id == ADMIN_ID)
async def admin_set_smm_bulk(message: types.Message, command: CommandObject):
    """Bir xabarda bir nechta narx: birinchi qatorda /setsmmbulk, keyingi qatorlarda «kalit narx»."""
    lines = [ln.strip() for ln in (command.args or "").replace(";", "\n").splitlines() if ln.strip()]
    if not lines:
        await message.answer("Foydalanish:\n<code>/setsmmbulk\nig_like_cheap 6500\nig_views 5000</code>")
        return
    ok, bad = [], []
    for ln in lines:
        parts = ln.split()
        if len(parts) != 2 or parts[0] not in SMM_SERVICES or SMM_SERVICES[parts[0]].get("free"):
            bad.append(ln)
            continue
        key, val = parts
        if val.lower() == "reset":
            with conn:
                conn.execute("DELETE FROM settings WHERE key=?", (f"smm_price_{key}",))
            ok.append(f"{key}: avtomatik")
        elif val.isdigit() and int(val) >= 100:
            set_setting(f"smm_price_{key}", int(val))
            low = " ⚠️ tannarxdan past!" if int(val) < int(SMM_SERVICES[key]["rate"]) else ""
            ok.append(f"{key}: {fmt(int(val))}{low}")
        else:
            bad.append(ln)
    text = f"✅ O‘zgartirildi: {len(ok)} ta\n" + "\n".join(ok)
    if bad:
        text += "\n\n⚠️ Tushunilmadi:\n" + "\n".join(html.escape(b) for b in bad)
    await message.answer(text)


@dp.message(Command("smmfloor"), F.from_user.id == ADMIN_ID)
async def admin_smm_floor(message: types.Message, command: CommandObject):
    arg = (command.args or "").strip().replace(" ", "")
    if arg.isdigit() and int(arg) >= 100:
        set_setting("smm_floor", int(arg))
        await message.answer(f"✅ Eng kam narx: {fmt(int(arg))} so‘m / 1000 ta")
        return
    await message.answer(f"Hozir: {fmt(smm_floor())} so‘m / 1000 ta\nO‘zgartirish: <code>/smmfloor 5000</code>")


@dp.message(Command("setstars"), F.from_user.id == ADMIN_ID)
async def admin_set_stars(message: types.Message, command: CommandObject):
    """/setstars 25000  -> 100 stars narxi 25 000 so'm"""
    arg = (command.args or "").strip().replace(" ", "")
    if arg.isdigit() and int(arg) >= 1000:
        set_setting("stars_price_100", int(arg))
        await message.answer(f"✅ 100 stars = {fmt(int(arg))} so‘m. (1 star = {int(arg) / 100:.0f} so‘m)")
        return
    await message.answer(
        f"⭐ Hozir: 100 stars = {fmt(stars_price_100())} so‘m\n"
        "O‘zgartirish: <code>/setstars 25000</code>"
    )


# ===================== RAQAM OLISH (Uzbek Seen num_api_v2) =====================
conn.execute('''CREATE TABLE IF NOT EXISTS numbers (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    provider_order_id TEXT,
    hash_code TEXT,
    country TEXT NOT NULL,
    server INTEGER NOT NULL,
    number TEXT,
    price INTEGER NOT NULL,
    cost INTEGER,
    status TEXT NOT NULL DEFAULT 'waiting',
    code TEXT,
    created_at TEXT NOT NULL
)''')
conn.commit()

NUM_SERVERS = (1, 2, 3, 4)
NUM_PAGE = 10
NUM_TOP = ("UZ", "US", "RU", "GB", "DE", "TR", "KZ", "UA", "IN", "ID", "AE", "PL", "FR", "ES", "IT")
NUM_COUNTRY_NAMES = {
    "AF": "Afghanistan", "AL": "Albania", "DZ": "Algeria", "AR": "Argentina", "AM": "Armenia", "AU": "Australia",
    "AT": "Austria", "AZ": "Azerbaijan", "BH": "Bahrain", "BD": "Bangladesh", "BY": "Belarus", "BE": "Belgium",
    "BJ": "Benin", "BO": "Bolivia", "BA": "Bosnia", "BR": "Brazil", "BG": "Bulgaria", "KH": "Cambodia",
    "CM": "Cameroon", "CA": "Canada", "CL": "Chile", "CN": "China", "CO": "Colombia", "CR": "Costa Rica",
    "HR": "Croatia", "CY": "Cyprus", "CZ": "Czechia", "DK": "Denmark", "DO": "Dominican Rep.", "EC": "Ecuador",
    "EG": "Egypt", "SV": "El Salvador", "EE": "Estonia", "ET": "Ethiopia", "FI": "Finland", "FR": "France",
    "GE": "Georgia", "DE": "Germany", "GH": "Ghana", "GR": "Greece", "GT": "Guatemala", "GN": "Guinea",
    "HT": "Haiti", "HN": "Honduras", "HK": "Hong Kong", "HU": "Hungary", "IN": "India", "ID": "Indonesia",
    "IR": "Iran", "IQ": "Iraq", "IE": "Ireland", "IL": "Israel", "IT": "Italy", "CI": "Ivory Coast",
    "JM": "Jamaica", "JP": "Japan", "JO": "Jordan", "KZ": "Kazakhstan", "KE": "Kenya", "KW": "Kuwait",
    "KG": "Kyrgyzstan", "LA": "Laos", "LV": "Latvia", "LB": "Lebanon", "LT": "Lithuania", "MG": "Madagascar",
    "MY": "Malaysia", "ML": "Mali", "MX": "Mexico", "MD": "Moldova", "MN": "Mongolia", "MA": "Morocco",
    "MM": "Myanmar", "NP": "Nepal", "NL": "Netherlands", "NZ": "New Zealand", "NI": "Nicaragua", "NE": "Niger",
    "NG": "Nigeria", "NO": "Norway", "OM": "Oman", "PK": "Pakistan", "PA": "Panama", "PY": "Paraguay",
    "PE": "Peru", "PH": "Philippines", "PL": "Poland", "PT": "Portugal", "QA": "Qatar", "RO": "Romania",
    "RU": "Russia", "SA": "Saudi Arabia", "SN": "Senegal", "RS": "Serbia", "SG": "Singapore", "SK": "Slovakia",
    "SI": "Slovenia", "ZA": "South Africa", "KR": "South Korea", "ES": "Spain", "LK": "Sri Lanka", "SD": "Sudan",
    "SE": "Sweden", "CH": "Switzerland", "TW": "Taiwan", "TJ": "Tajikistan", "TZ": "Tanzania", "TH": "Thailand",
    "TR": "Turkey", "TM": "Turkmenistan", "UG": "Uganda", "UA": "Ukraine", "AE": "United Arab Emirates",
    "GB": "United Kingdom", "US": "USA", "UY": "Uruguay", "UZ": "Uzbekistan", "VE": "Venezuela", "VN": "Vietnam",
    "YE": "Yemen", "ZM": "Zambia", "ZW": "Zimbabwe",
}
for _pair in ("AD:Andorra,AG:Antigua and Barbuda,AI:Anguilla,AO:Angola,AS:American Samoa,AW:Aruba,AX:Aland Islands,BB:Barbados,BF:Burkina Faso,BI:Burundi,BL:Saint Barthelemy,BM:Bermuda,BN:Brunei,BQ:Caribbean Netherlands,BS:Bahamas,BT:Bhutan,BW:Botswana,BZ:Belize,CD:DR Congo,CF:Central African Rep.,CG:Congo,CK:Cook Islands,CU:Cuba,CV:Cape Verde,CW:Curacao,DJ:Djibouti,DM:Dominica,EH:Western Sahara,ER:Eritrea,FJ:Fiji,FK:Falkland Islands,FM:Micronesia,FO:Faroe Islands,GA:Gabon,GD:Grenada,GF:French Guiana,GG:Guernsey,GI:Gibraltar,GL:Greenland,GM:Gambia,GP:Guadeloupe,GQ:Equatorial Guinea,GU:Guam,GW:Guinea-Bissau,GY:Guyana,IM:Isle of Man,IS:Iceland,JE:Jersey,KI:Kiribati,KM:Comoros,KN:Saint Kitts and Nevis,KP:North Korea,KY:Cayman Islands,LC:Saint Lucia,LI:Liechtenstein,LR:Liberia,LS:Lesotho,LU:Luxembourg,LY:Libya,MC:Monaco,ME:Montenegro,MF:Saint Martin,MH:Marshall Islands,MK:North Macedonia,MO:Macao,MP:Northern Mariana Islands,MQ:Martinique,MR:Mauritania,MS:Montserrat,MT:Malta,MU:Mauritius,MV:Maldives,MW:Malawi,MZ:Mozambique,NA:Namibia,NC:New Caledonia,NF:Norfolk Island,NR:Nauru,NU:Niue,PF:French Polynesia,PG:Papua New Guinea,PM:Saint Pierre,PR:Puerto Rico,PS:Palestine,PW:Palau,RE:Reunion,RW:Rwanda,SB:Solomon Islands,SC:Seychelles,SH:Saint Helena,SL:Sierra Leone,SM:San Marino,SO:Somalia,SR:Suriname,SS:South Sudan,ST:Sao Tome and Principe,SX:Sint Maarten,SY:Syria,SZ:Eswatini,TC:Turks and Caicos,TD:Chad,TG:Togo,TK:Tokelau,TL:Timor-Leste,TN:Tunisia,TO:Tonga,TT:Trinidad and Tobago,TV:Tuvalu,VA:Vatican,VC:Saint Vincent,VG:British Virgin Islands,VI:US Virgin Islands,VU:Vanuatu,WF:Wallis and Futuna,WS:Samoa,YT:Mayotte,XK:Kosovo,BA:Bosnia,DZ:Algeria,MM:Myanmar,KH:Cambodia").split(","):
    _c, _n = _pair.split(":", 1)
    NUM_COUNTRY_NAMES.setdefault(_c, _n)
_NUM_CACHE: dict = {"t": 0.0, "data": {}}
_NUM_TASKS: set = set()


def country_flag(code: str) -> str:
    code = (code or "").upper()
    if len(code) == 2 and code.isalpha():
        return "".join(chr(0x1F1E6 + ord(c) - 65) for c in code)
    return "🌐"


def country_label(code: str) -> str:
    return f"{country_flag(code)} {NUM_COUNTRY_NAMES.get(code.upper(), code.upper())}"


def num_sell_price(cost: int) -> int:
    markup = max(NUM_MARKUP_MIN, min(NUM_MARKUP_MAX, round(cost * NUM_MARKUP_PCT / 100)))
    return int(cost + markup)


async def num_api(method: str = "GET", **params):
    session = await get_session()
    params = {"key": NUM_API_KEY, **params}
    if method == "POST":
        async with session.post(NUM_API_URL, data=params) as resp:
            text = await resp.text()
    else:
        async with session.get(NUM_API_URL, params=params) as resp:
            text = await resp.text()
    try:
        return json.loads(text)
    except ValueError:
        raise RuntimeError(f"JSON emas: {text[:200]}")


async def num_countries(force: bool = False) -> dict:
    """{davlat: (provayder narxi, server)} — har bir davlat uchun eng arzon server tanlanadi. 5 daqiqa keshlanadi."""
    now = time.time()
    if not force and _NUM_CACHE["data"] and now - _NUM_CACHE["t"] < 300:
        return _NUM_CACHE["data"]
    results = await asyncio.gather(
        *[num_api("GET", action="countries", server=sv) for sv in NUM_SERVERS], return_exceptions=True
    )
    best: dict = {}
    for sv, res in zip(NUM_SERVERS, results):
        if isinstance(res, Exception) or not isinstance(res, dict):
            continue
        for it in res.get("countries") or []:
            try:
                code, price = str(it["country"]).upper(), int(float(it["price"]))
            except (KeyError, TypeError, ValueError):
                continue
            if code not in best or price < best[code][0]:
                best[code] = (price, sv)
    if best:
        _NUM_CACHE.update(t=now, data=best)
    return _NUM_CACHE["data"]


def numbers_keyboard(items: list, mode: str, page: int, pages: int):
    rows = [[IB(text=f"{country_label(code)} {fmt(num_sell_price(price))} so‘m", callback_data=f"numc:{code}")]
            for code, price in items]
    if mode == "all" and pages > 1:
        nav = []
        if page > 0:
            nav.append(IB(text="◀️ Oldingi", callback_data=f"numl:all:{page - 1}"))
        nav.append(IB(text=f"📊 {page + 1}/{pages}", callback_data="numnoop"))
        if page < pages - 1:
            nav.append(IB(text="Keyingi ▶️", callback_data=f"numl:all:{page + 1}"))
        rows.append(nav)
    rows.append([IB(text="🏆 TOP davlatlar", callback_data="numl:top:0"),
                 IB(text="📉 Arzon davlatlar", callback_data="numl:cheap:0")])
    if mode != "all":
        rows.append([IB(text="📋 Barcha davlatlar", callback_data="numl:all:0")])
    rows.append([IB(text="🛍 Sotib olgan raqamlarim", callback_data="numhist")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


async def show_numbers(msg, mode: str = "all", page: int = 0, edit: bool = False):
    try:
        data = await num_countries()
    except Exception:
        logging.exception("Raqam davlatlari olinmadi")
        data = {}
    if not data:
        await msg.answer("⚠️ Davlatlar ro‘yxatini olib bo‘lmadi. Birozdan keyin urinib ko‘ring.")
        return
    if mode == "top":
        items = [(c, data[c][0]) for c in NUM_TOP if c in data]
        title, pages, page = "🏆 <b>TOP davlatlar ro‘yxati</b>", 1, 0
    elif mode == "cheap":
        items = sorted(((c, v[0]) for c, v in data.items()), key=lambda x: x[1])[:NUM_PAGE]
        title, pages, page = "📉 <b>Arzon davlatlar ro‘yxati</b>", 1, 0
    else:
        mode = "all"
        allitems = sorted(((c, v[0]) for c, v in data.items()), key=lambda x: NUM_COUNTRY_NAMES.get(x[0], x[0]))
        pages = max(1, (len(allitems) + NUM_PAGE - 1) // NUM_PAGE)
        page = max(0, min(page, pages - 1))
        items = allitems[page * NUM_PAGE:(page + 1) * NUM_PAGE]
        title = "📋 <b>Quyidagi davlatlardan birini tanlang</b>"
    kb = numbers_keyboard(items, mode, page, pages)
    if edit:
        try:
            await msg.edit_text(title, reply_markup=kb)
            return
        except TelegramBadRequest:
            return  # o'zgarish yo'q (xuddi shu sahifa)
    await msg.answer(title, reply_markup=kb)


@dp.message(F.text == BTN_NUMBERS)
async def numbers_menu(message: types.Message, state: FSMContext):
    await state.clear()
    await show_numbers(message, "all", 0)


@dp.callback_query(F.data.startswith("numl:"))
async def num_list_cb(callback: types.CallbackQuery):
    try:
        _, mode, page = callback.data.split(":")
        page = int(page)
    except ValueError:
        await callback.answer()
        return
    await callback.answer()
    await show_numbers(callback.message, mode, page, edit=True)


@dp.callback_query(F.data == "numnoop")
async def num_noop(callback: types.CallbackQuery):
    await callback.answer()


@dp.callback_query(F.data.startswith("numc:"))
async def num_country_chosen(callback: types.CallbackQuery, state: FSMContext):
    code = callback.data.split(":", 1)[1].upper()
    data = await num_countries()
    if code not in data:
        await callback.answer("Bu davlat hozir mavjud emas", show_alert=True)
        return
    cost, server = data[code]
    price = num_sell_price(cost)
    await state.clear()
    await state.update_data(num_code=code, num_server=server, num_price=price, num_cost=cost)
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [IB(text="✅ Sotib olish", callback_data="numbuy")],
        [IB(text="❌ Bekor qilish", callback_data="numcancel")],
    ])
    balance = get_balance(callback.from_user.id)
    await callback.message.answer(
        "📞 <b>Virtual raqam</b>\n━━━━━━━━━━━━━━━\n"
        f"🌍 Davlat: <b>{country_label(code)}</b>\n"
        f"💰 Narx: <b>{fmt(price)} so‘m</b>\n"
        f"💳 Balansingiz: {fmt(balance)} so‘m {'✅' if balance >= price else '⚠️ yetarli emas'}\n"
        "━━━━━━━━━━━━━━━\n"
        "ℹ️ Raqamga kelgan SMS kodni shu bot orqali olasiz.",
        reply_markup=kb,
    )
    await callback.answer()


@dp.callback_query(F.data == "numcancel")
async def num_cancel(callback: types.CallbackQuery, state: FSMContext):
    await state.clear()
    await callback.message.edit_text("❌ Bekor qilindi.")
    await callback.answer()


def num_item_kb(num_id: int):
    return InlineKeyboardMarkup(inline_keyboard=[[IB(text="📩 SMS kodni tekshirish", callback_data=f"numsms:{num_id}")]])


async def _num_fetch_sms(row) -> dict:
    params = {"action": "get_sms"}
    if row["hash_code"]:
        params["hash_code"] = row["hash_code"]
    else:
        params["order_id"] = row["provider_order_id"]
    return await num_api("GET", **params)


_NUM_FAIL_STATUS = {"canceled", "cancelled", "expired", "refunded", "failed", "timeout", "error"}


def _num_refund(row) -> bool:
    """Raqam bekor qilingan bo'lsa, pulni bir marta qaytaradi."""
    with conn:
        cur = conn.execute("UPDATE numbers SET status='refunded' WHERE id=? AND status='waiting'", (row["id"],))
        if cur.rowcount != 1:
            return False
        conn.execute("UPDATE users SET balance=balance+? WHERE user_id=?", (row["price"], row["user_id"]))
    return True


async def _poll_sms(chat_id: int, num_id: int):
    """Raqam olingandan keyin ~4 daqiqa kod kelishini kutadi va kelishi bilan foydalanuvchiga yuboradi."""
    try:
        for _ in range(40):
            await asyncio.sleep(6)
            row = conn.execute("SELECT * FROM numbers WHERE id=?", (num_id,)).fetchone()
            if not row or row["status"] != "waiting":
                return
            res = await _num_fetch_sms(row)
            if isinstance(res, dict) and str(res.get("status", "")).lower() in _NUM_FAIL_STATUS:
                if _num_refund(row):
                    await bot.send_message(chat_id, "⚠️ Raqam bekor qilindi. Pul balansingizga qaytarildi.")
                return
            if isinstance(res, dict) and res.get("status") == "done" and res.get("code"):
                code = str(res["code"])
                with conn:
                    conn.execute("UPDATE numbers SET status='done', code=? WHERE id=?", (code, num_id))
                pw = f"\n🔑 Parol: <code>{html.escape(str(res['password']))}</code>" if res.get("password") else ""
                await bot.send_message(
                    chat_id,
                    f"✅ <b>SMS kod keldi!</b>\n📞 <code>{html.escape(row['number'] or '')}</code>\n"
                    f"🔐 Kod: <code>{html.escape(code)}</code>{pw}",
                )
                return
    except Exception:
        logging.exception("SMS kutish jarayonida xatolik")


@dp.callback_query(F.data == "numbuy")
async def num_buy(callback: types.CallbackQuery, state: FSMContext):
    user = callback.from_user
    data = await state.get_data()
    code, server, price, cost = data.get("num_code"), data.get("num_server"), data.get("num_price"), data.get("num_cost")
    if not code or not isinstance(price, int) or not isinstance(server, int):
        await callback.answer("Ma’lumot eskirgan. Qaytadan tanlang.", show_alert=True)
        await state.clear()
        return
    await state.clear()  # ikki marta bosishdan himoya
    if not deduct_balance_if_sufficient(user.id, price):
        await callback.message.answer(
            f"❌ Mablag‘ yetarli emas. Balans: {fmt(get_balance(user.id))} so‘m. Kerak: {fmt(price)} so‘m.\n"
            "💳 Balansni «💳 Balans va Pul ishlash» bo‘limidan to‘ldiring."
        )
        await callback.answer()
        return

    def refund():
        with conn:
            conn.execute("UPDATE users SET balance=balance+? WHERE user_id=?", (price, user.id))

    await callback.answer("Raqam olinmoqda...")
    try:
        res = await num_api("POST", action="request_number", server=server, country=code,
                            request_id=f"u{user.id}_{int(time.time())}", client_id=str(user.id))
    except Exception:
        logging.exception("Raqam sotib olishda xatolik (provayder)")
        refund()
        await callback.message.answer("⚠️ Provayder bilan bog‘lanib bo‘lmadi. Pul balansingizga qaytarildi.")
        return
    if not (isinstance(res, dict) and res.get("ok") and res.get("number")):
        refund()
        reason = ""
        if isinstance(res, dict):
            reason = str(res.get("error") or res.get("message") or "")[:150]
        logging.warning("Raqam olinmadi: %s", str(res)[:300])
        await callback.message.answer(
            "⚠️ Raqam olinmadi" + (f": {html.escape(reason)}" if reason else "") + ".\nPul balansingizga qaytarildi."
        )
        return
    with conn:
        cur = conn.execute(
            "INSERT INTO numbers(user_id,provider_order_id,hash_code,country,server,number,price,cost,status,created_at) VALUES(?,?,?,?,?,?,?,?,?,?)",
            (user.id, str(res.get("order_id") or ""), str(res.get("hash_code") or ""), code, server,
             str(res.get("number")), price, cost, "waiting", datetime.now().isoformat(timespec="seconds")),
        )
        num_id = cur.lastrowid
    await callback.message.answer(
        "✅ <b>Raqam tayyor!</b>\n━━━━━━━━━━━━━━━\n"
        f"🌍 {country_label(code)}\n"
        f"📞 Raqam: <code>{html.escape(str(res.get('number')))}</code>\n"
        f"💰 To‘landi: {fmt(price)} so‘m\n"
        "━━━━━━━━━━━━━━━\n"
        "Raqamni kerakli ilovaga kiriting. SMS kod kelishi bilan yuboraman (yoki tugma orqali tekshiring) 👇",
        reply_markup=num_item_kb(num_id),
    )
    task = asyncio.create_task(_poll_sms(callback.message.chat.id, num_id))
    _NUM_TASKS.add(task)
    task.add_done_callback(_NUM_TASKS.discard)


@dp.callback_query(F.data.startswith("numsms:"))
async def num_sms_cb(callback: types.CallbackQuery):
    try:
        num_id = int(callback.data.split(":", 1)[1])
    except ValueError:
        await callback.answer()
        return
    row = conn.execute("SELECT * FROM numbers WHERE id=?", (num_id,)).fetchone()
    if not row or row["user_id"] != callback.from_user.id:
        await callback.answer("Topilmadi", show_alert=True)
        return
    await callback.answer()
    if row["status"] == "done" and row["code"]:
        await callback.message.answer(f"✅ SMS kod: <code>{html.escape(row['code'])}</code>")
        return
    if row["status"] == "refunded":
        await callback.message.answer("↩️ Bu raqam uchun pul qaytarilgan.")
        return
    try:
        res = await _num_fetch_sms(row)
    except Exception:
        logging.exception("SMS tekshirishda xatolik")
        await callback.message.answer("⚠️ Tekshirib bo‘lmadi. Birozdan keyin urinib ko‘ring.")
        return
    if isinstance(res, dict) and str(res.get("status", "")).lower() in _NUM_FAIL_STATUS:
        if _num_refund(row):
            await callback.message.answer("⚠️ Raqam bekor qilindi. Pul balansingizga qaytarildi.")
        return
    if isinstance(res, dict) and res.get("status") == "done" and res.get("code"):
        code = str(res["code"])
        with conn:
            conn.execute("UPDATE numbers SET status='done', code=? WHERE id=?", (code, num_id))
        pw = f"\n🔑 Parol: <code>{html.escape(str(res['password']))}</code>" if res.get("password") else ""
        await callback.message.answer(f"✅ <b>SMS kod:</b> <code>{html.escape(code)}</code>{pw}")
    elif isinstance(res, dict) and res.get("status") == "processing":
        await callback.message.answer("⏳ SMS hali kelmadi. Birozdan keyin qayta tekshiring.", reply_markup=num_item_kb(num_id))
    else:
        await callback.message.answer(f"ℹ️ Holat: {html.escape(str(res)[:200])}", reply_markup=num_item_kb(num_id))


@dp.callback_query(F.data == "numhist")
async def num_history(callback: types.CallbackQuery):
    rows = conn.execute(
        "SELECT id,country,number,status FROM numbers WHERE user_id=? ORDER BY id DESC LIMIT 10", (callback.from_user.id,)
    ).fetchall()
    await callback.answer()
    if not rows:
        await callback.message.answer("🛍 Siz hali raqam sotib olmagansiz.")
        return
    icons = {"waiting": "⏳", "done": "✅", "refunded": "↩️"}
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [IB(text=f"{icons.get(r['status'], '•')} {country_flag(r['country'])} {r['number']}", callback_data=f"mynum:{r['id']}")]
        for r in rows
    ])
    await callback.message.answer("🛍 <b>Sotib olgan raqamlarim</b>", reply_markup=kb)


@dp.callback_query(F.data.startswith("mynum:"))
async def num_my_item(callback: types.CallbackQuery):
    try:
        num_id = int(callback.data.split(":", 1)[1])
    except ValueError:
        await callback.answer()
        return
    row = conn.execute("SELECT * FROM numbers WHERE id=?", (num_id,)).fetchone()
    if not row or row["user_id"] != callback.from_user.id:
        await callback.answer("Topilmadi", show_alert=True)
        return
    await callback.answer()
    code = f"\n🔐 Kod: <code>{html.escape(row['code'])}</code>" if row["code"] else ""
    await callback.message.answer(
        f"📞 <code>{html.escape(row['number'] or '')}</code>\n🌍 {country_label(row['country'])}\n"
        f"💰 {fmt(row['price'])} so‘m • {row['status']}{code}",
        reply_markup=num_item_kb(num_id) if row["status"] == "waiting" else None,
    )


@dp.message(Command("numbalance"), F.from_user.id == ADMIN_ID)
async def admin_num_balance(message: types.Message):
    """Admin: raqam provayderidagi balans."""
    try:
        res = await num_api("GET", action="me")
    except Exception as e:
        await message.answer(f"⚠️ So‘rov bajarilmadi: {html.escape(str(e)[:200])}")
        return
    await message.answer(f"📞 Provayder: <code>{html.escape(str(res)[:300])}</code>")


@dp.message(Command("numrefund"), F.from_user.id == ADMIN_ID)
async def admin_num_refund(message: types.Message, command: CommandObject):
    """Admin: SMS kelmagan raqam uchun pulni qaytarish. /numrefund 12"""
    arg = (command.args or "").strip()
    if not arg.isdigit():
        await message.answer("Foydalanish: <code>/numrefund 12</code> (raqam buyurtmasining №)")
        return
    done, row = False, None
    with conn:
        row = conn.execute("SELECT * FROM numbers WHERE id=?", (int(arg),)).fetchone()
        if row and row["status"] != "refunded":
            conn.execute("UPDATE numbers SET status='refunded' WHERE id=?", (row["id"],))
            conn.execute("UPDATE users SET balance=balance+? WHERE user_id=?", (row["price"], row["user_id"]))
            done = True
    if not done:
        await message.answer("Topilmadi yoki allaqachon qaytarilgan.")
        return
    await message.answer(f"✅ № {row['id']}: {fmt(row['price'])} so‘m {row['user_id']} ga qaytarildi.")
    try:
        await bot.send_message(row["user_id"], f"↩️ Raqam buyurtmangiz uchun {fmt(row['price'])} so‘m balansingizga qaytarildi.")
    except Exception:
        pass


# ===================== O'YIN DONATI (PUBG Mobile, Mobile Legends) =====================
def _donat_game_title(game: str) -> str:
    if game in DONAT_GAME_NAMES:
        return DONAT_GAME_NAMES[game]
    name = next((it.get("display_name") for it in _DONAT_CACHE["data"] if it.get("game") == game and it.get("display_name")), None)
    return f"🎮 {name or game}"


def donat_home_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [IB(text="🎮 O‘yinlarga Donat", callback_data="dn_games"), IB(text="🎁 Giftlar", callback_data="dn_gifts")],
        [IB(text="⭐ Post Stars", callback_data="dn_post")],
    ])


DONAT_HOME_TEXT = ("🎮 <b>Donat</b> va 🎁 <b>Gift sovg‘alar</b> bo‘limiga xush kelibsiz!\n\n"
                   "O‘zingizga kerakli xizmatni tanlang 👇")


@dp.message(F.text == BTN_DONAT)
async def donat_menu(message: types.Message, state: FSMContext):
    await state.clear()
    await message.answer(DONAT_HOME_TEXT, reply_markup=donat_home_kb())


@dp.callback_query(F.data == "dn_home")
async def donat_home_cb(callback: types.CallbackQuery, state: FSMContext):
    await state.clear()
    try:
        await callback.message.edit_text(DONAT_HOME_TEXT, reply_markup=donat_home_kb())
    except TelegramBadRequest:
        await callback.message.answer(DONAT_HOME_TEXT, reply_markup=donat_home_kb())
    await callback.answer()


async def _donat_games_screen(message: types.Message, user_id: int):
    await dn_games_screen(message, user_id, "a", 0)


@dp.callback_query(F.data == "dn_games")
async def donat_games_cb(callback: types.CallbackQuery, state: FSMContext):
    await state.clear()
    await _donat_games_screen(callback.message, callback.from_user.id)
    await callback.answer()


async def _donat_list(target, game: str, page: int, edit: bool):
    items = [it for it in await donat_catalog() if it["game"] == game]
    if not items:
        await target.answer("⚠️ Bu o‘yin uchun mahsulot topilmadi.")
        return
    items.sort(key=lambda x: (str(x.get("category", "")), x["price_uzs"]))
    pages = max(1, (len(items) + DONAT_PAGE - 1) // DONAT_PAGE)
    page = max(0, min(page, pages - 1))
    chunk = items[page * DONAT_PAGE:(page + 1) * DONAT_PAGE]
    rows = [[IB(text=f"{it['name']} — {fmt(donat_sell_price(int(it['price_uzs'])))} so‘m", callback_data=f"dn_p:{it['product_sid']}")]
            for it in chunk]
    if pages > 1:
        nav = []
        if page > 0:
            nav.append(IB(text="◀", callback_data=f"dn_pg:{game}:{page - 1}"))
        nav.append(IB(text=f"📊 {page + 1}/{pages}", callback_data="dn_noop"))
        if page < pages - 1:
            nav.append(IB(text="▶", callback_data=f"dn_pg:{game}:{page + 1}"))
        rows.append(nav)
    text = f"{_donat_game_title(game)}\n━━━━━━━━━━━━━━━\nMahsulotni tanlang 👇"
    kb = InlineKeyboardMarkup(inline_keyboard=rows)
    if edit:
        try:
            await target.edit_text(text, reply_markup=kb)
        except TelegramBadRequest:
            pass
    else:
        await target.answer(text, reply_markup=kb)


@dp.callback_query(F.data.startswith("dn_g:"))
async def donat_game_chosen(callback: types.CallbackQuery):
    await _donat_list(callback.message, callback.data.split(":", 1)[1], 0, edit=False)
    await callback.answer()


@dp.callback_query(F.data.startswith("dn_pg:"))
async def donat_page_cb(callback: types.CallbackQuery):
    try:
        _, game, page = callback.data.split(":")
        page = int(page)
    except ValueError:
        await callback.answer()
        return
    await _donat_list(callback.message, game, page, edit=True)
    await callback.answer()


@dp.callback_query(F.data == "dn_noop")
async def donat_noop(callback: types.CallbackQuery):
    await callback.answer()


@dp.callback_query(F.data.startswith("dn_p:"))
async def donat_product_chosen(callback: types.CallbackQuery, state: FSMContext):
    sid = callback.data.split(":", 1)[1]
    prod = next((it for it in await donat_catalog() if it["product_sid"] == sid), None)
    if not prod:
        await callback.answer("Mahsulot topilmadi", show_alert=True)
        return
    cost = int(prod["price_uzs"])
    price = donat_sell_price(cost)
    await state.clear()
    await state.update_data(dn_sid=sid, dn_name=prod["name"], dn_game=prod["game"], dn_price=price, dn_need=bool(prod.get("need_server")))
    await state.set_state(BotStates.donat_pid)
    extra = "\nKeyin Zone ID so‘raladi." if prod.get("need_server") else ""
    await callback.message.answer(
        f"{_donat_game_title(prod['game'])}\n📦 <b>{html.escape(prod['name'])}</b> — <b>{fmt(price)} so‘m</b>\n\n"
        f"🆔 O‘yindagi <b>Player ID</b> ingizni yozing (faqat raqam).{extra}"
    )
    await callback.answer()


async def _donat_confirm_screen(message: types.Message, state: FSMContext):
    d = await state.get_data()
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [IB(text="✅ Tasdiqlash va to‘lash", callback_data="confirm_dn")],
        [IB(text="❌ Bekor qilish", callback_data="cancel_dn")],
    ])
    balance = get_balance(message.from_user.id)
    zone = f"\n🌐 Zone ID: <code>{html.escape(d['dn_zone'])}</code>" if d.get("dn_zone") else ""
    await message.answer(
        "📋 <b>BUYURTMANGIZNI TEKSHIRING</b>\n━━━━━━━━━━━━━━━\n"
        f"{_donat_game_title(d['dn_game'])}\n📦 {html.escape(d['dn_name'])}\n"
        f"🆔 Player ID: <code>{html.escape(d['dn_pid'])}</code>{zone}\n"
        "━━━━━━━━━━━━━━━\n"
        f"💰 To‘lov: <b>{fmt(d['dn_price'])} so‘m</b>\n"
        f"💳 Balansingiz: {fmt(balance)} so‘m {'✅' if balance >= d['dn_price'] else '⚠️ yetarli emas'}\n"
        "━━━━━━━━━━━━━━━\n⚠️ ID ni diqqat bilan tekshiring: noto‘g‘ri ID ga tushib qolsa, qaytarib bo‘lmaydi.",
        reply_markup=kb,
    )


@dp.callback_query(F.data == "cancel_dn")
async def cancel_dn(callback: types.CallbackQuery, state: FSMContext):
    await state.clear()
    await callback.message.edit_text("❌ Buyurtma bekor qilindi.")
    await callback.answer()


@dp.callback_query(F.data == "confirm_dn")
async def confirm_dn(callback: types.CallbackQuery, state: FSMContext):
    user = callback.from_user
    d = await state.get_data()
    sid, name, game, pid, price = d.get("dn_sid"), d.get("dn_name"), d.get("dn_game"), d.get("dn_pid"), d.get("dn_price")
    zone = d.get("dn_zone") or ""
    if not sid or not pid or not isinstance(price, int):
        await callback.answer("Buyurtma ma’lumotlari topilmadi. Qaytadan boshlang.", show_alert=True)
        await state.clear()
        return
    await state.clear()
    if not purchase_rate_ok():
        await callback.message.answer("⏳ Hozir buyurtmalar ko‘p. 1 daqiqadan keyin qayta urinib ko‘ring.")
        await callback.answer()
        return
    if not deduct_balance_if_sufficient(user.id, price):
        await callback.message.answer(
            f"❌ Mablag‘ yetarli emas. Balans: {fmt(get_balance(user.id))} so‘m. Kerak: {fmt(price)} so‘m.\n"
            "💳 Balansni «💳 Balans va Pul ishlash» bo‘limidan to‘ldiring."
        )
        await callback.answer()
        return
    with conn:
        cur = conn.execute(
            "INSERT INTO orders(user_id,service_key,service_name,amount,link,price,status,created_at) VALUES(?,?,?,?,?,?,?,?)",
            (user.id, f"donat_{sid}", f"{_donat_game_title(game)} — {name}", 1, f"{pid}:{zone}", price, "processing",
             datetime.now().isoformat(timespec="seconds")),
        )
        order_id = cur.lastrowid
    kind, info = await api_purchase("donat", f"vx-dn-{order_id}", user.id, product_sid=sid, player_id=pid, server_id=zone)
    await _finish_api_order(
        callback, user, order_id, price, kind, info, tag="🎮", title="Donat buyurtma",
        detail=(f"🎮 <b>O‘yin:</b> {_donat_game_title(game)}\n📦 <b>Mahsulot:</b> {html.escape(name)}\n"
                f"🆔 <b>Player ID:</b> <code>{html.escape(pid)}</code>" + (f" • Zone: <code>{html.escape(zone)}</code>" if zone else "") + "\n"),
        sync=False, done_text=f"{name} buyurtmasi qabul qilindi!",
    )


# ----- donat buyurtmalari holatini kuzatish -----
async def _donat_apply_status(r, info: dict):
    st = str(info.get("status", "")).lower()
    oid, uid = r["id"], r["user_id"]
    if st in ("completed", "success"):
        with conn:
            cur = conn.execute("UPDATE orders SET status='done' WHERE id=? AND status='processing'", (oid,))
        if cur.rowcount == 1:
            key = r["service_key"] or ""
            hint = ("Sovg‘a qabul qiluvchiga yetib bordi 🎁" if key.startswith("donat_gift_")
                    else "Postingizni tekshiring ⭐" if key == "donat_pstars" else "O‘yinni tekshiring 🎮")
            if key.startswith("donat_card_"):
                codes = info.get("codes") or []
                howto, redeem = _card_howto(key[len("donat_card_"):])
                if codes:
                    await deliver_codes(uid, oid, r["service_name"], codes, str(info.get("redeem_url") or redeem), howto)
                else:
                    await bot.send_message(uid, f"✅ <b>Buyurtma #{oid} bajarildi.</b> Kod hali ko‘rinmadi, tez orada «🔑 Kodlarim» da chiqadi. "
                                                "Chiqmasa, admin bilan bog‘laning.")
                    await notify_channel("", f"⚠️ Karta buyurtmasi № {oid}: provayder 'completed' dedi, lekin kod kelmadi.")
            else:
                await bot.send_message(uid, f"✅ <b>Buyurtma #{oid} bajarildi!</b>\n{html.escape(r['service_name'])}\n{hint}")
    elif st in ("failed", "refunded"):
        with conn:
            cur = conn.execute("UPDATE orders SET status='failed' WHERE id=? AND status='processing'", (oid,))
            if cur.rowcount == 1:
                conn.execute("UPDATE users SET balance=balance+? WHERE user_id=?", (r["price"], uid))
        if cur.rowcount == 1:
            await bot.send_message(uid, f"⚠️ Buyurtma #{oid} bajarilmadi. <b>{fmt(r['price'])} so‘m</b> balansingizga qaytarildi.")


async def donat_status_worker():
    await asyncio.sleep(40)
    while True:
        try:
            rows = conn.execute(
                "SELECT id,user_id,price,service_name,service_key,provider_order_id FROM orders "
                "WHERE service_key LIKE 'donat_%' AND status='processing' AND provider_order_id != '' ORDER BY id LIMIT 12"
            ).fetchall()
            for r in rows:
                try:
                    res = await donat_api("order_status", order_id=r["provider_order_id"])
                    if res.get("ok") and isinstance(res.get("result"), dict):
                        await _donat_apply_status(r, res["result"])
                except Exception:
                    logging.warning("Donat holati olinmadi (buyurtma %s)", r["id"], exc_info=True)
                await asyncio.sleep(2.5)
        except Exception:
            logging.exception("Donat holat kuzatuvchisi xatosi")
        await asyncio.sleep(45)


# ===================== DONAT v5: 200+ o'yin, gift kartalar, sevimlilar, qidiruv, xaridlarim, kodlarim =====================
DN_PAGE = 10          # bir sahifada nechta o'yin/karta
DN_PROD_PAGE = 8      # bir sahifada nechta mahsulot
DN_TTL = 600          # katalog keshi (soniya): provayder 5-10 daqiqada bir yangilashni tavsiya qiladi
HOT_WORDS = ("pubg", "mobile legends", "free fire", "roblox", "genshin")   # «Ommabop» uchun boshlang'ich ustuvorlik
_BANNER_DIR = os.path.dirname(os.path.abspath(__file__))
BANNER_GAMES = os.path.join(_BANNER_DIR, "banner_donat.jpg")    # ixtiyoriy: shu nomli rasm bo'lsa, ekran tepasida chiqadi
BANNER_CARDS = os.path.join(_BANNER_DIR, "banner_cards.jpg")

conn.execute("CREATE TABLE IF NOT EXISTS donat_fav (user_id INTEGER NOT NULL, grp TEXT NOT NULL, PRIMARY KEY (user_id, grp))")
conn.execute("CREATE TABLE IF NOT EXISTS donat_stats (grp TEXT PRIMARY KEY, cnt INTEGER NOT NULL DEFAULT 0)")
conn.execute("""CREATE TABLE IF NOT EXISTS gift_codes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    order_id INTEGER,
    title TEXT,
    code TEXT NOT NULL,
    redeem_url TEXT,
    created_at TEXT NOT NULL
)""")
conn.commit()

# provayder bu xatolarda pulni yechmagan yoki qaytargan: bizning balansga ham qaytaramiz
_UZ_SAFE_FAIL = {"PRICE_CHANGED", "GAME_NOT_FOUND", "PRODUCT_NOT_FOUND", "BAD_PLAYER", "PLAYER_NOT_FOUND", "SERVER_REQUIRED",
                 "CHECK_UNAVAILABLE", "TEMPORARILY_UNAVAILABLE", "INSUFFICIENT_BALANCE", "USER_BLOCKED", "BAD_KEY", "ORDER_FAILED"}
_UZ_ERR_TEXT = {
    "PRICE_CHANGED": "Narx o‘zgargan. Katalog yangilandi, qaytadan tanlang.",
    "PRODUCT_NOT_FOUND": "Bu mahsulot sotuvdan olingan. Ro‘yxatni yangilab qaytadan tanlang.",
    "GAME_NOT_FOUND": "Bu o‘yin hozir sotuvda emas.",
    "BAD_PLAYER": "Player ID noto‘g‘ri yozilgan.",
    "PLAYER_NOT_FOUND": "Bunday o‘yinchi topilmadi. ID ni tekshiring.",
    "SERVER_REQUIRED": "Server yoki Zone ID kerak.",
    "CHECK_UNAVAILABLE": "ID ni hozir tekshirib bo‘lmadi. Birozdan keyin urinib ko‘ring.",
    "TEMPORARILY_UNAVAILABLE": "Bu mahsulot vaqtincha mavjud emas.",
    "ORDER_FAILED": "Buyurtma bajarilmadi.",
}

_UZ = {"games": {"ts": 0.0, "data": [], "err": ""}, "cards": {"ts": 0.0, "data": [], "err": ""}}
_UZ_GAME: dict = {}


async def uz_get(action: str, **params) -> dict:
    session = await get_session()
    q = {"action": action, "key": DONAT_API_KEY, **params}
    async with session.get(DONAT_API_URL, params=q, headers=_DONAT_UA, timeout=aiohttp.ClientTimeout(total=40)) as resp:
        text = await resp.text()
    try:
        data = json.loads(text)
    except ValueError:
        raise RuntimeError(f"JSON emas: {text[:150]}")
    if not isinstance(data, dict):
        raise RuntimeError(f"Kutilmagan javob: {text[:150]}")
    return data


async def _uz_list(key: str, action: str, force: bool, need: str) -> list:
    c = _UZ[key]
    if not force and c["data"] and _tm.time() - c["ts"] < DN_TTL:
        return c["data"]
    try:
        res = await uz_get(action)
    except Exception as e:
        c["err"] = f"{type(e).__name__}: {e}"
        logging.warning("%s katalogi olinmadi: %s", action, c["err"])
        return c["data"]
    if res.get("ok") and isinstance(res.get("result"), list):
        items = [g for g in res["result"] if isinstance(g, dict) and g.get(need)]
        if items:
            c.update(ts=_tm.time(), data=items, err="")
            return items
    c["err"] = str(res)[:300]
    logging.warning("%s katalogi bo'sh/xato: %s", action, c["err"])
    return c["data"]


async def uz_games(force: bool = False) -> list:
    return await _uz_list("games", "games", force, "game")


async def uz_cards(force: bool = False) -> list:
    return await _uz_list("cards", "cards", force, "brand")


async def uz_game(code: str, force: bool = False) -> dict:
    c = _UZ_GAME.get(code)
    if not force and c and _tm.time() - c["ts"] < DN_TTL:
        return c["data"]
    try:
        res = await uz_get("game", game=code)
    except Exception:
        logging.warning("O'yin tafsiloti olinmadi: %s", code, exc_info=True)
        return c["data"] if c else {}
    if res.get("ok") and isinstance(res.get("result"), dict):
        _UZ_GAME[code] = {"ts": _tm.time(), "data": res["result"]}
        return res["result"]
    return c["data"] if c else {}


def uz_groups(games: list) -> dict:
    """Bir o'yinning mintaqalarini (group) bitta nom ostida birlashtiradi. Tartib provayderdagidek."""
    groups: dict = {}
    for g in games:
        name = str(g.get("group") or g.get("name") or g.get("game")).strip()
        groups.setdefault(name, []).append(g)
    return groups


def gkey(name: str) -> str:
    return hashlib.md5(name.encode("utf-8")).hexdigest()[:8]


def _name_by_key(groups: dict, k: str):
    return next((n for n in groups if gkey(n) == k), None)


def user_favs(uid: int) -> set:
    return {r[0] for r in conn.execute("SELECT grp FROM donat_fav WHERE user_id=?", (uid,))}


def toggle_fav(uid: int, name: str) -> bool:
    with conn:
        if name in user_favs(uid):
            conn.execute("DELETE FROM donat_fav WHERE user_id=? AND grp=?", (uid, name))
            return False
        conn.execute("INSERT OR IGNORE INTO donat_fav(user_id,grp) VALUES(?,?)", (uid, name))
        return True


def hot_names(groups: dict) -> list:
    """Ommabop: avval bizda ko'p sotilganlar, keyin mashhur o'yinlar (PUBG, MLBB, Free Fire, Roblox, Genshin)."""
    stats = {r[0]: r[1] for r in conn.execute("SELECT grp, cnt FROM donat_stats")}

    def kw(n: str) -> int:
        low = n.lower()
        for i, w in enumerate(HOT_WORDS):
            if w in low:
                return i
        return 99

    cand = [n for n in groups if stats.get(n, 0) > 0 or kw(n) < 99]
    cand.sort(key=lambda n: (-stats.get(n, 0), kw(n)))
    return cand[:30]


def _pager(prefix: str, page: int, pages: int) -> list:
    if pages <= 1:
        return []
    row = []
    row.append(IB(text="◀️ Oldingi", callback_data=f"{prefix}:{page - 1}") if page > 0 else IB(text="·", callback_data="dn_noop"))
    row.append(IB(text=f"{page + 1} / {pages}", callback_data="dn_noop"))
    row.append(IB(text="Keyingi ▶️", callback_data=f"{prefix}:{page + 1}") if page < pages - 1 else IB(text="·", callback_data="dn_noop"))
    return row


async def dn_show(target, text: str, kb, banner: str | None = None):
    """CallbackQuery bo'lsa joriy xabarni tahrirlaydi, Message bo'lsa yangi xabar yuboradi (rasm bo'lsa, rasm bilan)."""
    if isinstance(target, types.CallbackQuery):
        msg = target.message
        try:
            if msg.photo:
                await msg.edit_caption(caption=text[:1024], reply_markup=kb)
            else:
                await msg.edit_text(text, reply_markup=kb)
        except TelegramBadRequest as e:
            if "not modified" not in str(e).lower():
                await msg.answer(text, reply_markup=kb)
        return
    if banner and os.path.exists(banner):
        try:
            await target.answer_photo(FSInputFile(banner), caption=text[:1024], reply_markup=kb)
            return
        except Exception:
            logging.warning("Banner yuborilmadi: %s", banner, exc_info=True)
    await target.answer(text, reply_markup=kb)


def _admin_reason(uid: int, key: str) -> str:
    if uid == ADMIN_ID and _UZ[key].get("err"):
        return f"\n\n<b>Admin uchun sabab:</b>\n<code>{html.escape(str(_UZ[key]['err'])[:300])}</code>"
    return ""


# ---------- O'YINLAR RO'YXATI ----------
async def dn_games_screen(target, uid: int, flt: str = "a", page: int = 0):
    games = await uz_games()
    if not games:
        kb = InlineKeyboardMarkup(inline_keyboard=[[IB(text="⬅️ Donat menyusi", callback_data="dn_home")]])
        await dn_show(target, "⚠️ O‘yinlar ro‘yxatini hozir olib bo‘lmadi. Birozdan keyin urinib ko‘ring." + _admin_reason(uid, "games"), kb)
        return
    groups = uz_groups(games)
    favs = user_favs(uid)
    if flt == "f":
        names = [n for n in groups if n in favs]
    elif flt == "h":
        names = hot_names(groups)
    else:
        names = list(groups)
    pages = max(1, (len(names) + DN_PAGE - 1) // DN_PAGE)
    page = max(0, min(page, pages - 1))
    hot = set(hot_names(groups)[:6])
    rows = []
    if flt != "p":
        rows.append([IB(text="🎁 Gift kartalar", callback_data="dn_cards:0"), IB(text="🛍 Xaridlarim", callback_data="dn_my")])
    for n in names[page * DN_PAGE:(page + 1) * DN_PAGE]:
        if flt == "p":
            rows.append([IB(text=("⭐ " if n in favs else "➕ ") + n[:50], callback_data=f"dn_fa:{gkey(n)}:{page}")])
        else:
            rows.append([IB(text=("🔥 " if n in hot else "") + n[:55], callback_data=f"dn_gp:{gkey(n)}")])
    if pages > 1:
        rows.append(_pager(f"dn_gm:{flt}", page, pages))
    if flt == "p":
        rows.append([IB(text="✅ Tayyor", callback_data="dn_gm:f:0")])
    else:
        rows.append([IB(text=("✓ " if flt == "a" else "") + "📋 Hammasi", callback_data="dn_gm:a:0"),
                     IB(text=("✓ " if flt == "f" else "") + "⭐ Sevimli", callback_data="dn_gm:f:0"),
                     IB(text=("✓ " if flt == "h" else "") + "🔥 Ommabop", callback_data="dn_gm:h:0")])
        if flt == "f":
            rows.append([IB(text="➕ Sevimli o‘yin qo‘shish", callback_data="dn_gm:p:0")])
        rows.append([IB(text="🔍 Nomi orqali qidirish", callback_data="dn_srch:g")])
        rows.append([IB(text="⬅️ Orqaga", callback_data="dn_home")])
    if flt == "p":
        head = "➕ <b>Sevimli o‘yin qo‘shish</b>\n\nO‘yin ustiga bosing: ⭐ qo‘shiladi yoki olib tashlanadi."
    else:
        head = ("🎮 <b>O‘yinlarga Donat</b>\n\n⚡ To‘g‘ridan-to‘g‘ri o‘yindagi hisobingizga tushadi\n"
                "💸 Amalga oshmasa, pul avtomatik qaytadi\n\nO‘yin tanlang 👇")
        if flt == "f" and not names:
            head += "\n\n⭐ Sevimli o‘yinlar hali yo‘q. «➕ Sevimli o‘yin qo‘shish» tugmasini bosing."
        if flt == "h" and not names:
            head += "\n\n🔥 Hozircha ommabop o‘yinlar yo‘q."
    await dn_show(target, head, InlineKeyboardMarkup(inline_keyboard=[r for r in rows if r]), BANNER_GAMES)


@dp.callback_query(F.data.startswith("dn_gm:"))
async def dn_gm_cb(callback: types.CallbackQuery, state: FSMContext):
    _, flt, page = callback.data.split(":")
    await state.clear()
    await dn_games_screen(callback, callback.from_user.id, flt if flt in ("a", "f", "h", "p") else "a", int(page))
    await callback.answer()


@dp.callback_query(F.data.startswith("dn_fa:"))
async def dn_fav_pick_cb(callback: types.CallbackQuery):
    _, k, page = callback.data.split(":")
    games = await uz_games()
    name = _name_by_key(uz_groups(games), k)
    if name:
        on = toggle_fav(callback.from_user.id, name)
        await callback.answer("⭐ Sevimlilarga qo‘shildi" if on else "Sevimlilardan olib tashlandi")
    else:
        await callback.answer()
    await dn_games_screen(callback, callback.from_user.id, "p", int(page))


# ---------- O'YIN / MINTAQA ----------
async def dn_group_screen(target, uid: int, k: str):
    games = await uz_games()
    groups = uz_groups(games)
    name = _name_by_key(groups, k)
    if not name:
        await dn_games_screen(target, uid, "a", 0)
        return
    regs = groups[name]
    if len(regs) == 1:
        await dn_game_screen(target, uid, regs[0]["game"], 0)
        return
    fav = name in user_favs(uid)
    rows = [[IB(text=str(g.get("region") or g.get("name") or g["game"])[:55], callback_data=f"dn_gd:{g['game']}:0")] for g in regs]
    rows.append([IB(text=("❌ Sevimlilardan olib tashlash" if fav else "⭐ Sevimlilarga qo‘shish"), callback_data=f"dn_fav:{k}:-")])
    rows.append([IB(text="⬅️ Orqaga", callback_data="dn_gm:a:0")])
    note = str(regs[0].get("note") or "")
    await dn_show(target, f"🎮 <b>{html.escape(name)}</b>\n\n🌍 Mintaqani tanlang 👇" + (f"\n\n⚠️ {html.escape(note)}" if note else ""),
                  InlineKeyboardMarkup(inline_keyboard=rows))


@dp.callback_query(F.data.startswith("dn_gp:"))
async def dn_gp_cb(callback: types.CallbackQuery, state: FSMContext):
    await state.clear()
    await dn_group_screen(callback, callback.from_user.id, callback.data.split(":", 1)[1])
    await callback.answer()


@dp.callback_query(F.data.startswith("dn_fav:"))
async def dn_fav_toggle_cb(callback: types.CallbackQuery):
    _, k, code = callback.data.split(":")
    games = await uz_games()
    groups = uz_groups(games)
    name = _name_by_key(groups, k)
    if name:
        on = toggle_fav(callback.from_user.id, name)
        await callback.answer("⭐ Sevimlilarga qo‘shildi" if on else "Sevimlilardan olib tashlandi")
    else:
        await callback.answer()
    if code == "-":
        await dn_group_screen(callback, callback.from_user.id, k)
    else:
        await dn_game_screen(callback, callback.from_user.id, code, 0)


async def dn_game_screen(target, uid: int, code: str, page: int = 0):
    games = await uz_games()
    info = next((g for g in games if g.get("game") == code), {})
    det = await uz_game(code)
    prods = sorted([p for p in (det.get("products") or []) if isinstance(p, dict) and p.get("product_sid") and p.get("price_uzs")],
                   key=lambda p: int(float(p["price_uzs"])))
    groups = uz_groups(games)
    grp = str(info.get("group") or info.get("name") or det.get("name") or code)
    k = gkey(grp)
    multi = len(groups.get(grp, [])) > 1
    back = f"dn_gp:{k}" if multi else "dn_gm:a:0"
    if not prods:
        kb = InlineKeyboardMarkup(inline_keyboard=[[IB(text="⬅️ Orqaga", callback_data=back)]])
        await dn_show(target, "⚠️ Bu o‘yin mahsulotlari hozir mavjud emas. Birozdan keyin urinib ko‘ring.", kb)
        return
    pages = max(1, (len(prods) + DN_PROD_PAGE - 1) // DN_PROD_PAGE)
    page = max(0, min(page, pages - 1))
    rows = []
    for p in prods[page * DN_PROD_PAGE:(page + 1) * DN_PROD_PAGE]:
        price = donat_sell_price(int(float(p["price_uzs"])))
        rows.append([IB(text=f"{str(p.get('name'))[:40]} — {fmt(price)} so‘m", callback_data=f"dn_pr:{code}:{p['product_sid']}")])
    if pages > 1:
        rows.append(_pager(f"dn_gd:{code}", page, pages))
    fav = grp in user_favs(uid)
    rows.append([IB(text=("❌ Sevimlilardan olib tashlash" if fav else "⭐ Sevimlilarga qo‘shish"), callback_data=f"dn_fav:{k}:{code}")])
    rows.append([IB(text="⬅️ Orqaga", callback_data=back)])
    title = str(det.get("name") or info.get("name") or grp)
    note = str(info.get("note") or "")
    text = f"🎮 <b>{html.escape(title)}</b>\n\nMahsulotni tanlang 👇" + (f"\n\n⚠️ {html.escape(note)}" if note else "")
    await dn_show(target, text, InlineKeyboardMarkup(inline_keyboard=rows))


@dp.callback_query(F.data.startswith("dn_gd:"))
async def dn_gd_cb(callback: types.CallbackQuery, state: FSMContext):
    _, code, page = callback.data.split(":")
    await state.clear()
    await dn_game_screen(callback, callback.from_user.id, code, int(page))
    await callback.answer()


# ---------- MAHSULOT TANLANDI: ID -> server -> tekshiruv -> tasdiq ----------
@dp.callback_query(F.data.startswith("dn_pr:"))
async def dn_product_pick(callback: types.CallbackQuery, state: FSMContext):
    _, code, sid = callback.data.split(":", 2)
    games = await uz_games()
    info = next((g for g in games if g.get("game") == code), {})
    det = await uz_game(code)
    prod = next((p for p in (det.get("products") or []) if p.get("product_sid") == sid), None)
    if not prod:
        await callback.answer("Mahsulot topilmadi, ro‘yxat yangilandi", show_alert=True)
        await dn_game_screen(callback, callback.from_user.id, code, 0)
        return
    cost = int(float(prod["price_uzs"]))
    servers = [{"id": str(x.get("id")), "name": str(x.get("name") or x.get("id"))} for x in (det.get("servers") or []) if isinstance(x, dict)]
    await state.clear()
    await state.update_data(
        dg_code=code, dg_name=str(det.get("name") or info.get("name") or code), dg_grp=str(info.get("group") or info.get("name") or code),
        dg_sid=sid, dg_pname=str(prod.get("name")), dg_cost=cost, dg_price=donat_sell_price(cost),
        dg_ptype=str(info.get("player_id") or "number"), dg_smode=str(det.get("server") or info.get("server") or "none"),
        dg_servers=servers, dg_check=bool(info.get("check_player")), dg_note=str(info.get("note") or ""),
    )
    await state.set_state(BotStates.dn_player)
    ask = {"username": "O‘yindagi <b>username</b> ni yozing:", "text": "O‘yindagi <b>ID</b> ni yozing:"}.get(
        str(info.get("player_id") or "number"), "O‘yindagi <b>ID raqamingizni</b> yozing (faqat raqam):")
    await callback.message.answer(
        f"🎮 <b>{html.escape(str(det.get('name') or code))}</b>\n📦 {html.escape(str(prod.get('name')))} — <b>{fmt(donat_sell_price(cost))} so‘m</b>\n\n"
        f"🆔 {ask}" + (f"\n\n⚠️ {html.escape(str(info.get('note')))}" if info.get("note") else "")
    )
    await callback.answer()


async def _dn_after_player(msg: types.Message, uid: int, state: FSMContext):
    d = await state.get_data()
    mode = d.get("dg_smode", "none")
    if mode == "list" and d.get("dg_servers"):
        rows = [[IB(text=sv["name"][:40], callback_data=f"dn_sv:{i}")] for i, sv in enumerate(d["dg_servers"][:40])]
        await state.set_state(None)
        await msg.answer("🌍 Serverni tanlang 👇", reply_markup=InlineKeyboardMarkup(inline_keyboard=rows))
        return
    if mode in ("list", "text"):
        await state.set_state(BotStates.dn_server)
        await msg.answer("🌍 <b>Server / Zone ID</b> ni yozing (masalan: 3423):")
        return
    await _dn_verify_and_confirm(msg, uid, state)


@dp.message(BotStates.dn_player)
async def dn_player_input(message: types.Message, state: FSMContext):
    d = await state.get_data()
    t = (message.text or "").strip()
    ptype = d.get("dg_ptype", "number")
    ok = ((t.isdigit() and 3 <= len(t) <= 20) if ptype == "number"
          else bool(re.fullmatch(r"@?[A-Za-z0-9_.]{3,32}", t)) if ptype == "username" else 2 <= len(t) <= 64)
    if not ok:
        await message.answer("⚠️ ID noto‘g‘ri ko‘rinyapti. " + ("Faqat raqam yozing." if ptype == "number" else "Qaytadan yozing."))
        return
    await state.update_data(dg_pid=t.lstrip("@") if ptype == "username" else t, dg_server="", dg_server_name="")
    await _dn_after_player(message, message.from_user.id, state)


@dp.message(BotStates.dn_server)
async def dn_server_input(message: types.Message, state: FSMContext):
    t = (message.text or "").strip()
    if not 1 <= len(t) <= 32 or " " in t:
        await message.answer("⚠️ Server / Zone ID noto‘g‘ri. Qaytadan yozing.")
        return
    await state.update_data(dg_server=t, dg_server_name=t)
    await _dn_verify_and_confirm(message, message.from_user.id, state)


@dp.callback_query(F.data.startswith("dn_sv:"))
async def dn_server_pick(callback: types.CallbackQuery, state: FSMContext):
    d = await state.get_data()
    servers = d.get("dg_servers") or []
    try:
        sv = servers[int(callback.data.split(":", 1)[1])]
    except (ValueError, IndexError):
        await callback.answer("Qaytadan boshlang", show_alert=True)
        return
    await state.update_data(dg_server=sv["id"], dg_server_name=sv["name"])
    await callback.answer()
    await _dn_verify_and_confirm(callback.message, callback.from_user.id, state)


async def _dn_verify_and_confirm(msg: types.Message, uid: int, state: FSMContext):
    d = await state.get_data()
    nick = ""
    if d.get("dg_check"):
        try:
            res = await donat_api("check_player", game=d["dg_code"], player_id=d["dg_pid"], server_id=d.get("dg_server", ""))
        except Exception:
            res = None
        if isinstance(res, dict):
            if res.get("ok"):
                r = res.get("result") or {}
                if r.get("checked") and r.get("valid") is False:
                    await state.set_state(BotStates.dn_player)
                    await msg.answer("❌ Bunday o‘yinchi topilmadi. ID ni tekshirib, qaytadan yozing:")
                    return
                nick = str(r.get("player_name") or "")
            elif res.get("error") in ("BAD_PLAYER", "PLAYER_NOT_FOUND"):
                await state.set_state(BotStates.dn_player)
                await msg.answer("❌ Bunday o‘yinchi topilmadi. ID ni tekshirib, qaytadan yozing:")
                return
            elif res.get("error") == "SERVER_REQUIRED":
                await state.set_state(BotStates.dn_server)
                await msg.answer("🌍 <b>Server / Zone ID</b> kerak. Yozing:")
                return
    await state.update_data(dg_nick=nick)
    await state.set_state(None)
    d = await state.get_data()
    balance = get_balance(uid)
    price = d["dg_price"]
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [IB(text="✅ Tasdiqlash va to‘lash", callback_data="confirm_dn2")],
        [IB(text="❌ Bekor qilish", callback_data="cancel_dn")],
    ])
    await msg.answer(
        "📋 <b>BUYURTMANGIZNI TEKSHIRING</b>\n━━━━━━━━━━━━━━━\n"
        f"🎮 O‘yin: <b>{html.escape(d['dg_name'])}</b>\n📦 Mahsulot: <b>{html.escape(d['dg_pname'])}</b>\n"
        f"🆔 ID: <code>{html.escape(str(d['dg_pid']))}</code>\n"
        + (f"🌍 Server: {html.escape(str(d.get('dg_server_name') or d.get('dg_server')))}\n" if d.get("dg_server") else "")
        + (f"👤 O‘yinchi: <b>{html.escape(nick)}</b>\n" if nick else "")
        + "━━━━━━━━━━━━━━━\n"
        f"💰 To‘lov: <b>{fmt(price)} so‘m</b>\n"
        f"💳 Balansingiz: {fmt(balance)} so‘m {'✅' if balance >= price else '⚠️ yetarli emas'}\n"
        + (f"\n⚠️ {html.escape(d['dg_note'])}\n" if d.get("dg_note") else "")
        + "━━━━━━━━━━━━━━━\n👇 Hammasi to‘g‘rimi? (Ma’lumot noto‘g‘ri bo‘lsa, buyurtmani bekor qiling.)",
        reply_markup=kb,
    )


def _dn_stat(grp: str):
    with conn:
        conn.execute("INSERT INTO donat_stats(grp,cnt) VALUES(?,1) ON CONFLICT(grp) DO UPDATE SET cnt=cnt+1", (grp,))


@dp.callback_query(F.data == "confirm_dn2")
async def confirm_dn2(callback: types.CallbackQuery, state: FSMContext):
    user = callback.from_user
    d = await state.get_data()
    need = ("dg_code", "dg_sid", "dg_pid", "dg_price", "dg_cost")
    if any(d.get(k) in (None, "") for k in need):
        await callback.answer("Buyurtma ma’lumotlari topilmadi. Qaytadan boshlang.", show_alert=True)
        await state.clear()
        return
    price, cost = int(d["dg_price"]), int(d["dg_cost"])
    await state.clear()   # ikki marta bosishdan himoya
    if not purchase_rate_ok():
        await callback.message.answer("⏳ Hozir buyurtmalar ko‘p. 1 daqiqadan keyin qayta urinib ko‘ring.")
        await callback.answer()
        return
    if not deduct_balance_if_sufficient(user.id, price):
        await callback.message.answer(
            f"❌ Mablag‘ yetarli emas. Balans: {fmt(get_balance(user.id))} so‘m. Kerak: {fmt(price)} so‘m.\n"
            "💳 Balansni «💳 Balans va Pul ishlash» bo‘limidan to‘ldiring."
        )
        await callback.answer()
        return
    with conn:
        cur = conn.execute(
            "INSERT INTO orders(user_id,service_key,service_name,amount,link,price,status,created_at) VALUES(?,?,?,?,?,?,?,?)",
            (user.id, f"donat_{d['dg_code']}", f"🎮 {d['dg_name']} — {d['dg_pname']}", 1, str(d["dg_pid"]), price, "processing",
             datetime.now().isoformat(timespec="seconds")),
        )
        order_id = cur.lastrowid
    _dn_stat(d.get("dg_grp") or d["dg_name"])
    try:
        await callback.message.edit_text("⏳ Buyurtma yuborilmoqda, biroz kuting...")
    except TelegramBadRequest:
        pass
    params = {"game": d["dg_code"], "product_sid": d["dg_sid"], "player_id": str(d["dg_pid"]), "max_price": cost}
    if d.get("dg_server"):
        params["server_id"] = d["dg_server"]
    kind, info = await api_purchase("donat", f"vx-dn-{order_id}", user.id, **params)
    await _finish_api_order(
        callback, user, order_id, price, kind, info, tag="🎮", title="Donat buyurtma",
        detail=(f"🎮 <b>O‘yin:</b> {html.escape(d['dg_name'])}\n📦 <b>Mahsulot:</b> {html.escape(d['dg_pname'])}\n"
                f"🆔 <b>Player ID:</b> <code>{html.escape(str(d['dg_pid']))}</code>"
                + (f" • Server: <code>{html.escape(str(d['dg_server']))}</code>" if d.get("dg_server") else "")
                + (f"\n👤 <b>Nik:</b> {html.escape(str(d.get('dg_nick')))}" if d.get("dg_nick") else "") + "\n"),
        sync=False, done_text=f"{d['dg_pname']} buyurtmasi qabul qilindi!",
    )


# ---------- XARIDLARIM / KODLARIM ----------
_ST_ICON = {"done": "✅", "processing": "⏳", "failed": "↩️", "review": "🔎"}


@dp.callback_query(F.data == "dn_my")
async def dn_my_cb(callback: types.CallbackQuery):
    rows = conn.execute("SELECT id, service_name, price, status FROM orders WHERE user_id=? AND service_key LIKE 'donat_%' "
                        "ORDER BY id DESC LIMIT 15", (callback.from_user.id,)).fetchall()
    if rows:
        lines = [f"{_ST_ICON.get(r['status'], '•')} #{r['id']} • {html.escape(str(r['service_name']))} — {fmt(r['price'])} so‘m" for r in rows]
        text = ("🛍 <b>Xaridlarim</b> (oxirgi 15 ta)\n━━━━━━━━━━━━━━━\n" + "\n".join(lines)
                + "\n\n✅ bajarildi • ⏳ jarayonda • ↩️ pul qaytarildi • 🔎 tekshirilmoqda")
    else:
        text = "🛍 <b>Xaridlarim</b>\n\nHali xarid yo‘q."
    kb = InlineKeyboardMarkup(inline_keyboard=[[IB(text="🔑 Kodlarim", callback_data="dn_codes:0")],
                                               [IB(text="⬅️ Orqaga", callback_data="dn_gm:a:0")]])
    await dn_show(callback, text, kb)
    await callback.answer()


@dp.callback_query(F.data.startswith("dn_codes:"))
async def dn_codes_cb(callback: types.CallbackQuery):
    page = max(0, int(callback.data.split(":", 1)[1]))
    uid = callback.from_user.id
    total = conn.execute("SELECT COUNT(*) FROM gift_codes WHERE user_id=?", (uid,)).fetchone()[0]
    pages = max(1, (total + 4) // 5)
    page = min(page, pages - 1)
    rows = conn.execute("SELECT order_id, title, code, redeem_url FROM gift_codes WHERE user_id=? ORDER BY id DESC LIMIT 5 OFFSET ?",
                        (uid, page * 5)).fetchall()
    if rows:
        text = "🔑 <b>Kodlarim</b>\n━━━━━━━━━━━━━━━\n" + "\n\n".join(
            f"#{r['order_id']} • {html.escape(str(r['title']))}\n<code>{html.escape(str(r['code']))}</code>"
            + (f"\n🔗 {html.escape(str(r['redeem_url']))}" if r["redeem_url"] else "") for r in rows)
        text += "\n\n⚠️ Kodni hech kimga bermang."
    else:
        text = "🔑 <b>Kodlarim</b>\n\nHali kod yo‘q."
    kbrows = [_pager("dn_codes", page, pages)] if pages > 1 else []
    kbrows.append([IB(text="⬅️ Orqaga", callback_data="dn_cards:0")])
    await dn_show(callback, text, InlineKeyboardMarkup(inline_keyboard=kbrows))
    await callback.answer()


async def deliver_codes(uid: int, order_id: int, title: str, codes: list, redeem_url: str = "", howto: list | None = None):
    """Kodlarni bazaga saqlaydi va foydalanuvchiga yuboradi."""
    now = datetime.now().isoformat(timespec="seconds")
    with conn:
        for c in codes:
            conn.execute("INSERT INTO gift_codes(user_id,order_id,title,code,redeem_url,created_at) VALUES(?,?,?,?,?,?)",
                         (uid, order_id, title, str(c), redeem_url, now))
    text = (f"🔑 <b>{html.escape(title)}</b>\n\n" + "\n".join(f"<code>{html.escape(str(c))}</code>" for c in codes)
            + (f"\n\n🔗 Faollashtirish: {html.escape(redeem_url)}" if redeem_url else ""))
    if howto:
        text += "\n\n📖 <b>Qanday ishlatiladi:</b>\n" + "\n".join(f"{i}. {html.escape(str(x))}" for i, x in enumerate(howto[:6], 1))
    text += "\n\n⚠️ Kodni hech kimga bermang. Berilgan kod qaytarilmaydi. Keyin ham «🔑 Kodlarim» dan topasiz."
    await bot.send_message(uid, text[:4000])


# ---------- GIFT KARTALAR ----------
def _find_card(brand: str):
    return next((c for c in _UZ["cards"]["data"] if c.get("brand") == brand), None)


def _card_regions(card: dict) -> list:
    return [r for r in (card.get("regions") or []) if isinstance(r, dict) and r.get("products")]


def _find_card_product(sid: str):
    for c in _UZ["cards"]["data"]:
        for r in _card_regions(c):
            for p in r["products"]:
                if p.get("product_sid") == sid:
                    return c, r, p
    return None


def _card_howto(sid: str):
    found = _find_card_product(sid)
    if not found:
        return [], ""
    c = found[0]
    return [str(x) for x in (c.get("how_to") or [])], str(c.get("redeem_url") or "")


async def dn_cards_screen(target, uid: int, page: int = 0):
    cards = await uz_cards()
    if not cards:
        kb = InlineKeyboardMarkup(inline_keyboard=[[IB(text="⬅️ Orqaga", callback_data="dn_gm:a:0")]])
        await dn_show(target, "⚠️ Gift kartalar ro‘yxatini hozir olib bo‘lmadi. Birozdan keyin urinib ko‘ring." + _admin_reason(uid, "cards"), kb)
        return
    pages = max(1, (len(cards) + DN_PAGE - 1) // DN_PAGE)
    page = max(0, min(page, pages - 1))
    rows = [[IB(text=str(c.get("name") or c["brand"])[:55], callback_data=f"dn_cb:{c['brand']}")] for c in cards[page * DN_PAGE:(page + 1) * DN_PAGE]]
    if pages > 1:
        rows.append(_pager("dn_cards", page, pages))
    rows.append([IB(text="🔍 Nomi orqali qidirish", callback_data="dn_srch:c")])
    rows.append([IB(text="🔑 Kodlarim", callback_data="dn_codes:0"), IB(text="⬅️ Orqaga", callback_data="dn_gm:a:0")])
    await dn_show(target, "🎁 <b>Gift kartalar</b>\n\n⚡ Kod odatda darhol shu yerga keladi\n💸 Kod berilmasa, pul avtomatik qaytadi\n\nKartani tanlang 👇",
                  InlineKeyboardMarkup(inline_keyboard=rows), BANNER_CARDS)


@dp.callback_query(F.data.startswith("dn_cards:"))
async def dn_cards_cb(callback: types.CallbackQuery, state: FSMContext):
    await state.clear()
    await dn_cards_screen(callback, callback.from_user.id, int(callback.data.split(":", 1)[1]))
    await callback.answer()


async def dn_brand_screen(target, brand: str):
    card = _find_card(brand)
    regs = _card_regions(card) if card else []
    if not regs:
        await dn_cards_screen(target, 0, 0)
        return
    if len(regs) == 1:
        await dn_card_products(target, brand, 0)
        return
    rows = [[IB(text=str(r.get("region") or "Global")[:40], callback_data=f"dn_cr:{brand}:{i}")] for i, r in enumerate(regs)]
    rows.append([IB(text="⬅️ Orqaga", callback_data="dn_cards:0")])
    await dn_show(target, f"🎁 <b>{html.escape(str(card.get('name') or brand))}</b>\n\n🌍 Mintaqani tanlang.\n"
                          "⚠️ Mintaqa akkauntingizga mos bo‘lishi shart: AQSH kartasi Turkiya akkauntiga mos kelmaydi.",
                  InlineKeyboardMarkup(inline_keyboard=rows))


async def dn_card_products(target, brand: str, ri: int):
    card = _find_card(brand)
    regs = _card_regions(card) if card else []
    if not regs or ri >= len(regs):
        await dn_cards_screen(target, 0, 0)
        return
    reg = regs[ri]
    prods = sorted([p for p in reg["products"] if p.get("product_sid") and p.get("price_uzs")], key=lambda p: int(float(p["price_uzs"])))
    rows = [[IB(text=f"{str(p.get('name'))[:30]} — {fmt(donat_sell_price(int(float(p['price_uzs']))))} so‘m", callback_data=f"dn_cp:{p['product_sid']}")]
            for p in prods[:40]]
    rows.append([IB(text="⬅️ Orqaga", callback_data=(f"dn_cb:{brand}" if len(regs) > 1 else "dn_cards:0"))])
    await dn_show(target, f"🎁 <b>{html.escape(str(card.get('name') or brand))}</b> • 🌍 {html.escape(str(reg.get('region') or 'Global'))}\n\n"
                          "Nominalni tanlang 👇\n⚠️ Berilgan kod qaytarilmaydi. Mintaqani tekshiring.",
                  InlineKeyboardMarkup(inline_keyboard=rows))


@dp.callback_query(F.data.startswith("dn_cb:"))
async def dn_cb_cb(callback: types.CallbackQuery, state: FSMContext):
    await state.clear()
    await dn_brand_screen(callback, callback.data.split(":", 1)[1])
    await callback.answer()


@dp.callback_query(F.data.startswith("dn_cr:"))
async def dn_cr_cb(callback: types.CallbackQuery):
    _, brand, ri = callback.data.split(":")
    await dn_card_products(callback, brand, int(ri))
    await callback.answer()


@dp.callback_query(F.data.startswith("dn_cp:"))
async def dn_card_pick(callback: types.CallbackQuery, state: FSMContext):
    sid = callback.data.split(":", 1)[1]
    found = _find_card_product(sid)
    if not found:
        await callback.answer("Mahsulot topilmadi, ro‘yxat yangilandi", show_alert=True)
        await dn_cards_screen(callback, callback.from_user.id, 0)
        return
    card, reg, prod = found
    cost = int(float(prod["price_uzs"]))
    price = donat_sell_price(cost)
    await state.clear()
    await state.update_data(dc_sid=sid, dc_brand=str(card.get("name") or card.get("brand")), dc_pname=str(prod.get("name")),
                            dc_region=str(reg.get("region") or "Global"), dc_cost=cost, dc_price=price)
    balance = get_balance(callback.from_user.id)
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [IB(text="✅ Tasdiqlash va to‘lash", callback_data="confirm_dncard")],
        [IB(text="❌ Bekor qilish", callback_data="cancel_dn")],
    ])
    await callback.message.answer(
        "📋 <b>BUYURTMANGIZNI TEKSHIRING</b>\n━━━━━━━━━━━━━━━\n"
        f"🎁 Karta: <b>{html.escape(str(card.get('name') or card.get('brand')))}</b>\n📦 Nominal: <b>{html.escape(str(prod.get('name')))}</b>\n"
        f"🌍 Mintaqa: <b>{html.escape(str(reg.get('region') or 'Global'))}</b>\n━━━━━━━━━━━━━━━\n"
        f"💰 To‘lov: <b>{fmt(price)} so‘m</b>\n💳 Balansingiz: {fmt(balance)} so‘m {'✅' if balance >= price else '⚠️ yetarli emas'}\n"
        "━━━━━━━━━━━━━━━\n⚠️ Mintaqa akkauntingizga mos bo‘lishi shart. <b>Berilgan kod qaytarilmaydi.</b>\n👇 Hammasi to‘g‘rimi?",
        reply_markup=kb,
    )
    await callback.answer()


@dp.callback_query(F.data == "confirm_dncard")
async def confirm_dncard(callback: types.CallbackQuery, state: FSMContext):
    user = callback.from_user
    d = await state.get_data()
    if any(d.get(k) in (None, "") for k in ("dc_sid", "dc_price", "dc_cost")):
        await callback.answer("Buyurtma ma’lumotlari topilmadi. Qaytadan boshlang.", show_alert=True)
        await state.clear()
        return
    price, cost, sid = int(d["dc_price"]), int(d["dc_cost"]), d["dc_sid"]
    await state.clear()
    if not purchase_rate_ok():
        await callback.message.answer("⏳ Hozir buyurtmalar ko‘p. 1 daqiqadan keyin qayta urinib ko‘ring.")
        await callback.answer()
        return
    if not deduct_balance_if_sufficient(user.id, price):
        await callback.message.answer(
            f"❌ Mablag‘ yetarli emas. Balans: {fmt(get_balance(user.id))} so‘m. Kerak: {fmt(price)} so‘m.\n"
            "💳 Balansni «💳 Balans va Pul ishlash» bo‘limidan to‘ldiring."
        )
        await callback.answer()
        return
    title = f"{d['dc_brand']} — {d['dc_pname']}"
    with conn:
        cur = conn.execute(
            "INSERT INTO orders(user_id,service_key,service_name,amount,link,price,status,created_at) VALUES(?,?,?,?,?,?,?,?)",
            (user.id, f"donat_card_{sid}", f"🎁 {title}", 1, d["dc_region"], price, "processing", datetime.now().isoformat(timespec="seconds")),
        )
        order_id = cur.lastrowid
    try:
        await callback.message.edit_text("⏳ Kod olinmoqda, biroz kuting...")
    except TelegramBadRequest:
        pass
    kind, info = await api_purchase("card", f"vx-cd-{order_id}", user.id, product_sid=sid, max_price=cost)
    codes = (info.get("codes") if kind == "ok" and isinstance(info, dict) else None) or []
    await _finish_api_order(
        callback, user, order_id, price, kind, info, tag="🎁", title="Gift karta buyurtma",
        detail=f"🎁 <b>Karta:</b> {html.escape(title)}\n🌍 <b>Mintaqa:</b> {html.escape(d['dc_region'])}\n",
        sync=bool(codes), done_text=f"{title} buyurtmasi qabul qilindi!", eta="Kod tayyorlanmoqda, odatda bir necha soniya.",
    )
    if codes:
        howto, redeem = _card_howto(sid)
        await deliver_codes(user.id, order_id, f"🎁 {title}", codes, str(info.get("redeem_url") or redeem), howto)


# ---------- QIDIRUV ----------
@dp.callback_query(F.data.startswith("dn_srch:"))
async def dn_search_start(callback: types.CallbackQuery, state: FSMContext):
    scope = callback.data.split(":", 1)[1]
    await state.clear()
    await state.update_data(srch=scope if scope in ("g", "c") else "g")
    await state.set_state(BotStates.dn_search)
    await callback.message.answer("🔍 " + ("O‘yin" if scope == "g" else "Gift karta") + " nomini yozing (masalan: " + ("pubg" if scope == "g" else "steam") + "):")
    await callback.answer()


@dp.message(BotStates.dn_search)
async def dn_search_input(message: types.Message, state: FSMContext):
    q = (message.text or "").strip().lower()
    if len(q) < 2:
        await message.answer("⚠️ Kamida 2 ta harf yozing.")
        return
    scope = (await state.get_data()).get("srch", "g")
    await state.clear()
    if scope == "c":
        cards = await uz_cards()
        hits = [c for c in cards if q in str(c.get("name", "")).lower() or q in str(c.get("brand", "")).lower()][:15]
        rows = [[IB(text=str(c.get("name") or c["brand"])[:55], callback_data=f"dn_cb:{c['brand']}")] for c in hits]
        rows.append([IB(text="⬅️ Orqaga", callback_data="dn_cards:0")])
    else:
        groups = uz_groups(await uz_games())
        hits = [n for n in groups if q in n.lower()][:15]
        rows = [[IB(text=n[:55], callback_data=f"dn_gp:{gkey(n)}")] for n in hits]
        rows.append([IB(text="⬅️ Orqaga", callback_data="dn_gm:a:0")])
    await message.answer(f"🔍 Natija: {len(hits)} ta" if hits else "😔 Hech narsa topilmadi. Boshqa nom bilan urinib ko‘ring.",
                         reply_markup=InlineKeyboardMarkup(inline_keyboard=rows))


@dp.message(Command("donatrefresh"), F.from_user.id == ADMIN_ID)
async def admin_donat_refresh(message: types.Message):
    """Admin: o'yinlar va kartalar keshini darhol yangilaydi."""
    _UZ_GAME.clear()
    games, cards = await uz_games(True), await uz_cards(True)
    await message.answer(f"✅ Katalog yangilandi: {len(games)} ta o‘yin (mintaqalar bilan), {len(cards)} ta karta brendi.")


# ===================== BAZA ZAXIRASI (backup / restore) =====================
BACKUP_EVERY_HOURS = int(os.getenv("BACKUP_EVERY_HOURS", "24"))     # avto-zaxira oralig'i (soat), 0 = o'chiq
RESTORE_MAX_BYTES = 20 * 1024 * 1024                                 # Telegram bot yuklab ola oladigan fayl chegarasi


def db_stats(c=None) -> tuple:
    """(foydalanuvchilar soni, jami balans)"""
    row = (c or conn).execute("SELECT COUNT(*), COALESCE(SUM(balance),0) FROM users").fetchone()
    return int(row[0]), int(row[1])


def db_is_persistent() -> bool:
    """Railway'da baza doimiy diskda (Volume) turibdimi? Railway bo'lmasa (o'z kompyuter/VPS) fayl o'chmaydi."""
    if not (os.getenv("RAILWAY_ENVIRONMENT") or os.getenv("RAILWAY_PROJECT_ID")):
        return True
    vol = os.getenv("RAILWAY_VOLUME_MOUNT_PATH", "")
    return bool(vol) and os.path.abspath(DB_PATH).startswith(os.path.abspath(vol))


async def send_db_backup(chat_id: int, title: str) -> bool:
    tmp = os.path.join(tempfile.gettempdir(), f"verixuz_{datetime.now():%Y%m%d_%H%M%S}.db")
    try:
        conn.commit()
        dst = sqlite3.connect(tmp)
        try:
            conn.backup(dst)          # to'liq va izchil nusxa (WAL ham hisobga olinadi)
        finally:
            dst.close()
        users, total = db_stats()
        await bot.send_document(
            chat_id, FSInputFile(tmp),
            caption=f"{title}\n👥 Foydalanuvchilar: {users}\n💰 Jami balans: {fmt(total)} so‘m",
        )
        return True
    except Exception:
        logging.exception("Baza zaxirasini yuborib bo'lmadi")
        return False
    finally:
        try:
            os.remove(tmp)
        except OSError:
            pass


async def db_backup_worker():
    await asyncio.sleep(120)
    while True:
        await send_db_backup(ADMIN_ID, "💾 Avto-zaxira")
        await asyncio.sleep(max(1, BACKUP_EVERY_HOURS) * 3600)


async def startup_report():
    try:
        users, total = db_stats()
        if db_is_persistent():
            tail = "✅ Baza doimiy diskda."
        else:
            tail = ("⚠️ <b>DIQQAT: baza doimiy diskda emas!</b> Har safar qayta deploy qilinganda foydalanuvchilar va "
                    "balanslar O‘CHADI. Railway’da Volume ulang (mount path: <code>/data</code>), shundan oldin /backup bilan zaxira oling.")
        await bot.send_message(ADMIN_ID, f"🟢 Bot ishga tushdi\n🗄 Baza: <code>{html.escape(DB_PATH)}</code>\n"
                                         f"👥 {users} ta foydalanuvchi • 💰 {fmt(total)} so‘m\n"
                                         f"🎭 Animatsiyali emoji: {len(EMOJI_IDS)} ta ({'yoqilgan' if EMOJI_OK else 'O‘CHIRILGAN'})\n"
                                         + (f"🧹 Noto‘g‘ri kalit o‘chirildi: {html.escape(' '.join(EMOJI_DROPPED))}\n" if EMOJI_DROPPED else "")
                                         + (f"🌐 Mini ilova: {WEBAPP_URL}\n" if WEBAPP_URL else "⚠️ Mini ilova manzili yo‘q: Railway → Settings → Networking → Generate Domain\n")
                                         + tail)
    except Exception:
        logging.exception("Ishga tushish hisoboti yuborilmadi")


@dp.message(Command("backup"), F.from_user.id == ADMIN_ID)
async def admin_backup(message: types.Message):
    """Admin: bazaning to'liq nusxasini fayl qilib yuboradi."""
    if not await send_db_backup(message.chat.id, "💾 Baza zaxirasi"):
        await message.answer("⚠️ Zaxira yuborilmadi (Railway loglarini tekshiring).")


@dp.message(F.document, F.from_user.id == ADMIN_ID, F.caption.startswith("/restore"))
async def admin_restore(message: types.Message):
    """Admin: .db faylni shu buyruq izohi (caption: /restore) bilan yuborsa, baza tiklanadi."""
    doc = message.document
    if (doc.file_size or 0) > RESTORE_MAX_BYTES:
        await message.answer("⚠️ Fayl 20 MB dan katta, Telegram orqali tiklab bo‘lmaydi. Railway CLI bilan yuklang "
                             "(railway volume files upload).")
        return
    tmp = os.path.join(tempfile.gettempdir(), f"restore_{datetime.now():%Y%m%d_%H%M%S}.db")
    try:
        await bot.download(doc, destination=tmp)
        src = sqlite3.connect(tmp)
        try:
            if src.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                raise ValueError("fayl buzilgan")
            tables = {r[0] for r in src.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            if not {"users", "orders"} <= tables:
                raise ValueError("bu VerixUz bazasi emas (users/orders jadvallari yo‘q)")
            new_users, new_total = db_stats(src)
            # tiklash qaytarilmaydi: avval hozirgi bazani adminga yuboramiz
            await send_db_backup(message.chat.id, "💾 Tiklashdan OLDINGI baza (xavfsizlik nusxasi)")
            conn.commit()
            src.backup(conn)
        finally:
            src.close()
        await message.answer(
            f"✅ Baza tiklandi.\n👥 {new_users} ta foydalanuvchi • 💰 {fmt(new_total)} so‘m\n\n"
            "Endi Railway’da xizmatni <b>Restart</b> qiling (xizmat → ⋮ → Restart), shunda hamma narsa yangi bazaga to‘liq o‘tadi."
        )
    except Exception as e:
        logging.exception("Bazani tiklab bo'lmadi")
        await message.answer(f"❌ Tiklanmadi: {html.escape(str(e))[:300]}\nHozirgi baza o‘zgarmadi.")
    finally:
        try:
            os.remove(tmp)
        except OSError:
            pass


# ===================== GIFT SOVG‘ALAR va POST STARS (uzbek-seen API v3) =====================
GIFT_MARKUP_PCT = int(os.getenv("GIFT_MARKUP_PCT", "10"))             # gift ustamasi (%)
GIFT_MARKUP_MIN = int(os.getenv("GIFT_MARKUP_MIN", "500"))            # gift ustamasi kamida (so'm)
GIFT_PER_STAR = int(os.getenv("GIFT_PRICE_PER_STAR", "300"))          # provayder narx bermasa: 1 star = shuncha so'm
POST_STARS_PRICE_DEFAULT = int(os.getenv("POST_STARS_PRICE", "260"))  # postga 1 star narxi (so'm), /setpoststars bilan o'zgaradi
POST_STARS_MIN = int(os.getenv("POST_STARS_MIN", "1"))
POST_STARS_MAX = int(os.getenv("POST_STARS_MAX", "10000"))
GIFT_PAGE = 8
_GIFT_CACHE = {"ts": 0.0, "data": [], "err": "", "raw": ""}
_GIFT_LOCK = asyncio.Lock()
_GIFT_LAST = {"oid": ""}
POST_URL_RE = re.compile(r"^(?:https?://)?t\.me/([A-Za-z][A-Za-z0-9_]{3,31})/(\d+)/?(?:\?\S*)?$", re.I)


def post_stars_price_1() -> int:
    v = get_setting("post_stars_price")
    return int(v) if v and v.isdigit() else POST_STARS_PRICE_DEFAULT


def post_stars_price(n: int) -> int:
    return ((n * post_stars_price_1() + 99) // 100) * 100


def gift_sell_price(cost: int, stars: int) -> int:
    if cost > 0:
        base = cost + max(int(cost * GIFT_MARKUP_PCT / 100), GIFT_MARKUP_MIN)
    else:
        base = stars * GIFT_PER_STAR
    return ((int(base) + 99) // 100) * 100


def _gift_pick(d: dict, keys):
    for k in keys:
        if d.get(k) not in (None, ""):
            return d[k]
    return None


def _gift_parse(result) -> list:
    """gifts_list javobini bir xil ko'rinishga keltiradi (format hujjatda ko'rsatilmagan, shuning uchun moslashuvchan)."""
    if isinstance(result, dict):
        found = next((result[k] for k in ("gifts", "items", "list", "data", "result") if isinstance(result.get(k), list)), None)
        if found is None:
            found = [dict(v, id=v.get("id", k)) for k, v in result.items() if isinstance(v, dict)]
        result = found
    items = []
    for g in result or []:
        if not isinstance(g, dict) or g.get("available") is False or g.get("sold_out") or g.get("soldout"):
            continue
        gid = _gift_pick(g, ("gift_id", "id", "gid"))
        try:
            stars = int(float(_gift_pick(g, ("stars", "star_count", "price_stars", "cost_stars")) or 0))
            cost = int(float(_gift_pick(g, ("price_uzs", "cost_uzs")) or 0))
        except (TypeError, ValueError):
            continue
        if gid is None or (stars <= 0 and cost <= 0):
            continue
        emoji = str(_gift_pick(g, ("emoji", "sticker_emoji")) or "🎁")
        name = str(_gift_pick(g, ("name", "title")) or "")
        label = NOCE + (f"{emoji} {name}".strip() if name and name != emoji else emoji)   # gift emojisi oddiy qoladi
        items.append({"id": str(gid), "stars": stars, "cost": cost, "label": label[:24], "price": gift_sell_price(cost, stars)})
    items.sort(key=lambda x: (x["stars"] or x["cost"], x["id"]))
    return items


async def gift_catalog(force: bool = False) -> list:
    if not force and _GIFT_CACHE["data"] and _tm.time() - _GIFT_CACHE["ts"] < 300:
        return _GIFT_CACHE["data"]
    res = None
    err = ""
    try:
        res = await donat_api("gifts_list")
    except Exception as e:
        err = f"POST: {type(e).__name__}: {e}"
    if not (isinstance(res, dict) and res.get("ok")):
        try:
            session = await get_session()
            async with session.get(DONAT_API_URL, params={"action": "gifts_list", "key": DONAT_API_KEY}, headers=_DONAT_UA) as resp:
                text = await resp.text()
            data = json.loads(text)
            if isinstance(data, dict):
                res = data
        except Exception as e:
            err = (err + " | " if err else "") + f"GET: {type(e).__name__}: {e}"
    if isinstance(res, dict) and res.get("ok"):
        _GIFT_CACHE["raw"] = json.dumps(res.get("result"), ensure_ascii=False)[:1500]
        items = _gift_parse(res.get("result"))
        if items:
            _GIFT_CACHE.update(ts=_tm.time(), data=items, err="")
            return items
        err = "Javob tanilmadi (gifts_list formati kutilganidan boshqacha)"
    elif isinstance(res, dict):
        err = (err + " | " if err else "") + str(res)[:300]
    _GIFT_CACHE["err"] = err
    logging.warning("Gift katalogi olinmadi: %s", err)
    return _GIFT_CACHE["data"]


_GIFT_DONE = ("completed", "success", "failed", "refunded")


async def _gift_slot_wait(max_wait: int = 90):
    """Provayder bir vaqtda bitta gift/post_stars qabul qiladi (aks holda 409): oldingisi tugashini kutamiz."""
    oid = _GIFT_LAST["oid"]
    t0 = _tm.time()
    while oid and _tm.time() - t0 < max_wait:
        try:
            res = await donat_api("order_status", order_id=oid)
            st = str((res.get("result") or {}).get("status", "")).lower() if isinstance(res, dict) else ""
            if st in _GIFT_DONE:
                break
        except Exception:
            pass
        await asyncio.sleep(4)


async def api_purchase_serial(action: str, idem: str, user_id: int, **params):
    """gift / post_stars buyurtmalarini navbat bilan yuboradi (hammasi bitta uid dan ketadi)."""
    async with _GIFT_LOCK:
        kind, info = "unsure", ""
        for attempt in range(3):
            await _gift_slot_wait()
            kind, info = await api_purchase(action, idem, user_id, **params)
            if kind == "unsure" and "409" in str(info) and attempt < 2:
                await asyncio.sleep(10)
                continue
            break
        if kind == "ok" and isinstance(info, dict) and info.get("order_id"):
            _GIFT_LAST["oid"] = str(info["order_id"])
        return kind, info


# ---------- Giftlar ----------
async def _gift_list(message: types.Message, user_id: int, page: int, edit: bool):
    items = await gift_catalog()
    if not items:
        extra = f"\n\n<b>Admin uchun sabab:</b>\n<code>{html.escape(str(_GIFT_CACHE.get('err', ''))[:400])}</code>\n/giftlist" if user_id == ADMIN_ID else ""
        await message.answer("⚠️ Giftlar ro‘yxatini hozir olib bo‘lmadi. Birozdan keyin urinib ko‘ring." + extra)
        return
    pages = max(1, (len(items) + GIFT_PAGE - 1) // GIFT_PAGE)
    page = max(0, min(page, pages - 1))
    rows = []
    for g in items[page * GIFT_PAGE:(page + 1) * GIFT_PAGE]:
        star = f" • {g['stars']}⭐" if g["stars"] else ""
        rows.append([IB(text=f"{g['label']}{star} — {fmt(g['price'])} so‘m", callback_data=f"dn_gf:{g['id']}")])
    if pages > 1:
        nav = []
        if page > 0:
            nav.append(IB(text="◀", callback_data=f"dn_gfpg:{page - 1}"))
        nav.append(IB(text=f"📊 {page + 1}/{pages}", callback_data="dn_noop"))
        if page < pages - 1:
            nav.append(IB(text="▶", callback_data=f"dn_gfpg:{page + 1}"))
        rows.append(nav)
    rows.append([IB(text="⬅️ Donat menyusi", callback_data="dn_home")])
    text = "🎁 <b>Gift sovg‘alar</b>\n━━━━━━━━━━━━━━━\nSovg‘a anonim yuboriladi. Birini tanlang 👇"
    kb = InlineKeyboardMarkup(inline_keyboard=rows)
    if edit:
        try:
            await message.edit_text(text, reply_markup=kb)
        except TelegramBadRequest:
            pass
    else:
        await message.answer(text, reply_markup=kb)


@dp.callback_query(F.data == "dn_gifts")
async def gift_open(callback: types.CallbackQuery, state: FSMContext):
    await state.clear()
    await _gift_list(callback.message, callback.from_user.id, 0, edit=False)
    await callback.answer()


@dp.callback_query(F.data.startswith("dn_gfpg:"))
async def gift_page_cb(callback: types.CallbackQuery):
    try:
        page = int(callback.data.split(":", 1)[1])
    except ValueError:
        await callback.answer()
        return
    await _gift_list(callback.message, callback.from_user.id, page, edit=True)
    await callback.answer()


@dp.callback_query(F.data.startswith("dn_gf:"))
async def gift_chosen(callback: types.CallbackQuery, state: FSMContext):
    gid = callback.data.split(":", 1)[1]
    g = next((x for x in await gift_catalog() if x["id"] == gid), None)
    if not g:
        await callback.answer("Sovg‘a topilmadi", show_alert=True)
        return
    await state.clear()
    await state.update_data(gf_id=g["id"], gf_label=g["label"], gf_stars=g["stars"], gf_price=g["price"])
    await state.set_state(BotStates.gift_peer)
    await callback.message.answer(
        f"🎁 <b>{html.escape(g['label'])}</b> — <b>{fmt(g['price'])} so‘m</b>\n\n"
        "Sovg‘a oluvchining <b>@username</b> ini yozing (masalan: @username).\n"
        "🕶 Sovg‘a <b>anonim</b> yuboriladi."
    )
    await callback.answer()


async def _gift_confirm_screen(message: types.Message, user_id: int, state: FSMContext):
    d = await state.get_data()
    note = d.get("gf_note") or ""
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [IB(text="✅ Tasdiqlash va to‘lash", callback_data="confirm_dngift")],
        [IB(text="❌ Bekor qilish", callback_data="cancel_dn")],
    ])
    balance = get_balance(user_id)
    price = d["gf_price"]
    await message.answer(
        "📋 <b>BUYURTMANGIZNI TEKSHIRING</b>\n━━━━━━━━━━━━━━━\n"
        f"🎁 Sovg‘a: <b>{html.escape(d['gf_label'])}</b>\n"
        f"👤 Oluvchi: {html.escape(d['gf_peer'])}\n"
        + (f"💬 Izoh: {html.escape(note)}\n" if note else "")
        + "🕶 Anonim yuboriladi\n━━━━━━━━━━━━━━━\n"
        f"💰 To‘lov: <b>{fmt(price)} so‘m</b>\n"
        f"💳 Balansingiz: {fmt(balance)} so‘m {'✅' if balance >= price else '⚠️ yetarli emas'}\n"
        "━━━━━━━━━━━━━━━\n👇 Hammasi to‘g‘rimi?",
        reply_markup=kb,
    )


@dp.callback_query(F.data == "dn_gfskip", BotStates.gift_note)
async def gift_note_skip(callback: types.CallbackQuery, state: FSMContext):
    await state.update_data(gf_note="")
    await _gift_confirm_screen(callback.message, callback.from_user.id, state)
    await callback.answer()


@dp.callback_query(F.data == "confirm_dngift")
async def confirm_dngift(callback: types.CallbackQuery, state: FSMContext):
    user = callback.from_user
    d = await state.get_data()
    gid, label, price, peer = d.get("gf_id"), d.get("gf_label"), d.get("gf_price"), d.get("gf_peer")
    note = (d.get("gf_note") or "")[:200]
    if not gid or not peer or not isinstance(price, int):
        await callback.answer("Buyurtma ma’lumotlari topilmadi. Qaytadan boshlang.", show_alert=True)
        await state.clear()
        return
    await state.clear()  # ikki marta bosishdan himoya
    if not purchase_rate_ok():
        await callback.message.answer("⏳ Hozir buyurtmalar ko‘p. 1 daqiqadan keyin qayta urinib ko‘ring.")
        await callback.answer()
        return
    if not deduct_balance_if_sufficient(user.id, price):
        await callback.message.answer(
            f"❌ Mablag‘ yetarli emas. Balans: {fmt(get_balance(user.id))} so‘m. Kerak: {fmt(price)} so‘m.\n"
            "💳 Balansni «💳 Balans va Pul ishlash» bo‘limidan to‘ldiring."
        )
        await callback.answer()
        return
    with conn:
        cur = conn.execute(
            "INSERT INTO orders(user_id,service_key,service_name,amount,link,price,status,created_at) VALUES(?,?,?,?,?,?,?,?)",
            (user.id, f"donat_gift_{gid}", f"🎁 Gift {label} → {peer}", 1, peer, price, "processing",
             datetime.now().isoformat(timespec="seconds")),
        )
        order_id = cur.lastrowid
    try:
        await callback.message.edit_text("⏳ Sovg‘a yuborilmoqda, biroz kuting...")
    except TelegramBadRequest:
        pass
    params = {"gift_id": gid, "peer": peer}
    if note:
        params["note"] = note
    kind, info = await api_purchase_serial("gift", f"vx-gf-{order_id}", user.id, **params)
    await _finish_api_order(
        callback, user, order_id, price, kind, info, tag="🎁", title="Gift buyurtma",
        detail=f"🎁 <b>Sovg‘a:</b> {html.escape(label)}\n🎯 <b>Oluvchi:</b> {html.escape(peer)}\n"
               + (f"💬 <b>Izoh:</b> {html.escape(note)}\n" if note else ""),
        sync=False, done_text=f"{label} sovg‘asi {peer} ga yuborilmoqda!", eta="Odatda 5–60 soniya.",
    )


# ---------- Post Stars ----------
@dp.callback_query(F.data == "dn_post")
async def post_open(callback: types.CallbackQuery, state: FSMContext):
    await state.clear()
    await state.set_state(BotStates.post_url)
    await callback.message.answer(
        "⭐ <b>Post Stars</b>\n━━━━━━━━━━━━━━━\n"
        "Kanal postiga Stars (pullik reaksiya) yuboramiz.\n"
        f"💰 1 star = <b>{fmt(post_stars_price_1())} so‘m</b>\n\n"
        "📌 Shartlar:\n• Kanal <b>ochiq (public)</b> bo‘lsin\n• Postda <b>Stars reaksiyasi yoqilgan</b> bo‘lsin\n\n"
        "🔗 Post havolasini yuboring (masalan: https://t.me/kanal/123):"
    )
    await callback.answer()


async def _post_confirm_screen(message: types.Message, user_id: int, state: FSMContext, n: int):
    d = await state.get_data()
    price = post_stars_price(n)
    await state.update_data(ps_n=n, ps_price=price)
    await state.set_state(None)
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [IB(text="✅ Tasdiqlash va to‘lash", callback_data="confirm_dnpost")],
        [IB(text="❌ Bekor qilish", callback_data="cancel_dn")],
    ])
    balance = get_balance(user_id)
    await message.answer(
        "📋 <b>BUYURTMANGIZNI TEKSHIRING</b>\n━━━━━━━━━━━━━━━\n"
        f"🔗 Post: {html.escape(d['ps_url'])}\n"
        f"⭐ Stars: <b>{fmt(n)} ta</b>\n━━━━━━━━━━━━━━━\n"
        f"💰 To‘lov: <b>{fmt(price)} so‘m</b>\n"
        f"💳 Balansingiz: {fmt(balance)} so‘m {'✅' if balance >= price else '⚠️ yetarli emas'}\n"
        "━━━━━━━━━━━━━━━\n⚠️ Post ochiq kanalda bo‘lishi va Stars reaksiyasi yoqilgan bo‘lishi shart.",
        reply_markup=kb,
    )


@dp.callback_query(F.data.startswith("dn_pc:"), BotStates.post_count)
async def post_count_quick(callback: types.CallbackQuery, state: FSMContext):
    try:
        n = int(callback.data.split(":", 1)[1])
    except ValueError:
        await callback.answer()
        return
    if not POST_STARS_MIN <= n <= POST_STARS_MAX:
        await callback.answer("Miqdor noto‘g‘ri", show_alert=True)
        return
    await _post_confirm_screen(callback.message, callback.from_user.id, state, n)
    await callback.answer()


@dp.callback_query(F.data == "confirm_dnpost")
async def confirm_dnpost(callback: types.CallbackQuery, state: FSMContext):
    user = callback.from_user
    d = await state.get_data()
    url, n, price = d.get("ps_url"), d.get("ps_n"), d.get("ps_price")
    if not url or not isinstance(n, int) or not isinstance(price, int):
        await callback.answer("Buyurtma ma’lumotlari topilmadi. Qaytadan boshlang.", show_alert=True)
        await state.clear()
        return
    await state.clear()  # ikki marta bosishdan himoya
    if not purchase_rate_ok():
        await callback.message.answer("⏳ Hozir buyurtmalar ko‘p. 1 daqiqadan keyin qayta urinib ko‘ring.")
        await callback.answer()
        return
    if not deduct_balance_if_sufficient(user.id, price):
        await callback.message.answer(
            f"❌ Mablag‘ yetarli emas. Balans: {fmt(get_balance(user.id))} so‘m. Kerak: {fmt(price)} so‘m.\n"
            "💳 Balansni «💳 Balans va Pul ishlash» bo‘limidan to‘ldiring."
        )
        await callback.answer()
        return
    with conn:
        cur = conn.execute(
            "INSERT INTO orders(user_id,service_key,service_name,amount,link,price,status,created_at) VALUES(?,?,?,?,?,?,?,?)",
            (user.id, "donat_pstars", f"⭐ Post Stars — {fmt(n)} ta", n, url, price, "processing",
             datetime.now().isoformat(timespec="seconds")),
        )
        order_id = cur.lastrowid
    try:
        await callback.message.edit_text("⏳ Buyurtma yuborilmoqda, biroz kuting...")
    except TelegramBadRequest:
        pass
    kind, info = await api_purchase_serial("post_stars", f"vx-ps-{order_id}", user.id, post_url=url, count=n)
    await _finish_api_order(
        callback, user, order_id, price, kind, info, tag="⭐", title="Post Stars buyurtma",
        detail=f"🔗 <b>Post:</b> {html.escape(url)}\n⭐ <b>Stars:</b> {fmt(n)} ta\n",
        sync=False, done_text=f"{fmt(n)} stars postga yuborilmoqda!", eta="Odatda 5–60 soniya.",
    )


# ---------- admin ----------
@dp.message(Command("setpoststars"), F.from_user.id == ADMIN_ID)
async def admin_set_post_stars(message: types.Message, command: CommandObject):
    """/setpoststars 260  -> postga 1 star narxi 260 so'm"""
    arg = (command.args or "").strip().replace(" ", "")
    if arg.isdigit() and int(arg) >= 50:
        set_setting("post_stars_price", int(arg))
        await message.answer(f"✅ Postga 1 star = {fmt(int(arg))} so‘m.")
        return
    await message.answer(f"⭐ Hozir: postga 1 star = {fmt(post_stars_price_1())} so‘m\nO‘zgartirish: <code>/setpoststars 260</code>")


@dp.message(Command("giftlist"), F.from_user.id == ADMIN_ID)
async def admin_giftlist(message: types.Message):
    items = await gift_catalog(force=True)
    if not items:
        await message.answer(
            f"⚠️ Giftlar ro‘yxati olinmadi.\n<code>{html.escape(str(_GIFT_CACHE.get('err', ''))[:400])}</code>\n\n"
            f"Provayder javobi:\n<code>{html.escape(str(_GIFT_CACHE.get('raw', ''))[:800] or '—')}</code>"
        )
        return
    lines = [f"{html.escape(g['label'])} • id <code>{g['id']}</code> • {g['stars']}⭐ • tannarx "
             f"{fmt(g['cost']) if g['cost'] else '—'} • sotuv <b>{fmt(g['price'])}</b>" for g in items[:30]]
    note = "" if all(g["cost"] for g in items) else (
        f"\n\n⚠️ Ba’zi giftlarda tannarx yo‘q: narx 1 star = {fmt(GIFT_PER_STAR)} so‘m hisobidan qo‘yilgan "
        "(GIFT_PRICE_PER_STAR). Birinchi buyurtmadan keyin foyda xabarini tekshiring.")
    await message.answer(f"🎁 <b>Giftlar</b> (jami {len(items)})\n" + "\n".join(lines)
                         + f"\n\nUstama: {GIFT_MARKUP_PCT}% (kamida {fmt(GIFT_MARKUP_MIN)} so‘m)" + note)


@dp.message(Command("links"), F.from_user.id == ADMIN_ID)
async def admin_links(message: types.Message):
    """Admin: reklama uchun tayyor havolalar."""
    me = await bot.get_me()
    base = f"https://t.me/{me.username}"
    await message.answer(
        "🔗 <b>Reklama havolalari</b>\n\n"
        f"🎁 Gift bo‘limi:\n<code>{base}?start=gift</code>\n\n"
        f"🎮 Donat bo‘limi:\n<code>{base}?start=donat</code>\n\n"
        f"🏠 Bosh sahifa:\n<code>{base}</code>",
        disable_web_page_preview=True,
    )


@dp.message(Command("donatinfo"), F.from_user.id == ADMIN_ID)
async def admin_donat_info(message: types.Message):
    items = await donat_catalog(force=True)
    if not items:
        await message.answer(f"⚠️ Katalog olinmadi.\n<code>{html.escape(str(_DONAT_CACHE.get('err', ''))[:500])}</code>")
        return
    counts: dict = {}
    for it in items:
        counts[it["game"]] = counts.get(it["game"], 0) + 1
    lines = "\n".join(f"• {_donat_game_title(g)}: {n} ta mahsulot" for g, n in counts.items())
    await message.answer(
        f"🎮 <b>Donat katalogi</b> (jami {len(items)})\n{lines}\n\n"
        f"Ustama: {DONAT_MARKUP_PCT}% (kamida {fmt(DONAT_MARKUP_MIN)} so‘m)\n"
        "Provayder balansini har buyurtmadan keyin admin xabarida ko‘rasiz."
    )


@dp.callback_query(F.data == "sub_check")
async def sub_check(callback: types.CallbackQuery):
    uid = callback.from_user.id
    with conn:
        for sub in subs_all():
            if not sub["verify"]:  # tekshirib bo'lmaydigan (Instagram va h.k.): foydalanuvchi tasdiqlaydi
                conn.execute("INSERT OR IGNORE INTO sub_ok(user_id,sub_id) VALUES(?,?)", (uid, sub["id"]))
    for k in [k for k in _MEMBER_CACHE if k[1] == uid]:
        _MEMBER_CACHE.pop(k, None)
    missing = await subs_missing(uid)
    if missing:
        await callback.answer("Hali obuna bo‘lmagansiz: " + ", ".join(s["title"] for s in missing)[:150], show_alert=True)
        return
    try:
        await callback.message.delete()
    except Exception:
        pass
    await callback.message.answer("✅ <b>Rahmat!</b> Endi botdan foydalanishingiz mumkin.", reply_markup=main_menu(uid))
    await callback.answer()


@dp.callback_query(F.data == "admin_subs")
async def admin_subs_menu(callback: types.CallbackQuery, state: FSMContext):
    if callback.from_user.id != ADMIN_ID:
        await callback.answer("Ruxsat yo‘q", show_alert=True)
        return
    await state.clear()
    subs = subs_all()
    lines = ["📢 <b>Majburiy obuna</b>\n━━━━━━━━━━━━━━━"]
    if not subs:
        lines.append("Hozircha obuna qo‘shilmagan — bot hammaga ochiq.")
    for sb in subs:
        how = "✅ avtomatik tekshiriladi" if sb["verify"] else "☑️ foydalanuvchi o‘zi tasdiqlaydi"
        lines.append(f"{'📢' if sb['kind'] == 'tg' else '🔗'} <b>{html.escape(sb['title'])}</b> — {how}")
    rows = [[IB(text=f"🗑 {sb['title']}", callback_data=f"sub_del:{sb['id']}")] for sb in subs]
    rows.append([IB(text="➕ Obuna qo‘shish", callback_data="sub_add")])
    await callback.message.answer("\n".join(lines), reply_markup=InlineKeyboardMarkup(inline_keyboard=rows))
    await callback.answer()


@dp.callback_query(F.data == "sub_add")
async def sub_add_start(callback: types.CallbackQuery, state: FSMContext):
    if callback.from_user.id != ADMIN_ID:
        await callback.answer("Ruxsat yo‘q", show_alert=True)
        return
    await state.clear()
    await state.set_state(BotStates.sub_link)
    await callback.message.answer(
        "📢 <b>Obuna havolasini yuboring</b>\n\n"
        "• Telegram kanal: <code>https://t.me/kanal</code> yoki <code>@kanal</code>\n"
        "• Instagram akkaunt yoki boshqa sahifa: to‘liq havola\n\n"
        "⚠️ Telegram kanalda obunani tekshirish uchun botni o‘sha kanalga <b>admin</b> qiling."
    )
    await callback.answer()


@dp.callback_query(F.data.startswith("sub_del:"))
async def sub_del(callback: types.CallbackQuery):
    if callback.from_user.id != ADMIN_ID:
        await callback.answer("Ruxsat yo‘q", show_alert=True)
        return
    try:
        sid = int(callback.data.split(":", 1)[1])
    except ValueError:
        await callback.answer()
        return
    with conn:
        conn.execute("DELETE FROM subs WHERE id=?", (sid,))
        conn.execute("DELETE FROM sub_ok WHERE sub_id=?", (sid,))
    await callback.message.edit_text("🗑 Obuna o‘chirildi.")
    await callback.answer()


@dp.message(F.text == BTN_ADMIN)
async def admin_panel_message(message: types.Message, state: FSMContext):
    await state.clear()
    if message.from_user.id != ADMIN_ID:
        await message.answer("Ruxsat yo‘q.")
        return
    await message.answer("⚙️ <b>Admin panel</b>", reply_markup=admin_keyboard())


# ===================== TRANSLATION =====================
@dp.callback_query(F.data.startswith("tr:"))
async def translate_lang_chosen(callback: types.CallbackQuery, state: FSMContext):
    code = callback.data.split(":", 1)[1]
    if code not in LANGS:
        await callback.answer("Til topilmadi", show_alert=True)
        return
    await state.clear()
    await state.set_state(BotStates.translate)
    await state.update_data(lang=code)
    await callback.message.edit_text(
        f"✅ Tanlangan til: <b>{LANGS[code][0]}</b>\n\n"
        "Endi tarjima qilinadigan matnni yuboring ✍️",
        reply_markup=change_lang_kb(),
    )
    await callback.answer()


@dp.callback_query(F.data == "tr_change")
async def translate_change(callback: types.CallbackQuery, state: FSMContext):
    await state.clear()
    await callback.message.answer("🌐 Qaysi tilga tarjima qilamiz? 👇", reply_markup=lang_keyboard())
    await callback.answer()


# ===================== SMART ASSISTANT =====================
@dp.callback_query(F.data.startswith("as:"))
async def assistant_mode_chosen(callback: types.CallbackQuery, state: FSMContext):
    mode = callback.data.split(":", 1)[1]
    if mode not in ASSIST_MODES:
        await callback.answer("Rejim topilmadi", show_alert=True)
        return
    await state.clear()
    await state.set_state(BotStates.assistant)
    await state.update_data(mode=mode)
    title, hint, _ = ASSIST_MODES[mode]
    await callback.message.edit_text(
        f"{html.escape(title)}\n\n{html.escape(hint)}",
        reply_markup=change_mode_kb(),
    )
    await callback.answer()


@dp.callback_query(F.data == "as_change")
async def assistant_change(callback: types.CallbackQuery, state: FSMContext):
    await state.clear()
    await callback.message.answer("⚡️ Rejimni tanlang 👇", reply_markup=assist_keyboard())
    await callback.answer()


# ===================== AI CHAT =====================
@dp.callback_query(F.data == "ai_clear")
async def ai_clear(callback: types.CallbackQuery, state: FSMContext):
    await state.set_state(BotStates.ai_chat)
    await state.update_data(history=[])
    await callback.answer("Suhbat tozalandi ✅")


# ===================== SMM =====================
@dp.message(F.text == BTN_IG)
async def instagram_smm(message: types.Message, state: FSMContext):
    await state.clear()
    await message.answer("📸 <b>Instagram xizmatlari:</b>", reply_markup=service_keyboard("Instagram"))


@dp.message(F.text == BTN_TG)
async def telegram_smm(message: types.Message, state: FSMContext):
    await state.clear()
    await message.answer("✈️ <b>Telegram xizmatlari:</b>", reply_markup=service_keyboard("Telegram"))


@dp.message(F.text == BTN_YT)
async def youtube_smm(message: types.Message, state: FSMContext):
    await state.clear()
    await message.answer("🔴 <b>YouTube xizmatlari:</b>", reply_markup=service_keyboard("YouTube"))


@dp.message(F.text == BTN_FREE)
async def free_smm(message: types.Message, state: FSMContext):
    await state.clear()
    await message.answer(
        "🎁 <b>Bepul sinov</b>\n━━━━━━━━━━━━━━━\n"
        f"Xizmatni sinab ko‘ring: kuniga <b>{FREE_TRIAL_PER_DAY} ta</b> bepul buyurtma!\n"
        "⚠️ Miqdor kichik. Havolangiz (kanal/post/profil) <b>ochiq</b> bo‘lsin.",
        reply_markup=service_keyboard("Bepul"),
    )


@dp.message(F.text == BTN_TT)
async def tiktok_smm(message: types.Message, state: FSMContext):
    await state.clear()
    await message.answer("🎵 <b>TikTok xizmatlari:</b>", reply_markup=service_keyboard("TikTok"))


SMM_QUICK_AMOUNTS = (100, 250, 500, 1000, 2500, 5000, 10000, 25000)
SMM_LINK_EXAMPLE = {
    "Instagram": "https://www.instagram.com/username/",
    "Telegram": "https://t.me/kanal_nomi/123",
    "YouTube": "https://www.youtube.com/@kanal",
    "TikTok": "https://www.tiktok.com/@username/video/123",
}
SMM_EX = {
    "tg_profile": "https://t.me/kanal_nomi", "tg_post": "https://t.me/kanal_nomi/123", "tg_bot": "https://t.me/bot_nomi",
    "ig_profile": "https://www.instagram.com/username/", "ig_post": "https://www.instagram.com/p/ABC123xyz/",
    "yt_video": "https://www.youtube.com/watch?v=XXXXXXXXXXX", "yt_channel": "https://www.youtube.com/@kanal",
    "tt_profile": "https://www.tiktok.com/@username", "tt_video": "https://www.tiktok.com/@username/video/1234567890",
}
SMM_NET_DOMAINS = {
    "Telegram": ("t.me", "telegram.me"), "Instagram": ("instagram.com",),
    "YouTube": ("youtube.com", "youtu.be"), "TikTok": ("tiktok.com",),
}
SMM_AUTO = os.getenv("SMM_AUTO", "1") == "1"   # 1 = buyurtmalar provayderga avtomatik yuboriladi


# ===================== SMM: XIZMATNI AVTOMATIK YASHIRISH / OCHISH =====================
SMM_OFF_HOURS = int(os.getenv("SMM_OFF_HOURS", "6"))         # provayder rad etsa, xizmat necha soatga yashiriladi
SMM_SYNC_EVERY = int(os.getenv("SMM_SYNC_EVERY", "600"))      # provayder ro'yxatini tekshirish oralig'i (soniya)
# Provayder xatosida shu so'zlardan biri bo'lsa, xizmatning o'zi muammoli (balans yoki miqdor xatosi EMAS).
# Kerak bo'lsa shu ro'yxatga yangi so'z qo'shing.
_SMM_BAD_WORDS = ("taqiq", "запрещ", "forbidden", "not allowed", "disabled", "inactive",
                  "incorrect service", "invalid service", "service not found", "mavjud emas")
_SMM_ALERT_AT: dict = {}


def smm_should_hide(err: str) -> bool:
    e = (err or "").lower()
    return any(w in e for w in _SMM_BAD_WORDS)


def smm_is_off(key: str) -> bool:
    """True bo'lsa xizmat menyuda ko'rinmaydi va buyurtma qabul qilinmaydi."""
    if get_setting(f"smm_gone_{key}"):          # provayder ro'yxatidan yo'qolgan (qaytguncha yashirin)
        return True
    v = get_setting(f"smm_off_{key}")           # vaqtinchalik yashirilgan (muddati tugagach o'zi ochiladi)
    try:
        return bool(v) and time.time() < float(v)
    except ValueError:
        return False


def smm_hide(key: str, hours: float = None) -> None:
    set_setting(f"smm_off_{key}", time.time() + 3600 * (hours or SMM_OFF_HOURS))


def smm_show(key: str) -> None:
    with conn:
        conn.execute("DELETE FROM settings WHERE key IN (?,?)", (f"smm_off_{key}", f"smm_gone_{key}"))


def smm_alert_ok(key: str, gap: int = 1800) -> bool:
    """Bir xil xizmat bo'yicha ogohlantirish 30 daqiqada bir martadan ko'p yuborilmasin."""
    now = time.time()
    if now - _SMM_ALERT_AT.get(key, 0) < gap:
        return False
    _SMM_ALERT_AT[key] = now
    return True


async def smm_services_worker():
    """Provayderdagi xizmatlar ro'yxatini tekshiradi: yo'qolganini yashiradi, qaytganini ochadi."""
    await asyncio.sleep(60)
    miss: dict = {}
    while True:
        try:
            lst = await smm_api("services")
            if isinstance(lst, list) and len(lst) >= 20:    # bo'sh yoki xato javobda hech narsaga tegmaymiz
                ids = {str(it.get("service")) for it in lst if isinstance(it, dict)}
                for key, svc in SMM_SERVICES.items():
                    if not svc.get("sid"):
                        continue
                    gone = bool(get_setting(f"smm_gone_{key}"))
                    if str(svc["sid"]) in ids:
                        miss[key] = 0
                        if gone:
                            smm_show(key)
                            await notify_channel("", f"✅ <b>SMM xizmat qaytdi — yana ochildi</b>\n{html.escape(svc['name'])} (№ {svc['sid']})")
                    else:
                        miss[key] = miss.get(key, 0) + 1
                        if miss[key] >= 3 and not gone:      # ketma-ket 3 marta topilmasa
                            set_setting(f"smm_gone_{key}", 1)
                            await notify_channel("", f"🚫 <b>SMM xizmat provayderda topilmadi — yashirildi</b>\n{html.escape(svc['name'])} (№ {svc['sid']})\n"
                                                     "Qaytib kelsa o‘zi ochiladi.")
        except Exception:
            logging.exception("SMM xizmatlar kuzatuvchisi xatosi")
        await asyncio.sleep(SMM_SYNC_EVERY)


@dp.message(Command("starscost"), F.from_user.id == ADMIN_ID)
async def admin_stars_cost(message: types.Message):
    """Admin: oxirgi Stars buyurtmalarida provayder haqiqatda qancha yechgani va foyda."""
    rows = conn.execute(
        "SELECT amount, price, provider_cost FROM orders "
        "WHERE service_key LIKE 'stars_%' AND provider_cost IS NOT NULL "
        "ORDER BY id DESC LIMIT 20"
    ).fetchall()
    if not rows:
        await message.answer("Tannarx yozilgan Stars buyurtma hali yo‘q. Bitta kichik (50 ta) buyurtma berib, qayta urinib ko‘ring.")
        return
    stars = sum(r[0] for r in rows)
    sold = sum(r[1] for r in rows)
    cost = sum(r[2] for r in rows)
    per_cost = cost / stars
    per_sold = sold / stars
    await message.answer(
        f"⭐ <b>Stars tannarxi</b> (oxirgi {len(rows)} ta buyurtma)\n\n"
        f"Jami: {fmt(stars)} stars\n"
        f"Tannarx: <b>{per_cost:.1f} so‘m</b> / 1 stars\n"
        f"Sotuv: <b>{per_sold:.1f} so‘m</b> / 1 stars\n"
        f"Foyda: <b>{per_sold - per_cost:.1f} so‘m</b> / 1 stars\n\n"
        f"100 stars: tannarx {fmt(round(per_cost * 100))} → sotuv {fmt(stars_price(100))} so‘m\n"
        f"Jami foyda: {fmt(sold - cost)} so‘m"
    )


@dp.message(Command("smmoffs"), F.from_user.id == ADMIN_ID)
async def admin_smm_offs(message: types.Message):
    """Admin: hozir yashirilgan xizmatlar ro'yxati."""
    rows = []
    for k in SMM_SERVICES:
        if get_setting(f"smm_gone_{k}"):
            rows.append(f"<code>{k}</code> — provayderda topilmadi")
        elif smm_is_off(k):
            left = max(1, int((float(get_setting(f"smm_off_{k}")) - time.time()) / 60))
            rows.append(f"<code>{k}</code> — yashirin, ~{left} daqiqadan keyin qaytadi")
    await message.answer("🚫 <b>Yashirilgan xizmatlar:</b>\n" + "\n".join(rows) + "\n\nQo‘lda ochish: <code>/smmon kalit</code>"
                         if rows else "✅ Hamma xizmat yoqilgan.")


@dp.message(Command("smmon"), F.from_user.id == ADMIN_ID)
async def admin_smm_on(message: types.Message, command: CommandObject):
    key = (command.args or "").strip()
    if key not in SMM_SERVICES:
        await message.answer("Foydalanish: <code>/smmon kalit</code> (kalitlar: /smmprices, yashirinlar: /smmoffs)")
        return
    smm_show(key)
    await message.answer(f"✅ <code>{key}</code> yana ochildi.")


@dp.message(Command("starscost"), F.from_user.id == ADMIN_ID)
async def admin_stars_cost(message: types.Message):
    """Admin: oxirgi Stars buyurtmalarining tannarxi va foydasi (provayder yechgan summa bo'yicha)."""
    rows = conn.execute(
        "SELECT id, amount, price, provider_cost FROM orders "
        "WHERE service_key LIKE 'stars%' AND status='done' AND provider_cost IS NOT NULL AND amount > 0 "
        "ORDER BY id DESC LIMIT 10"
    ).fetchall()
    if not rows:
        await message.answer("ℹ️ Tannarxi yozilgan Stars buyurtma hali yo‘q.\n"
                             "Bitta Stars buyurtma bajarilgach, bu buyruq natija ko‘rsatadi.")
        return
    lines, tot_amount, tot_cost, tot_price = [], 0, 0, 0
    for oid, amount, price, cost in rows:
        tot_amount += amount; tot_cost += cost; tot_price += price
        lines.append(f"№{oid}: {fmt(amount)} ta | sotildi {fmt(price)} | tannarx {fmt(cost)} | "
                     f"1 ta = {cost / amount:.1f} so‘m | foyda {fmt(price - cost)}")
    avg_cost = tot_cost / tot_amount
    await message.answer(
        "⭐ <b>Stars tannarxi (oxirgi buyurtmalar)</b>\n\n" + "\n".join(lines) + "\n\n"
        f"📊 O‘rtacha tannarx: <b>{avg_cost:.1f} so‘m</b> / 1 Stars\n"
        f"💰 Sotuv narxi: <b>{stars_price_100() / 100:.1f} so‘m</b> / 1 Stars\n"
        f"📈 1 Stars dan foyda: <b>{stars_price_100() / 100 - avg_cost:.1f} so‘m</b>"
    )


SMM_MIN_PER_1000 = int(os.getenv("SMM_MIN_PER_1000", "3800"))   # 1000 ta uchun eng kam narx
SMM_MIN_ORDER = int(os.getenv("SMM_MIN_ORDER", "300"))           # buyurtma uchun eng kam summa


def smm_floor() -> int:
    v = get_setting("smm_floor")
    return int(v) if v and v.isdigit() else SMM_MIN_PER_1000


def smm_per_1000(service: dict) -> int:
    """1000 ta uchun sotuv narxi. Admin qo'lda qo'ygan narx (/setsmm) bo'lsa — o'sha; aks holda
    provayder narxi x koeffitsient (toifaga qarab), lekin eng kam narxdan (smm_floor) past emas."""
    if service.get("free"):
        return 0
    ov = get_setting(f"smm_price_{service.get('key', '')}")
    if ov and ov.isdigit():
        return int(ov)
    if service.get("price"):  # kodda SMM_SERVICES ichida "price": 6500 deb yozilgan bo'lsa
        return int(service["price"])
    rate = service["rate"]
    if rate < 2000:
        f = 3.0
    elif rate < 5000:
        f = 2.0
    elif rate < 20000:
        f = 1.6
    elif rate < 50000:
        f = 1.4
    else:
        f = 1.3
    return int(math.ceil(max(smm_floor(), rate * f) / 100.0)) * 100


def smm_price(service: dict, amount: int) -> int:
    if service.get("free"):
        return 0
    total = smm_per_1000(service) * amount / 1000
    return max(SMM_MIN_ORDER, int(math.ceil(total / 100.0)) * 100)


def smm_price_text(service: dict, amount: int) -> str:
    p = smm_price(service, amount)
    return "BEPUL 🎁" if p == 0 else f"{fmt(p)} so‘m"


def smm_price_line(service: dict) -> str:
    if service.get("free"):
        return "<b>BEPUL 🎁</b>"
    q0 = smm_q0(service)
    return f"<b>{fmt(smm_price(service, q0))} so‘m</b> / {fmt(q0)} ta"


def free_trials_today(user_id: int) -> int:
    today = datetime.now().strftime("%Y-%m-%d")
    return conn.execute(
        "SELECT COUNT(*) AS n FROM orders WHERE user_id=? AND price=0 AND substr(created_at,1,10)=?", (user_id, today)
    ).fetchone()["n"]


def smm_q0(service: dict) -> int:
    return max(1000, service["min"])


def smm_amount_keyboard(service: dict):
    if service.get("free"):
        amounts = sorted({service["min"], service["max"]})
    else:
        amounts = sorted({service["min"], *[a for a in SMM_QUICK_AMOUNTS if service["min"] < a <= service["max"]]})[:6]
    btns = [IB(text=f"{fmt(a)} ta • {smm_price_text(service, a)}", callback_data=f"smmq:{a}") for a in amounts]
    rows = [btns[i:i + 2] for i in range(0, len(btns), 2)]
    rows.append([IB(text="❌ Bekor qilish", callback_data="cancel_smm")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def smm_link_prompt(service: dict, amount: int, price: int) -> str:
    example = SMM_EX.get(service.get("ex"), SMM_LINK_EXAMPLE.get(service["network"], "https://..."))
    return (
        "✅ <b>Miqdor tanlandi</b>\n"
        "━━━━━━━━━━━━━━━\n"
        f"📊 Miqdor: <b>{fmt(amount)} ta</b>\n"
        f"💰 Jami: <b>{'BEPUL 🎁' if price == 0 else fmt(price) + ' so‘m'}</b>\n"
        "━━━━━━━━━━━━━━━\n"
        "🔗 Endi havolani yuboring\n"
        f"📎 Masalan: <code>{example}</code>"
    )


@dp.callback_query(F.data.startswith("smmq:"))
async def smm_quick_amount(callback: types.CallbackQuery, state: FSMContext):
    data = await state.get_data()
    service = SMM_SERVICES.get(data.get("smm_key"))
    if not service:
        await callback.answer("Buyurtma eskirgan. Xizmatni qaytadan tanlang.", show_alert=True)
        return
    try:
        amount = int(callback.data.split(":", 1)[1])
    except ValueError:
        await callback.answer()
        return
    if amount < service["min"] or amount > service["max"]:
        await callback.answer("Miqdor noto‘g‘ri", show_alert=True)
        return
    price = smm_price(service, amount)
    await state.update_data(amount=amount, total_price=price)
    await state.set_state(BotStates.smm_link)
    await callback.message.answer(smm_link_prompt(service, amount, price))
    await callback.answer()


@dp.callback_query(F.data.startswith("smm:"))
async def smm_service_chosen(callback: types.CallbackQuery, state: FSMContext):
    key = callback.data.split(":", 1)[1]
    service = SMM_SERVICES.get(key)
    if not service:
        await callback.answer("Xizmat topilmadi", show_alert=True)
        return
    if smm_is_off(key):
        await callback.answer("Bu xizmat hozircha mavjud emas. Boshqasini tanlang.", show_alert=True)
        return
    await state.clear()
    await state.update_data(smm_key=key, amount=None, link=None)
    await state.set_state(BotStates.smm_amount)
    await callback.message.answer(
        f"🎯 <b>{html.escape(service['name'])}</b>\n"
        "━━━━━━━━━━━━━━━\n"
        f"💰 Narx: {smm_price_line(service)}\n"
        f"📉 Minimal: <b>{fmt(service['min'])} ta</b> • 📈 Maksimal: <b>{fmt(service['max'])} ta</b>\n"
        "⚡️ Tez boshlanadi • 24/7\n"
        "━━━━━━━━━━━━━━━\n"
        "👇 Miqdorni tanlang yoki o‘zingiz yozing",
        reply_markup=smm_amount_keyboard(service),
    )
    await callback.answer()


@dp.message(BotStates.smm_amount)
async def process_smm_amount(message: types.Message, state: FSMContext):
    if not message.text or not message.text.strip().isdigit():
        await message.answer("⚠️ Miqdorni faqat butun son bilan kiriting.")
        return
    amount = int(message.text.strip())
    data = await state.get_data()
    service = SMM_SERVICES.get(data.get("smm_key"))
    if not service:
        await state.clear()
        await message.answer("Xizmat holati topilmadi. Qaytadan boshlang.", reply_markup=main_menu(message.from_user.id))
        return
    if amount < service["min"] or amount > service["max"]:
        await message.answer(f"⚠️ Miqdor {fmt(service['min'])} dan {fmt(service['max'])} gacha bo‘lishi kerak.")
        return
    price = smm_price(service, amount)
    await state.update_data(amount=amount, total_price=price)
    await state.set_state(BotStates.smm_link)
    await message.answer(smm_link_prompt(service, amount, price))


@dp.message(BotStates.smm_link)
async def process_smm_link(message: types.Message, state: FSMContext):
    link = (message.text or "").strip()
    parsed = urlparse(link)
    if parsed.scheme not in ("http", "https") or not parsed.netloc or "." not in parsed.netloc:
        await message.answer("⚠️ To‘liq havola yuboring. Masalan: https://www.instagram.com/username/")
        return
    data = await state.get_data()
    service = SMM_SERVICES.get(data.get("smm_key"))
    if not service or data.get("total_price") is None:
        await state.clear()
        await message.answer("Buyurtma ma’lumotlari eskirgan. Qaytadan boshlang.", reply_markup=main_menu(message.from_user.id))
        return
    doms = SMM_NET_DOMAINS.get(service.get("link_net", service["network"]), ())
    host = parsed.netloc.lower().split(":")[0]
    if doms and not any(host == d or host.endswith("." + d) for d in doms):
        ex = SMM_EX.get(service.get("ex"), "")
        await message.answer(f"⚠️ Bu xizmat uchun {service.get('link_net', service['network'])} havolasi kerak." + (f"\nMasalan: {ex}" if ex else ""))
        return
    await state.update_data(link=link)
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [IB(text="✅ Tasdiqlash va to‘lash", callback_data="confirm_smm")],
        [IB(text="❌ Bekor qilish", callback_data="cancel_smm")],
    ])
    balance = get_balance(message.from_user.id)
    enough = balance >= data["total_price"]
    await message.answer(
        "📋 <b>BUYURTMANGIZNI TEKSHIRING</b>\n"
        "━━━━━━━━━━━━━━━\n"
        f"📌 Xizmat: {html.escape(service['name'])}\n"
        f"📊 Miqdor: <b>{fmt(data['amount'])} ta</b>\n"
        f"🔗 Havola: {html.escape(link)}\n"
        "━━━━━━━━━━━━━━━\n"
        f"💰 To‘lov: <b>{'BEPUL 🎁' if data['total_price'] == 0 else fmt(data['total_price']) + ' so‘m'}</b>\n"
        f"💳 Balansingiz: {fmt(balance)} so‘m {'✅' if enough else '⚠️ yetarli emas'}\n"
        "━━━━━━━━━━━━━━━\n"
        "👇 Hammasi to‘g‘rimi?",
        reply_markup=kb, disable_web_page_preview=True,
    )


@dp.callback_query(F.data == "cancel_smm")
async def cancel_smm(callback: types.CallbackQuery, state: FSMContext):
    await state.clear()
    await callback.message.edit_text("❌ Buyurtma bekor qilindi.")
    await callback.answer()


@dp.callback_query(F.data == "confirm_smm")
async def confirm_smm(callback: types.CallbackQuery, state: FSMContext):
    user = callback.from_user
    data = await state.get_data()
    key = data.get("smm_key")
    service = SMM_SERVICES.get(key)
    amount, link, price = data.get("amount"), data.get("link"), data.get("total_price")
    if not service or not amount or not link or not isinstance(price, int):
        await callback.answer("Buyurtma ma’lumotlari topilmadi. Qaytadan boshlang.", show_alert=True)
        await state.clear()
        return
    # Qayta bosib yuborishdan (ikki marta pul yechilishidan) himoya: holatni darhol tozalaymiz
    await state.clear()
    if smm_is_off(key):
        await callback.message.answer("⚠️ Bu xizmat hozircha mavjud emas. Boshqa xizmatni tanlang.")
        await callback.answer()
        return

    if service.get("free"):
        if user.id != ADMIN_ID and free_trials_today(user.id) >= FREE_TRIAL_PER_DAY:
            await callback.message.answer("🎁 Bugungi bepul sinovingiz ishlatildi. Ertaga yana urinib ko‘ring yoki pullik xizmatdan foydalaning 😉")
            await callback.answer()
            return
    elif not deduct_balance_if_sufficient(user.id, price):
        balance = get_balance(user.id)
        await callback.message.answer(
            f"❌ Mablag‘ yetarli emas. Balans: {fmt(balance)} so‘m. Kerak: {fmt(price)} so‘m.\n"
            "💳 Balansni «💳 Balans» bo‘limidan to‘ldiring."
        )
        await callback.answer()
        return

    auto = bool(SMM_AUTO and service.get("sid") and SMM_API_URL and SMM_API_KEY)
    order_id = None
    provider_id = None
    try:
        with conn:
            cur = conn.execute(
                "INSERT INTO orders(user_id,service_key,service_name,amount,link,price,status,created_at) VALUES(?,?,?,?,?,?,?,?)",
                (user.id, key, service["name"], amount, link, price, "pending", datetime.now().isoformat(timespec="seconds")),
            )
            order_id = cur.lastrowid
        if auto:
            res = await smm_api("add", service=str(service["sid"]), link=link, quantity=str(amount))
            if not (isinstance(res, dict) and res.get("order")):
                raise RuntimeError(f"Provayder buyurtmani qabul qilmadi: {str(res)[:200]}")
            provider_id = str(res["order"])
            with conn:
                conn.execute("UPDATE orders SET provider_order_id=?, status='processing' WHERE id=?", (provider_id, order_id))
    except Exception as e:
        logging.exception("SMM buyurtmani yuborishda xatolik")
        with conn:
            conn.execute("UPDATE users SET balance=balance+? WHERE user_id=?", (price, user.id))
            if order_id is not None:
                conn.execute("DELETE FROM orders WHERE id=?", (order_id,))
        hide = bool(auto and smm_should_hide(str(e)))
        first_time = not smm_is_off(key)
        if hide:
            smm_hide(key)
        if auto and hide and first_time:        # xizmat yashirildi — adminga bir marta xabar
            await notify_channel("", f"🚫 <b>SMM xizmat yashirildi</b> ({SMM_OFF_HOURS} soatga)\n"
                                     f"Xizmat: {html.escape(service['name'])} (№ {service['sid']})\n"
                                     f"<code>{html.escape(str(e)[:300])}</code>\n"
                                     f"Qo‘lda ochish: <code>/smmon {key}</code>")
        elif auto and not hide and smm_alert_ok(key):   # boshqa xatolar — 30 daqiqada bir marta
            await notify_channel("", f"⚠️ <b>SMM provayder xatosi</b>\nXizmat: {html.escape(service['name'])} (№ {service['sid']})\n<code>{html.escape(str(e)[:300])}</code>\n"
                                     "Provayder balansini tekshiring: /smmbalance")
        if hide:
            await callback.message.edit_text("⚠️ Bu xizmat hozircha mavjud emas. Pul balansingizga qaytarildi. Boshqa xizmatni tanlang.")
        else:
            await callback.message.edit_text("⚠️ Buyurtma hozir bajarilmadi. Pul balansingizga qaytarildi. Birozdan keyin urinib ko‘ring.")
        await callback.answer()
        return

    uname = f"@{html.escape(user.username)}" if user.username else "ko‘rsatilmagan"
    line = "━━━━━━━━━━━━━━━\n"
    channel_text = (
        f"🧾 <b>BUYURTMA № {order_id}</b>\n"
        + line +
        f"👤 <b>Buyurtmachi:</b> {html.escape(user.full_name or '—')}\n"
        f"🔗 <b>Username:</b> {uname}\n"
        f"🆔 <b>ID:</b> <code>{user.id}</code>\n"
        f"📅 <b>Sana:</b> {now_uz()}\n"
        + line +
        f"📌 <b>Xizmat:</b> {html.escape(service['name'])}\n"
        f"📊 <b>Miqdor:</b> {fmt(amount)} ta\n"
        f"🔗 <b>Havola:</b> {html.escape(link)}\n"
        f"💰 <b>Summa:</b> {fmt(price)} so‘m\n"
        + line +
        (f"📌 <b>Holat:</b> ⚙️ Avtomatik bajarilmoqda (provayder № {provider_id})" if auto else "📌 <b>Holat:</b> ⏳ Bajarilishi kutilmoqda")
    )
    sent = await notify_channel(ORDER_CHANNEL, channel_text, disable_web_page_preview=True)
    if not sent and not auto:
        # qo'lda bajariladigan buyurtma adminga yetib bormadi — pulni qaytaramiz
        with conn:
            conn.execute("UPDATE users SET balance=balance+? WHERE user_id=?", (price, user.id))
            conn.execute("DELETE FROM orders WHERE id=?", (order_id,))
        await callback.message.edit_text("⚠️ Buyurtma yuborilmadi. Pul balansingizga qaytarildi. Keyinroq urinib ko‘ring.")
        await callback.answer()
        return

    await callback.message.edit_text(
        f"🎉 <b>Buyurtmangiz qabul qilindi!</b>\n\n"
        f"Buyurtma raqami: <b>#{order_id}</b>\nYechildi: <b>{fmt(price)} so‘m</b>\n"
        f"Qolgan balans: <b>{fmt(get_balance(user.id))} so‘m</b>\n\n"
        + ("⚙️ Buyurtma bajarilmoqda. Tugagach xabar beraman." if auto else "⏳ Tez orada bajariladi.")
    )
    await callback.message.answer("🎉")
    await callback.answer("Buyurtma qabul qilindi")


# ===================== SMM BUYURTMALAR HOLATI (provayderdan) =====================
SMM_STATUS_EVERY = 300  # soniya


async def _smm_apply_status(r, info: dict):
    st = str(info.get("status", "")).lower()
    oid, uid = r["id"], r["user_id"]
    if st == "completed":
        with conn:
            cur = conn.execute("UPDATE orders SET status='done' WHERE id=? AND status='processing'", (oid,))
        if cur.rowcount == 1:
            await bot.send_message(uid, f"✅ <b>Buyurtma #{oid} bajarildi!</b>\nRahmat, yana kutamiz 🤝")
    elif st in ("canceled", "cancelled"):
        with conn:
            cur = conn.execute("UPDATE orders SET status='canceled' WHERE id=? AND status='processing'", (oid,))
            if cur.rowcount == 1:
                conn.execute("UPDATE users SET balance=balance+? WHERE user_id=?", (r["price"], uid))
        if cur.rowcount == 1:
            await bot.send_message(uid, f"⚠️ Buyurtma #{oid} bekor qilindi. <b>{fmt(r['price'])} so‘m</b> balansingizga qaytarildi.")
    elif st == "partial":
        try:
            remains = float(info.get("remains") or 0)
        except ValueError:
            remains = 0
        refund = int(r["price"] * min(max(remains, 0), r["amount"]) / r["amount"]) if r["amount"] else 0
        with conn:
            cur = conn.execute("UPDATE orders SET status='partial' WHERE id=? AND status='processing'", (oid,))
            if cur.rowcount == 1 and refund > 0:
                conn.execute("UPDATE users SET balance=balance+? WHERE user_id=?", (refund, uid))
        if cur.rowcount == 1:
            await bot.send_message(uid, f"ℹ️ Buyurtma #{oid} qisman bajarildi. Bajarilmagan qismi uchun <b>{fmt(refund)} so‘m</b> balansingizga qaytarildi.")


async def smm_status_worker():
    """Har 5 daqiqada provayderdagi buyurtmalar holatini tekshiradi va foydalanuvchiga xabar beradi."""
    await asyncio.sleep(30)
    while True:
        try:
            rows = conn.execute(
                "SELECT id,user_id,amount,price,provider_order_id FROM orders "
                "WHERE status='processing' AND provider_order_id IS NOT NULL AND service_key NOT LIKE 'donat_%' ORDER BY id LIMIT 100"
            ).fetchall()
            if rows:
                res = await smm_api("status", orders=",".join(r["provider_order_id"] for r in rows))
                if isinstance(res, dict):
                    for r in rows:
                        info = res.get(str(r["provider_order_id"]))
                        if isinstance(info, dict):
                            try:
                                await _smm_apply_status(r, info)
                            except Exception:
                                logging.exception("SMM holatini qo'llashda xato (buyurtma %s)", r["id"])
        except Exception:
            logging.exception("SMM holat kuzatuvchisi xatosi")
        await asyncio.sleep(SMM_STATUS_EVERY)


# ===================== BALANCE / TOP-UP =====================
def balance_keyboard():
    return InlineKeyboardMarkup(inline_keyboard=[
        [IB(text="💳 Karta orqali to‘ldirish (avto)", callback_data="topup_hamyon")],
        [IB(text="👥 Referal havolam", callback_data="ref_link")],
    ])


@dp.callback_query(F.data == "topup_start")
async def topup_start(callback: types.CallbackQuery, state: FSMContext):
    await state.set_state(BotStates.topup_amount)
    await callback.message.answer("💳 Qancha summa kiritmoqchisiz? Faqat raqam yuboring (masalan 10000).")
    await callback.answer()


@dp.message(BotStates.topup_amount)
async def topup_amount(message: types.Message, state: FSMContext):
    if not message.text or not message.text.strip().isdigit():
        await message.answer("Summani raqam bilan yuboring.")
        return
    amount = int(message.text.strip())
    if amount < 1000 or amount > 10_000_000:
        await message.answer("Minimal 1 000 so‘m, maksimal 10 000 000 so‘m.")
        return
    await state.update_data(topup_amount=amount)
    await state.set_state(BotStates.receipt_photo)
    await message.answer(
        f"💳 Karta: <code>{html.escape(CARD_NUMBER)}</code>\nSumma: <b>{fmt(amount)} so‘m</b>\n\n"
        "To‘lovdan keyin chek rasmini yuboring."
    )


@dp.message(BotStates.receipt_photo, F.photo)
async def topup_receipt(message: types.Message, state: FSMContext):
    data = await state.get_data()
    amount = data.get("topup_amount")
    if not amount:
        await state.clear()
        await message.answer("Ariza muddati tugadi, qaytadan boshlang.")
        return
    file_id = message.photo[-1].file_id
    with conn:
        cur = conn.execute(
            "INSERT INTO topups(user_id,amount,photo_file_id,status,created_at) VALUES(?,?,?,'pending',?)",
            (message.from_user.id, amount, file_id, datetime.now().isoformat(timespec="seconds")),
        )
        topup_id = cur.lastrowid
    kb = InlineKeyboardMarkup(inline_keyboard=[[
        IB(text="✅ Tasdiqlash", callback_data=f"topup_ok:{topup_id}"),
        IB(text="❌ Rad etish", callback_data=f"topup_no:{topup_id}"),
    ]])
    caption = (f"💳 <b>Balans to‘ldirish so‘rovi #{topup_id}</b>\n"
               f"Foydalanuvchi: {message.from_user.id}\nSumma: {fmt(amount)} so‘m")
    try:
        await bot.send_photo(ADMIN_ID, file_id, caption=caption, reply_markup=kb)
    except Exception:
        logging.exception("Admin uchun chek yuborilmadi")
        with conn:
            conn.execute("DELETE FROM topups WHERE id=?", (topup_id,))
        await message.answer("Admin bilan bog‘lanib bo‘lmadi. Chek yuborilmadi, keyinroq urinib ko‘ring.")
        await state.clear()
        return
    await message.answer("✅ Chekingiz adminga yuborildi. Tekshirilgach balansingiz to‘ldiriladi.",
                         reply_markup=main_menu(message.from_user.id))
    await state.clear()


@dp.message(BotStates.receipt_photo)
async def topup_receipt_not_photo(message: types.Message):
    await message.answer("Chekni rasm ko‘rinishida yuboring.")


@dp.callback_query(F.data.startswith("topup_ok:"))
async def topup_approve(callback: types.CallbackQuery):
    if callback.from_user.id != ADMIN_ID:
        await callback.answer("Faqat admin tasdiqlashi mumkin.", show_alert=True)
        return
    topup_id = int(callback.data.split(":")[1])
    done, row = False, None
    with conn:
        row = conn.execute("SELECT user_id,amount,status FROM topups WHERE id=?", (topup_id,)).fetchone()
        if row and row["status"] == "pending":
            cur = conn.execute("UPDATE topups SET status='approved' WHERE id=? AND status='pending'", (topup_id,))
            if cur.rowcount == 1:
                conn.execute("UPDATE users SET balance=balance+? WHERE user_id=?", (row["amount"], row["user_id"]))
                done = True
    if not done:
        await callback.answer("Bu so‘rov oldin ko‘rib chiqilgan.", show_alert=True)
        return
    await callback.message.edit_caption(caption=(callback.message.caption or "") + "\n\n✅ TASDIQLANDI")
    try:
        await bot.send_message(
            row["user_id"],
            f"✅ Balansingiz {fmt(row['amount'])} so‘mga to‘ldirildi. Joriy balans: {fmt(get_balance(row['user_id']))} so‘m",
        )
    except Exception:
        pass
    await callback.answer("Tasdiqlandi")


@dp.callback_query(F.data.startswith("topup_no:"))
async def topup_reject(callback: types.CallbackQuery):
    if callback.from_user.id != ADMIN_ID:
        await callback.answer("Faqat admin rad etishi mumkin.", show_alert=True)
        return
    topup_id = int(callback.data.split(":")[1])
    done, row = False, None
    with conn:
        row = conn.execute("SELECT user_id,status FROM topups WHERE id=?", (topup_id,)).fetchone()
        if row and row["status"] == "pending":
            cur = conn.execute("UPDATE topups SET status='rejected' WHERE id=? AND status='pending'", (topup_id,))
            done = cur.rowcount == 1
    if not done:
        await callback.answer("Bu so‘rov oldin ko‘rib chiqilgan.", show_alert=True)
        return
    await callback.message.edit_caption(caption=(callback.message.caption or "") + "\n\n❌ RAD ETILDI")
    try:
        await bot.send_message(row["user_id"], "❌ Balans to‘ldirish chekingiz rad etildi. Batafsil ma’lumot uchun admin bilan bog‘laning.")
    except Exception:
        pass
    await callback.answer("Rad etildi")


@dp.callback_query(F.data == "ref_link")
async def referral_link(callback: types.CallbackQuery):
    global REFERRAL_FILE_ID
    me = await bot.get_me()
    row = conn.execute("SELECT total_referred FROM users WHERE user_id=?", (callback.from_user.id,)).fetchone()
    count = row["total_referred"] if row else 0
    text = (
        "👥 <b>Do‘stlaringizni taklif qiling!</b>\n"
        f"Har bir do‘st uchun <b>{fmt(REFERRAL_BONUS)} so‘m</b> bonus oling 🎁\n\n"
        f"🔗 <b>Referal havolangiz:</b>\nhttps://t.me/{me.username}?start=ref_{callback.from_user.id}\n\n"
        f"👤 Taklif qilganlaringiz: <b>{count}</b>"
    )
    try:
        if REFERRAL_FILE_ID:
            await callback.message.answer_photo(REFERRAL_FILE_ID, caption=text)
        elif os.path.exists(REFERRAL_IMG):
            sent = await callback.message.answer_photo(FSInputFile(REFERRAL_IMG), caption=text)
            REFERRAL_FILE_ID = sent.photo[-1].file_id
        else:
            await callback.message.answer(text)
    except Exception:
        logging.warning("Referal rasmi yuborilmadi", exc_info=True)
        await callback.message.answer(text)
    await callback.answer()


# ===================== PROMOCODE =====================
@dp.message(BotStates.promo)
async def promo_process(message: types.Message, state: FSMContext):
    if not message.text:
        await message.answer("Promokodni matn ko‘rinishida yuboring.")
        return
    uid = message.from_user.id
    ensure_user(uid, message.from_user.username or "", message.from_user.full_name or "")
    code = message.text.strip().lower()
    if code == VALID_PROMOCODE:
        # Eski promokod: har bir foydalanuvchi bir marta
        with conn:
            cur = conn.execute(
                "UPDATE users SET balance=balance+?, promocode_used=1 WHERE user_id=? AND promocode_used=0",
                (PROMOCODE_REWARD, uid),
            )
        if cur.rowcount != 1:
            await message.answer("⚠️ Siz bu promokoddan avval foydalanib bo‘lgansiz.")
            await state.clear()
            return
        reward = PROMOCODE_REWARD
    else:
        row = conn.execute("SELECT reward FROM promocodes WHERE code=? AND active=1", (code,)).fetchone()
        if not row:
            await message.answer("❌ Promokod noto‘g‘ri yoki muddati tugagan.")
            return
        with conn:
            ins = conn.execute(
                "INSERT OR IGNORE INTO promo_uses(code,user_id,used_at) VALUES(?,?,?)",
                (code, uid, datetime.now().isoformat(timespec="seconds")),
            )
            if ins.rowcount == 1:
                conn.execute("UPDATE users SET balance=balance+? WHERE user_id=?", (row["reward"], uid))
        if ins.rowcount != 1:
            await message.answer("⚠️ Siz bu promokoddan avval foydalanib bo‘lgansiz.")
            await state.clear()
            return
        reward = row["reward"]
    await message.answer("🎉")
    await message.answer(
        f"🎉 Promokod qabul qilindi! +{fmt(reward)} so‘m. Balans: {fmt(get_balance(uid))} so‘m",
        reply_markup=main_menu(uid),
    )
    await state.clear()


# ===================== CONTACT ADMIN =====================
@dp.message(BotStates.contact)
async def contact_process(message: types.Message, state: FSMContext):
    user = message.from_user
    body = (message.text or message.caption or "").strip()
    if message.text and len(body) > 3000:
        await message.answer("⚠️ Xabar juda uzun (3000 belgigacha). Qisqartirib yuboring.")
        return
    with conn:
        cur = conn.execute(
            "INSERT INTO appeals(user_id,text,created_at) VALUES(?,?,?)",
            (user.id, body, datetime.now().isoformat(timespec="seconds")),
        )
        appeal_id = cur.lastrowid
    uname = f"@{html.escape(user.username)}" if user.username else "ko‘rsatilmagan"
    line = "━━━━━━━━━━━━━━━\n"
    header = (
        f"📨 <b>MUROJAAT № {appeal_id}</b>\n"
        + line +
        f"👤 <b>F.I.Sh.:</b> {html.escape(user.full_name or '—')}\n"
        f"🔗 <b>Username:</b> {uname}\n"
        f"🆔 <b>ID:</b> <code>{user.id}</code>\n"
        f"📅 <b>Sana:</b> {now_uz()}\n"
        + line
    )
    status = "📌 <b>Holat:</b> ⏳ Ko‘rib chiqilmoqda"
    if message.text:
        text = header + f"📝 <b>Murojaat matni:</b>\n{html.escape(body)}\n" + line + status
        target = await notify_channel(CONTACT_CHANNEL, text)
    else:
        caption_part = f"📝 <b>Izoh:</b> {html.escape(body)}\n" if body else ""
        text = header + caption_part + "📎 <b>Biriktirma:</b> quyida\n" + line + status
        target = await notify_channel(CONTACT_CHANNEL, text)
        if target is not None:
            try:
                await message.copy_to(target)
            except Exception:
                logging.exception("Biriktirma yuborilmadi")
    if target is None:
        with conn:
            conn.execute("DELETE FROM appeals WHERE id=?", (appeal_id,))
        await message.answer("⚠️ Murojaatni yuborib bo‘lmadi. Keyinroq urinib ko‘ring.")
        return
    await state.clear()
    await message.answer(
        f"✅ <b>Murojaatingiz qabul qilindi!</b>\n📨 Raqami: <b>№ {appeal_id}</b>\n\n"
        "Admin ko‘rib chiqib, siz bilan bog‘lanadi.",
        reply_markup=main_menu(user.id),
    )


# ===================== KUNLIK BONUS (BARABAN MINI ILOVA) =====================
# (so'm, og'irlik) — chizilish tartibida. Yig'indi 100: 100 dan kichik (25,35,50,75) = 70%, 100 va 150 = 20%, 175 va 200 = 10%
WHEEL_PRIZES = [(25, 30), (100, 13), (35, 20), (175, 6), (50, 12), (150, 7), (75, 8), (200, 4)]
BONUS_COOLDOWN_H = int(os.getenv("BONUS_COOLDOWN_H", "24"))          # necha soatda yangilanadi
WEB_PORT = int(os.getenv("PORT", "8080"))
_pub = os.getenv("WEBAPP_URL") or (f"https://{os.getenv('RAILWAY_PUBLIC_DOMAIN')}" if os.getenv("RAILWAY_PUBLIC_DOMAIN") else "")
WEBAPP_URL = _pub.rstrip("/") if _pub.startswith("https://") else ""   # Telegram faqat https qabul qiladi
_RNG = random.SystemRandom()

conn.execute("""CREATE TABLE IF NOT EXISTS game_plays (
    user_id INTEGER NOT NULL,
    game TEXT NOT NULL,
    window_start TEXT NOT NULL,
    count INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (user_id, game)
)""")
conn.execute("""CREATE TABLE IF NOT EXISTS daily_bonus (
    user_id INTEGER PRIMARY KEY,
    last_spin INTEGER NOT NULL DEFAULT 0,
    spins INTEGER NOT NULL DEFAULT 0,
    total_won INTEGER NOT NULL DEFAULT 0
)""")
conn.commit()


def wheel_draw() -> int:
    """Yutuq indeksini og'irliklar bo'yicha tanlaydi."""
    return _RNG.choices(range(len(WHEEL_PRIZES)), weights=[w for _, w in WHEEL_PRIZES], k=1)[0]


def bonus_wait(user_id: int) -> int:
    """Keyingi aylantirishgacha qolgan soniyalar (0 = hozir mumkin)."""
    row = conn.execute("SELECT last_spin FROM daily_bonus WHERE user_id=?", (user_id,)).fetchone()
    left = (int(row["last_spin"]) + BONUS_COOLDOWN_H * 3600 - int(time.time())) if row else 0
    return max(0, left)


def bonus_claim(user_id: int):
    """Atomik: (ok, yutuq, indeks, kutish_soniya, balans). Bir marta ikki marta yutib bo'lmaydi."""
    now = int(time.time())
    cd = BONUS_COOLDOWN_H * 3600
    with conn:
        conn.execute("INSERT OR IGNORE INTO daily_bonus(user_id,last_spin,spins,total_won) VALUES(?,0,0,0)", (user_id,))
        last = int(conn.execute("SELECT last_spin FROM daily_bonus WHERE user_id=?", (user_id,)).fetchone()["last_spin"])
        if now - last < cd:
            return False, None, None, cd - (now - last), get_balance(user_id)
        idx = wheel_draw()
        prize = WHEEL_PRIZES[idx][0]
        cur = conn.execute("UPDATE daily_bonus SET last_spin=?, spins=spins+1, total_won=total_won+? WHERE user_id=? AND last_spin=?",
                           (now, prize, user_id, last))
        if cur.rowcount != 1:
            return False, None, None, cd, get_balance(user_id)
        conn.execute("UPDATE users SET balance=balance+? WHERE user_id=?", (prize, user_id))
    return True, prize, idx, cd, get_balance(user_id)


def verify_init_data(init_data: str, max_age: int = 6 * 3600):
    """Telegram Mini App initData imzosini tekshiradi. To'g'ri bo'lsa foydalanuvchi (dict), aks holda None."""
    try:
        pairs = dict(parse_qsl(init_data, keep_blank_values=True, strict_parsing=True))
    except ValueError:
        return None
    got = pairs.pop("hash", None)
    if not got or not BOT_TOKEN:
        return None
    check = "\n".join(f"{k}={v}" for k, v in sorted(pairs.items()))
    secret = hmac.new(b"WebAppData", BOT_TOKEN.encode(), hashlib.sha256).digest()
    calc = hmac.new(secret, check.encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(calc, got):
        return None
    try:
        if time.time() - int(pairs.get("auth_date", "0")) > max_age:
            return None
        user = json.loads(pairs.get("user", ""))
        return user if isinstance(user, dict) and isinstance(user.get("id"), int) else None
    except (ValueError, TypeError):
        return None


def _fmt_wait(sec: int) -> str:
    h, rem = divmod(int(sec), 3600)
    return f"{h} soat {rem // 60} daqiqa" if h else f"{max(1, rem // 60)} daqiqa"


# ---------- chatda aylantirish (mini ilova manzili sozlanmagan bo'lsa) ----------
@dp.callback_query(F.data == "bonus:spin")
async def bonus_spin_cb(callback: types.CallbackQuery):
    uid = callback.from_user.id
    ensure_user(uid, callback.from_user.username or "", callback.from_user.full_name or "")
    wait = bonus_wait(uid)
    if wait:
        await callback.answer(f"⏳ Keyingi bonus: {_fmt_wait(wait)} dan keyin", show_alert=True)
        return
    ok, prize, _idx, _cd, bal = bonus_claim(uid)
    if not ok:
        await callback.answer("⏳ Bonus allaqachon olingan", show_alert=True)
        return
    await callback.answer()
    msg = await callback.message.answer("🎡 Baraban aylanmoqda...")
    await asyncio.sleep(1.8)
    try:
        await msg.edit_text(f"🎉 <b>Tabriklaymiz!</b>\n💰 Yutuq: <b>+{fmt(prize)} so‘m</b>\n💳 Balansingiz: {fmt(bal)} so‘m\n\n"
                            f"⏳ Keyingi bonus {BONUS_COOLDOWN_H} soatdan keyin.")
    except TelegramBadRequest:
        pass


# ---------- veb-server (Telegram Mini App) ----------
WHEEL_HTML = r"""<!doctype html>
<html lang="uz"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,maximum-scale=1,user-scalable=no,viewport-fit=cover">
<title>Kunlik bonus</title>
<script src="https://telegram.org/js/telegram-web-app.js"></script>
<style>
*{box-sizing:border-box;-webkit-tap-highlight-color:transparent}
html,body{margin:0;min-height:100%;color:#fff;font-family:-apple-system,"Segoe UI",Roboto,Helvetica,Arial,sans-serif;background:radial-gradient(120% 80% at 50% 0%,#3a2a8f 0%,#1a1446 55%,#0e0a2e 100%) fixed;overflow-x:hidden}
.wrap{max-width:480px;margin:0 auto;padding:18px 16px 30px;text-align:center}
.date{opacity:.7;font-size:14px;text-align:left}
h1{margin:2px 0 14px;font-size:32px;text-align:left;font-weight:800}
.bal{display:flex;align-items:center;gap:12px;padding:14px 18px;border-radius:18px;background:rgba(255,255,255,.08);border:1px solid rgba(255,255,255,.16);text-align:left}
.coin{width:46px;height:46px;border-radius:50%;background:radial-gradient(circle at 30% 30%,#ffe9a0,#e0a21b);display:grid;place-items:center;font-size:22px;box-shadow:0 2px 8px rgba(0,0,0,.4)}
.bal small{display:block;opacity:.7;font-size:13px}
.bal b{font-size:26px}
.stage{position:relative;width:min(88vw,380px);margin:30px auto 8px;aspect-ratio:1}
.pointer{position:absolute;left:50%;top:-16px;transform:translateX(-50%);width:36px;height:46px;z-index:3;filter:drop-shadow(0 3px 4px rgba(0,0,0,.55))}
.rim{position:absolute;inset:0;border-radius:50%;background:conic-gradient(#f6c453,#b9791a,#f6c453,#b9791a,#f6c453);padding:3.4%;box-shadow:0 10px 30px rgba(0,0,0,.55)}
#wheel{width:100%;height:100%;border-radius:50%;display:block;transition:transform 5.2s cubic-bezier(.12,.72,.08,1)}
.hub{position:absolute;left:50%;top:50%;transform:translate(-50%,-50%);width:27%;aspect-ratio:1;border-radius:50%;z-index:2;border:5px solid #f6c453;background:radial-gradient(circle at 35% 30%,#ff6b7d,#c4162e);color:#fff;font-weight:900;font-size:clamp(11px,3.3vw,15px);letter-spacing:.5px;cursor:pointer;box-shadow:0 4px 14px rgba(0,0,0,.55);font-family:inherit}
.hub:disabled{filter:grayscale(.7) brightness(.8);cursor:default}
.info{min-height:56px;margin-top:16px;font-size:15px;opacity:.92}
.timer{font-variant-numeric:tabular-nums;font-weight:800;font-size:24px;margin-top:4px}
.modal{position:fixed;inset:0;background:rgba(5,3,20,.74);display:none;align-items:center;justify-content:center;z-index:10;padding:24px}
.modal.on{display:flex}
.card{background:linear-gradient(160deg,#352585,#1d1450);border:1px solid rgba(255,255,255,.2);border-radius:24px;padding:26px 22px;max-width:320px;width:100%;box-shadow:0 20px 50px rgba(0,0,0,.6)}
.card .big{font-size:46px;font-weight:900;color:#ffd75e;margin:8px 0}
.btn{margin-top:16px;width:100%;padding:13px;border:0;border-radius:14px;font-size:16px;font-weight:800;background:#f6c453;color:#2b1a00;cursor:pointer;font-family:inherit}
</style></head><body>
<div class="wrap">
  <div class="date" id="date"></div>
  <h1>Kunlik bonus</h1>
  <div class="bal"><div class="coin">★</div><div><small>Balansingiz</small><b id="bal">...</b></div></div>
  <div class="stage">
    <svg class="pointer" viewBox="0 0 36 46"><path d="M18 46C18 46 2 28 2 17a16 16 0 0 1 32 0C34 28 18 46 18 46z" fill="#e5213f" stroke="#ffd75e" stroke-width="3"/><circle cx="18" cy="17" r="6" fill="#ffd75e"/></svg>
    <div class="rim"><canvas id="wheel"></canvas></div>
    <button class="hub" id="hub" disabled>BOSING</button>
  </div>
  <div class="info" id="info">Yuklanmoqda...</div>
  <div class="timer" id="timer"></div>
</div>
<div class="modal" id="modal"><div class="card"><div>🎉 Tabriklaymiz!</div><div class="big" id="win">+0</div><div>so‘m balansingizga qo‘shildi</div><button class="btn" id="ok">Zo‘r!</button></div></div>
<script>
const tg = window.Telegram && window.Telegram.WebApp;
if (tg) { tg.ready(); tg.expand(); try { tg.setHeaderColor('#1a1446'); tg.setBackgroundColor('#1a1446'); } catch (e) {} }
const initData = tg ? tg.initData : '';
const COLORS = ['#f4b92f', '#3b82d6', '#e8456b', '#2fbf71', '#ff7a45', '#8e54e9', '#16a6b8', '#d6489a'];
const $ = id => document.getElementById(id);
const fmt = n => String(n).replace(/\B(?=(\d{3})+(?!\d))/g, ' ');
const MONTHS = ['yanvar','fevral','mart','aprel','may','iyun','iyul','avgust','sentabr','oktabr','noyabr','dekabr'];
const DAYS = ['Yakshanba','Dushanba','Seshanba','Chorshanba','Payshanba','Juma','Shanba'];
let PRIZES = [], rot = 0, busy = false, nextAt = 0, tick = null;
const d0 = new Date(); $('date').textContent = DAYS[d0.getDay()] + ', ' + d0.getDate() + ' ' + MONTHS[d0.getMonth()];

function drawWheel() {
  const c = $('wheel'), S = (c.width = c.height = 760), x = c.getContext('2d'), r = S / 2, n = PRIZES.length, seg = Math.PI * 2 / n;
  x.clearRect(0, 0, S, S);
  for (let i = 0; i < n; i++) {
    const a0 = i * seg - Math.PI / 2;
    x.beginPath(); x.moveTo(r, r); x.arc(r, r, r - 2, a0, a0 + seg); x.closePath();
    x.fillStyle = COLORS[i % COLORS.length]; x.fill();
    x.strokeStyle = 'rgba(255,255,255,.55)'; x.lineWidth = 4; x.stroke();
    x.save(); x.translate(r, r); x.rotate(a0 + seg / 2); x.textAlign = 'right'; x.fillStyle = '#fff';
    x.shadowColor = 'rgba(0,0,0,.45)'; x.shadowBlur = 6;
    x.font = '900 78px -apple-system,Segoe UI,Roboto,Arial,sans-serif'; x.fillText(PRIZES[i], r * 0.86, 22);
    x.font = '800 24px -apple-system,Segoe UI,Roboto,Arial,sans-serif'; x.fillText("SO'M", r * 0.86, 56);
    x.restore();
  }
  for (let i = 0; i < 24; i++) {
    const a = i * Math.PI * 2 / 24; x.beginPath(); x.arc(r + Math.cos(a) * (r - 16), r + Math.sin(a) * (r - 16), 6, 0, 7);
    x.fillStyle = '#fff3c4'; x.shadowColor = '#ffd75e'; x.shadowBlur = 10; x.fill();
  }
}
async function api(path) {
  const res = await fetch(path, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ initData }) });
  return res.json();
}
function setBal(v) { $('bal').textContent = fmt(v) + " so'm"; }
function pad(n) { return String(n).padStart(2, '0'); }
function applyCooldown(wait) {
  clearInterval(tick);
  if (wait > 0) {
    nextAt = Date.now() + wait * 1000; $('hub').disabled = true; $('info').textContent = 'Keyingi bonus:';
    const run = () => {
      const left = Math.max(0, Math.round((nextAt - Date.now()) / 1000));
      $('timer').textContent = pad(Math.floor(left / 3600)) + ':' + pad(Math.floor(left % 3600 / 60)) + ':' + pad(left % 60);
      if (left <= 0) { clearInterval(tick); load(); }
    };
    run(); tick = setInterval(run, 1000);
  } else { $('timer').textContent = ''; $('hub').disabled = false; $('info').textContent = 'Baraban tayyor! BOSING tugmasini bosing 🎁'; }
}
async function load() {
  try {
    const d = await api('/api/wheel/state');
    if (!d.ok) { $('info').textContent = d.error || 'Xatolik. Botdan qayta oching.'; return; }
    PRIZES = d.prizes; drawWheel(); setBal(d.balance); applyCooldown(d.wait);
  } catch (e) { $('info').textContent = "Ulanishda xatolik. Qayta oching."; }
}
async function spin() {
  if (busy) return; busy = true; $('hub').disabled = true;
  let d;
  try { d = await api('/api/wheel/spin'); } catch (e) { busy = false; $('hub').disabled = false; $('info').textContent = 'Ulanishda xatolik'; return; }
  if (!d.ok) { busy = false; if (d.wait) applyCooldown(d.wait); else { $('info').textContent = d.error || 'Xatolik'; $('hub').disabled = false; } return; }
  const segDeg = 360 / PRIZES.length, cur = ((rot % 360) + 360) % 360;
  const target = (360 - (d.index + 0.5) * segDeg + (Math.random() - 0.5) * segDeg * 0.6 + 720) % 360;
  rot += 360 * 6 + ((target - cur) + 360) % 360;
  $('wheel').style.transform = 'rotate(' + rot + 'deg)';
  if (tg && tg.HapticFeedback) try { tg.HapticFeedback.impactOccurred('medium'); } catch (e) {}
  setTimeout(() => {
    $('win').textContent = '+' + fmt(d.prize); $('modal').classList.add('on'); setBal(d.balance); applyCooldown(d.next_in); busy = false;
    if (tg && tg.HapticFeedback) try { tg.HapticFeedback.notificationOccurred('success'); } catch (e) {}
  }, 5400);
}
$('hub').addEventListener('click', spin);
$('ok').addEventListener('click', () => $('modal').classList.remove('on'));
load();
</script></body></html>"""


def _json(data: dict, status: int = 200) -> "web.Response":
    return web.json_response(data, status=status, headers={"Cache-Control": "no-store"})


async def _wheel_user(request):
    try:
        data = await request.json()
    except Exception:
        data = {}
    u = verify_init_data(str(data.get("initData", "")) if isinstance(data, dict) else "")
    if u:
        ensure_user(int(u["id"]), u.get("username") or "", " ".join(x for x in (u.get("first_name"), u.get("last_name")) if x))
    return u


async def web_health(request):
    return web.Response(text="OK")


async def web_wheel_page(request):
    return web.Response(text=WHEEL_HTML, content_type="text/html", headers={"Cache-Control": "no-store"})


async def api_wheel_state(request):
    u = await _wheel_user(request)
    if not u:
        return _json({"ok": False, "error": "Bu sahifani Telegram bot ichidan oching."}, 401)
    uid = int(u["id"])
    return _json({"ok": True, "prizes": [p for p, _ in WHEEL_PRIZES], "balance": get_balance(uid), "wait": bonus_wait(uid)})


async def api_wheel_spin(request):
    u = await _wheel_user(request)
    if not u:
        return _json({"ok": False, "error": "Bu sahifani Telegram bot ichidan oching."}, 401)
    ok, prize, idx, secs, bal = bonus_claim(int(u["id"]))
    if not ok:
        return _json({"ok": False, "wait": secs, "balance": bal})
    return _json({"ok": True, "index": idx, "prize": prize, "balance": bal, "next_in": secs})


async def start_web_server():
    app = web.Application()
    app.router.add_get("/", web_health)
    app.router.add_get("/wheel", web_wheel_page)
    app.router.add_post("/api/wheel/state", api_wheel_state)
    app.router.add_post("/api/wheel/spin", api_wheel_spin)
    runner = web.AppRunner(app)
    await runner.setup()
    await web.TCPSite(runner, "0.0.0.0", WEB_PORT).start()
    logging.info("🌐 Veb-server ishga tushdi (port %s). Mini ilova manzili: %s", WEB_PORT, WEBAPP_URL or "SOZLANMAGAN (baraban chatda aylanadi)")
    return runner


# ---------- admin ----------
@dp.message(Command("resetbonus"), F.from_user.id == ADMIN_ID)
async def admin_reset_bonus(message: types.Message, command: CommandObject):
    """/resetbonus <user_id>  -> o'sha foydalanuvchi bonusini qayta aylantira oladi (sinash uchun). /resetbonus all -> hammasi."""
    arg = (command.args or "").strip()
    with conn:
        if arg == "all":
            conn.execute("UPDATE daily_bonus SET last_spin=0")
            await message.answer("✅ Hammaning kunlik bonusi yangilandi.")
        elif arg.isdigit():
            conn.execute("UPDATE daily_bonus SET last_spin=0 WHERE user_id=?", (int(arg),))
            await message.answer(f"✅ {arg} uchun kunlik bonus yangilandi.")
        else:
            await message.answer("Foydalanish: <code>/resetbonus 123456789</code> yoki <code>/resetbonus all</code>")


@dp.message(Command("bonusstat"), F.from_user.id == ADMIN_ID)
async def admin_bonus_stat(message: types.Message):
    row = conn.execute("SELECT COUNT(*) c, COALESCE(SUM(spins),0) s, COALESCE(SUM(total_won),0) w FROM daily_bonus").fetchone()
    today = conn.execute("SELECT COUNT(*) FROM daily_bonus WHERE last_spin >= ?", (int(time.time()) - 86400,)).fetchone()[0]
    ev = sum(p * w for p, w in WHEEL_PRIZES) / sum(w for _, w in WHEEL_PRIZES)
    await message.answer(
        "🎡 <b>Kunlik bonus statistikasi</b>\n"
        f"👥 Ishtirokchilar: {row['c']}\n🔁 Jami aylantirish: {row['s']}\n💸 Jami berilgan: {fmt(row['w'])} so‘m\n"
        f"📅 Oxirgi 24 soatda: {today} kishi\n📐 O‘rtacha yutuq (nazariy): {ev:.1f} so‘m\n"
        f"🌐 Mini ilova: {WEBAPP_URL or 'sozlanmagan (chatda aylanadi)'}"
    )


# ===================== ADMIN =====================
def admin_keyboard():
    return InlineKeyboardMarkup(inline_keyboard=[
        [IB(text="➕ Foydalanuvchi balansini to‘ldirish", callback_data="admin_add_balance")],
        [IB(text="📢 Xabar yuborish (hammaga)", callback_data="admin_broadcast")],
        [IB(text="🎁 Promokod qo‘shish", callback_data="admin_promo_add")],
        [IB(text="📋 Promokodlar", callback_data="admin_promo_list")],
        [IB(text="📲 Ilova qo‘shish", callback_data="cat_add:app"), IB(text="📥 O‘yin qo‘shish", callback_data="cat_add:game")],
        [IB(text="🗂 Katalogni boshqarish (o‘chirish)", callback_data="cat_manage")],
        [IB(text="📢 Majburiy obuna", callback_data="admin_subs")],
        [IB(text="📊 Statistika", callback_data="admin_stats")],
    ])


@dp.callback_query(F.data == "admin_stats")
async def admin_stats(callback: types.CallbackQuery):
    if callback.from_user.id != ADMIN_ID:
        await callback.answer("Ruxsat yo‘q", show_alert=True)
        return
    users = conn.execute("SELECT COUNT(*) AS n FROM users").fetchone()["n"]
    pending_orders = conn.execute("SELECT COUNT(*) AS n FROM orders WHERE status='pending'").fetchone()["n"]
    pending_topups = conn.execute("SELECT COUNT(*) AS n FROM topups WHERE status='pending'").fetchone()["n"]
    total_balance = conn.execute("SELECT COALESCE(SUM(balance),0) AS n FROM users").fetchone()["n"]
    await callback.message.answer(
        f"📊 Foydalanuvchilar: {users}\n💰 Jami balans: {fmt(total_balance)} so‘m\n"
        f"📦 Kutilayotgan buyurtmalar: {pending_orders}\n🧾 Kutilayotgan to‘lovlar: {pending_topups}"
    )
    await callback.answer()


@dp.callback_query(F.data == "admin_add_balance")
async def admin_add_balance_start(callback: types.CallbackQuery, state: FSMContext):
    if callback.from_user.id != ADMIN_ID:
        await callback.answer("Ruxsat yo‘q", show_alert=True)
        return
    await state.set_state(BotStates.admin_add_user)
    await callback.message.answer("Balans qo‘shiladigan foydalanuvchi Telegram ID raqamini yuboring:")
    await callback.answer()


@dp.message(BotStates.admin_add_user)
async def admin_add_balance_user(message: types.Message, state: FSMContext):
    if message.from_user.id != ADMIN_ID:
        return
    if not message.text or not message.text.strip().isdigit():
        await message.answer("ID raqamini yuboring.")
        return
    uid = int(message.text.strip())
    if not user_exists(uid):
        await message.answer("Foydalanuvchi bazada topilmadi.")
        return
    await state.update_data(admin_target=uid)
    await state.set_state(BotStates.admin_add_amount)
    await message.answer("Qo‘shiladigan summani yuboring:")


@dp.message(BotStates.admin_add_amount)
async def admin_add_balance_amount(message: types.Message, state: FSMContext):
    if message.from_user.id != ADMIN_ID:
        return
    if not message.text or not message.text.strip().isdigit() or int(message.text.strip()) <= 0:
        await message.answer("Musbat butun summa yuboring.")
        return
    data = await state.get_data()
    uid, amount = data["admin_target"], int(message.text.strip())
    add_balance(uid, amount)
    await message.answer(f"✅ {uid} foydalanuvchiga {fmt(amount)} so‘m qo‘shildi.", reply_markup=main_menu(ADMIN_ID))
    try:
        await bot.send_message(uid, f"💰 Admin balansingizga {fmt(amount)} so‘m qo‘shdi. Joriy balans: {fmt(get_balance(uid))} so‘m")
    except Exception:
        pass
    await state.clear()


@dp.callback_query(F.data == "admin_broadcast")
async def admin_broadcast_start(callback: types.CallbackQuery, state: FSMContext):
    if callback.from_user.id != ADMIN_ID:
        await callback.answer("Ruxsat yo‘q", show_alert=True)
        return
    await state.set_state(BotStates.admin_broadcast)
    await callback.message.answer("📢 Hammaga yuboriladigan xabarni yuboring (matn, rasm yoki boshqa):")
    await callback.answer()


@dp.message(BotStates.admin_broadcast)
async def admin_broadcast_send(message: types.Message, state: FSMContext):
    if message.from_user.id != ADMIN_ID:
        return
    await state.clear()
    ids = [r["user_id"] for r in conn.execute("SELECT user_id FROM users").fetchall()]
    ok = fail = 0
    for uid in ids:
        try:
            await message.copy_to(uid)
            ok += 1
        except Exception:
            fail += 1
        await asyncio.sleep(0.05)
    await message.answer(f"📢 Yuborildi: {ok}\n⚠️ Yetib bormadi: {fail}", reply_markup=main_menu(ADMIN_ID))


# ===================== ADMIN: PROMOKOD =====================
PROMO_CODE_RE = re.compile(r"^[a-z0-9_\-]{3,32}$")


@dp.callback_query(F.data == "admin_promo_add")
async def admin_promo_add_start(callback: types.CallbackQuery, state: FSMContext):
    if callback.from_user.id != ADMIN_ID:
        await callback.answer("Ruxsat yo‘q", show_alert=True)
        return
    await state.clear()
    await state.set_state(BotStates.admin_promo_code)
    await callback.message.answer(
        "🎁 <b>Yangi promokod</b>\n\n"
        "Promokod matnini yozing (3–32 belgi: lotin harf, raqam, _ yoki -).\n"
        "Masalan: <code>yangi2026</code>"
    )
    await callback.answer()


@dp.message(BotStates.admin_promo_code)
async def admin_promo_code_input(message: types.Message, state: FSMContext):
    if message.from_user.id != ADMIN_ID:
        return
    code = (message.text or "").strip().lower()
    if not PROMO_CODE_RE.match(code):
        await message.answer("⚠️ Promokod 3–32 belgi bo‘lib, faqat lotin harf, raqam, _ yoki - bo‘lishi kerak.")
        return
    exists = conn.execute("SELECT 1 FROM promocodes WHERE code=?", (code,)).fetchone()
    if code == VALID_PROMOCODE or exists:
        await message.answer("⚠️ Bu promokod allaqachon mavjud. Boshqasini yozing.")
        return
    await state.update_data(new_promo=code)
    await state.set_state(BotStates.admin_promo_reward)
    await message.answer(
        f"✅ Promokod: <code>{html.escape(code)}</code>\n\n"
        "💰 Har bir foydalanuvchiga necha so‘m berilsin? Faqat raqam yozing (masalan 5000):"
    )


@dp.message(BotStates.admin_promo_reward)
async def admin_promo_reward_input(message: types.Message, state: FSMContext):
    if message.from_user.id != ADMIN_ID:
        return
    t = (message.text or "").strip().replace(" ", "")
    if not t.isdigit() or not 1 <= int(t) <= 10_000_000:
        await message.answer("⚠️ 1 dan 10 000 000 gacha butun son yozing.")
        return
    reward = int(t)
    data = await state.get_data()
    code = data.get("new_promo")
    if not code:
        await state.clear()
        await message.answer("Ma’lumot topilmadi. Qaytadan boshlang.")
        return
    try:
        with conn:
            conn.execute(
                "INSERT INTO promocodes(code,reward,active,created_at) VALUES(?,?,1,?)",
                (code, reward, datetime.now().isoformat(timespec="seconds")),
            )
    except sqlite3.IntegrityError:
        await state.clear()
        await message.answer("⚠️ Bu promokod allaqachon mavjud.")
        return
    await state.clear()
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [IB(text="📢 Hammaga e’lon qilish", callback_data=f"promo_ann:{code}")],
    ])
    await message.answer(
        "🎉 <b>Promokod yaratildi!</b>\n\n"
        f"Kod: <code>{html.escape(code)}</code>\n"
        f"Sovg‘a: <b>{fmt(reward)} so‘m</b>\n\n"
        "Hamma foydalanuvchi uni <b>bir martadan</b> ishlata oladi. Eski promokod ham o‘z holicha ishlaydi.",
        reply_markup=kb,
    )


@dp.callback_query(F.data.startswith("promo_ann:"))
async def admin_promo_announce(callback: types.CallbackQuery):
    if callback.from_user.id != ADMIN_ID:
        await callback.answer("Ruxsat yo‘q", show_alert=True)
        return
    code = callback.data.split(":", 1)[1]
    row = conn.execute("SELECT reward FROM promocodes WHERE code=? AND active=1", (code,)).fetchone()
    if not row:
        await callback.answer("Promokod topilmadi yoki o‘chirilgan", show_alert=True)
        return
    await callback.answer("Yuborilmoqda...")
    text = (
        "🎁✨ <b>YANGI PROMOKOD!</b> ✨🎁\n"
        "━━━━━━━━━━━━━━━\n"
        f"🔑 Kod: <code>{html.escape(code)}</code>\n"
        f"💎 Sovg‘a: <b>+{fmt(row['reward'])} so‘m</b> 💰\n"
        "🎯 Har kim 1 martadan foydalanadi\n"
        "━━━━━━━━━━━━━━━\n"
        "👇 Pastdagi tugmani bosing va kodni yuboring 🚀"
    )
    kb = InlineKeyboardMarkup(inline_keyboard=[[IB(text="🎁 Promokodni kiritish", callback_data="promo_enter")]])
    ids = [r["user_id"] for r in conn.execute("SELECT user_id FROM users").fetchall()]
    ok = fail = 0
    for uid in ids:
        try:
            if PROMO_STICKER:
                await bot.send_sticker(uid, PROMO_STICKER)
            else:
                await bot.send_message(uid, "🎁")  # yolg'iz emoji — Telegramda katta va harakatlanuvchi ko'rinadi
            await bot.send_message(uid, text, reply_markup=kb)
            ok += 1
        except Exception:
            fail += 1
        await asyncio.sleep(0.07)
    await callback.message.answer(f"📢 E’lon yuborildi: {ok}\n⚠️ Yetib bormadi: {fail}")


@dp.callback_query(F.data == "promo_enter")
async def promo_enter(callback: types.CallbackQuery, state: FSMContext):
    await state.clear()
    await state.set_state(BotStates.promo)
    await callback.message.answer("🎁 <b>Promokodni yuboring</b> 👇\n✍️ Kodni shu yerga yozing")
    await callback.answer()


@dp.callback_query(F.data == "admin_promo_list")
async def admin_promo_list(callback: types.CallbackQuery):
    if callback.from_user.id != ADMIN_ID:
        await callback.answer("Ruxsat yo‘q", show_alert=True)
        return
    rows = conn.execute(
        "SELECT p.code, p.reward, p.active, "
        "(SELECT COUNT(*) FROM promo_uses u WHERE u.code=p.code) AS n "
        "FROM promocodes p ORDER BY p.created_at DESC LIMIT 20"
    ).fetchall()
    old_used = conn.execute("SELECT COUNT(*) AS n FROM users WHERE promocode_used=1").fetchone()["n"]
    lines = [
        "📋 <b>Promokodlar</b>\n",
        f"🔸 <code>{html.escape(VALID_PROMOCODE)}</code> (eski) — {fmt(PROMOCODE_REWARD)} so‘m • ishlatilgan: {old_used}",
    ]
    buttons = []
    for r in rows:
        state_txt = "✅" if r["active"] else "🚫"
        lines.append(f"{state_txt} <code>{html.escape(r['code'])}</code> — {fmt(r['reward'])} so‘m • ishlatilgan: {r['n']}")
        if r["active"]:
            buttons.append([IB(text=f"🗑 {r['code']} ni o‘chirish", callback_data=f"promo_del:{r['code']}")])
    await callback.message.answer("\n".join(lines), reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons) if buttons else None)
    await callback.answer()


@dp.callback_query(F.data.startswith("promo_del:"))
async def admin_promo_delete(callback: types.CallbackQuery):
    if callback.from_user.id != ADMIN_ID:
        await callback.answer("Ruxsat yo‘q", show_alert=True)
        return
    code = callback.data.split(":", 1)[1]
    with conn:
        conn.execute("UPDATE promocodes SET active=0 WHERE code=?", (code,))
    await callback.message.answer(f"🗑 <code>{html.escape(code)}</code> o‘chirildi (endi ishlamaydi).")
    await callback.answer("O‘chirildi")


# ===================== ADMIN: KATALOG (qo'shish / o'chirish) =====================
def catalog_save(kind, name, desc, file_id=None, url=None, file_name=None, file_size=None) -> int:
    with conn:
        cur = conn.execute(
            "INSERT INTO catalog(kind,name,description,file_id,url,file_name,file_size,created_at) VALUES(?,?,?,?,?,?,?,?)",
            (kind, name, desc, file_id, url, file_name, file_size, datetime.now().isoformat(timespec="seconds")),
        )
        return cur.lastrowid


@dp.callback_query(F.data.startswith("cat_add:"))
async def cat_add_start(callback: types.CallbackQuery, state: FSMContext):
    if callback.from_user.id != ADMIN_ID:
        await callback.answer("Ruxsat yo‘q", show_alert=True)
        return
    kind = callback.data.split(":", 1)[1]
    if kind not in CAT_META:
        await callback.answer()
        return
    meta = CAT_META[kind]
    await state.clear()
    await state.set_state(BotStates.cat_name)
    await state.update_data(cat_kind=kind)
    await callback.message.answer(f"{meta['icon']} <b>Yangi {meta['one'].lower()} qo‘shish</b>\n\n1️⃣ Nomini yozing:")
    await callback.answer()


@dp.message(BotStates.cat_name)
async def cat_name_input(message: types.Message, state: FSMContext):
    if message.from_user.id != ADMIN_ID:
        return
    name = (message.text or "").strip()
    if not 2 <= len(name) <= 60:
        await message.answer("⚠️ Nom 2 dan 60 belgigacha bo‘lsin. Matn yozing.")
        return
    await state.update_data(cat_nom=name)
    await state.set_state(BotStates.cat_desc)
    await message.answer("2️⃣ Qisqa tavsif yozing (yoki tavsiz qoldirish uchun «-» yuboring):")


@dp.message(BotStates.cat_desc)
async def cat_desc_input(message: types.Message, state: FSMContext):
    if message.from_user.id != ADMIN_ID:
        return
    desc = (message.text or "").strip()
    if desc == "-":
        desc = ""
    await state.update_data(cat_tavsif=desc[:500])
    await state.set_state(BotStates.cat_file)
    await message.answer(
        "3️⃣ Endi <b>faylni yuboring</b> (APK, ZIP va h.k., «Fayl» sifatida, siqmasdan)\n"
        "yoki do‘kon <b>havolasini</b> yozing (Play Market / App Store)."
    )


async def _cat_finish(message: types.Message, state: FSMContext, **file_kw):
    data = await state.get_data()
    kind, name, desc = data.get("cat_kind"), data.get("cat_nom"), data.get("cat_tavsif", "")
    if kind not in CAT_META or not name:
        await state.clear()
        await message.answer("Ma’lumot eskirgan. Qaytadan boshlang.")
        return
    item_id = catalog_save(kind, name, desc, **file_kw)
    await state.clear()
    meta = CAT_META[kind]
    kb = InlineKeyboardMarkup(inline_keyboard=[[IB(text=f"➕ Yana {meta['one'].lower()} qo‘shish", callback_data=f"cat_add:{kind}")]])
    await message.answer(
        f"✅ <b>Qo‘shildi!</b>\n\n{meta['icon']} {html.escape(name)}\n"
        f"🆔 № {item_id}\n\n«{meta['title']}» bo‘limida hamma ko‘radi.",
        reply_markup=kb,
    )


@dp.message(BotStates.cat_file, F.document)
async def cat_file_input(message: types.Message, state: FSMContext):
    if message.from_user.id != ADMIN_ID:
        return
    d = message.document
    await _cat_finish(message, state, file_id=d.file_id, file_name=d.file_name, file_size=d.file_size)


@dp.message(BotStates.cat_file)
async def cat_link_input(message: types.Message, state: FSMContext):
    if message.from_user.id != ADMIN_ID:
        return
    t = (message.text or "").strip()
    if not t.lower().startswith(("http://", "https://")):
        await message.answer("⚠️ Fayl yuboring yoki https:// bilan boshlanadigan havola yozing.")
        return
    await _cat_finish(message, state, url=t)


def _delete_keyboard(rows):
    kb = []
    for r in rows:
        icon = CAT_META.get(r["kind"], CAT_META["app"])["icon"]
        kb.append([IB(text=f"🗑 {icon} {r['name']}", callback_data=f"cat_del:{r['id']}")])
    return InlineKeyboardMarkup(inline_keyboard=kb)


@dp.callback_query(F.data == "cat_manage")
async def cat_manage(callback: types.CallbackQuery, state: FSMContext):
    if callback.from_user.id != ADMIN_ID:
        await callback.answer("Ruxsat yo‘q", show_alert=True)
        return
    await state.clear()
    rows = conn.execute("SELECT id,kind,name FROM catalog ORDER BY id DESC LIMIT 40").fetchall()
    if not rows:
        await callback.message.answer("🗂 Katalog hozircha bo‘sh.")
        await callback.answer()
        return
    await state.set_state(BotStates.cat_delete)
    await callback.message.answer(
        "🗂 <b>Katalog</b>\nO‘chirish uchun tugmani bosing yoki <b>nomini yozing</b> 👇",
        reply_markup=_delete_keyboard(rows),
    )
    await callback.answer()


@dp.message(BotStates.cat_delete)
async def cat_delete_search(message: types.Message, state: FSMContext):
    if message.from_user.id != ADMIN_ID:
        return
    q = (message.text or "").strip()
    if len(q) < 2:
        await message.answer("⚠️ Kamida 2 ta harf yozing.")
        return
    rows = conn.execute(
        "SELECT id,kind,name FROM catalog WHERE name LIKE ? ORDER BY id DESC LIMIT 10", (f"%{q}%",)
    ).fetchall()
    if not rows:
        await message.answer("🔍 Topilmadi. Boshqa nom yozing.")
        return
    await message.answer("🔍 Topilganlar. O‘chirish uchun tanlang 👇", reply_markup=_delete_keyboard(rows))


@dp.callback_query(F.data.startswith("cat_del:"))
async def cat_del_confirm(callback: types.CallbackQuery):
    if callback.from_user.id != ADMIN_ID:
        await callback.answer("Ruxsat yo‘q", show_alert=True)
        return
    item_id = int(callback.data.split(":", 1)[1])
    row = conn.execute("SELECT name FROM catalog WHERE id=?", (item_id,)).fetchone()
    if not row:
        await callback.answer("Allaqachon o‘chirilgan", show_alert=True)
        return
    kb = InlineKeyboardMarkup(inline_keyboard=[[
        IB(text="✅ Ha, o‘chirish", callback_data=f"cat_delok:{item_id}"),
        IB(text="❌ Yo‘q", callback_data="cat_cancel"),
    ]])
    await callback.message.answer(f"🗑 <b>{html.escape(row['name'])}</b> o‘chirilsinmi?", reply_markup=kb)
    await callback.answer()


@dp.callback_query(F.data.startswith("cat_delok:"))
async def cat_del_do(callback: types.CallbackQuery):
    if callback.from_user.id != ADMIN_ID:
        await callback.answer("Ruxsat yo‘q", show_alert=True)
        return
    item_id = int(callback.data.split(":", 1)[1])
    with conn:
        cur = conn.execute("DELETE FROM catalog WHERE id=?", (item_id,))
    await callback.message.edit_text("✅ O‘chirildi." if cur.rowcount else "Allaqachon o‘chirilgan.")
    await callback.answer()


@dp.callback_query(F.data == "cat_cancel")
async def cat_cancel(callback: types.CallbackQuery):
    await callback.message.edit_text("❌ Bekor qilindi.")
    await callback.answer()


@dp.message(BotStates.cat_browse)
async def cat_browse_input(message: types.Message, state: FSMContext):
    text = (message.text or "").strip()
    data = await state.get_data()
    kind, page, mapping = data.get("br_kind"), data.get("br_page", 0), data.get("br_map", {})
    if kind not in CAT_META:
        await state.clear()
        await message.answer("Bo‘limni qaytadan tanlang 👇", reply_markup=main_menu(message.from_user.id))
        return
    if text == "Keyingi ➡️":
        await show_catalog(message, state, kind, page + 1)
        return
    if text == "⬅️ Oldingi":
        await show_catalog(message, state, kind, page - 1)
        return
    item_id = mapping.get(text)
    if item_id is None:
        await message.answer("👇 Pastdagi tugmalardan birini tanlang yoki «🔙 Bosh Menyu» ni bosing.")
        return
    if not await send_catalog_item(message, item_id):
        await message.answer("Topilmadi (o‘chirilgan bo‘lishi mumkin). Ro‘yxat yangilanmoqda...")
        await show_catalog(message, state, kind, page)


@dp.message(BotStates.click_amount)
async def click_amount_typed(message: types.Message, state: FSMContext):
    t = (message.text or "").strip().replace(" ", "")
    if not t.isdigit():
        await message.answer("⚠️ Summani raqam bilan yozing (masalan 20000).")
        return
    amount = int(t)
    if not CLICK_MIN <= amount <= CLICK_MAX:
        await message.answer(f"⚠️ Summa {fmt(CLICK_MIN)} dan {fmt(CLICK_MAX)} so‘mgacha bo‘lsin.")
        return
    await state.clear()
    await send_click_invoice(message.chat.id, message.from_user.id, amount)


@dp.message(BotStates.stars_custom)
async def stars_custom_input(message: types.Message, state: FSMContext):
    t = (message.text or "").strip().replace(" ", "")
    if not t.isdigit() or not STARS_MIN <= int(t) <= STARS_MAX:
        await message.answer(f"⚠️ {STARS_MIN} dan {fmt(STARS_MAX)} gacha butun son yozing.")
        return
    await _stars_ask_user(message, state, int(t))


@dp.message(BotStates.stars_user)
async def stars_username_input(message: types.Message, state: FSMContext):
    m = USERNAME_RE.match((message.text or "").strip())
    if not m:
        await message.answer("⚠️ Username noto‘g‘ri. Masalan: @username (5–32 belgi: lotin harf, raqam, _).")
        return
    target = "@" + m.group(1)
    data = await state.get_data()
    n, price = data.get("stars_n"), data.get("stars_price")
    if not isinstance(n, int) or not isinstance(price, int):
        await state.clear()
        await message.answer("Ma’lumot eskirgan. Qaytadan boshlang.", reply_markup=main_menu(message.from_user.id))
        return
    valid, _nm = await check_username_api(target, n)
    if valid is False:
        await message.answer("⚠️ Bu @username topilmadi yoki shaxsiy akkaunt emas (kanal/guruh bo‘lmasin). Qaytadan yozing.")
        return
    await state.update_data(stars_user=target)
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [IB(text="✅ Tasdiqlash va to‘lash", callback_data="confirm_stars")],
        [IB(text="❌ Bekor qilish", callback_data="cancel_stars")],
    ])
    balance = get_balance(message.from_user.id)
    await message.answer(
        "📋 <b>BUYURTMANGIZNI TEKSHIRING</b>\n━━━━━━━━━━━━━━━\n"
        f"⭐ Miqdor: <b>{fmt(n)} stars</b>\n"
        f"👤 Akkaunt: {html.escape(target)}\n"
        "━━━━━━━━━━━━━━━\n"
        f"💰 To‘lov: <b>{fmt(price)} so‘m</b>\n"
        f"💳 Balansingiz: {fmt(balance)} so‘m {'✅' if balance >= price else '⚠️ yetarli emas'}\n"
        "━━━━━━━━━━━━━━━\n"
        "👇 Hammasi to‘g‘rimi?",
        reply_markup=kb,
    )


@dp.message(BotStates.donat_pid)
async def donat_pid_input(message: types.Message, state: FSMContext):
    t = (message.text or "").strip().replace(" ", "")
    if not t.isdigit() or not 4 <= len(t) <= 20:
        await message.answer("⚠️ Player ID faqat raqamlardan iborat bo‘lsin. Qaytadan yozing.")
        return
    await state.update_data(dn_pid=t)
    d = await state.get_data()
    if d.get("dn_need"):
        await state.set_state(BotStates.donat_zone)
        await message.answer("🌐 Endi <b>Zone ID</b> ni yozing (masalan: 3423):")
    else:
        await _donat_confirm_screen(message, state)


@dp.message(BotStates.donat_zone)
async def donat_zone_input(message: types.Message, state: FSMContext):
    t = (message.text or "").strip().replace(" ", "")
    if not t.isdigit() or not 1 <= len(t) <= 8:
        await message.answer("⚠️ Zone ID faqat raqam bo‘lsin. Qaytadan yozing.")
        return
    await state.update_data(dn_zone=t)
    await _donat_confirm_screen(message, state)


@dp.message(BotStates.gift_peer)
async def gift_peer_input(message: types.Message, state: FSMContext):
    m = USERNAME_RE.match((message.text or "").strip())
    if not m:
        await message.answer("⚠️ Username noto‘g‘ri. Masalan: @username (5–32 belgi: lotin harf, raqam, _).")
        return
    target = "@" + m.group(1)
    valid, _nm = await check_username_api(target)
    if valid is False:
        await message.answer("⚠️ Bu @username topilmadi yoki shaxsiy akkaunt emas (kanal/guruh bo‘lmasin). Qaytadan yozing.")
        return
    await state.update_data(gf_peer=target)
    await state.set_state(BotStates.gift_note)
    await message.answer(
        "💬 Sovg‘aga izoh yozing (ixtiyoriy, 200 belgigacha) yoki izohsiz davom eting 👇",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[[IB(text="⏭ Izohsiz davom etish", callback_data="dn_gfskip")]]),
    )


@dp.message(BotStates.gift_note)
async def gift_note_input(message: types.Message, state: FSMContext):
    note = (message.text or "").strip()
    if not note:
        await message.answer("⚠️ Izohni matn bilan yozing yoki «Izohsiz davom etish» tugmasini bosing.")
        return
    if len(note) > 200:
        await message.answer(f"⚠️ Izoh juda uzun ({len(note)} belgi). 200 belgigacha yozing.")
        return
    await state.update_data(gf_note=note)
    await _gift_confirm_screen(message, message.from_user.id, state)


@dp.message(BotStates.post_url)
async def post_url_input(message: types.Message, state: FSMContext):
    m = POST_URL_RE.match((message.text or "").strip())
    if not m:
        await message.answer("⚠️ Havola noto‘g‘ri. Ochiq kanal posti havolasini yuboring, masalan: https://t.me/kanal/123")
        return
    url = f"https://t.me/{m.group(1)}/{m.group(2)}"
    await state.update_data(ps_url=url)
    await state.set_state(BotStates.post_count)
    quick = [n for n in (10, 50, 100, 500) if POST_STARS_MIN <= n <= POST_STARS_MAX]
    kb = InlineKeyboardMarkup(inline_keyboard=[[IB(text=f"⭐ {n} — {fmt(post_stars_price(n))} so‘m", callback_data=f"dn_pc:{n}")] for n in quick])
    await message.answer(
        f"🔗 {html.escape(url)}\n\nNechta Stars yuboramiz? Tugmani tanlang yoki son yozing "
        f"({fmt(POST_STARS_MIN)} – {fmt(POST_STARS_MAX)}):",
        reply_markup=kb,
    )


@dp.message(BotStates.post_count)
async def post_count_input(message: types.Message, state: FSMContext):
    t = (message.text or "").strip().replace(" ", "")
    if not t.isdigit() or not POST_STARS_MIN <= int(t) <= POST_STARS_MAX:
        await message.answer(f"⚠️ {fmt(POST_STARS_MIN)} dan {fmt(POST_STARS_MAX)} gacha butun son yozing.")
        return
    await _post_confirm_screen(message, message.from_user.id, state, int(t))


@dp.message(BotStates.sub_link)
async def sub_link_input(message: types.Message, state: FSMContext):
    if message.from_user.id != ADMIN_ID:
        return
    info = parse_sub_link(message.text or "")
    if not info:
        await message.answer("⚠️ Havola tanilmadi. Masalan: https://t.me/kanal, @kanal yoki https://instagram.com/akkaunt")
        return
    verify, note = 0, ""
    if info["kind"] == "tg":
        try:
            chat = await bot.get_chat(info["chat"])
            info["title"] = chat.title or info["title"]
            info["chat"] = str(chat.id)
            me = await bot.get_me()
            m = await bot.get_chat_member(chat.id, me.id)
            verify = 1 if m.status in ("administrator", "creator") else 0
            if not verify:
                note = "\n⚠️ Bot bu kanalda admin emas — obunani tekshira olmayman. Botni kanalga admin qiling."
        except Exception:
            note = "\n⚠️ Kanal topilmadi yoki bot unga kira olmaydi — obuna avtomatik tekshirilmaydi."
    elif "instagram" in info["title"].lower():
        note = "\nℹ️ Instagram obunasini tekshirib bo‘lmaydi: foydalanuvchi «Obuna bo‘ldim» tugmasini bosadi."
    with conn:
        conn.execute("INSERT INTO subs(kind,title,url,chat_id,verify,created_at) VALUES(?,?,?,?,?,?)",
                     (info["kind"], info["title"], info["url"], info["chat"], verify, datetime.now().isoformat(timespec="seconds")))
    await state.clear()
    await message.answer(
        f"✅ <b>Obuna qo‘shildi:</b> {html.escape(info['title'])}\n"
        + ("🔎 Tekshiruv: avtomatik" if verify else "🔎 Tekshiruv: foydalanuvchi o‘zi tasdiqlaydi")
        + note + "\n\nEndi yangi foydalanuvchilar /start bosganda shu sahifa chiqadi va obuna bo‘lmaguncha bot ishlamaydi.",
        reply_markup=main_menu(ADMIN_ID),
    )


@dp.message(BotStates.hamyon_amount)
async def hamyon_amount_input(message: types.Message, state: FSMContext):
    t = (message.text or "").strip().replace(" ", "")
    if not t.isdigit():
        await message.answer("⚠️ Summani raqam bilan yozing (masalan 25000).")
        return
    await state.clear()
    await _hamyon_create(message, message.from_user, int(t))


# ===================== STATE HANDLERS: AI (faqat shu yerda erkin yozish) =====================
@dp.message(BotStates.ai_chat)
async def ai_chat_process(message: types.Message, state: FSMContext):
    if not message.text:
        await message.answer("Iltimos, matn yuboring.")
        return
    data = await state.get_data()
    history = data.get("history", [])
    await bot.send_chat_action(message.chat.id, "typing")
    answer = await get_ai_response(
        message.text,
        "Siz aqlli va do‘stona AI suhbatdoshsiz. " + MODERN_STYLE,
        history,
    )
    history += [{"role": "user", "content": message.text}, {"role": "assistant", "content": answer}]
    await state.update_data(history=history[-10:])  # oxirgi 5 ta savol-javob
    await send_long_text(message, answer)


@dp.message(BotStates.translate)
async def translate_process(message: types.Message, state: FSMContext):
    if not message.text:
        await message.answer("Matn yuboring.")
        return
    if len(message.text) > 3000:
        await message.answer("⚠️ Matn juda uzun (3000 belgigacha).")
        return
    data = await state.get_data()
    code = data.get("lang")
    if code not in LANGS:
        await state.clear()
        await message.answer("Tilni qaytadan tanlang 👇", reply_markup=lang_keyboard())
        return
    lang_name = LANGS[code][1]
    system = (
        f"You are a professional translator. Translate the user's text into {lang_name}. "
        "Output ONLY the translation, with no explanations or quotes."
    )
    if code == "zh":
        system += " After the translation add a new line with pinyin."
    await bot.send_chat_action(message.chat.id, "typing")
    answer = await get_ai_response(message.text, system)
    await send_long_text(message, f"{LANGS[code][0]}:\n\n{answer}")


@dp.message(BotStates.assistant)
async def assistant_process(message: types.Message, state: FSMContext):
    if not message.text:
        await message.answer("Matn yuboring.")
        return
    data = await state.get_data()
    mode = data.get("mode")
    if mode not in ASSIST_MODES:
        await state.clear()
        await message.answer("Rejimni qaytadan tanlang 👇", reply_markup=assist_keyboard())
        return
    await bot.send_chat_action(message.chat.id, "typing")
    answer = await get_ai_response(message.text, ASSIST_MODES[mode][2] + " " + MODERN_STYLE)
    await send_long_text(message, answer)


# ===================== FALLBACK =====================
@dp.message(F.text)
async def unknown_text(message: types.Message, state: FSMContext):
    if message.text in LEGACY_BUTTONS:
        await state.clear()
        await message.answer("🔄 <b>Menyu yangilandi!</b>\nYangi ixcham tugmalardan foydalaning 👇",
                             reply_markup=main_menu(message.from_user.id))
        return
    await message.answer("🤔 Tushunmadim. Iltimos, menyudagi tugmalardan birini tanlang 👇",
                         reply_markup=main_menu(message.from_user.id))


async def main():
    global http_session
    web_runner = None
    if ADMIN_ID:
        ensure_user(ADMIN_ID, "", "Admin")
    try:
        me = await bot.get_me()
        logging.info("✅ Bot ulandi: @%s — xabarlarni kutyapman...", me.username)
        await setup_bot_profile()
        try:
            web_runner = await start_web_server()
        except OSError:
            logging.exception("Veb-server ishga tushmadi (port band bo'lishi mumkin)")
        if SMM_AUTO and SMM_API_URL and SMM_API_KEY:
            asyncio.create_task(smm_status_worker())
            asyncio.create_task(smm_services_worker())
        if DONAT_API_KEY:
            asyncio.create_task(donat_status_worker())
        if ADMIN_ID:
            asyncio.create_task(startup_report())
            if BACKUP_EVERY_HOURS > 0:
                asyncio.create_task(db_backup_worker())
        if HAMYON_SHOP_ID and HAMYON_SHOP_KEY:
            asyncio.create_task(hamyon_status_worker())
        # drop_pending_updates: bot o'chiq paytida to'planib qolgan eski xabarlarni qayta ishlamaydi
        await dp.start_polling(bot, drop_pending_updates=True)
    except TelegramUnauthorizedError:
        logging.error(
            "❌ BOT_TOKEN NOTO'G'RI yoki bekor qilingan (Unauthorized). Internet ishlayapti. "
            "@BotFather → /mybots → botingiz → API Token ni nusxalab, .env dagi BOT_TOKEN ga qo'ying. "
            "Diqqat: .env dagi qiymat koddagi standart qiymatdan ustun turadi."
        )
    except TelegramConflictError:
        logging.error("❌ Bu bot boshqa joyda ham ishlayapti (boshqa oyna/kompyuter/server). Faqat bittasini qoldiring.")
    except TelegramNetworkError:
        logging.exception("❌ Internetga ulanib bo'lmadi. Ulanishni (VPN/antivirus/firewall) tekshiring.")
    except Exception:
        logging.exception("❌ Bot ishga tushmadi.")
    finally:
        if web_runner is not None:
            await web_runner.cleanup()
        if http_session and not http_session.closed:
            await http_session.close()
        conn.close()
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())