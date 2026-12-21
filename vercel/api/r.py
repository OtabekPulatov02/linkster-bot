"""Ad click redirect: /api/r?a=<ad id>&u=<user id> -> logs the click, 302 to the sponsor's URL.
The target comes from the stored ad, never from the query, so this cannot be used as an open redirect."""
import json, os, sys
from http.server import BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
import core


class handler(BaseHTTPRequestHandler):
    def do_GET(self):
        q = parse_qs(urlparse(self.path).query)
        ad = core.ad_get() or {}
        a, u = q.get("a", [""])[0], q.get("u", [""])[0]
        target = ad.get("url") if ad.get("id") == a else None
        if not target:
            target = f"https://t.me/{core.BOT_USERNAME}"
        else:
            core.log("ad_click", int(u) if u.isdigit() else None, detail=a)
        self.send_response(302); self.send_header("Location", target); self.send_header("Cache-Control", "no-store")
        self.end_headers()
