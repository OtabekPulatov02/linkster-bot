"""Admin endpoints: key only in the X-Admin-Key header (never in URLs, which end up in logs), and a lockout:
8 wrong keys from one IP within 30 minutes -> that IP gets 429 for the rest of the window, and the owner is told."""
import os
import requests


def _rpc(**p):
    try:
        r = requests.post(f"{os.environ['SUPABASE_URL']}/rest/v1/rpc/linkster_auth_gate", timeout=6,
                          headers={"apikey": os.environ["SUPABASE_KEY"], "Content-Type": "application/json"},
                          json={"p_key": os.environ.get("LOG_KEY", ""), **p})
        return r.json() if r.status_code == 200 else {}
    except Exception:
        return {}


def ip_of(headers):
    return (headers.get("x-real-ip") or (headers.get("x-forwarded-for") or "").split(",")[0]).strip() or "?"


def key_of(headers):
    return headers.get("X-Admin-Key") or ""


def locked(headers):
    return bool(_rpc(p_ip=ip_of(headers)).get("locked"))


def result(headers, ok):
    """Record the outcome of one admin-key check; on the 8th failure alert the owner once."""
    r = _rpc(p_ip=ip_of(headers), p_ok=bool(ok))
    if not ok and r.get("n") == 8:
        try:
            requests.post(f"https://api.telegram.org/bot{os.environ['BOT_TOKEN']}/sendMessage", timeout=6, json={
                "chat_id": int(os.environ.get("ADMIN_TG_ID") or 0),
                "text": f"🛡 Подбор ключа админки: 8 неверных попыток с IP {ip_of(headers)} за 30 мин. IP заблокирован на 30 мин."})
        except Exception:
            pass
