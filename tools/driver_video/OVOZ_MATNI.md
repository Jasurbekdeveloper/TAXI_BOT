# Video uchun ovoz yozish

11 ta qism, har biri **alohida fayl**. Fayl nomi qism raqami bilan boshlansin: `01.ogg`, `02.ogg` … `11.ogg`.
Fayllar shu papkadagi `voice/` ichiga qo'yiladi. Format muhim emas: Telegram ovozli xabari (.ogg),
telefon diktofoni (.m4a), .mp3, .wav — hammasi bo'ladi.

## Qanday yozish kerak
- Jim xonada, telefonni og'izdan 15–20 sm uzoqda ushlang. Mashina ichi ham jim bo'lsa yaxshi joy.
- Har qismdan oldin 1 soniya jim turing, keyin gapiring. Shoshilmang: oddiy suhbatdagidek tezlikda.
- Matnni so'zma-so'z o'qish shart emas. O'zingizga qulay, tabiiy so'zlar bilan ayting, faqat **mazmuni va tartibi** bir xil qolsin.
- Xato qilsangiz, o'sha qismni boshidan qayta yozing.
- Har qism taxminan 8–20 soniya. Uzunroq bo'lsa ham video o'zi moslashadi.

## Eng oson yo'l: Telegram Desktop
1. Kompyuterdagi Telegram'da «Saqlangan xabarlar» (Saved Messages) ni oching.
2. Har qismni alohida ovozli xabar qilib yozing: 1-qism, keyin 2-qism, va hokazo.
3. Har bir ovozli xabarga sichqonchaning o'ng tugmasi → «Save As…» → `voice/01.ogg`, `voice/02.ogg` …

Yoki xabarlarni shunchaki menga (Claude'ga) fayl qilib bering yoki papkaga tashlab qo'ying, qolganini o'zim qilaman.

---

## Matn

**01 — Kirish**
Assalomu alaykum, hurmatli haydovchilar! Bu qisqa videoda taksi botdan qanday foydalanishni yetti qadamda ko'rsatamiz. Bot yo'lovchi e'lonlarini sizga yetkazadi, sizning e'loningizni esa guruhlarga o'zi tarqatadi.

**02 — 1-qadam: botni ochish**
Birinchi qadam. Telegramda botni oching va «Boshlash» tugmasini bosing. Keyin «Haydovchiman» tugmasini tanlang. Shunda haydovchi kabineti ochiladi.

**03 — 2-qadam: akkauntni ulash**
Ikkinchi qadam: akkauntni ulash. «Akkauntni ulash» tugmasini bosing va telefon raqamingizni yuboring. Telegram sizga besh xonali kod yuboradi. Kodni ikki qismga bo'lib, orasiga bo'sh joy qo'yib yozing. Akkauntingizda ikki bosqichli parol bo'lsa, uni ham kiriting. Akkaunt ulangach, sizga yetti kun bepul rassilka ochiladi.

**04 — 3-qadam: guruhlar**
Uchinchi qadam. «Guruhlarni tanlash» tugmasini bosing. Siz a'zo bo'lgan taksi guruhlaridan keraklilarini belgilang va «Saqlash» tugmasini bosing.

**05 — 4-qadam: e'lon matni**
To'rtinchi qadam: e'lon matni. Yo'nalish, vaqt, bo'sh joylar soni, mashina va telefon raqamingizni yozing. Bot e'loningizni chiroyli ko'rinishga keltiradi. Ma'qul bo'lsa, «Shu ko'rinishda saqlash» tugmasini bosing.

**06 — 5-qadam: interval**
Beshinchi qadam. E'lon necha daqiqada takrorlanishini tanlang. Akkauntingiz xavfsizligi uchun o'ttiz daqiqa tavsiya etiladi.

**07 — 6-qadam: tarqatish**
Oltinchi qadam. «Tarqatishni boshlash» tugmasini bosing. E'loningiz tanlangan guruhlarga navbat bilan yuboriladi. To'xtatish uchun «To'xtatish» tugmasini bosing.

**08 — Guruhda ko'rinishi**
Guruhda e'lon sizning nomingizdan chiqadi. Eski e'lon o'chirilib, guruhda doim eng yangisi turadi.

**09 — 7-qadam: taklif**
Yettinchi qadam. Tanish haydovchilaringizni taklif qiling: shaxsiy havolangizni ulashing. Taklif qilgan har bir haydovchingiz akkaunt ulasa, sizga yana yetti kun bepul beriladi.

**10 — Maslahatlar**
Muhim maslahatlar. Kodni hech kimga bermang, uni faqat shu botga yozing. E'lonni juda tez-tez yubormang. Guruh qoidalariga amal qiling. E'lon ostidagi reklama qatorini esa «Akkaunt» bo'limida o'chirishingiz mumkin.

**11 — Yakun**
Hammasi tayyor! Botni oching, akkauntingizni ulang va yetti kunlik bepul rassilkadan foydalaning. Savollar bo'lsa, admin bilan bog'laning. Oq yo'l!

---

## Videoni qayta yasash
```bash
cd tools/driver_video
<venv>/Scripts/python make_video.py haydovchi_yoriqnoma.mp4
```
`voice/` da fayllar bo'lsa, sizning ovozingiz ishlatiladi. Bo'sh bo'lsa, sun'iy ovoz (edge-tts) ishlatiladi.
Kerakli paketlar: `pillow imageio-ffmpeg numpy qrcode edge-tts truststore`.
