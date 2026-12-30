"""GET /api/setup: points the bot's webhook at this deployment and sets its commands and descriptions.
Safe to call again; reveals nothing secret (only which providers have keys)."""
import json, os, sys
from http.server import BaseHTTPRequestHandler
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
import core
from core import tg

DESC = {
    "ru": ("Бесплатный ИИ-помощник: ответы, картинки, файлы Word/PDF/Excel/MD, видео-ролики. Понимает голосовые и фото.",
           "Бесплатный ИИ: тексты, картинки, файлы, видео"),
    "uz": ("Bepul sun'iy intellekt: javoblar, rasmlar, Word/PDF/Excel/MD fayllar, video. Ovozli xabar va rasmni tushunadi.",
           "Bepul AI: matn, rasm, fayl, video"),
    "en": ("Free AI assistant: answers, images, Word/PDF/Excel/MD files, short videos. Understands voice notes and photos.",
           "Free AI: text, images, files, video"),
}
CMDS = {"ru": [("new", "Новая тема"), ("help", "Что я умею")], "uz": [("new", "Yangi mavzu"), ("help", "Imkoniyatlar")],
        "en": [("new", "New topic"), ("help", "What I can do")]}


class handler(BaseHTTPRequestHandler):
    def do_GET(self):
        host = os.environ.get("VERCEL_PROJECT_PRODUCTION_URL") or os.environ.get("VERCEL_URL")
        out = {"token": bool(core.TOKEN)}
        if core.TOKEN:
            out["webhook"] = tg("setWebhook", url=f"https://{host}/api/webhook", secret_token=core.SECRET,
                                allowed_updates=["message", "edited_message"], drop_pending_updates=False).get("ok")
            for lg, (d, sd) in DESC.items():
                code = None if lg == "ru" else lg
                tg("setMyDescription", description=d, **({"language_code": code} if code else {}))
                tg("setMyShortDescription", short_description=sd, **({"language_code": code} if code else {}))
                tg("setMyCommands", commands=[{"command": c, "description": t} for c, t in CMDS[lg]], **({"language_code": code} if code else {}))
            out["me"] = (tg("getMe").get("result") or {}).get("username")
        out["db"] = core.db("ping")
        out["providers"] = [p["name"] for p in __import__("ai").providers()]
        b = json.dumps(out).encode()
        self.send_response(200); self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(b)))
        self.end_headers(); self.wfile.write(b)
