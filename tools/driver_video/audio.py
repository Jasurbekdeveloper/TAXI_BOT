"""Video ovozi: o'zbekcha diktor (edge-tts, uz-UZ-SardorNeural), sintez qilingan fon musiqasi va UI tovushlari.

Musiqa va effektlar shu yerda numpy bilan yasaladi — tashqi audio fayl yo'q, mualliflik muammosi yo'q.
"""
import asyncio
import hashlib
import subprocess
from pathlib import Path

import numpy as np

SR = 44100
VOICE = "uz-UZ-SardorNeural"
CACHE = Path(__file__).with_name("tts_cache")

NARRATION = [
    "Assalomu alaykum, hurmatli haydovchilar! Bu qisqa videoda taksi botdan qanday foydalanishni yetti qadamda "
    "ko'rsatamiz. Bot yo'lovchi e'lonlarini sizga yetkazadi, sizning e'loningizni esa guruhlarga o'zi tarqatadi.",
    "Birinchi qadam. Telegramda botni oching va «Boshlash» tugmasini bosing. Keyin «Haydovchiman» tugmasini "
    "tanlang. Shunda haydovchi kabineti ochiladi.",
    "Ikkinchi qadam: akkauntni ulash. «Akkauntni ulash» tugmasini bosing va telefon raqamingizni yuboring. "
    "Telegram sizga besh xonali kod yuboradi. Kodni ikki qismga bo'lib, orasiga bo'sh joy qo'yib yozing. "
    "Akkauntingizda ikki bosqichli parol bo'lsa, uni ham kiriting. Akkaunt ulangach, sizga yetti kun bepul "
    "rassilka ochiladi.",
    "Uchinchi qadam. «Guruhlarni tanlash» tugmasini bosing. Siz a'zo bo'lgan taksi guruhlaridan keraklilarini "
    "belgilang va «Saqlash» tugmasini bosing.",
    "To'rtinchi qadam: e'lon matni. Yo'nalish, vaqt, bo'sh joylar soni, mashina va telefon raqamingizni yozing. "
    "Bot e'loningizni chiroyli ko'rinishga keltiradi. Ma'qul bo'lsa, «Shu ko'rinishda saqlash» tugmasini bosing.",
    "Beshinchi qadam. E'lon necha daqiqada takrorlanishini tanlang. Akkauntingiz xavfsizligi uchun o'ttiz daqiqa "
    "tavsiya etiladi.",
    "Oltinchi qadam. «Tarqatishni boshlash» tugmasini bosing. E'loningiz tanlangan guruhlarga navbat bilan "
    "yuboriladi. To'xtatish uchun «To'xtatish» tugmasini bosing.",
    "Guruhda e'lon sizning nomingizdan chiqadi. Eski e'lon o'chirilib, guruhda doim eng yangisi turadi.",
    "Yettinchi qadam. Tanish haydovchilaringizni taklif qiling: shaxsiy havolangizni ulashing. Taklif qilgan har "
    "bir haydovchingiz akkaunt ulasa, sizga yana yetti kun bepul beriladi.",
    "Muhim maslahatlar. Kodni hech kimga bermang, uni faqat shu botga yozing. E'lonni juda tez-tez yubormang. "
    "Guruh qoidalariga amal qiling. E'lon ostidagi reklama qatorini esa «Akkaunt» bo'limida o'chirishingiz mumkin.",
    "Hammasi tayyor! Botni oching, akkauntingizni ulang va yetti kunlik bepul rassilkadan foydalaning. "
    "Savollar bo'lsa, admin bilan bog'laning. Oq yo'l!",
]


def _ffmpeg():
    import imageio_ffmpeg
    return imageio_ffmpeg.get_ffmpeg_exe()


def decode(path: Path) -> np.ndarray:
    raw = subprocess.run([_ffmpeg(), "-v", "error", "-i", str(path), "-ac", "1", "-ar", str(SR), "-f", "s16le", "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768


async def _tts_all(texts):
    import edge_tts
    CACHE.mkdir(exist_ok=True)
    out = []
    for t in texts:
        h = hashlib.sha1((VOICE + t).encode()).hexdigest()[:16]
        p = CACHE / f"{h}.mp3"
        if not p.exists() or p.stat().st_size == 0:
            await edge_tts.Communicate(t, VOICE, rate="-4%").save(str(p))
        out.append(p)
    return out


VOICE_DIR = Path(__file__).with_name("voice")
AUDIO_EXT = {".ogg", ".oga", ".opus", ".mp3", ".m4a", ".wav", ".aac", ".amr", ".webm", ".mp4", ".flac"}


def user_files() -> list[Path] | None:
    """voice/01.* ... voice/11.* — foydalanuvchining o'z ovozi. Papka bo'sh bo'lsa None (TTS ishlatiladi)."""
    if not VOICE_DIR.is_dir():
        return None
    files = [p for p in VOICE_DIR.iterdir() if p.suffix.lower() in AUDIO_EXT]
    if not files:
        return None
    found, missing = [], []
    for i in range(1, len(NARRATION) + 1):
        cand = sorted(p for p in files if p.stem.split("_")[0].split(" ")[0].lstrip("0") == str(i))
        (found.append(cand[0]) if cand else missing.append(f"{i:02d}"))
    if missing:
        raise SystemExit(f"voice/ papkasida yetishmaydi: {', '.join(missing)}. Hammasi bo'lishi kerak "
                         f"(01 dan {len(NARRATION):02d} gacha).")
    return found


def clean_voice(x: np.ndarray) -> np.ndarray:
    """Telefonda yozilgan ovozni tozalash: past g'uvillashni olib tashlash, boshi/oxiridagi jimlikni kesish,
    balandlikni tenglashtirish va yumshoq kompressiya."""
    x = x - lp_fast(x, 90, 2)                                   # 90 Hz dan past g'uvillash (stol, shamol)
    env = lp_fast(np.abs(x), 20, 2)
    thr = max(0.02, float(np.percentile(env, 99)) * 0.12)
    nz = np.nonzero(env > thr)[0]
    if len(nz):
        x = x[max(0, nz[0] - int(0.12 * SR)): nz[-1] + int(0.35 * SR)]
        env = env[max(0, nz[0] - int(0.12 * SR)): nz[-1] + int(0.35 * SR)]
    # jimlikdagi shovqinni pasaytirish (oddiy gate) — faqat shovqinli (telefon) yozuvda.
    # Toza TTS fayli (Muxlisa va h.k.) da jimlik deyarli nol: so'z oxirlari kesilmasin.
    noisy = float(np.percentile(env, 10)) > 0.004
    if noisy:
        gate = np.clip((env - thr * 0.5) / (thr * 0.5), 0.15, 1.0)
        x = x * lp_fast(gate, 30, 1)
    # nutq qismining RMS'i bo'yicha tenglashtirish
    speech = x[np.abs(x) > thr * 0.5]
    rms = float(np.sqrt(np.mean(speech ** 2))) if len(speech) else 0.1
    x = x * (0.12 / max(rms, 1e-4))
    x = np.tanh(x * 2.2) / 2.2 * 1.6                           # yumshoq kompressiya
    fade = int(0.03 * SR)
    if len(x) > 2 * fade:
        x[:fade] *= np.linspace(0, 1, fade)
        x[-fade:] *= np.linspace(1, 0, fade)
    return x.astype(np.float32)


def narration_clips() -> list[np.ndarray]:
    own = user_files()
    if own:
        print("Ovoz: o'zingizning yozuvlaringiz (voice/)", flush=True)
        return [clean_voice(decode(p)) for p in own]
    import truststore                       # Falcongaze: Windows sertifikat ombori (tekshiruv o'chirilmaydi)
    truststore.inject_into_ssl()
    paths = asyncio.run(_tts_all(NARRATION))
    clips = []
    for p in paths:
        x = decode(p)
        nz = np.nonzero(np.abs(x) > 0.01)[0]            # boshidagi/oxiridagi jimlikni kesamiz
        if len(nz):
            x = x[max(0, nz[0] - 800): nz[-1] + 2000]
        clips.append(x)
    return clips


# ---------- sintez ----------
def env_adsr(n, a=0.005, d=0.1, s=0.0, r=0.05):
    t = np.arange(n) / SR
    e = np.where(t < a, t / max(a, 1e-6), 1.0)
    dec = np.exp(-(t - a) / max(d, 1e-6))
    e = np.where(t >= a, s + (1 - s) * dec, e)
    rn = int(r * SR)
    if rn and rn < n:
        e[-rn:] *= np.linspace(1, 0, rn)
    return e


def note_hz(midi):
    return 440.0 * 2 ** ((midi - 69) / 12)


def lp_fast(x, cutoff, passes=2):
    """Oddiy IIR o'rniga — bir necha marta harakatlanuvchi o'rtacha (tez, yetarli)."""
    k = max(1, int(SR / cutoff / 2))
    ker = np.ones(k) / k
    for _ in range(passes):
        x = np.convolve(x, ker, mode="same")
    return x


def music(total: float) -> np.ndarray:
    """Yengil, ijobiy lo-fi fon: C – G – Am – F, 92 bpm. Pad + arpejio + bas + yumshoq zarb."""
    n = int(total * SR) + SR
    out = np.zeros(n, np.float32)
    bpm = 92
    beat = 60 / bpm
    bar = beat * 4
    chords = [(60, 64, 67), (55, 59, 62), (57, 60, 64), (53, 57, 60)]     # C G Am F
    bass = [36, 31, 33, 29]
    t_all = np.arange(n) / SR
    nbars = int(total / bar) + 2
    for b in range(nbars):
        c = chords[b % 4]
        start = int(b * bar * SR)
        ln = int(bar * SR * 1.05)
        if start >= n:
            break
        seg = slice(start, min(n, start + ln))
        m = seg.stop - seg.start
        tt = np.arange(m) / SR
        # pad: ozgina detune qilingan sinuslar, sekin kirish/chiqish
        pad = np.zeros(m, np.float32)
        for note in c:
            f = note_hz(note)
            for det in (-0.12, 0.0, 0.12):
                pad += np.sin(2 * np.pi * f * (1 + det / 100) * tt + det)
        pe = np.minimum(1, tt / 0.6) * np.minimum(1, (m / SR - tt) / 0.5)
        out[seg] += 0.020 * pad * pe
        # bas
        f = note_hz(bass[b % 4])
        for k in (0, 2):
            s0 = start + int(k * beat * SR)
            bl = int(beat * 1.8 * SR)
            if s0 + bl > n:
                continue
            tb = np.arange(bl) / SR
            out[s0:s0 + bl] += 0.09 * np.sin(2 * np.pi * f * tb) * env_adsr(bl, 0.01, 0.5, 0.25, 0.1)
        # arpejio (sakkizlik), kalit tovushiga o'xshash
        pattern = [0, 1, 2, 1, 2, 0, 1, 2]
        for k, idx in enumerate(pattern):
            s0 = start + int(k * beat / 2 * SR)
            pl = int(0.5 * SR)
            if s0 + pl > n:
                continue
            tp = np.arange(pl) / SR
            f = note_hz(c[idx] + 12)
            tone = np.sin(2 * np.pi * f * tp) + 0.35 * np.sin(4 * np.pi * f * tp) + 0.1 * np.sin(6 * np.pi * f * tp)
            out[s0:s0 + pl] += 0.030 * tone * env_adsr(pl, 0.004, 0.18, 0.0, 0.05)
        # zarb: kick 1 va 3, xet 2 va 4 orasida
        for k in range(4):
            s0 = start + int(k * beat * SR)
            if k in (0, 2):
                kl = int(0.25 * SR)
                if s0 + kl <= n:
                    tk = np.arange(kl) / SR
                    fk = 50 + 70 * np.exp(-tk * 35)
                    out[s0:s0 + kl] += 0.11 * np.sin(2 * np.pi * np.cumsum(fk) / SR) * np.exp(-tk * 14)
            h0 = s0 + int(beat / 2 * SR)
            hl = int(0.05 * SR)
            if h0 + hl <= n:
                rng = np.random.default_rng(b * 7 + k)
                hn = rng.standard_normal(hl)
                hn = hn - lp_fast(hn, 3000, 1)
                out[h0:h0 + hl] += 0.012 * hn * np.exp(-np.arange(hl) / SR * 80)
    # umumiy yumshatish
    out = lp_fast(out, 7000, 1)
    return out[:int(total * SR)]


def sfx_tap():
    n = int(0.05 * SR)
    t = np.arange(n) / SR
    rng = np.random.default_rng(1)
    noise = rng.standard_normal(n) * np.exp(-t * 300)
    return 0.25 * (0.6 * np.sin(2 * np.pi * 1800 * t) * np.exp(-t * 120) + 0.4 * (noise - lp_fast(noise, 2000, 1)))


def sfx_pop():
    n = int(0.09 * SR)
    t = np.arange(n) / SR
    f = 520 + 520 * (t / t[-1])
    return 0.22 * np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 38)


def sfx_send():
    n = int(0.16 * SR)
    t = np.arange(n) / SR
    rng = np.random.default_rng(2)
    noise = rng.standard_normal(n)
    sw = lp_fast(noise, 2500, 1) * np.sin(np.pi * t / t[-1])
    f = 700 + 500 * (t / t[-1])
    return 0.10 * sw + 0.09 * np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 18)


def sfx_chime():
    n = int(0.7 * SR)
    t = np.arange(n) / SR
    a = np.sin(2 * np.pi * 988 * t) * np.exp(-t * 6)
    b = np.zeros(n)
    k = int(0.12 * SR)
    b[k:] = np.sin(2 * np.pi * 1319 * t[:n - k]) * np.exp(-t[:n - k] * 6)
    return 0.16 * (a + b)


def sfx_whoosh():
    n = int(0.45 * SR)
    t = np.arange(n) / SR
    rng = np.random.default_rng(3)
    noise = rng.standard_normal(n)
    sw = lp_fast(noise, 900, 2) * np.sin(np.pi * t / t[-1]) ** 2
    return 0.35 * sw


def sfx_success():
    out = np.zeros(int(0.6 * SR))
    for i, nt in enumerate((72, 76, 79, 84)):
        s0 = int(i * 0.07 * SR)
        ln = int(0.35 * SR)
        t = np.arange(ln) / SR
        out[s0:s0 + ln] += np.sin(2 * np.pi * note_hz(nt) * t) * np.exp(-t * 9)
    return 0.10 * out


def place(buf, clip, t, gain=1.0):
    s = int(t * SR)
    if s >= len(buf) or s < 0:
        return
    e = min(len(buf), s + len(clip))
    buf[s:e] += gain * clip[:e - s]


def mix(total, voice_events, sfx_events) -> np.ndarray:
    """voice_events: [(t, clip)]; sfx_events: [(t, name)]."""
    n = int(total * SR)
    voice = np.zeros(n, np.float32)
    for t, clip in voice_events:
        place(voice, clip, t)
    # ovoz balandligini tenglashtirish
    peak = np.max(np.abs(voice)) or 1
    voice *= 0.85 / peak
    fx = np.zeros(n, np.float32)
    lib = {"tap": sfx_tap(), "pop": sfx_pop(), "send": sfx_send(), "chime": sfx_chime(), "whoosh": sfx_whoosh(),
           "success": sfx_success()}
    for t, name in sfx_events:
        place(fx, lib[name], t)
    mus = music(total)
    # ducking: diktor gapirganda musiqa pasayadi
    envv = lp_fast(np.abs(voice), 8, 2)
    duck = 1.0 - 0.72 * np.clip(envv / 0.05, 0, 1)
    fade = np.minimum(1, np.arange(n) / (1.5 * SR)) * np.minimum(1, (n - np.arange(n)) / (2.5 * SR))
    out = voice + 0.55 * fx + 1.45 * mus * duck * fade
    out = np.tanh(out * 1.1) / np.tanh(1.1)
    out *= 0.95 / (np.max(np.abs(out)) or 1)
    return out


def write_wav(path, x):
    import wave
    st = np.stack([x, x], axis=1)
    data = (np.clip(st, -1, 1) * 32767).astype("<i2").tobytes()
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(data)
