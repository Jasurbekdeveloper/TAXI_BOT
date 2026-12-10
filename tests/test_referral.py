"""Taklif (referal) tizimi va yangi haydovchi bonusi."""
import asyncio
import sys
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import config

DAY = 86400
REF, NEW, OTHER = 100, 200, 300


class FakeBot:
    def __init__(self):
        self.sent = []

    async def send_message(self, chat_id, text, **kw):
        self.sent.append((chat_id, text))


@pytest.fixture
def env(tmp_path, monkeypatch):
    from database import crud, models
    from services import referral
    models.close()
    for k, v in (("DB_FILE", "t.db"), ("USERS_FILE", "u.json"), ("ROUTES_FILE", "r.json")):
        monkeypatch.setattr(config, k, tmp_path / v)
    crud.touch_user(REF, "ali", "Ali")
    crud.set_role(REF, "driver")
    yield SimpleNamespace(crud=crud, ref=referral)
    models.close()


def run(c):
    return asyncio.new_event_loop().run_until_complete(c)


def _connect(env, uid, tg_id):
    env.crud.touch_user(uid, None, "Vali")
    env.crud.save_session(uid, "+998900000000", "enc", tg_id, None, "Vali")


def test_parse_and_link(env):
    assert env.ref.parse("ref_123") == 123
    assert env.ref.parse("ref_abc") is None
    assert env.ref.parse("order") is None
    assert env.ref.parse(None) is None
    assert env.ref.link("bot", 5) == "https://t.me/bot?start=ref_5"
    assert "start%3Dref_5" in env.ref.share_url("bot", 5)


def test_register_rules(env):
    assert env.ref.register(NEW, "ref_100", is_new=False) is None        # botni oldin ochgan
    assert env.ref.register(REF, "ref_100", is_new=True) is None         # o'zini o'zi
    assert env.ref.register(NEW, "ref_999", is_new=True) is None         # bunday haydovchi yo'q
    env.crud.touch_user(OTHER, None, "Yo'lovchi")
    env.crud.set_role(OTHER, "passenger")
    assert env.ref.register(NEW, f"ref_{OTHER}", is_new=True) is None    # haydovchi emas
    assert env.ref.register(NEW, "ref_100", is_new=True) == REF
    env.crud.set_role(OTHER, "driver")
    assert env.ref.register(NEW, f"ref_{OTHER}", is_new=True) is None    # birinchi taklif qiluvchi qoladi
    assert env.crud.get_referral(NEW)["referrer"] == REF
    assert env.crud.referral_counts(REF) == (1, 0)


def test_connect_gives_welcome_and_rewards_referrer(env):
    bot = FakeBot()
    env.ref.register(NEW, "ref_100", is_new=True)
    _connect(env, NEW, 5555)
    t0 = time.time()
    note = run(env.ref.on_connected(bot, NEW))
    assert note and "7 kun" in note
    assert env.crud.has_access(NEW)
    assert env.crud.get_user(NEW)["sub_until"] >= t0 + 7 * DAY - 5
    assert env.crud.get_user(REF)["sub_until"] >= t0 + 7 * DAY - 5        # taklif qilganga +7
    assert env.crud.referral_counts(REF) == (1, 1)
    assert bot.sent and bot.sent[0][0] == REF and "+7 kun" in bot.sent[0][1]
    # qayta ulash — ikkinchi marta bonus yo'q
    bot.sent.clear()
    assert run(env.ref.on_connected(bot, NEW)) is None
    assert not bot.sent


def test_welcome_without_referral(env):
    _connect(env, OTHER, 7777)
    assert run(env.ref.on_connected(FakeBot(), OTHER))
    assert env.crud.has_access(OTHER)


def test_same_tg_account_on_new_profile_no_bonus(env):
    """Bitta TG akkauntni boshqa bot profiliga ulab, bonus va taklif mukofotini yig'ib bo'lmaydi."""
    bot = FakeBot()
    _connect(env, OTHER, 5555)
    run(env.ref.on_connected(bot, OTHER))
    env.ref.register(NEW, "ref_100", is_new=True)
    _connect(env, NEW, 5555)
    assert run(env.ref.on_connected(bot, NEW)) is None
    assert not env.crud.has_access(NEW)
    assert env.crud.referral_counts(REF) == (1, 0)
    assert env.crud.get_user(REF)["sub_until"] is None


def test_referrer_own_account_not_rewarded(env):
    bot = FakeBot()
    env.crud.save_session(REF, "+998", "enc", 4444, None, "Ali")
    env.ref.register(NEW, "ref_100", is_new=True)
    _connect(env, NEW, 4444)                                              # taklif qiluvchining akkaunti
    run(env.ref.on_connected(bot, NEW))
    assert env.crud.get_user(REF)["sub_until"] is None
    assert not bot.sent


def test_settings_zero_disable_bonus(env):
    env.crud.set_setting("welcome_days", 0)
    env.crud.set_setting("ref_bonus_days", 0)
    env.ref.register(NEW, "ref_100", is_new=True)
    _connect(env, NEW, 5555)
    assert run(env.ref.on_connected(FakeBot(), NEW)) is None
    assert not env.crud.has_access(NEW)
    assert env.crud.get_user(REF)["sub_until"] is None
    assert env.crud.referral_counts(REF) == (1, 1)                        # hisob yuritiladi


def test_existing_sessions_backfilled(tmp_path, monkeypatch):
    """Tizimdan oldin ulanganlar qayta ulasa bepul kun olmaydi."""
    from database import crud, models
    from services import referral
    models.close()
    for k, v in (("DB_FILE", "t.db"), ("USERS_FILE", "u.json"), ("ROUTES_FILE", "r.json")):
        monkeypatch.setattr(config, k, tmp_path / v)
    _connect(SimpleNamespace(crud=crud), OTHER, 8888)
    models.close()                                                        # "restart"
    assert run(referral.on_connected(FakeBot(), OTHER)) is None
    assert not crud.has_access(OTHER)
    models.close()


def test_top_referrers(env):
    env.ref.register(NEW, "ref_100", is_new=True)
    env.ref.register(OTHER, "ref_100", is_new=True)
    top = env.crud.top_referrers()
    assert top[0]["referrer"] == REF and top[0]["joined"] == 2 and top[0]["username"] == "ali"
