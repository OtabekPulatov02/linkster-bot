"""One user turn: read what they sent (text, voice, photo, document), ask the model, run its tools, reply."""
import base64, io, json, os, tempfile, time
import ai, core, files, video
from core import T, tg

SYSTEM = """You are a helpful, capable assistant inside a Telegram bot, for business and personal tasks of any kind.
Today is {today}. Reply in the user's language (Russian, Uzbek, English, Tajik…) unless they ask otherwise.
Be concrete and useful; use short Markdown (bold, lists, headings, tables). No filler.

You have tools. Use them whenever the user wants a result rather than a chat answer:
- generate_image: pictures, logos, banners, illustrations, posts, mockups. Write the prompt in English, detailed (subject, style, light, composition, colours). Put any words to show in the image in quotes.
- create_file: whenever they ask for a file or document (md, docx/Word, pdf, xlsx/Excel, csv, html, txt), or for something long they will keep: a business plan, contract, CV, report, README, spec, table. Write the WHOLE content, complete and well structured — never placeholders. For xlsx/csv pass sheets with rows (first row = headers; formulas allowed as strings starting with "=").
- create_video: promo clips, reels, stories, presentations-as-video, greetings. Write 3–8 scenes with short punchy titles (≤6 words) and 1–2 line texts, pick fitting colours, and set image_prompt (English) on scenes that need a picture.
When you call a tool, add at most one short sentence of text; don't repeat the file's content in the chat.
Never ask the user for passwords, card numbers or other sensitive data."""

TOOLS = [
    {"type": "function", "function": {"name": "generate_image", "description": "Generate one or more images from a text prompt.",
        "parameters": {"type": "object", "properties": {
            "prompt": {"type": "string", "description": "Detailed English prompt"},
            "aspect": {"type": "string", "enum": ["1:1", "16:9", "9:16", "4:3", "3:4"]},
            "count": {"type": "integer", "minimum": 1, "maximum": 4}}, "required": ["prompt"]}}},
    {"type": "function", "function": {"name": "create_file", "description": "Create a downloadable file and send it to the user.",
        "parameters": {"type": "object", "properties": {
            "format": {"type": "string", "enum": ["md", "docx", "pdf", "xlsx", "csv", "html", "txt"]},
            "title": {"type": "string", "description": "File title, in the user's language"},
            "content": {"type": "string", "description": "Full document in Markdown (for md/docx/pdf/html/txt)"},
            "sheets": {"type": "array", "description": "For xlsx/csv", "items": {"type": "object", "properties": {
                "name": {"type": "string"}, "rows": {"type": "array", "items": {"type": "array", "items": {"type": "string"}}}}}}},
            "required": ["format", "title"]}}},
    {"type": "function", "function": {"name": "create_video", "description": "Render a short video (slides with animated text, optional generated pictures).",
        "parameters": {"type": "object", "properties": {
            "format": {"type": "string", "enum": ["9:16", "16:9", "1:1"]},
            "accent": {"type": "string", "description": "Accent colour #hex"},
            "scenes": {"type": "array", "minItems": 1, "maxItems": 10, "items": {"type": "object", "properties": {
                "title": {"type": "string"}, "text": {"type": "string"},
                "bg": {"type": "array", "items": {"type": "string"}, "description": "Two #hex colours, top→bottom"},
                "image_prompt": {"type": "string", "description": "English prompt for a background picture (optional)"},
                "duration": {"type": "number", "minimum": 2, "maximum": 8},
                "anim": {"type": "string", "enum": ["slide", "fade", "zoom", "type"]}}}}},
            "required": ["scenes"]}}},
]


def status(chat, text):
    r = tg("sendMessage", chat_id=chat, text=text)
    return (r.get("result") or {}).get("message_id")


def drop(chat, mid):
    if mid:
        tg("deleteMessage", chat_id=chat, message_id=mid)


def allowed(uid, kind, lang, chat):
    if uid == core.ADMIN:
        db_count(uid, kind, lang); return True
    r = db_count(uid, kind, lang)
    if r and (r.get("n") or 0) > core.LIMITS[kind]:
        tg("sendMessage", chat_id=chat, text=T[lang]["limit"].format(k=T[lang]["kinds"][kind])); return False
    return True


def db_count(uid, kind, lang):
    return core.db("count", uid=uid, kind=kind, lang=lang)


# ---------- reading the user's message ----------
def read_doc(name, data):
    n = (name or "").lower()
    try:
        if n.endswith(".pdf"):
            from pypdf import PdfReader
            return "\n".join((p.extract_text() or "") for p in PdfReader(io.BytesIO(data)).pages[:60])
        if n.endswith(".docx"):
            from docx import Document
            d = Document(io.BytesIO(data))
            out = [p.text for p in d.paragraphs]
            for t in d.tables:
                out += [" | ".join(c.text for c in r.cells) for r in t.rows]
            return "\n".join(out)
        if n.endswith((".xlsx", ".xlsm")):
            from openpyxl import load_workbook
            wb = load_workbook(io.BytesIO(data), read_only=True, data_only=True); out = []
            for ws in wb.worksheets[:5]:
                out.append(f"## {ws.title}")
                for i, r in enumerate(ws.iter_rows(values_only=True)):
                    if i > 300: break
                    out.append(" | ".join("" if v is None else str(v) for v in r))
            return "\n".join(out)
        return data.decode("utf-8", "replace")
    except Exception as e:
        return f"[could not read the file: {e}]"


def user_content(m, lang, chat):
    """-> (content for the model, short text to store in history) or (None, None)."""
    text = m.get("text") or m.get("caption") or ""
    parts = []
    if m.get("voice") or m.get("audio") or m.get("video_note"):
        v = m.get("voice") or m.get("audio") or m.get("video_note")
        data = core.file_bytes(v["file_id"])
        if data is None:
            tg("sendMessage", chat_id=chat, text=T[lang]["big"]); return None, None
        try:
            heard = ai.transcribe(data, "voice.mp4" if m.get("video_note") else "voice.ogg")
        except Exception:
            heard = ""
        if not heard:
            tg("sendMessage", chat_id=chat, text=T[lang]["voice_fail"]); return None, None
        text = (text + "\n" if text else "") + heard
    if m.get("photo") or (m.get("document") or {}).get("mime_type", "").startswith("image/"):
        fid = m["photo"][-1]["file_id"] if m.get("photo") else m["document"]["file_id"]
        data = core.file_bytes(fid)
        if data is None:
            tg("sendMessage", chat_id=chat, text=T[lang]["big"]); return None, None
        parts.append({"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + base64.b64encode(data).decode()}})
        text = text or {"ru": "Что на изображении?", "uz": "Rasmda nima bor?"}.get(lang, "What is in this image?")
    elif m.get("document"):
        d = m["document"]
        data = core.file_bytes(d["file_id"])
        if data is None:
            tg("sendMessage", chat_id=chat, text=T[lang]["big"]); return None, None
        body = read_doc(d.get("file_name"), data)[:60000]
        text = (text or "Разбери этот файл.") + f"\n\n[file: {d.get('file_name')}]\n{body}"
    if not text and not parts:
        return None, None
    stored = text if len(text) < 6000 else text[:6000] + "…"
    if parts:
        return [{"type": "text", "text": text}] + parts, "[image] " + stored
    return text, stored


# ---------- tools ----------
def do_image(chat, uid, lang, a):
    if not allowed(uid, "img", lang, chat):
        return "limit reached"
    n = max(1, min(4, int(a.get("count") or 1)))
    mid = status(chat, T[lang]["draw"])
    tg("sendChatAction", chat_id=chat, action="upload_photo")
    got = []
    for i in range(n):
        try:
            got.append(ai.image(a.get("prompt") or "", a.get("aspect") or "1:1", seed=int(time.time()) + i))
        except Exception as e:
            print("image fail", e); break
    drop(chat, mid)
    if not got:
        tg("sendMessage", chat_id=chat, text=T[lang]["busy"]); return "image generation failed"
    if len(got) == 1:
        tg("sendPhoto", files={"photo": ("image.jpg", got[0])}, chat_id=chat)
    else:
        media = [{"type": "photo", "media": f"attach://p{i}"} for i in range(len(got))]
        tg("sendMediaGroup", files={f"p{i}": (f"p{i}.jpg", b) for i, b in enumerate(got)}, chat_id=chat, media=media)
    return f"sent {len(got)} image(s)"


def do_file(chat, uid, lang, a):
    if not allowed(uid, "file", lang, chat):
        return "limit reached"
    tg("sendChatAction", chat_id=chat, action="upload_document")
    name, data = files.make(a.get("format"), a.get("title"), a.get("content"), a.get("sheets"))
    r = tg("sendDocument", files={"document": (name, data)}, chat_id=chat, caption="📄 " + name)
    return f"sent {name}" if r.get("ok") else f"send failed: {r.get('description')}"


def do_video(chat, uid, lang, a):
    if not allowed(uid, "vid", lang, chat):
        return "limit reached"
    mid = status(chat, T[lang]["film"])
    fmt = a.get("format") or "9:16"
    aspect = {"9:16": "9:16", "16:9": "16:9", "1:1": "1:1"}.get(fmt, "9:16")
    from PIL import Image
    scenes = []
    for s in (a.get("scenes") or [])[:10]:
        s = dict(s)
        if s.get("image_prompt"):
            try:
                s["image"] = Image.open(io.BytesIO(ai.image(s["image_prompt"], aspect)))
            except Exception as e:
                print("scene image fail", e)
        scenes.append(s)
    tg("sendChatAction", chat_id=chat, action="upload_video")
    path = os.path.join(tempfile.mkdtemp(), "video.mp4")
    try:
        dur, W, H = video.render({"format": fmt, "accent": a.get("accent"), "scenes": scenes}, path)
    except Exception as e:
        drop(chat, mid); tg("sendMessage", chat_id=chat, text=T[lang]["busy"]); return f"render failed {e}"
    with open(path, "rb") as f:
        r = tg("sendVideo", files={"video": ("video.mp4", f.read())}, chat_id=chat, duration=int(dur), width=W, height=H,
               supports_streaming="true", timeout=120)
    drop(chat, mid)
    return f"sent a {dur:.0f}s video" if r.get("ok") else f"send failed: {r.get('description')}"


RUN = {"generate_image": do_image, "create_file": do_file, "create_video": do_video}


# ---------- the turn ----------
def turn(m):
    chat, user = m["chat"]["id"], m.get("from") or {}
    uid, lang = user.get("id"), core.lang_of(user)
    if not allowed(uid, "msg", lang, chat):
        return
    tg("sendChatAction", chat_id=chat, action="typing")
    content, stored = user_content(m, lang, chat)
    if content is None:
        return
    hist = core.db("hist", uid=uid) or []
    msgs = [{"role": "system", "content": SYSTEM.format(today=time.strftime("%Y-%m-%d"))}]
    msgs += [{"role": h["role"], "content": h["content"]} for h in hist if h.get("content")]
    msgs.append({"role": "user", "content": content})
    try:
        reply, prov = ai.chat(msgs, TOOLS, deadline=time.time() + 150)
    except ai.AIError as e:
        print("chat fail", e); tg("sendMessage", chat_id=chat, text=T[lang]["busy"]); return
    text = (reply.get("content") or "").strip()
    done = []
    calls = reply.get("tool_calls") or []
    if text and calls:
        core.send_text(chat, text)
    for c in calls[:4]:
        fn = (c.get("function") or {})
        try:
            args = json.loads(fn.get("arguments") or "{}")
        except Exception:
            args = {}
        if fn.get("name") in RUN:
            try:
                done.append(f"{fn['name']}: " + RUN[fn["name"]](chat, uid, lang, args))
            except Exception as e:
                print("tool fail", fn.get("name"), repr(e)); done.append(f"{fn['name']}: failed")
                tg("sendMessage", chat_id=chat, text=T[lang]["busy"])
    if text and not calls:
        core.send_text(chat, text, reply_to=m.get("message_id") if len(text) < 300 else None)
    if not text and not calls:
        tg("sendMessage", chat_id=chat, text=T[lang]["busy"])
    core.db("add", uid=uid, items=[{"role": "user", "content": stored},
                                   {"role": "assistant", "content": (text or "") + ("\n[" + "; ".join(done) + "]" if done else "")}],
            prov=prov)
