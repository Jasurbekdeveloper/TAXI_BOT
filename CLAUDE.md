# Taksi boti: loyiha xulosasi

Foydalanuvchi bilan o'zbek tilida gaplashing. Bu fayl kodni qayta o'qimaslik uchun yozilgan: avval shunga tayaning, keyin faqat kerakli faylni oching. Holat 2026-11-17 uchun.

## Vazifasi
Taksi guruhlaridagi yo'lovchi xabarlarini aniqlab, haydovchilar guruhiga e'lon qiladi. Yo'lovchi botning o'zida ham buyurtma bera oladi. Bot: `@taksi_surxandaryo_tashkentbot`. Stack: Python 3.12, aiogram 3.31, Telethon, httpx, SQLite, cryptography (Fernet).

## Fayllar
| Fayl | Vazifa |
|---|---|
| `main.py` | Ishga tushirish, guruh xabarlari, «Oldim», userbot, preflight |
| `admin.py` | Guruh boshqaruvi, `is_admin`, `/stats`, `/id`, `/help`, botning guruhga qo'shilishi |
| `moderation.py` | Guruh moderatsiyasi: kirdi-chiqdi, reklama, flood, `/settings`, salom xabari. `moderation.json` |
| `panel.py` | Tugmali boshqaruv paneli `/menu`: guruh/kanal qo'shish, ro'yxat, **yo'nalishlar** (filtr), userbot holati (FSM) |
| `database/models.py` | SQLite sxemasi: `users` (obuna, blok), `user_sessions` (shifrlangan sessiya, e'lon, interval), `session_groups`, `post_log`, `routes` (yo'nalish + yopiq guruh), `bot_settings`. users.json/routes.json bir marta ko'chiriladi |
| `database/crud.py` | Bazaga barcha murojaatlar |
| `services/crypto.py` | Fernet: `SESSION_SECRET` yoki avtomatik `fernet.key` |
| `services/userbot_auth.py` | Haydovchi akkauntini bot ichida ulash: telefon → kod (`1 2 3 4 5`) → 2FA → StringSession shifrlanib saqlanadi |
| `services/ad_format.py` | Haydovchi e'lonini ajratadi (marshrut, oraliq shaharlar, vaqt, joy, mashina, narx, telefonlar, pochta/ayol/oldi bo'sh) va bir xil formatga keltiradi; AI bo'sh maydonlarni to'ldiradi |
| `services/learn.py` | O'rganilgan belgilar (`learned.json`): ishonchli (kalit so'z/AI) natijadan emoji+so'z markerlarini sanaydi; `guess()` yetarli haydovchi markeri bo'lsa AI'siz "driver" deydi (429 ni tejaydi). O'z natijasidan o'rganmaydi |
| `services/donor_parser.py` | Donor guruhlar parseri: texnik userbot (`main.run_userbot`) yoki a'zo haydovchi akkaunti (`broadcaster.on_message`) donor xabarini beradi. text_link / mention / inline tugma (url, user_profile) dan `tg://user?id`, «User ID: 123», «Mijoz: @user», lichka tugmasidagi t.me/username, oddiy yuboruvchi. Matn reklama/link/@/hashtag dan tozalanadi. Haydovchi e'loni (`pipeline.decide`) o'tkaziladi |
| `services/order_dispatcher.py` | «🚖 Yangi mijoz aniqlandi!» HTML shabloni (ID, tozalangan matn, `📡 Manba: <guruh>`), `👤 Клиент личкаси` + `🔗 Xabarga o'tish` (asl xabar havolasi) + `✅ Buyurtmani oldim` (`take`) tugmalari, `dispatched` jadvalida 30 daq dedup, yetkazilmasa bo'shatiladi. Target: donor `target_chat_id` yoki Smart Routing |
| `services/broadcaster.py` | `manager`: ko'p sessiya. Har akkaunt tanlangan guruhlarini O'QIYDI (→ pipeline) va TARQATADI (fon vazifa, interval, anti-spam, FloodWait/forbidden/revoked) |
| `handlers/driver_cabinet.py` | Haydovchi kabineti (`/driver`, `role:driver`): ulash FSM, guruh tanlash (sahifalangan, `dc:*`), e'lon, interval 15/30/60, 🚀/🛑, hisobot, uzish |
| `handlers/admin_panel.py` | `/admin` (faqat `ADMIN_IDS`, `ap:*`): statistika, haydovchilar/obuna/blok/sessiya, yo'nalishlar→yopiq guruh, sozlamalar + Global Stop, umumiy xabarnoma |
| `handlers/common.py` | «👤 Admin bilan bog'lanish» tugmasi: `ADMIN_USERNAME` yoki birinchi adminning bazadagi @username'i (tg://user ishlatilmaydi) |
| `handlers/middlewares.py` | `TrackUsers`: har shaxsiy xabarda foydalanuvchini bazaga yozadi, bloklanganni to'xtatadi |
| `userstore.py` | Foydalanuvchi roli — endi bazadagi `users` jadvaliga o'ram |
| `routes.py` | Yo'nalishlar (bazada). `allowed()`, `target_chat()` (Smart Routing), `closed_chat_ids()`, `parse_pair()` |
| `order.py` | Buyurtma oqimi (FSM), `offer_in_group` |
| `relay.py` | Haydovchi va yo'lovchi bot orqali yozishuvi |
| `pipeline.py` | Tahlil, AI, dedup, navbat, `render`, `_deliver` (tugma rad etilsa tugmasiz yuboradi) |
| `nlp.py` | Kalit so'zlar (`PASSENGER_KW`, `DRIVER_KW`), `CITIES`, marshrut, vaqt, telefon |
| `ai.py` | OpenAI-mos API (Groq). `classify()`: yangi prompt + 5 misol, `confidence`, 1 soatlik kesh, mustahkam JSON. `_chat` **backendlarni ketma-ket sinaydi** (`config.ai_backends`): biri 429/xato bersa keyingi model/provayderga o'tadi, hammasi limitda bo'lsa biroz kutib bir marta qayta. `extract_ad()`: haydovchi e'loni maydonlari |
| `store.py` | `groups.json` (kuzatiladigan guruhlar) |
| `config.py` | `.env`, `validate()` |
| `tests/` | `test_nlp.py`, `test_store.py`, `e2e_fake_telegram.py` (soxta Telegram+AI server) |

Routerlar tartibi muhim: `admin, admin_panel, moderation, panel, driver_cabinet, relay, order, main`. driver_cabinet reply-tugmalari order dagi erkin-matn handleridan oldin. Umumiy guruh handleri oxirida turishi shart.

## Funksiyalar
- **Kuzatish:** faqat `groups.json` dagi guruh/kanallar. Admin botni guruh/kanalga qo'shsa avtomatik. Begona qo'shsa, haydovchilar guruhiga «✅ Kuzatish» chiqadi. Har bir yozuvda `kind` ("group"/"channel").
- **Kanallar (2026-11-16):** bot kanalda **admin** bo'lsa, kanal postlarini o'qiydi (`channel_post`). Begona kanallar uchun userbot: akkaunt obuna bo'lsa, bot kanalda bo'lmasa ham o'qiydi (`is_channel`). Kanal postida shaxsiy muallif yo'q (user_* = None), e'lon manba havola bilan beriladi.
- **Tugmali panel (2026-11-16):** `/menu` (admin, shaxsiy chat). Tugmalar: «➕ Guruhga/Kanalga qo'shish» (Telegram deep-link `?startgroup`/`?startchannel`), «🔗 Havola/forward bilan qo'shish» (FSM: @username, t.me, ID yoki forward), «📋 Ro'yxat» (❌ tugmalar), «👤 Userbot holati». Slash buyruqlar zaxira. `add_watch()` — `/addgroup` va panel uchun umumiy.
- **Admin buyruqlari:** `/add` (guruh ichida), `/addgroup @a t.me/b -100123`, `/delgroup`, `/groups` (❌ tugma bilan), `/stats`, `/help`. `/id` hamma uchun.
- **Admin kim:** `ADMIN_IDS` yoki haydovchilar guruhi egasi/adminlari.
- **Tasniflash (2026-11-17):** kalit so'zlar → `pipeline.decide`. AI'ga boradi: (1) noaniq xabar, (2) «yo'lovchi» chiqqan-u haydovchi belgisi ham bor (tekshiruv). AI ishonchi ≥ `AI_MIN_CONFIDENCE` (0.6) bo'lsa qabul qilinadi, tekshiruvda boshqacha desa AI ustun (`stats.ai_overrides`). AI ishlamasa kalit so'z natijasi qoladi. `AI_API_KEY` bo'sh bo'lsa noaniq xabar tashlanadi. Log: `[label/kw|learn|ai]`.
- **AI backend fallback (2026-11-18):** `AI_MODEL` vergul bilan bir nechta model bo'lishi mumkin; `AI_API_KEY_2/AI_BASE_URL_2/AI_MODEL_2` (_6 gacha) — qo'shimcha bepul provayderlar. `ai._chat` ularni ketma-ket sinaydi, 429/xatoda keyingisiga o'tadi. Default modellar: `llama-3.1-8b-instant,llama-3.3-70b-versatile`.
- **O'rganilgan belgilar (2026-11-18):** `services/learn.py` ishonchli natijadan (kalit so'z yoki ishonchli AI) emoji+so'z markerlarini `learned.json` ga sanaydi. `decide` AI'dan oldin `learn.guess` ni chaqiradi: haydovchi markeri yetarli (≥3, `MIN_SEEN`=5, `RATIO`=3) va yo'lovchi markeri bo'lmasa — AI'siz "driver" (`stats.learn_hits`, log manba `learn`). Faqat haydovchi tomoni, yo'lovchiga og'magan xabarda. O'z natijasidan o'rganmaydi. Startda yuklanadi, o'chganda/har 15 o'rganishda saqlanadi.
- **Lichka yopiq yo'lovchi (2026-11-17):** username yo'q bo'lsa `tg://user` havolasi ko'pincha bosilmaydi va «💬 Yozish» tugmasi rad etiladi. E'lon ostida doim «🔗 Xabarga o'tish» (asl xabar, `Outgoing.source_url`) va «ℹ️ Lichka: … ismiga bosing» yo'riqnomasi. Shahar taxalluslari: quqon, qumqurgon, jarqurgon, kattaqurgon, qungirot.
- **Donor parser (2026-11-17):** `/admin` → «🕵️‍♂️ Donor guruhlar (Parser)»: qo'shish (forward / @username / chat_id; yopiq guruh rad etiladi), ⏸/▶️, «🎯 Yopiq guruhga bog'lash», o'chirish. Jadvallar `donor_groups`, `dispatched`. `DONOR_DEDUP_MINUTES`=30. Statistika: `donor`, `donor_skipped`.
- **Imlo xatolari (2026-11-17):** `nlp._fix_typos`: «ketamz/olamz» → «ketamiz/olamiz», «ketvomiz/ketyabmiz» → «ketyapmiz»; `DRIVER_TAKE_RE` («odam/pochta … olamiz» → +3). AI noaniq xabarni yo'lovchi deyishi uchun, kalit so'zlar haydovchi tomonga og'gan bo'lsa, ishonch ≥ 0.85 kerak.
- **Guruh qidiruvi va admin kontakti (2026-11-17):** guruh tanlashda «🔎 Nomi bo'yicha qidirish» (`dc:search`, FSM `GroupSearch`, filtr FSM data `gq` da, `normalize` bilan kirill=lotin). Ruxsat yo'q/blok/Global Stop/API yo'q xabarlarida bog'lanish tugmasi.
- **E'lon formatlash (2026-11-17):** kabinetda «✍️ E'lon matni» → `ad_format.build` → oldindan ko'rish: «✅ Shu ko'rinishda» / «📝 O'z matnim» / «✏️ Qayta yozish». Userbot e'lonni `parse_mode=None` bilan yuboradi.
- **E'lon:** marshrut, vaqt, kishi soni, telefon, profil, manba havolasi, «✅ Oldim», «💬 Yozish».
- **Tozalangan "o'z formati" + ID + spam filtri (2026-11-18):** `nlp.tidy()` boshqa guruhdan olingan matnni "o'z formatimizga" keltiradi — imzo/reklama qatori (Сафар Такси, obuna, kanal), havola, @mention, hashtag, takror telefon va emoji devori (‼️‼️/🔥🔥) olib tashlanadi. `render` va `order_dispatcher` ikkisi ham `tidy` ishlatadi. «🧍 YO'LOVCHI» e'lonida endi `🆔 <code>user_id</code>` ko'rsatiladi (donor e'lonida avvaldan bor). `nlp.is_spam()` — «feyk xabar», «bot ustiga bosing», azo/odam/aksiya sotish va mahsulot reklamalari (jalyuzi, «ishlab chiqaruvchidan», «fabrika narxida»), deyarli bo'sh xabar e'lon qilinmaydi (`pipeline.process` → "other", `stats.spam`; `donor_parser.handle` → "spam"). Donor yana **taksi bo'lmagan** xabarni ham o'tkazadi: `label != passenger` va shahar/yo'nalish yo'q bo'lsa → "noroute" (reklama telefonli bo'lsa ham tushmaydi). Telefon e'londa `nlp.tel()` bilan bo'shliqsiz (bosib qo'ng'iroq uchun). Username matnда yo'q bo'lsa `_resolve_username` userbot orqali `user_id` dan aniqlaydi (link chiqishi uchun).
- **Donor: lichka havolasi + manba (2026-11-18):** mijozda `@username` bo'lmasa, donor xabaridagi «Клиент личкаси» tugmasining ASL URL'i (`DonorOrder.btn_url`) o'zi uzatiladi (qayta qurilgan `tg://user?id` o'rniga — ko'pincha ishlaydi). E'lonда `🔗 Xabarga o'tish` tugmasi (`DonorOrder.source_url` = `t.me/c/<internal>/<msg>`, donor a'zolari uchun ochiladi) — manba uchun shu yetarli, xunuk chat_id matn qatori qo'shilmaydi. Username/telefon yo'q bo'lsa «Havola ochilmasa — User ID orqali toping» ogohlantirishi. Matnda @username bo'lmasa, userbot (donor a'zosi) `user_id` dan @username ni aniqlab ko'radi (`_resolve_username`, best-effort). **Cheklov:** `access_hash` akkauntga bog'liq — userbotniki haydovchiga ko'chmaydi; mijozda @username ham telefon ham bo'lmasa, begona odam uchun lichka havolasi Telegram tomonidan ochilmaydi. Yagona ishlaydigan yo'l: haydovchi donor guruhga a'zo bo'lib «🔗 Xabarga o'tish» orqali ochadi.
- **Dedup:** 45 daqiqa. Yetkazilmagan e'lon dublikat sanalmaydi.
- **Navbat:** ~18 xabar/daqiqa, tarmoq xatosida qayta urinish.
- **Eski xabarlar:** `MAX_AGE_MINUTES` dan eskisi e'lon qilinmaydi.
- **Buyurtma:** `/start`, `/order`, `/cancel`. Qayerdan, qayerga, qachon, telefon, tasdiq. Birdan yozilgan matndan ma'lumot oladi. `ORDER_COOLDOWN_SEC` cheklovi.
- **«Oldim»:** birinchi bosgan oladi, qolganlarga kim olgani aytiladi.
- **Bot orqali yozishuv:** faqat bot buyurtmalari uchun, `/chats`, `/end`. 24 soat jimlikda yoki restartda yopiladi. Yo'lovchining raqami haydovchiga ko'rinadi, haydovchiniki yo'lovchiga ko'rinmaydi.
- **`OFFER_IN_GROUPS=1`:** manba guruhda yo'lovchi xabariga shu guruhda javob bilan buyurtma tugmasi (kuniga 1 marta). Hozir o'chiq.
- **Moderatsiya (2026-11-06):** bot qo'shilgan istalgan guruhda ishlaydi (kuzatuvdan qat'i nazar, haydovchilar guruhidan tashqari). Kirdi-chiqdi xabarlarini o'chiradi. Reklamani ham o'chiradi: havola, begona @username (o'zining va botning @username'i mumkin), kanaldan forward, kanal nomidan yozish, havolali tugma, spam so'zlar, tahrirlangan xabar ham tekshiriladi. Flood: 10 soniyada 5 tadan ko'p xabar yoki 2 daqiqada bir xil matn 3 marta yozilsa, 5 daqiqaga cheklaydi. Ogohlantirish 20 soniyada o'chadi. Guruh adminlariga tegmaydi (ro'yxat 10 daqiqa keshda). `/settings` faqat guruh adminlari uchun: tugmalar va hisoblagichlar. Bot qo'shilganda salom va haydovchilarga yetkazish haqida ogohlantirish yozadi. Botga admin huquqi kerak.
- **Rol tanlash (2026-11-16):** `/start` da yo'lovchi/haydovchi tugmalari. Yo'lovchi → buyurtma oqimi. Haydovchi → ma'lumot. Rol `users.json` da. `?start=order` va `/start chat` buzilmaydi.
- **Yo'nalish filtri + hashtag (2026-11-16):** `routes.json` da xizmat yo'nalishlari bo'lsa, maxfiy guruhga faqat mos yo'nalishdagi e'lon tushadi (`pipeline.process` → `routes.allowed`). Noaniq yo'nalish `ROUTE_FILTER_STRICT=0` da o'tadi. E'longa yo'nalish hashtagi qo'shiladi (`#Toshkent_Termiz`, `pipeline.route_hashtag`) — filtrlab ko'rish uchun. Boshqaruv: `/menu` → "🧭 Yo'nalishlar".
- **Ko'p sessiyali haydovchi tizimi (2026-11-17):** eski bitta-akkauntli `/agregator` (aggregator.py) o'chirildi. Har haydovchi `🔐 Akkauntni ulash` orqali o'z akkauntini ulaydi; sessiya Fernet bilan shifrlangan. Tanlangan guruhlar (maks. `max_groups`) o'qiladi: yo'lovchi e'loni yopiq guruhga tushadi; bir xabar bir marta (`(chat,msg)` dedup), ulangan akkauntlarning o'z xabarlari va yopiq guruhlar o'qilmaydi. Rassilka: obuna (`has_access`) shart, guruhlar orasida `uniform(min_gap, min_gap+7)`, interval 15/30/60, kunlik `BROADCAST_MAX_PER_DAY`. Xatolar: FloodWait — kutish (>1 soat bo'lsa to'xtaydi), yozish taqiqlangan guruh — tanlovdan chiqariladi va haydovchiga aytiladi, sessiya bekor — bazadan o'chadi va ogohlantiriladi. Restartda `is_running` rassilkalar davom etadi.
- **Admin panel `/admin` (2026-11-17):** faqat `ADMIN_IDS`. Obuna +7/+30/♾/olish, blok (middleware ham to'xtatadi), sessiyani uzish, rassilkani majburan to'xtatish. Yo'nalish → yopiq guruh chat_id (ID, forward yoki 0=DRIVERS_CHAT_ID); yopiq guruhga yozib bo'lmasa e'lon DRIVERS_CHAT_ID ga tushadi. Sozlamalar `bot_settings` da: `max_groups`(12), `min_gap_sec`(5), `min_interval_min`(15), `global_stop`.
- **NLP tuzatish (2026-11-17):** haydovchi e'lonlari («Toshkentga ketaman, kim bor?», «4 joy bo'sh», «pochta olib ketaman», «yo'lovchi kerak») yo'lovchi deb maxfiy guruhga tushayotgan edi. `DRIVER_KW` ga «kim bor», «kimga kerak», «olib ketaman», «joy bosh», «bor joy»... qo'shildi, `FREE_SEATS_RE` (raqam + joy/o'rin) va kuchli haydovchi belgisi `ketaman` dan ustun.
- **Taklif (referal) + yangi haydovchi bonusi (2026-12-10):** `services/referral.py`. Havola `?start=ref_<user_id>` (kabinetda «👥 Haydovchi taklif qilish», 📤 Ulashish). Faqat botda YANGI odam yoziladi (`TrackUsers` `data["is_new_user"]` ni bazaga yozishdan oldin qo'yadi), birinchi taklif qiluvchi qoladi, o'zini taklif qilolmaydi, taklif qiluvchi `role=driver` bo'lishi shart. Akkaunt ulanganda (`_after_login_step` → `referral.on_connected`): yangi haydovchiga `welcome_days` (7) kun, taklif qilganga `ref_bonus_days` (7) kun + xabar. Bonus bir marta: bot user VA TG akkaunt bo'yicha (`welcome_bonus`); taklif qiluvchining o'z akkaunti bo'lsa mukofot yo'q. Tizimdan oldin ulangan sessiyalar startda `welcome_bonus` ga yoziladi. Jadvallar `referrals`, `welcome_bonus`. `/admin` → «👥 Taklif: xabarnoma va reyting»: top-10, tayyor xabarnoma (oldindan ko'rish → tasdiq → haydovchilarga, «👥 Mening taklif havolam» `dc:invite` tugmasi bilan). Sozlamalar paneldan o'zgaradi.
- **Rassilka footeri (2026-12-10):** `services/ad_footer.py`. E'lon ostiga bitta qator (standart `🚕 Yo'lovchi topish va e'lon tarqatish: @{bot}`, `{ref}` = taklif havolasi), har `ad_footer_every` (3)-siklda, `ad_footer_on`. Haydovchi «👤 Akkaunt» → «📣 Reklama qatorini o'chirish» (`footer_optout`). Guruh footerli postni o'chirsa (keyingi siklda `get_messages` → None) shu guruhga endi qo'shilmaydi (`footer_posts.blocked`). Matn: `/admin` → ⚙️ → «📣 Reklama qatori matni» (`bot_texts`).
- **Kutib olish: video + haydovchilar guruhi (2026-12-10):** `services/onboarding.py`. Video yo'riqnoma haydovchiga BIR MARTA avtomatik (rol tanlash, `?start=ref_`, `?start=driver`, `/driver`; `guide_seen`), «❓ Yordam» da doim. Video `file_id` bazada (`bot_texts.guide_video_file_id`) — admin `/admin` → «🎬 Yo'riqnoma video va guruh havolasi» dan videoni botga yuboradi (serverga fayl ko'chirish shart emas; `media/` gitignore'da). Zaxira: `GUIDE_VIDEO_FILE`/`media/haydovchi_yoriqnoma.mp4`. Guruh tugmasi «👥 Haydovchilar guruhiga qo'shilish»: admin havolasi yoki bot `DRIVERS_CHAT_ID` da o'zi yaratgan doimiy havola (admin huquqi kerak, keshlanadi). Tavsif standart (member_control/trial_days ga qarab) yoki admin matni. Video yaratish: `tools/driver_video/` (`OVOZ_MATNI.md`, `voice/01..11`, Muxlisa AI ovozi).
- **Ushlab qolish (2026-12-10):** (1) `services/order_watch.py`: bot buyurtmasini `order_wait_min` (15) daqiqada hech kim «Oldim» qilmasa yo'lovchiga «⏳ topilmadi» + «🔁 Qayta yuborish» (1 marta, `ow:resend`) / «✅ Kerak emas» (`ow:stop`); `main.on_take` → `order_watch.taken`. Holat xotirada. «Haydovchi oldi» xabari avvaldan `relay.connect` da. (2) `services/engagement.py` (`main` da `engagement.loop`, 30 daq): obuna tugashiga <24 soat — «⏳», tugagach — «❌», bir marta (`sub_notices`); member_control yoqiq va yopiq guruhda bo'lsa `membership` eslatadi, bu yerda takror yo'q. Dushanba 10:00 dan keyin akkaunt ulaganlarga haftalik hisobot (`daily_counts`: `post:<uid>` `record_post` da, `sent` `pipeline` da; hafta `bot_texts.weekly_report_week`). (3) `services/sources.py`: `?start=src_<nom>` — yangi foydalanuvchi manbasi (`user_source`; ref/order/driver/direct ham), `/admin` → «📈 Manbalar» (kelgan · haydovchi · akkaunt ulagan, 7/30/hammasi).
- **Rejimlar:** `MODE=bot|userbot|both`. Userbot `/addgroup` bilan ochiq guruhga o'zi qo'shiladi. Taklif havolasi qo'llab-quvvatlanmaydi.

## `.env` kalitlari
`MODE, BOT_TOKEN, DRIVERS_CHAT_ID, SOURCE_CHATS, ADMIN_IDS, GROUPS_FILE, MOD_FILE, USERS_FILE, ROUTES_FILE, LEARN_FILE, ROUTE_FILTER_STRICT, ADMIN_USERNAME, BROADCAST_MAX_PER_DAY, AI_MIN_CONFIDENCE, DONOR_DEDUP_MINUTES, DB_FILE, SESSION_SECRET, FERNET_KEY_FILE, API_ID, API_HASH, SESSION_NAME, AI_API_KEY, AI_BASE_URL, AI_MODEL, AI_API_KEY_2, AI_BASE_URL_2, AI_MODEL_2, DEDUP_MINUTES, SEND_INTERVAL_SEC, MAX_AGE_MINUTES, ORDER_COOLDOWN_SEC, OFFER_IN_GROUPS, USE_SYSTEM_CA`

`.env` qiymatlarini, tokenni, `*.session`, `fernet.key` va `taxi.db` ni chatga chiqarmang.

## Ishga tushirish va tekshirish
```bash
.venv/Scripts/python main.py
.venv/Scripts/python -m pytest -q tests        # 119 ta
.venv/Scripts/python tests/e2e_fake_telegram.py # 166 ta, real Telegram'ga ulanmaydi
```
Bitta token bilan bir vaqtda faqat bitta nusxa ishlashi kerak.

## Hozirgi holat
- Bot **to'xtatilgan** (foydalanuvchi so'rovi bilan).
- `.env`: `MODE=bot`, privacy o'chirilgan. `AI_API_KEY` bo'sh. `API_ID`/`API_HASH` hali namunadagi qiymatlar. `OFFER_IN_GROUPS` yozilmagan, ya'ni o'chiq.
- Kuzatuvda 2 guruh: `My mothly tasks` (test) va `SAFAR TAKSI | Surxondaryo Samarqand Qarshi Buxoro`.
- `DRIVERS_CHAT_ID` guruhi nomi **"My English contents"**. Haqiqiy haydovchilar guruhi ekani tasdiqlanmagan.
- Bot u guruhda oddiy a'zo, shuning uchun adminlarni ko'ra olmadi va `ADMIN_IDS` ishlatilmoqda. Botni u yerda admin qilish tavsiya etilgan (sinalmagan).

## Sinalmaganlar
- Userbot/Telethon real akkauntda, avtomatik qo'shilish.
- Yangi Groq modeli `openai/gpt-oss-20b` (kalit yo'q).
- `BUTTON_USER_PRIVACY_RESTRICTED`, «Oldim» orqali botni ochish, `copy_message`, relay: faqat soxta serverda sinalgan.
- Real haydovchilar guruhiga e'lon yetishi log orqali tasdiqlanmagan (`sent` log'ga yozilmaydi, foydalanuvchi o'zi ko'rishi kerak).

- Moderatsiya real guruhda sinalmagan, faqat soxta serverda.
- Kanal o'qish (bot-admin va userbot), tugmali panel, deep-link qo'shish — faqat soxta serverda sinalgan. Deep-link `?startchannel` real Telegram klientida tekshirilmagan.
- Haydovchi akkauntini ulash (kod, 2FA), ko'p sessiyali o'qish/tarqatish, `/admin`: faqat soxta Telethon/Telegram bilan sinalgan, REAL akkaunt bilan emas. Yangi talab: `pip install -r requirements.txt` (cryptography), `.env` da haqiqiy `API_ID`/`API_HASH` va `ADMIN_IDS`. AI hali real Groq kaliti bilan ishlatilmagan. Yo'nalish filtri/hashtag real guruh xabarlarida sinalmagan.

## Keyingi ishlar
0. Moderatsiyaning keyingi bosqichi: guruh egasiga haftalik hisobot, «faqat obunachi haydovchilar e'lon beradi» rejimi (obuna tizimidan keyin).
1. Foydalanuvchi aytgan «guruhga qo'shishda muammo»: aniq xato matni hali olinmagan. Bot log'ida xato yo'q edi, Telegram tomonida bo'lishi kerak.
2. Haydovchilar guruhini tasdiqlash.
3. Bot qo'shib bo'lmaydigan guruhlar uchun `MODE=both`: alohida akkaunt, `API_ID`/`API_HASH`, terminalda bir martalik login. Akkauntni bloklanish va qoidalar xavfi aytilgan.
4. VPS'ga ko'chirish (doimiy ishlash uchun).
5. Haqiqiy guruh xabarlari bo'yicha NLP'ni yaxshilash. Noaniq misol: `toshkent ketamiz srochni`.
6. Haydovchi olmagan buyurtma haqida yo'lovchini ogohlantirish (taklif qilingan, qilinmagan).

## Muhit xususiyatlari
- Windows, Git Bash va PowerShell. Bash heredoc apostrofli matnda buziladi: fayllarni Write bilan yozing.
- Tarmoqda Falcongaze SecureTower HTTPS'ni ushlab qolishi mumkin. `CERTIFICATE_VERIFY_FAILED` chiqsa SSL tekshiruvini o'chirmang, `USE_SYSTEM_CA=1` qiling.
- Git repo yo'q. NLP testlari qoidalar bilan birga yozilgan, haqiqiy aniqlikni ko'rsatmaydi.
