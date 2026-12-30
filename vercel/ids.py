"""Pseudonymous user codes. The admin side shows people as U-XXXXXX instead of their name, @username or
Telegram ID. The code is a keyed hash of the Telegram ID: stable, but it can't be turned back into the ID
without the server's key (ID_SALT env, else derived from the bot token)."""
import hashlib, hmac, os

_ALPH = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"   # no 0/O/1/I


def _salt():
    s = os.environ.get("ID_SALT") or ("lk-id:" + os.environ.get("BOT_TOKEN", ""))
    return s.encode()


def code(uid) -> str:
    if uid in (None, ""):
        return "—"
    d = hmac.new(_salt(), str(int(uid)).encode(), hashlib.sha256).digest()
    n = int.from_bytes(d[:5], "big")
    out = ""
    for _ in range(6):
        out += _ALPH[n % 32]; n //= 32
    return "U-" + out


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
