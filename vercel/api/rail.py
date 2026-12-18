"""Train seat watcher: Tashkent -> Baysun, 18-22 Dec 2026 (one-off for the owner).
GET /api/rail?t=TOKEN            run one check, message the owner on new availability
GET /api/rail?t=TOKEN&probe=URL  (debug) fetch a railway API path and show the raw answer
Called hourly by a GitHub Actions schedule; stops doing anything after the last date."""
import json, os, sys, time
from datetime import datetime, timezone, timedelta
from http.server import BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
import requests
import core

HOSTS = ["https://eticket.railway.uz", "https://eticket.uzrailpass.uz"]
DATES = ["2026-12-18", "2026-12-19", "2026-12-20", "2026-12-21", "2026-12-22"]
TZ = timezone(timedelta(hours=5))
UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131 Safari/537.36"


def session(host):
    s = requests.Session()
    s.headers.update({"User-Agent": UA, "Accept": "application/json", "Accept-Language": "ru",
                      "Origin": host, "Referer": host + "/ru/home"})
    try:
        s.get(host + "/ru/home", timeout=8)
    except Exception:
        pass
    tok = s.cookies.get("XSRF-TOKEN")
    if tok:
        s.headers["X-XSRF-TOKEN"] = tok
    return s


def call(s, host, path, body=None):
    url = host + path
    r = s.post(url, json=body, timeout=12) if body is not None else s.get(url, timeout=12)
    return r


def station_code(s, host, name):
    """Look the station up by name in the railway handbook (cached in kv)."""
    cached = (core.kv_get(f"rail:st:{name}") or {}).get("v")
    if cached:
        return cached
    for path in ("/api/v1/handbook/stations/list", "/api/v3/handbook/stations/list", "/api/v1/handbook/stations"):
        try:
            r = call(s, host, path, {} if "list" in path else None)
            data = r.json()
        except Exception:
            continue
        items = data.get("data") if isinstance(data, dict) else data
        if isinstance(items, dict):
            items = items.get("stations") or list(items.values())
        for st in items or []:
            if not isinstance(st, dict):
                continue
            names = " ".join(str(v) for k, v in st.items() if "name" in k.lower()).lower()
            if name in names:
                code = str(st.get("code") or st.get("stationCode") or st.get("id"))
                core.kv_set(f"rail:st:{name}", code)
                return code
    return None


def seats(s, host, dep, arv, date):
    body = {"directions": {"forward": {"date": date, "depStationCode": dep, "arvStationCode": arv}}}
    r = call(s, host, "/api/v3/handbook/trains/list", body)
    data = r.json()
    trains = (((data.get("data") or {}).get("directions") or {}).get("forward") or {}).get("trains") or []
    out = []
    for tr in trains:
        for car in tr.get("cars") or []:
            free = int(car.get("freeSeats") or 0)
            if free <= 0:
                continue
            kind = str(car.get("typeShow") or car.get("type") or "?")
            price = min([t.get("tariff") or 0 for t in car.get("tariffs") or [{}]] or [0])
            out.append({"train": f"{tr.get('type', '')} {tr.get('number', '')}".strip(),
                        "dep": tr.get("departureDate"), "kind": kind, "free": free, "price": price})
    return out


class handler(BaseHTTPRequestHandler):
    def _send(self, code, obj):
        b = json.dumps(obj, ensure_ascii=False, indent=1).encode()
        self.send_response(code); self.send_header("Content-Type", "application/json; charset=utf-8")
        self.end_headers(); self.wfile.write(b)

    def do_GET(self):
        q = parse_qs(urlparse(self.path).query)
        if not os.environ.get("RAIL_TOKEN") or q.get("t", [""])[0] != os.environ["RAIL_TOKEN"]:
            return self._send(403, {"error": "denied"})
        if q.get("probe"):
            out = {}
            for host in ([q["host"][0]] if q.get("host") else HOSTS):
                t0 = time.time()
                s = session(host)
                out[host + " home"] = {"secs": round(time.time() - t0, 1), "cookies": list(s.cookies.keys())}
                try:
                    body = json.loads(q["body"][0]) if q.get("body") else None
                    r = call(s, host, q["probe"][0], body)
                    out[host] = {"status": r.status_code, "xsrf": bool(s.cookies.get("XSRF-TOKEN")), "text": r.text[:3000]}
                except Exception as e:
                    out[host] = {"error": repr(e)[:300]}
            return self._send(200, out)

        today = datetime.now(TZ).date().isoformat()
        dates = [d for d in DATES if d >= today]
        if not dates:
            return self._send(200, {"done": "all dates passed"})
        report, errors = {}, []
        for host in HOSTS:
            try:
                s = session(host)
                dep = q.get("from", [None])[0] or station_code(s, host, "ташкент") or "2900000"
                arv = q.get("to", [None])[0] or station_code(s, host, "байсун")
                if not arv:
                    errors.append(f"{host}: Baysun station code not found")
                    continue
                for d in dates:
                    report[d] = seats(s, host, dep, arv, d)
                break
            except Exception as e:
                errors.append(f"{host}: {repr(e)[:200]}")
        if not report:
            if errors:
                core.alert_admin("rail_err", "🚆 Проверка билетов Ташкент → Байсун не удалась:\n" + "\n".join(errors), every=6 * 3600)
            return self._send(200, {"errors": errors})

        want = ("плац", "куп", "св", "люкс", "platz", "kupe", "lux", "sv")
        found = {d: [x for x in v if any(w in x["kind"].lower() for w in want)] for d, v in report.items()}
        snapshot = json.dumps({d: sorted(f"{x['train']}|{x['kind']}" for x in v) for d, v in found.items()}, ensure_ascii=False)
        last = (core.kv_get("rail:last") or {}).get("v")
        if snapshot != last and any(found.values()):
            lines = ["🚆 <b>Есть билеты Ташкент → Байсун</b>\n"]
            for d, v in found.items():
                if not v:
                    continue
                lines.append(f"<b>{d[8:10]}.{d[5:7]}</b>")
                for x in v:
                    lines.append(f"• {x['train']} {x['dep'] or ''} — {x['kind']}: {x['free']} мест, от {x['price']:,} сум".replace(",", " "))
            lines.append("\nКупить: https://eticket.uzrailpass.uz")
            core.tg("sendMessage", chat_id=core.admin_id(), text="\n".join(lines), parse_mode="HTML",
                    disable_web_page_preview=True)
        core.kv_set("rail:last", snapshot)
        self._send(200, {"dates": dates, "found": found, "all": report, "errors": errors})
