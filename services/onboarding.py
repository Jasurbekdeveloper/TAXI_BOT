"""Haydovchini kutib olish: video yo'riqnoma va «👥 Haydovchilar guruhi» havolasi.

Video: admin /admin → «🎬 Yo'riqnoma va guruh» → videoni botga yuboradi, `file_id` bazada (`bot_texts`) saqlanadi —
serverga fayl ko'chirish shart emas. Zaxira: `GUIDE_VIDEO_FILE` (standart `media/haydovchi_yoriqnoma.mp4`) bo'lsa,
birinchi yuborishda yuklanib, `file_id` keshlanadi.
Video haydovchiga avtomatik BIR MARTA chiqadi (rol tanlaganda / taklif havolasi / /driver), «❓ Yordam» da doim.

Guruh havolasi: admin kiritgan havola; bo'lmasa bot asosiy yopiq guruhda o'zi doimiy taklif havolasi yaratadi
(bot u yerda admin bo'lishi kerak), yaratolmasa tugma chiqmaydi.
"""
import logging
import os
from pathlib import Path

from aiogram import Bot
from aiogram.exceptions import AiogramError, TelegramAPIError
from aiogram.types import FSInputFile, InlineKeyboardButton, InlineKeyboardMarkup

import config
from database import crud
from database.models import conn

log = logging.getLogger(__name__)
VIDEO_KEY = "guide_video_file_id"
LINK_KEY = "drivers_group_link"
AUTO_LINK_KEY = "drivers_group_auto_link"
DESC_KEY = "drivers_group_desc"
LOCAL_VIDEO = Path(os.getenv("GUIDE_VIDEO_FILE", str(Path(__file__).resolve().parent.parent / "media"
                                                     / "haydovchi_yoriqnoma.mp4")))

VIDEO_CAPTION = ("🎬 <b>Haydovchilar uchun yo'riqnoma</b> (2–3 daqiqa)\n\n"
                 "Akkauntni ulash, guruh tanlash, e'lon yozish va tarqatish — hammasi qadamma-qadam.")


def default_desc() -> str:
    text = ("👥 <b>Haydovchilar guruhi</b>\n\n"
            "Turli taksi guruhlaridan yig'ilgan <b>yo'lovchi e'lonlari</b> shu yopiq guruhga tushadi: yo'nalish, "
            "vaqt, telefon va yo'lovchiga yozish tugmasi bilan. «✅ Oldim» ni birinchi bosgan haydovchi oladi.")
    if crud.get_setting("member_control"):
        days = crud.get_setting("trial_days")
        text += (f"\n\n🎁 Birinchi kirganingizda <b>{days} kun bepul</b>, keyin obuna bilan." if days
                 else "\n\nGuruh obunachilar uchun.")
    return text


def group_desc() -> str:
    return crud.get_text(DESC_KEY) or default_desc()


async def group_link(bot: Bot) -> str | None:
    link = crud.get_text(LINK_KEY) or crud.get_text(AUTO_LINK_KEY)
    if link:
        return link
    if not config.DRIVERS_CHAT_ID:
        return None
    try:
        inv = await bot.create_chat_invite_link(config.DRIVERS_CHAT_ID, name="Bot menyusi")
    except (TelegramAPIError, AiogramError) as e:
        log.info("Haydovchilar guruhi havolasini yaratib bo'lmadi (bot admin emasmi?): %s", e)
        return None
    crud.set_text(AUTO_LINK_KEY, inv.invite_link)
    return inv.invite_link


async def group_button(bot: Bot) -> InlineKeyboardButton | None:
    link = await group_link(bot)
    return InlineKeyboardButton(text="👥 Haydovchilar guruhiga qo'shilish", url=link) if link else None


async def group_kb(bot: Bot, *rows) -> InlineKeyboardMarkup | None:
    btn = await group_button(bot)
    kb = [list(r) for r in rows] + ([[btn]] if btn else [])
    return InlineKeyboardMarkup(inline_keyboard=kb) if kb else None


def has_video() -> bool:
    return bool(crud.get_text(VIDEO_KEY)) or LOCAL_VIDEO.is_file()


def seen(user_id: int) -> bool:
    return conn().execute("SELECT 1 FROM guide_seen WHERE user_id=?", (user_id,)).fetchone() is not None


def mark_seen(user_id: int):
    conn().execute("INSERT OR IGNORE INTO guide_seen(user_id) VALUES (?)", (user_id,))


async def send_video(bot: Bot, chat_id: int) -> bool:
    """Video + ostida guruh tugmasi. Video yo'q bo'lsa False."""
    kb = await group_kb(bot)
    fid = crud.get_text(VIDEO_KEY)
    try:
        if fid:
            await bot.send_video(chat_id, fid, caption=VIDEO_CAPTION, parse_mode="HTML", reply_markup=kb,
                                 supports_streaming=True)
            return True
        if LOCAL_VIDEO.is_file():
            m = await bot.send_video(chat_id, FSInputFile(LOCAL_VIDEO), caption=VIDEO_CAPTION, parse_mode="HTML",
                                     reply_markup=kb, supports_streaming=True, width=1080, height=1920)
            if m.video:
                crud.set_text(VIDEO_KEY, m.video.file_id)
            return True
    except (TelegramAPIError, AiogramError, OSError) as e:      # yuborilmasa ham asosiy oqim buzilmasin
        log.warning("Yo'riqnoma video yuborilmadi: %s", e)
        if fid and isinstance(e, TelegramAPIError) and "file" in str(e).lower():       # file_id eskirgan/boshqa bot — keyingi safar lokal fayldan
            crud.set_text(VIDEO_KEY, None)
    return False


async def welcome_once(bot: Bot, user_id: int, with_group: bool = True):
    """Yangi haydovchiga birinchi marta: video (bo'lsa). Video bo'lmasa — guruh tavsifi (with_group bo'lsa)."""
    if seen(user_id):
        return
    mark_seen(user_id)
    if not await send_video(bot, user_id) and with_group:
        kb = await group_kb(bot)
        if kb:
            try:
                await bot.send_message(user_id, group_desc(), parse_mode="HTML", reply_markup=kb)
            except (TelegramAPIError, AiogramError) as e:
                log.info("Guruh tavsifi yuborilmadi %s: %s", user_id, e)
