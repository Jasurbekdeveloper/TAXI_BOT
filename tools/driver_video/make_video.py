"""Haydovchilar uchun yo'riqnoma video (1080x1920, 30 fps) — kadrma-kadr PIL bilan chiziladi, ffmpeg bilan MP4.

Ishga tushirish: vv/Scripts/python video/make_video.py [chiqish.mp4] [--preview SONIYA ...]
"""
import math
import sys
from dataclasses import dataclass, field

from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H, FPS = 1080, 1920, 30
FONTS = "C:/Windows/Fonts/"
_fc: dict = {}


def font(name: str, size: int):
    k = (name, size)
    if k not in _fc:
        _fc[k] = ImageFont.truetype(FONTS + name, size)
    return _fc[k]


REG, SEMI, BOLD, LIGHT, EMO = "segoeui.ttf", "seguisb.ttf", "segoeuib.ttf", "segoeuil.ttf", "seguiemj.ttf"

# ---------- ranglar ----------
NAVY = (14, 24, 41)
NAVY2 = (24, 40, 66)
YELLOW = (255, 197, 49)
WHITE = (255, 255, 255)
TEXT = (20, 24, 31)
MUTED = (120, 132, 148)
BUBBLE_OUT = (225, 255, 199)
LINK = (36, 129, 204)
BTN = (88, 124, 84)
GREEN = (52, 168, 83)


def ease(p):
    p = max(0.0, min(1.0, p))
    return 1 - (1 - p) ** 3


def ease_io(p):
    p = max(0.0, min(1.0, p))
    return 4 * p ** 3 if p < .5 else 1 - (-2 * p + 2) ** 3 / 2


# ---------- emoji + matn ----------
def is_emoji(ch: str) -> bool:
    o = ord(ch)
    return (o >= 0x1F000 or 0x2600 <= o <= 0x27BF or o in (0x2B05, 0x2B06, 0x2B07, 0x2B50, 0x2B1B, 0x2B1C, 0x23F1, 0x23F0,
                                                             0x23F3, 0x231B, 0x203C, 0x2049, 0x2139, 0x2934))


def runs(s: str):
    """Matnni (bo'lak, emoji?) ga ajratadi. FE0F/ZWJ tashlanadi."""
    out, buf = [], ""
    for ch in s.replace("\ufe0f", "").replace("\u200d", ""):
        if is_emoji(ch):
            if buf:
                out.append((buf, False))
                buf = ""
            out.append((ch, True))
        else:
            buf += ch
    if buf:
        out.append((buf, False))
    return out


def text_w(s: str, f, size: int) -> float:
    w = 0.0
    for chunk, emo in runs(s):
        w += size * 1.32 if emo else f.getlength(chunk)
    return w


def draw_text(d: ImageDraw.ImageDraw, im: Image.Image, x, y, s, f, size, fill):
    """Bir qator: oddiy matn + rangli emoji. y — qator tepasi."""
    for chunk, emo in runs(s):
        if emo:
            ef = font(EMO, int(size * 1.0))
            d.text((x + size * 0.06, y + size * 0.06), chunk, font=ef, embedded_color=True)
            x += size * 1.32
        else:
            d.text((x, y), chunk, font=f, fill=fill)
            x += f.getlength(chunk)
    return x


def parse_rich(s: str):
    """**qalin** belgilari bo'yicha (so'z, qalin) ro'yxati, satrlar bo'yicha."""
    lines = []
    for raw in s.split("\n"):
        words, bold = [], False
        parts = raw.split("**")
        for i, part in enumerate(parts):
            b = i % 2 == 1
            for j, wd in enumerate(part.split(" ")):
                if j > 0:
                    words.append((" ", b))
                if wd:
                    words.append((wd, b))
        lines.append(words)
    return lines


def wrap_rich(s: str, size: int, maxw: int, reg=REG, bold=SEMI):
    """Qatorlarga bo'ladi: [[(bo'lak, qalin), ...], ...]."""
    out = []
    for words in parse_rich(s):
        line, w = [], 0.0
        for wd, b in words:
            f = font(bold if b else reg, size)
            ww = text_w(wd, f, size)
            if wd == " " and not line:
                continue
            if w + ww > maxw and line and wd != " ":
                while line and line[-1][0] == " ":
                    w -= text_w(" ", font(reg, size), size)
                    line.pop()
                out.append(line)
                line, w = [], 0.0
            line.append((wd, b))
            w += ww
        out.append(line)
    return out


def rich_size(lines, size, lh, reg=REG, bold=SEMI):
    w = 0
    for ln in lines:
        w = max(w, sum(text_w(t, font(bold if b else reg, size), size) for t, b in ln))
    return w, len(lines) * lh


def draw_rich(d, im, x, y, lines, size, lh, fill, reg=REG, bold=SEMI, center_w=None):
    for i, ln in enumerate(lines):
        xx = x
        if center_w is not None:
            lw = sum(text_w(t, font(bold if b else reg, size), size) for t, b in ln)
            xx = x + (center_w - lw) / 2
        for t, b in ln:
            xx = draw_text(d, im, xx, y + i * lh, t, font(bold if b else reg, size), size, fill)


# ---------- ssenariy modeli ----------
@dataclass
class Msg:
    id: int
    side: str            # bot | user | group
    text: str
    t: float
    buttons: list = field(default_factory=list)       # [[label, ...], ...]
    edits: list = field(default_factory=list)         # [(t, text|None, buttons|None)]
    author: str = ""


@dataclass
class Scene:
    step: str
    title: str
    sub: str
    dur: float = 0.0
    header: tuple = ("Taksi bot", "bot")
    kind: str = "chat"                                # chat | intro | tips | outro
    msgs: list = field(default_factory=list)
    kbs: list = field(default_factory=list)           # [(t, rows|None)]
    taps: list = field(default_factory=list)          # [(t, label)]
    typing: list = field(default_factory=list)        # [(t0, t1, text)]
    notes: list = field(default_factory=list)         # [(t, title, text)]
    bot_typing: list = field(default_factory=list)    # [(t0, t1)]
    items: list = field(default_factory=list)         # tips/intro uchun
    gap: float = 1.0
    _t: float = 0.0
    _id: int = 0

    # --- quruvchi ---
    def wait(self, s):
        self._t += s
        return self

    def bot(self, text, buttons=None, pause=1.6, think=0.7):
        if think:
            self.bot_typing.append((self._t, self._t + think))
            self._t += think
        self._id += 1
        self.msgs.append(Msg(self._id, "bot", text, self._t, buttons or []))
        self._t += pause
        return self._id

    def group(self, author, text, pause=2.0):
        self._id += 1
        self.msgs.append(Msg(self._id, "group", text, self._t, [], author=author))
        self._t += pause
        return self._id

    def user(self, text, pause=1.0):
        self._id += 1
        self.msgs.append(Msg(self._id, "user", text, self._t))
        self._t += pause
        return self._id

    def type(self, text, speed=14, pause=0.5):
        d = max(0.6, len(text) / speed)
        self.typing.append((self._t, self._t + d, text))
        self._t += d + 0.25
        return self.user(text, pause)

    def tap(self, label, pause=0.7):
        self.taps.append((self._t, label))
        self._t += pause
        return self

    def kb(self, rows):
        self.kbs.append((self._t, rows))
        return self

    def edit(self, mid, text=None, buttons=None, pause=0.6):
        for m in self.msgs:
            if m.id == mid:
                m.edits.append((self._t, text, buttons))
        self._t += pause
        return self

    def note(self, title, text, dur=3.2):
        self.notes.append((self._t, title, text, dur))
        return self

    def end(self, tail=2.2):
        self.dur = self._t + tail
        return self


def stretch(sc: Scene, f: float):
    sc.msgs = sc.msgs
    for m in sc.msgs:
        m.t *= f
        m.edits = [(t * f, a, b) for t, a, b in m.edits]
    sc.kbs = [(t * f, r) for t, r in sc.kbs]
    sc.taps = [(t * f, l) for t, l in sc.taps]
    sc.typing = [(a * f, b * f, x) for a, b, x in sc.typing]
    sc.notes = [(t * f, a, b, d) for t, a, b, d in sc.notes]
    sc.bot_typing = [(a * f, b * f) for a, b in sc.bot_typing]
    sc.dur *= f


def sound_events(sc: Scene, t0: float):
    ev = []
    for m in sc.msgs:
        if m.side == "user":
            ev.append((t0 + m.t, "send"))
        elif "✅ Akkaunt ulandi" in m.text or "🎉" in m.text:
            ev.append((t0 + m.t, "success"))
        else:
            ev.append((t0 + m.t, "pop"))
    ev += [(t0 + t, "tap") for t, _ in sc.taps]
    ev += [(t0 + t, "chime") for t, *_ in sc.notes]
    if sc.kind in ("tips", "outro"):
        ev += [(t0 + 0.8 + i * sc.gap, "pop") for i in range(len(sc.items))]
    if sc.kind == "intro":
        ev += [(t0 + 2.4 + i * 0.45, "pop") for i in range(len(sc.items))]
    return ev


# ---------- fon (Telegram uslubidagi naqshli devor qog'oz) ----------
TOP = 360                 # yuqoridagi ko'rsatma paneli
HEADER = 128
INPUT = 112


def make_wallpaper():
    im = Image.new("RGB", (W, H - TOP), (198, 222, 178))
    px = im.load()
    for y in range(im.height):
        for x in range(0, im.width, 4):
            k = (x / W) * 0.5 + (y / im.height) * 0.5
            c = (int(205 - 30 * k), int(226 - 18 * k), int(178 - 25 * k))
            for i in range(4):
                if x + i < im.width:
                    px[x + i, y] = c
    d = ImageDraw.Draw(im, "RGBA")
    icons = "🚕🚗📍🛣🗺⛽🧳📞🕕💺"
    ef = font(EMO, 46)
    layer = Image.new("RGBA", im.size, (0, 0, 0, 0))
    ld = ImageDraw.Draw(layer)
    k = 0
    for gy in range(-40, im.height, 150):
        for gx in range(-20 + (75 if (gy // 150) % 2 else 0), W, 150):
            ld.text((gx, gy), icons[k % len(icons)], font=ef, embedded_color=True)
            k += 1
    gray = layer.convert("LA").convert("RGBA")
    a = gray.split()[3].point(lambda v: int(v * 0.10))
    tint = Image.new("RGBA", im.size, (60, 90, 50, 0))
    tint.putalpha(a)
    im = Image.alpha_composite(im.convert("RGBA"), tint).convert("RGB")
    return im


WALL = None
QR = None


def rounded(d, box, r, fill, outline=None, width=1):
    d.rounded_rectangle(box, r, fill=fill, outline=outline, width=width)


def shadow_box(im, box, r, alpha=40, blur=10, off=4):
    x0, y0, x1, y1 = [int(v) for v in box]
    pad = blur * 3
    sh = Image.new("RGBA", (x1 - x0 + pad * 2, y1 - y0 + pad * 2), (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle((pad, pad, pad + x1 - x0, pad + y1 - y0), r, fill=(0, 0, 0, alpha))
    sh = sh.filter(ImageFilter.GaussianBlur(blur))
    im.alpha_composite(sh, (x0 - pad, y0 - pad + off)) if im.mode == "RGBA" else im.paste(sh, (x0 - pad, y0 - pad + off), sh)


# ---------- yuqori panel ----------
def draw_top(im, d, sc: Scene, t, step_idx, n_steps):
    for y in range(TOP):
        k = y / TOP
        d.line([(0, y), (W, y)], fill=(int(NAVY[0] + (NAVY2[0] - NAVY[0]) * k), int(NAVY[1] + (NAVY2[1] - NAVY[1]) * k),
                                       int(NAVY[2] + (NAVY2[2] - NAVY[2]) * k)))
    a = ease(t / 0.6)
    dx = int((1 - a) * 40)
    # qadam belgisi
    if sc.step:
        f = font(BOLD, 34)
        tw = f.getlength(sc.step)
        rounded(d, (60 - dx, 48, 60 - dx + tw + 44, 104), 28, YELLOW)
        d.text((82 - dx, 53), sc.step, font=f, fill=NAVY)
    lines = wrap_rich(sc.title, 60, W - 120, reg=BOLD, bold=BOLD)
    draw_rich(d, im, 60 - dx, 124, lines, 60, 76, WHITE, reg=BOLD, bold=BOLD)
    sub_y = 124 + len(lines) * 76 + 8
    sl = wrap_rich(sc.sub, 36, W - 120, reg=REG, bold=BOLD)
    draw_rich(d, im, 60 - dx, sub_y, sl, 36, 48, (196, 208, 226), reg=REG, bold=BOLD)
    # jarayon nuqtalari
    if step_idx is not None:
        gap = 46
        x0 = W - 60 - (n_steps - 1) * gap
        for i in range(n_steps):
            c = YELLOW if i <= step_idx else (70, 88, 116)
            r = 11 if i == step_idx else 8
            d.ellipse((x0 + i * gap - r, 76 - r, x0 + i * gap + r, 76 + r), fill=c)


# ---------- chat ----------
BMAX = 780
FS, LH = 37, 50


def bubble_layout(m: Msg, text, buttons):
    size = FS
    lines = wrap_rich(text, size, BMAX - 56)
    tw, th = rich_size(lines, size, LH)
    extra = 0
    if m.side == "group":
        extra = 48
        tw = max(tw, text_w(m.author, font(SEMI, 32), 32))
    bw = max(tw + 56, 200)
    bh = th + 40 + extra
    last_w = sum(text_w(t_, font(SEMI if b_ else REG, size), size) for t_, b_ in lines[-1]) if lines else 0
    tm_w = 150 if m.side == "user" else 100
    if last_w + tm_w > bw - 56:
        if tw + tm_w + 56 <= BMAX and len(lines) == 1:
            bw = tw + tm_w + 56
        else:
            bh += 30
    btn_h = 0
    if buttons:
        bw = max(bw, min(BMAX, 560)) if m.side == "bot" else bw
        btn_h = len(buttons) * 92 + 6
    return lines, bw, bh, btn_h


def state_of(m: Msg, t):
    text, buttons = m.text, m.buttons
    changed = None
    for et, ntext, nbtn in m.edits:
        if t >= et:
            text = ntext if ntext is not None else text
            buttons = nbtn if nbtn is not None else buttons
            changed = et
    return text, buttons, changed


def kb_at(sc: Scene, t):
    rows = None
    for kt, r in sc.kbs:
        if t >= kt:
            rows = r
    return rows


def draw_chat(im, d, sc: Scene, t):
    im.paste(WALL, (0, TOP))
    rows = kb_at(sc, t)
    kb_h = (len(rows) * 104 + 24) if rows else 0
    chat_top = TOP + HEADER
    chat_bot = H - INPUT - kb_h
    # xabarlar balandligi (eng pastdan yuqoriga)
    vis = [m for m in sc.msgs if t >= m.t]
    lay = []
    for m in vis:
        text, buttons, changed = state_of(m, t)
        lines, bw, bh, btn_h = bubble_layout(m, text, buttons)
        p = ease((t - m.t) / 0.35)
        lay.append((m, text, buttons, changed, lines, bw, bh, btn_h, p))
    total = sum((bh + btn_h + 22) for (_, _, _, _, _, _, bh, btn_h, p) in lay)
    shift = sum((bh + btn_h + 22) * (1 - p) for (_, _, _, _, _, _, bh, btn_h, p) in lay)
    y = chat_bot - 20 - total + shift
    buttons_rects = {}
    for (m, text, buttons, changed, lines, bw, bh, btn_h, p) in lay:
        if y + (bh + btn_h) < chat_top - 50:
            y += (bh + btn_h + 22)
            continue
        slide = 0
        if m.side == "user":
            x0 = W - 36 - bw
            col = BUBBLE_OUT
        else:
            x0 = 36
            col = WHITE
        yy = y + slide
        box = (x0, yy, x0 + bw, yy + bh)
        shadow_box(im, box, 30, alpha=int(28 * p), blur=6, off=3)
        rounded(d, box, 30, col)
        ty = yy + 18
        if m.side == "group":
            d.text((x0 + 28, ty), m.author, font=font(SEMI, 32), fill=(214, 110, 46))
            ty += 48
        flash = changed is not None and t - changed < 0.5
        if flash:
            rounded(d, box, 30, (255, 248, 214))
            if m.side == "group":
                d.text((x0 + 28, yy + 18), m.author, font=font(SEMI, 32), fill=(214, 110, 46))
        draw_rich(d, im, x0 + 28, ty, lines, FS, LH, TEXT)
        # vaqt
        tm = "18:0" + str(m.id % 10)
        tc = (104, 166, 96) if m.side == "user" else (160, 168, 176)
        tx = x0 + bw - 28 - font(REG, 24).getlength(tm) - (44 if m.side == "user" else 0)
        d.text((tx, yy + bh - 38), tm, font=font(REG, 24), fill=tc)
        if m.side == "user":
            d.text((x0 + bw - 66, yy + bh - 40), "✓✓", font=font("seguisym.ttf", 24), fill=tc)
        # inline tugmalar
        if buttons:
            by = yy + bh + 8
            for row in buttons:
                n = len(row)
                gw = (bw - 8 * (n - 1)) / n
                for i, lab in enumerate(row):
                    bx = x0 + i * (gw + 8)
                    r = (bx, by, bx + gw, by + 82)
                    rounded(d, r, 22, BTN)
                    f = font(SEMI, 31)
                    lw = text_w(lab, f, 31)
                    lab2 = lab
                    while lw > gw - 30 and len(lab2) > 4:
                        lab2 = lab2[:-2] + "…"
                        lw = text_w(lab2, f, 31)
                    draw_text(d, im, bx + (gw - lw) / 2, by + 20, lab2, f, 31, WHITE)
                    buttons_rects[lab] = r
                by += 90
        y += (bh + btn_h + 22)
    # bot yozmoqda...
    for a, b in sc.bot_typing:
        if a <= t < b:
            yy = chat_bot - 20 - 80 if not lay else min(chat_bot - 96, y + 4)
            yy = chat_bot - 96
            rounded(d, (36, yy, 196, yy + 76), 30, WHITE)
            for i in range(3):
                ph = (t * 6 - i * 0.8)
                r = 9 + 3 * max(0, math.sin(ph))
                cx = 80 + i * 36
                d.ellipse((cx - r, yy + 38 - r, cx + r, yy + 38 + r), fill=(150, 160, 170))
    # header
    d.rectangle((0, TOP, W, TOP + HEADER), fill=WHITE)
    d.line((0, TOP + HEADER, W, TOP + HEADER), fill=(225, 228, 232), width=2)
    d.text((34, TOP + 34), "←", font=font(REG, 50), fill=(120, 130, 140))
    cx, cy = 150, TOP + HEADER // 2
    av = YELLOW if sc.header[1] == "bot" else (99, 170, 232)
    d.ellipse((cx - 44, cy - 44, cx + 44, cy + 44), fill=av)
    d.text((cx - 28, cy - 30), "🚕" if sc.header[1] == "bot" else "👥", font=font(EMO, 48), embedded_color=True)
    d.text((216, TOP + 22), sc.header[0], font=font(SEMI, 38), fill=TEXT)
    status = "bot" if sc.header[1] == "bot" else sc.header[1]
    for a, b in sc.bot_typing:
        if a <= t < b:
            status = "yozmoqda..."
    d.text((216, TOP + 70), status, font=font(REG, 30), fill=LINK if status == "yozmoqda..." else MUTED)
    # input
    iy = H - INPUT - kb_h
    d.rectangle((0, iy, W, iy + INPUT), fill=WHITE)
    d.line((0, iy, W, iy), fill=(225, 228, 232), width=2)
    typed = None
    for a, b, txt in sc.typing:
        if a <= t < b + 0.25:
            n = int(len(txt) * min(1, (t - a) / max(0.01, b - a)))
            typed = txt[:n]
    d.text((36, iy + 30), "😊", font=font(EMO, 44), embedded_color=True)
    if typed:
        f = font(REG, 38)
        s = typed
        while text_w(s, f, 38) > W - 260:
            s = s[1:]
        xe = draw_text(d, im, 110, iy + 30, s, f, 38, TEXT)
        if int(t * 2.5) % 2 == 0:
            d.line((xe + 4, iy + 34, xe + 4, iy + 82), fill=LINK, width=3)
        d.ellipse((W - 96, iy + 18, W - 20, iy + 94), fill=LINK)
        d.polygon([(W - 72, iy + 38), (W - 36, iy + 56), (W - 72, iy + 74), (W - 66, iy + 56)], fill=WHITE)
    else:
        d.text((110, iy + 30), "Xabar", font=font(REG, 38), fill=(165, 172, 180))
        d.text((W - 90, iy + 26), "🎤", font=font(EMO, 44), embedded_color=True)
    # reply klaviatura
    if rows:
        ky = H - kb_h
        d.rectangle((0, ky, W, H), fill=(232, 235, 239))
        yy = ky + 14
        for row in rows:
            n = len(row)
            gw = (W - 24 - 10 * (n - 1)) / n
            for i, lab in enumerate(row):
                bx = 12 + i * (gw + 10)
                r = (bx, yy, bx + gw, yy + 92)
                shadow_box(im, r, 16, alpha=30, blur=2, off=2)
                rounded(d, r, 16, WHITE)
                f = font(REG, 33)
                lw = text_w(lab, f, 33)
                draw_text(d, im, bx + (gw - lw) / 2, yy + 22, lab, f, 33, TEXT)
                buttons_rects.setdefault(lab, r)
                buttons_rects["kb:" + lab] = r
            yy += 104
    # bildirishnoma (Telegram kodi)
    for nt, title, text, dur in sc.notes:
        if nt <= t < nt + dur:
            p = ease((t - nt) / 0.4) * (1 - ease((t - nt - dur + 0.4) / 0.4))
            ny = TOP + 20 - int((1 - p) * 220)
            box = (30, ny, W - 30, ny + 170)
            shadow_box(im, box, 34, alpha=70, blur=14, off=6)
            rounded(d, box, 34, (250, 251, 252))
            d.ellipse((60, ny + 30, 140, ny + 110), fill=(42, 158, 217))
            d.text((78, ny + 44), "✈", font=font(EMO, 44), embedded_color=True)
            d.text((170, ny + 26), title, font=font(SEMI, 36), fill=TEXT)
            draw_text(d, im, 170, ny + 76, text, font(REG, 34), 34, (60, 66, 76))
    # bosish animatsiyasi
    for tt, lab in sc.taps:
        if tt - 0.45 <= t < tt + 0.55:
            r = buttons_rects.get("kb:" + lab) or buttons_rects.get(lab)
            if not r:
                continue
            cx, cy = (r[0] + r[2]) / 2, (r[1] + r[3]) / 2
            if t >= tt:
                p = (t - tt) / 0.55
                rad = 30 + 90 * ease(p)
                ov = Image.new("RGBA", im.size, (0, 0, 0, 0))
                od = ImageDraw.Draw(ov)
                od.rounded_rectangle(r, 18, fill=(255, 197, 49, int(120 * (1 - p))))
                od.ellipse((cx - rad, cy - rad, cx + rad, cy + rad), outline=(255, 197, 49, int(255 * (1 - p))),
                           width=8)
                im.alpha_composite(ov)
            # barmoq
            p = ease((t - tt + 0.45) / 0.45)
            fx = cx + 20 + (1 - p) * 120
            fy = cy + 10 + (1 - p) * 160
            press = 6 if t >= tt and t < tt + 0.2 else 0
            d.text((fx, fy + press), "👆", font=font(EMO, 84), embedded_color=True)


# ---------- maxsus sahnalar ----------
def draw_intro(im, d, sc, t):
    for y in range(H):
        k = y / H
        d.line([(0, y), (W, y)], fill=(int(14 + 14 * k), int(24 + 22 * k), int(41 + 34 * k)))
    # yo'l chiziqlari
    off = (t * 600) % 240
    for i in range(-1, 10):
        yy = 1340 + i * 0
    road_y = 1330
    d.rectangle((0, road_y, W, road_y + 170), fill=(38, 46, 58))
    for i in range(-1, 6):
        x = i * 240 - off
        d.rectangle((x, road_y + 78, x + 130, road_y + 92), fill=YELLOW)
    # taksi kirib keladi
    p = ease(t / 1.4)
    tx = -300 + p * (W / 2 + 150)
    bounce = math.sin(t * 14) * 4 if t > 1.4 else 0
    d.text((tx - 130, road_y - 190 + bounce), "🚕", font=font(EMO, 250), embedded_color=True)
    # sarlavha
    a = ease((t - 0.8) / 0.8)
    y0 = 300 + (1 - a) * 60
    f = font(BOLD, 96)
    for i, s in enumerate(("Taksi bot", "Haydovchilar uchun")):
        ff = f if i == 0 else font(BOLD, 64)
        col = YELLOW if i == 0 else WHITE
        w_ = ff.getlength(s)
        if a > 0:
            d.text(((W - w_) / 2, y0 + i * 120), s, font=ff, fill=col)
    a2 = ease((t - 1.6) / 0.7)
    if a2 > 0:
        s = "yo'riqnoma · 7 qadam · 2 daqiqa"
        ff = font(REG, 42)
        d.text(((W - ff.getlength(s)) / 2, 560 + (1 - a2) * 30), s, font=ff, fill=(180, 196, 220))
    # chiplar
    chips = sc.items
    for i, s in enumerate(chips):
        a3 = ease((t - 2.4 - i * 0.45) / 0.5)
        if a3 <= 0:
            continue
        ff = font(SEMI, 40)
        w_ = text_w(s, ff, 40) + 70
        x = (W - w_) / 2
        y = 700 + i * 112 + (1 - a3) * 40
        rounded(d, (x, y, x + w_, y + 88), 44, (34, 54, 86))
        draw_text(d, im, x + 35, y + 18, s, ff, 40, WHITE)
    a4 = ease((t - 4.6) / 0.6)
    if a4 > 0:
        s = "@taksi_surxandaryo_tashkentbot"
        ff = font(SEMI, 46)
        w_ = ff.getlength(s) + 80
        x = (W - w_) / 2
        y = 1600 + (1 - a4) * 40
        rounded(d, (x, y, x + w_, y + 100), 50, YELLOW)
        d.text((x + 40, y + 20), s, font=ff, fill=NAVY)


def draw_cards(im, d, sc, t, title_col=YELLOW):
    for y in range(H):
        k = y / H
        d.line([(0, y), (W, y)], fill=(int(14 + 12 * k), int(24 + 18 * k), int(41 + 30 * k)))
    a = ease(t / 0.6)
    if sc.step:
        f = font(BOLD, 34)
        tw = f.getlength(sc.step)
        rounded(d, (60, 150, 60 + tw + 44, 206), 28, YELLOW)
        d.text((82, 155), sc.step, font=f, fill=NAVY)
    lines = wrap_rich(sc.title, 72, W - 120, reg=BOLD, bold=BOLD)
    draw_rich(d, im, 60 + (1 - a) * -40, 240, lines, 72, 90, WHITE, reg=BOLD, bold=BOLD)
    y = 260 + len(lines) * 90 + 60
    for i, (emo, head, body) in enumerate(sc.items):
        p = ease((t - 0.8 - i * sc.gap) / 0.5)
        if p <= 0:
            continue
        bl = wrap_rich(body, 36, W - 340)
        bh = 76 + len(bl) * 48 + 30
        x = 60 + (1 - p) * 80
        box = (x, y, x + W - 120, y + bh)
        rounded(d, box, 36, (30, 48, 76))
        d.ellipse((x + 30, y + 30, x + 140, y + 140), fill=(44, 68, 104))
        d.text((x + 48, y + 44), emo, font=font(EMO, 66), embedded_color=True)
        hl = wrap_rich(head, 42, W - 320, reg=BOLD, bold=BOLD)
        draw_rich(d, im, x + 170, y + 26, hl[:1], 42, 54, YELLOW if title_col else WHITE, reg=BOLD, bold=BOLD)
        draw_rich(d, im, x + 170, y + 84, bl, 36, 48, (210, 220, 234))
        y += bh + 28


def draw_outro(im, d, sc, t):
    draw_cards(im, d, sc, t)
    p = ease((t - 0.8 - len(sc.items) * sc.gap) / 0.6)
    if p > 0:
        global QR
        if QR is None:
            import qrcode
            q = qrcode.QRCode(border=2, box_size=12, error_correction=qrcode.constants.ERROR_CORRECT_M)
            q.add_data("https://t.me/taksi_surxandaryo_tashkentbot?start=driver")
            QR = q.make_image(fill_color=(14, 24, 41), back_color="white").convert("RGB").resize((460, 460))
        y0 = 940 + int((1 - p) * 40)
        x0 = (W - 520) // 2
        rounded(d, (x0, y0, x0 + 520, y0 + 520), 40, WHITE)
        im.paste(QR, (x0 + 30, y0 + 30))
        cap = "📷 Kamera bilan skanerlang"
        ff = font(SEMI, 38)
        draw_text(d, im, (W - text_w(cap, ff, 38)) / 2, y0 + 545, cap, ff, 38, (200, 212, 230))
        s = "Botni oching: @taksi_surxandaryo_tashkentbot"
        ff = font(SEMI, 40)
        w_ = text_w(s, ff, 40) + 80
        x = (W - w_) / 2
        y = H - 300 + (1 - p) * 50
        rounded(d, (x, y, x + w_, y + 104), 52, YELLOW)
        draw_text(d, im, x + 40, y + 24, s, ff, 40, NAVY)


# ---------- ssenariy ----------
MENU_OFF = [["🔐 Akkauntni ulash"], ["👥 Haydovchi taklif qilish"], ["❓ Yordam", "⬅️ Rolni o'zgartirish"]]
MENU_ON = [["📋 Guruhlarni tanlash", "✍️ E'lon matni"], ["🚀 Tarqatishni boshlash"],
           ["⏱ Interval", "📊 Hisobot"], ["👤 Akkaunt", "❓ Yordam"],
           ["👥 Haydovchi taklif qilish", "⬅️ Rolni o'zgartirish"]]
MENU_RUN = [r[:] for r in MENU_ON]
MENU_RUN[1] = ["🛑 To'xtatish"]
CABINET_ON = ("🚕 **Haydovchi kabineti**\n\nAkkaunt: 🟢 Anvar\nRuxsat: ✅ 7 kun\nTanlangan guruhlar: {g}/12\n"
              "E'lon matni: {a}\nInterval: {i} daqiqa\nRassilka: {r}")

STEPS = 7


def build():
    sc = []
    intro = Scene("", "", "", kind="intro")
    intro.items = ["🧍 Yo'lovchi e'lonlari sizga", "🚀 E'loningiz guruhlarga o'zi tarqaladi",
                   "🎁 Akkaunt ulasangiz 7 kun bepul"]
    intro.dur = 7.5
    sc.append(intro)

    s = Scene("1-QADAM", "Botni oching", "Telegram'da botni toping va «Boshlash» (/start) ni bosing. "
              "Keyin «🚕 Haydovchiman» ni tanlang.")
    s.wait(0.8).type("/start", pause=0.3)
    m = s.bot("Assalomu alaykum! 🚕\nSiz kimsiz?", [["🧍 Yo'lovchiman"], ["🚕 Haydovchiman"]], pause=1.4)
    s.tap("🚕 Haydovchiman", pause=0.5)
    s.bot("🚕 **Haydovchi kabineti**\n\nAkkaunt: 🔴 ulanmagan\nRuxsat: ❌ yo'q\n\n"
          "Boshlash uchun «🔐 Akkauntni ulash» ni bosing 👇", pause=0.2)
    s.kb(MENU_OFF).wait(2.6)
    sc.append(s.end(1.0))

    s = Scene("2-QADAM", "Akkauntni ulang", "Telefon raqamingiz va Telegram yuborgan kod. "
              "Kodni **bo'sh joy bilan** yozing: 12 345")
    s.kb(MENU_OFF).wait(0.8).tap("🔐 Akkauntni ulash", pause=0.4)
    s.bot("📱 Telegram akkauntingiz telefon raqamini yuboring: +998901234567\n\n"
          "Pastdagi tugma faqat **shu** akkaunt raqamini yuboradi.", pause=0.3)
    s.kb([["📱 Raqamni yuborish"], ["❌ Bekor qilish"]]).wait(1.6)
    s.tap("📱 Raqamni yuborish", pause=0.3)
    s.kb(None)
    s.user("📱 +998 90 123 45 67", pause=0.6)
    s.bot("✉️ Telegram ilovangizdagi «Telegram» rasmiy chatiga **5 xonali kod** keldi.\n\n"
          "✍️ Kodni **2 qismga bo'lib** yozing, masalan: 12 345", pause=0.6)
    s.note("Telegram", "Login code: 12345. Do not give this code…", dur=3.0)
    s.wait(2.4)
    s.type("12 345", speed=6, pause=0.5)
    s.bot("🔑 Akkauntda 2FA (ikki bosqichli parol) bo'lsa, parolni so'raydi.\n"
          "Xabar o'qilgach darhol o'chiriladi.", pause=1.0)
    s.type("••••••••", speed=8, pause=0.5)
    s.bot("✅ Akkaunt ulandi! Endi «📋 Guruhlarni tanlash» ni bosing.", pause=0.6, think=0.9)
    s.bot("🎁 Sizga **7 kun bepul rassilka** ochildi!", pause=0.2, think=0.3)
    s.kb(MENU_ON).wait(2.4)
    sc.append(s.end(0.8))

    s = Scene("3-QADAM", "Guruhlarni tanlang", "Akkauntingiz a'zo bo'lgan taksi guruhlaridan ✅ belgilang "
              "va «💾 Saqlash» ni bosing.")
    s.kb(MENU_ON).wait(0.8).tap("📋 Guruhlarni tanlash", pause=0.3)
    groups = ["Termiz–Toshkent taksi", "Denov Toshkent yo'lovchi", "Surxon taksi 24/7", "Sherobod–Termiz"]

    def gbtns(sel):
        return [[("✅ " if i in sel else "⬜ ") + g] for i, g in enumerate(groups)] + [["🔎 Qidirish", "💾 Saqlash"]]
    gm = s.bot("📋 **Guruhlarni tanlang** — 0/12\n\n✅ belgilangan guruhlarga e'loningiz yuboriladi.", gbtns(set()),
               pause=1.5)
    sel = set()
    for i in (0, 1, 2):
        s.tap("⬜ " + groups[i], pause=0.25)
        sel.add(i)
        s.edit(gm, f"📋 **Guruhlarni tanlang** — {len(sel)}/12\n\n✅ belgilangan guruhlarga e'loningiz yuboriladi.",
               gbtns(sel), pause=0.6)
    s.wait(0.4).tap("💾 Saqlash", pause=0.4)
    s.bot("💾 Saqlandi: 3 ta guruh.", pause=0.3, think=0.3)
    s.wait(1.6)
    sc.append(s.end(0.6))

    s = Scene("4-QADAM", "E'lon matnini yozing", "Yo'nalish, vaqt, joy soni, mashina, telefon. "
              "Bot uni chiroyli formatga keltiradi.")
    s.kb(MENU_ON).wait(0.8).tap("✍️ E'lon matni", pause=0.3)
    s.kb([["❌ Bekor qilish"]])
    s.bot("Yangi e'lon matnini yuboring (yo'nalish, vaqt, joy soni, telefon).", pause=0.8)
    s.type("Termiz → Toshkent, bugun 18:00, 3 joy bor, Cobalt, +998901234567", speed=26, pause=0.4)
    s.kb(None)
    s.bot("🚕 TERMIZ → TOSHKENT\n🕕 Bugun 18:00\n💺 3 ta bo'sh joy\n🚗 Cobalt\n📞 +998 90 123 45 67\n\n"
          "Ma'lumotlarni tekshiring.", [["✅ Shu ko'rinishda saqlash"], ["📝 O'z matnim qolsin"],
                                        ["✏️ Qayta yozish"]], pause=2.6, think=1.2)
    s.tap("✅ Shu ko'rinishda saqlash", pause=0.4)
    s.bot("✅ E'lon matni saqlandi.", pause=0.3, think=0.3)
    s.kb(MENU_ON).wait(1.6)
    sc.append(s.end(0.6))

    s = Scene("5-QADAM", "Intervalni tanlang", "E'lon guruhlarda necha daqiqada takrorlansin: 15, 30 yoki 60. "
              "Akkauntni asrash uchun **30 daqiqa** tavsiya etiladi.")
    s.kb(MENU_ON).wait(0.8).tap("⏱ Interval", pause=0.3)
    im_ = s.bot("⏱ E'lon har necha daqiqada takrorlansin?", [["15 daq", "• 30 daq", "60 daq"]], pause=1.4)
    s.tap("• 30 daq", pause=0.3)
    s.edit(im_, "⏱ Interval: **30 daqiqa** ✅", [["15 daq", "• 30 daq", "60 daq"]], pause=1.6)
    sc.append(s.end(1.0))

    s = Scene("6-QADAM", "Tarqatishni boshlang", "«🚀 Tarqatishni boshlash» — e'lon tanlangan guruhlarga navbat bilan "
              "chiqadi. To'xtatish: «🛑 To'xtatish».")
    s.kb(MENU_ON).wait(0.8).tap("🚀 Tarqatishni boshlash", pause=0.3)
    s.bot("🚀 Rassilka boshlandi: 3 ta guruh, har 30 daqiqada.\nGuruhlar orasida tasodifiy pauza bor.",
          pause=0.3)
    s.kb(MENU_RUN).wait(1.4)
    s.bot("📤 Sikl tugadi: **3/3** guruhga yuborildi.\n\nKeyingi sikl 30 daqiqadan keyin.\n"
          "⏰ Rassilka 6 soatdan keyin avtomatik o'chadi.", pause=2.8, think=1.0)
    sc.append(s.end(0.4))

    s = Scene("6-QADAM", "Guruhda shunday ko'rinadi", "E'lon sizning nomingizdan chiqadi. Eskisi o'chirilib, "
              "guruhda doim bitta — eng yangi e'loningiz turadi.", header=("Termiz–Toshkent taksi", "1 248 a'zo"))
    s.group("Jasur", "Assalomu alaykum, ertaga ertalab Toshkentga 2 kishi bor", pause=1.4)
    s.group("Anvar (siz)", "🚕 TERMIZ → TOSHKENT\n🕕 Bugun 18:00\n💺 3 ta bo'sh joy\n🚗 Cobalt\n"
            "📞 +998 90 123 45 67\n\n🚕 Yo'lovchi topish va e'lon tarqatish: @taksi_surxandaryo_tashkentbot",
            pause=2.2)
    s.group("Dilnoza", "Qachon chiqasiz? 1 kishi bor", pause=2.0)
    sc.append(s.end(1.4))

    s = Scene("7-QADAM", "Do'stlarni taklif qiling", "Har bir taklif qilgan haydovchingiz akkaunt ulasa — "
              "sizga **+7 kun** bepul.")
    s.kb(MENU_RUN).wait(0.8).tap("👥 Haydovchi taklif qilish", pause=0.3)
    s.bot("👥 **Haydovchi taklif qiling**\n\nShaxsiy havolangiz:\nt.me/taksi_surxandaryo_tashkentbot?start=ref_…\n\n"
          "🎁 Har bir haydovchi uchun sizga **+7 kun** obuna.\n🎁 Unga esa **7 kun bepul rassilka**.\n\n"
          "📊 Siz taklif qilganlar: 0", [["📤 Ulashish"]], pause=2.0)
    s.tap("📤 Ulashish", pause=1.0)
    s.bot("🎉 Siz taklif qilgan haydovchi **Bobur** akkauntini uladi!\nSizga **+7 kun** obuna qo'shildi.",
          pause=2.6, think=1.2)
    sc.append(s.end(0.8))

    tips = Scene("", "Muhim maslahatlar", "", kind="tips")
    tips.items = [
        ("🔐", "Kodni hech kimga bermang", "Kodni faqat shu botga yozing. Bot yoki admin uni boshqa joyda so'ramaydi."),
        ("⏱", "Tez-tez yubormang", "30–60 daqiqa interval akkauntingizni Telegram cheklovidan asraydi."),
        ("📜", "Guruh qoidalariga amal qiling", "Reklama taqiqlangan guruhni tanlamang. Bot yozib bo'lmagan guruhni "
                                                "o'zi chiqarib tashlaydi."),
        ("📣", "Reklama qatori", "«👤 Akkaunt» bo'limida e'lon ostidagi bot qatorini o'chirishingiz mumkin."),
    ]
    tips.dur = 8.0
    sc.append(tips)

    out = Scene("", "Tayyor! Yo'lovchilar sizni topadi 🚕", "", kind="outro")
    out.items = [
        ("🎁", "7 kun bepul", "Akkaunt ulaganingiz zahoti rassilka ochiladi."),
        ("👤", "Savol bo'lsa", "Kabinetdagi «Admin bilan bog'lanish» tugmasi."),
    ]
    out.dur = 6.5
    sc.append(out)
    return sc


def render_scene(sc: Scene, t, step_idx):
    im = Image.new("RGBA", (W, H), NAVY)
    d = ImageDraw.Draw(im)
    if sc.kind == "intro":
        draw_intro(im, d, sc, t)
    elif sc.kind == "tips":
        draw_cards(im, d, sc, t)
    elif sc.kind == "outro":
        draw_outro(im, d, sc, t)
    else:
        draw_chat(im, d, sc, t)
        draw_top(im, d, sc, t, step_idx, STEPS)
    return im.convert("RGB")


def main():
    global WALL
    WALL = make_wallpaper()
    out = sys.argv[1] if len(sys.argv) > 1 and not sys.argv[1].startswith("--") else "haydovchi_yoriqnoma.mp4"
    scenes = build()
    idx_map, k = [], -1
    for s in scenes:
        if s.step:
            n = int(s.step.split("-")[0])
            idx_map.append(n - 1)
        else:
            idx_map.append(None)
    if "--preview" in sys.argv:
        i = sys.argv.index("--preview")
        for spec in sys.argv[i + 1:]:
            si, tt = spec.split(":")
            render_scene(scenes[int(si)], float(tt), idx_map[int(si)]).save(f"prev_{si}_{tt}.png")
        return
    import imageio_ffmpeg
    import audio
    clips = audio.narration_clips()
    LEAD = 0.5
    for s, clip in zip(scenes, clips):
        need = LEAD + len(clip) / audio.SR + 1.0
        if s.kind == "chat":
            if need > s.dur:
                stretch(s, min(1.45, need / s.dur))
            s.dur = max(s.dur, need)
        else:
            s.dur = max(s.dur, need)
            if s.kind == "tips":
                s.gap = max(1.0, (len(clip) / audio.SR - 1.0) / max(1, len(s.items)))
            elif s.kind == "outro":            # QR kod skanerlashga ulgurilsin: kamida ~6 s ko'rinib tursin
                s.gap = 1.2
                s.dur = max(s.dur, need, 12.0)
    starts, acc = [], 0.0
    for s in scenes:
        starts.append(acc)
        acc += s.dur
    voice_ev = [(st + LEAD, c) for st, c in zip(starts, clips)]
    sfx_ev = [(st, "whoosh") for st in starts[1:]]
    for st, s in zip(starts, scenes):
        sfx_ev += sound_events(s, st)
    wav = out.rsplit(".", 1)[0] + ".wav"
    audio.write_wav(wav, audio.mix(acc, voice_ev, sfx_ev))
    print("Ovoz tayyor:", wav, flush=True)
    final = out
    out = out.rsplit(".", 1)[0] + "_silent.mp4"
    total = sum(s.dur for s in scenes)
    print(f"Davomiyligi: {total:.1f} s, {len(scenes)} sahna", flush=True)
    wr = imageio_ffmpeg.write_frames(out, (W, H), fps=FPS, codec="libx264", quality=None,
                                     output_params=["-crf", "19", "-preset", "medium",
                                                    "-movflags", "+faststart"], macro_block_size=8)
    wr.send(None)
    prev_last = None
    XF = int(0.4 * FPS)
    for si, s in enumerate(scenes):
        n = int(s.dur * FPS)
        last = None
        for f in range(n):
            fr = render_scene(s, f / FPS, idx_map[si])
            if prev_last is not None and f < XF:
                fr = Image.blend(prev_last, fr, ease_io(f / XF))
            wr.send(fr.tobytes())
            last = fr
        prev_last = last
        print(f"  sahna {si + 1}/{len(scenes)} tayyor", flush=True)
    wr.close()
    import subprocess
    subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-v", "error", "-y", "-i", out, "-i", wav, "-c:v", "copy",
                    "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", final], check=True)
    print("OK", final)


if __name__ == "__main__":
    main()
