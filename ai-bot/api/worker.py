"""Long work for one message (model calls, images, files, video). Started by the webhook, fire-and-forget."""
import hmac, json, os, sys
from http.server import BaseHTTPRequestHandler
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
import core


class handler(BaseHTTPRequestHandler):
    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        try:
            p = json.loads(self.rfile.read(n) or b"{}")
        except Exception:
            p = {}
        if not hmac.compare_digest(str(p.get("secret") or ""), core.SECRET):
            self.send_response(403); self.end_headers(); return
        import brain   # the caller has already hung up; the work runs, then we answer
        try:
            brain.turn(p["message"])
        except Exception as e:
            import traceback; traceback.print_exc()
            try:
                lang = core.lang_of(p["message"].get("from"))
                core.tg("sendMessage", chat_id=p["message"]["chat"]["id"], text=core.T[lang]["busy"])
            except Exception:
                pass
        self.send_response(200); self.send_header("Content-Length", "2"); self.end_headers(); self.wfile.write(b"ok")
