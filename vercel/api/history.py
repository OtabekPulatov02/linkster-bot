"""Admin: every download ever, newest first, with keyset paging.
GET /api/history?limit=50&before=<ISO ts>&status=ok|fail&platform=yt|ig&q=<user code U-XXXXXX or link text>
Header X-Admin-Key. Users come back as pseudonymous codes, never names or Telegram IDs."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from http.server import BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs
import requests


class handler(BaseHTTPRequestHandler):
    def _send(self, code, b):
        if code in (200, 403) and hasattr(self, "_guard") and not getattr(self, "_auth_logged", False):
            self._auth_logged = True
            self._guard.result(self.headers, code == 200)
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        if "warm=1" in (self.path or ""):      # warm-up ping: no data, no auth
            self.send_response(204); self.end_headers(); return
        q = parse_qs(urlparse(self.path).query)
        g = lambda k: (q.get(k) or [""])[0].strip() or None
        import guard
        if guard.locked(self.headers):
            return self._send(429, b'{"error":"locked"}')
        key = guard.key_of(self.headers)
        self._guard = guard
        try:
            limit = int(g("limit") or 50)
        except ValueError:
            limit = 50
        qtext = (g("q") or "")[:80] or None
        if qtext and qtext.upper().startswith("U-"):    # a user code: find whose it is (codes are one-way)
            import ids
            try:
                ru = requests.post(f"{os.environ['SUPABASE_URL']}/rest/v1/rpc/linkster_users_list", timeout=15,
                                   headers={"apikey": os.environ["SUPABASE_KEY"], "Content-Type": "application/json"},
                                   json={"p_key": key})
                match = [u["user_id"] for u in (ru.json() if ru.status_code == 200 else []) if ids.code(u["user_id"]) == qtext.upper()]
            except Exception:
                match = []
            qtext = str(match[0]) if match else "0"
        body = {"p_key": key, "p_limit": limit, "p_before": g("before"),
                "p_status": g("status") if g("status") in ("ok", "fail", "refused") else None,
                "p_platform": g("platform") if g("platform") in ("yt", "ig") else None,
                "p_q": qtext}
        try:
            r = requests.post(f"{os.environ['SUPABASE_URL']}/rest/v1/rpc/linkster_history", timeout=15,
                              headers={"apikey": os.environ["SUPABASE_KEY"], "Content-Type": "application/json"},
                              json=body)
        except Exception:
            return self._send(502, b'{"error":"upstream"}')
        if r.status_code != 200:
            return self._send(403 if "denied" in r.text else 502, b'{"error":"denied"}' if "denied" in r.text else b'{"error":"upstream"}')
        from ids import anon
        self._send(200, json.dumps(anon(r.json()), ensure_ascii=False).encode())
