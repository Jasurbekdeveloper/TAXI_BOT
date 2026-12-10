"""Rassilka e'loni ostidagi qisqa reklama qatori (footer).

E'lon haydovchining shaxsiy akkauntidan ketadi, shuning uchun ehtiyotkorlik bilan:
  • bitta qisqa qator, standart holatda havolasiz — faqat @bot (ko'p guruhlarda havola taqiqlangan);
  • har `ad_footer_every`-siklda (standart 3), har safar emas;
  • haydovchi kabinetda o'chira oladi (`footer_optout`);
  • guruh footerli postni o'chirib yuborsa — shu haydovchi uchun o'sha guruhga footer endi qo'shilmaydi.
Matn admin paneldan o'zgaradi: `{bot}` → @bot_username, `{ref}` → haydovchining taklif havolasi.
"""
import logging

from database import crud
from services import referral

log = logging.getLogger(__name__)
TEXT_KEY = "ad_footer_text"
DEFAULT_TEXT = "🚕 Yo'lovchi topish va e'lon tarqatish: @{bot}"
MAX_LEN = 4096


def template() -> str:
    return crud.get_text(TEXT_KEY, DEFAULT_TEXT)


def render(bot_username: str | None, uid: int) -> str | None:
    tpl = template().strip()
    if not tpl or (("{bot}" in tpl or "{ref}" in tpl) and not bot_username):
        return None
    return tpl.replace("{bot}", bot_username or "").replace("{ref}", referral.link(bot_username or "", uid))


def round_has_footer(uid: int, round_no: int) -> bool:
    """Shu sikl footerli bo'ladimi (guruhdan qat'i nazar). round_no — bugungi sikl raqami, 1 dan."""
    if not crud.get_setting("ad_footer_on") or crud.footer_optout(uid):
        return False
    every = max(1, crud.get_setting("ad_footer_every"))
    return (max(1, round_no) - 1) % every == 0


def apply(text: str, footer: str | None) -> str:
    if not footer or len(text) + len(footer) + 2 > MAX_LEN:
        return text
    return f"{text}\n\n{footer}"


def is_blocked(uid: int, cid: int) -> bool:
    row = crud.footer_post(uid, cid)
    return bool(row and row["blocked"])


async def check_previous(client, uid: int, cid: int) -> bool:
    """Oldingi footerli post guruhda hali bormi? O'chirilgan bo'lsa — guruh reklamani yoqtirmaydi, bloklaymiz.
    Eski postni o'zimiz o'chirishimizdan OLDIN chaqiriladi. True = hozir bloklandi."""
    row = crud.footer_post(uid, cid)
    if not row or row["blocked"] or not row["msg_id"]:
        return False
    try:
        m = await client.get_messages(cid, ids=row["msg_id"])
    except Exception as e:                       # tarmoq/huquq — bilmaymiz, tegmaymiz
        log.info("Footer tekshiruvi o'tkazildi user=%s guruh=%s: %s", uid, cid, type(e).__name__)
        return False
    if m is None or type(m).__name__ == "MessageEmpty":
        crud.block_footer(uid, cid)
        log.info("Footerli e'lon o'chirilgan: user=%s guruh=%s — bu guruhga footer qo'shilmaydi", uid, cid)
        return True
    return False
