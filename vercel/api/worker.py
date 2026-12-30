import json, os, sys
from http.server import BaseHTTPRequestHandler
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
import core


class handler(BaseHTTPRequestHandler):
    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        p = json.loads(self.rfile.read(n) or b"{}")
        import hmac
        if not hmac.compare_digest(str(p.get("secret") or ""), core.SECRET):
            self.send_response(403); self.end_headers(); return
        jid = p.get("job_id")
        if jid:
            core.job_rpc("set", jid, status="running")
        try:
            if p.get("mode") == "chan_fix":
                core.kv_set("chan_btn_fixed", "")
                res = core.chan_fix_buttons()
                if core.admin_id():
                    core.tg("sendMessage", chat_id=core.admin_id(), text=f"🧹 Кнопки под старыми постами канала убраны: {res}")
                return
            if p.get("mode") == "song":
                core.run_song(p["chat_id"], p["msg_id"], p["song"], p.get("lang", "ru"))
                return
            if p.get("mode") == "feature_push":
                print("[feature_push]", core.feature_push(p.get("name") or "groups"))
                return
            if p.get("mode") == "health":
                core.run_health(notify_ok=bool(p.get("notify_ok")))
            elif p.get("mode") == "inline_yt":
                print("[inline_yt]", core.run_inline_yt(p["inline_id"], p["vid"], p.get("lang", "ru"), p.get("uid")))
            elif p.get("mode") == "channel":
                print("[daily] channel", core.run_channel())
            elif p.get("mode") == "promo":
                for job in (core.run_promo, core.weekly_report):   # one failing must not stop the other
                    try:
                        print("[daily]", job.__name__, job())
                    except Exception as e:
                        print("[daily]", job.__name__, "error", repr(e))
            elif p.get("mode") == "business":
                core.run_business_job(p["bc"], p["chat_id"], p["reply_to"], p["url"], p["owner"], p["lang"],
                                      p.get("source", "business"))
            else:
                core.run_job(p["chat_id"], p["msg_id"], p["url"], p["fmt"], p["lang"], p.get("source", "bot"),
                              p.get("reply_to"))
        except Exception as e:
            print("worker error", repr(e))
            core.log("crash", p.get("chat_id") or p.get("owner"), source=p.get("mode") or "worker",
                     detail=f"worker {p.get('mode') or 'job'}: {repr(e)[:400]}")
        if jid:
            core.job_rpc("set", jid, status="done")   # handled: the user got the media or an explained error
        self.send_response(200); self.end_headers(); self.wfile.write(b"done")
