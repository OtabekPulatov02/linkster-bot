"""Daily cron: touches the Supabase database so the free plan does not pause it after 7 quiet days
(a paused database took the admin panel down with 502). Vercel calls it with the CRON_SECRET header."""
import json, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from http.server import BaseHTTPRequestHandler
import requests


class handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if "watch=1" in (self.path or ""):
            # public and harmless: every 5 min from GitHub Actions — restarts stuck download jobs, warns on error spikes
            import core
            code = 200
            try:
                last = float((core.kv_get("watch_last") or {}).get("v") or 0)
                if time.time() - last < 90:      # public URL: repeated calls can't flood the owner or Telegram
                    out = {"skip": "too soon"}
                else:
                    out = core.run_watchdog()
                # keep the admin endpoints warm so the panel opens without a cold start
                host = os.environ.get("VERCEL_PROJECT_PRODUCTION_URL") or os.environ.get("VERCEL_URL")
                for ep in ("stats", "history"):
                    try: requests.get(f"https://{host}/api/{ep}?warm=1", timeout=2)
                    except Exception: pass
            except Exception as e:
                out, code = {"error": repr(e)[:200]}, 500   # a failing run fails the GitHub job -> GitHub emails the owner
            b = json.dumps(out).encode()
            self.send_response(code); self.send_header("Content-Type", "application/json"); self.end_headers()
            self.wfile.write(b); return
        if "rotate=1" in (self.path or ""):
            # public, harmless and throttled (once per 3 h via kv): refresh the YouTube login cookies.
            # Called every few hours by a GitHub Actions schedule, because Vercel Hobby crons run once a day.
            import core
            out = {"rotate": core.rotate_cookies(min_age=3 * 3600)}
            try:
                core.watchdog_alive_check()
            except Exception as e:
                out["watch_alive"] = repr(e)[:150]
            try:
                out["cleanup"] = core.job_rpc("cleanup") or "ok"     # old jobs, button links, long log texts
            except Exception as e:
                out["cleanup"] = repr(e)[:150]
            try:
                out["retries"] = core.process_retries()     # "try again" reminders ride the same 4-hourly schedule
            except Exception as e:
                out["retries"] = repr(e)[:150]
            try:
                out["channel"] = core.channel_catchup()
                if not (core.kv_get("chan_btn_fixed2") or {}).get("v"):
                    core.kv_set("chan_btn_fixed2", "1")
                    core.kick_worker({"mode": "chan_fix"})      # long loop: runs in the worker, not here
                    out["chan_buttons"] = "kicked"     # a channel post that failed at 20:00 goes out here
            except Exception as e:
                out["channel"] = repr(e)[:150]
            b = json.dumps(out).encode()
            self.send_response(200); self.send_header("Content-Type", "application/json"); self.end_headers()
            self.wfile.write(b); return
        sec = os.environ.get("CRON_SECRET")
        if sec and self.headers.get("Authorization") != f"Bearer {sec}":
            self.send_response(403); self.end_headers(); return
        if "channel=1" in (self.path or ""):
            import core
            core.kick_worker({"mode": "channel"})
            b = b'{"channel": "kicked"}'
            self.send_response(200); self.send_header("Content-Type", "application/json"); self.end_headers()
            self.wfile.write(b); return
        if "promo=1" in (self.path or ""):
            import core
            core.kick_worker({"mode": "promo"})
            b = b'{"promo": "kicked"}'
            self.send_response(200); self.send_header("Content-Type", "application/json"); self.end_headers()
            self.wfile.write(b); return
        try:
            # any RPC reaches Postgres; a wrong key just answers "denied", which is enough activity
            r = requests.post(f"{os.environ['SUPABASE_URL']}/rest/v1/rpc/linkster_stats", timeout=15,
                              headers={"apikey": os.environ["SUPABASE_KEY"], "Content-Type": "application/json"},
                              json={"p_key": "keepalive", "p_days": 1})
            out = {"db": r.status_code}
        except Exception as e:
            out = {"db": "down", "error": repr(e)[:200]}
        try:
            import core
            out["webhook"] = core.ensure_webhook()
            out["profile"] = core.ensure_profile()
            out["indexnow"] = core.ping_indexnow("indexnow=1" in (self.path or ""))
            core.kick_worker({"mode": "health"})   # daily YouTube check, alerts the owner when cookies die
            core.watchdog_alive_check()
        except Exception as e:
            out["webhook"] = repr(e)[:200]
        b = json.dumps(out).encode()
        self.send_response(200); self.send_header("Content-Type", "application/json"); self.end_headers(); self.wfile.write(b)
