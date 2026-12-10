"""Rassilka e'loni ostidagi bot reklamasi qatori (footer)."""
import asyncio
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import config


class Client:
    def __init__(self):
        self.sent = []              # (cid, text)
        self.deleted_by_group = set()   # guruh admini o'chirgan postlar
        self.n = 100

    async def send_message(self, cid, text, **kw):
        self.n += 1
        self.sent.append((cid, text))
        return SimpleNamespace(id=self.n)

    async def delete_messages(self, cid, ids):
        pass

    async def get_messages(self, cid, ids=None):
        return None if ids in self.deleted_by_group else SimpleNamespace(id=ids)


@pytest.fixture
def env(tmp_path, monkeypatch):
    from database import crud, models
    from services import ad_footer
    from services.broadcaster import Manager
    models.close()
    for k, v in (("DB_FILE", "t.db"), ("USERS_FILE", "u.json"), ("ROUTES_FILE", "r.json")):
        monkeypatch.setattr(config, k, tmp_path / v)
    crud.touch_user(1, None, "A")
    crud.save_session(1, "+998900000000", "enc", 555, None, "Ali")
    crud.sync_groups(1, [(-1, "A"), (-2, "B")])
    for c in (-1, -2):
        crud.toggle_group(1, c, 12)
    m = Manager()
    m._bot_uname = "taxibot"

    async def sleep(s):
        pass
    m.sleep = sleep
    c = Client()
    m.clients[1] = c
    yield SimpleNamespace(m=m, crud=crud, f=ad_footer, c=c)
    models.close()


def run(coro):
    return asyncio.run(coro)


def _round(env, n):
    env.c.sent.clear()
    run(env.m._round(1, "Termiz → Toshkent", env.crud.selected_groups(1), n))
    return dict(env.c.sent)


def test_footer_every_third_round(env):
    sent = _round(env, 1)
    assert sent[-1] == "Termiz → Toshkent\n\n🚕 Yo'lovchi topish va e'lon tarqatish: @taxibot"
    assert all("@taxibot" not in t for t in _round(env, 2).values())
    assert all("@taxibot" not in t for t in _round(env, 3).values())
    assert all("@taxibot" in t for t in _round(env, 4).values())


def test_driver_optout_and_global_off(env):
    env.crud.set_footer_optout(1, True)
    assert all("@taxibot" not in t for t in _round(env, 1).values())
    env.crud.set_footer_optout(1, False)
    env.crud.set_setting("ad_footer_on", 0)
    assert all("@taxibot" not in t for t in _round(env, 1).values())


def test_group_deleted_footer_post_gets_blocked(env):
    _round(env, 1)                                           # ikkala guruhga footerli
    env.c.deleted_by_group.add(env.crud.footer_post(1, -2)["msg_id"])   # B guruhi o'chirib yubordi
    _round(env, 2)
    assert env.f.is_blocked(1, -2) and not env.f.is_blocked(1, -1)
    sent = _round(env, 4)
    assert "@taxibot" in sent[-1] and "@taxibot" not in sent[-2]
    assert env.crud.footer_blocked_count(1) == 1


def test_footerless_post_deleted_not_blocked(env):
    _round(env, 2)                                           # footersiz
    env.c.deleted_by_group.add(env.crud.footer_post(1, -2)["msg_id"] or -999)
    _round(env, 3)
    assert not env.f.is_blocked(1, -2)


def test_custom_text_and_ref(env):
    env.crud.set_text(env.f.TEXT_KEY, "Bot: @{bot} · {ref}")
    assert env.f.render("taxibot", 7) == "Bot: @taxibot · https://t.me/taxibot?start=ref_7"
    assert env.f.render(None, 7) is None                     # username noma'lum — footer yo'q
    env.crud.set_text(env.f.TEXT_KEY, None)
    assert env.f.template() == env.f.DEFAULT_TEXT


def test_too_long_text_no_footer(env):
    assert env.f.apply("x" * 4090, "@bot reklama") == "x" * 4090
