"""Admin: send one message to everyone who ever pressed /start.
POST /api/broadcast  header X-Admin-Key, JSON {"text": "...", "parse_mode": "HTML"}.
The admin key is checked inside the database function that returns the recipients."""
import json, os, sys, time
from http.server import BaseHTTPRequestHandler
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
import requests
import core


class handler(BaseHTTPRequestHandler):
    def _send(self, code, obj):
        b = json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(code); self.send_header("Content-Type", "application/json; charset=utf-8")
        self.end_headers(); self.wfile.write(b)

    def do_POST(self):
        import guard
        if guard.locked(self.headers):
            return self._send(429, {"error": "locked"})
        key = guard.key_of(self.headers)
        try:
            body = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
        except ValueError:
            return self._send(400, {"error": "bad json"})
        text = (body.get("text") or "").strip()
        if not text or len(text) > 4000:
            return self._send(400, {"error": "text required, up to 4000 chars"})
        r = requests.post(f"{os.environ['SUPABASE_URL']}/rest/v1/rpc/linkster_user_ids", timeout=15,
                          headers={"apikey": os.environ["SUPABASE_KEY"], "Content-Type": "application/json"},
                          json={"p_key": key})
        guard.result(self.headers, r.status_code == 200)
        if r.status_code != 200:
            return self._send(403, {"error": "denied"})
        ids = r.json() or []
        sent, failed = 0, []
        for uid in ids:
            res = core.tg("sendMessage", chat_id=uid, text=text, parse_mode=body.get("parse_mode") or "HTML",
                          disable_web_page_preview=True)
            if res.get("ok"):
                sent += 1
            else:
                failed.append({"id": uid, "error": str(res.get("description"))[:100]})
            time.sleep(0.05)
        core.log("broadcast", core.admin_id(), detail=f"sent {sent}/{len(ids)}: {text[:200]}")
        self._send(200, {"total": len(ids), "sent": sent, "failed": failed})
