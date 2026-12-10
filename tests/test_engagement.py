"""Obuna eslatmasi, haftalik hisobot, «haydovchi topilmadi» va manba (qayerdan kelgan) hisobi."""
import asyncio
import sys
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import config

DAY = 86400


class FakeBot:
    def __init__(self):
        self.sent = []

    async def send_message(self, chat_id, text, **kw):
        self.sent.append((chat_id, text, kw.get("reply_markup")))


@pytest.fixture
def env(tmp_path, monkeypatch):
    from database import crud, models
    from services import engagement, order_watch, sources
    models.close()
    for k, v in (("DB_FILE", "t.db"), ("USERS_FILE", "u.json"), ("ROUTES_FILE", "r.json")):
        monkeypatch.setattr(config, k, tmp_path / v)
    monkeypatch.setattr(engagement, "SEND_DELAY", 0)
    order_watch.pending.clear()
    order_watch._timers.clear()
    yield SimpleNamespace(crud=crud, eng=engagement, ow=order_watch, src=sources)
    models.close()


def run(c):
    return asyncio.new_event_loop().run_until_complete(c)


def _driver(env, uid, sub_until=None, role="driver"):
    env.crud.touch_user(uid, None, f"D{uid}")
    env.crud.set_role(uid, role)
    if sub_until is not None:
        env.crud.conn().execute("UPDATE users SET sub_until=? WHERE user_id=?", (sub_until, uid))


# ---------- obuna eslatmasi ----------
def test_soon_and_ended_once(env):
    now = time.time()
    _driver(env, 1, now + 5 * 3600)          # 5 soatdan keyin tugaydi
    _driver(env, 2, now - 3600)              # 1 soat oldin tugagan
    _driver(env, 3, now + 3 * DAY)           # hali uzoq
    _driver(env, 4, now + 3600, role="passenger")
    bot = FakeBot()
    assert run(env.eng.check_subscriptions(bot, now)) == 2
    texts = {uid: t for uid, t, _ in bot.sent}
    assert "tugaydi" in texts[1] and "tugadi" in texts[2] and 3 not in texts and 4 not in texts
    assert run(env.eng.check_subscriptions(bot, now + 60)) == 0          # takrorlanmaydi
    # 1-haydovchining muddati o'tdi — endi "tugadi" (bir marta)
    assert run(env.eng.check_subscriptions(bot, now + 6 * 3600)) == 1


def test_renewed_subscription_gets_new_reminder(env):
    now = time.time()
    _driver(env, 1, now + 3600)
    bot = FakeBot()
    run(env.eng.check_subscriptions(bot, now))
    env.crud.add_subscription(1, 7, now)                                    # uzaytirildi — yangi muddat
    assert run(env.eng.check_subscriptions(bot, now + 7 * DAY - 1800)) == 1


def test_membership_handles_closed_group_members(env):
    now = time.time()
    _driver(env, 1, now + 3600)
    env.crud.set_setting("member_control", 1)
    env.crud.member_join(-100, 1, now)
    assert run(env.eng.check_subscriptions(FakeBot(), now)) == 0


# ---------- haftalik hisobot ----------
def test_weekly_report_content_and_once(env):
    now = time.time()
    _driver(env, 1, now + 5 * DAY)
    env.crud.save_session(1, "+998", "enc", 11, None, "D1")
    for _ in range(4):
        env.crud.record_post(1, -5, now - DAY)
    for _ in range(9):
        env.crud.bump("sent", 1, now - 2 * DAY)
    env.crud.bump("sent", 100, now - 10 * DAY)                              # haftadan eski — sanalmaydi
    text = env.eng.weekly_text(1, now)
    assert "4 marta" in text and "9 ta" in text
    bot = FakeBot()
    assert run(env.eng.weekly_reports(bot, now, force=True)) == 1
    assert not env.eng.report_due(now)                                       # shu hafta yuborilgan


def test_report_due_only_monday_after_10(env):
    import datetime
    mon = datetime.datetime(2026, 12, 14, 10, 30).timestamp()                # dushanba
    assert env.eng.report_due(mon)
    assert not env.eng.report_due(mon - 2 * 3600)                            # 08:30
    assert not env.eng.report_due(mon + DAY)                                 # seshanba


# ---------- haydovchi topilmadi ----------
def test_not_taken_warns_passenger(env):
    env.crud.set_setting("order_wait_min", 1)
    bot = FakeBot()

    async def go():
        env.ow.arm(bot, 50, None, "Ali", {"frm": "Termiz", "to": "Toshkent"}, delay=0.01)
        await asyncio.sleep(0.05)
    run(go())
    assert bot.sent and bot.sent[0][0] == 50 and "topilmadi" in bot.sent[0][1]
    btns = [b.callback_data for row in bot.sent[0][2].inline_keyboard for b in row]
    assert btns == ["ow:resend", "ow:stop"]


def test_taken_cancels_warning(env):
    bot = FakeBot()

    async def go():
        env.ow.arm(bot, 51, None, "Ali", {"frm": "A", "to": "B"}, delay=0.02)
        env.ow.taken(51)
        await asyncio.sleep(0.05)
    run(go())
    assert not bot.sent


def test_resend_once(env, monkeypatch):
    import pipeline
    calls = []

    async def fake_submit(uid, un, fn, d, done):
        calls.append(uid)
    monkeypatch.setattr(pipeline, "submit_order", fake_submit)
    bot = FakeBot()

    async def go():
        env.ow.arm(bot, 52, None, "Ali", {"frm": "A", "to": "B"}, delay=10)
        r1 = await env.ow.resend(bot, 52)
        r2 = await env.ow.resend(bot, 52)
        env.ow.taken(52)
        return r1, r2
    r1, r2 = run(go())
    assert "qayta yuborildi" in r1 and "allaqachon" in r2 and calls == [52]


def test_disabled_when_zero(env):
    env.crud.set_setting("order_wait_min", 0)
    env.ow.arm(FakeBot(), 53, None, "Ali", {"frm": "A", "to": "B"})
    assert 53 not in env.ow.pending


# ---------- manba ----------
def test_source_names_and_stats(env):
    n = env.src.name_of
    assert n(None) == "direct" and n("src_QR_stiker") == "qr_stiker" and n("ref_5") == "ref"
    assert n("order") == "order" and n("src_bad name!") == "other" and n("xyz") == "other"
    for uid, a in ((1, "src_qr"), (2, "src_qr"), (3, None)):
        env.crud.touch_user(uid, None, "x")
        env.src.record(uid, a)
    env.src.record(1, "src_boshqa")                                          # birinchisi qoladi
    env.crud.set_role(1, "driver")
    env.crud.save_session(1, "+998", "enc", 9, None, "x")
    rows = {r["source"]: r for r in env.crud.source_stats()}
    assert rows["qr"]["n"] == 2 and rows["qr"]["drivers"] == 1 and rows["qr"]["sessions"] == 1
    assert rows["direct"]["n"] == 1
