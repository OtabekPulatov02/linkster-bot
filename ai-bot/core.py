"""Telegram + database helpers for the AI bot."""
import hashlib, html, http.client, json, os, re
import requests

TOKEN = os.environ.get("AIBOT_TOKEN", "").strip().strip('"').strip("'").strip()
API = f"https://api.telegram.org/bot{TOKEN}"
SECRET = hashlib.sha256(("aibot:" + TOKEN).encode()).hexdigest()[:40]   # webhook + worker auth
ADMIN = int(os.environ.get("ADMIN_TG_ID") or 282951834)

LIMITS = {"msg": 150, "img": 25, "vid": 6, "file": 40}   # per person per day


def tg(method, files=None, timeout=60, **params):
    try:
        if files:
            r = requests.post(f"{API}/{method}", data={k: (json.dumps(v) if isinstance(v, (dict, list)) else v) for k, v in params.items()},
                              files=files, timeout=timeout)
        else:
            r = requests.post(f"{API}/{method}", json=params, timeout=timeout)
        return r.json()
    except Exception as e:
        return {"ok": False, "description": repr(e)[:200]}


def file_bytes(file_id, limit=20 * 1024 * 1024):
    r = tg("getFile", file_id=file_id)
    p = (r.get("result") or {}).get("file_path")
    if not p or (r["result"].get("file_size") or 0) > limit:
        return None
    return requests.get(f"https://api.telegram.org/file/bot{TOKEN}/{p}", timeout=60).content


# ---------- database (Supabase RPC, key-checked inside the database) ----------
def db(op, **p):
    url, key = os.environ.get("SUPABASE_URL"), os.environ.get("SUPABASE_ANON")
    if not url or not key:
        return None
    try:
        r = requests.post(f"{url}/rest/v1/rpc/aibot", timeout=10,
                          headers={"apikey": key, "Authorization": "Bearer " + key, "Content-Type": "application/json"},
                          json={"p_key": os.environ.get("AIBOT_DB_KEY", ""), "p_op": op, "p": p})
        return r.json() if r.status_code == 200 else None
    except Exception:
        return None


def kick_worker(payload):
    host = os.environ.get("VERCEL_PROJECT_PRODUCTION_URL") or os.environ["VERCEL_URL"]
    body = json.dumps({**payload, "secret": SECRET})
    c = http.client.HTTPSConnection(host, timeout=8)
    c.request("POST", "/api/worker", body, {"Content-Type": "application/json"})
    try:
        c.sock.settimeout(1.5); c.getresponse()
    except Exception:
        pass
    finally:
        try: c.close()
        except Exception: pass


# ---------- Markdown → Telegram HTML ----------
def tg_html(md):
    out, code = [], False
    for ln in (md or "").replace("\r\n", "\n").split("\n"):
        if ln.strip().startswith("```"):
            out.append("</pre>" if code else "<pre>"); code = not code; continue
        if code:
            out.append(html.escape(ln)); continue
        s = html.escape(ln)
        s = re.sub(r"^#{1,6}\s+(.*)$", r"<b>\1</b>", s)
        s = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", s)
        s = re.sub(r"__(.+?)__", r"<b>\1</b>", s)
        s = re.sub(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])", r"<i>\1</i>", s)
        s = re.sub(r"`([^`]+)`", r"<code>\1</code>", s)
        s = re.sub(r"\[([^\]]+)\]\((https?://[^)\s]+)\)", r'<a href="\2">\1</a>', s)
        s = re.sub(r"^\s*[-*+]\s+", "• ", s)
        s = re.sub(r"^&gt;\s?(.*)$", r"<i>\1</i>", s)
        out.append(s)
    if code:
        out.append("</pre>")
    return "\n".join(out).strip()


def chunks(text, n=3900):
    while text:
        if len(text) <= n:
            yield text; return
        cut = text.rfind("\n\n", 0, n)
        if cut < n // 2: cut = text.rfind("\n", 0, n)
        if cut < n // 2: cut = n
        yield text[:cut]; text = text[cut:].lstrip()


def send_text(chat, md, reply_to=None, kb=None):
    for i, part in enumerate(chunks(md or "")):
        extra = {"reply_markup": kb} if kb and i == 0 else {}
        r = tg("sendMessage", chat_id=chat, text=tg_html(part), parse_mode="HTML", disable_web_page_preview=True,
               **({"reply_parameters": {"message_id": reply_to, "allow_sending_without_reply": True}} if reply_to and i == 0 else {}), **extra)
        if not r.get("ok"):   # broken markup: fall back to plain text
            tg("sendMessage", chat_id=chat, text=part, disable_web_page_preview=True, **extra)


# ---------- texts ----------
T = {
    "ru": {
        "start": "👋 <b>Привет! Я бесплатный ИИ-помощник.</b>\n\nПросто напиши, что нужно, — обычным языком:\n\n"
                 "💬 ответы, советы, переводы, тексты, код\n🎨 <b>картинки</b>: «нарисуй логотип кофейни»\n"
                 "📄 <b>файлы</b>: «сделай бизнес-план в Word», «таблицу расходов в Excel», «README в .md», PDF\n"
                 "🎬 <b>видео</b>: «сделай промо-ролик для салона, 15 секунд»\n"
                 "🎙 голосовые, 🖼 фото и 📎 документы — пойму и разберу\n\n"
                 "Новая тема: /new · Помощь: /help",
        "help": "<b>Что я умею</b>\n\n• Отвечаю на вопросы и помогаю с делами: бизнес, учёба, тексты, код, переводы\n"
                "• Рисую картинки: опиши, что нужно, можно указать формат (квадрат, 16:9, 9:16)\n"
                "• Делаю файлы: Markdown (.md), Word (.docx), PDF, Excel (.xlsx), CSV, HTML\n"
                "• Собираю видео-ролики из слайдов и картинок\n• Понимаю голосовые, фото, PDF, Word и Excel\n\n"
                "/new — начать новую тему (забыть контекст)\n\n"
                "⚠️ Работаю на бесплатных моделях: не присылай пароли, номера карт и личные данные.",
        "new": "🧹 Начали с чистого листа.",
        "limit": "⏳ На сегодня лимит «{k}» исчерпан. Завтра снова можно — я бесплатный и берегу общие ресурсы.",
        "busy": "😕 Все бесплатные модели сейчас перегружены. Попробуй через минуту.",
        "think": "✍️ Думаю…", "draw": "🎨 Рисую…", "film": "🎬 Монтирую видео…", "doc": "📄 Готовлю файл…",
        "voice_fail": "😕 Не смог разобрать голосовое. Попробуй ещё раз или напиши текстом.",
        "big": "😕 Файл больше 20 МБ — Telegram не даёт ботам скачивать такие.",
        "kinds": {"msg": "сообщения", "img": "картинки", "vid": "видео", "file": "файлы"},
    },
    "uz": {
        "start": "👋 <b>Salom! Men bepul sun'iy intellekt yordamchisiman.</b>\n\nNima kerakligini oddiy so'z bilan yozing:\n\n"
                 "💬 javoblar, maslahatlar, tarjima, matnlar, kod\n🎨 <b>rasmlar</b>: «qahvaxona logotipini chiz»\n"
                 "📄 <b>fayllar</b>: «Word'da biznes-reja», «Excel'da xarajatlar jadvali», .md, PDF\n"
                 "🎬 <b>video</b>: «salon uchun 15 soniyalik promo-rolik»\n"
                 "🎙 ovozli xabar, 🖼 rasm va 📎 hujjatlarni tushunaman\n\nYangi mavzu: /new · Yordam: /help",
        "help": "<b>Nimalar qila olaman</b>\n\n• Savollarga javob beraman: biznes, o'qish, matn, kod, tarjima\n"
                "• Rasm chizaman (kvadrat, 16:9, 9:16)\n• Fayl tayyorlayman: .md, Word, PDF, Excel, CSV, HTML\n"
                "• Slayd va rasmlardan video yig'aman\n• Ovozli xabar, rasm, PDF, Word va Excel'ni tushunaman\n\n"
                "/new — yangi mavzu\n\n⚠️ Bepul modellarda ishlayman: parol, karta raqami va shaxsiy ma'lumot yubormang.",
        "new": "🧹 Yangi mavzu boshlandi.",
        "limit": "⏳ Bugungi «{k}» limiti tugadi. Ertaga yana mumkin.",
        "busy": "😕 Bepul modellar hozir band. Bir daqiqadan keyin urinib ko'ring.",
        "think": "✍️ O'ylayapman…", "draw": "🎨 Chizyapman…", "film": "🎬 Video yig'yapman…", "doc": "📄 Fayl tayyorlayapman…",
        "voice_fail": "😕 Ovozli xabarni tushuna olmadim. Yana urinib ko'ring yoki yozing.",
        "big": "😕 Fayl 20 MB dan katta — Telegram botlarga bunday fayllarni yuklashga ruxsat bermaydi.",
        "kinds": {"msg": "xabarlar", "img": "rasmlar", "vid": "video", "file": "fayllar"},
    },
    "en": {
        "start": "👋 <b>Hi! I'm a free AI assistant.</b>\n\nJust tell me what you need, in plain words:\n\n"
                 "💬 answers, advice, translations, writing, code\n🎨 <b>images</b>: “draw a logo for a coffee shop”\n"
                 "📄 <b>files</b>: “a business plan in Word”, “an expense sheet in Excel”, a README .md, PDF\n"
                 "🎬 <b>video</b>: “a 15-second promo for a salon”\n"
                 "🎙 voice notes, 🖼 photos and 📎 documents — I'll read them\n\nNew topic: /new · Help: /help",
        "help": "<b>What I can do</b>\n\n• Answer questions and help with work: business, study, writing, code, translation\n"
                "• Draw images (square, 16:9, 9:16)\n• Make files: Markdown, Word, PDF, Excel, CSV, HTML\n"
                "• Build short videos from slides and pictures\n• Read voice notes, photos, PDF, Word and Excel\n\n"
                "/new — start a new topic\n\n⚠️ I run on free models: don't send passwords, card numbers or personal data.",
        "new": "🧹 Fresh start.",
        "limit": "⏳ Today's limit for {k} is used up. Come back tomorrow.",
        "busy": "😕 All free models are busy right now. Try again in a minute.",
        "think": "✍️ Thinking…", "draw": "🎨 Drawing…", "film": "🎬 Editing the video…", "doc": "📄 Making the file…",
        "voice_fail": "😕 Couldn't make out the voice note. Try again or type it.",
        "big": "😕 That file is over 20 MB — Telegram doesn't let bots download it.",
        "kinds": {"msg": "messages", "img": "images", "vid": "videos", "file": "files"},
    },
}


def lang_of(user):
    c = ((user or {}).get("language_code") or "").lower()
    return "uz" if c.startswith("uz") else "en" if c and not c.startswith(("ru", "uk", "be", "kk", "ky", "tg")) else "ru"
