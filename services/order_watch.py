"""Bot orqali berilgan buyurtma: haydovchi olmasa, yo'lovchini ogohlantirish.

«Oldim» bosilganda yo'lovchiga «haydovchi oldi» xabarini `relay.connect` yuboradi (oldindan bor).
Bu modul qarama-qarshi holat uchun: `order_wait_min` (15) daqiqada hech kim olmasa, yo'lovchiga
«⏳ hozircha topilmadi» va tugmalar: «🔁 Qayta yuborish» (bir marta) / «✅ Kerak emas».

Holat xotirada (restartda yo'qoladi — buyurtmalar qisqa umrli, bu maqbul).
"""
import asyncio
import html
import logging
import time

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from database import crud

log = logging.getLogger(__name__)
# passenger_id -> {"ts", "d", "username", "full_name", "resent", "token"}
pending: dict[int, dict] = {}
_timers: dict[int, asyncio.Task] = {}


def _kb(can_resend: bool) -> InlineKeyboardMarkup:
    rows = []
    if can_resend:
        rows.append([InlineKeyboardButton(text="🔁 Qayta yuborish", callback_data="ow:resend")])
    rows.append([InlineKeyboardButton(text="✅ Kerak emas", callback_data="ow:stop")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def arm(bot: Bot, user_id: int, username, full_name, d: dict, resent: bool = False, delay: float | None = None):
    """Buyurtma yuborilgach chaqiriladi: taymer qo'yadi."""
    minutes = crud.get_setting("order_wait_min")
    if minutes <= 0:
        return
    token = time.time()
    pending[user_id] = {"ts": token, "d": dict(d), "username": username, "full_name": full_name,
                        "resent": resent, "token": token}
    old = _timers.pop(user_id, None)
    if old:
        old.cancel()
    _timers[user_id] = asyncio.create_task(_timer(bot, user_id, token, minutes * 60 if delay is None else delay))


def taken(passenger_id: int):
    """«Oldim» bosildi — ogohlantirish kerak emas."""
    pending.pop(passenger_id, None)
    t = _timers.pop(passenger_id, None)
    if t:
        t.cancel()


async def _timer(bot: Bot, user_id: int, token: float, delay: float):
    try:
        await asyncio.sleep(delay)
    except asyncio.CancelledError:
        return
    p = pending.get(user_id)
    if not p or p["token"] != token:
        return
    _timers.pop(user_id, None)
    d = p["d"]
    route = f"{html.escape(d.get('frm', ''))} → {html.escape(d.get('to', ''))}"
    text = (f"⏳ <b>Hozircha haydovchi topilmadi</b>\n📍 {route}\n\n"
            "Buyurtmangiz haydovchilar guruhida turibdi — kimdir olsa, shu yerga darhol xabar keladi.")
    text += ("\n\nQayta yuborsangiz, e'lon guruhda yana tepaga chiqadi." if not p["resent"]
             else "\n\nYo'nalishingiz bo'yicha haydovchi kam bo'lishi mumkin. Guruhlarda ham e'lon bering.")
    try:
        await bot.send_message(user_id, text, parse_mode="HTML", reply_markup=_kb(not p["resent"]))
    except TelegramAPIError as e:
        log.info("Yo'lovchiga 'topilmadi' xabari yetmadi %s: %s", user_id, e)


async def resend(bot: Bot, user_id: int) -> str:
    """«🔁 Qayta yuborish». Natija matni."""
    p = pending.get(user_id)
    if not p:
        return "Bu buyurtma yopilgan. Yangi buyurtma: /order"
    if p["resent"]:
        return "Buyurtma allaqachon qayta yuborilgan."
    import pipeline
    done = asyncio.get_running_loop().create_future()
    await pipeline.submit_order(user_id, p["username"], p["full_name"], p["d"], done)
    arm(bot, user_id, p["username"], p["full_name"], p["d"], resent=True)
    log.info("[order] qayta yuborildi user=%s", user_id)
    return "🔁 Buyurtmangiz haydovchilarga qayta yuborildi."


def stop(user_id: int):
    taken(user_id)
