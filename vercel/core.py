"""Linkster serverless core: Telegram helpers + yt-dlp download with fallbacks. No state is kept."""
import sys
import base64, hashlib, http.client, json, os, re, shutil, stat, subprocess, tempfile, time
from pathlib import Path
from urllib.parse import urlparse

import requests

TOKEN = os.environ["BOT_TOKEN"]
SECRET = hashlib.sha256(("linkster:" + TOKEN).encode()).hexdigest()[:40]  # webhook + worker auth
API = f"https://api.telegram.org/bot{TOKEN}"
MAX_BYTES = 49 * 1024 * 1024
MAX_DURATION = 60 * 60
DEADLINE = 270  # seconds, Vercel limit is 300
HERE = Path(__file__).parent
TMP = Path(tempfile.gettempdir())

URL_RE = re.compile(r"https?://[^\s<>\"']+", re.I)
# links typed or pasted without the scheme: instagram.com/reel/…, www.youtube.com/…, youtu.be/…
BARE_RE = re.compile(r"(?<![\w./@-])((?:www\.|m\.|music\.)?(?:youtube\.com|youtu\.be|youtube-nocookie\.com|"
                     r"instagram\.com|instagr\.am)/[^\s<>\"']+)", re.I)
ALLOWED = {"youtube.com": "yt", "m.youtube.com": "yt", "music.youtube.com": "yt", "youtu.be": "yt",
           "youtube-nocookie.com": "yt", "instagram.com": "ig", "instagr.am": "ig"}

T = {
    "ru": {
        "start": ("👋 <b>Привет!</b>\n\nПришли ссылку на видео из <b>YouTube</b> или <b>Instagram</b> "
                  "(Reels, посты, истории, Shorts), и я пришлю файл в <b>MP4</b> или <b>MP3</b>.\n\n"
                  "Лимит Telegram для ботов — 50 МБ: длинные видео сжимаются по качеству.\n"
                  "Я ничего не храню у себя: файл остаётся только в этом чате — перешли его куда нужно.\n\n"
                  "💡 Добавь меня в группу — буду отвечать видео на ссылки. В любом чате: <code>@linkster_bot ссылка</code>.\n\n"
                  "📢 Новости бота: @linkster_channel · ⭐ Поддержать бота: /support"),
        "choose": "Что скачать?", "mp4": "🎬 MP4 (видео)", "mp3": "🎵 MP3 (звук)",
        "no_url": "🔗 Пришли ссылку на YouTube или Instagram.",
        "bad_host": "😕 Поддерживаются только ссылки YouTube и Instagram.",
        "expired": "⌛ Ссылка не найдена, отправь её ещё раз.",
        "queue": "⏳ В очереди…", "checking": "🔎 Проверяю ссылку…", "download": "⬇️ Скачиваю…",
        "retry": "🔁 Пробую другой способ…", "upload": "📤 Отправляю…",
        "too_long": "⛔ Видео длиннее {m} мин — слишком большое для бота. Попробуй MP3.",
        "too_big": "⛔ Не уложился в лимит 50 МБ даже в минимальном качестве. Попробуй MP3.",
        "live": "⛔ Прямые эфиры не поддерживаются.",
        "private": "🔒 Видео недоступно: оно приватное или удалено.",
        "no_video": "📷 В этом посте нет видео, только фото. Пришли ссылку на Reels или пост с видео.",
        "age": "🔞 У видео возрастное ограничение: YouTube отдаёт его только аккаунтам 18+. Скачать не получится.",
        "geo": "🌍 Видео закрыто для страны, где стоит сервер бота. Скачать не получится.",
        "login": "🔐 {svc} не отдал видео без входа в аккаунт. Обычно это временно: попробуй через 10–15 минут.",
        "blocked": "🚧 Сервис блокирует загрузку с сервера. Попробуй через несколько минут.",
        "timeout": "⏱ Не успел обработать за отведённое время. Попробуй MP3 или более короткое видео.",
        "fail": "❌ Не получилось скачать. Проверь ссылку и попробуй ещё раз.",
        "credit": "Скачано с помощью @linkster_bot",
        "tg_timeout": "⏳ Telegram слишком долго принимает файл и не подтвердил отправку. Если видео не придёт в течение пары минут, пришли ссылку ещё раз.",
        "fallback_mp3": "📦 Видео не помещается в лимит Telegram для ботов (50 МБ), присылаю звук в MP3.",
        "photo_only_mp3": "🖼 В этом посте нет звука, только фото. Присылаю фото.",
        "skipped": "⚠️ Часть файлов больше 50 МБ, их Telegram не даёт отправить ботам: {n} шт.",
        "ig_audio": "🎵 Это ссылка на страницу звука, а не на видео. Открой сам Reels с этим звуком → «Поделиться» → «Копировать ссылку».",
        "ig_restricted": "🔞 Instagram показывает этот пост только вошедшим пользователям: у него ограничение по возрасту или аудитории, либо аккаунт закрыт. Без входа скачать его нельзя.",
        "promo_share": "📤 Поделиться ботом", "promo_off_btn": "🔕 Не присылать новости",
        "promo_off": "🔕 Готово, больше не буду присылать новости. Вернуть: /news",
        "promo_on": "🔔 Новости и полезные фишки снова включены. Отключить можно кнопкой под любым из них.",
        "nudge_group": ("👥 <b>Совет:</b> добавь меня в групповой чат — буду отвечать на ссылки самим видео, "
                        "и никому не придётся открывать Instagram или YouTube."),
        "nudge_group_btn": "➕ Добавить в группу",
        "advertise": ("📢 <b>Реклама в Linkster</b>\n\nАудитория: {users} пользователей, {active30} активных за 30 дней, "
                      "{dl30} скачиваний за 30 дней.\n\nФорматы:\n• строка спонсора после скачивания\n"
                      "• пост в рассылке по всем пользователям\n• пост в канале @linkster_channel\n\n"
                      "Связаться: @otabekpulatov"),
        "share_card": ("📥 <b>Linkster</b> — видео из Instagram и YouTube прямо в Telegram\n\n"
                       "• Reels, Shorts, сторис и фото\n• MP4 или MP3 в один тап\n• Работает в личке, группах и любом чате\n\n"
                       "Просто пришли ссылку 👇"),
        "share_card_title": "Отправить карточку Linkster", "share_card_desc": "Красивое приглашение с кнопкой",
        "share_open": "📥 Открыть Linkster",
        "rate_q": "🙌 Ты уже скачал несколько видео. Как тебе бот?",
        "rate_hi": "Спасибо! ❤️ Если не сложно — поделись ботом с другом, это очень помогает.",
        "rate_lo": "Спасибо за честность. Напиши одним сообщением, что улучшить — я прочитаю лично.",
        "fb_thanks": "Спасибо, передал разработчику 🙏",
        "retry_msg": ("🔁 Недавно у тебя не получилось скачать видео:\n{url}\n\n"
                      "Сейчас должно сработать — нажми, и я попробую ещё раз."),
        "retry_btn": "🔄 Скачать ещё раз",
        "iy_title": "▶️ Отправить видео с YouTube", "iy_desc": "Появится в чате через несколько секунд",
        "iy_wait": "⏳ Загружаю видео с YouTube…", "iy_btn": "⏳ Загружается… (нажми, если долго)",
        "no_audio": "🔇 В этом видео нет звуковой дорожки — MP3 сделать не из чего. Выбери MP4.",
        "ig_profile": "👤 Это ссылка на профиль, а не на пост. Открой нужный пост или Reels, нажми «Поделиться» → «Копировать ссылку» и пришли её.",
        "biz_on": ("✅ <b>Автозагрузка Instagram и YouTube включена.</b>\n\nКогда в личке пришлют или ты сам отправишь ссылку на Instagram (Reels, пост, фото, историю) или YouTube, "
                   "я отвечу на неё самим файлом от твоего имени.\n\nВыключить: Настройки → Telegram для бизнеса → Чат-боты → отключить @linkster_bot."),
        "biz_noreply": ("⚠️ Я подключён, но без права отвечать на сообщения. Открой Настройки → Telegram для бизнеса → Чат-боты → "
                        "@linkster_bot и включи «Отвечать на сообщения»."),
        "biz_off": "⏸ Автозагрузка Instagram и YouTube выключена.",
        "biz_fail": "⚠️ Не получилось отправить в личный чат файл по ссылке:\n{url}\n\n{reason}",
        "biz_help": ("🤖 <b>Автозагрузка Instagram и YouTube в личных чатах</b> (нужен Telegram Premium)\n\n"
                     "1. Настройки → Telegram для бизнеса → Чат-боты.\n2. Введи @linkster_bot и разреши «Отвечать на сообщения».\n"
                     "3. Выбери чаты, где бот будет работать.\n\nПосле этого на каждую ссылку на Instagram или YouTube в личных чатах (твою или собеседника) "
                     "я отвечу самим файлом от твоего имени. YouTube — до 50 МБ."),
        "done": "✅ Готово! Если бот пригодился — поделись им с друзьями 🙌",
        "share_btn": "↗️ Поделиться Linkster",
        "sup_btn": "⭐ Поддержать",
        "sup_ask": ("⭐ <b>Поддержать Linkster</b>\n\nБот бесплатный, без рекламы и без обязательных подписок — и таким останется. "
                    "Но серверы и прокси стоят денег. Если бот тебе помогает, можно поддержать его звёздами Telegram: "
                    "выбери сумму 👇\n\nСпасибо, что ты с нами 💜"),
        "sup_title": "Поддержка Linkster", "sup_desc": "Добровольная поддержка бота звёздами Telegram. Спасибо! 💜",
        "sup_thanks": "💜 Спасибо огромное за поддержку! Это реально помогает боту оставаться бесплатным.",
        "chan_line": "📢 Новости, фишки и обновления бота — в нашем канале @linkster_channel",
        "chan_btn": "📢 Канал Linkster",
        "sup_line": "⭐ Бот бесплатный и без рекламы. Нравится — поддержи звёздами 👇",
        "share_text": "Скачиваю видео из Instagram и YouTube прямо в Telegram — попробуй:",
        "group_hi": "👋 Привет! Кидайте сюда ссылки на Instagram или YouTube — я отвечу самим видео.",
        "inline_title": "📥 Отправить видео",
        "inline_yt": "YouTube в инлайне пока не работает — открой бота",
        "inline_help": "Вставь ссылку на Instagram после @linkster_bot",
        "inline_open": "Открыть Linkster",
        "story_gone": "⌛ История не найдена: она старше 24 часов, удалена или ссылка неверная. Актуальные можно скачать по ссылке на профиль: instagram.com/stories/<ник>/",
        "story_login": "🔐 Истории Instagram пока не скачиваются: Instagram отдаёт их только вошедшим пользователям. Посты и Reels работают как обычно.",
    },
    "uz": {
        "start": ("👋 <b>Salom!</b>\n\n<b>YouTube</b> yoki <b>Instagram</b> (Reels, post, hikoyalar, Shorts) havolasini yuboring — "
                  "men uni <b>MP4</b> yoki <b>MP3</b> qilib yuboraman.\n\n"
                  "Telegram botlar uchun limit — 50 MB: uzun videolar sifati pasaytiriladi.\n"
                  "Men hech narsa saqlamayman: fayl faqat shu chatda qoladi — kerakli joyga yuboring.\n\n"
                  "💡 Meni guruhga qo'shing — havolalarga video bilan javob beraman. Istalgan chatda: <code>@linkster_bot havola</code>.\n\n"
                  "📢 Bot yangiliklari: @linkster_channel · ⭐ Qo'llab-quvvatlash: /support"),
        "choose": "Nimani yuklab olay?", "mp4": "🎬 MP4 (video)", "mp3": "🎵 MP3 (ovoz)",
        "no_url": "🔗 YouTube yoki Instagram havolasini yuboring.",
        "bad_host": "😕 Faqat YouTube va Instagram havolalari qo'llab-quvvatlanadi.",
        "expired": "⌛ Havola topilmadi, qayta yuboring.",
        "queue": "⏳ Navbatda…", "checking": "🔎 Havola tekshirilmoqda…", "download": "⬇️ Yuklanmoqda…",
        "retry": "🔁 Boshqa usulni sinayapman…", "upload": "📤 Yuborilmoqda…",
        "too_long": "⛔ Video {m} daqiqadan uzun. MP3 ni sinab ko'ring.",
        "too_big": "⛔ Eng past sifatda ham 50 MB ga sig'maydi. MP3 ni sinab ko'ring.",
        "live": "⛔ Jonli efirlar qo'llab-quvvatlanmaydi.",
        "private": "🔒 Video mavjud emas: yopiq yoki o'chirilgan.",
        "no_video": "📷 Bu postda video yo'q, faqat rasm. Reels yoki videoli post havolasini yuboring.",
        "age": "🔞 Videoda yosh cheklovi bor: YouTube uni faqat 18+ akkauntlarga beradi. Yuklab bo'lmaydi.",
        "geo": "🌍 Video bot serveri joylashgan mamlakat uchun yopiq. Yuklab bo'lmaydi.",
        "login": "🔐 {svc} videoni akkauntga kirmasdan bermadi. Odatda vaqtinchalik: 10–15 daqiqadan so'ng urinib ko'ring.",
        "blocked": "🚧 Xizmat serverdan yuklashni bloklamoqda. Bir necha daqiqadan so'ng urinib ko'ring.",
        "timeout": "⏱ Ajratilgan vaqtda ulgurmadim. MP3 yoki qisqaroq videoni sinab ko'ring.",
        "fail": "❌ Yuklab bo'lmadi. Havolani tekshirib, qayta urinib ko'ring.",
        "tg_timeout": "⏳ Telegram faylni juda uzoq qabul qilmoqda va yuborilganini tasdiqlamadi. Video bir-ikki daqiqada kelmasa, havolani qayta yuboring.",
        "fallback_mp3": "📦 Video Telegram botlar limitiga (50 MB) sig'maydi, ovozni MP3 da yuboraman.",
        "photo_only_mp3": "🖼 Bu postda ovoz yo'q, faqat rasm. Rasmlarni yuboraman.",
        "skipped": "⚠️ Ba'zi fayllar 50 MB dan katta, Telegram botlarga ularni yuborishga ruxsat bermaydi: {n} ta.",
        "ig_audio": "🎵 Bu video emas, ovoz sahifasi havolasi. Shu ovozli Reels'ni oching → «Ulashish» → «Havolani nusxalash».",
        "ig_restricted": "🔞 Instagram bu postni faqat tizimga kirgan foydalanuvchilarga ko'rsatadi: yosh yoki auditoriya cheklovi bor yoki akkaunt yopiq. Kirishsiz yuklab bo'lmaydi.",
        "promo_share": "📤 Botni ulashish", "promo_off_btn": "🔕 Yangiliklar yubormang",
        "promo_off": "🔕 Bo'ldi, boshqa yangilik yubormayman. Qaytarish: /news",
        "promo_on": "🔔 Yangiliklar va foydali maslahatlar yana yoqildi. Istalganining ostidagi tugma bilan o'chirish mumkin.",
        "nudge_group": ("👥 <b>Maslahat:</b> meni guruh chatiga qo'shing — havolalarga videoning o'zi bilan javob beraman, "
                        "hech kim Instagram yoki YouTube'ni ochishi shart bo'lmaydi."),
        "nudge_group_btn": "➕ Guruhga qo'shish",
        "advertise": ("📢 <b>Linkster'da reklama</b>\n\nAuditoriya: {users} foydalanuvchi, 30 kunda {active30} faol, "
                      "30 kunda {dl30} yuklab olish.\n\nFormatlar:\n• yuklab olingandan keyin homiy qatori\n"
                      "• barcha foydalanuvchilarga xabar\n• @linkster_channel kanalida post\n\n"
                      "Bog'lanish: @otabekpulatov"),
        "share_card": ("📥 <b>Linkster</b> — Instagram va YouTube videolari to'g'ridan-to'g'ri Telegramda\n\n"
                       "• Reels, Shorts, storis va rasmlar\n• Bir bosishda MP4 yoki MP3\n• Lichkada, guruhlarda va istalgan chatda\n\n"
                       "Shunchaki havola yuboring 👇"),
        "share_card_title": "Linkster kartasini yuborish", "share_card_desc": "Tugmali chiroyli taklif",
        "share_open": "📥 Linkster'ni ochish",
        "rate_q": "🙌 Bir nechta video yuklab oldingiz. Bot sizga qanday?",
        "rate_hi": "Rahmat! ❤️ Qiyin bo'lmasa — botni do'stingizga ulashing, bu juda yordam beradi.",
        "rate_lo": "Samimiyligingiz uchun rahmat. Nimani yaxshilash kerakligini bitta xabarda yozing — o'zim o'qiyman.",
        "fb_thanks": "Rahmat, dasturchiga yetkazdim 🙏",
        "retry_msg": ("🔁 Yaqinda bu videoni yuklab bo'lmagan edi:\n{url}\n\n"
                      "Hozir chiqishi kerak — bosing, yana urinib ko'raman."),
        "retry_btn": "🔄 Qayta yuklab olish",
        "iy_title": "▶️ YouTube videosini yuborish", "iy_desc": "Bir necha soniyada chatda paydo bo'ladi",
        "iy_wait": "⏳ YouTube videosi yuklanmoqda…", "iy_btn": "⏳ Yuklanmoqda… (uzoq bo'lsa bosing)",
        "no_audio": "🔇 Bu videoda ovoz yo'q — MP3 qilib bo'lmaydi. MP4 ni tanlang.",
        "ig_profile": "👤 Bu post emas, profil havolasi. Kerakli post yoki Reels'ni oching, «Ulashish» → «Havolani nusxalash» ni bosing va yuboring.",
        "biz_on": ("✅ <b>Instagram avto-yuklash yoqildi.</b>\n\nShaxsiy chatda sizga yoki siz Instagram (Reels, post, rasm, hikoya) yoki YouTube havolasini yuborsangiz, "
                   "men sizning nomingizdan unga faylning o\'zi bilan javob beraman.\n\nO'chirish: Sozlamalar → Telegram Business → Chat-botlar → @linkster_bot ni uzing."),
        "biz_noreply": ("⚠️ Men ulandim, lekin xabarlarga javob berish huquqisiz. Sozlamalar → Telegram Business → Chat-botlar → "
                        "@linkster_bot ni ochib, «Xabarlarga javob berish» ni yoqing."),
        "biz_off": "⏸ Instagram avto-yuklash o'chirildi.",
        "biz_fail": "⚠️ Shaxsiy chatga havola bo'yicha fayl yuborib bo'lmadi:\n{url}\n\n{reason}",
        "biz_help": ("🤖 <b>Shaxsiy chatlarda Instagram va YouTube avto-yuklash</b> (Telegram Premium kerak)\n\n"
                     "1. Sozlamalar → Telegram Business → Chat-botlar.\n2. @linkster_bot ni kiriting va «Xabarlarga javob berish» ga ruxsat bering.\n"
                     "3. Bot ishlaydigan chatlarni tanlang.\n\nShundan so'ng shaxsiy chatlardagi har bir Instagram yoki YouTube havolasiga (sizniki yoki suhbatdoshniki) "
                     "men sizning nomingizdan faylning o'zi bilan javob beraman. YouTube — 50 MB gacha."),
        "done": "✅ Tayyor! Bot foydali bo'lsa — do'stlaringizga ulashing 🙌",
        "share_btn": "↗️ Linkster'ni ulashish",
        "sup_btn": "⭐ Qo'llab-quvvatlash",
        "sup_ask": ("⭐ <b>Linkster'ni qo'llab-quvvatlash</b>\n\nBot bepul, reklamasiz va majburiy obunasiz — shunday qoladi ham. "
                    "Lekin serverlar va proksi pul turadi. Bot sizga foydali bo'lsa, Telegram yulduzlari bilan qo'llab-quvvatlashingiz "
                    "mumkin: summani tanlang 👇\n\nBiz bilan ekaningiz uchun rahmat 💜"),
        "sup_title": "Linkster'ni qo'llab-quvvatlash", "sup_desc": "Botni Telegram yulduzlari bilan ixtiyoriy qo'llab-quvvatlash. Rahmat! 💜",
        "sup_thanks": "💜 Qo'llab-quvvatlaganingiz uchun katta rahmat! Bu botning bepul qolishiga haqiqatan yordam beradi.",
        "chan_line": "📢 Bot yangiliklari va foydali fishkalar — kanalimizda @linkster_channel",
        "chan_btn": "📢 Linkster kanali",
        "sup_line": "⭐ Bot bepul va reklamasiz. Yoqsa — yulduzlar bilan qo'llab-quvvatlang 👇",
        "share_text": "Instagram va YouTube videolarini to'g'ridan-to'g'ri Telegramga yuklayman — sinab ko'ring:",
        "group_hi": "👋 Salom! Bu yerga Instagram yoki YouTube havolalarini tashlang — men videoning o'zi bilan javob beraman.",
        "inline_title": "📥 Videoni yuborish",
        "inline_yt": "YouTube inline rejimda hozircha ishlamaydi — botni oching",
        "inline_help": "@linkster_bot dan keyin Instagram havolasini qo'ying",
        "inline_open": "Linkster'ni ochish",
        "story_gone": "⌛ Hikoya topilmadi: 24 soatdan eski, o'chirilgan yoki havola noto'g'ri. Joriy hikoyalarni profil havolasi orqali yuklash mumkin: instagram.com/stories/<nik>/",
        "story_login": "🔐 Instagram hikoyalari hozircha yuklanmaydi: Instagram ularni faqat tizimga kirgan foydalanuvchilarga beradi. Post va Reels odatdagidek ishlaydi.",
        "credit": "@linkster_bot yordamida yuklab olindi",
    },
}

# Short versions (Dec 2026): same meaning, fewer words.
T["ru"].update({
    "start": ("👋 <b>Привет!</b> Пришли ссылку из <b>YouTube</b> или <b>Instagram</b> (Reels, посты, истории, Shorts) — "
              "верну <b>MP4</b> или <b>MP3</b>.\n\n"
              "• Лимит Telegram — 50 МБ, длинные видео сжимаю\n"
              "• Ничего не храню: файл есть только в этом чате\n"
              "• Работаю в группах и в любом чате: <code>@linkster_bot ссылка</code>\n\n"
              "📢 Новости: @linkster_channel · ⭐ Поддержать: /support"),
    "bad_host": "😕 Только ссылки YouTube и Instagram.",
    "too_long": "⛔ Видео длиннее {m} мин — для бота слишком большое. Попробуй MP3.",
    "too_big": "⛔ Даже в минимальном качестве больше 50 МБ. Попробуй MP3.",
    "private": "🔒 Видео приватное или удалено.",
    "no_video": "📷 Тут только фото. Пришли ссылку на Reels или пост с видео.",
    "age": "🔞 Видео 18+: YouTube отдаёт его только взрослым аккаунтам. Скачать нельзя.",
    "geo": "🌍 Видео закрыто в стране сервера бота. Скачать нельзя.",
    "login": "🔐 {svc} не отдал видео без входа. Обычно временно — попробуй через 10–15 мин.",
    "blocked": "🚧 Сервис временно блокирует загрузку. Попробуй через пару минут.",
    "timeout": "⏱ Не успел. Попробуй MP3 или видео покороче.",
    "fail": "❌ Не получилось. Проверь ссылку и попробуй ещё раз.",
    "tg_timeout": "⏳ Telegram долго принимает файл. Не придёт за пару минут — пришли ссылку ещё раз.",
    "fallback_mp3": "📦 Видео больше 50 МБ (лимит Telegram) — присылаю звук в MP3.",
    "photo_only_mp3": "🖼 Тут нет звука, только фото. Присылаю фото.",
    "skipped": "⚠️ {n} файл(ов) больше 50 МБ — Telegram не даёт ботам их отправить.",
    "ig_audio": "🎵 Это страница звука, а не видео. Открой сам Reels → «Поделиться» → «Копировать ссылку».",
    "ig_restricted": "🔞 Instagram показывает этот пост только после входа (возраст, аудитория или закрытый аккаунт). Скачать нельзя.",
    "promo_off": "🔕 Больше не пришлю новости. Вернуть: /news",
    "promo_on": "🔔 Новости снова включены.",
    "nudge_group": "👥 <b>Совет:</b> добавь меня в группу — буду отвечать на ссылки самим видео.",
    "advertise": ("📢 <b>Реклама в Linkster</b>\n\n{users} пользователей · {active30} активных и {dl30} скачиваний за 30 дней.\n\n"
                  "• строка спонсора после скачивания\n• пост в рассылке\n• пост в @linkster_channel\n\nСвязь: @otabekpulatov"),
    "share_card": ("📥 <b>Linkster</b> — видео из Instagram и YouTube в Telegram\n\n"
                   "• Reels, Shorts, сторис, фото\n• MP4 или MP3 в один тап\n• В личке, группах и любом чате\n\nПросто пришли ссылку 👇"),
    "rate_q": "🙌 Как тебе бот?",
    "rate_hi": "Спасибо! ❤️ Поделись ботом с другом — это очень помогает.",
    "rate_lo": "Спасибо за честность. Напиши одним сообщением, что улучшить — прочитаю лично.",
    "retry_msg": "🔁 Недавно не получилось скачать:\n{url}\n\nСейчас должно сработать — нажми.",
    "no_audio": "🔇 В видео нет звука — MP3 не из чего. Выбери MP4.",
    "ig_profile": "👤 Это профиль, а не пост. Открой пост или Reels → «Поделиться» → «Копировать ссылку».",
    "biz_on": ("✅ <b>Автозагрузка включена.</b>\n\nНа ссылки Instagram и YouTube в личных чатах (твои и собеседника) "
               "отвечу файлом от твоего имени.\n\nВыключить: Настройки → Telegram для бизнеса → Чат-боты."),
    "biz_noreply": "⚠️ Нет права отвечать. Настройки → Telegram для бизнеса → Чат-боты → @linkster_bot → включи «Отвечать на сообщения».",
    "biz_off": "⏸ Автозагрузка выключена.",
    "biz_fail": "⚠️ Не получилось отправить файл в личный чат:\n{url}\n\n{reason}",
    "biz_help": ("🤖 <b>Автозагрузка в личных чатах</b> (нужен Premium)\n\n"
                 "1. Настройки → Telegram для бизнеса → Чат-боты\n2. Введи @linkster_bot, разреши «Отвечать на сообщения»\n"
                 "3. Выбери чаты\n\nНа каждую ссылку Instagram или YouTube отвечу файлом от твоего имени. YouTube — до 50 МБ."),
    "done": "✅ Готово!",
    "sup_ask": ("⭐ <b>Поддержать Linkster</b>\n\nБот бесплатный, без рекламы и подписок — и таким останется. "
                "Но серверы стоят денег. Помогает бот — поддержи звёздами 👇"),
    "sup_desc": "Добровольная поддержка бота звёздами. Спасибо! 💜",
    "sup_thanks": "💜 Спасибо! Это помогает боту оставаться бесплатным.",
    "chan_line": "📢 Новости и фишки бота — @linkster_channel",
    "sup_line": "⭐ Бот бесплатный. Нравится — поддержи звёздами 👇",
    "share_text": "Качаю видео из Instagram и YouTube прямо в Telegram — попробуй:",
    "group_hi": "👋 Кидайте ссылки Instagram или YouTube — отвечу самим видео.",
    "story_gone": "⌛ История не найдена: старше 24 ч, удалена или ссылка неверная. Свежие — по ссылке instagram.com/stories/<ник>/",
    "story_login": "🔐 Истории сейчас не качаются: Instagram отдаёт их только после входа. Посты и Reels работают.",
})
T["uz"].update({
    "start": ("👋 <b>Salom!</b> <b>YouTube</b> yoki <b>Instagram</b> (Reels, post, hikoya, Shorts) havolasini yuboring — "
              "<b>MP4</b> yoki <b>MP3</b> qaytaraman.\n\n"
              "• Telegram limiti — 50 MB, uzun videolarni siqaman\n"
              "• Hech narsa saqlamayman: fayl faqat shu chatda\n"
              "• Guruhlarda va istalgan chatda: <code>@linkster_bot havola</code>\n\n"
              "📢 Yangiliklar: @linkster_channel · ⭐ Qo'llab-quvvatlash: /support"),
    "bad_host": "😕 Faqat YouTube va Instagram havolalari.",
    "too_long": "⛔ Video {m} daqiqadan uzun. MP3 ni sinang.",
    "too_big": "⛔ Eng past sifatda ham 50 MB dan katta. MP3 ni sinang.",
    "no_video": "📷 Bu yerda faqat rasm. Reels yoki videoli post havolasini yuboring.",
    "age": "🔞 Video 18+: YouTube uni faqat kattalar akkauntiga beradi. Yuklab bo'lmaydi.",
    "geo": "🌍 Video bot serveri mamlakatida yopiq. Yuklab bo'lmaydi.",
    "login": "🔐 {svc} videoni kirishsiz bermadi. Odatda vaqtinchalik — 10–15 daqiqadan so'ng urining.",
    "blocked": "🚧 Xizmat yuklashni vaqtincha bloklayapti. Bir-ikki daqiqadan so'ng urining.",
    "timeout": "⏱ Ulgurmadim. MP3 yoki qisqaroq videoni sinang.",
    "fail": "❌ Bo'lmadi. Havolani tekshirib, qayta urining.",
    "tg_timeout": "⏳ Telegram faylni uzoq qabul qilyapti. Bir-ikki daqiqada kelmasa, havolani qayta yuboring.",
    "fallback_mp3": "📦 Video 50 MB dan katta (Telegram limiti) — ovozni MP3 da yuboraman.",
    "photo_only_mp3": "🖼 Ovoz yo'q, faqat rasm. Rasmlarni yuboraman.",
    "skipped": "⚠️ {n} ta fayl 50 MB dan katta — Telegram botlarga yuborishga ruxsat bermaydi.",
    "ig_audio": "🎵 Bu video emas, ovoz sahifasi. Reels'ni oching → «Ulashish» → «Havolani nusxalash».",
    "ig_restricted": "🔞 Instagram bu postni faqat kirgandan keyin ko'rsatadi (yosh, auditoriya yoki yopiq akkaunt). Yuklab bo'lmaydi.",
    "promo_off": "🔕 Boshqa yangilik yubormayman. Qaytarish: /news",
    "promo_on": "🔔 Yangiliklar yana yoqildi.",
    "nudge_group": "👥 <b>Maslahat:</b> meni guruhga qo'shing — havolalarga videoning o'zi bilan javob beraman.",
    "advertise": ("📢 <b>Linkster'da reklama</b>\n\n{users} foydalanuvchi · 30 kunda {active30} faol va {dl30} yuklab olish.\n\n"
                  "• yuklab olgandan keyin homiy qatori\n• xabarnoma\n• @linkster_channel'da post\n\nAloqa: @otabekpulatov"),
    "share_card": ("📥 <b>Linkster</b> — Instagram va YouTube videolari Telegramda\n\n"
                   "• Reels, Shorts, storis, rasm\n• Bir bosishda MP4 yoki MP3\n• Lichka, guruh va istalgan chatda\n\nHavola yuboring 👇"),
    "rate_q": "🙌 Bot sizga qanday?",
    "rate_hi": "Rahmat! ❤️ Botni do'stingizga ulashing — bu juda yordam beradi.",
    "rate_lo": "Rahmat. Nimani yaxshilash kerakligini bitta xabarda yozing — o'zim o'qiyman.",
    "retry_msg": "🔁 Yaqinda yuklab bo'lmagan edi:\n{url}\n\nHozir chiqishi kerak — bosing.",
    "no_audio": "🔇 Videoda ovoz yo'q — MP3 bo'lmaydi. MP4 ni tanlang.",
    "ig_profile": "👤 Bu profil, post emas. Post yoki Reels'ni oching → «Ulashish» → «Havolani nusxalash».",
    "biz_on": ("✅ <b>Avto-yuklash yoqildi.</b>\n\nShaxsiy chatlardagi Instagram va YouTube havolalariga (sizniki va suhbatdoshniki) "
               "nomingizdan fayl bilan javob beraman.\n\nO'chirish: Sozlamalar → Telegram Business → Chat-botlar."),
    "biz_noreply": "⚠️ Javob berish huquqi yo'q. Sozlamalar → Telegram Business → Chat-botlar → @linkster_bot → «Xabarlarga javob berish» ni yoqing.",
    "biz_fail": "⚠️ Shaxsiy chatga fayl yuborib bo'lmadi:\n{url}\n\n{reason}",
    "biz_help": ("🤖 <b>Shaxsiy chatlarda avto-yuklash</b> (Premium kerak)\n\n"
                 "1. Sozlamalar → Telegram Business → Chat-botlar\n2. @linkster_bot ni kiriting, «Xabarlarga javob berish» ga ruxsat bering\n"
                 "3. Chatlarni tanlang\n\nHar bir Instagram yoki YouTube havolasiga nomingizdan fayl bilan javob beraman. YouTube — 50 MB gacha."),
    "done": "✅ Tayyor!",
    "sup_ask": ("⭐ <b>Linkster'ni qo'llab-quvvatlash</b>\n\nBot bepul, reklamasiz va obunasiz — shunday qoladi. "
                "Lekin serverlar pul turadi. Foydali bo'lsa — yulduzlar bilan qo'llab-quvvatlang 👇"),
    "sup_desc": "Botni yulduzlar bilan ixtiyoriy qo'llab-quvvatlash. Rahmat! 💜",
    "sup_thanks": "💜 Rahmat! Bu botning bepul qolishiga yordam beradi.",
    "chan_line": "📢 Bot yangiliklari va fishkalari — @linkster_channel",
    "sup_line": "⭐ Bot bepul. Yoqsa — yulduzlar bilan qo'llab-quvvatlang 👇",
    "share_text": "Instagram va YouTube videolarini Telegramga yuklayman — sinab ko'ring:",
    "group_hi": "👋 Instagram yoki YouTube havolalarini tashlang — videoning o'zi bilan javob beraman.",
    "story_gone": "⌛ Hikoya topilmadi: 24 soatdan eski, o'chirilgan yoki havola noto'g'ri. Yangilari — instagram.com/stories/<nik>/ orqali",
    "story_login": "🔐 Hikoyalar hozir yuklanmaydi: Instagram ularni faqat kirgandan keyin beradi. Post va Reels ishlaydi.",
})

# English: for everyone whose Telegram language is not Russian-family or Uzbek.
T["en"] = {
    "start": ("👋 <b>Hi!</b> Send a link from <b>YouTube</b> or <b>Instagram</b> (Reels, posts, stories, Shorts) — "
              "I'll send back <b>MP4</b> or <b>MP3</b>.\n\n"
              "• Telegram's bot limit is 50 MB, long videos get compressed\n"
              "• I store nothing: the file lives only in this chat\n"
              "• Works in groups and any chat: <code>@linkster_bot link</code>\n\n"
              "📢 News: @linkster_channel · ⭐ Support: /support"),
    "choose": "What to download?", "mp4": "🎬 MP4 (video)", "mp3": "🎵 MP3 (audio)",
    "no_url": "🔗 Send a YouTube or Instagram link.",
    "bad_host": "😕 Only YouTube and Instagram links.",
    "expired": "⌛ Link not found, send it again.",
    "queue": "⏳ In queue…", "checking": "🔎 Checking the link…", "download": "⬇️ Downloading…",
    "retry": "🔁 Trying another way…", "upload": "📤 Sending…",
    "too_long": "⛔ Video is longer than {m} min — too big for a bot. Try MP3.",
    "too_big": "⛔ Over 50 MB even at the lowest quality. Try MP3.",
    "live": "⛔ Live streams aren't supported.",
    "private": "🔒 The video is private or deleted.",
    "no_video": "📷 Photos only here. Send a Reels or video post link.",
    "age": "🔞 18+ video: YouTube gives it only to adult accounts. Can't download.",
    "geo": "🌍 The video is blocked in the bot server's country. Can't download.",
    "login": "🔐 {svc} wouldn't give the video without login. Usually temporary — try in 10–15 min.",
    "blocked": "🚧 The service is blocking downloads for now. Try in a couple of minutes.",
    "timeout": "⏱ Ran out of time. Try MP3 or a shorter video.",
    "fail": "❌ Didn't work. Check the link and try again.",
    "credit": "Downloaded with @linkster_bot",
    "tg_timeout": "⏳ Telegram is slow to accept the file. If it doesn't arrive in a couple of minutes, send the link again.",
    "fallback_mp3": "📦 Video is over 50 MB (Telegram's limit) — sending the audio as MP3.",
    "photo_only_mp3": "🖼 No audio here, only photos. Sending the photos.",
    "skipped": "⚠️ {n} file(s) over 50 MB — Telegram doesn't let bots send them.",
    "ig_audio": "🎵 That's an audio page, not a video. Open the Reels itself → Share → Copy link.",
    "ig_restricted": "🔞 Instagram shows this post only to logged-in users (age, audience or private account). Can't download.",
    "promo_share": "📤 Share the bot", "promo_off_btn": "🔕 No more news",
    "promo_off": "🔕 No more news from me. Turn back on: /news",
    "promo_on": "🔔 News is back on.",
    "nudge_group": "👥 <b>Tip:</b> add me to a group — I'll reply to links with the video itself.",
    "nudge_group_btn": "➕ Add to a group",
    "advertise": ("📢 <b>Advertise in Linkster</b>\n\n{users} users · {active30} active and {dl30} downloads in 30 days.\n\n"
                  "• sponsor line after downloads\n• broadcast post\n• post in @linkster_channel\n\nContact: @otabekpulatov"),
    "share_card": ("📥 <b>Linkster</b> — Instagram and YouTube videos in Telegram\n\n"
                   "• Reels, Shorts, stories, photos\n• MP4 or MP3 in one tap\n• In DMs, groups and any chat\n\nJust send a link 👇"),
    "share_card_title": "Send the Linkster card", "share_card_desc": "A neat invite with a button",
    "share_open": "📥 Open Linkster",
    "rate_q": "🙌 How do you like the bot?",
    "rate_hi": "Thanks! ❤️ Share the bot with a friend — it helps a lot.",
    "rate_lo": "Thanks for being honest. Tell me in one message what to improve — I read it myself.",
    "fb_thanks": "Thanks, passed it to the developer 🙏",
    "retry_msg": "🔁 A download failed recently:\n{url}\n\nIt should work now — tap.",
    "retry_btn": "🔄 Download again",
    "iy_title": "▶️ Send a YouTube video", "iy_desc": "Appears in the chat in a few seconds",
    "iy_wait": "⏳ Loading the YouTube video…", "iy_btn": "⏳ Loading… (tap if slow)",
    "no_audio": "🔇 The video has no sound — nothing to make MP3 from. Choose MP4.",
    "ig_profile": "👤 That's a profile, not a post. Open the post or Reels → Share → Copy link.",
    "biz_on": ("✅ <b>Auto-download is on.</b>\n\nI'll answer Instagram and YouTube links in your private chats (yours and the other person's) "
               "with the file, on your behalf.\n\nTurn off: Settings → Telegram Business → Chatbots."),
    "biz_noreply": "⚠️ No permission to reply. Settings → Telegram Business → Chatbots → @linkster_bot → enable “Reply to messages”.",
    "biz_off": "⏸ Auto-download is off.",
    "biz_fail": "⚠️ Couldn't send the file to the private chat:\n{url}\n\n{reason}",
    "biz_help": ("🤖 <b>Auto-download in private chats</b> (needs Premium)\n\n"
                 "1. Settings → Telegram Business → Chatbots\n2. Enter @linkster_bot, allow “Reply to messages”\n"
                 "3. Pick the chats\n\nI'll answer every Instagram or YouTube link with the file, on your behalf. YouTube — up to 50 MB."),
    "done": "✅ Done!",
    "share_btn": "↗️ Share Linkster", "sup_btn": "⭐ Support",
    "sup_ask": ("⭐ <b>Support Linkster</b>\n\nThe bot is free, with no ads or subscriptions — and it'll stay that way. "
                "But servers cost money. If it helps you, support it with Stars 👇"),
    "sup_title": "Support Linkster", "sup_desc": "Voluntary support with Telegram Stars. Thank you! 💜",
    "sup_thanks": "💜 Thank you! This keeps the bot free.",
    "chan_line": "📢 Bot news and tips — @linkster_channel", "chan_btn": "📢 Linkster channel",
    "sup_line": "⭐ The bot is free. Like it? Support with Stars 👇",
    "share_text": "I download Instagram and YouTube videos right in Telegram — try it:",
    "group_hi": "👋 Drop Instagram or YouTube links here — I'll reply with the video itself.",
    "inline_title": "📥 Send video", "inline_yt": "YouTube inline doesn't work yet — open the bot",
    "inline_help": "Paste an Instagram link after @linkster_bot", "inline_open": "Open Linkster",
    "story_gone": "⌛ Story not found: older than 24 h, deleted, or a wrong link. Fresh ones — via instagram.com/stories/<username>/",
    "story_login": "🔐 Stories can't be downloaded right now: Instagram shows them only after login. Posts and Reels work.",
}



RU_FAMILY = ("ru", "uk", "be", "kk", "ky", "tg", "tk", "az", "hy", "ka")


def lang_of(user: dict) -> str:
    """Telegram app language: Uzbek -> uz; Russian and the post-Soviet languages (read Russian) or unknown -> ru;
    anything else -> en."""
    code = (user.get("language_code") or "").lower()
    if code.startswith("uz"):
        return "uz"
    if not code or code.split("-")[0] in RU_FAMILY:
        return "ru"
    return "en"


def clean_url(text):
    m = URL_RE.search(text or "")
    if m:
        url = m.group(0)
    else:
        b = BARE_RE.search(text or "")
        if not b:
            return None, "no_url"
        url = "https://" + b.group(1)
    url = url.rstrip(".,);]»")
    host = (urlparse(url).hostname or "").lower()
    host = host[4:] if host.startswith("www.") else host
    kind = ALLOWED.get(host)
    if kind == "ig" and urlparse(url).path.startswith(("/share/", "/s/share")):
        url = resolve_share(url)
    return (url, kind) if kind else (None, "bad_host")


def resolve_share(url):
    """Instagram's mobile 'Share' gives instagram.com/share/<code>: a redirect to the real /reel/ or /p/ link.
    Follow it (no login needed); on any failure keep the original link."""
    cur = url
    try:
        for _ in range(4):
            r = requests.get(cur, allow_redirects=False, timeout=8,
                             headers={"User-Agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X)"})
            loc = r.headers.get("Location")
            if r.status_code not in (301, 302, 303, 307, 308) or not loc:
                break
            cur = requests.compat.urljoin(cur, loc)
            if "/share/" not in urlparse(cur).path:
                break
        if "login" in urlparse(cur).path:
            return url
        return cur
    except Exception as e:
        trace(f"[share] resolve failed {repr(e)[:150]}")
        return url


def classify_error(err: str) -> str:
    e = err.lower()
    if "there is no video in this post" in e:
        return "no_video"
    if any(s in e for s in ("age-restricted", "age restricted", "confirm your age", "inappropriate for some users",
                            "isn't available to everyone", "can't be seen by certain audiences")):
        return "age"
    if any(s in e for s in ("not available in your country", "geo restrict", "geo-restrict", "blocked it in your country",
                            "not made this video available in your country")):
        return "geo"
    if any(s in e for s in ("private video", "this account is private", "has been removed", "video unavailable")):
        return "private"
    if "no video formats found" in e:
        return "login"
    if any(s in e for s in ("login required", "log in", "sign in", "cookies", "rate-limit", "rate limit",
                            "empty media response", "confirm you")):
        return "login"
    if any(s in e for s in ("private", "unavailable", "removed", "not available", "geo", "country",
                            "members-only", "does not exist", "no video", "age")):
        return "private"
    if any(s in e for s in ("403", "429", "too many requests", "bot")):
        return "blocked"
    return "fail"


# ---------- Telegram ----------
_NO_RETRY = ("answerCallbackQuery", "answerInlineQuery", "sendChatAction")


def tg(method, **data):
    """Telegram Bot API call. Network drops (connection reset / timeout before a reply), 429 flood waits and
    5xx are retried up to 3 times; Telegram errors like 400/403 are returned at once."""
    tries = 1 if method in _NO_RETRY else 3
    last = {"ok": False, "description": "no attempt"}
    for i in range(tries):
        try:
            r = requests.post(f"{API}/{method}", json=data, timeout=20)
            try:
                j = r.json()
            except ValueError:
                j = {"ok": False, "error_code": r.status_code, "description": r.text[:200]}
        except requests.exceptions.ConnectionError as e:
            last = {"ok": False, "network": True, "description": str(e)}
            time.sleep(1.5 * (i + 1))
            continue
        except Exception as e:
            return {"ok": False, "network": True, "description": str(e)}
        code = j.get("error_code") or 0
        if j.get("ok") or i == tries - 1 or not (code == 429 or code >= 500):
            return j
        last = j
        wait = ((j.get("parameters") or {}).get("retry_after") or 2) if code == 429 else 2 * (i + 1)
        time.sleep(min(wait, 15))
    return last


REPLY = {}   # {"message_id": ...}: media of the current job is sent as a reply to the link


BIZ = {}     # {"business_connection_id": ...}: send on the user's behalf (Telegram Business)


def _reply():
    return {"message_id": REPLY["message_id"], "allow_sending_without_reply": True} if REPLY else None


def tg_upload(method, field, path: Path, timeout=200, **data):
    """Upload a file. A 5xx or a timeout does NOT mean failure: Telegram often finishes
    processing a big file after its gateway gave up, so such results are marked uncertain."""
    t = time.time()
    if _reply() and "reply_parameters" not in data:
        data["reply_parameters"] = json.dumps(_reply())
    data.update(BIZ)
    try:
        with open(path, "rb") as f:
            r = requests.post(f"{API}/{method}", data=data, files={field: (path.name, f)}, timeout=timeout)
        print(f"[upload] {method} {path.stat().st_size} B in {time.time() - t:.1f}s -> {r.status_code}", file=sys.stderr, flush=True)
        try:
            j = r.json()
        except ValueError:
            j = {"ok": False, "error_code": r.status_code, "description": r.text[:200]}
    except requests.RequestException as e:
        return {"ok": False, "uncertain": True, "description": repr(e)[:200]}
    if not j.get("ok") and (j.get("error_code") or 0) >= 500:
        j["uncertain"] = True
    return j


def send_media(chat_id, files, caption, timeout):
    """files: [(Path, 'photo'|'video')]. One file -> sendPhoto/sendVideo; more -> albums of 10.
    Returns the last Telegram result; 'uncertain' results count as delivered."""
    last = {"ok": True}
    if len(files) == 1:
        p, t = files[0]
        if t == "photo":
            last = tg_upload("sendPhoto", "photo", p, timeout=timeout, chat_id=chat_id, caption=caption)
            if not last.get("ok") and not last.get("uncertain"):
                last = tg_upload("sendDocument", "document", p, timeout=timeout, chat_id=chat_id, caption=caption)
        else:
            t = time.time()
            last = tg_upload("sendVideo", "video", p, timeout=min(timeout, 110), chat_id=chat_id, caption=caption, supports_streaming="true")
            if not last.get("ok") and timeout - (time.time() - t) > 40:
                last = tg_upload("sendDocument", "document", p, timeout=timeout - (time.time() - t), chat_id=chat_id, caption=caption)
        return last
    for start in range(0, len(files), 10):
        chunk = files[start:start + 10]
        if len(chunk) == 1:   # Telegram albums need 2+ items
            last = send_media(chat_id, chunk, caption if start == 0 else "", timeout)
            continue
        media, handles = [], {}
        try:
            for i, (p, t) in enumerate(chunk):
                m = {"type": t, "media": f"attach://f{i}"}
                if t == "video":
                    m["supports_streaming"] = True
                if i == 0 and start == 0 and caption:
                    m["caption"] = caption
                media.append(m)
                handles[f"f{i}"] = (p.name, open(p, "rb"))
            try:
                form = {"chat_id": chat_id, "media": json.dumps(media)}
                if _reply():
                    form["reply_parameters"] = json.dumps(_reply())
                form.update(BIZ)
                r = requests.post(f"{API}/sendMediaGroup", data=form,
                                  files=handles, timeout=timeout)
                last = r.json() if r.text.lstrip().startswith("{") else {"ok": False, "error_code": r.status_code}
            except requests.RequestException as e:
                last = {"ok": False, "uncertain": True, "description": repr(e)[:200]}
            if not last.get("ok") and (last.get("error_code") or 0) >= 500:
                last["uncertain"] = True
        finally:
            for _, (_, f) in handles.items():
                f.close()
        if not last.get("ok") and not last.get("uncertain"):
            return last
    return last


def deliver(method, field, path: Path, budget, **data):
    """Upload with one fallback: a refused or timed-out sendAudio/sendVideo is sent again as a plain
    document (Telegram does no media processing on documents). Never runs past `budget` seconds."""
    t = time.time()
    r = tg_upload(method, field, path, timeout=max(20, min(budget, 110)), **data)
    left = budget - (time.time() - t)
    if not r.get("ok") and method != "sendDocument" and left > 40:
        print(f"[upload] {method} failed ({r.get('description', '')}), retry as document", file=sys.stderr, flush=True)
        r = tg_upload("sendDocument", "document", path, timeout=left,
                      chat_id=data.get("chat_id"), caption=data.get("caption", ""))
    r["_size"], r["_secs"] = path.stat().st_size, round(time.time() - t, 1)
    return r


def send_by_url(chat_id, items, caption):
    """Let Telegram fetch the media itself (photos <= 5 MB, videos <= 20 MB by URL). Albums of up to 10.
    Returns True only when every message was accepted."""
    t = time.time()
    try:
        for start in range(0, len(items), 10):
            chunk, cap = items[start:start + 10], caption if start == 0 else ""
            if len(chunk) == 1:
                it = chunk[0]
                m = "sendVideo" if it["type"] == "video" else "sendPhoto"
                d = {"chat_id": chat_id, it["type"]: it["url"], "caption": cap}
                if it["type"] == "video":
                    d["supports_streaming"] = True
                if _reply():
                    d["reply_parameters"] = _reply()
                d.update(BIZ)
                r = requests.post(f"{API}/{m}", json=d, timeout=60).json()
            else:
                media = [{"type": it["type"], "media": it["url"], **({"caption": cap} if i == 0 and cap else {})}
                         for i, it in enumerate(chunk)]
                body = {"chat_id": chat_id, "media": media, **({"reply_parameters": _reply()} if _reply() else {}), **BIZ}
                r = requests.post(f"{API}/sendMediaGroup", json=body, timeout=90).json()
            if not r.get("ok"):
                print(f"[by-url] refused: {str(r)[:200]}", file=sys.stderr, flush=True)
                return False if start == 0 else "partial"
        print(f"[by-url] {len(items)} item(s) in {time.time() - t:.1f}s", file=sys.stderr, flush=True)
        return True
    except Exception as e:
        print(f"[by-url] error {repr(e)[:200]}", file=sys.stderr, flush=True)
        return False


def to_mp3(src: Path, out: Path, kbps):
    r = subprocess.run([str(TMP / "ffmpeg"), "-y", "-i", str(src), "-vn", "-codec:a", "libmp3lame",
                        "-b:a", f"{kbps}k", str(out)], capture_output=True, timeout=200)
    if r.returncode != 0 or not out.exists():
        err = r.stderr[-300:].decode(errors='ignore')
        if "does not contain any stream" in err or "matches no streams" in err:
            raise JobError("no_audio", detail="ffmpeg: no audio track")
        raise JobError("fail", detail=f"ffmpeg: {err}")
    return out


def media_duration(src: Path):
    """Seconds, read from ffmpeg's banner (no ffprobe in the bundle)."""
    r = subprocess.run([str(TMP / "ffmpeg"), "-i", str(src)], capture_output=True, timeout=30)
    m = re.search(rb"Duration: (\d+):(\d+):(\d+\.\d+)", r.stderr)
    return int(m[1]) * 3600 + int(m[2]) * 60 + float(m[3]) if m else 0.0


def shrink_video(src: Path, out: Path, limit=MAX_BYTES, budget=150):
    """Re-encode a video that is over Telegram's bot limit so it fits: bitrate from the size budget,
    at most 720p, fast preset. Returns out, or raises JobError('too_big')."""
    dur = media_duration(src)
    if not dur:
        raise JobError("too_big", detail="shrink: unknown duration")
    total_kbps = int(limit * 0.92 * 8 / 1000 / dur)
    v_kbps = total_kbps - 96
    if v_kbps < 250:          # would be unwatchable
        raise JobError("too_big", detail=f"shrink: {dur:.0f}s needs {v_kbps} kbps")
    cmd = [str(TMP / "ffmpeg"), "-y", "-i", str(src), "-vf", "scale='min(720,iw)':-2", "-c:v", "libx264",
           "-preset", "veryfast", "-b:v", f"{v_kbps}k", "-maxrate", f"{int(v_kbps * 1.3)}k",
           "-bufsize", f"{v_kbps * 2}k", "-c:a", "aac", "-b:a", "96k", "-movflags", "+faststart", str(out)]
    r = subprocess.run(cmd, capture_output=True, timeout=budget)
    if r.returncode != 0 or not out.exists() or out.stat().st_size > limit:
        raise JobError("too_big", detail=f"shrink failed: {r.stderr[-200:].decode(errors='ignore')}")
    return out


def fetch_story_retry(url, tries=3):
    """Stories need the session; Instagram throttles some residential IPs (429), so try a few fresh ones."""
    import ig
    errs = []
    for n in range(tries if proxy() else 1):
        if n:
            new_proxy_session()
        try:
            return ig.fetch_story(url, cookies_file(), proxy())
        except ig.IGError as e:
            errs.append(e.detail)
            if e.key != "blocked":
                raise
    raise ig.IGError("blocked", " || ".join(errs)[:900])


def kick_worker(payload: dict):
    """Fire-and-forget POST to /api/worker (must outlive this request)."""
    host = os.environ.get("VERCEL_PROJECT_PRODUCTION_URL") or os.environ["VERCEL_URL"]
    body = json.dumps({**payload, "secret": SECRET})
    c = http.client.HTTPSConnection(host, timeout=8)
    c.request("POST", "/api/worker", body, {"Content-Type": "application/json"})
    try:
        c.sock.settimeout(1.5)
        c.getresponse()
    except Exception:
        pass
    finally:
        try:
            c.close()
        except Exception:
            pass


def who(user):
    """Public Telegram profile fields to store next to the numeric ID."""
    user = user or {}
    return {k: user.get(k) for k in ("first_name", "last_name", "username") if user.get(k)}


_CRED_RE = re.compile(r"(?:[a-z0-9+.-]+://)?[^\s'\"()]*:[^\s'\"()]*@(?:gw\.)?[a-z0-9.-]*(?:dataimpulse|proxy)[a-z0-9.-]*(?::\d+)?",
                      re.I)


def redact(v):
    """Never let proxy credentials reach logs, the database or Telegram."""
    if not isinstance(v, str) or not v:
        return v
    v = _CRED_RE.sub("<proxy>", v)
    raw = os.environ.get("PROXY_URL") or ""
    if "@" in raw:
        cred = raw.split("://", 1)[-1].rsplit("@", 1)[0]
        for part in {cred, *cred.split(":", 1)}:
            if len(part) >= 6:
                v = v.replace(part, "<proxy>")
    return v


def log(kind, user_id=None, **kw):
    """Fire metrics event to Supabase. Never raises, never blocks long."""
    kw = {k: redact(v) for k, v in kw.items()}
    url, key = os.environ.get("SUPABASE_URL"), os.environ.get("SUPABASE_KEY")
    if not (url and key and os.environ.get("LOG_KEY")):
        return
    try:
        requests.post(f"{url}/rest/v1/rpc/linkster_log", timeout=3,
                      headers={"apikey": key, "Content-Type": "application/json"},
                      json={"p_key": os.environ["LOG_KEY"], "p": {"kind": kind, "user_id": user_id, **kw}})
    except Exception as e:
        print("log failed", repr(e))


def verify_init_data(init_data: str, max_age=86400):
    """Validate Telegram WebApp initData. Returns user dict or None."""
    import hmac
    from urllib.parse import parse_qsl
    try:
        pairs = dict(parse_qsl(init_data, keep_blank_values=True))
        got = pairs.pop("hash", "")
        check = "\n".join(f"{k}={v}" for k, v in sorted(pairs.items()))
        secret = hmac.new(b"WebAppData", TOKEN.encode(), hashlib.sha256).digest()
        calc = hmac.new(secret, check.encode(), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(calc, got):
            return None
        if time.time() - int(pairs.get("auth_date", "0")) > max_age:
            return None
        return json.loads(pairs["user"])
    except Exception:
        return None


# ---------- tools ----------
def _exe(src: Path, name: str) -> str:
    dst = TMP / name
    if not dst.exists():
        shutil.copy(src, dst)
        dst.chmod(dst.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    return str(dst)


def tools():
    import imageio_ffmpeg
    ff = _exe(Path(imageio_ffmpeg.get_ffmpeg_exe()), "ffmpeg")
    qjs = _exe(HERE / "bin" / "qjs", "qjs")
    return ff, qjs


# ---------- small key-value store in Supabase (cookies, alert throttling) ----------
def _rpc(fn, **params):
    url, key = os.environ.get("SUPABASE_URL"), os.environ.get("SUPABASE_KEY")
    if not (url and key and os.environ.get("LOG_KEY")):
        return None
    r = requests.post(f"{url}/rest/v1/rpc/{fn}", timeout=8, json={"p_key": os.environ["LOG_KEY"], **params},
                      headers={"apikey": key, "Content-Type": "application/json"})
    r.raise_for_status()
    return r.json() if r.text.strip() else None


def kv_get(k):
    try:
        return _rpc("linkster_kv_get", p_k=k)
    except Exception as e:
        trace(f"[kv] get {k} failed {repr(e)[:150]}")
        return None


def kv_set(k, v):
    try:
        _rpc("linkster_kv_set", p_k=k, p_v=v)
        return True
    except Exception as e:
        trace(f"[kv] set {k} failed {repr(e)[:150]}")
        return False


COOKIE_DOMAINS = ("youtube.com", "google.com", "instagram.com")   # google.com: needed to refresh the YouTube login


def filter_cookies(text):
    """Netscape cookie text -> only youtube.com / instagram.com lines, deduplicated. Returns (body, stats)."""
    seen, out = set(), []
    for l in (text or "").splitlines():
        f = l.split("\t")
        if len(f) != 7 or (l.startswith("#") and not l.startswith("#HttpOnly_")):
            continue
        dom = f[0].replace("#HttpOnly_", "").lstrip(".")
        if not any(dom == d or dom.endswith("." + d) for d in COOKIE_DOMAINS):
            continue
        k = (f[0], f[2], f[5])
        if k not in seen:
            seen.add(k)
            out.append(l)
    names = {(l.split("\t")[0].replace("#HttpOnly_", "").lstrip("."), l.split("\t")[5]) for l in out}
    stats = {"n": len(out),
             "yt": any(d.endswith("youtube.com") and n in ("SID", "__Secure-3PSID", "LOGIN_INFO") for d, n in names),
             "ig": any(d.endswith("instagram.com") and n == "sessionid" for d, n in names),
             "g": any(d == "google.com" and n == "__Secure-1PSID" for d, n in names)}
    return "# Netscape HTTP Cookie File\n" + "\n".join(out) + "\n", stats


_COOKIES = {"t": 0, "body": None}


def cookies_file():
    """Cookies the owner sent to the bot (stored in Supabase, cached for a minute), falling back to the
    COOKIES_B64 / IG_COOKIES_B64 env vars. One Netscape file for yt-dlp and ig.py."""
    if time.time() - _COOKIES["t"] > 60:
        row = kv_get("cookies") or {}
        _COOKIES.update(t=time.time(), body=row.get("v"))
    parts = []
    stored = _COOKIES["body"] or ""
    has_yt = "youtube.com" in stored
    has_ig = "instagram.com" in stored
    parts += [l for l in stored.splitlines() if l.strip() and not l.startswith("# Netscape")]
    for k, skip in (("COOKIES_B64", has_yt), ("IG_COOKIES_B64", has_ig)):
        if os.environ.get(k) and not skip:
            body = base64.b64decode(os.environ[k]).decode(errors="ignore")
            parts += [l for l in body.splitlines() if l.strip() and not l.startswith("# Netscape")]
    if not parts:
        return None
    p = TMP / "cookies.txt"
    p.write_text("# Netscape HTTP Cookie File\n" + "\n".join(parts) + "\n")
    return str(p)


BOT_USERNAME = "linkster_bot"


B36 = "0123456789abcdefghijklmnopqrstuvwxyz"


def share_code(uid):
    """Short, clean invite code: 'f' + the user id in base 36 (282951834 -> f4o9rp6)."""
    n, out = int(uid), ""
    while n:
        n, r = divmod(n, 36)
        out = B36[r] + out
    return "f" + (out or "0")


def ref_from(arg):
    """Inviter's user id from a /start argument: new 'f<base36>' codes and old 'ref_<id>' links."""
    if arg.startswith("ref_") and arg[4:].isdigit():
        return int(arg[4:])
    if 6 <= len(arg) <= 12 and arg[0] == "f" and all(c in B36 for c in arg[1:]):
        return int(arg[1:], 36)
    return None


def invite_link(uid):
    return f"https://t.me/{BOT_USERNAME}?start={share_code(uid)}"


def share_photo_id():
    """The share card as a photo already on Telegram's servers (file_id), so every client gets the whole picture.
    Uploaded once from our URL by sending it to the owner silently, then the message is removed."""
    fid = (kv_get("share_photo") or {}).get("v")
    if fid:
        return fid
    base = f"https://{os.environ.get('VERCEL_PROJECT_PRODUCTION_URL') or 'linkster-bot.vercel.app'}"
    r = tg("sendPhoto", chat_id=admin_id(), photo=f"{base}/media/share-card.jpg?v=2", disable_notification=True)
    res = r.get("result") or {}
    sizes = res.get("photo") or []
    if not sizes:
        raise RuntimeError(f"share card upload failed: {str(r)[:200]}")
    fid = max(sizes, key=lambda p: p.get("width", 0))["file_id"]
    kv_set("share_photo", fid)
    tg("deleteMessage", chat_id=admin_id(), message_id=res["message_id"])
    return fid


def share_kb(lang, uid):
    """'Share' opens the chat picker and sends a designed card (inline result 'share'), not a bare link."""
    tx = T.get(lang, T["ru"])
    return {"inline_keyboard": [[{"text": tx["share_btn"], "switch_inline_query": "share"},
                                 {"text": tx["sup_btn"], "callback_data": "sup"}]]}


SUP_AMOUNTS = (10, 25, 50, 100, 250)


def support_kb():
    return {"inline_keyboard": [[{"text": f"⭐ {a}", "callback_data": f"sup:{a}"} for a in SUP_AMOUNTS[:3]],
                                [{"text": f"⭐ {a}", "callback_data": f"sup:{a}"} for a in SUP_AMOUNTS[3:]]]}


def support_ask(chat_id, lang):
    tg("sendMessage", chat_id=chat_id, text=T.get(lang, T["ru"])["sup_ask"], parse_mode="HTML", reply_markup=support_kb())


def support_invoice(chat_id, lang, amount):
    """Telegram Stars invoice (currency XTR, no payment provider). Stars land on the bot's balance."""
    tx = T.get(lang, T["ru"])
    return tg("sendInvoice", chat_id=chat_id, title=tx["sup_title"], description=tx["sup_desc"],
              payload=f"sup:{amount}", currency="XTR", prices=[{"label": tx["sup_title"], "amount": amount}])


def support_due(uid):
    """The 'support us' line goes under a download at most once every 3 days, from the 2nd download on."""
    try:
        if int((kv_get(f"okc:{uid}") or {}).get("v") or 0) < 1:
            return False
        last = float((kv_get(f"sup_last:{uid}") or {}).get("v") or 0)
        if time.time() - last < 3 * 86400:
            return False
        kv_set(f"sup_last:{uid}", str(time.time()))
        return True
    except Exception:
        return False


def chan_promo_due(uid):
    """Our own channel is mentioned under the 4th successful download, then under every 15th (never required)."""
    try:
        n = int((kv_get(f"okc:{uid}") or {}).get("v") or 0) + 1
    except Exception:
        return False
    return n == 4 or (n > 4 and n % 15 == 0)


def admin_id():
    try:
        return int(os.environ.get("ADMIN_TG_ID") or 0) or None
    except ValueError:
        return None


def alert_admin(key, text, every=6 * 3600):
    """Message the owner, at most once per `every` seconds for the same key."""
    aid = admin_id()
    if not aid:
        return
    last = kv_get(f"alert:{key}") or {}
    try:
        if last.get("v") and time.time() - float(last["v"]) < every:
            return
    except ValueError:
        pass
    kv_set(f"alert:{key}", str(time.time()))
    tg("sendMessage", chat_id=aid, text=text, parse_mode="HTML", disable_web_page_preview=True)


COOKIES_DEAD = ("🔐 <b>YouTube снова требует вход — cookies устарели.</b>{age}\n\n"
                "Лучше всего через <b>Firefox</b> (cookies из Chrome живут меньше):\n"
                "1. Firefox → новое приватное окно, войти в запасной Google-аккаунт.\n"
                "2. Открыть youtube.com/robots.txt.\n"
                "3. Расширение «cookies.txt» / «Get cookies.txt LOCALLY» → <b>Export All Cookies</b> "
                "(нужны и youtube.com, и google.com — по ним бот сам продлевает вход).\n"
                "4. Закрыть приватное окно и больше не заходить в этот аккаунт в браузере.\n"
                "5. Прислать файл сюда, в этот чат.\n\n"
                "Я подхвачу его сам и проверю.")


def cookies_dead_text():
    born = (kv_get("yt_born") or {}).get("v")
    try:
        age = f"\nПрожили {(time.time() - float(born)) / 86400:.1f} дн." if born else ""
    except (TypeError, ValueError):
        age = ""
    return COOKIES_DEAD.format(age=age)


TEST_VIDEO = "https://www.youtube.com/watch?v=jNQXAC9IVRw"


def youtube_check():
    """One quick YouTube probe with the current cookies. Returns (ok, detail)."""
    tools()
    try:
        info = probe(TEST_VIDEO, Path(tempfile.mkdtemp(dir=TMP)), None)
        return True, f"OK: {info.get('title')} ({len(info.get('formats') or [])} formats)"
    except Exception as e:
        return False, f"{classify_error(str(e))}: {str(e)[:200]}"


def instagram_check():
    """Is there a working Instagram session? Returns (state, detail): state is 'ok', 'none' or 'dead'."""
    import ig
    if not ig._logged_in(ig._session(cookies_file())):
        return "none", "no sessionid"
    # check the way real downloads use the session: through the residential proxy (a datacenter IP gets 429s
    # whatever the session), on up to two fresh IPs
    state, detail = "busy", ""
    for _ in range(2 if proxy() else 1):
        new_proxy_session()
        sess = ig._session(cookies_file(), proxy())
        try:
            u = (ig._api(sess, "users/web_profile_info/", {"username": "instagram"}).get("data") or {}).get("user")
            return ("ok", "profile api ok") if u else ("dead", "empty profile answer")
        except ig.IGError as e:
            if e.key == "blocked":   # 429 / non-JSON on this IP: try another
                state, detail = "busy", f"{e.detail}"[:200]
                continue
            return "dead", f"{e.key}: {e.detail}"[:200]
    return state, detail


def run_health(notify_ok=False):
    """Daily (cron) and after a cookie upload: tell the owner when YouTube or Instagram need new cookies."""
    rot = rotate_cookies(min_age=3 * 3600)
    ok, detail = youtube_check()
    if ok:
        kv_set("yt_last_ok", str(time.time()))
    igs, igd = instagram_check()
    if notify_ok and admin_id():
        lines = ["✅ YouTube: работает." if ok else f"⚠️ YouTube: не пускает ({detail[:150]})",
                 ("🛡 Резидентный прокси: подключён." if os.environ.get("PROXY_URL") else
                  "🛡 Резидентный прокси: не подключён (PROXY_URL пуст)."),
                 "🔄 Автопродление входа: " + ("включено (есть google.com cookies)." if "google.com" in
                                              ((kv_get("cookies") or {}).get("v") or "") else
                                              "нет google.com cookies — выгрузи через Export All Cookies."),
                 {"ok": "✅ Instagram: вход есть, истории доступны.",
                  "none": "ℹ️ Instagram: cookies нет — истории не скачиваются.",
                  "busy": "🟡 Instagram: вход есть, но Instagram сейчас ограничивает запросы с сервера (429). Истории "
                          "попробуют скачаться напрямую по ссылке на конкретную историю.",
                  "dead": f"⚠️ Instagram: сессия не принимается ({igd[:150]})"}[igs]]
        tg("sendMessage", chat_id=admin_id(), text="\n".join(lines))
        return
    if not ok and detail.startswith("login"):
        alert_admin("yt_login", cookies_dead_text())
    if igs == "dead":
        alert_admin("ig_session", IG_COOKIES_NEEDED, every=24 * 3600)


# ---------- keeping the YouTube login alive ----------
# yt-dlp never refreshes the short-lived __Secure-*PSIDTS cookies, so a copied session dies within days.
# Browsers refresh them by POSTing to accounts.google.com/RotateCookies; we do the same (as the Gemini-API
# project does) and copy the fresh values onto the youtube.com entries. Experimental: kv 'yt_rotate' logs results.
ROTATING = ("__Secure-1PSIDTS", "__Secure-3PSIDTS", "SIDCC", "__Secure-1PSIDCC", "__Secure-3PSIDCC")
AUTH = ("SID", "__Secure-1PSID", "__Secure-3PSID", "LOGIN_INFO")


def _lines(body):
    return [l for l in (body or "").splitlines() if l.strip() and l.count("\t") == 6
            and (not l.startswith("#") or l.startswith("#HttpOnly_"))]


def _dom(l):
    return l.split("\t")[0].replace("#HttpOnly_", "").lstrip(".")


def _jar(body, domain):
    """{name: value} for one cookie domain (and its subdomains)."""
    out = {}
    for l in _lines(body):
        d = _dom(l)
        if d == domain or d.endswith("." + domain):
            f = l.split("\t")
            out[f[5]] = f[6]
    return out


def _apply(body, fresh):
    """Replace values of rotating cookies everywhere (google.com and youtube.com copies), keep the rest."""
    out, n = [], 0
    for l in (body or "").splitlines():
        f = l.split("\t")
        if len(f) == 7 and f[5] in fresh and fresh[f[5]] != f[6] and _dom(l).split(".")[-2] in ("google", "youtube"):
            f[6] = fresh[f[5]]
            f[4] = str(int(time.time()) + 400 * 86400) if f[4] not in ("0", "") else f[4]
            l, n = "\t".join(f), n + 1
        out.append(l)
    return "\n".join(out) + "\n", n


def _http():
    try:
        from curl_cffi import requests as cr    # browser TLS fingerprint, as the Gemini-API project does
        return cr.Session(impersonate="chrome"), "curl_cffi"
    except Exception:
        return requests.Session(), "requests"


def rotate_cookies(force=False, min_age=6 * 3600):
    """Refresh the Google session (__Secure-1PSIDTS). Returns a short status string; never raises."""
    try:
        last = kv_get("yt_rotate") or {}
        try:
            prev = json.loads(last.get("v") or "{}")
        except ValueError:
            prev = {}
        if not force and time.time() - prev.get("ts", 0) < min_age:
            return "skip: rotated recently"
        body = (kv_get("cookies") or {}).get("v") or ""
        g = _jar(body, "google.com")
        if not (g.get("__Secure-1PSID") and g.get("__Secure-1PSIDTS")):
            return "skip: no google.com session in stored cookies"
        s, lib = _http()
        fresh, codes = {}, []
        for url, jar, origin in (("https://accounts.google.com/RotateCookies", g, "https://accounts.google.com"),
                                 ("https://accounts.youtube.com/RotateCookies", _jar(body, "youtube.com"),
                                  "https://www.youtube.com")):
            if not jar:
                continue
            try:
                r = s.post(url, data='[000,"-0000000000000000000"]', timeout=15,
                           headers={"Content-Type": "application/json", "Origin": origin},
                           cookies={k: v for k, v in jar.items()})
                codes.append(f"{url.split('/')[2]}:{r.status_code}")
                for c in r.cookies.jar if hasattr(r.cookies, "jar") else r.cookies:
                    if c.name in ROTATING and c.value:
                        fresh[c.name] = c.value
                if url.startswith("https://accounts.google") and r.status_code == 401:
                    break
            except Exception as e:
                codes.append(f"{url.split('/')[2]}:{repr(e)[:80]}")
        n = 0
        if fresh:
            cur = (kv_get("cookies") or {}).get("v") or body
            new, n = _apply(cur, fresh)
            if n:
                kv_set("cookies", new)
                _COOKIES["t"] = 0
        st = {"ts": time.time(), "lib": lib, "codes": codes, "fresh": sorted(fresh), "updated": n}
        kv_set("yt_rotate", json.dumps(st))
        trace(f"[rotate] {st}")
        return f"{' '.join(codes)} fresh={','.join(sorted(fresh)) or '-'} updated={n}"
    except Exception as e:
        trace(f"[rotate] error {repr(e)[:200]}")
        return f"error: {repr(e)[:150]}"


def persist_cookies():
    """yt-dlp writes cookies it got back (Set-Cookie) into its cookie file when it closes. Save the YouTube /
    Google part back to Supabase, but only while the login cookies are still there and something changed."""
    try:
        p = TMP / "cookies.txt"
        if not p.exists():
            return
        got = p.read_text(errors="ignore")
        yt = _jar(got, "youtube.com")
        if not all(yt.get(k) for k in ("SID", "__Secure-1PSID")):
            return
        stored = (kv_get("cookies") or {}).get("v") or ""
        fresh = {k: v for k, v in {**_jar(got, "google.com"), **yt}.items() if k in ROTATING}
        new, n = _apply(stored, fresh)
        if n:
            kv_set("cookies", new)
            _COOKIES["t"] = 0
            trace(f"[cookies] saved {n} refreshed value(s) from yt-dlp")
    except Exception as e:
        trace(f"[cookies] persist failed {repr(e)[:200]}")


# web_embedded second: through the residential proxy it opens Shorts that every other client walls with "confirm you're not a bot"
CLIENT_LADDER = [None, ["web_embedded"], ["tv"], ["web_safari"], ["mweb"], ["android_vr"], ["ios"]]


_PROXY = {"sid": None}


def tmp_janitor(max_age=900):
    """A worker killed at its time limit never reaches its cleanup, and a warm instance keeps /tmp (512 MB):
    leftovers from such jobs once filled the disk ("No space left on device"). Old job folders go first."""
    now = time.time()
    for d in TMP.iterdir():
        try:
            if d.is_dir() and d.name.startswith("tmp") and now - d.stat().st_mtime > max_age:
                shutil.rmtree(d, ignore_errors=True)
        except OSError:
            pass


def new_job_state():
    """Per job: fresh sticky IP, stored login on, no remembered client; old /tmp leftovers removed."""
    tmp_janitor()
    _YT.update({"nocookies": False}); _YT.pop("client", None)
    new_proxy_session()


def new_proxy_session():
    """One sticky residential IP per job: the same IP fetches the page and downloads the media
    (YouTube media links are bound to the IP that asked for them; Instagram dislikes sessions hopping IPs)."""
    import secrets
    _PROXY["sid"] = secrets.token_hex(4)


def proxy():
    """PROXY_URL (a paid residential proxy) with a per-job sticky session, or None.
    {session} in the URL is replaced; for DataImpulse (gw.dataimpulse.com) ';sessid.<id>' is added to the login."""
    u = (os.environ.get("PROXY_URL") or "").strip()
    if not u:
        return None
    if not _PROXY["sid"]:
        new_proxy_session()
    sid = _PROXY["sid"]
    if "{session}" in u:
        u = u.replace("{session}", sid)
    elif "dataimpulse.com" in u and "sessid." not in u and "@" in u:
        scheme, rest = u.split("://", 1) if "://" in u else ("http", u)
        cred, host = rest.rsplit("@", 1)
        login, _, pw = cred.partition(":")
        login += (";" if "__" in login else "__") + f"sessid.{sid}"
        u = f"{scheme}://{login}:{pw}@{host}"
    # special characters in the login or password (@ : / # ?) must be percent-encoded in a proxy URL
    if "@" in u:
        from urllib.parse import quote, unquote
        scheme, rest = u.split("://", 1) if "://" in u else ("http", u)
        cred, host = rest.rsplit("@", 1)
        login, _, pw = cred.partition(":")
        u = f"{scheme}://{quote(unquote(login), safe=';.-_~')}:{quote(unquote(pw), safe='')}@{host}"
    return u


PROXY_DOWN = ("⚠️ <b>Платный прокси не работает</b> — скорее всего закончился трафик или сменился пароль.\n"
              "Бот пока качает напрямую (с ошибками). Пополни баланс в кабинете прокси или обнови "
              "PROXY_URL в Vercel.\n\n<code>{d}</code>")


def proxy_watch(detail):
    """Tell the owner when the paid proxy refuses us (balance used up, wrong password)."""
    d = str(detail or "")
    if os.environ.get("PROXY_URL") and any(x in d for x in ("407", "Proxy Authentication", "ProxyError",
                                                             "Tunnel connection failed", "402 Payment")):
        alert_admin("proxy", PROXY_DOWN.format(d=html_escape(redact(d)[:200])))


def html_escape(t):
    return t.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def ydl_opts(outdir: Path, client=None, extra=None):
    ff, qjs = tools()
    o = {"outtmpl": str(outdir / "%(id)s.%(ext)s"), "noplaylist": True, "quiet": True, "no_warnings": True, "noprogress": True,
         "restrictfilenames": True, "retries": 3, "fragment_retries": 3, "socket_timeout": 25,
         "concurrent_fragment_downloads": 6, "ffmpeg_location": str(TMP),
         "js_runtimes": {"quickjs": {"path": qjs}}, "max_filesize": 150 * 1024 * 1024}
    if client:
        o["extractor_args"] = {"youtube": {"player_client": client}}
    if proxy():
        o["proxy"] = proxy()
    ck = None if _YT["nocookies"] else cookies_file()
    if ck:
        o["cookiefile"] = ck
    o.update(extra or {})
    return o


class JobError(Exception):
    def __init__(self, key, detail=None, **kw):
        self.key, self.kw, self.detail = key, kw, detail


def trace(*a):
    """Diagnostics to stderr, flushed, so they reach the Vercel runtime logs."""
    print(*(redact(str(x)) for x in a), file=sys.stderr, flush=True)


_YT = {"nocookies": False}


def with_ladder(fn, kind, t0, notify):
    """Run fn(client) across client variants; first success wins.
    YouTube through the residential proxy: its IPs differ in reputation, so a bot wall ("Sign in to confirm")
    on one IP is retried on fresh IPs, once without the stored login (a stale login can trigger the wall)."""
    if kind != "yt" or not proxy():
        return _ladder(fn, kind, t0, notify, CLIENT_LADDER if kind == "yt" else [None])
    # a later step of the same job (download after probe) starts with what already worked: same IP, same login
    # setting and that client first
    won = _YT.get("client", "unset")
    first = CLIENT_LADDER[:4] if won == "unset" else [won] + [c for c in CLIENT_LADDER[:4] if c != won]
    rounds = [(_YT["nocookies"], first), (True, [None, ["web_embedded"], ["tv"]]), (False, [None, ["web_embedded"]])]
    errs = []
    for n, (nock, ladder) in enumerate(rounds):
        if n:
            new_proxy_session()
            trace(f"[ladder] bot wall: new proxy IP, cookies={'off' if nock else 'on'}")
        _YT["nocookies"] = nock
        try:
            res, _YT["client"] = _ladder(fn, kind, t0, notify if n == 0 else (lambda *_: None), ladder, keep=True)
            return res
        except JobError as e:
            errs.append(e.detail or e.key)
            if e.key != "login" or time.time() - t0 > DEADLINE - 60:
                raise JobError(e.key, detail=" || ".join(x for x in errs if x))
    raise JobError("login", detail=" || ".join(x for x in errs if x))


def _ladder(fn, kind, t0, notify, ladder, keep=False):
    last, errs = None, []
    for i, c in enumerate(ladder):
        if time.time() - t0 > DEADLINE - 40:
            raise JobError("timeout", detail=" | ".join(errs) or None)
        try:
            return (fn(c), c) if keep else fn(c)
        except JobError:
            raise
        except Exception as e:
            last = classify_error(str(e))
            errs.append(f"{c or 'default'}: {str(e)[:220]}")
            trace(f'[ladder] client={c} err={str(e)[:300]}')
            if "live" in str(e).lower() and "is live" in str(e).lower():
                raise JobError("live", detail=errs[-1])
            if last in ("no_video", "age", "geo"):   # no other client will change this
                raise JobError(last, detail=" | ".join(errs))
            if last == "private" and i >= 1:  # confirmed by 2 clients
                raise JobError("private", detail=" | ".join(errs))
            if i == 0:
                notify("retry")
    raise JobError(last or "fail", detail=" | ".join(errs))


def probe(url, outdir, client):
    import yt_dlp
    with yt_dlp.YoutubeDL({**ydl_opts(outdir, client), "skip_download": True}) as y:
        info = y.extract_info(url, download=False)
    if info.get("_type") == "playlist" and info.get("entries"):
        info = next(e for e in info["entries"] if e)
    return info


def pick_height(info, cap=MAX_BYTES):
    dur = info.get("duration") or 0
    fm = info.get("formats") or []
    ab = max([f.get("abr") or f.get("tbr") or 0 for f in fm if f.get("vcodec") == "none"] or [128])
    for h in (1080, 720, 480, 360, 240, 144):
        vs = [f for f in fm if f.get("vcodec") not in (None, "none") and (f.get("height") or 0) <= h]
        if not vs:
            continue
        v = max(vs, key=lambda f: (f.get("height") or 0, f.get("tbr") or 0))
        size = v.get("filesize") or v.get("filesize_approx")
        if not size and v.get("tbr") and dur:
            size = (v["tbr"] + ab) * 1000 / 8 * dur
        elif size and v.get("acodec") in (None, "none"):
            size += ab * 1000 / 8 * dur
        if size is None or size <= cap * 0.95:
            return h
    return 720 if not fm or not any(f.get('height') for f in fm) else 144


def download_video(url, outdir, client, height):
    import yt_dlp
    fmt = (f"bv*[height<={height}][ext=mp4]+ba[ext=m4a]/bv*[height<={height}]+ba/"
           f"b[height<={height}][ext=mp4]/b[height<={height}]/b")
    o = ydl_opts(outdir, client, {"format": fmt, "merge_output_format": "mp4"})
    with yt_dlp.YoutubeDL(o) as y:
        y.extract_info(url, download=True)
    files = [f for f in outdir.iterdir() if f.suffix in (".mp4", ".mkv", ".webm")]
    if not files:
        raise JobError("fail")
    return max(files, key=lambda f: f.stat().st_size)


def download_audio(url, outdir, client, kbps):
    import yt_dlp
    o = ydl_opts(outdir, client, {"format": "bestaudio/best"})
    with yt_dlp.YoutubeDL(o) as y:
        y.extract_info(url, download=True)
    src = max(outdir.iterdir(), key=lambda f: f.stat().st_size)
    return to_mp3(src, outdir / "audio.mp3", kbps)


def run_job(chat_id, msg_id, url, fmt, lang, source="bot", reply_to=None):
    t0 = time.time()
    REPLY.clear()
    BIZ.clear()
    new_job_state()
    if reply_to:
        REPLY["message_id"] = reply_to
    tx = T[lang]
    kind = clean_url(url)[1]
    if kind == "yt":
        rotate_cookies()   # at most every 6 h; keeps the YouTube login fresh between cron runs

    def status(key, **kw):
        kw = {"svc": "Instagram" if kind == "ig" else "YouTube", **kw}
        tg("editMessageText", chat_id=chat_id, message_id=msg_id, text=tx[key].format(**kw))

    def ok_log(nbytes, detail=None):
        if kind == "yt":
            persist_cookies()
        log("job_ok", chat_id, lang=lang, platform=kind, fmt=fmt, source=source,
            ms=int((time.time() - t0) * 1000), bytes=nbytes, detail=detail)
        if source == "bot":
            retry_drop(chat_id, url)

    def fail_log(err, detail=None):
        proxy_watch(detail)
        trace(f"[job] fail err={err} url={url} detail={(detail or '')[:600]}")
        if err == "login" and kind == "yt":
            alert_admin("yt_login", cookies_dead_text())
        if err == "story_login":
            alert_admin("ig_session", IG_COOKIES_NEEDED, every=24 * 3600)
        log("job_fail", chat_id, lang=lang, platform=kind, fmt=fmt, source=source,
            ms=int((time.time() - t0) * 1000), err=err, detail=detail)
        if source == "bot" and err in RETRYABLE:
            retry_enqueue(chat_id, url, fmt, lang, err)

    def done():
        """After the media: the status message goes away and a short 'done' note with Share / Support buttons
        arrives below the file (growth loop). Every 3 days it also asks for support; sponsor line when an ad runs."""
        body, kb = tx["done"], share_kb(lang, chat_id)
        if source == "bot" and chan_promo_due(chat_id):
            body += f"\n\n{tx['chan_line']}"
            kb = {"inline_keyboard": kb["inline_keyboard"] + [[{"text": tx["chan_btn"],
                                                                 "url": f"https://t.me/{CHANNEL.lstrip('@')}"}]]}
        elif source == "bot" and support_due(chat_id):
            body += f"\n\n{tx['sup_line']}"
        ad = ad_for(chat_id) if source == "bot" else None
        if ad:
            body += f"\n\n📢 {ad['text']}"
            kb = {"inline_keyboard": kb["inline_keyboard"] + [[{"text": ad["btn"], "url": ad["link"]}]]}
        tg("deleteMessage", chat_id=chat_id, message_id=msg_id)
        r = tg("sendMessage", chat_id=chat_id, text=body, reply_markup=kb, disable_web_page_preview=True)
        if r.get("ok") and ad:
            log("ad_view", chat_id, detail=ad["id"])
        if source == "bot":
            growth_nudge(chat_id, lang)

    def finish(r, nbytes, note=None):
        if r.get("uncertain"):
            raise JobError("tg_timeout", detail=f"telegram upload unconfirmed: {r.get('description', '')}; "
                                                f"{r.get('_size', '?')} B, {r.get('_secs', '?')} s"[:300])
        if not r.get("ok"):
            if r.get("error_code") == 403:       # the user blocked the bot while we worked: nothing to tell them
                try:
                    b = _kv_set_of("promo_blocked"); b.add(int(chat_id)); kv_set("promo_blocked", json.dumps(sorted(b)))
                except Exception:
                    pass
                raise JobError("user_blocked", detail=f"telegram upload: {str(r)[:200]}")
            raise JobError("fail", detail=f"telegram upload: {str(r)[:300]}")
        done()
        ok_log(nbytes, detail=note)

    def ladder(fn):
        """with_ladder plus one more pass after a pause when the service shows a login/bot wall."""
        try:
            return with_ladder(fn, kind, t0, lambda k: status("retry"))
        except JobError as e:
            if e.key in ("login", "blocked") and time.time() - t0 < 110:
                status("retry")
                time.sleep(6)
                return with_ladder(fn, kind, t0, lambda k: None)
            raise

    def ig_direct():
        """Instagram posts via ig.py: photos, carousels and videos. Returns True when handled."""
        import ig
        if ig.AUDIO_RE.search(url):
            raise JobError("ig_audio", detail="audio page link")
        if not ig.shortcode(url) and not ig.story_target(url):
            # a profile, tag or explore link: there is no single post to download
            raise JobError("ig_profile", detail="not a post, reel or story link")
        if ig.story_target(url):
            try:
                res = fetch_story_retry(url)
            except ig.IGError as e:   # yt-dlp needs the same login, so no point falling back to it
                raise JobError(e.key if e.key in ("story_login", "story_gone", "private", "blocked") else "fail",
                               detail=f"story: {e.detail}")
        else:
            try:
                res = ig.fetch(url, cookies_file(), ydl_opts(work))
            except ig.IGError as e:
                if e.key == "ig_restricted":   # gated post: the generic yt-dlp pass would only fail the same way
                    raise JobError("ig_restricted", detail=e.detail)
                ig_errs.append(e.detail)
                return False
        items = res["items"]
        head = f"📖 @{res['owner']}" if res.get("story") and res.get("owner") else (res.get("caption") or "").strip()[:300]
        cap = f"{head}\n\n{tx['credit']}".strip()
        vids = [i for i in items if i["type"] == "video"]
        if fmt == "mp3" and vids:
            status("download")
            src = work / "ig_src.mp4"
            ig.download(vids[0], src, 300 * 1024 * 1024, proxy())
            out = to_mp3(src, work / "audio.mp3", 192)
            status("upload")
            left = max(30, DEADLINE + 25 - (time.time() - t0))
            r = deliver("sendAudio", "audio", out, left, chat_id=chat_id, caption=cap,
                        title=(res.get("owner") or "Instagram")[:64])
            finish(r, out.stat().st_size, "ig direct")
            return True
        if fmt == "mp3":
            tg("sendMessage", chat_id=chat_id, text=tx["photo_only_mp3"])
        status("upload")
        sent = send_by_url(chat_id, items, cap)
        if sent is True:
            done()
            ok_log(None, detail=f"ig by url: {len(items)} item(s)")
            return True
        if sent == "partial":   # some albums went out; do not resend them
            raise JobError("fail", detail="ig by url: only part of the album was accepted")
        status("download")
        files, skipped, total = [], 0, 0
        for n, it in enumerate(items):
            ext = "mp4" if it["type"] == "video" else "jpg"
            p = work / f"ig_{n:02d}.{ext}"
            try:
                if it["type"] == "video":
                    n_bytes = ig.download(it, p, 300 * 1024 * 1024, proxy())
                    if n_bytes > MAX_BYTES:   # long reel: squeeze it under the bot limit instead of failing
                        p = shrink_video(p, work / f"ig_{n:02d}_s.mp4",
                                         budget=max(30, DEADLINE - 40 - (time.time() - t0)))
                        n_bytes = p.stat().st_size
                    total += n_bytes
                else:
                    total += ig.download(it, p, 10 * 1024 * 1024, proxy())
                files.append((p, it["type"]))
            except (ig.IGError, JobError):
                skipped += 1
        if not files:
            ig_errs.append(f"all {len(items)} items over the size limit")
            return False
        if skipped:
            tg("sendMessage", chat_id=chat_id, text=tx["skipped"].format(n=skipped))
        status("upload")
        left = max(30, DEADLINE + 25 - (time.time() - t0))
        r = send_media(chat_id, files, cap, left)
        finish(r, total, f"ig direct: {len(files)} item(s)")
        return True

    ig_errs = []
    work = Path(tempfile.mkdtemp(dir=TMP))
    try:
        tools()
        status("checking")
        if kind == "ig" and ig_direct():
            return
        try:
            info = ladder(lambda c: probe(url, work, c))
        except JobError as e:
            if ig_errs:
                e.detail = f"{e.detail} || ig direct: {' | '.join(ig_errs)}"
            raise
        if info.get("is_live"):
            raise JobError("live")
        dur = int(info.get("duration") or 0)
        title = (info.get("title") or "video")[:100]
        note = None
        if dur > MAX_DURATION and fmt == "mp4":
            # too long for any video quality under 50 MB: send the sound instead of an error
            tg("sendMessage", chat_id=chat_id, text=tx["fallback_mp3"])
            fmt, note = "mp3", "fallback to mp3: too long"
        status("download")
        if fmt == "mp3":
            kbps = 192 if dur <= 1800 else 128 if dur <= 3000 else 96
            if dur and kbps * 1000 / 8 * dur > MAX_BYTES:
                kbps = 64
            path = ladder(lambda c: download_audio(url, work, c, kbps))
            if path.stat().st_size > MAX_BYTES:
                path = to_mp3(path, work / "audio_small.mp3", 48)
                if path.stat().st_size > MAX_BYTES:
                    raise JobError("too_big")
        else:
            h = pick_height(info)
            while True:
                path = ladder(lambda c: download_video(url, work, c, h))
                if path.stat().st_size <= MAX_BYTES:
                    break
                lower = [x for x in (720, 480, 360, 240, 144) if x < h]
                if not lower:
                    # even 144p is over 50 MB: the sound still fits, send it instead of an error
                    tg("sendMessage", chat_id=chat_id, text=tx["fallback_mp3"])
                    fmt, note = "mp3", "fallback to mp3: too big"
                    kbps = 96 if dur <= 3600 else 64
                    path = to_mp3(path, work / "audio.mp3", kbps)
                    if path.stat().st_size > MAX_BYTES:
                        raise JobError("too_big")
                    break
                for f in work.iterdir():
                    if f.suffix in (".mp4", ".mkv", ".webm"):
                        f.unlink()
                h = lower[0]
        status("upload")
        cap = f"{title[:200]}\n\n{tx['credit']}"
        left = max(30, DEADLINE + 25 - (time.time() - t0))   # never outlive the function
        if fmt == "mp3":
            r = deliver("sendAudio", "audio", path, left, chat_id=chat_id, title=title, caption=cap,
                        performer=(info.get("uploader") or "")[:64], duration=dur)
        else:
            r = deliver("sendVideo", "video", path, left, chat_id=chat_id, caption=cap, supports_streaming="true",
                        duration=dur, width=info.get("width") or "", height=info.get("height") or "")
        finish(r, path.stat().st_size, note)
    except JobError as e:
        if e.key == "user_blocked":   # not our error: the user blocked the bot mid-download
            log("user_blocked", chat_id, lang=lang, platform=kind, source=source, detail=e.detail)
        else:
            status(e.key, **e.kw)
            fail_log(e.key, e.detail)
    except Exception as e:  # noqa
        k = classify_error(str(e))
        status(k)
        fail_log(k, f"unexpected: {repr(e)[:500]}")
    finally:
        shutil.rmtree(work, ignore_errors=True)  # nothing is kept on our side


# ---------- Telegram Business: auto-reply with Instagram videos ----------
def biz_can_reply(conn: dict) -> bool:
    r = conn.get("rights")
    return bool(r.get("can_reply")) if isinstance(r, dict) else bool(conn.get("can_reply"))


def run_business_job(bc_id, chat_id, reply_to, url, owner_id, lang, source="business"):
    """Reply in the owner's private chat, on their behalf, with the media behind the link: Instagram posts,
    reels, carousels and stories, or a YouTube video (up to Telegram's 50 MB). Failures never reach that chat:
    they go to the owner's chat with the bot."""
    import ig
    t0 = time.time()
    tx = T.get(lang, T["ru"])
    kind = clean_url(url)[1]
    svc = "Instagram" if kind == "ig" else "YouTube"
    REPLY.clear(); REPLY["message_id"] = reply_to
    new_job_state()
    BIZ.clear()
    if bc_id:
        BIZ["business_connection_id"] = bc_id
    group = source == "group"
    cap = "📥 @" + BOT_USERNAME if group else ""   # in groups the bot speaks as itself: sign it

    def ok(nbytes, detail):
        if kind == "yt":
            persist_cookies()
        log("job_ok", owner_id, lang=lang, platform=kind, fmt="mp4", source=source, bytes=nbytes,
            ms=int((time.time() - t0) * 1000), detail=f"business {url}: {detail}"[:600])

    def tell_owner(key, detail):
        reason = tx.get(key, tx["fail"]).format(svc=svc, m=MAX_DURATION // 60, n="?")
        BIZ.clear(); REPLY.clear()   # this message goes from the bot to the owner, not into their chat
        if not group:                # in groups failures stay silent
            tg("sendMessage", chat_id=owner_id, text=tx["biz_fail"].format(url=url, reason=reason),
               disable_web_page_preview=True)
        log("job_fail", owner_id, lang=lang, platform=kind, fmt="mp4", source=source, err=key,
            ms=int((time.time() - t0) * 1000), detail=f"business {url}: {detail}"[:600])

    def left():
        return max(30, DEADLINE + 25 - (time.time() - t0))

    def check(r):
        if not (r.get("ok") or r.get("uncertain")):
            raise JobError("fail", detail=f"telegram: {str(r)[:300]}")

    work = Path(tempfile.mkdtemp(dir=TMP))
    try:
        tools()
        if kind == "ig":
            res = fetch_story_retry(url) if ig.story_target(url) else ig.fetch(url, cookies_file(), ydl_opts(work))
            items = res["items"]
            sent = send_by_url(chat_id, items, cap)
            if sent is True:
                return ok(None, f"by url: {len(items)} item(s)")
            if sent == "partial":
                raise JobError("fail", detail="by url: only part of the album was accepted")
            files, total = [], 0
            for n, it in enumerate(items):
                p = work / f"b{n:02d}.{'mp4' if it['type'] == 'video' else 'jpg'}"
                try:
                    total += ig.download(it, p, MAX_BYTES if it["type"] == "video" else 10 * 1024 * 1024, proxy())
                    files.append((p, it["type"]))
                except ig.IGError:
                    pass
            if not files:
                raise JobError("too_big", detail=f"all {len(items)} item(s) over the size limit")
            check(send_media(chat_id, files, cap, left()))
            return ok(total, f"upload: {len(files)} of {len(items)} item(s)")
        # YouTube: video only, squeezed under 50 MB
        info = with_ladder(lambda c: probe(url, work, c), kind, t0, lambda k: None)
        if info.get("is_live"):
            raise JobError("live")
        dur = int(info.get("duration") or 0)
        if dur > MAX_DURATION:
            raise JobError("too_long")
        h = min(pick_height(info), 720)   # in private chats speed matters more than 1080p: smaller file, quick upload
        while True:
            path = with_ladder(lambda c: download_video(url, work, c, h), kind, t0, lambda k: None)
            if path.stat().st_size <= MAX_BYTES:
                break
            lower = [x for x in (720, 480, 360, 240, 144) if x < h]
            if not lower:
                raise JobError("too_big")
            for f in work.iterdir():
                if f.suffix in (".mp4", ".mkv", ".webm"):
                    f.unlink()
            h = lower[0]
        r = deliver("sendVideo", "video", path, left(), chat_id=chat_id, caption=cap, supports_streaming="true", duration=dur,
                    width=info.get("width") or "", height=info.get("height") or "")
        check(r)
        if r.get("uncertain") and not r.get("ok"):
            # Telegram did not confirm in time: the video may or may not have reached the chat — tell the owner
            tell_owner("tg_timeout", f"youtube {h}p upload unconfirmed {r.get('_size')}B {r.get('_secs')}s: "
                                     f"{str(r.get('description'))[:150]}")
            return
        ok(path.stat().st_size, f"youtube {h}p {r.get('_size')}B {r.get('_secs')}s")
    except Exception as e:
        key = getattr(e, "key", None) or classify_error(str(e))
        if key not in tx:
            key = "fail"
        tell_owner(key, getattr(e, "detail", None) or repr(e))
        proxy_watch(getattr(e, "detail", None) or repr(e))
        if key == "login" and kind == "yt":
            alert_admin("yt_login", cookies_dead_text())
        if key == "story_login":
            alert_admin("ig_session", IG_COOKIES_NEEDED, every=24 * 3600)
    finally:
        BIZ.clear(); REPLY.clear()
        shutil.rmtree(work, ignore_errors=True)


IG_COOKIES_NEEDED = ("📸 <b>Для историй Instagram нужна сессия Instagram.</b>\n\n"
                     "Истории Instagram отдаёт только вошедшему пользователю. Сделай так один раз:\n"
                     "1. Chrome → окно инкогнито → войди в <b>запасной</b> Instagram-аккаунт.\n"
                     "2. «Get cookies.txt LOCALLY» → Export на instagram.com.\n"
                     "3. Закрой окно и пришли файл <code>cookies.txt</code> сюда.\n\n"
                     "Можно прислать вместе с cookies YouTube одним файлом — я сохраню оба.")


UPDATES = ["message", "callback_query", "business_connection", "business_message", "inline_query",
           "chosen_inline_result", "pre_checkout_query"]

PROFILE = {
    "": ("Скачать видео из Instagram и YouTube в Telegram: Reels, посты, фото, истории, Shorts. MP4 и MP3.",
         "📥 Linkster — скачивай видео и музыку из Instagram и YouTube прямо в Telegram.\n\n"
         "• Reels, посты, карусели, истории, Shorts и видео YouTube\n• MP4 или MP3 одним нажатием\n"
         "• Работает в группах и в любом чате: @linkster_bot <ссылка>\n"
         "• Telegram Premium: отвечает видео в твоих личных чатах (/business)\n\nПросто пришли ссылку 👇",
         [("start", "Как пользоваться"), ("business", "Автозагрузка в личных чатах (Premium)"), ("support", "Поддержать бота звёздами ⭐"), ("advertise", "Реклама в боте")]),
    "uz": ("Instagram va YouTube videolarini Telegramga yuklash: Reels, post, rasm, hikoya, Shorts. MP4 va MP3.",
           "📥 Linkster — Instagram va YouTube video va musiqalarini to'g'ridan-to'g'ri Telegramga yuklang.\n\n"
           "• Reels, postlar, karusellar, hikoyalar, Shorts va YouTube videolari\n• Bir bosishda MP4 yoki MP3\n"
           "• Guruhlarda va istalgan chatda ishlaydi: @linkster_bot <havola>\n"
           "• Telegram Premium: shaxsiy chatlarda video bilan javob beradi (/business)\n\nShunchaki havola yuboring 👇",
           [("start", "Qanday foydalanish"), ("business", "Shaxsiy chatlarda avto-yuklash (Premium)"), ("support", "Botni qo'llab-quvvatlash ⭐"), ("advertise", "Botda reklama")]),
    "en": ("Download Instagram and YouTube videos in Telegram: Reels, posts, photos, stories, Shorts. MP4 & MP3.",
           "📥 Linkster — download videos and music from Instagram and YouTube right in Telegram.\n\n"
           "• Reels, posts, carousels, stories, Shorts and YouTube videos\n• MP4 or MP3 in one tap\n"
           "• Works in groups and in any chat: @linkster_bot <link>\n"
           "• Telegram Premium: replies with the video in your private chats (/business)\n\nJust send a link 👇",
           [("start", "How to use"), ("business", "Auto-download in private chats (Premium)"), ("support", "Support the bot with Stars ⭐"), ("advertise", "Advertise in the bot")]),
}


BOT_NAMES = {"": "Linkster: видео из Instagram и YouTube", "uz": "Linkster: Instagram va YouTube video",
             "en": "Linkster: Instagram & YouTube downloader"}


def ensure_profile():
    """Bot description, short description and command hints in ru (default), uz and en: what people see
    in Telegram search and before pressing Start."""
    res = {}
    for lang, (short, desc, cmds) in PROFILE.items():
        lc = {"language_code": lang} if lang else {}
        a = tg("setMyShortDescription", short_description=short, **lc).get("ok")
        b = tg("setMyDescription", description=desc, **lc).get("ok")
        c = tg("setMyCommands", commands=[{"command": k, "description": d} for k, d in cmds], **lc).get("ok")
        name = BOT_NAMES.get(lang)
        if name and (tg("getMyName", **lc).get("result") or {}).get("name") != name:
            tg("setMyName", name=name, **lc)      # keywords in the name: Telegram search matches names
        res[lang or "default"] = bool(a and b and c)
    return res


INDEXNOW_KEY = "a32aaa12f7c56b7b4f1443e8926982db"
SITE_PAGES = ["/ru", "/uz", "/en"]


def ping_indexnow(force=False):
    """Tell Bing, Yandex and the other IndexNow engines about the landing pages (weekly; no account needed)."""
    if not force and time.time() - float((kv_get("indexnow_last") or {}).get("v") or 0) < 7 * 86400:
        return "skip"
    host = "linkster-bot.vercel.app"
    body = {"host": host, "key": INDEXNOW_KEY, "keyLocation": f"https://{host}/{INDEXNOW_KEY}.txt",
            "urlList": [f"https://{host}{p}" for p in SITE_PAGES]}
    out = {}
    for ep in ("https://api.indexnow.org/indexnow", "https://yandex.com/indexnow"):
        try:
            out[ep.split("/")[2]] = requests.post(ep, json=body, timeout=10).status_code
        except Exception as e:
            out[ep.split("/")[2]] = repr(e)[:60]
    kv_set("indexnow_last", str(time.time()))
    return out


def ensure_webhook():
    """Make sure Telegram delivers business updates to our webhook (they must be listed in allowed_updates)."""
    info = tg("getWebhookInfo").get("result") or {}
    have = info.get("allowed_updates")
    if info.get("url") and (have is None or not set(UPDATES) <= set(have)):
        r = tg("setWebhook", url=info["url"], secret_token=SECRET, allowed_updates=UPDATES)
        return {"fixed": r.get("ok"), "was": have}
    return {"ok": True, "was": have}



# ---------- promo messages (retention) ----------
# promo.json holds dated messages; the daily 14:00 UTC (19:00 Tashkent) cron sends the one dated today,
# once, to everyone who pressed /start, except people who blocked the bot (Telegram refuses those anyway).
# Nothing goes out unless kv 'promo_enabled' is '1' (the owner approves the texts first).
def _kv_set_of(k):
    try:
        return set(json.loads((kv_get(k) or {}).get("v") or "[]"))
    except ValueError:
        return set()


def promo_opt(uid, off=True):
    ids = _kv_set_of("promo_off")
    (ids.add if off else ids.discard)(int(uid))
    kv_set("promo_off", json.dumps(sorted(ids)))


def promo_kb(lang, uid):
    tx = T.get(lang, T["ru"])
    kb = share_kb(lang, uid)["inline_keyboard"]
    kb[0][0]["text"] = tx["promo_share"]   # same designed share card
    return {"inline_keyboard": kb}   # no opt-out button: people can mute the chat in Telegram itself


def run_promo(date=None, only=None, force=False):
    """Send today's promo. only=<user id> sends just to that user (preview) and does not mark it sent."""
    from datetime import datetime, timedelta, timezone
    if not force and (kv_get("promo_enabled") or {}).get("v") != "1":
        return "disabled"
    date = date or (datetime.now(timezone.utc) + timedelta(hours=5)).strftime("%Y-%m-%d")
    items = json.loads((HERE / "promo.json").read_text())
    entry = next((i for i in items if i["date"] == date), None)
    if not entry:
        return f"nothing for {date}"
    if only:
        targets = [{"id": int(only), "lang": "ru"}]
    else:
        if (kv_get(f"promo_sent:{date}") or {}).get("v"):
            return "already sent"
        kv_set(f"promo_sent:{date}", str(time.time()))     # mark first: a retried cron must not double-send
        targets = _rpc("linkster_promo_targets") or []
    off, blocked = _kv_set_of("promo_off"), _kv_set_of("promo_blocked")
    sent, skipped, failed, retry, reasons = 0, 0, 0, [], []
    for t in targets:
        uid, lang = int(t["id"]), (t.get("lang") if t.get("lang") in ("uz", "en") else "ru")
        if not only and uid in blocked:
            skipped += 1
            continue
        r = tg("sendMessage", chat_id=uid, text=entry.get(lang) or entry["ru"], parse_mode="HTML", disable_web_page_preview=True,
               reply_markup=promo_kb(lang, uid))
        if r.get("ok"):
            sent += 1
        else:
            d = str(r.get("description") or "")
            if r.get("error_code") == 403 or "chat not found" in d or "deactivated" in d:
                blocked.add(uid)             # blocked the bot or deleted the account: never message again
                skipped += 1
            else:
                retry.append((uid, lang, d))
        time.sleep(0.05)
    if retry:
        time.sleep(5)                        # network hiccup: one more pass for whoever failed
        for uid, lang, d in retry:
            r = tg("sendMessage", chat_id=uid, text=entry.get(lang) or entry["ru"], parse_mode="HTML", disable_web_page_preview=True,
                   reply_markup=promo_kb(lang, uid))
            if r.get("ok"):
                sent += 1
            else:
                failed += 1
                reasons.append(str(r.get("description") or d)[:60])
            time.sleep(0.1)
    if not only:
        kv_set("promo_blocked", json.dumps(sorted(blocked)))
        from collections import Counter
        why = "; ".join(f"{k} ×{n}" for k, n in Counter(reasons).most_common(3))
        log("promo", admin_id(), detail=f"{date} {entry['topic']}: sent {sent}, skipped {skipped}, failed {failed} {why}"[:300])
        if admin_id():
            tg("sendMessage", chat_id=admin_id(),
               text=f"📣 Промо «{entry['topic']}» ({date}) отправлено: {sent} · пропущено (заблокировали бота): "
                    f"{skipped} · ошибок: {failed}" + (f"\nПричины: {why}" if why else ""))
    return f"sent {sent}, skipped {skipped}, failed {failed}"


# ---------- channel content plan ----------
# channel.json: dated posts for the public channel (the bot is its admin). Same daily cron as the promos.
CHANNEL = os.environ.get("CHANNEL_ID") or "@linkster_channel"
BOT_BTN = {"inline_keyboard": [[{"text": "📥 Открыть бота", "url": f"https://t.me/{BOT_USERNAME}"}]]}


def chan_text(t):
    """No inline keyboard on channel posts: a button under a post hides its comments bar. The bot link goes in the text."""
    return t if "linkster_bot" in t else f"{t}\n\n📥 @linkster_bot"


def chan_fix_buttons():
    """One-off: strip the old 'Open bot' buttons from posts already in the channel, so comments show again."""
    if (kv_get("chan_btn_fixed") or {}).get("v"):
        return "already"
    kv_set("chan_btn_fixed", "1")
    fixed = 0
    for mid in range(1, 120):
        r = tg("editMessageReplyMarkup", chat_id=CHANNEL, message_id=mid, reply_markup={"inline_keyboard": []})
        fixed += bool(r.get("ok"))
        time.sleep(0.04)
    return f"fixed {fixed}"


def run_channel(date=None, force=False):
    from datetime import datetime, timedelta, timezone
    if not force and (kv_get("channel_enabled") or {}).get("v") != "1":
        return "disabled"
    date = date or (datetime.now(timezone.utc) + timedelta(hours=5)).strftime("%Y-%m-%d")
    post = next((p for p in json.loads((HERE / "channel.json").read_text()) if p["date"] == date), None)
    if not post:
        return f"nothing for {date}"
    if (kv_get(f"chan_sent:{date}") or {}).get("v"):
        return "already posted"
    kv_set(f"chan_sent:{date}", str(time.time()))
    base = f"https://{os.environ.get('VERCEL_PROJECT_PRODUCTION_URL') or 'linkster-bot.vercel.app'}"
    if post["kind"] == "video":
        r = tg("sendVideo", chat_id=CHANNEL, video=f"{base}/{post['video']}", caption=chan_text(post["ru"]),
               parse_mode="HTML", supports_streaming=True)
    elif post["kind"] == "poll":
        r = tg("sendPoll", chat_id=CHANNEL, question=post["question"], options=[{"text": o} for o in post["options"]],
               is_anonymous=True)
    else:
        r = tg("sendMessage", chat_id=CHANNEL, text=chan_text(post["ru"]), parse_mode="HTML",
               disable_web_page_preview=True)
    ok = bool(r.get("ok"))
    log("channel", admin_id(), detail=f"{date} {post['kind']}: {'ok' if ok else str(r.get('description'))[:150]}")
    if not ok:
        n = int((kv_get(f"chan_try:{date}") or {}).get("v") or 0) + 1
        kv_set(f"chan_try:{date}", str(n))
        if n < 3:
            kv_set(f"chan_sent:{date}", "")      # free the slot: the next cron run posts it again
        if admin_id() and n >= 3:
            tg("sendMessage", chat_id=admin_id(), text=f"⚠️ Пост в канал ({date}) не ушёл после {n} попыток: "
                                                         f"{str(r.get('description'))[:200]}")
    return "ok" if ok else f"failed: {r.get('description')}"


def channel_catchup():
    """Called from the 4-hourly cron: re-posts today's or yesterday's channel post if its 20:00 run failed."""
    from datetime import datetime, timedelta, timezone
    now = datetime.now(timezone.utc) + timedelta(hours=5)
    for d in (now.strftime("%Y-%m-%d"), (now - timedelta(days=1)).strftime("%Y-%m-%d")):
        if (kv_get(f"chan_try:{d}") or {}).get("v") and not (kv_get(f"chan_sent:{d}") or {}).get("v"):
            return f"{d}: " + run_channel(d)
    return "nothing"


# ---------- monetization & growth automation ----------
# Ad slot: one sponsor line under the "done" message in private chats. Off unless the owner sets one with
# /ad_set; it stops by itself at its end date or impression cap. Clicks go through /api/r for counting.
def ad_get():
    try:
        return json.loads((kv_get("ad_slot") or {}).get("v") or "null")
    except ValueError:
        return None


def ad_for(uid):
    ad = ad_get()
    if not ad or not ad.get("on"):
        return None
    from datetime import datetime, timezone
    if ad.get("until") and datetime.now(timezone.utc).strftime("%Y-%m-%d") > ad["until"]:
        return None
    if ad.get("cap"):
        st = _rpc("linkster_growth") or {}
        if (st.get("ad_views7") or 0) >= ad["cap"]:
            return None
    base = f"https://{os.environ.get('VERCEL_PROJECT_PRODUCTION_URL') or 'linkster-bot.vercel.app'}"
    from urllib.parse import quote
    return {**ad, "link": f"{base}/api/r?a={quote(ad['id'])}&u={uid}"}


def growth_nudge(uid, lang):
    """After the 3rd successful download in private chat, suggest adding the bot to a group (once per user)."""
    try:
        k = f"okc:{uid}"
        n = int((kv_get(k) or {}).get("v") or 0) + 1
        kv_set(k, str(n))
        if n == 6:
            tx = T.get(lang, T["ru"])
            tg("sendMessage", chat_id=uid, text=tx["rate_q"], reply_markup={"inline_keyboard": [[
                {"text": "⭐" * k, "callback_data": f"rate:{k}"} for k in (1, 2, 3)], [
                {"text": "⭐" * k, "callback_data": f"rate:{k}"} for k in (4, 5)]]})
        if n == 3:
            tx = T.get(lang, T["ru"])
            tg("sendMessage", chat_id=uid, text=tx["nudge_group"], parse_mode="HTML",
               reply_markup={"inline_keyboard": [[{"text": tx["nudge_group_btn"],
                                                   "url": f"https://t.me/{BOT_USERNAME}?startgroup=1"}]]})
            log("nudge", uid, detail="group")
    except Exception as e:
        trace(f"[nudge] {repr(e)[:150]}")


def growth_stats():
    return _rpc("linkster_growth") or {}


def weekly_report():
    """Monday 19:00 Tashkent: growth numbers for the owner, once per week."""
    from datetime import datetime, timedelta, timezone
    now = datetime.now(timezone.utc) + timedelta(hours=5)
    if now.weekday() != 0 or not admin_id():
        return "not monday"
    wk = now.strftime("%G-W%V")
    if (kv_get(f"report:{wk}") or {}).get("v"):
        return "already sent"
    kv_set(f"report:{wk}", "1")
    st = growth_stats()
    ok, fail = st.get("dl7", 0), st.get("fail7", 0)
    rate = f"{100 * ok / (ok + fail):.0f}%" if ok + fail else "—"
    ad = ad_get()
    lines = [f"📈 <b>Linkster за неделю</b> ({wk})", "",
             f"👤 Всего пользователей: <b>{st.get('users', 0)}</b> (новых за 7 дн: <b>{st.get('new7', 0)}</b>)",
             f"🔥 Активных: {st.get('active7', 0)} за 7 дн · {st.get('active30', 0)} за 30 дн",
             f"📥 Скачиваний: {ok} (успешно {rate})",
             f"🤝 По реф-ссылкам: {st.get('refs7', 0)} · в группах активны: {st.get('groups7', 0)}"]
    src = _rpc("linkster_start_sources", p_days=7) or {}
    if src:
        lines.append("📣 Посевы (новые /start по меткам): " + ", ".join(f"{k[3:]} — {v}" for k, v in src.items()))
    if ad and ad.get("on"):
        v, c = st.get("ad_views7", 0), st.get("ad_clicks7", 0)
        lines.append(f"📢 Реклама «{ad['id']}»: {v} показов, {c} кликов (CTR {100 * c / v:.1f}%)" if v else
                     f"📢 Реклама «{ad['id']}»: показов пока нет")
    tg("sendMessage", chat_id=admin_id(), text="\n".join(lines), parse_mode="HTML")
    return "sent"


# ---------- "try again" reminders ----------
# A download that failed for a temporary reason (bot wall, block, timeout) is queued; 2+ hours later the
# person gets one message with a button that runs it again. At most one reminder per person per day,
# none if they already got the video, none for permanent errors (private post, too long, ...).
RETRYABLE = {"login", "blocked", "fail", "timeout", "tg_timeout"}
RETRY_AFTER, RETRY_STALE = 2 * 3600, 24 * 3600


def _queue():
    try:
        return json.loads((kv_get("retry_queue") or {}).get("v") or "[]")
    except ValueError:
        return []


def retry_enqueue(uid, url, fmt, lang, err):
    q = [i for i in _queue() if not (i["uid"] == uid and i["url"] == url)]
    import secrets
    q.append({"id": secrets.token_hex(4), "uid": uid, "url": url, "fmt": fmt, "lang": lang, "err": err,
              "ts": time.time()})
    kv_set("retry_queue", json.dumps(q[-200:]))


def retry_drop(uid, url):
    q = _queue()
    keep = [i for i in q if not (i["uid"] == uid and i["url"] == url)]
    if len(keep) != len(q):
        kv_set("retry_queue", json.dumps(keep))


def process_retries():
    """Run from the 4-hourly schedule. Returns a short summary."""
    now, q = time.time(), _queue()
    if not q:
        return "empty"
    keep, sent = [], 0
    try:
        pending = json.loads((kv_get("retry_sent") or {}).get("v") or "{}")
    except ValueError:
        pending = {}
    pending = {k: v for k, v in pending.items() if now - v.get("ts", 0) < 2 * 86400}
    for i in q:
        age = now - i["ts"]
        if age > RETRY_STALE:
            continue                                   # too old: let it go
        if age < RETRY_AFTER:
            keep.append(i); continue
        last = float((kv_get(f"retry_last:{i['uid']}") or {}).get("v") or 0)
        if now - last < 86400:
            continue                                   # already reminded today: drop, don't pile up
        tx = T.get(i["lang"], T["ru"])
        r = tg("sendMessage", chat_id=i["uid"], text=tx["retry_msg"].format(url=i["url"]),
               disable_web_page_preview=True,
               reply_markup={"inline_keyboard": [[{"text": tx["retry_btn"], "callback_data": f"rq:{i['id']}"}]]})
        if r.get("ok"):
            sent += 1
            kv_set(f"retry_last:{i['uid']}", str(now))
            pending[i["id"]] = {**i, "ts": now}
            log("retry_ping", i["uid"], lang=i["lang"], detail=i["err"])
    kv_set("retry_queue", json.dumps(keep))
    kv_set("retry_sent", json.dumps(pending))
    return f"sent {sent}, waiting {len(keep)}"


def retry_take(rid):
    try:
        pending = json.loads((kv_get("retry_sent") or {}).get("v") or "{}")
    except ValueError:
        return None
    it = pending.pop(rid, None)
    if it:
        kv_set("retry_sent", json.dumps(pending))
    return it


# ---------- YouTube in inline mode ----------
# An inline answer must come within seconds and can only point at media Telegram can fetch, which a YouTube
# page is not. So the inline result is a placeholder message; when it is sent (chosen_inline_result, or a tap
# on its button) the worker downloads the video, uploads it once to get a Telegram file_id, and swaps the
# placeholder for the video. The file_id is cached per video, so the next time inline answers instantly.
_YT_ID = re.compile(r"(?:youtu\.be/|/shorts/|/live/|[?&]v=|/embed/)([A-Za-z0-9_-]{11})")


def yt_id(url):
    m = _YT_ID.search(url or "")
    return m.group(1) if m else None


def yt_cached(vid):
    return (kv_get(f"ytfid:{vid}") or {}).get("v")


def run_inline_yt(inline_id, vid, lang, uid=None):
    tx = T.get(lang, T["ru"])
    if (kv_get(f"iyrun:{inline_id}") or {}).get("v"):
        return "already running"
    kv_set(f"iyrun:{inline_id}", "1")
    REPLY.clear(); BIZ.clear(); new_job_state()
    url, t0 = f"https://www.youtube.com/watch?v={vid}", time.time()
    work = Path(tempfile.mkdtemp(dir=TMP))
    try:
        fid = yt_cached(vid)
        if not fid:
            info = with_ladder(lambda c: probe(url, work, c), "yt", t0, lambda k: None)
            if info.get("is_live"):
                raise JobError("live")
            dur = int(info.get("duration") or 0)
            if dur > MAX_DURATION:
                raise JobError("too_long")
            h = pick_height(info)
            while True:
                path = with_ladder(lambda c: download_video(url, work, c, h), "yt", t0, lambda k: None)
                if path.stat().st_size <= MAX_BYTES:
                    break
                lower = [x for x in (720, 480, 360, 240, 144) if x < h]
                if not lower:
                    raise JobError("too_big")
                for f in work.iterdir():
                    if f.suffix in (".mp4", ".mkv", ".webm"):
                        f.unlink()
                h = lower[0]
            # Telegram needs the file on its side first: upload it silently to the owner, keep the file_id
            r = tg_upload("sendVideo", "video", path, timeout=max(30, DEADLINE - (time.time() - t0)),
                          chat_id=admin_id(), disable_notification="true", supports_streaming="true",
                          duration=dur, width=info.get("width") or "", height=info.get("height") or "")
            res = r.get("result") or {}
            fid = (res.get("video") or res.get("document") or {}).get("file_id")
            if not fid:
                raise JobError("fail", detail=f"inline upload: {str(r)[:200]}")
            tg("deleteMessage", chat_id=admin_id(), message_id=res["message_id"])
            kv_set(f"ytfid:{vid}", fid)
        r = tg("editMessageMedia", inline_message_id=inline_id,
               media={"type": "video", "media": fid, "caption": "📥 @linkster_bot", "supports_streaming": True},
               reply_markup={"inline_keyboard": []})
        if not r.get("ok"):
            raise JobError("fail", detail=f"inline edit: {str(r)[:200]}")
        log("job_ok", uid, lang=lang, platform="yt", fmt="mp4", source="inline", ms=int((time.time() - t0) * 1000),
            detail=f"inline {vid}")
        return "ok"
    except Exception as e:
        key = getattr(e, "key", None) or classify_error(str(e))
        key = key if key in tx else "fail"
        tg("editMessageText", inline_message_id=inline_id, text=tx[key], disable_web_page_preview=True)
        log("job_fail", uid, lang=lang, platform="yt", fmt="mp4", source="inline", err=key,
            detail=getattr(e, "detail", None) or repr(e)[:300])
        return f"fail {key}"
    finally:
        shutil.rmtree(work, ignore_errors=True)
