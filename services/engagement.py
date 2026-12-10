"""Haydovchini ushlab qolish: obuna tugashi eslatmasi va haftalik hisobot.

Obuna eslatmasi (har 30 daqiqada tekshiriladi):
  • tugashiga 24 soatdan kam qolganda — bir marta «⏳ ertaga tugaydi»;
  • tugagach (oxirgi 2 kun ichida) — bir marta «❌ tugadi».
  Yopiq guruh nazorati (member_control) yoqilgan va odam yopiq guruhda bo'lsa — eslatmani `membership` yuboradi,
  bu yerda takrorlanmaydi. Har eslatma (user, muddat, tur) bo'yicha bazada belgilanadi — restartda takrorlanmaydi.

Haftalik hisobot: dushanba 10:00 dan keyin, akkaunt ulagan har haydovchiga bir marta (hafta raqami bazada):
  e'loni necha marta chiqdi, yopiq guruhga nechta yo'lovchi e'loni tushdi, obuna holati, taklif qilganlari.
"""
import asyncio
import datetime
import logging
import time

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError, TelegramRetryAfter

from database import crud

log = logging.getLogger(__name__)
DAY = 86400
CHECK_EVERY_SEC = 1800
REPORT_WEEKDAY, REPORT_HOUR = 0, 10        # dushanba 10:00 (mahalliy vaqt)
WEEK_KEY = "weekly_report_week"
SEND_DELAY = 0.06


def _contact_kb():
    from handlers.common import contact_kb
    return contact_kb()


async def _send(bot: Bot, uid: int, text: str, kb=None) -> bool:
    for _ in range(2):
        try:
            await bot.send_message(uid, text, parse_mode="HTML", reply_markup=kb, disable_web_page_preview=True)
            return True
        except TelegramRetryAfter as e:
            await asyncio.sleep(e.retry_after)
        except TelegramAPIError as e:              # botni bloklagan va h.k.
            log.info("Eslatma yetmadi %s: %s", uid, e)
            return False
    return False


def _skip_for_membership(uid: int) -> bool:
    return bool(crud.get_setting("member_control")) and crud.in_closed_group(uid)


def _when(ts: float) -> str:
    return time.strftime("%d.%m %H:%M", time.localtime(ts))


async def check_subscriptions(bot: Bot, now: float | None = None) -> int:
    now = time.time() if now is None else now
    sent = 0
    ref_days = crud.get_setting("ref_bonus_days")
    hint = (f"\n\n💡 Haydovchi taklif qilsangiz, har biri uchun <b>+{ref_days} kun</b> bepul: kabinetda "
            "«👥 Haydovchi taklif qilish»." if ref_days > 0 else "")
    for row in crud.subs_ending(now, DAY):
        uid = row["user_id"]
        if row["role"] != "driver" or _skip_for_membership(uid) or not crud.notice_sent(uid, row["sub_until"], "soon"):
            continue
        text = (f"⏳ <b>Obunangiz {_when(row['sub_until'])} da tugaydi.</b>\n"
                "Shundan keyin e'lon tarqatish to'xtaydi. Uzaytirish uchun admin bilan bog'laning." + hint)
        sent += await _send(bot, uid, text, _contact_kb())
        await asyncio.sleep(SEND_DELAY)
    for row in crud.subs_ended(now, 2 * DAY):
        uid = row["user_id"]
        if row["role"] != "driver" or _skip_for_membership(uid) or not crud.notice_sent(uid, row["sub_until"], "ended"):
            continue
        text = ("❌ <b>Obunangiz tugadi</b>, e'lon tarqatish to'xtatildi.\n"
                "Davom ettirish uchun admin bilan bog'laning." + hint)
        sent += await _send(bot, uid, text, _contact_kb())
        await asyncio.sleep(SEND_DELAY)
    return sent


def weekly_text(uid: int, now: float) -> str:
    since = now - 7 * DAY
    posts = crud.count_since(f"post:{uid}", since, now)
    passengers = crud.count_since("sent", since, now)
    joined, active = crud.referral_counts(uid)
    sess = crud.get_session(uid)
    n_groups = len(crud.selected_groups(uid)) if sess else 0
    lines = [f"📊 <b>Haftalik hisobot</b> ({time.strftime('%d.%m', time.localtime(since))} – "
             f"{time.strftime('%d.%m', time.localtime(now - DAY))})", ""]
    if posts:
        lines.append(f"🚀 E'loningiz guruhlarda <b>{posts} marta</b> chiqdi ({n_groups} ta guruh tanlangan).")
    else:
        lines.append("🚀 Bu hafta e'loningiz tarqatilmadi. Kabinetda «🚀 Tarqatishni boshlash» ni bosing.")
    lines.append(f"🧍 Yopiq guruhga <b>{passengers} ta</b> yo'lovchi e'loni tushdi.")
    lines.append(f"💳 Obuna: {crud.sub_text(crud.get_user(uid), now)}")
    if joined:
        lines.append(f"👥 Siz taklif qilganlar: {joined} (akkaunt ulagan: {active}).")
    else:
        lines.append("👥 Haydovchi taklif qilsangiz — har biri uchun bepul kunlar: «👥 Haydovchi taklif qilish».")
    return "\n".join(lines)


def _week_id(now: float) -> str:
    y, w, _ = datetime.date.fromtimestamp(now).isocalendar()
    return f"{y}-W{w:02d}"


def report_due(now: float) -> bool:
    lt = time.localtime(now)
    return lt.tm_wday == REPORT_WEEKDAY and lt.tm_hour >= REPORT_HOUR and crud.get_text(WEEK_KEY) != _week_id(now)


async def weekly_reports(bot: Bot, now: float | None = None, force: bool = False) -> int:
    now = time.time() if now is None else now
    if not (force or report_due(now)):
        return 0
    crud.set_text(WEEK_KEY, _week_id(now))         # oldin belgilaymiz: restart/xatoda ikki marta ketmasin
    sent = 0
    for row in crud.all_sessions():
        uid = row["user_id"]
        user = crud.get_user(uid)
        if not user or user["is_blocked"]:
            continue
        sent += await _send(bot, uid, weekly_text(uid, now))
        await asyncio.sleep(SEND_DELAY)
    log.info("Haftalik hisobot: %d haydovchiga", sent)
    return sent


async def loop(bot: Bot):
    await asyncio.sleep(180)
    while True:
        try:
            n = await check_subscriptions(bot)
            if n:
                log.info("Obuna eslatmasi: %d", n)
            await weekly_reports(bot)
        except Exception:
            log.exception("engagement tekshiruvida xato")
        await asyncio.sleep(CHECK_EVERY_SEC)
