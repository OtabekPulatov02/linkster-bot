import json, os, sys
from http.server import BaseHTTPRequestHandler
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
import core
from core import T, tg, clean_url, lang_of


def handle_business(u):
    import ig
    if "business_connection" in u:
        c = u["business_connection"]
        owner = c.get("user") or {}
        lang = lang_of(owner)
        uid = c.get("user_chat_id") or owner.get("id")
        if not c.get("is_enabled"):
            key = "biz_off"
        else:
            key = "biz_on" if core.biz_can_reply(c) else "biz_noreply"
        core.log("business_" + ("on" if c.get("is_enabled") else "off"), owner.get("id"), lang=lang, source="business",
                 **core.who(owner))
        if uid:
            tg("sendMessage", chat_id=uid, text=T[lang][key], parse_mode="HTML")
        return
    m = u["business_message"]
    bc = m.get("business_connection_id")
    if m.get("sender_business_bot") or (m.get("from") or {}).get("is_bot"):
        return
    text = m.get("text") or m.get("caption") or ""
    url, kind = clean_url(text)
    if not url or (kind == "ig" and not (ig.shortcode(url) or ig.story_target(url))):   # profiles etc. are skipped
        return
    conn = (tg("getBusinessConnection", business_connection_id=bc).get("result") or {})
    owner = conn.get("user") or {}
    if not conn.get("is_enabled") or not core.biz_can_reply(conn):
        return
    lang = lang_of(owner)
    core.log("link", owner.get("id"), lang=lang, platform=kind, fmt="mp4", source="business", **core.who(owner))
    core.kick_worker({"mode": "business", "bc": bc, "chat_id": m["chat"]["id"], "reply_to": m["message_id"],
                      "url": url, "owner": owner.get("id"), "lang": lang})


def handle_cookie_upload(m, doc):
    import requests
    chat = m["chat"]["id"]
    if (doc.get("file_size") or 0) > 512 * 1024:
        return tg("sendMessage", chat_id=chat, text="Файл слишком большой для cookies.txt.")
    f = (tg("getFile", file_id=doc["file_id"]).get("result") or {}).get("file_path")
    if not f:
        return tg("sendMessage", chat_id=chat, text="Не смог скачать файл, пришли ещё раз.")
    text = requests.get(f"https://api.telegram.org/file/bot{core.TOKEN}/{f}", timeout=15).text
    body, st = core.filter_cookies(text)
    # the file is a login session: remove it from the chat right away
    tg("deleteMessage", chat_id=chat, message_id=m["message_id"])
    if not (st["yt"] or st["ig"]):
        return tg("sendMessage", chat_id=chat, text="В файле нет cookies входа YouTube или Instagram. "
                                                    "Нужен cookies.txt, выгруженный после входа в аккаунт.")
    if not core.kv_set("cookies", body):
        return tg("sendMessage", chat_id=chat, text="Не смог сохранить cookies, база недоступна. Попробуй позже.")
    tg("sendMessage", chat_id=chat, text=(f"🍪 Принял cookies: YouTube — {'да' if st['yt'] else 'нет'}, "
                                          f"Instagram — {'да' if st['ig'] else 'нет'}. Файл из чата удалил.\n"
                                          "Проверяю YouTube…"))
    core.kick_worker({"mode": "health", "notify_ok": True})


def handle(u):
    if "business_connection" in u or "business_message" in u:
        return handle_business(u)
    if "callback_query" in u:
        cq = u["callback_query"]
        msg = cq.get("message") or {}
        lang = lang_of(cq["from"])
        data = cq.get("data", "")
        if not data.startswith("d:") or not msg:
            return tg("answerCallbackQuery", callback_query_id=cq["id"])
        fmt = "mp3" if data == "d:mp3" else "mp4"
        src = (msg.get("reply_to_message") or {}).get("text") or ""
        url, kind = clean_url(src)
        if not url:
            tg("answerCallbackQuery", callback_query_id=cq["id"], text=T[lang]["expired"], show_alert=True)
            return
        tg("answerCallbackQuery", callback_query_id=cq["id"])
        tg("editMessageText", chat_id=msg["chat"]["id"], message_id=msg["message_id"], text=T[lang]["queue"])
        core.log("link", msg["chat"]["id"], lang=lang, platform=kind, fmt=fmt, source="bot", **core.who(cq.get("from")))
        link_id = (msg.get("reply_to_message") or {}).get("message_id")
        core.kick_worker({"chat_id": msg["chat"]["id"], "msg_id": msg["message_id"], "url": url, "fmt": fmt, "lang": lang,
                          "reply_to": link_id})
        return
    m = u.get("message") or {}
    if not m or "from" not in m:
        return
    lang, chat = lang_of(m["from"]), m["chat"]["id"]
    doc = m.get("document")
    if doc and m["from"]["id"] == core.admin_id() and m["chat"]["type"] == "private":
        return handle_cookie_upload(m, doc)
    text = m.get("text") or m.get("caption") or ""
    if text.startswith("/business"):
        tg("sendMessage", chat_id=chat, text=T[lang]["biz_help"], parse_mode="HTML")
        return
    if text.startswith(("/start", "/help")):
        core.log("start", m["from"]["id"], lang=lang, source="bot", **core.who(m["from"]))
        tg("sendMessage", chat_id=chat, text=T[lang]["start"], parse_mode="HTML")
        return
    url, kind = clean_url(text)
    if not url:
        tg("sendMessage", chat_id=chat, text=T[lang][kind], reply_to_message_id=m["message_id"])
        return
    kb = {"inline_keyboard": [[{"text": T[lang]["mp4"], "callback_data": "d:mp4"},
                               {"text": T[lang]["mp3"], "callback_data": "d:mp3"}]]}
    tg("sendMessage", chat_id=chat, text=T[lang]["choose"], reply_to_message_id=m["message_id"], reply_markup=kb)


class handler(BaseHTTPRequestHandler):
    def _ok(self, body=b"ok"):
        self.send_response(200); self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)

    def do_GET(self):
        self._ok()

    def do_POST(self):
        if self.headers.get("X-Telegram-Bot-Api-Secret-Token") != core.SECRET:
            self.send_response(403); self.end_headers(); return
        n = int(self.headers.get("Content-Length") or 0)
        try:
            handle(json.loads(self.rfile.read(n) or b"{}"))
        except Exception as e:
            print("webhook error", repr(e))
        self._ok()
