"""Foydalanuvchi botga qayerdan kelgan: har reklama joyi uchun alohida havola.

Havola: t.me/<bot>?start=src_<nom>  (nom: lotin harf, raqam, _ yoki -, 32 belgigacha), masalan
  src_qr_stiker, src_termiz_guruh, src_video, src_instagram.
Faqat botda YANGI odam uchun bir marta yoziladi (`TrackUsers` → `is_new_user`). Boshqa kirishlar ham sanaladi:
  ref_<id> → "ref" (taklif), order → "order", driver → "driver", parametrsiz → "direct".
`src_` bilan kelgan odam oddiy /start ko'radi (rol tanlash).
"""
import re

from database import crud

PREFIX = "src_"
_NAME = re.compile(r"[A-Za-z0-9_-]{1,32}")


def name_of(args: str | None) -> str:
    if not args:
        return "direct"
    if args.startswith(PREFIX):
        tail = args[len(PREFIX):]
        return tail.lower() if _NAME.fullmatch(tail) else "other"
    if args.startswith("ref_"):
        return "ref"
    if args in ("order", "driver"):
        return args
    return "other"


def record(user_id: int, args: str | None):
    crud.set_source(user_id, name_of(args))


def link(bot_username: str, name: str) -> str:
    return f"https://t.me/{bot_username}?start={PREFIX}{name}"
