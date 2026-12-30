"""Telegram webhook: answers commands at once and hands every real request to /api/worker."""
import hmac, json, os, sys
from http.server import BaseHTTPRequestHandler
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
import core
from core import T, tg


def handle(u):
    m = u.get("message") or u.get("edited_message")
    if not m or (m.get("chat") or {}).get("type") != "private":
        return
    user = m.get("from") or {}
    lang = core.lang_of(user)
    text = (m.get("text") or "").strip()
    chat = m["chat"]["id"]
    if text.startswith("/start"):
        core.db("seen", uid=user.get("id"), lang=lang, src=text[7:][:40])
        return tg("sendMessage", chat_id=chat, text=T[lang]["start"], parse_mode="HTML")
    if text.startswith("/help"):
        return tg("sendMessage", chat_id=chat, text=T[lang]["help"], parse_mode="HTML")
    if text.startswith(("/new", "/reset", "/clear")):
        core.db("reset", uid=user.get("id"))
        return tg("sendMessage", chat_id=chat, text=T[lang]["new"])
    if text.startswith("/stats") and user.get("id") == core.ADMIN:
        s = core.db("stats") or {}
        return tg("sendMessage", chat_id=chat, text="📊 " + json.dumps(s, ensure_ascii=False, indent=1)[:3500])
    if text.startswith("/") and " " not in text:
        return tg("sendMessage", chat_id=chat, text=T[lang]["help"], parse_mode="HTML")
    tg("sendChatAction", chat_id=chat, action="typing")
    core.kick_worker({"message": m})


class handler(BaseHTTPRequestHandler):
    def _ok(self, b=b"ok"):
        self.send_response(200); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)

    def do_GET(self):
        self._ok()

    def do_POST(self):
        if not hmac.compare_digest(self.headers.get("X-Telegram-Bot-Api-Secret-Token") or "", core.SECRET):
            self.send_response(403); self.end_headers(); return
        n = int(self.headers.get("Content-Length") or 0)
        try:
            handle(json.loads(self.rfile.read(n) or b"{}"))
        except Exception as e:
            print("webhook error", repr(e))
        self._ok()
