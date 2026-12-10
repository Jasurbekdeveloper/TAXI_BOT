"""Bazaga murojaat funksiyalari. Handlerlar va servislar faqat shular orqali ishlaydi."""
import time

from database.models import DEFAULT_SETTINGS, conn

DAY = 86400


# ---------- users ----------
def touch_user(user_id: int, username: str | None, full_name: str | None):
    """Foydalanuvchini qo'shadi yoki ismini yangilaydi (har shaxsiy xabarda)."""
    now = time.time()
    conn().execute(
        "INSERT INTO users(user_id, username, full_name, created_at, last_seen) VALUES (?,?,?,?,?) "
        "ON CONFLICT(user_id) DO UPDATE SET username=excluded.username, full_name=excluded.full_name, "
        "last_seen=excluded.last_seen",
        (user_id, (username or "").lower() or None, full_name, now, now))


def get_user(user_id: int):
    return conn().execute("SELECT * FROM users WHERE user_id=?", (user_id,)).fetchone()


def find_user(ref: str):
    """ID yoki @username bo'yicha qidiradi."""
    ref = ref.strip()
    if ref.lstrip("-").isdigit():
        return get_user(int(ref))
    uname = ref.lstrip("@").lower()
    return conn().execute("SELECT * FROM users WHERE username=?", (uname,)).fetchone()


def get_role(user_id: int) -> str | None:
    row = get_user(user_id)
    return row["role"] if row else None


def set_role(user_id: int, role: str):
    conn().execute("INSERT INTO users(user_id, role, created_at) VALUES (?,?,?) "
                   "ON CONFLICT(user_id) DO UPDATE SET role=excluded.role", (user_id, role, time.time()))


def all_user_ids(role: str | None = None) -> list[int]:
    q, args = "SELECT user_id FROM users WHERE is_blocked=0", ()
    if role:
        q, args = q + " AND role=?", (role,)
    return [r[0] for r in conn().execute(q, args)]


def set_blocked(user_id: int, blocked: bool):
    conn().execute("UPDATE users SET is_blocked=? WHERE user_id=?", (int(blocked), user_id))


def is_blocked(user_id: int) -> bool:
    row = get_user(user_id)
    return bool(row and row["is_blocked"])


# ---------- obuna ----------
def add_subscription(user_id: int, days: int, now: float | None = None):
    """Obunani uzaytiradi: tugamagan bo'lsa oxiridan, tugagan bo'lsa hozirdan."""
    now = time.time() if now is None else now
    row = get_user(user_id)
    base = max(now, row["sub_until"] or 0) if row else now
    conn().execute("UPDATE users SET sub_until=? WHERE user_id=?", (base + days * DAY, user_id))


def set_unlimited(user_id: int, on: bool):
    conn().execute("UPDATE users SET sub_unlimited=? WHERE user_id=?", (int(on), user_id))


def revoke_subscription(user_id: int):
    conn().execute("UPDATE users SET sub_until=NULL, sub_unlimited=0 WHERE user_id=?", (user_id,))


def has_access(user_id: int, now: float | None = None) -> bool:
    """Rassilkani yoqish huquqi: blokda emas va obuna amalda (yoki cheksiz)."""
    now = time.time() if now is None else now
    row = get_user(user_id)
    if not row or row["is_blocked"]:
        return False
    return bool(row["sub_unlimited"] or (row["sub_until"] and row["sub_until"] > now))


def sub_text(row, now: float | None = None) -> str:
    now = time.time() if now is None else now
    if row is None:
        return "yo'q"
    if row["sub_unlimited"]:
        return "♾ cheksiz"
    if row["sub_until"] and row["sub_until"] > now:
        left = row["sub_until"] - now
        return f"✅ {time.strftime('%d.%m.%Y %H:%M', time.localtime(row['sub_until']))} gacha ({int(left // DAY)} kun)"
    return "❌ yo'q / tugagan"


# ---------- yopiq guruh a'zolari ----------
def member_join(chat_id: int, user_id: int, now: float | None = None):
    now = time.time() if now is None else now
    conn().execute("INSERT INTO group_members(chat_id, user_id, joined_at) VALUES (?,?,?) "
                   "ON CONFLICT(chat_id, user_id) DO UPDATE SET joined_at=excluded.joined_at, kicked_at=NULL, "
                   "notified_at=NULL", (chat_id, user_id, now))


def member_left(chat_id: int, user_id: int):
    conn().execute("DELETE FROM group_members WHERE chat_id=? AND user_id=? AND kicked_at IS NULL",
                   (chat_id, user_id))


def members_in_groups():
    return conn().execute("SELECT * FROM group_members WHERE kicked_at IS NULL").fetchall()


def member_notified(chat_id: int, user_id: int, now: float | None = None):
    conn().execute("UPDATE group_members SET notified_at=? WHERE chat_id=? AND user_id=?",
                   (time.time() if now is None else now, chat_id, user_id))


def member_kicked(chat_id: int, user_id: int, now: float | None = None):
    conn().execute("UPDATE group_members SET kicked_at=? WHERE chat_id=? AND user_id=?",
                   (time.time() if now is None else now, chat_id, user_id))


def kicked_chats(user_id: int) -> list[int]:
    return [r[0] for r in conn().execute(
        "SELECT chat_id FROM group_members WHERE user_id=? AND kicked_at IS NOT NULL", (user_id,))]


def trial_used(user_id: int) -> bool:
    return conn().execute("SELECT 1 FROM member_trials WHERE user_id=?", (user_id,)).fetchone() is not None


def use_trial(user_id: int, now: float | None = None):
    conn().execute("INSERT OR IGNORE INTO member_trials(user_id, ts) VALUES (?,?)",
                   (user_id, time.time() if now is None else now))


# ---------- taklif (referal) va yangi haydovchi bonusi ----------
def add_referral(invitee: int, referrer: int, now: float | None = None) -> bool:
    """Birinchi taklif qiluvchi qoladi. True = yozildi."""
    cur = conn().execute("INSERT OR IGNORE INTO referrals(invitee, referrer, created_at) VALUES (?,?,?)",
                         (invitee, referrer, time.time() if now is None else now))
    return cur.rowcount > 0


def get_referral(invitee: int):
    return conn().execute("SELECT * FROM referrals WHERE invitee=?", (invitee,)).fetchone()


def mark_referral_rewarded(invitee: int, now: float | None = None) -> bool:
    cur = conn().execute("UPDATE referrals SET rewarded_at=? WHERE invitee=? AND rewarded_at IS NULL",
                         (time.time() if now is None else now, invitee))
    return cur.rowcount > 0


def referral_counts(referrer: int) -> tuple[int, int]:
    """(havola orqali kelganlar, akkaunt ulaganlar — bonus berilganlar)."""
    row = conn().execute("SELECT COUNT(*), COUNT(rewarded_at) FROM referrals WHERE referrer=?",
                         (referrer,)).fetchone()
    return row[0], row[1]


def top_referrers(limit: int = 10) -> list:
    return conn().execute(
        "SELECT r.referrer, u.username, u.full_name, COUNT(*) AS joined, COUNT(r.rewarded_at) AS active "
        "FROM referrals r LEFT JOIN users u ON u.user_id=r.referrer "
        "GROUP BY r.referrer ORDER BY active DESC, joined DESC LIMIT ?", (limit,)).fetchall()


def welcome_used(user_id: int, tg_user_id: int | None) -> bool:
    """Bu bot foydalanuvchisi yoki shu Telegram akkaunt bonusni oldin olganmi."""
    row = conn().execute("SELECT 1 FROM welcome_bonus WHERE user_id=? OR (tg_user_id IS NOT NULL AND tg_user_id=?)",
                         (user_id, tg_user_id)).fetchone()
    return row is not None


def use_welcome(user_id: int, tg_user_id: int | None, now: float | None = None):
    conn().execute("INSERT OR IGNORE INTO welcome_bonus(user_id, tg_user_id, ts) VALUES (?,?,?)",
                   (user_id, tg_user_id, time.time() if now is None else now))


# ---------- kunlik hisoblagichlar ----------
def _day(now: float | None = None) -> str:
    return time.strftime("%Y-%m-%d", time.localtime(time.time() if now is None else now))


def bump(key: str, n: int = 1, now: float | None = None):
    conn().execute("INSERT INTO daily_counts(day, key, n) VALUES (?,?,?) "
                   "ON CONFLICT(day, key) DO UPDATE SET n = n + excluded.n", (_day(now), key, n))


def count_since(key: str, since: float, until: float | None = None) -> int:
    row = conn().execute("SELECT COALESCE(SUM(n), 0) FROM daily_counts WHERE key=? AND day>=? AND day<?",
                         (key, _day(since), _day(until) if until else "9999")).fetchone()
    return row[0]


# ---------- obuna eslatmalari ----------
def subs_ending(now: float, within: float):
    """Obunasi [now, now+within] oralig'ida tugaydigan (cheksiz emas, blokda emas) foydalanuvchilar."""
    return conn().execute("SELECT * FROM users WHERE sub_unlimited=0 AND is_blocked=0 AND sub_until>? AND sub_until<=?",
                          (now, now + within)).fetchall()


def subs_ended(now: float, within: float):
    return conn().execute("SELECT * FROM users WHERE sub_unlimited=0 AND is_blocked=0 AND sub_until<=? AND sub_until>?",
                          (now, now - within)).fetchall()


def notice_sent(user_id: int, sub_until: float, kind: str) -> bool:
    """True = yangi yozildi (hali yuborilmagan edi)."""
    cur = conn().execute("INSERT OR IGNORE INTO sub_notices(user_id, sub_until, kind) VALUES (?,?,?)",
                         (user_id, sub_until, kind))
    return cur.rowcount > 0


def in_closed_group(user_id: int) -> bool:
    return conn().execute("SELECT 1 FROM group_members WHERE user_id=? AND kicked_at IS NULL",
                          (user_id,)).fetchone() is not None


# ---------- manba (qayerdan kelgan) ----------
def set_source(user_id: int, source: str, now: float | None = None):
    conn().execute("INSERT OR IGNORE INTO user_source(user_id, source, ts) VALUES (?,?,?)",
                   (user_id, source, time.time() if now is None else now))


def source_stats(since: float = 0) -> list:
    """(manba, kelganlar, haydovchi bo'lganlar, akkaunt ulaganlar) — ko'pidan ozigacha."""
    return conn().execute(
        "SELECT s.source, COUNT(*) AS n, SUM(u.role='driver') AS drivers, COUNT(us.user_id) AS sessions "
        "FROM user_source s LEFT JOIN users u ON u.user_id=s.user_id "
        "LEFT JOIN user_sessions us ON us.user_id=s.user_id WHERE s.ts>=? "
        "GROUP BY s.source ORDER BY n DESC", (since,)).fetchall()


# ---------- rassilka footeri (bot reklamasi qatori) ----------
def get_text(key: str, default: str = "") -> str:
    row = conn().execute("SELECT value FROM bot_texts WHERE key=?", (key,)).fetchone()
    return row[0] if row else default


def set_text(key: str, value: str | None):
    if value is None:
        conn().execute("DELETE FROM bot_texts WHERE key=?", (key,))
    else:
        conn().execute("INSERT INTO bot_texts(key, value) VALUES (?,?) "
                       "ON CONFLICT(key) DO UPDATE SET value=excluded.value", (key, value))


def footer_optout(user_id: int) -> bool:
    return conn().execute("SELECT 1 FROM footer_optout WHERE user_id=?", (user_id,)).fetchone() is not None


def set_footer_optout(user_id: int, off: bool):
    if off:
        conn().execute("INSERT OR IGNORE INTO footer_optout(user_id) VALUES (?)", (user_id,))
    else:
        conn().execute("DELETE FROM footer_optout WHERE user_id=?", (user_id,))


def footer_post(user_id: int, chat_id: int):
    return conn().execute("SELECT * FROM footer_posts WHERE user_id=? AND chat_id=?", (user_id, chat_id)).fetchone()


def set_footer_post(user_id: int, chat_id: int, msg_id: int | None):
    conn().execute("INSERT INTO footer_posts(user_id, chat_id, msg_id) VALUES (?,?,?) "
                   "ON CONFLICT(user_id, chat_id) DO UPDATE SET msg_id=excluded.msg_id", (user_id, chat_id, msg_id))


def block_footer(user_id: int, chat_id: int):
    conn().execute("INSERT INTO footer_posts(user_id, chat_id, msg_id, blocked) VALUES (?,?,NULL,1) "
                   "ON CONFLICT(user_id, chat_id) DO UPDATE SET msg_id=NULL, blocked=1", (user_id, chat_id))


def footer_blocked_count(user_id: int) -> int:
    return conn().execute("SELECT COUNT(*) FROM footer_posts WHERE user_id=? AND blocked=1",
                          (user_id,)).fetchone()[0]


def sub_left(user_id: int, now: float | None = None) -> float | None:
    """Obuna tugashiga necha soniya qoldi. None = cheksiz, 0 = yo'q/tugagan."""
    now = time.time() if now is None else now
    row = get_user(user_id)
    if not row or row["is_blocked"]:
        return 0
    if row["sub_unlimited"]:
        return None
    return max(0.0, (row["sub_until"] or 0) - now)


# ---------- user_sessions ----------
def save_session(user_id: int, phone: str, session_enc: str, tg_user_id: int, tg_username: str | None,
                 tg_name: str):
    conn().execute(
        "INSERT INTO user_sessions(user_id, phone, session_enc, tg_user_id, tg_username, tg_name, created_at) "
        "VALUES (?,?,?,?,?,?,?) ON CONFLICT(user_id) DO UPDATE SET phone=excluded.phone, "
        "session_enc=excluded.session_enc, tg_user_id=excluded.tg_user_id, tg_username=excluded.tg_username, "
        "tg_name=excluded.tg_name",
        (user_id, phone, session_enc, tg_user_id, tg_username, tg_name, time.time()))


def is_watcher(user_id: int) -> bool:
    return conn().execute("SELECT 1 FROM watchers WHERE user_id=?", (user_id,)).fetchone() is not None


def set_watcher(user_id: int, on: bool):
    if on:
        conn().execute("INSERT OR IGNORE INTO watchers(user_id) VALUES (?)", (user_id,))
    else:
        conn().execute("DELETE FROM watchers WHERE user_id=?", (user_id,))


def get_session(user_id: int):
    return conn().execute("SELECT * FROM user_sessions WHERE user_id=?", (user_id,)).fetchone()


def all_sessions():
    return conn().execute("SELECT * FROM user_sessions").fetchall()


def delete_session(user_id: int):
    conn().execute("DELETE FROM user_sessions WHERE user_id=?", (user_id,))     # guruhlar CASCADE bilan


def set_ad_text(user_id: int, text: str):
    conn().execute("UPDATE user_sessions SET ad_text=? WHERE user_id=?", (text.strip(), user_id))


def set_interval(user_id: int, minutes: int):
    conn().execute("UPDATE user_sessions SET interval_min=? WHERE user_id=?", (minutes, user_id))


def set_running(user_id: int, on: bool):
    conn().execute("UPDATE user_sessions SET is_running=? WHERE user_id=?", (int(on), user_id))
    if on:      # yoqilgan vaqt (allaqachon yoqilgan bo'lsa o'zgarmaydi)
        conn().execute("INSERT OR IGNORE INTO broadcast_started(user_id, ts) VALUES (?,?)", (user_id, time.time()))
    else:
        conn().execute("DELETE FROM broadcast_started WHERE user_id=?", (user_id,))


def broadcast_started_at(user_id: int) -> float | None:
    row = conn().execute("SELECT ts FROM broadcast_started WHERE user_id=?", (user_id,)).fetchone()
    return row[0] if row else None


def stop_all_running():
    conn().execute("UPDATE user_sessions SET is_running=0")
    conn().execute("DELETE FROM broadcast_started")


def start_round(user_id: int, now: float | None = None) -> int:
    """Siklni belgilaydi, bugungi sikllar sonini qaytaradi."""
    now = time.time() if now is None else now
    today = time.strftime("%Y-%m-%d", time.localtime(now))
    c = conn()
    row = get_session(user_id)
    n = (row["rounds_today"] if row and row["day"] == today else 0) + 1
    c.execute("UPDATE user_sessions SET last_round=?, day=?, rounds_today=? WHERE user_id=?",
              (now, today, n, user_id))
    return n


def rounds_today(user_id: int, now: float | None = None) -> int:
    now = time.time() if now is None else now
    row = get_session(user_id)
    today = time.strftime("%Y-%m-%d", time.localtime(now))
    return row["rounds_today"] if row and row["day"] == today else 0


# ---------- session_groups ----------
def sync_groups(user_id: int, items: list[tuple[int, str]]):
    """Akkaunt guruhlari ro'yxatini yangilaydi, tanlanganlarini saqlab qoladi."""
    c = conn()
    ids = {cid for cid, _ in items}
    for cid, title in items:
        c.execute("INSERT INTO session_groups(user_id, chat_id, title) VALUES (?,?,?) "
                  "ON CONFLICT(user_id, chat_id) DO UPDATE SET title=excluded.title", (user_id, cid, title))
    for (cid,) in c.execute("SELECT chat_id FROM session_groups WHERE user_id=?", (user_id,)).fetchall():
        if cid not in ids:
            c.execute("DELETE FROM session_groups WHERE user_id=? AND chat_id=?", (user_id, cid))


def groups(user_id: int):
    return conn().execute("SELECT chat_id, title, selected FROM session_groups WHERE user_id=? "
                          "ORDER BY selected DESC, title COLLATE NOCASE", (user_id,)).fetchall()


def selected_groups(user_id: int) -> list[tuple[int, str]]:
    return [(r[0], r[1]) for r in conn().execute(
        "SELECT chat_id, title FROM session_groups WHERE user_id=? AND selected=1 ORDER BY title COLLATE NOCASE",
        (user_id,))]


def toggle_group(user_id: int, chat_id: int, limit: int) -> str:
    """'on', 'off', 'limit' (chegaradan oshdi) yoki 'missing'."""
    c = conn()
    row = c.execute("SELECT selected FROM session_groups WHERE user_id=? AND chat_id=?",
                    (user_id, chat_id)).fetchone()
    if row is None:
        return "missing"
    if not row[0] and len(selected_groups(user_id)) >= limit:
        return "limit"
    c.execute("UPDATE session_groups SET selected=? WHERE user_id=? AND chat_id=?",
              (int(not row[0]), user_id, chat_id))
    return "off" if row[0] else "on"


def unselect_group(user_id: int, chat_id: int):
    conn().execute("UPDATE session_groups SET selected=0 WHERE user_id=? AND chat_id=?", (user_id, chat_id))


def all_selected_chat_ids() -> dict[int, set[int]]:
    """{user_id: {chat_id, ...}} — o'qish uchun."""
    out: dict[int, set[int]] = {}
    for uid, cid in conn().execute("SELECT user_id, chat_id FROM session_groups WHERE selected=1"):
        out.setdefault(uid, set()).add(cid)
    return out


# ---------- post_log ----------
def record_post(user_id: int, chat_id: int, now: float | None = None):
    now = time.time() if now is None else now
    c = conn()
    c.execute("INSERT INTO post_log(user_id, chat_id, ts) VALUES (?,?,?)", (user_id, chat_id, now))
    c.execute("DELETE FROM post_log WHERE ts < ?", (now - 2 * DAY,))
    bump(f"post:{user_id}", 1, now)                 # haftalik hisobot uchun (post_log 2 kunda tozalanadi)


def last_post(user_id: int, chat_id: int) -> int | None:
    row = conn().execute("SELECT msg_id FROM last_post WHERE user_id=? AND chat_id=?", (user_id, chat_id)).fetchone()
    return row[0] if row else None


def set_last_post(user_id: int, chat_id: int, msg_id: int | None):
    if msg_id is None:
        conn().execute("DELETE FROM last_post WHERE user_id=? AND chat_id=?", (user_id, chat_id))
    else:
        conn().execute("INSERT OR REPLACE INTO last_post(user_id, chat_id, msg_id) VALUES (?,?,?)",
                       (user_id, chat_id, msg_id))


def report(user_id: int, now: float | None = None) -> list[tuple[str, int]]:
    now = time.time() if now is None else now
    rows = conn().execute(
        "SELECT COALESCE(g.title, CAST(p.chat_id AS TEXT)), COUNT(*) FROM post_log p "
        "LEFT JOIN session_groups g ON g.user_id=p.user_id AND g.chat_id=p.chat_id "
        "WHERE p.user_id=? AND p.ts>=? GROUP BY p.chat_id ORDER BY COUNT(*) DESC", (user_id, now - DAY)).fetchall()
    return [(r[0], r[1]) for r in rows]


# ---------- routes ----------
def all_routes():
    return conn().execute("SELECT * FROM routes ORDER BY id").fetchall()


def get_route(route_id: int):
    return conn().execute("SELECT * FROM routes WHERE id=?", (route_id,)).fetchone()


def add_route(a: str, b: str, chat_id: int | None = None, title: str = "") -> int:
    cur = conn().execute("INSERT INTO routes(city_a, city_b, chat_id, title) VALUES (?,?,?,?)",
                         (a, b, chat_id, title))
    return cur.lastrowid


def set_route_chat(route_id: int, chat_id: int | None, title: str = ""):
    conn().execute("UPDATE routes SET chat_id=?, title=? WHERE id=?", (chat_id, title, route_id))


def delete_route(route_id: int) -> bool:
    return conn().execute("DELETE FROM routes WHERE id=?", (route_id,)).rowcount > 0


# ---------- donor_groups ----------
def all_donors():
    return conn().execute("SELECT * FROM donor_groups ORDER BY created_at").fetchall()


def get_donor(chat_id: int):
    return conn().execute("SELECT * FROM donor_groups WHERE chat_id=?", (chat_id,)).fetchone()


def add_donor(chat_id: int, title: str = "") -> bool:
    cur = conn().execute("INSERT OR IGNORE INTO donor_groups(chat_id, title, created_at) VALUES (?,?,?)",
                         (chat_id, title, time.time()))
    return cur.rowcount > 0


def delete_donor(chat_id: int) -> bool:
    return conn().execute("DELETE FROM donor_groups WHERE chat_id=?", (chat_id,)).rowcount > 0


def set_donor_target(chat_id: int, target: int | None, title: str = ""):
    conn().execute("UPDATE donor_groups SET target_chat_id=?, target_title=? WHERE chat_id=?", (target, title, chat_id))


def set_donor_enabled(chat_id: int, on: bool):
    conn().execute("UPDATE donor_groups SET enabled=? WHERE chat_id=?", (int(on), chat_id))


def donor_forwarded(chat_id: int):
    conn().execute("UPDATE donor_groups SET forwarded=forwarded+1 WHERE chat_id=?", (chat_id,))


# ---------- dispatched (donor dublikatlari) ----------
def seen_recently(keys: list[str], ttl_sec: float, now: float | None = None) -> bool:
    """Kalitlardan biri ttl ichida uzatilgan bo'lsa True."""
    if not keys:
        return False
    now = time.time() if now is None else now
    c = conn()
    c.execute("DELETE FROM dispatched WHERE ts < ?", (now - max(ttl_sec, DAY),))
    q = f"SELECT 1 FROM dispatched WHERE ts >= ? AND key IN ({','.join('?' * len(keys))}) LIMIT 1"
    return c.execute(q, (now - ttl_sec, *keys)).fetchone() is not None


def mark_dispatched(keys: list[str], now: float | None = None):
    now = time.time() if now is None else now
    for k in keys:
        conn().execute("INSERT INTO dispatched(key, ts) VALUES (?,?) ON CONFLICT(key) DO UPDATE SET ts=excluded.ts",
                       (k, now))


def unmark_dispatched(keys: list[str]):
    for k in keys:
        conn().execute("DELETE FROM dispatched WHERE key=?", (k,))


# ---------- bot_settings ----------
def get_setting(key: str) -> int:
    row = conn().execute("SELECT value FROM bot_settings WHERE key=?", (key,)).fetchone()
    return int(row[0]) if row else int(DEFAULT_SETTINGS[key])


def migrate_chat(old_id: int, new_id: int) -> int:
    """Guruh supergroup'ga aylantirilganda (ID o'zgaradi) barcha havolalarni yangilaydi. O'zgargan yozuvlar soni."""
    c = conn()
    n = c.execute("UPDATE routes SET chat_id=? WHERE chat_id=?", (new_id, old_id)).rowcount
    n += c.execute("UPDATE donor_groups SET target_chat_id=? WHERE target_chat_id=?", (new_id, old_id)).rowcount
    n += c.execute("UPDATE bot_settings SET value=? WHERE key='drivers_chat_id' AND value=?",
                   (str(new_id), str(old_id))).rowcount
    return n


def set_setting(key: str, value: int):
    if key not in DEFAULT_SETTINGS:
        raise KeyError(key)
    conn().execute("INSERT INTO bot_settings(key, value) VALUES (?,?) "
                   "ON CONFLICT(key) DO UPDATE SET value=excluded.value", (key, str(int(value))))


# ---------- statistika ----------
def counts(now: float | None = None) -> dict:
    now = time.time() if now is None else now
    c = conn()
    one = lambda q, *a: c.execute(q, a).fetchone()[0]       # noqa: E731
    return {
        "users": one("SELECT COUNT(*) FROM users"),
        "drivers": one("SELECT COUNT(*) FROM users WHERE role='driver'"),
        "passengers": one("SELECT COUNT(*) FROM users WHERE role='passenger'"),
        "blocked": one("SELECT COUNT(*) FROM users WHERE is_blocked=1"),
        "subscribed": one("SELECT COUNT(*) FROM users WHERE sub_unlimited=1 OR sub_until>?", now),
        "sessions": one("SELECT COUNT(*) FROM user_sessions"),
        "posts_24h": one("SELECT COUNT(*) FROM post_log WHERE ts>=?", now - DAY),
        "referrals": one("SELECT COUNT(*) FROM referrals"),
        "referrals_active": one("SELECT COUNT(*) FROM referrals WHERE rewarded_at IS NOT NULL"),
    }
