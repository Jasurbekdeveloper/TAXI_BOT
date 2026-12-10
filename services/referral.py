"""Taklif (referal) tizimi va yangi haydovchi bonusi.

Havola: t.me/<bot>?start=ref_<taklif qiluvchi user_id>.
1. /start ref_X — faqat botda YANGI odam uchun yoziladi (birinchi taklif qiluvchi qoladi, o'zini taklif qilolmaydi,
   X haydovchi bo'lishi shart). Botni oldin ochgan odamga Telegram baribir payload'ni beradi, lekin u hisoblanmaydi.
2. Akkaunt ulanganda (`on_connected`):
   - yangi haydovchiga `welcome_days` (7) kun bepul rassilka — bir marta, bot foydalanuvchisi VA Telegram akkaunt
     bo'yicha (bitta TG akkauntni turli botdagi profillarga ulab bonus yig'ib bo'lmaydi);
   - uni taklif qilgan haydovchiga `ref_bonus_days` (7) kun — faqat shu akkaunt bonusni birinchi marta olayotgan
     bo'lsa va u taklif qiluvchining o'z akkaunti bo'lmasa.
"""
import html
import logging

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError

from database import crud

log = logging.getLogger(__name__)
PREFIX = "ref_"


def parse(arg: str | None) -> int | None:
    if not arg or not arg.startswith(PREFIX):
        return None
    tail = arg[len(PREFIX):]
    return int(tail) if tail.isdigit() else None


def link(bot_username: str, user_id: int) -> str:
    return f"https://t.me/{bot_username}?start={PREFIX}{user_id}"


def share_url(bot_username: str, user_id: int) -> str:
    """Telegram «Ulashish» oynasini ochadi: do'stini tanlab, havolani bir bosishda yuboradi."""
    from urllib.parse import quote
    text = "🚕 Yo'lovchi e'lonlari shu botda yig'iladi. Akkauntingizni ulasangiz 7 kun bepul rassilka!"
    return f"https://t.me/share/url?url={quote(link(bot_username, user_id))}&text={quote(text)}"


def register(invitee: int, arg: str | None, is_new: bool) -> int | None:
    """/start ref_X. Yozilgan bo'lsa taklif qiluvchi ID sini qaytaradi."""
    referrer = parse(arg)
    if referrer is None or not is_new or referrer == invitee:
        return None
    row = crud.get_user(referrer)
    if row is None or row["role"] != "driver":
        return None
    if crud.add_referral(invitee, referrer):
        log.info("Taklif: %s -> %s", referrer, invitee)
        return referrer
    return None


def stats_line(user_id: int) -> str:
    joined, active = crud.referral_counts(user_id)
    return f"Siz taklif qilganlar: {joined} · akkaunt ulaganlar: {active}"


async def on_connected(bot: Bot, user_id: int) -> str | None:
    """Akkaunt ulangandan keyin. Yangi haydovchiga ko'rsatiladigan bonus matnini qaytaradi (yoki None)."""
    sess = crud.get_session(user_id)
    tg_id = sess["tg_user_id"] if sess else None
    if crud.welcome_used(user_id, tg_id):
        return None
    crud.use_welcome(user_id, tg_id)
    note = None
    user = crud.get_user(user_id)
    days = crud.get_setting("welcome_days")
    if days > 0 and not (user and user["sub_unlimited"]):
        crud.add_subscription(user_id, days)
        note = f"🎁 Sizga <b>{days} kun bepul rassilka</b> ochildi! Tugagach davom ettirish uchun admin bilan bog'laning."
        log.info("Yangi haydovchi bonusi: %s (+%d kun)", user_id, days)
    await _reward_referrer(bot, user_id, tg_id)
    return note


async def _reward_referrer(bot: Bot, invitee: int, tg_id: int | None):
    ref = crud.get_referral(invitee)
    if ref is None or ref["rewarded_at"] is not None:
        return
    referrer = ref["referrer"]
    own = crud.get_session(referrer)
    if tg_id is not None and (tg_id == referrer or (own and own["tg_user_id"] == tg_id)):
        log.warning("Taklif bonusi berilmadi: %s o'z akkauntini ulagan (%s)", referrer, invitee)
        return
    if not crud.mark_referral_rewarded(invitee):
        return
    days = crud.get_setting("ref_bonus_days")
    row = crud.get_user(referrer)
    if days <= 0 or row is None:
        return
    if not row["sub_unlimited"]:
        crud.add_subscription(referrer, days)
    inv = crud.get_user(invitee)
    name = html.escape((inv["full_name"] if inv else None) or str(invitee))
    joined, active = crud.referral_counts(referrer)
    text = (f"🎉 Siz taklif qilgan haydovchi <b>{name}</b> akkauntini uladi!\n"
            + ("" if row["sub_unlimited"] else f"Sizga <b>+{days} kun</b> obuna qo'shildi: {crud.sub_text(crud.get_user(referrer))}\n")
            + f"\nJami: {active} ta haydovchi qo'shildi ({joined} ta havola orqali kirdi).")
    try:
        await bot.send_message(referrer, text, parse_mode="HTML")
    except TelegramAPIError as e:
        log.info("Taklif qiluvchiga xabar yetmadi %s: %s", referrer, e)
