"""Haydovchini kutib olish: yo'riqnoma video (bir marta), guruh havolasi va tavsifi."""
import asyncio
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import config


class FakeBot:
    def __init__(self, can_invite=True):
        self.videos, self.msgs, self.invites = [], [], 0
        self.can_invite = can_invite

    async def send_video(self, chat_id, video, **kw):
        self.videos.append((chat_id, video, kw.get("reply_markup")))
        return SimpleNamespace(video=SimpleNamespace(file_id="FID_UPLOADED"))

    async def send_message(self, chat_id, text, **kw):
        self.msgs.append((chat_id, text, kw.get("reply_markup")))

    async def create_chat_invite_link(self, chat_id, **kw):
        from aiogram.exceptions import TelegramBadRequest
        if not self.can_invite:
            raise TelegramBadRequest(method=None, message="not enough rights")
        self.invites += 1
        return SimpleNamespace(invite_link=f"https://t.me/+auto{chat_id}")


@pytest.fixture
def env(tmp_path, monkeypatch):
    from database import crud, models
    from services import onboarding
    models.close()
    for k, v in (("DB_FILE", "t.db"), ("USERS_FILE", "u.json"), ("ROUTES_FILE", "r.json")):
        monkeypatch.setattr(config, k, tmp_path / v)
    monkeypatch.setattr(config, "DRIVERS_CHAT_ID", -100555)
    monkeypatch.setattr(onboarding, "LOCAL_VIDEO", tmp_path / "yoq.mp4")
    yield SimpleNamespace(crud=crud, ob=onboarding, tmp=tmp_path)
    models.close()


def run(c):
    return asyncio.new_event_loop().run_until_complete(c)


def _urls(kb):
    return [b.url for row in kb.inline_keyboard for b in row if b.url] if kb else []


def test_auto_group_link_created_once(env):
    bot = FakeBot()
    assert run(env.ob.group_link(bot)) == "https://t.me/+auto-100555"
    assert run(env.ob.group_link(bot)) == "https://t.me/+auto-100555"
    assert bot.invites == 1                                   # keshlanadi


def test_admin_link_wins_and_no_rights_no_button(env):
    env.crud.set_text(env.ob.LINK_KEY, "https://t.me/+admin")
    assert run(env.ob.group_link(FakeBot(can_invite=False))) == "https://t.me/+admin"
    env.crud.set_text(env.ob.LINK_KEY, None)
    assert run(env.ob.group_kb(FakeBot(can_invite=False))) is None


def test_welcome_video_only_once(env):
    bot = FakeBot()
    env.crud.set_text(env.ob.VIDEO_KEY, "FID")
    run(env.ob.welcome_once(bot, 7))
    run(env.ob.welcome_once(bot, 7))
    assert len(bot.videos) == 1 and bot.videos[0][1] == "FID"
    assert "https://t.me/+auto-100555" in _urls(bot.videos[0][2])    # video ostida guruh tugmasi


def test_local_file_uploaded_and_cached(env, monkeypatch):
    f = env.tmp / "v.mp4"
    f.write_bytes(b"x")
    monkeypatch.setattr(env.ob, "LOCAL_VIDEO", f)
    bot = FakeBot()
    assert run(env.ob.send_video(bot, 1))
    assert env.crud.get_text(env.ob.VIDEO_KEY) == "FID_UPLOADED"
    run(env.ob.send_video(bot, 2))
    assert bot.videos[1][1] == "FID_UPLOADED"                 # ikkinchi safar qayta yuklanmaydi


def test_no_video_falls_back_to_group_desc(env):
    bot = FakeBot()
    run(env.ob.welcome_once(bot, 9))
    assert not bot.videos and bot.msgs and "Haydovchilar guruhi" in bot.msgs[0][1]
    bot2 = FakeBot()
    run(env.ob.welcome_once(bot2, 10, with_group=False))
    assert not bot2.msgs


def test_desc_mentions_trial_when_member_control(env):
    env.crud.set_setting("member_control", 1)
    assert "3 kun bepul" in env.ob.group_desc()
    env.crud.set_text(env.ob.DESC_KEY, "O'z matnim")
    assert env.ob.group_desc() == "O'z matnim"


def test_send_failure_does_not_raise(env):
    from aiogram.exceptions import AiogramError

    class Broken(FakeBot):
        async def send_video(self, *a, **kw):
            raise AiogramError("Failed to decode object")
    env.crud.set_text(env.ob.VIDEO_KEY, "FID")
    assert run(env.ob.send_video(Broken(), 1)) is False
    assert env.crud.get_text(env.ob.VIDEO_KEY) == "FID"        # tarmoq/dekod xatosida file_id o'chirilmaydi
