"""Pseudonymous user codes. The admin side shows people as U-<number> (U-1, U-2 … in the order they first
came to the bot) instead of their name, @username or Telegram ID. The numbers live in Supabase (linkster_unum);
a new person gets the next number the first time a code is needed."""
import os
import requests

_MAP = None      # str(uid) -> n, loaded once per instance


def _rpc(fn, **params):
    url, key, lk = os.environ.get("SUPABASE_URL"), os.environ.get("SUPABASE_KEY"), os.environ.get("LOG_KEY")
    if not (url and key and lk):
        return None
    r = requests.post(f"{url}/rest/v1/rpc/{fn}", timeout=8, json={"p_key": lk, **params},
                      headers={"apikey": key, "Content-Type": "application/json"})
    r.raise_for_status()
    return r.json()


def _load():
    global _MAP
    if _MAP is None:
        try:
            _MAP = {str(k): int(v) for k, v in (_rpc("linkster_unum_all") or {}).items()}
        except Exception:
            _MAP = {}
    return _MAP


def number(uid):
    m = _load(); k = str(int(uid))
    if k not in m:
        try:
            n = _rpc("linkster_unum_get", p_uid=int(uid))
            if n:
                m[k] = int(n)
        except Exception:
            return None
    return m.get(k)


def code(uid) -> str:
    if uid in (None, ""):
        return "—"
    n = number(uid)
    return f"U-{n}" if n else "U-?"


def uid_of(code_: str):
    """U-17 -> Telegram id (owner commands)."""
    c = (code_ or "").strip().upper().removeprefix("U-")
    if not c.isdigit():
        return None
    for k, v in _load().items():
        if v == int(c):
            return int(k)
    global _MAP
    _MAP = None                      # maybe a newcomer: reload once
    for k, v in _load().items():
        if v == int(c):
            return int(k)
    return None


NAME_KEYS = ("first_name", "last_name", "username")


def anon(v):
    """Replace user ids with codes and drop name fields, at any depth."""
    if isinstance(v, list):
        return [anon(x) for x in v]
    if isinstance(v, dict):
        out = {}
        for k, x in v.items():
            if k in NAME_KEYS:
                continue
            if k in ("user_id", "chat_id") and isinstance(x, (int, str)) and str(x).lstrip("-").isdigit():
                out["uid"] = code(x)
                continue
            out[k] = anon(x)
        return out
    if isinstance(v, str) and "chat " in v:   # business/job details carry the other person's chat id
        import re
        return re.sub(r"chat (-?\d{5,})", lambda m: "chat " + (code(m[1]) if not m[1].startswith("-") else "group"), v)
    return v
