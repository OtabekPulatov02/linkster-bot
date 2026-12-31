"""All user-facing bot texts: ru / uz / en. Placeholders like {svc} are filled by core."""

T = {
    "ru": {
        "start": ("👋 <b>Привет!</b>\n\nПришли ссылку на видео из <b>YouTube</b>, <b>Instagram</b> или <b>X</b> "
                  "(Reels, посты, истории, Shorts), и я пришлю файл в <b>MP4</b> или <b>MP3</b>.\n\n"
                  "Лимит Telegram для ботов — 50 МБ: длинные видео сжимаются по качеству.\n"
                  "Я ничего не храню у себя: файл остаётся только в этом чате — перешли его куда нужно.\n\n"
                  "💡 Добавь меня в группу — буду отвечать видео на ссылки. В любом чате: <code>@linkster_bot ссылка</code>.\n\n"
                  "📢 Новости бота: @linkster_channel · ⭐ Поддержать бота: /support"),
        "choose": "Что скачать?", "mp4": "🎬 MP4 (видео)", "mp3": "🎵 MP3 (звук)",
        "no_url": "🔗 Пришли ссылку на YouTube, Instagram или X (Twitter).",
        "bad_host": "😕 Поддерживаются ссылки YouTube, Instagram и X (Twitter).",
        "x_no_video": "🐦 В этом посте X не нашлось видео. Возможно, там только фото или видео открывается только после входа в аккаунт.",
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
        "ig_hiccup": "🔄 Instagram дал сбой. Нажми «Повторить».",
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
        "start": ("👋 <b>Salom!</b>\n\n<b>YouTube</b>, <b>Instagram</b> yoki <b>X</b> (Reels, post, hikoyalar, Shorts) havolasini yuboring — "
                  "men uni <b>MP4</b> yoki <b>MP3</b> qilib yuboraman.\n\n"
                  "Telegram botlar uchun limit — 50 MB: uzun videolar sifati pasaytiriladi.\n"
                  "Men hech narsa saqlamayman: fayl faqat shu chatda qoladi — kerakli joyga yuboring.\n\n"
                  "💡 Meni guruhga qo'shing — havolalarga video bilan javob beraman. Istalgan chatda: <code>@linkster_bot havola</code>.\n\n"
                  "📢 Bot yangiliklari: @linkster_channel · ⭐ Qo'llab-quvvatlash: /support"),
        "choose": "Nimani yuklab olay?", "mp4": "🎬 MP4 (video)", "mp3": "🎵 MP3 (ovoz)",
        "no_url": "🔗 YouTube, Instagram yoki X (Twitter) havolasini yuboring.",
        "bad_host": "😕 YouTube, Instagram va X (Twitter) havolalari qo'llab-quvvatlanadi.",
        "x_no_video": "🐦 Bu X postida video topilmadi. Ehtimol, faqat rasm bor yoki video faqat akkauntga kirgandan keyin ochiladi.",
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
        "ig_hiccup": "🔄 Instagram'da nosozlik. «Qayta urinish» ni bosing.",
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
    "ig_hiccup": "🔄 Instagram дал сбой. Нажми «Повторить».",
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
    "ig_hiccup": "🔄 Instagram'da nosozlik. «Qayta urinish» ni bosing.",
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
    "ig_hiccup": "🔄 Instagram glitched. Tap Retry.",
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

# Dec 2026: instant MP4 with an MP3 button, retry buttons, /lang, lost-job notice
T["ru"].update({
    "mp3_btn": "🎵 MP3", "again_btn": "🔄 Повторить",
    "lang_ask": "🌐 Выбери язык бота:", "lang_set": "✅ Язык: русский",
    "lost": "⚠️ Не успел скачать — сервер перегружен. Нажми, чтобы попробовать ещё раз.",
    "many": "📥 Нашёл {n} ссылки — качаю все по очереди.",
})
T["uz"].update({
    "mp3_btn": "🎵 MP3", "again_btn": "🔄 Qayta urinish",
    "lang_ask": "🌐 Bot tilini tanlang:", "lang_set": "✅ Til: o'zbekcha",
    "lost": "⚠️ Yuklab ulgurmadim — server band. Qayta urinish uchun bosing.",
    "many": "📥 {n} ta havola topildi — hammasini navbat bilan yuklayman.",
})
T["en"].update({
    "mp3_btn": "🎵 MP3", "again_btn": "🔄 Retry",
    "lang_ask": "🌐 Choose the bot language:", "lang_set": "✅ Language: English",
    "lost": "⚠️ Couldn't finish — the server was busy. Tap to try again.",
    "many": "📥 Found {n} links — downloading them one by one.",
})

T["ru"]["busy"] = "⏳ Сервер сейчас занят тяжёлыми файлами. Нажми «Повторить» через минуту."
T["uz"]["busy"] = "⏳ Server hozir og'ir fayllar bilan band. Bir daqiqadan so'ng «Qayta urinish» ni bosing."
T["en"]["busy"] = "⏳ The server is busy with heavy files. Tap Retry in a minute."

T["ru"]["too_long"] = "⛔ Видео длиннее {m} мин — такие бот не скачивает (ни видео, ни MP3)."
T["uz"]["too_long"] = "⛔ Video {m} daqiqadan uzun — bunday videolarni bot yuklamaydi (video ham, MP3 ham)."
T["en"]["too_long"] = "⛔ Longer than {m} min — the bot doesn't download these (neither video nor MP3)."

# Telegram Business safety
T["ru"].update({
    "biz_rights": ("🛡 <b>Проверь права бота в Telegram для бизнеса.</b>\n\nБоту нужно только «Отвечать на сообщения». "
                   "Сейчас у него есть лишние права: {rights}.\n\nОтключи их: Настройки → Telegram для бизнеса → Чат-боты → @linkster_bot. "
                   "Бот ими не пользуется, но чем меньше прав, тем безопаснее."),
    "biz_mine_on": "🔒 Готово: в личных чатах бот отвечает только на <b>твои</b> ссылки. Ссылки собеседников он игнорирует.\n\nВернуть как было: /biz_all",
    "biz_all_on": "✅ Готово: бот отвечает на ссылки Instagram и YouTube от тебя и от собеседника.\n\nТолько на свои: /biz_mine",
})
T["uz"].update({
    "biz_rights": ("🛡 <b>Telegram Business'da bot huquqlarini tekshiring.</b>\n\nBotga faqat «Xabarlarga javob berish» kerak. "
                   "Hozir ortiqcha huquqlar bor: {rights}.\n\nO'chiring: Sozlamalar → Telegram Business → Chat-botlar → @linkster_bot."),
    "biz_mine_on": "🔒 Tayyor: shaxsiy chatlarda bot faqat <b>sizning</b> havolalaringizga javob beradi.\n\nQaytarish: /biz_all",
    "biz_all_on": "✅ Tayyor: bot sizning va suhbatdoshingizning havolalariga javob beradi.\n\nFaqat o'zingiznikiga: /biz_mine",
})
T["en"].update({
    "biz_rights": ("🛡 <b>Check the bot's rights in Telegram Business.</b>\n\nThe bot only needs “Reply to messages”. "
                   "It currently has extra rights: {rights}.\n\nTurn them off: Settings → Telegram Business → Chatbots → @linkster_bot."),
    "biz_mine_on": "🔒 Done: in private chats the bot answers only <b>your</b> links and ignores the other person's.\n\nUndo: /biz_all",
    "biz_all_on": "✅ Done: the bot answers Instagram and YouTube links from you and the other person.\n\nOnly yours: /biz_mine",
})

# Feature menu: every feature reachable by buttons (/menu, after /start, /help)
_MENU = {
    "ru": {
        "menu": "📋 <b>Что умеет Linkster</b>\n\nВыбери — покажу, как пользоваться:",
        "m_group": "👥 Добавить в группу", "m_inline": "🔎 В любом чате", "m_mp3": "🎵 Музыка из видео (MP3)",
        "m_biz": "💼 Автозагрузка в личке", "m_app": "📱 Приложение", "m_lang": "🌐 Язык", "m_sup": "⭐ Поддержать",
        "m_back": "◀️ Все возможности", "m_try": "✍️ Попробовать",
        "h_group": ("👥 <b>Бот в группе</b>\n\nНажми кнопку ниже → выбери группу из списка → «Добавить». "
                    "Дальше любой участник присылает ссылку на Instagram или YouTube, а бот сам отвечает видео. Отмечать бота не нужно.\n\n"
                    "Если бот был в группе раньше и молчит — удали и добавь его заново."),
        "h_inline": ("🔎 <b>В любом чате, без пересылок</b>\n\nВ поле сообщения напиши <code>@linkster_bot</code>, поставь пробел "
                     "и вставь ссылку — появится видео, нажми на него, и оно уйдёт в этот чат.\n\nКнопка ниже откроет выбор чата."),
        "h_mp3": ("🎵 <b>Музыка из видео</b>\n\nПришли ссылку и нажми <b>🎵 MP3</b> — придёт аудиофайл. "
                  "Работает для YouTube, Reels и постов Instagram (кроме страниц звука). Видео длиннее 30 мин бот не скачивает."),
        "h_app": "📱 <b>Мини-приложение</b>\n\nВставь ссылку, выбери MP4 или MP3 — файл придёт сюда в чат.",
        "app_btn": "📱 Открыть приложение",
        "fp_groups": ("👥 <b>Новое: Linkster в твоих группах</b>\n\nДобавь бота в группу — и на любую ссылку из Instagram или YouTube "
                      "он сам ответит видео. Отмечать не нужно.\n\nНажми кнопку → выбери группу → готово."),
    },
    "uz": {
        "menu": "📋 <b>Linkster nimalar qila oladi</b>\n\nTanlang — qanday ishlatishni ko'rsataman:",
        "m_group": "👥 Guruhga qo'shish", "m_inline": "🔎 Istalgan chatda", "m_mp3": "🎵 Videodan musiqa (MP3)",
        "m_biz": "💼 Shaxsiy chatda avto-yuklash", "m_app": "📱 Ilova", "m_lang": "🌐 Til", "m_sup": "⭐ Qo'llab-quvvatlash",
        "m_back": "◀️ Barcha imkoniyatlar", "m_try": "✍️ Sinab ko'rish",
        "h_group": ("👥 <b>Guruhda bot</b>\n\nPastdagi tugmani bosing → ro'yxatdan guruhni tanlang → «Qo'shish». "
                    "Shundan so'ng har qanday a'zo Instagram yoki YouTube havolasini yuborsa, bot o'zi video bilan javob beradi. Botni belgilash shart emas.\n\n"
                    "Agar bot avval guruhda bo'lib, javob bermasa — uni chiqarib, qayta qo'shing."),
        "h_inline": ("🔎 <b>Istalgan chatda</b>\n\nXabar maydoniga <code>@linkster_bot</code> yozing, bo'sh joy qo'ying va havolani qo'ying — "
                     "video chiqadi, bosing va u shu chatga ketadi.\n\nPastdagi tugma chat tanlashni ochadi."),
        "h_mp3": ("🎵 <b>Videodan musiqa</b>\n\nHavolani yuboring va <b>🎵 MP3</b> ni bosing — audio fayl keladi. "
                  "YouTube, Reels va Instagram postlari uchun ishlaydi. 30 daqiqadan uzun videolar yuklanmaydi."),
        "h_app": "📱 <b>Mini-ilova</b>\n\nHavolani qo'ying, MP4 yoki MP3 ni tanlang — fayl shu chatga keladi.",
        "app_btn": "📱 Ilovani ochish",
        "fp_groups": ("👥 <b>Yangi: Linkster guruhlaringizda</b>\n\nBotni guruhga qo'shing — Instagram yoki YouTube havolasiga "
                      "u o'zi video bilan javob beradi. Belgilash shart emas.\n\nTugmani bosing → guruhni tanlang → tayyor."),
    },
    "en": {
        "menu": "📋 <b>What Linkster can do</b>\n\nPick one — I'll show you how:",
        "m_group": "👥 Add to a group", "m_inline": "🔎 In any chat", "m_mp3": "🎵 Music from a video (MP3)",
        "m_biz": "💼 Auto-download in DMs", "m_app": "📱 App", "m_lang": "🌐 Language", "m_sup": "⭐ Support",
        "m_back": "◀️ All features", "m_try": "✍️ Try it",
        "h_group": ("👥 <b>The bot in a group</b>\n\nTap the button below → pick a group from the list → “Add”. "
                    "Then anyone who sends an Instagram or YouTube link gets the video back from the bot. No need to mention it.\n\n"
                    "If the bot was in the group before and stays silent, remove it and add it again."),
        "h_inline": ("🔎 <b>In any chat</b>\n\nType <code>@linkster_bot</code>, a space and the link in the message field — "
                     "a video shows up; tap it and it goes to that chat.\n\nThe button below opens the chat picker."),
        "h_mp3": ("🎵 <b>Music from a video</b>\n\nSend a link and tap <b>🎵 MP3</b> — you get an audio file. "
                  "Works for YouTube, Reels and Instagram posts. Videos over 30 min aren't downloaded."),
        "h_app": "📱 <b>Mini app</b>\n\nPaste a link, choose MP4 or MP3 — the file comes to this chat.",
        "app_btn": "📱 Open the app",
        "fp_groups": ("👥 <b>New: Linkster in your groups</b>\n\nAdd the bot to a group and it answers any Instagram or YouTube "
                      "link with the video. No need to mention it.\n\nTap the button → pick a group → done."),
    },
}
for _l, _d in _MENU.items():
    T[_l].update(_d)

# sent when the owner fixed the cause of someone's failed download
T["ru"]["fixed_retry"] = "🛠 Мы исправили ошибку с этим видео. Нажми «Повторить»."
T["uz"]["fixed_retry"] = "🛠 Bu video bilan bog'liq xatoni tuzatdik. «Qayta urinish» ni bosing."
T["en"]["fixed_retry"] = "🛠 We fixed the problem with this video. Tap Retry."

# full song from a reel
T["ru"].update({"song_offer": "🎵 В рилсе только отрывок песни «{song}». Скачать её целиком?", "song_btn": "🎵 Полная песня",
                "song_none": "😕 Не нашёл эту песню целиком. Попробуй поискать по названию: «{song}»."})
T["uz"].update({"song_offer": "🎵 Rilsda «{song}» qo'shig'ining bir qismi bor. To'liq yuklab olasizmi?", "song_btn": "🎵 To'liq qo'shiq",
                "song_none": "😕 Bu qo'shiqni to'liq topa olmadim. Nomi bo'yicha qidirib ko'ring: «{song}»."})
T["en"].update({"song_offer": "🎵 The reel has only a clip of «{song}». Get the full song?", "song_btn": "🎵 Full song",
                "song_none": "😕 Couldn't find the full song. Try searching for «{song}»."})

# X (Twitter) support (Dec 2026)
T["ru"].update({
    "start": T["ru"]["start"].replace("<b>YouTube</b> или <b>Instagram</b>", "<b>YouTube</b>, <b>Instagram</b>, <b>TikTok</b>, <b>X</b>, <b>Threads</b>, <b>VK</b>, <b>Facebook</b> и ещё 20 сайтов (/sites)"),
    "bad_host": "😕 Этот сайт пока не поддерживается. Список сайтов: /sites",
    "no_url": "🔗 Пришли ссылку на видео: YouTube, Instagram, TikTok, X, VK, Facebook и другие.",
    "x_no_video": "🐦 В этом посте X не нашлось видео: там только фото, или видео видно только после входа в аккаунт.",
})
T["uz"].update({
    "start": T["uz"]["start"].replace("<b>YouTube</b> yoki <b>Instagram</b>", "<b>YouTube</b>, <b>Instagram</b>, <b>TikTok</b>, <b>X</b>, <b>Threads</b>, <b>VK</b>, <b>Facebook</b> va yana 20 ta sayt (/sites)"),
    "bad_host": "😕 Bu sayt hozircha qo'llab-quvvatlanmaydi. Saytlar ro\'yxati: /sites",
    "no_url": "🔗 Video havolasini yuboring: YouTube, Instagram, TikTok, X, VK, Facebook va boshqalar.",
    "x_no_video": "🐦 Bu X postida video topilmadi: faqat rasm bor yoki video faqat akkauntga kirgandan keyin ko'rinadi.",
})
T["en"].update({
    "start": T["en"]["start"].replace("<b>YouTube</b> or <b>Instagram</b>", "<b>YouTube</b>, <b>Instagram</b>, <b>TikTok</b>, <b>X</b>, <b>Threads</b>, <b>VK</b>, <b>Facebook</b> and 20 more sites (/sites)"),
    "bad_host": "😕 This site is not supported yet. Supported sites: /sites",
    "no_url": "🔗 Send a video link: YouTube, Instagram, TikTok, X, VK, Facebook and more.",
    "x_no_video": "🐦 No video in this X post: it has only photos, or the video is visible only when logged in.",
})

T["ru"]["new_sites"] = "🆕 Теперь я скачиваю и из X (Twitter), а ещё TikTok, VK, Facebook, Pinterest и других сайтов. Нажми «Повторить» для своей ссылки."
T["uz"]["new_sites"] = "🆕 Endi X (Twitter), shuningdek TikTok, VK, Facebook, Pinterest va boshqa saytlardan ham yuklayman. Havolangiz uchun «Qayta urinish» ni bosing."
T["en"]["new_sites"] = "🆕 I can now download from X (Twitter), plus TikTok, VK, Facebook, Pinterest and more. Tap Retry for your link."

T["ru"]["sites"] = ("🌐 <b>Видео и посты (фото, альбомы)</b>\nYouTube, Instagram, TikTok, X, Threads, VK, Facebook, Pinterest, Reddit, Bluesky, Tumblr, Imgur, Snapchat, Twitch, Kick, Rutube, OK, Dailymotion, Vimeo, Bilibili, Streamable, 9GAG, Coub, Rumble.\n\n🎵 <b>Только звук (MP3)</b>\nSoundCloud, Bandcamp, Mixcloud.\n\n"
                    "Пришли ссылку на конкретное видео или пост. Закрытые и удалённые посты скачать нельзя.")
T["uz"]["sites"] = ("🌐 <b>Video va postlar (rasm, albom)</b>\nYouTube, Instagram, TikTok, X, Threads, VK, Facebook, Pinterest, Reddit, Bluesky, Tumblr, Imgur, Snapchat, Twitch, Kick, Rutube, OK, Dailymotion, Vimeo, Bilibili, Streamable, 9GAG, Coub, Rumble.\n\n🎵 <b>Faqat ovoz (MP3)</b>\nSoundCloud, Bandcamp, Mixcloud.\n\n"
                    "Aniq video yoki post havolasini yuboring. Yopiq va o'chirilgan postlarni yuklab bo'lmaydi.")
T["en"]["sites"] = ("🌐 <b>Videos and posts (photos, albums)</b>\nYouTube, Instagram, TikTok, X, Threads, VK, Facebook, Pinterest, Reddit, Bluesky, Tumblr, Imgur, Snapchat, Twitch, Kick, Rutube, OK, Dailymotion, Vimeo, Bilibili, Streamable, 9GAG, Coub, Rumble.\n\n🎵 <b>Sound only (MP3)</b>\nSoundCloud, Bandcamp, Mixcloud.\n\n"
                    "Send a link to a specific video or post. Private and deleted posts can't be downloaded.")

T["ru"]["ny_abba"] = "🎄 ABBA — Happy New Year"
T["uz"]["ny_abba"] = "🎄 ABBA — Happy New Year"
T["en"]["ny_abba"] = "🎄 ABBA — Happy New Year"
T["ru"]["ny_btn"] = "🎵 Скачать MP3"
T["uz"]["ny_btn"] = "🎵 MP3 yuklab olish"
T["en"]["ny_btn"] = "🎵 Download MP3"
