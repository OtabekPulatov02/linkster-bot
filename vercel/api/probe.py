"""Admin-only diagnostics: GET /api/probe?u=<url>  (header X-Admin-Key)
Shows what the bot can extract for a link (Instagram media list, YouTube client results)
without sending anything to Telegram."""
import json, os, sys, tempfile
from http.server import BaseHTTPRequestHandler
from pathlib import Path
from urllib.parse import urlparse, parse_qs
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
import requests
import core, ig


def is_admin(key):
    try:
        # linkster_stats checks the admin key server-side and refuses anything else
        r = requests.post(f"{os.environ['SUPABASE_URL']}/rest/v1/rpc/linkster_stats", timeout=10,
                          headers={"apikey": os.environ["SUPABASE_KEY"], "Content-Type": "application/json"},
                          json={"p_key": key, "p_days": 1})
        return r.status_code == 200
    except Exception:
        return False


class handler(BaseHTTPRequestHandler):
    def do_GET(self):
        import guard
        q = parse_qs(urlparse(self.path).query)
        if guard.locked(self.headers):
            self.send_response(429); self.end_headers(); return
        ok = is_admin(guard.key_of(self.headers))      # header only: keys in URLs end up in logs
        guard.result(self.headers, ok)
        if not ok:
            self.send_response(403); self.end_headers(); return
        if q.get("nocookies", ["0"])[0] == "1":
            core.cookies_file = lambda: None          # diagnose: is a dead login making things worse?
        if q.get("noproxy", ["0"])[0] == "1":
            core.proxy = lambda: None
        url, kind = core.clean_url(q.get("u", [""])[0])
        out = {"url": url, "kind": kind}
        if q.get("ip", ["0"])[0] == "1":
            px = core.proxy()
            for name, p in (("server", None), ("proxy", px)):
                try:
                    r = requests.get("https://ipinfo.io/json", timeout=15, proxies={"https": p, "http": p} if p else None)
                    j = r.json()
                    out[f"ip_{name}"] = {k: j.get(k) for k in ("ip", "country", "org")}
                except Exception as e:
                    out[f"ip_{name}"] = repr(e)[:150]
        if kind == "ig":
            try:
                core.tools()
                res = (ig.fetch_story(url, core.cookies_file(), core.proxy()) if ig.story_target(url) else
                       ig.fetch(url, core.cookies_file(), core.ydl_opts(Path(tempfile.mkdtemp(dir=core.TMP)))))
                out["ig"] = {"owner": res["owner"], "n": len(res["items"]),
                             "items": [{"type": i["type"], "w": i.get("w"), "h": i.get("h"), "url": i["url"][:90]} for i in res["items"]]}
            except ig.IGError as e:
                out["ig_error"] = {"key": e.key, "detail": e.detail}
        if kind and q.get("ytdlp", ["1"])[0] == "1":
            core.tools()
            ladder = core.CLIENT_LADDER if kind == "yt" else [None]
            for c in ladder:
                try:
                    info = core.probe(url, Path(tempfile.mkdtemp(dir=core.TMP)), c)
                    out[f"ytdlp {c}"] = f"OK {info.get('title')} formats={len(info.get('formats') or [])}"
                    break
                except Exception as e:
                    out[f"ytdlp {c}"] = "ERR " + str(e)[:300]
        b = core.redact(json.dumps(out, ensure_ascii=False, indent=1)).encode()
        self.send_response(200); self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store"); self.end_headers(); self.wfile.write(b)
