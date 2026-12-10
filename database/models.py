"""SQLite sxemasi va ulanish.

Jadvallar:
  users           — bot foydalanuvchilari: rol, obuna muddati, blok
  user_sessions   — haydovchining Telegram akkaunti: shifrlangan StringSession, e'lon matni, interval, holat
  session_groups  — haydovchi akkaunti a'zo bo'lgan guruhlar va tanlanganlari (selected=1)
  post_log        — tarqatilgan e'lonlar (hisobot uchun, 24 soat)
  routes          — yo'nalish (ikki shahar) va unga biriktirilgan yopiq guruh chat_id si
  donor_groups    — parser kuzatadigan donor guruhlar va ular bog'langan yopiq guruh
  dispatched      — donor mijozlari dublikat nazorati (User ID / username / telefon, 30 daqiqa)
  bot_settings    — admin paneldan o'zgaradigan limitlar (kalit-qiymat)

Bot bitta jarayonda ishlaydi, so'rovlar mikrosoniyalik — shuning uchun oddiy sqlite3 (sinxron) yetarli.
"""
import json
import logging
import sqlite3
import time

import config

log = logging.getLogger(__name__)

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    user_id       INTEGER PRIMARY KEY,
    username      TEXT,
    full_name     TEXT,
    role          TEXT,                       -- passenger | driver | NULL
    sub_until     REAL,                       -- obuna tugash vaqti (epoch). NULL = obuna yo'q
    sub_unlimited INTEGER NOT NULL DEFAULT 0, -- 1 = cheksiz ruxsat
    is_blocked    INTEGER NOT NULL DEFAULT 0,
    created_at    REAL NOT NULL,
    last_seen     REAL
);
CREATE INDEX IF NOT EXISTS idx_users_username ON users(username);

CREATE TABLE IF NOT EXISTS user_sessions (
    user_id       INTEGER PRIMARY KEY REFERENCES users(user_id) ON DELETE CASCADE,
    phone         TEXT,
    session_enc   TEXT NOT NULL,              -- Fernet bilan shifrlangan Telethon StringSession
    tg_user_id    INTEGER,
    tg_username   TEXT,
    tg_name       TEXT,
    ad_text       TEXT NOT NULL DEFAULT '',
    interval_min  INTEGER NOT NULL DEFAULT 30,
    is_running    INTEGER NOT NULL DEFAULT 0, -- restartdan keyin rassilka davom etsinmi
    last_round    REAL NOT NULL DEFAULT 0,
    day           TEXT NOT NULL DEFAULT '',
    rounds_today  INTEGER NOT NULL DEFAULT 0,
    created_at    REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS session_groups (
    user_id   INTEGER NOT NULL REFERENCES user_sessions(user_id) ON DELETE CASCADE,
    chat_id   INTEGER NOT NULL,
    title     TEXT NOT NULL DEFAULT '',
    selected  INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (user_id, chat_id)
);

CREATE TABLE IF NOT EXISTS post_log (
    user_id  INTEGER NOT NULL,
    chat_id  INTEGER NOT NULL,
    ts       REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_post_log_ts ON post_log(ts);

-- Rassilka: har guruhdagi oxirgi e'lon (yangisidan oldin o'chiriladi — guruhda bitta e'lon turadi)
-- «Kuzatuvchi» haydovchi akkauntlari: doim ulangan, tanlagan guruhlarini O'QIYDI (userbot kira olmagan yopiq
-- guruhlar uchun). Qolgan akkauntlar faqat rassilka/guruh tanlash paytida ulanadi — server xotirasi tejaladi.
-- Rassilka qachon yoqilgani (avto-o'chirish uchun; restartdan keyin ham saqlanadi)
CREATE TABLE IF NOT EXISTS broadcast_started (
    user_id  INTEGER PRIMARY KEY,
    ts       REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS watchers (
    user_id  INTEGER PRIMARY KEY
);

CREATE TABLE IF NOT EXISTS last_post (
    user_id  INTEGER NOT NULL,
    chat_id  INTEGER NOT NULL,
    msg_id   INTEGER NOT NULL,
    PRIMARY KEY (user_id, chat_id)
);

CREATE TABLE IF NOT EXISTS routes (
    id       INTEGER PRIMARY KEY AUTOINCREMENT,
    city_a   TEXT NOT NULL,
    city_b   TEXT NOT NULL,
    chat_id  INTEGER,                         -- yopiq guruh. NULL = DRIVERS_CHAT_ID
    title    TEXT NOT NULL DEFAULT ''         -- yopiq guruh nomi (ko'rsatish uchun)
);

CREATE TABLE IF NOT EXISTS donor_groups (
    chat_id         INTEGER PRIMARY KEY,      -- donor (maxfiy/ochiq) guruh yoki kanal, Telethon "marked" id (-100...)
    title           TEXT NOT NULL DEFAULT '',
    target_chat_id  INTEGER,                  -- qaysi yopiq guruhga uzatiladi. NULL = yo'nalish bo'yicha / DRIVERS_CHAT_ID
    target_title    TEXT NOT NULL DEFAULT '',
    enabled         INTEGER NOT NULL DEFAULT 1,
    forwarded       INTEGER NOT NULL DEFAULT 0,   -- nechta mijoz uzatildi (statistika)
    created_at      REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS dispatched (
    key  TEXT PRIMARY KEY,                    -- "uid:123", "un:username", "ph:998901234567"
    ts   REAL NOT NULL
);

-- Yopiq guruh a'zolari nazorati (services/membership.py): kim qachon kirdi, oxirgi eslatma, chiqarilganmi
CREATE TABLE IF NOT EXISTS group_members (
    chat_id     INTEGER NOT NULL,
    user_id     INTEGER NOT NULL,
    joined_at   REAL NOT NULL,
    notified_at REAL,                         -- oxirgi eslatma vaqti (kuniga 1 marta)
    kicked_at   REAL,                         -- to'lov qilmagani uchun chiqarilgan vaqt. NULL = guruhda
    PRIMARY KEY (chat_id, user_id)
);

-- Bepul sinov faqat bir marta beriladi
CREATE TABLE IF NOT EXISTS member_trials (
    user_id  INTEGER PRIMARY KEY,
    ts       REAL NOT NULL
);

-- Taklif (referal): kim kimni ?start=ref_<id> havolasi bilan olib keldi. Bir odam — bitta taklif qiluvchi
CREATE TABLE IF NOT EXISTS referrals (
    invitee      INTEGER PRIMARY KEY,
    referrer     INTEGER NOT NULL,
    created_at   REAL NOT NULL,
    rewarded_at  REAL                         -- taklif qiluvchiga bonus berilgan vaqt. NULL = hali akkaunt ulamagan
);
CREATE INDEX IF NOT EXISTS idx_referrals_referrer ON referrals(referrer);

-- Yangi haydovchiga akkaunt ulaganda bir martalik bepul rassilka (bot foydalanuvchisi va TG akkaunt bo'yicha)
CREATE TABLE IF NOT EXISTS welcome_bonus (
    user_id     INTEGER PRIMARY KEY,
    tg_user_id  INTEGER,
    ts          REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_welcome_tg ON welcome_bonus(tg_user_id);

-- Rassilka e'loni ostidagi reklama qatori (footer): qaysi postda bor edi va qaysi guruhda taqiqlangan
CREATE TABLE IF NOT EXISTS footer_posts (
    user_id  INTEGER NOT NULL,
    chat_id  INTEGER NOT NULL,
    msg_id   INTEGER,                         -- footerli oxirgi post. NULL = oxirgisi footersiz edi
    blocked  INTEGER NOT NULL DEFAULT 0,      -- 1 = guruh footerli postni o'chirdi, bu guruhga endi qo'shilmaydi
    PRIMARY KEY (user_id, chat_id)
);
-- Footerni o'chirib qo'ygan haydovchilar
CREATE TABLE IF NOT EXISTS footer_optout (
    user_id  INTEGER PRIMARY KEY
);
-- Kunlik hisoblagichlar (haftalik hisobot uchun; post_log 2 kunda tozalanadi, bu esa saqlanadi)
CREATE TABLE IF NOT EXISTS daily_counts (
    day   TEXT NOT NULL,                      -- YYYY-MM-DD (mahalliy vaqt)
    key   TEXT NOT NULL,                      -- "sent" (yopiq guruhga tushgan yo'lovchi e'loni) | "post:<user_id>"
    n     INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (day, key)
);
-- Obuna eslatmalari: qaysi muddat uchun qaysi eslatma yuborilgan (takrorlanmasin)
CREATE TABLE IF NOT EXISTS sub_notices (
    user_id    INTEGER NOT NULL,
    sub_until  REAL NOT NULL,
    kind       TEXT NOT NULL,                 -- "soon" (1 kun qoldi) | "ended"
    PRIMARY KEY (user_id, sub_until, kind)
);
-- Foydalanuvchi botga qayerdan kelgan (?start=src_<nom>, ref, order, driver, direct)
CREATE TABLE IF NOT EXISTS user_source (
    user_id  INTEGER PRIMARY KEY,
    source   TEXT NOT NULL,
    ts       REAL NOT NULL
);
-- Yo'riqnoma videosi avtomatik ko'rsatilgan haydovchilar (bir marta)
CREATE TABLE IF NOT EXISTS guide_seen (
    user_id  INTEGER PRIMARY KEY
);
-- Matnli sozlamalar (footer matni va h.k.)
CREATE TABLE IF NOT EXISTS bot_texts (
    key    TEXT PRIMARY KEY,
    value  TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS bot_settings (
    key    TEXT PRIMARY KEY,
    value  TEXT NOT NULL
);
"""

# Admin paneldan o'zgaradigan sozlamalar va standart qiymatlari
DEFAULT_SETTINGS = {
    "max_groups": 12,           # bitta haydovchi tanlay oladigan guruhlar soni
    "broadcast_max_hours": 6,
    "bugs_chat_id": 0,          # xatolar/diagnostika guruhi (mention chiqmagan e'lonlar va ogohlantirishlar). 0 = yo'q   # rassilka shuncha soatdan keyin o'zi o'chadi (haydovchi unutib qo'ysa). 0 = cheklovsiz
    "min_gap_sec": 5,           # guruhlar orasidagi minimal pauza (maksimal = min + 7)
    "min_interval_min": 15,     # haydovchi tanlay oladigan eng qisqa interval
    "global_stop": 0,           # 1 = hamma rassilka to'xtatilgan, yangisini ham yoqib bo'lmaydi
    "order_ttl_hours": 3,
    "member_control": 0,        # 1 = yopiq guruhga kirgan to'lovsiz haydovchi sinovdan keyin chiqariladi
    "trial_days": 3,            # yopiq guruhga birinchi kirganda beriladigan bepul kunlar
    "welcome_days": 7,          # yangi haydovchi akkaunt ulaganda bepul rassilka (kun). 0 = yo'q
    "ref_bonus_days": 7,        # taklif qilgan haydovchiga, taklif qilingani akkaunt ulaganda (kun). 0 = yo'q
    "order_wait_min": 15,       # bot buyurtmasini shuncha daqiqada hech kim olmasa yo'lovchiga xabar. 0 = o'chiq
    "ad_footer_on": 1,         # rassilka e'loni ostiga bot reklamasi qatori. 0 = o'chiq
    "ad_footer_every": 3,       # har nechanchi siklda qo'shiladi (1 = har safar)
    "drivers_chat_id": 0,       # asosiy yopiq guruh (admin paneldan). 0 = .env dagi DRIVERS_CHAT_ID       # username'siz mijoz ma'lumoti (#Order_N) necha soat saqlanadi
}

_conn: sqlite3.Connection | None = None


def conn() -> sqlite3.Connection:
    global _conn
    if _conn is None:
        _conn = sqlite3.connect(config.DB_FILE, check_same_thread=False, isolation_level=None)
        _conn.row_factory = sqlite3.Row
        _conn.execute("PRAGMA foreign_keys = ON")
        _conn.execute("PRAGMA journal_mode = WAL")
        _conn.executescript(SCHEMA)
        _migrate_json(_conn)
        # Bonus tizimidan oldin akkaunt ulaganlar "yangi" emas: qayta ulasa bepul kun berilmaydi
        _conn.execute("INSERT OR IGNORE INTO welcome_bonus(user_id, tg_user_id, ts) "
                      "SELECT user_id, tg_user_id, ? FROM user_sessions", (time.time(),))
    return _conn


def close():
    """Testlar uchun: keyingi conn() yangi faylni ochadi."""
    global _conn
    if _conn is not None:
        _conn.close()
        _conn = None


def _migrate_json(c: sqlite3.Connection):
    """Eski users.json / routes.json bir marta bazaga ko'chiriladi (fayllar o'chirilmaydi)."""
    now = time.time()
    if c.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0 and config.USERS_FILE.exists():
        try:
            data = json.loads(config.USERS_FILE.read_text(encoding="utf-8"))
            for uid, v in data.items():
                c.execute("INSERT OR IGNORE INTO users(user_id, role, created_at) VALUES (?,?,?)",
                          (int(uid), v.get("role"), now))
            log.info("users.json bazaga ko'chirildi: %d ta", len(data))
        except (OSError, ValueError) as e:
            log.error("users.json ko'chirilmadi: %s", e)
    if c.execute("SELECT COUNT(*) FROM routes").fetchone()[0] == 0 and config.ROUTES_FILE.exists():
        try:
            data = json.loads(config.ROUTES_FILE.read_text(encoding="utf-8"))
            for a, b in data:
                c.execute("INSERT INTO routes(city_a, city_b) VALUES (?,?)", (a, b))
            log.info("routes.json bazaga ko'chirildi: %d ta", len(data))
        except (OSError, ValueError) as e:
            log.error("routes.json ko'chirilmadi: %s", e)
