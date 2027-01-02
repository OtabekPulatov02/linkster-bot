"""Admin metrics proxy: header X-Admin-Key, ?days=14 -> JSON from Supabase RPCs.

People are never shown by name, @username or Telegram ID: every user field is replaced by a pseudonymous
code (ids.code, e.g. U-17) before the JSON leaves the server.
"""
import json, os, sys
from http.server import BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
import requests
import ids

SB = lambda: os.environ["SUPABASE_URL"]
HDR = lambda: {"apikey": os.environ["SUPABASE_KEY"], "Content-Type": "application/json"}
from ids import anon


def fill_names(data):      # kept for compatibility: names are no longer looked up
    data.pop("unnamed", None)


class handler(BaseHTTPRequestHandler):
    def _send(self, code, b):
        if code in (200, 403) and getattr(self, "_auth_logged", None) is None and hasattr(self, "_guard"):
            self._auth_logged = True
            self._guard.result(self.headers, code == 200)
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(b)

    def do_POST(self):
        """POST /api/stats?action=reset_errors: errors count again from now (no rows are deleted)."""
        import guard
        self._guard = guard
        if guard.locked(self.headers):
            return self._send(429, b'{"error":"locked"}')
        if (parse_qs(urlparse(self.path).query).get("action") or [""])[0] != "reset_errors":
            return self._send(400, b'{"error":"unknown action"}')
        try:
            r = requests.post(f"{SB()}/rest/v1/rpc/linkster_errors_reset", timeout=10, headers=HDR(),
                              json={"p_key": guard.key_of(self.headers)})
        except Exception:
            return self._send(502, b'{"error":"upstream"}')
        if r.status_code != 200:
            return self._send(403, b'{"error":"denied"}')
        self._send(200, r.content)

    def do_GET(self):
        if "warm=1" in (self.path or ""):      # warm-up ping: no data, no auth
            self.send_response(204); self.end_headers(); return
        import guard
        self._guard = guard
        q = parse_qs(urlparse(self.path).query)
        key = guard.key_of(self.headers)
        if guard.locked(self.headers):
            return self._send(429, b'{"error":"locked"}')
        days = int((q.get("days") or ["14"])[0] or 14)
        if (q.get("only") or [""])[0] == "ratings":
            try:
                rt = requests.post(f"{SB()}/rest/v1/rpc/linkster_ratings_list", timeout=15, headers=HDR(),
                                   json={"p_key": key, "p_limit": 500})
            except Exception:
                return self._send(502, b'{"error":"upstream"}')
            if rt.status_code != 200:
                return self._send(403, b'{"error":"denied"}')
            data = {"ratings": rt.json()}
            return self._send(200, json.dumps(anon(data), ensure_ascii=False).encode())
        if (q.get("only") or [""])[0] == "users":
            try:
                ru = requests.post(f"{SB()}/rest/v1/rpc/linkster_users_list", timeout=15, headers=HDR(),
                                   json={"p_key": key})
            except Exception:
                return self._send(502, b'{"error":"upstream"}')
            if ru.status_code != 200:
                return self._send(403, b'{"error":"denied"}')
            data = {"users": ru.json()}
            return self._send(200, json.dumps(anon(data), ensure_ascii=False).encode())
        # every query in parallel over one keep-alive session (they used to run one after another)
        from concurrent.futures import ThreadPoolExecutor
        S = requests.Session()
        def rpc(fn, body, t=15):
            return S.post(f"{SB()}/rest/v1/rpc/{fn}", timeout=t, headers=HDR(), json={"p_key": key, **body})
        with ThreadPoolExecutor(5) as ex:
            f_st = ex.submit(rpc, "linkster_stats", {"p_days": days})
            f_rf = ex.submit(rpc, "linkster_refs", {}, 10)
            f_rt = ex.submit(rpc, "linkster_ratings_list", {"p_limit": 500}, 10)
            f_us = ex.submit(rpc, "linkster_users_list", {})
            f_ft = ex.submit(rpc, "linkster_features", {}, 10)
            try:
                r = f_st.result()
            except Exception:
                return self._send(502, b'{"error":"upstream"}')
            if r.status_code != 200:
                return self._send(403, b'{"error":"denied"}')
            data = r.json()
            try:
                rr = f_rf.result(); data["refs"] = rr.json() if rr.status_code == 200 else []
            except Exception:
                data["refs"] = []
            try:
                rt = f_rt.result(); rl = rt.json() if rt.status_code == 200 else []
                data["ratings_sum"] = {"n": len(rl), "avg": round(sum(int(r.get("stars") or 0) for r in rl) / len(rl), 2) if rl else None,
                                       "last": rl[0]["ts"] if rl else None}
            except Exception:
                data["ratings_sum"] = {"n": 0, "avg": None}
            data["ratings"] = []
            try:
                rf = f_ft.result(); data["features"] = rf.json() if rf.status_code == 200 else []
            except Exception:
                data["features"] = []
            try:
                ru = f_us.result(); data["users"] = ru.json() if ru.status_code == 200 else []
            except Exception:
                data["users"] = []
        data.pop("unnamed", None)
        self._send(200, json.dumps(anon(data), ensure_ascii=False).encode())
