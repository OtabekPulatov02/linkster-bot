"""Linkster serverless core: Telegram helpers + yt-dlp download with fallbacks. No state is kept."""
import math
import sys
import base64, hashlib, html, http.client, json, os, re, shutil, stat, subprocess, tempfile, time
from pathlib import Path
from urllib.parse import urlparse

import requests

TOKEN = os.environ["BOT_TOKEN"]
SECRET = hashlib.sha256(("linkster:" + TOKEN).encode()).hexdigest()[:40]  # webhook + worker auth
API = f"https://api.telegram.org/bot{TOKEN}"
MAX_BYTES = 49 * 1024 * 1024
MAX_DURATION = 30 * 60   # longer videos are refused before any download: saves the paid proxy traffic
DEADLINE = 270  # seconds, Vercel limit is 300
HERE = Path(__file__).parent
TMP = Path(tempfile.gettempdir())

URL_RE = re.compile(r"https?://[^\s<>\"']+", re.I)
# links typed or pasted without the scheme: instagram.com/reel/…, www.youtube.com/…, youtu.be/…
BARE_RE = re.compile(r"(?<![\w./@-])((?:www\.|m\.|music\.|mobile\.|vm\.|vt\.|web\.|ru\.|clips\.|on\.|old\.)?(?:youtube\.com|youtu\.be|youtube-nocookie\.com|"
                     r"instagram\.com|instagr\.am|x\.com|twitter\.com|fxtwitter\.com|vxtwitter\.com|fixupx\.com|tiktok\.com|"
                     r"facebook\.com|fb\.watch|vk\.com|vkvideo\.ru|pinterest\.com|pin\.it|soundcloud\.com|twitch\.tv|"
                     r"rutube\.ru|ok\.ru|dailymotion\.com|dai\.ly|reddit\.com|redd\.it|vimeo\.com|threads\.net|threads\.com|"
                     r"bsky\.app|imgur\.com|bilibili\.com|b23\.tv|kick\.com|streamable\.com|9gag\.com|coub\.com|rumble\.com|"
                     r"mixcloud\.com|snapchat\.com|[\w-]+\.tumblr\.com|tumblr\.com|[\w-]+\.bandcamp\.com)/[^\s<>\"']+)", re.I)
ALLOWED = {"youtube.com": "yt", "m.youtube.com": "yt", "music.youtube.com": "yt", "youtu.be": "yt",
           "youtube-nocookie.com": "yt", "instagram.com": "ig", "instagr.am": "ig",
           "x.com": "x", "twitter.com": "x", "mobile.twitter.com": "x", "mobile.x.com": "x",
           "fxtwitter.com": "x", "vxtwitter.com": "x", "fixupx.com": "x", "fixvx.com": "x",
           "tiktok.com": "tt", "vm.tiktok.com": "tt", "vt.tiktok.com": "tt", "m.tiktok.com": "tt",
           "facebook.com": "fb", "m.facebook.com": "fb", "web.facebook.com": "fb", "fb.watch": "fb", "fb.com": "fb",
           "vk.com": "vk", "m.vk.com": "vk", "vk.ru": "vk", "vkvideo.ru": "vk", "m.vkvideo.ru": "vk",
           "pinterest.com": "pin", "pin.it": "pin",
           "soundcloud.com": "sc", "m.soundcloud.com": "sc", "on.soundcloud.com": "sc",
           "clips.twitch.tv": "tw", "twitch.tv": "tw", "m.twitch.tv": "tw",
           "rutube.ru": "rt", "ok.ru": "ok", "m.ok.ru": "ok", "dailymotion.com": "dm", "dai.ly": "dm",
           "reddit.com": "rd", "old.reddit.com": "rd", "redd.it": "rd", "v.redd.it": "rd",
           "vimeo.com": "vm", "player.vimeo.com": "vm",
           "threads.net": "th", "threads.com": "th", "tumblr.com": "tb", "bsky.app": "bs", "imgur.com": "im", "i.imgur.com": "im",
           "bilibili.com": "bb", "b23.tv": "bb", "bilibili.tv": "bb", "kick.com": "kk", "streamable.com": "st", "9gag.com": "9g",
           "coub.com": "cb", "rumble.com": "rb", "bandcamp.com": "bc", "mixcloud.com": "mc", "snapchat.com": "sn", "t.snapchat.com": "sn"}
SVC = {"ig": "Instagram", "yt": "YouTube", "x": "X", "tt": "TikTok", "fb": "Facebook", "vk": "VK", "pin": "Pinterest",
       "sc": "SoundCloud", "tw": "Twitch", "rt": "Rutube", "ok": "OK", "dm": "Dailymotion", "rd": "Reddit", "vm": "Vimeo",
       "th": "Threads", "tb": "Tumblr", "bs": "Bluesky", "im": "Imgur", "bb": "Bilibili", "kk": "Kick", "st": "Streamable",
       "9g": "9GAG", "cb": "Coub", "rb": "Rumble", "bc": "Bandcamp", "mc": "Mixcloud", "sn": "Snapchat"}
AUDIO_ONLY = {"sc", "bc", "mc"}          # these send MP3 whatever was asked
TRACKING = re.compile(r"^(utm_\w+|s|si|igsh|igshid|_r|_t|is_from_webapp|sender_device|sender_web_id|share_\w+|mibextid|rdid|fbclid|ref|refsrc|feature|lang)$")
X_STATUS = re.compile(r"/([A-Za-z0-9_]{1,30})/status(?:es)?/(\d{5,25})")

from texts import T  # noqa: E402  (user-facing texts live in texts.py)

RU_FAMILY = ("ru", "uk", "be", "kk", "ky", "tg", "tk", "az", "hy", "ka")


def lang_of(user: dict) -> str:
    """Telegram app language: Uzbek -> uz; Russian and the post-Soviet languages (read Russian) or unknown -> ru;
    anything else -> en."""
    code = (user.get("language_code") or "").lower()
    if code.startswith("uz"):
        return "uz"
    if not code or code.split("-")[0] in RU_FAMILY:
        return "ru"
    return "en"


_LANG = {"t": 0.0, "map": {}}


def user_lang(user: dict) -> str:
    """The language a user picked with /lang, else their Telegram app language. The picks are one kv map,
    re-read at most once a minute per instance (no extra database call per message)."""
    now = time.time()
    if now - _LANG["t"] > 60:
        _LANG["t"] = now
        try:
            _LANG["map"] = json.loads((kv_get("lang_pick") or {}).get("v") or "{}")
        except ValueError:
            _LANG["map"] = {}
    return _LANG["map"].get(str(user.get("id"))) or lang_of(user)


def set_user_lang(uid, code):
    try:
        m = json.loads((kv_get("lang_pick") or {}).get("v") or "{}")
    except ValueError:
        m = {}
    m[str(uid)] = code
    kv_set("lang_pick", json.dumps(m))
    _LANG["map"], _LANG["t"] = m, time.time()


def clean_url(text):
    m = URL_RE.search(text or "")
    if m:
        url = m.group(0)
    else:
        b = BARE_RE.search(text or "")
        if not b:
            return None, "no_url"
        url = "https://" + b.group(1)
    url = url.rstrip(".,);]»")
    host = (urlparse(url).hostname or "").lower()
    host = host[4:] if host.startswith("www.") else host
    kind = ALLOWED.get(host)
    if not kind:   # country / sub-domains: ru.pinterest.com, pinterest.co.uk, de.vk.com…
        parts = host.split(".")
        for i in range(1, len(parts) - 1):
            kind = ALLOWED.get(".".join(parts[i:]))
            if kind: break
        if not kind and "pinterest." in host:
            kind = "pin"
    if kind == "ig" and urlparse(url).path.startswith(("/share/", "/s/share")):
        url = resolve_share(url)
    if kind == "x":
        # x.com/<user>/status/<id>[/video/1][?s=19…] -> one canonical form (mirrors like fxtwitter too)
        m = X_STATUS.search(urlparse(url).path)
        if not m:
            return None, "bad_host"
        url = f"https://x.com/{m.group(1)}/status/{m.group(2)}"
    elif kind and kind not in ("ig", "yt"):
        # drop share/tracking parameters so the same video maps to one cache entry
        from urllib.parse import parse_qsl, urlencode, urlunparse
        pu = urlparse(url)
        q = [(k, v) for k, v in parse_qsl(pu.query, keep_blank_values=True) if not TRACKING.match(k)]
        url = urlunparse(pu._replace(query=urlencode(q), fragment=""))
    return (url, kind) if kind else (None, "bad_host")


def resolve_share(url):
    """Instagram's mobile 'Share' gives instagram.com/share/<code>: a redirect to the real /reel/ or /p/ link.
    Follow it (no login needed); on any failure keep the original link."""
    cur = url
    try:
        for _ in range(4):
            r = requests.get(cur, allow_redirects=False, timeout=8,
                             headers={"User-Agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X)"})
            loc = r.headers.get("Location")
            if r.status_code not in (301, 302, 303, 307, 308) or not loc:
                break
            cur = requests.compat.urljoin(cur, loc)
            if "/share/" not in urlparse(cur).path:
                break
        if "login" in urlparse(cur).path:
            return url
        return cur
    except Exception as e:
        trace(f"[share] resolve failed {repr(e)[:150]}")
        return url


def classify_error(err: str) -> str:
    e = err.lower()
    if "no space left" in e or "errno 28" in e:
        return "busy"      # the server's disk is full of other people's big files right now: not the link's fault
    if "there is no video in this post" in e:
        return "no_video"
    if "no video could be found in this tweet" in e:
        return "x_no_video"
    if "ip address is blocked" in e:
        return "blocked"
    if any(s in e for s in ("age-restricted", "age restricted", "confirm your age", "inappropriate for some users",
                            "isn't available to everyone", "can't be seen by certain audiences")):
        return "age"
    if any(s in e for s in ("not available in your country", "geo restrict", "geo-restrict", "blocked it in your country",
                            "not made this video available in your country")):
        return "geo"
    if any(s in e for s in ("rate-limited", "rate limited", "try again later", "current session has been")):
        return "login"     # YouTube throttles our IP ("Video unavailable … try again later"): not a private video
    if any(s in e for s in ("private video", "this account is private", "has been removed", "video unavailable")):
        return "private"
    if "no video formats found" in e:
        return "login"
    if any(s in e for s in ("login required", "log in", "sign in", "cookies", "rate-limit", "rate limit",
                            "empty media response", "confirm you")):
        return "login"
    if any(s in e for s in ("private", "unavailable", "removed", "not available", "geo", "country",
                            "members-only", "does not exist", "no video", "age")):
        return "private"
    if any(s in e for s in ("403", "429", "too many requests", "bot")):
        return "blocked"
    return "fail"


# ---------- Telegram ----------
_NO_RETRY = ("answerCallbackQuery", "answerInlineQuery", "sendChatAction")


def tg(method, **data):
    """Telegram Bot API call. Network drops (connection reset / timeout before a reply), 429 flood waits and
    5xx are retried up to 3 times; Telegram errors like 400/403 are returned at once."""
    tries = 1 if method in _NO_RETRY else 3
    last = {"ok": False, "description": "no attempt"}
    for i in range(tries):
        try:
            r = requests.post(f"{API}/{method}", json=data, timeout=20)
            try:
                j = r.json()
            except ValueError:
                j = {"ok": False, "error_code": r.status_code, "description": r.text[:200]}
        except requests.exceptions.ConnectionError as e:
            last = {"ok": False, "network": True, "description": str(e)}
            time.sleep(1.5 * (i + 1))
            continue
        except Exception as e:
            return {"ok": False, "network": True, "description": str(e)}
        code = j.get("error_code") or 0
        if j.get("ok") or i == tries - 1 or not (code == 429 or code >= 500):
            return j
        last = j
        wait = ((j.get("parameters") or {}).get("retry_after") or 2) if code == 429 else 2 * (i + 1)
        time.sleep(min(wait, 15))
    return last


SENT = []    # media messages of the current job: {"t": type, "id": file_id, "mid": message_id}


def _collect(j):
    """Remember file_id / message_id of media Telegram accepted (one message or an album)."""
    res = j.get("result") if isinstance(j, dict) and j.get("ok") else None
    for m in (res if isinstance(res, list) else [res] if res else []):
        for t in ("video", "audio", "document", "animation"):
            if isinstance(m.get(t), dict):
                SENT.append({"t": t, "id": m[t]["file_id"], "mid": m.get("message_id")})
                break
        else:
            if m.get("photo"):
                SENT.append({"t": "photo", "id": m["photo"][-1]["file_id"], "mid": m.get("message_id")})


REPLY = {}   # {"message_id": ...}: media of the current job is sent as a reply to the link


BIZ = {}     # {"business_connection_id": ...}: send on the user's behalf (Telegram Business)


def _reply():
    return {"message_id": REPLY["message_id"], "allow_sending_without_reply": True} if REPLY else None


def tg_upload(method, field, path: Path, timeout=200, **data):
    """Upload a file. A 5xx or a timeout does NOT mean failure: Telegram often finishes
    processing a big file after its gateway gave up, so such results are marked uncertain."""
    t = time.time()
    if _reply() and "reply_parameters" not in data:
        data["reply_parameters"] = json.dumps(_reply())
    data.update(BIZ)
    try:
        with open(path, "rb") as f:
            r = requests.post(f"{API}/{method}", data=data, files={field: (path.name, f)}, timeout=timeout)
        print(f"[upload] {method} {path.stat().st_size} B in {time.time() - t:.1f}s -> {r.status_code}", file=sys.stderr, flush=True)
        try:
            j = r.json()
        except ValueError:
            j = {"ok": False, "error_code": r.status_code, "description": r.text[:200]}
    except requests.RequestException as e:
        return {"ok": False, "uncertain": True, "description": repr(e)[:200]}
    if not j.get("ok") and (j.get("error_code") or 0) >= 500:
        j["uncertain"] = True
    _collect(j)
    return j


SPLIT_MAX = 200 * 1024 * 1024     # bigger videos are cut into parts of up to 48 MB (the bot API caps a file at 50 MB)
PART_MAX = 48 * 1024 * 1024


def send_video_parts(chat_id, src: Path, caption, deadline):
    """Telegram won't take a bot file over 50 MB, so a long video goes out as 2-4 parts, cut without
    re-encoding (seconds, full quality). One part exists on disk at a time: cut, upload, delete."""
    dur = media_duration(src)
    size = src.stat().st_size
    n = max(2, math.ceil(size / (PART_MAX * 0.9)))
    if not dur or n > 5:
        raise JobError("too_big", detail=f"split: {size >> 20} MB / {dur:.0f}s")
    seg, last = dur / n, {"ok": False}
    for i in range(n):
        part = src.with_name(f"{src.stem}_p{i + 1}.mp4")
        cmd = [ffmpeg(), "-y", "-ss", f"{i * seg:.2f}", "-i", str(src), "-t", f"{seg:.2f}", "-c", "copy",
               "-avoid_negative_ts", "make_zero", "-movflags", "+faststart", str(part)]
        subprocess.run(cmd, capture_output=True, timeout=60)
        if not part.exists() or part.stat().st_size > MAX_BYTES:
            part.unlink(missing_ok=True)
            raise JobError("too_big", detail=f"split: part {i + 1} over the limit")
        cap = f"{caption}\n\n▶️ {i + 1}/{n}".strip() if i == 0 else f"▶️ {i + 1}/{n}"
        left = deadline - time.time()
        if left < 20:
            raise JobError("tg_timeout", detail=f"split: no time left at part {i + 1}/{n}")
        last = tg_upload("sendVideo", "video", part, timeout=min(left, 110), chat_id=chat_id, caption=cap,
                         supports_streaming="true")
        part.unlink(missing_ok=True)
        if not last.get("ok") and not last.get("uncertain"):
            raise JobError("fail", detail=f"split: part {i + 1} not accepted: {str(last)[:150]}")
    return last


def send_media(chat_id, files, caption, timeout):
    """files: [(Path, 'photo'|'video'|'bigvideo')]. One file -> sendPhoto/sendVideo; more -> albums of 10.
    'bigvideo' (over 50 MB) goes out in parts. Returns the last Telegram result; 'uncertain' counts as delivered."""
    last = {"ok": True}
    if any(t == "bigvideo" for _, t in files) or sum(p.stat().st_size for p, _ in files) > MAX_BYTES:
        # one by one: a big video in parts, and no upload request ever carries more than one file's limit
        end = time.time() + timeout
        for i, (p, t) in enumerate(files):
            cap = caption if i == 0 else ""
            last = (send_video_parts(chat_id, p, cap, end) if t == "bigvideo"
                    else send_media(chat_id, [(p, t)], cap, max(20, end - time.time())))
        return last
    if len(files) == 1:
        p, t = files[0]
        if t == "photo":
            last = tg_upload("sendPhoto", "photo", p, timeout=timeout, chat_id=chat_id, caption=caption)
            if not last.get("ok") and not last.get("uncertain"):
                last = tg_upload("sendDocument", "document", p, timeout=timeout, chat_id=chat_id, caption=caption)
        else:
            t = time.time()
            last = tg_upload("sendVideo", "video", p, timeout=min(timeout, 110), chat_id=chat_id, caption=caption, supports_streaming="true")
            if not last.get("ok") and timeout - (time.time() - t) > 40:
                last = tg_upload("sendDocument", "document", p, timeout=timeout - (time.time() - t), chat_id=chat_id, caption=caption)
        return last
    for start in range(0, len(files), 10):
        chunk = files[start:start + 10]
        if len(chunk) == 1:   # Telegram albums need 2+ items
            last = send_media(chat_id, chunk, caption if start == 0 else "", timeout)
            continue
        media, handles = [], {}
        try:
            for i, (p, t) in enumerate(chunk):
                m = {"type": t, "media": f"attach://f{i}"}
                if t == "video":
                    m["supports_streaming"] = True
                if i == 0 and start == 0 and caption:
                    m["caption"] = caption
                media.append(m)
                handles[f"f{i}"] = (p.name, open(p, "rb"))
            try:
                form = {"chat_id": chat_id, "media": json.dumps(media)}
                if _reply():
                    form["reply_parameters"] = json.dumps(_reply())
                form.update(BIZ)
                r = requests.post(f"{API}/sendMediaGroup", data=form,
                                  files=handles, timeout=timeout)
                last = r.json() if r.text.lstrip().startswith("{") else {"ok": False, "error_code": r.status_code}
                _collect(last)
            except requests.RequestException as e:
                last = {"ok": False, "uncertain": True, "description": repr(e)[:200]}
            if not last.get("ok") and (last.get("error_code") or 0) >= 500:
                last["uncertain"] = True
        finally:
            for _, (_, f) in handles.items():
                f.close()
        if not last.get("ok") and not last.get("uncertain"):
            return last
    return last


def deliver(method, field, path: Path, budget, **data):
    """Upload with one fallback: a refused or timed-out sendAudio/sendVideo is sent again as a plain
    document (Telegram does no media processing on documents). Never runs past `budget` seconds."""
    t = time.time()
    r = tg_upload(method, field, path, timeout=max(20, min(budget, 110)), **data)
    left = budget - (time.time() - t)
    if not r.get("ok") and method != "sendDocument" and left > 40:
        print(f"[upload] {method} failed ({r.get('description', '')}), retry as document", file=sys.stderr, flush=True)
        r = tg_upload("sendDocument", "document", path, timeout=left,
                      chat_id=data.get("chat_id"), caption=data.get("caption", ""))
    r["_size"], r["_secs"] = path.stat().st_size, round(time.time() - t, 1)
    return r


def send_by_url(chat_id, items, caption, host_ok=None):
    """Let Telegram fetch the media itself (photos <= 5 MB, videos <= 20 MB by URL). Albums of up to 10.
    Returns True only when every message was accepted."""
    t = time.time()
    import ig
    if not all((host_ok or ig.media_host_ok)(it.get("url", "")) for it in items):
        print("[by-url] refused: media outside the site's CDN", file=sys.stderr, flush=True)
        return False
    try:
        for start in range(0, len(items), 10):
            chunk, cap = items[start:start + 10], caption if start == 0 else ""
            if len(chunk) == 1:
                it = chunk[0]
                m = "sendVideo" if it["type"] == "video" else "sendPhoto"
                d = {"chat_id": chat_id, it["type"]: it["url"], "caption": cap}
                if it["type"] == "video":
                    d["supports_streaming"] = True
                if _reply():
                    d["reply_parameters"] = _reply()
                d.update(BIZ)
                r = requests.post(f"{API}/{m}", json=d, timeout=60).json()
            else:
                media = [{"type": it["type"], "media": it["url"], **({"caption": cap} if i == 0 and cap else {})}
                         for i, it in enumerate(chunk)]
                body = {"chat_id": chat_id, "media": media, **({"reply_parameters": _reply()} if _reply() else {}), **BIZ}
                r = requests.post(f"{API}/sendMediaGroup", json=body, timeout=90).json()
            _collect(r)
            if not r.get("ok"):
                print(f"[by-url] refused: {str(r)[:200]}", file=sys.stderr, flush=True)
                return False if start == 0 else "partial"
        print(f"[by-url] {len(items)} item(s) in {time.time() - t:.1f}s", file=sys.stderr, flush=True)
        return True
    except Exception as e:
        print(f"[by-url] error {repr(e)[:200]}", file=sys.stderr, flush=True)
        return False


def to_mp3(src: Path, out: Path, kbps):
    r = subprocess.run([ffmpeg(), "-y", "-i", str(src), "-vn", "-codec:a", "libmp3lame",
                        "-b:a", f"{kbps}k", str(out)], capture_output=True, timeout=200)
    if r.returncode != 0 or not out.exists():
        err = r.stderr[-300:].decode(errors='ignore')
        if "does not contain any stream" in err or "matches no streams" in err:
            raise JobError("no_audio", detail="ffmpeg: no audio track")
        if "No space left" in err:
            raise JobError("busy", detail=f"ffmpeg: {err}")
        raise JobError("fail", detail=f"ffmpeg: {err}")
    try:
        src.unlink()          # free the disk for jobs running alongside
    except OSError:
        pass
    return out


def media_duration(src: Path):
    """Seconds, read from ffmpeg's banner (no ffprobe in the bundle)."""
    r = subprocess.run([ffmpeg(), "-i", str(src)], capture_output=True, timeout=30)
    m = re.search(rb"Duration: (\d+):(\d+):(\d+\.\d+)", r.stderr)
    return int(m[1]) * 3600 + int(m[2]) * 60 + float(m[3]) if m else 0.0


def shrink_video(src: Path, out: Path, limit=MAX_BYTES, budget=150):
    """Re-encode a video that is over Telegram's bot limit so it fits: bitrate from the size budget,
    at most 720p, fast preset. Returns out, or raises JobError('too_big')."""
    dur = media_duration(src)
    if not dur:
        raise JobError("too_big", detail="shrink: unknown duration")
    total_kbps = int(limit * 0.92 * 8 / 1000 / dur)
    v_kbps = total_kbps - 96
    if v_kbps < 250:          # would be unwatchable
        raise JobError("too_big", detail=f"shrink: {dur:.0f}s needs {v_kbps} kbps")
    # our 2 vCPUs encode roughly 1.5-3x real time at 720p: a long video can't finish inside the function's
    # time limit, so lower the resolution and use the fastest preset as length grows, and give up early
    # (with a clear "too big") instead of burning the whole budget
    if dur > budget * 2.2:
        raise JobError("too_big", detail=f"shrink: {dur:.0f}s is too long to re-encode in {budget:.0f}s")
    height, preset = (720, "veryfast") if dur <= 90 else (540, "superfast") if dur <= 240 else (480, "ultrafast")
    cmd = [ffmpeg(), "-y", "-i", str(src), "-vf", f"scale=-2:'min({height},ih)'", "-c:v", "libx264",
           "-preset", preset, "-threads", "0", "-b:v", f"{v_kbps}k", "-maxrate", f"{int(v_kbps * 1.3)}k",
           "-bufsize", f"{v_kbps * 2}k", "-c:a", "aac", "-b:a", "96k", "-movflags", "+faststart", str(out)]
    try:
        r = subprocess.run(cmd, capture_output=True, timeout=budget)
    except subprocess.TimeoutExpired:
        out.unlink(missing_ok=True)
        raise JobError("too_big", detail=f"shrink: {dur:.0f}s did not finish in {budget:.0f}s")
    if r.returncode != 0 or not out.exists() or out.stat().st_size > limit:
        raise JobError("too_big", detail=f"shrink failed: {r.stderr[-200:].decode(errors='ignore')}")
    return out


class _UidCache:
    """Instagram username -> account id, kept in Supabase: ids never change, lookups are what gets throttled."""
    def get(self, name):
        try:
            return json.loads((kv_get("ig_uids") or {}).get("v") or "{}").get(name.lower())
        except Exception:
            return None

    def set(self, name, uid):
        try:
            d = json.loads((kv_get("ig_uids") or {}).get("v") or "{}")
            d[name.lower()] = str(uid)
            if len(d) > 3000:
                d = dict(list(d.items())[-3000:])
            kv_set("ig_uids", json.dumps(d))
        except Exception:
            pass


IG_UIDS = _UidCache()


def fetch_story_retry(url, tries=3):
    """Stories need the session; Instagram throttles some residential IPs (429), so try a few fresh ones."""
    import ig
    errs, last = [], "blocked"
    for n in range(tries if proxy() else 1):
        if n:
            new_proxy_session()
        try:
            return ig.fetch_story(url, cookies_file(), proxy(), uid_cache=IG_UIDS)
        except ig.IGError as e:
            errs.append(e.detail)
            if e.key not in ("blocked", "ig_hiccup"):
                raise
            last = e.key
    raise ig.IGError(last, " || ".join(errs)[:900])


def job_rpc(op, jid=None, **p):
    try:
        return _rpc("linkster_job", p_op=op, p_id=jid, p=p)
    except Exception as e:
        trace(f"[jobs] {op} failed {repr(e)[:150]}")
        return None


def kick_worker(payload: dict):
    """Fire-and-forget POST to /api/worker (must outlive this request). Download jobs are recorded first, so the
    watchdog can restart one whose worker died (or tell the user) instead of it vanishing without a word."""
    if payload.get("mode") in (None, "business") and not payload.get("job_id"):
        import secrets
        payload = {**payload, "job_id": secrets.token_hex(6)}
        job_rpc("put", payload["job_id"], **payload)
    host = os.environ.get("VERCEL_PROJECT_PRODUCTION_URL") or os.environ["VERCEL_URL"]
    body = json.dumps({**payload, "secret": SECRET})
    c = http.client.HTTPSConnection(host, timeout=8)
    c.request("POST", "/api/worker", body, {"Content-Type": "application/json"})
    try:
        c.sock.settimeout(1.5)
        c.getresponse()
    except Exception:
        pass
    finally:
        try:
            c.close()
        except Exception:
            pass


def who(user):
    """Profile fields to store next to the numeric ID: none. Names and @usernames are not collected
    (data minimisation); people appear in the admin as a pseudonymous code, see ucode()."""
    return {}


ADULT_DOMAINS = {"pornhub", "xvideos", "xnxx", "xhamster", "redtube", "youporn", "tube8", "spankbang", "eporner", "youjizz",
                 "beeg", "tnaflix", "drtuber", "hclips", "txxx", "hqporner", "porntrex", "motherless", "thumbzilla",
                 "chaturbate", "stripchat", "bongacams", "livejasmin", "camsoda", "onlyfans", "fansly", "brazzers",
                 "rule34", "e-hentai", "nhentai", "hentaihaven", "hanime", "xxxbunker", "porn", "sex.com", "fapello",
                 "erome", "xbideos", "sxyprn", "porno", "sexvid", "sunporno", "anysex", "ashemaletube", "iporntv"}
_ADULT_WORD = re.compile(r"(porn|xxx|hentai|xvideo|xnxx|xhamster|sexcam|nude|nsfw|camgirl|escort)", re.I)


def adult_host(text):
    """Domain of an 18+ site found in the text, or None. Only the domain is ever kept, never the full link."""
    for h in re.findall(r"(?:https?://)?((?:[a-z0-9-]+\.)+[a-z]{2,})(?:[/:?#]|\b)", (text or "").lower()):
        parts = h.split(".")
        base = ".".join(parts[-2:])
        names = {p for p in parts} | {base}
        if names & ADULT_DOMAINS or any(d in h for d in ("sex.com",)) or _ADULT_WORD.search(h):
            return base
    return None


def ucode(uid):
    import ids
    return ids.code(uid)


_CRED_RE = re.compile(r"(?:[a-z0-9+.-]+://)?[^\s'\"()]*:[^\s'\"()]*@(?:gw\.)?[a-z0-9.-]*(?:dataimpulse|proxy)[a-z0-9.-]*(?::\d+)?",
                      re.I)


_LINK_RE = re.compile(r"(?i)\b(?:https?://|www\.)\S+|\b(?:t(?:elegram)?\.me|tg://)\S*|"
                      r"\b[a-z0-9-]+(?:\.[a-z0-9-]+)*\.(?:com|net|org|ru|uz|io|me|ly|gg|link|site|xyz|top|app|info|"
                      r"click|shop|online|store|club|live|pro|tk|ml|ga|cf|gq|co|cc|biz|kz|tj|kg|ua|by)\b(?:/\S*)?")
_MENTION_RE = re.compile(r"(?<![\w@])@[A-Za-z0-9_]{4,32}")


def safe_text(t, keep_mentions=False):
    """Text from someone else's post (Instagram caption, YouTube title) must not turn the bot into a messenger
    for links: every URL, domain and t.me link is cut out, and @usernames too, so nothing in a message
    from @linkster_bot can send a reader to a phishing page or a scam account."""
    if not t:
        return ""
    t = _LINK_RE.sub("", str(t))
    if not keep_mentions:
        t = _MENTION_RE.sub("", t)
    return re.sub(r"[ \t]{2,}", " ", re.sub(r"\n{3,}", "\n\n", t)).strip()


def redact(v):
    """Never let proxy credentials or the bot token reach logs, the database or Telegram."""
    if not isinstance(v, str) or not v:
        return v
    v = _CRED_RE.sub("<proxy>", v)
    if TOKEN and TOKEN in v:
        v = v.replace(TOKEN, "<token>")
    v = re.sub(r"bot\d{6,12}:[A-Za-z0-9_-]{30,}", "bot<token>", v)
    raw = os.environ.get("PROXY_URL") or ""
    if "@" in raw:
        cred = raw.split("://", 1)[-1].rsplit("@", 1)[0]
        for part in {cred, *cred.split(":", 1)}:
            if len(part) >= 6:
                v = v.replace(part, "<proxy>")
    return v


def log(kind, user_id=None, **kw):
    """Fire metrics event to Supabase. Never raises, never blocks long."""
    kw = {k: redact(v) for k, v in kw.items()}
    url, key = os.environ.get("SUPABASE_URL"), os.environ.get("SUPABASE_KEY")
    if not (url and key and os.environ.get("LOG_KEY")):
        return
    try:
        requests.post(f"{url}/rest/v1/rpc/linkster_log", timeout=3,
                      headers={"apikey": key, "Content-Type": "application/json"},
                      json={"p_key": os.environ["LOG_KEY"], "p": {"kind": kind, "user_id": user_id, **kw}})
    except Exception as e:
        print("log failed", repr(e))


def verify_init_data(init_data: str, max_age=86400):
    """Validate Telegram WebApp initData. Returns user dict or None."""
    import hmac
    from urllib.parse import parse_qsl
    try:
        pairs = dict(parse_qsl(init_data, keep_blank_values=True))
        got = pairs.pop("hash", "")
        check = "\n".join(f"{k}={v}" for k, v in sorted(pairs.items()))
        secret = hmac.new(b"WebAppData", TOKEN.encode(), hashlib.sha256).digest()
        calc = hmac.new(secret, check.encode(), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(calc, got):
            return None
        if time.time() - int(pairs.get("auth_date", "0")) > max_age:
            return None
        return json.loads(pairs["user"])
    except Exception:
        return None


# ---------- tools ----------
_TOOLS = {}


def _exe(src: Path, name: str) -> str:
    """Run the binary where it already is. A copy in /tmp cost 164 MB of the 512 MB disk (ffmpeg), and with the
    runtime deps (~230 MB, also in /tmp) that left too little room for one video. Copy only if it can't be run."""
    if os.access(src, os.X_OK):
        return str(src)
    try:
        src.chmod(src.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
        if os.access(src, os.X_OK):
            return str(src)
    except OSError:
        pass
    dst = TMP / name
    if not dst.exists():
        shutil.copy(src, dst)
        dst.chmod(dst.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    return str(dst)


def tools():
    if not _TOOLS:
        import imageio_ffmpeg
        _TOOLS["ff"] = _exe(Path(imageio_ffmpeg.get_ffmpeg_exe()), "ffmpeg")
        _TOOLS["qjs"] = _exe(HERE / "bin" / "qjs", "qjs")
        if _TOOLS["ff"] != str(TMP / "ffmpeg"):
            (TMP / "ffmpeg").unlink(missing_ok=True)      # an old copy from before this change
    return _TOOLS["ff"], _TOOLS["qjs"]


def ffmpeg():
    return tools()[0]


# ---------- small key-value store in Supabase (cookies, alert throttling) ----------
def _rpc(fn, **params):
    url, key = os.environ.get("SUPABASE_URL"), os.environ.get("SUPABASE_KEY")
    if not (url and key and os.environ.get("LOG_KEY")):
        return None
    r = requests.post(f"{url}/rest/v1/rpc/{fn}", timeout=8, json={"p_key": os.environ["LOG_KEY"], **params},
                      headers={"apikey": key, "Content-Type": "application/json"})
    r.raise_for_status()
    return r.json() if r.text.strip() else None


def kv_get(k):
    try:
        return _rpc("linkster_kv_get", p_k=k)
    except Exception as e:
        trace(f"[kv] get {k} failed {repr(e)[:150]}")
        return None


def kv_set(k, v):
    try:
        _rpc("linkster_kv_set", p_k=k, p_v=v)
        return True
    except Exception as e:
        trace(f"[kv] set {k} failed {repr(e)[:150]}")
        return False


COOKIE_DOMAINS = ("youtube.com", "google.com", "instagram.com")   # google.com: needed to refresh the YouTube login


def filter_cookies(text):
    """Netscape cookie text -> only youtube.com / instagram.com lines, deduplicated. Returns (body, stats)."""
    seen, out = set(), []
    for l in (text or "").splitlines():
        f = l.split("\t")
        if len(f) != 7 or (l.startswith("#") and not l.startswith("#HttpOnly_")):
            continue
        dom = f[0].replace("#HttpOnly_", "").lstrip(".")
        if not any(dom == d or dom.endswith("." + d) for d in COOKIE_DOMAINS):
            continue
        k = (f[0], f[2], f[5])
        if k not in seen:
            seen.add(k)
            out.append(l)
    names = {(l.split("\t")[0].replace("#HttpOnly_", "").lstrip("."), l.split("\t")[5]) for l in out}
    stats = {"n": len(out),
             "yt": any(d.endswith("youtube.com") and n in ("SID", "__Secure-3PSID", "LOGIN_INFO") for d, n in names),
             "ig": any(d.endswith("instagram.com") and n == "sessionid" for d, n in names),
             "g": any(d == "google.com" and n == "__Secure-1PSID" for d, n in names)}
    return "# Netscape HTTP Cookie File\n" + "\n".join(out) + "\n", stats


_COOKIES = {"t": 0, "body": None}


def cookies_file():
    """Cookies the owner sent to the bot (stored in Supabase, cached for a minute), falling back to the
    COOKIES_B64 / IG_COOKIES_B64 env vars. One Netscape file for yt-dlp and ig.py."""
    if time.time() - _COOKIES["t"] > 60:
        row = kv_get("cookies") or {}
        _COOKIES.update(t=time.time(), body=row.get("v"))
    parts = []
    stored = _COOKIES["body"] or ""
    has_yt = "youtube.com" in stored
    has_ig = "instagram.com" in stored
    parts += [l for l in stored.splitlines() if l.strip() and not l.startswith("# Netscape")]
    for k, skip in (("COOKIES_B64", has_yt), ("IG_COOKIES_B64", has_ig)):
        if os.environ.get(k) and not skip:
            body = base64.b64decode(os.environ[k]).decode(errors="ignore")
            parts += [l for l in body.splitlines() if l.strip() and not l.startswith("# Netscape")]
    if not parts:
        return None
    p = TMP / "cookies.txt"
    p.write_text("# Netscape HTTP Cookie File\n" + "\n".join(parts) + "\n")
    return str(p)


BOT_USERNAME = "linkster_bot"


B36 = "0123456789abcdefghijklmnopqrstuvwxyz"


def share_code(uid):
    """Short, clean invite code: 'f' + the user id in base 36 (282951834 -> f4o9rp6)."""
    n, out = int(uid), ""
    while n:
        n, r = divmod(n, 36)
        out = B36[r] + out
    return "f" + (out or "0")


def ref_from(arg):
    """Inviter's user id from a /start argument: new 'f<base36>' codes and old 'ref_<id>' links."""
    if arg.startswith("ref_") and arg[4:].isdigit():
        return int(arg[4:])
    if 6 <= len(arg) <= 12 and arg[0] == "f" and all(c in B36 for c in arg[1:]):
        return int(arg[1:], 36)
    return None


def invite_link(uid):
    return f"https://t.me/{BOT_USERNAME}?start={share_code(uid)}"


def share_photo_id():
    """The share card as a photo already on Telegram's servers (file_id), so every client gets the whole picture.
    Uploaded once from our URL by sending it to the owner silently, then the message is removed."""
    fid = (kv_get("share_photo") or {}).get("v")
    if fid:
        return fid
    base = f"https://{os.environ.get('VERCEL_PROJECT_PRODUCTION_URL') or 'linkster-bot.vercel.app'}"
    r = tg("sendPhoto", chat_id=admin_id(), photo=f"{base}/media/share-card.jpg?v=2", disable_notification=True)
    res = r.get("result") or {}
    sizes = res.get("photo") or []
    if not sizes:
        raise RuntimeError(f"share card upload failed: {str(r)[:200]}")
    fid = max(sizes, key=lambda p: p.get("width", 0))["file_id"]
    kv_set("share_photo", fid)
    tg("deleteMessage", chat_id=admin_id(), message_id=res["message_id"])
    return fid


def share_kb(lang, uid):
    """'Share' opens the chat picker and sends a designed card (inline result 'share'), not a bare link."""
    tx = T.get(lang, T["ru"])
    return {"inline_keyboard": [[{"text": tx["share_btn"], "switch_inline_query": "share"},
                                 {"text": tx["sup_btn"], "callback_data": "sup"}]]}


SUP_AMOUNTS = (10, 25, 50, 100, 250)


def support_kb():
    return {"inline_keyboard": [[{"text": f"⭐ {a}", "callback_data": f"sup:{a}"} for a in SUP_AMOUNTS[:3]],
                                [{"text": f"⭐ {a}", "callback_data": f"sup:{a}"} for a in SUP_AMOUNTS[3:]]]}


def support_ask(chat_id, lang):
    tg("sendMessage", chat_id=chat_id, text=T.get(lang, T["ru"])["sup_ask"], parse_mode="HTML", reply_markup=support_kb())


def support_invoice(chat_id, lang, amount):
    """Telegram Stars invoice (currency XTR, no payment provider). Stars land on the bot's balance."""
    tx = T.get(lang, T["ru"])
    return tg("sendInvoice", chat_id=chat_id, title=tx["sup_title"], description=tx["sup_desc"],
              payload=f"sup:{amount}", currency="XTR", prices=[{"label": tx["sup_title"], "amount": amount}])


def support_due(uid):
    """The 'support us' line goes under a download at most once every 3 days, from the 2nd download on."""
    try:
        if int((kv_get(f"okc:{uid}") or {}).get("v") or 0) < 1:
            return False
        last = float((kv_get(f"sup_last:{uid}") or {}).get("v") or 0)
        if time.time() - last < 3 * 86400:
            return False
        kv_set(f"sup_last:{uid}", str(time.time()))
        return True
    except Exception:
        return False


def chan_promo_due(uid):
    """Our own channel is mentioned under the 4th successful download, then under every 15th (never required)."""
    try:
        n = int((kv_get(f"okc:{uid}") or {}).get("v") or 0) + 1
    except Exception:
        return False
    return n == 4 or (n > 4 and n % 15 == 0)


def admin_id():
    try:
        return int(os.environ.get("ADMIN_TG_ID") or 0) or None
    except ValueError:
        return None


def alert_admin(key, text, every=6 * 3600):
    """Message the owner, at most once per `every` seconds for the same key."""
    aid = admin_id()
    if not aid:
        return
    last = kv_get(f"alert:{key}") or {}
    try:
        if last.get("v") and time.time() - float(last["v"]) < every:
            return
    except ValueError:
        pass
    kv_set(f"alert:{key}", str(time.time()))
    tg("sendMessage", chat_id=aid, text=text, parse_mode="HTML", disable_web_page_preview=True)


COOKIES_DEAD = ("🔐 <b>YouTube снова требует вход — cookies устарели.</b>{age}\n\n"
                "Лучше всего через <b>Firefox</b> (cookies из Chrome живут меньше):\n"
                "1. Firefox → новое приватное окно, войти в запасной Google-аккаунт.\n"
                "2. Открыть youtube.com/robots.txt.\n"
                "3. Расширение «cookies.txt» / «Get cookies.txt LOCALLY» → <b>Export All Cookies</b> "
                "(нужны и youtube.com, и google.com — по ним бот сам продлевает вход).\n"
                "4. Закрыть приватное окно и больше не заходить в этот аккаунт в браузере.\n"
                "5. Прислать файл сюда, в этот чат.\n\n"
                "Я подхвачу его сам и проверю.")


def cookies_dead_text():
    born = (kv_get("yt_born") or {}).get("v")
    try:
        age = f"\nПрожили {(time.time() - float(born)) / 86400:.1f} дн." if born else ""
    except (TypeError, ValueError):
        age = ""
    return COOKIES_DEAD.format(age=age)


TEST_VIDEO = "https://www.youtube.com/watch?v=jNQXAC9IVRw"


def youtube_check():
    """One quick YouTube probe with the current cookies. Returns (ok, detail)."""
    tools()
    d = Path(tempfile.mkdtemp(dir=TMP))
    try:
        info = probe(TEST_VIDEO, d, None)
        return True, f"OK: {info.get('title')} ({len(info.get('formats') or [])} formats)"
    except Exception as e:
        return False, f"{classify_error(str(e))}: {str(e)[:200]}"
    finally:
        shutil.rmtree(d, ignore_errors=True)


def instagram_check():
    """Is there a working Instagram session? Returns (state, detail): state is 'ok', 'none' or 'dead'."""
    import ig
    if not ig._logged_in(ig._session(cookies_file())):
        return "none", "no sessionid"
    # check the way real downloads use the session: through the residential proxy (a datacenter IP gets 429s
    # whatever the session), on up to two fresh IPs
    state, detail = "busy", ""
    for _ in range(2 if proxy() else 1):
        new_proxy_session()
        sess = ig._session(cookies_file(), proxy())
        try:
            u = (ig._api(sess, "users/web_profile_info/", {"username": "instagram"}).get("data") or {}).get("user")
            return ("ok", "profile api ok") if u else ("dead", "empty profile answer")
        except ig.IGError as e:
            if e.key == "blocked":   # 429 / non-JSON on this IP: try another
                state, detail = "busy", f"{e.detail}"[:200]
                continue
            return "dead", f"{e.key}: {e.detail}"[:200]
        except Exception as e:      # timeout / reset on this proxy IP: a network hiccup, not a dead session
            state, detail = "busy", f"network: {repr(e)[:150]}"
            continue
    return state, detail


def run_health(notify_ok=False):
    """Daily (cron) and after a cookie upload: tell the owner when YouTube or Instagram need new cookies."""
    try:
        rot = rotate_cookies(min_age=3 * 3600)
    except Exception as e:
        rot = repr(e)[:100]
    try:
        ok, detail = youtube_check()
    except Exception as e:       # one check's network hiccup must not abort the other
        ok, detail = False, f"network: {repr(e)[:150]}"
    if ok:
        kv_set("yt_last_ok", str(time.time()))
    try:
        igs, igd = instagram_check()
    except Exception as e:
        igs, igd = "busy", f"network: {repr(e)[:150]}"
    if notify_ok and admin_id():
        lines = ["✅ YouTube: работает." if ok else f"⚠️ YouTube: не пускает ({detail[:150]})",
                 ("🛡 Резидентный прокси: подключён." if os.environ.get("PROXY_URL") else
                  "🛡 Резидентный прокси: не подключён (PROXY_URL пуст)."),
                 "🔄 Автопродление входа: " + ("включено (есть google.com cookies)." if "google.com" in
                                              ((kv_get("cookies") or {}).get("v") or "") else
                                              "нет google.com cookies — выгрузи через Export All Cookies."),
                 {"ok": "✅ Instagram: вход есть, истории доступны.",
                  "none": "ℹ️ Instagram: cookies нет — истории не скачиваются.",
                  "busy": "🟡 Instagram: вход есть, но Instagram сейчас ограничивает запросы с сервера (429). Истории "
                          "попробуют скачаться напрямую по ссылке на конкретную историю.",
                  "dead": f"⚠️ Instagram: сессия не принимается ({igd[:150]})"}[igs]]
        tg("sendMessage", chat_id=admin_id(), text="\n".join(lines))
        return
    if not ok and detail.startswith("login"):
        alert_admin("yt_login", cookies_dead_text())
    if igs == "dead":
        alert_admin("ig_session", IG_COOKIES_NEEDED, every=24 * 3600)


# ---------- keeping the YouTube login alive ----------
# yt-dlp never refreshes the short-lived __Secure-*PSIDTS cookies, so a copied session dies within days.
# Browsers refresh them by POSTing to accounts.google.com/RotateCookies; we do the same (as the Gemini-API
# project does) and copy the fresh values onto the youtube.com entries. Experimental: kv 'yt_rotate' logs results.
ROTATING = ("__Secure-1PSIDTS", "__Secure-3PSIDTS", "SIDCC", "__Secure-1PSIDCC", "__Secure-3PSIDCC")
AUTH = ("SID", "__Secure-1PSID", "__Secure-3PSID", "LOGIN_INFO")


def _lines(body):
    return [l for l in (body or "").splitlines() if l.strip() and l.count("\t") == 6
            and (not l.startswith("#") or l.startswith("#HttpOnly_"))]


def _dom(l):
    return l.split("\t")[0].replace("#HttpOnly_", "").lstrip(".")


def _jar(body, domain):
    """{name: value} for one cookie domain (and its subdomains)."""
    out = {}
    for l in _lines(body):
        d = _dom(l)
        if d == domain or d.endswith("." + domain):
            f = l.split("\t")
            out[f[5]] = f[6]
    return out


def _apply(body, fresh):
    """Replace values of rotating cookies everywhere (google.com and youtube.com copies), keep the rest."""
    out, n = [], 0
    for l in (body or "").splitlines():
        f = l.split("\t")
        if len(f) == 7 and f[5] in fresh and fresh[f[5]] != f[6] and _dom(l).split(".")[-2] in ("google", "youtube"):
            f[6] = fresh[f[5]]
            f[4] = str(int(time.time()) + 400 * 86400) if f[4] not in ("0", "") else f[4]
            l, n = "\t".join(f), n + 1
        out.append(l)
    return "\n".join(out) + "\n", n


def _http():
    try:
        from curl_cffi import requests as cr    # browser TLS fingerprint, as the Gemini-API project does
        return cr.Session(impersonate="chrome"), "curl_cffi"
    except Exception:
        return requests.Session(), "requests"


def rotate_cookies(force=False, min_age=6 * 3600):
    """Refresh the Google session (__Secure-1PSIDTS). Returns a short status string; never raises."""
    try:
        last = kv_get("yt_rotate") or {}
        try:
            prev = json.loads(last.get("v") or "{}")
        except ValueError:
            prev = {}
        if not force and time.time() - prev.get("ts", 0) < min_age:
            return "skip: rotated recently"
        body = (kv_get("cookies") or {}).get("v") or ""
        g = _jar(body, "google.com")
        if not (g.get("__Secure-1PSID") and g.get("__Secure-1PSIDTS")):
            return "skip: no google.com session in stored cookies"
        s, lib = _http()
        fresh, codes = {}, []
        for url, jar, origin in (("https://accounts.google.com/RotateCookies", g, "https://accounts.google.com"),
                                 ("https://accounts.youtube.com/RotateCookies", _jar(body, "youtube.com"),
                                  "https://www.youtube.com")):
            if not jar:
                continue
            try:
                r = s.post(url, data='[000,"-0000000000000000000"]', timeout=15,
                           headers={"Content-Type": "application/json", "Origin": origin},
                           cookies={k: v for k, v in jar.items()})
                codes.append(f"{url.split('/')[2]}:{r.status_code}")
                for c in r.cookies.jar if hasattr(r.cookies, "jar") else r.cookies:
                    if c.name in ROTATING and c.value:
                        fresh[c.name] = c.value
                if url.startswith("https://accounts.google") and r.status_code == 401:
                    break
            except Exception as e:
                codes.append(f"{url.split('/')[2]}:{repr(e)[:80]}")
        n = 0
        if fresh:
            cur = (kv_get("cookies") or {}).get("v") or body
            new, n = _apply(cur, fresh)
            if n:
                kv_set("cookies", new)
                _COOKIES["t"] = 0
        st = {"ts": time.time(), "lib": lib, "codes": codes, "fresh": sorted(fresh), "updated": n}
        kv_set("yt_rotate", json.dumps(st))
        trace(f"[rotate] {st}")
        return f"{' '.join(codes)} fresh={','.join(sorted(fresh)) or '-'} updated={n}"
    except Exception as e:
        trace(f"[rotate] error {repr(e)[:200]}")
        return f"error: {repr(e)[:150]}"


def persist_cookies():
    """yt-dlp writes cookies it got back (Set-Cookie) into its cookie file when it closes. Save the YouTube /
    Google part back to Supabase, but only while the login cookies are still there and something changed."""
    try:
        p = TMP / "cookies.txt"
        if not p.exists():
            return
        got = p.read_text(errors="ignore")
        yt = _jar(got, "youtube.com")
        if not all(yt.get(k) for k in ("SID", "__Secure-1PSID")):
            return
        stored = (kv_get("cookies") or {}).get("v") or ""
        fresh = {k: v for k, v in {**_jar(got, "google.com"), **yt}.items() if k in ROTATING}
        new, n = _apply(stored, fresh)
        if n:
            kv_set("cookies", new)
            _COOKIES["t"] = 0
            trace(f"[cookies] saved {n} refreshed value(s) from yt-dlp")
    except Exception as e:
        trace(f"[cookies] persist failed {repr(e)[:200]}")


# web_embedded second: through the residential proxy it opens Shorts that every other client walls with "confirm you're not a bot"
CLIENT_LADDER = [None, ["web_embedded"], ["tv"], ["web_safari"], ["mweb"], ["android_vr"], ["ios"]]


_PROXY = {"sid": None, "off": False}


def tmp_janitor(max_age=900):
    """A worker killed at its time limit never reaches its cleanup, and a warm instance keeps /tmp (512 MB):
    leftovers from such jobs once filled the disk ("No space left on device"). Old job folders go first."""
    now = time.time()
    for d in TMP.iterdir():
        try:
            if d.is_dir() and d.name.startswith("tmp"):
                newest = max([d.stat().st_mtime] + [f.stat().st_mtime for f in d.rglob("*")])
                if now - newest > max_age:
                    shutil.rmtree(d, ignore_errors=True)
        except OSError:
            pass


def new_job_state():
    """Per job: fresh sticky IP, stored login on, no remembered client; old /tmp leftovers removed."""
    tmp_janitor()
    _YT.update({"nocookies": False}); _YT.pop("client", None); _YT.pop("mode", None)
    _PROXY["off"] = False
    SENT.clear()
    new_proxy_session()


def new_proxy_session():
    """One sticky residential IP per job: the same IP fetches the page and downloads the media
    (YouTube media links are bound to the IP that asked for them; Instagram dislikes sessions hopping IPs)."""
    import secrets
    _PROXY["sid"] = secrets.token_hex(4)


def proxy():
    """PROXY_URL (a paid residential proxy) with a per-job sticky session, or None.
    {session} in the URL is replaced; for DataImpulse (gw.dataimpulse.com) ';sessid.<id>' is added to the login."""
    u = (os.environ.get("PROXY_URL") or "").strip()
    if not u or _PROXY.get("off"):
        return None
    if not _PROXY["sid"]:
        new_proxy_session()
    sid = _PROXY["sid"]
    if "{session}" in u:
        u = u.replace("{session}", sid)
    elif "dataimpulse.com" in u and "sessid." not in u and "@" in u:
        scheme, rest = u.split("://", 1) if "://" in u else ("http", u)
        cred, host = rest.rsplit("@", 1)
        login, _, pw = cred.partition(":")
        login += (";" if "__" in login else "__") + f"sessid.{sid}"
        u = f"{scheme}://{login}:{pw}@{host}"
    # special characters in the login or password (@ : / # ?) must be percent-encoded in a proxy URL
    if "@" in u:
        from urllib.parse import quote, unquote
        scheme, rest = u.split("://", 1) if "://" in u else ("http", u)
        cred, host = rest.rsplit("@", 1)
        login, _, pw = cred.partition(":")
        u = f"{scheme}://{quote(unquote(login), safe=';.-_~')}:{quote(unquote(pw), safe='')}@{host}"
    return u


PROXY_DOWN = ("⚠️ <b>Платный прокси не работает</b> — скорее всего закончился трафик или сменился пароль.\n"
              "Бот пока качает напрямую (с ошибками). Пополни баланс в кабинете прокси или обнови "
              "PROXY_URL в Vercel.\n\n<code>{d}</code>")


def proxy_watch(detail):
    """Tell the owner when the paid proxy refuses us (balance used up, wrong password)."""
    d = str(detail or "")
    if os.environ.get("PROXY_URL") and any(x in d for x in ("407", "Proxy Authentication", "ProxyError",
                                                             "Tunnel connection failed", "402 Payment")):
        alert_admin("proxy", PROXY_DOWN.format(d=html_escape(redact(d)[:200])))


def html_escape(t):
    return t.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def ydl_opts(outdir: Path, client=None, extra=None):
    ff, qjs = tools()
    disk_check_once()
    o = {"outtmpl": str(outdir / "%(id)s.%(ext)s"), "noplaylist": True, "quiet": True, "no_warnings": True, "noprogress": True,
         "restrictfilenames": True, "retries": 3, "fragment_retries": 3, "socket_timeout": 25,
         "concurrent_fragment_downloads": 6, "ffmpeg_location": ff,
         "js_runtimes": {"quickjs": {"path": qjs}}, "max_filesize": 150 * 1024 * 1024}
    if client:
        o["extractor_args"] = {"youtube": {"player_client": client}}
    if proxy():
        o["proxy"] = proxy()
    ck = None if _YT["nocookies"] else cookies_file()
    if ck:
        o["cookiefile"] = ck
    o.update(extra or {})
    return o


class JobError(Exception):
    def __init__(self, key, detail=None, **kw):
        self.key, self.kw, self.detail = key, kw, detail


def trace(*a):
    """Diagnostics to stderr, flushed, so they reach the Vercel runtime logs."""
    print(*(redact(str(x)) for x in a), file=sys.stderr, flush=True)


_YT = {"nocookies": False}


_DIRECT = {"bad_until": 0.0, "read": 0.0}


def yt_direct_ok():
    """Is YouTube currently letting our server IP through without the paid proxy? Shared across instances via kv,
    read at most every 5 minutes."""
    now = time.time()
    if now - _DIRECT["read"] > 300:
        _DIRECT["read"] = now
        try:
            _DIRECT["bad_until"] = float((kv_get("yt_direct_bad") or {}).get("v") or 0)
        except (TypeError, ValueError):
            _DIRECT["bad_until"] = 0.0
    return now > _DIRECT["bad_until"]


def yt_direct_failed():
    _DIRECT["bad_until"] = time.time() + 1800     # retry direct in 30 min
    kv_set("yt_direct_bad", str(_DIRECT["bad_until"]))


def with_ladder(fn, kind, t0, notify):
    """Run fn(client) across client variants; first success wins.
    YouTube through the residential proxy: its IPs differ in reputation, so a bot wall ("Sign in to confirm")
    on one IP is retried on fresh IPs, once without the stored login (a stale login can trigger the wall)."""
    if kind != "yt" or not os.environ.get("PROXY_URL"):
        return _ladder(fn, kind, t0, notify, CLIENT_LADDER if kind == "yt" else [None])
    pre = []
    # 1) straight from our server: free. The paid proxy only when YouTube shows its bot wall here.
    if _YT.get("mode") != "proxy" and yt_direct_ok():
        _PROXY["off"] = True
        won = _YT.get("client", "unset")
        first = CLIENT_LADDER[:2] if won == "unset" else [won] + [c for c in CLIENT_LADDER[:2] if c != won]
        try:
            res, _YT["client"] = _ladder(fn, kind, t0, notify, first, keep=True)
            _YT["mode"] = "direct"
            return res
        except JobError as e:
            if e.key not in ("login", "blocked", "fail", "timeout", "private") or time.time() - t0 > DEADLINE - 90:
                raise
            pre.append(f"direct: {e.detail or e.key}")
            if e.key in ("login", "blocked"):
                yt_direct_failed()
            trace("[ladder] direct refused, switching to the proxy")
        _PROXY["off"] = False
        _YT["mode"] = "proxy"
        _YT.pop("client", None)
        new_proxy_session()
    # a later step of the same job (download after probe) starts with what already worked: same IP, same login
    # setting and that client first
    won = _YT.get("client", "unset")
    first = CLIENT_LADDER[:4] if won == "unset" else [won] + [c for c in CLIENT_LADDER[:4] if c != won]
    rounds = [(_YT["nocookies"], first), (True, [None, ["web_embedded"], ["tv"]]), (False, [None, ["web_embedded"]])]
    errs = list(pre)
    for n, (nock, ladder) in enumerate(rounds):
        if n:
            new_proxy_session()
            trace(f"[ladder] bot wall: new proxy IP, cookies={'off' if nock else 'on'}")
        _YT["nocookies"] = nock
        try:
            res, _YT["client"] = _ladder(fn, kind, t0, notify if n == 0 else (lambda *_: None), ladder, keep=True)
            return res
        except JobError as e:
            errs.append(e.detail or e.key)
            if e.key != "login" or time.time() - t0 > DEADLINE - 60:
                raise JobError(e.key, detail=" || ".join(x for x in errs if x))
    raise JobError("login", detail=" || ".join(x for x in errs if x))


def _ladder(fn, kind, t0, notify, ladder, keep=False):
    last, errs = None, []
    for i, c in enumerate(ladder):
        if time.time() - t0 > DEADLINE - 40:
            raise JobError("timeout", detail=" | ".join(errs) or None)
        try:
            return (fn(c), c) if keep else fn(c)
        except JobError:
            raise
        except Exception as e:
            last = classify_error(str(e))
            errs.append(f"{c or 'default'}: {str(e)[:220]}")
            trace(f'[ladder] client={c} err={str(e)[:300]}')
            if "live" in str(e).lower() and "is live" in str(e).lower():
                raise JobError("live", detail=errs[-1])
            if last == "busy":   # disk full: other clients would fail the same way
                raise JobError("busy", detail=" | ".join(errs))
            if last in ("no_video", "age", "geo"):   # no other client will change this
                raise JobError(last, detail=" | ".join(errs))
            if last == "private" and i >= 1:  # confirmed by 2 clients
                raise JobError("private", detail=" | ".join(errs))
            if i == 0:
                notify("retry")
    raise JobError(last or "fail", detail=" | ".join(errs))


def probe(url, outdir, client):
    import yt_dlp
    with yt_dlp.YoutubeDL({**ydl_opts(outdir, client), "skip_download": True}) as y:
        info = y.extract_info(url, download=False)
    if info.get("_type") == "playlist" and info.get("entries"):
        info = next(e for e in info["entries"] if e)
    return info


HEIGHTS = (1080, 720, 480, 360, 240, 144)


def est_size(info, h):
    """Estimated bytes of the best video <= h plus sound, or None when YouTube gives no sizes."""
    dur = info.get("duration") or 0
    fm = info.get("formats") or []
    ab = max([f.get("abr") or f.get("tbr") or 0 for f in fm if f.get("vcodec") == "none"] or [128])
    vs = [f for f in fm if f.get("vcodec") not in (None, "none") and (f.get("height") or 0) <= h]
    if not vs:
        return None
    v = max(vs, key=lambda f: (f.get("height") or 0, f.get("tbr") or 0))
    size = v.get("filesize") or v.get("filesize_approx")
    if not size and v.get("tbr") and dur:
        size = (v["tbr"] + ab) * 1000 / 8 * dur
    elif size and v.get("acodec") in (None, "none"):
        size += ab * 1000 / 8 * dur
    return size


def pick_height(info, cap=MAX_BYTES):
    fm = info.get("formats") or []
    for h in HEIGHTS:
        if not [f for f in fm if f.get("vcodec") not in (None, "none") and (f.get("height") or 0) <= h]:
            continue
        size = est_size(info, h)
        if size is None or size <= cap * 0.95:
            return h
    return 720 if not fm or not any(f.get('height') for f in fm) else 144


def disk_need(info, h):
    """Room a video download takes: video and sound arrive as two files and are merged into a third."""
    size = est_size(info, h)
    return int(min(2 * MAX_BYTES, max(25 * 2**20, 2.2 * size))) if size else 2 * MAX_BYTES


def fit_height(info, h):
    """Never refuse for lack of disk while a lower quality fits: drop the height until the download fits."""
    room = disk_room()
    options = [y for y in HEIGHTS if y <= h] or [h]
    for x in options:
        if disk_need(info, x) <= room:
            return x
    return options[-1]   # nothing fits right now: the smallest has the best chance once room frees up


def download_video(url, outdir, client, height):
    import yt_dlp
    fmt = (f"bv*[height<={height}][ext=mp4]+ba[ext=m4a]/bv*[height<={height}]+ba/"
           f"b[height<={height}][ext=mp4]/b[height<={height}]/b")
    o = ydl_opts(outdir, client, {"format": fmt, "merge_output_format": "mp4"})
    with yt_dlp.YoutubeDL(o) as y:
        y.extract_info(url, download=True)
    files = [f for f in outdir.iterdir() if f.suffix in (".mp4", ".mkv", ".webm")]
    if not files:
        raise JobError("fail")
    return max(files, key=lambda f: f.stat().st_size)


import threading
_DISK_LOCK = threading.Lock()
_RESERVED = {}          # thread id -> bytes promised to a running download, not yet written


def disk_room():
    """Free /tmp minus room promised to other jobs of this instance, minus a 40 MB safety margin."""
    with _DISK_LOCK:
        others = sum(v for k, v in _RESERVED.items() if k != threading.get_ident())
    return shutil.disk_usage(TMP).free - others - 40 * 2**20


def disk_alert(why):
    """Tell the owner when a job had to give up for lack of disk: with the fixes this should never happen."""
    try:
        alert_admin("disk_busy", f"💽 Не хватило места на диске сервера ({why}). Свободно "
                    f"{shutil.disk_usage(TMP).free // 2**20} МБ. Что занято: {tmp_report()}", every=3 * 3600)
    except Exception:
        pass


_DISK_SEEN = {"done": False}


def disk_check_once():
    """First job of each server instance: record how much room it starts with; warn early if it's too little."""
    if _DISK_SEEN["done"]:
        return
    _DISK_SEEN["done"] = True
    free = shutil.disk_usage(TMP).free // 2**20
    log("disk", None, detail=f"free {free} MB | {tmp_report()}"[:600])
    if free < 220:
        alert_admin("disk_low", f"💽 Новый сервер стартовал всего с {free} МБ свободного места: {tmp_report()}",
                    every=6 * 3600)


def disk_release():
    with _DISK_LOCK:
        _RESERVED.pop(threading.get_ident(), None)


def tmp_report():
    """What is filling /tmp: the biggest entries, for the error log."""
    sizes = []
    for d in TMP.iterdir():
        try:
            n = d.stat().st_size if d.is_file() else sum(f.stat().st_size for f in d.rglob("*") if f.is_file())
            sizes.append((n, d.name, int(time.time() - d.stat().st_mtime)))
        except OSError:
            pass
    sizes.sort(reverse=True)
    return ", ".join(f"{name} {n // 2**20}MB/{age}s" for n, name, age in sizes[:6])


def disk_guard(need_bytes, wait=90):
    """/tmp is 512 MB and shared by jobs running side by side in one instance: wait for room, else give up
    with a 'busy' error (the user gets a Retry button) instead of failing half way with a full disk."""
    t = time.time()
    if disk_room() < need_bytes:
        tmp_janitor(max_age=180)     # short of room: drop job folders nobody has touched for 3 minutes
    while disk_room() < need_bytes:
        if time.time() - t > wait:
            disk_alert(f"need {need_bytes // 2**20} MB")
            raise JobError("busy", detail=f"disk: need {need_bytes // 2**20} MB, "
                                          f"free {shutil.disk_usage(TMP).free // 2**20} MB | {tmp_report()}")
        time.sleep(5)
        tmp_janitor(max_age=180)
    with _DISK_LOCK:
        _RESERVED[threading.get_ident()] = need_bytes


def download_audio(url, outdir, client, kbps):
    import yt_dlp
    # the smallest decent source: a 1-hour talk at ~128 kbps is ~60 MB, at 'best' it can be 3× that
    o = ydl_opts(outdir, client, {"format": "bestaudio[abr<=130]/bestaudio[ext=m4a]/bestaudio/best"})
    with yt_dlp.YoutubeDL(o) as y:
        y.extract_info(url, download=True)
    src = max(outdir.iterdir(), key=lambda f: f.stat().st_size)
    return to_mp3(src, outdir / "audio.mp3", kbps)


def media_key(url, fmt):
    """Cache key of a link: the same reel or video asked again is resent by file_id, with no download at all."""
    import ig
    kind = clean_url(url)[1]
    if kind == "yt":
        v = yt_id(url)
        return f"fid:yt:{v}:{fmt}" if v else None
    if kind == "x":
        m = X_STATUS.search(urlparse(url).path)
        return f"fid:x:{m.group(2)}:{fmt}" if m else None
    if kind and kind != "ig":
        return f"fid:{kind}:{hashlib.sha1(url.encode()).hexdigest()[:20]}:{fmt}"
    if ig.story_target(url):
        return None   # stories change and expire: always fetch
    sc = ig.shortcode(url)
    return f"fid:ig:{sc}:{fmt}" if sc else None


def cache_get(url, fmt):
    k = media_key(url, fmt)
    if not k:
        return None
    try:
        return json.loads((kv_get(k) or {}).get("v") or "null")
    except ValueError:
        return None


def cache_put(url, fmt, head, extra=None):
    """Store what was just sent, if it all went out as media we can resend."""
    k = media_key(url, fmt)
    items = [{"t": x["t"], "id": x["id"]} for x in SENT if x.get("id")]
    if k and items:
        kv_set(k, json.dumps({"items": items, "head": head or "", **(extra or {})}, ensure_ascii=False))


def send_cached(chat_id, hit, caption):
    """Resend by file_id (instant: Telegram already has the file). True when every message went out."""
    items = hit.get("items") or []
    if not items:
        return False
    rp = {"reply_parameters": _reply()} if _reply() else {}
    if len(items) == 1:
        it = items[0]
        m = {"video": "sendVideo", "audio": "sendAudio", "photo": "sendPhoto", "animation": "sendAnimation"}.get(
            it["t"], "sendDocument")
        d = {"chat_id": chat_id, it["t"]: it["id"], "caption": caption, **rp, **BIZ}
        if it["t"] == "video":
            d["supports_streaming"] = True
        r = tg(m, **d)
        _collect(r)
        return bool(r.get("ok"))
    for start in range(0, len(items), 10):
        chunk = items[start:start + 10]
        media = [{"type": it["t"] if it["t"] in ("photo", "video", "audio", "document") else "document",
                  "media": it["id"], **({"caption": caption} if i == 0 and start == 0 and caption else {})}
                 for i, it in enumerate(chunk)]
        r = tg("sendMediaGroup", chat_id=chat_id, media=media, **rp, **BIZ)
        _collect(r)
        if not r.get("ok"):
            return False
    return True


def link_put(url, lang="ru"):
    """Short id for a link, for buttons (Telegram callback data is limited to 64 bytes)."""
    import secrets
    lid = secrets.token_urlsafe(6)
    kv_set(f"lk:{lid}", json.dumps({"url": url, "lang": lang}))
    return lid


def link_get(lid):
    try:
        return json.loads((kv_get(f"lk:{lid}") or {}).get("v") or "null")
    except ValueError:
        return None


def all_urls(text, limit=5):
    """Every supported link in a message, in order, without repeats (up to `limit`)."""
    out, seen = [], set()
    for tok in re.split(r"\s+", text or ""):
        u, kind = clean_url(tok)
        if u and u not in seen:
            seen.add(u); out.append((u, kind))
        if len(out) >= limit:
            break
    if not out:
        u, kind = clean_url(text)
        if u:
            out.append((u, kind))
    return out


SONG_TRY = {}


def recognize_song(path, who=None):
    SONG_TRY["why"] = "?"
    r = _recognize(path)
    try:      # every attempt leaves a trace, so "it didn't offer anything" can always be explained
        res = f"hit: {r.get('artist', '')} — {r['title']}" if r else f"none: {SONG_TRY.get('why', '?')}"
        log("song_try", None, detail=f"{ucode(who) if who else '-'} {res}"[:300])
    except Exception:
        pass
    return r


def _song_windows(path):
    """Decode the sound once with ffmpeg (avoids 'aac too complex' in the fingerprint library) into up to 3
    12-second WAV windows: start, middle, near the end. Reels often open with talking; the song comes later."""
    import tempfile
    ff = ffmpeg()
    try:
        info = subprocess.run([ff, "-i", str(path)], capture_output=True, text=True, timeout=20).stderr
        m = re.search(r"Duration: (\d+):(\d+):(\d+(?:\.\d+)?)", info)
        dur = int(m[1]) * 3600 + int(m[2]) * 60 + float(m[3]) if m else 12
    except Exception:
        dur = 12
    starts = [0.0] if dur <= 16 else sorted({0.0, max(0.0, dur / 2 - 6), max(0.0, dur - 14)})
    d = Path(tempfile.mkdtemp(dir=str(TMP)))
    out = []
    for i, st in enumerate(starts[:3]):
        w = d / f"w{i}.wav"
        r = subprocess.run([ff, "-v", "error", "-y", "-ss", f"{st:.1f}", "-t", "12", "-i", str(path), "-vn", "-ac", "1", "-ar", "16000",
                            "-f", "wav", str(w)], capture_output=True, timeout=30)
        if r.returncode == 0 and w.exists() and w.stat().st_size > 20000:
            out.append(w)
    return out, d


def _recognize(path):
    """Shazam the sound of a file: {'title', 'artist'} or None. Works on MP3 and MP4.
    Tries up to 3 windows of 12 s. Only the fingerprint is sent, never the file."""
    try:
        import asyncio, uuid
        from shazamio_core import Recognizer, SearchParams
    except Exception as e:
        print("[song] no recognizer:", repr(e), flush=True)
        SONG_TRY["why"] = "no recognizer " + repr(e)[:120]
        return None
    try:
        wins, wdir = _song_windows(path)
    except Exception as e:
        wins, wdir = [], None
        SONG_TRY["why"] = "decode " + repr(e)[:120]
    if not wins:
        wins = [Path(path)]      # fall back to the original file
    hdr = {"X-Shazam-Platform": "IPHONE", "X-Shazam-AppVersion": "14.1.0", "Accept": "*/*", "Accept-Language": "en",
           "User-Agent": "Shazam/3685 CFNetwork/1197 Darwin/20.0.0"}
    try:
        for n, w in enumerate(wins):
            async def make():
                return await Recognizer(segment_duration_seconds=12).recognize_path(
                    value=str(w), options=SearchParams(segment_duration_seconds=12))
            try:
                sig = asyncio.run(make())
            except Exception as e:
                print("[song] signature failed:", repr(e)[:200], flush=True)
                SONG_TRY["why"] = "signature " + repr(e)[:150]
                continue
            body = {"timezone": sig.timezone, "signature": {"uri": sig.signature.uri, "samplems": sig.signature.samples},
                    "timestamp": sig.timestamp, "context": {}, "geolocation": {}}
            url = (f"https://amp.shazam.com/discovery/v5/en/US/iphone/-/tag/{str(uuid.uuid4()).upper()}/{str(uuid.uuid4()).upper()}"
                   "?sync=true&webv3=true&sampling=true&connected=&shazamapiversion=v3&sharehub=true&hubv5minorversion=v5.1&hidelb=true&video=v3")
            for px in ([None, proxy()] if proxy() else [None]):
                try:
                    r = requests.post(url, json=body, headers=hdr, timeout=10, proxies={"http": px, "https": px} if px else None)
                    if r.status_code == 200:
                        t = (r.json() or {}).get("track") or {}
                        if t.get("title"):
                            return {"title": t["title"].strip(), "artist": (t.get("subtitle") or "").strip()}
                        SONG_TRY["why"] = f"no match ({n + 1}/{len(wins)} windows)"
                        break          # this window simply has no known song: try the next one
                    SONG_TRY["why"] = f"http {r.status_code}"
                    if r.status_code == 429:
                        time.sleep(1.2)
                except Exception as e:
                    print("[song] request failed:", repr(e)[:150], flush=True)
                    SONG_TRY["why"] = "request " + repr(e)[:120]
        return None
    finally:
        if wdir:
            shutil.rmtree(wdir, ignore_errors=True)


def remember_music(url, fmt, mu):
    """Keep what we learned about a link's song in its file_id cache entry, so a repeat costs nothing."""
    k = media_key(url, fmt)
    if not k:
        return
    try:
        e = json.loads((kv_get(k) or {}).get("v") or "null")
        if e is not None:
            e["music"] = mu or False
            kv_set(k, json.dumps(e, ensure_ascii=False))
    except Exception:
        pass


def song_from_telegram(hit, fmt, who=None):
    """A cached link has no local file: fetch its audio/video back from Telegram (free, up to 20 MB) and
    listen to it. Returns music or None."""
    it = (hit.get("items") or [{}])[0]
    if it.get("t") not in ("audio", "video", "document"):
        return None
    f = (tg("getFile", file_id=it["id"]).get("result") or {})
    if not f.get("file_path") or (f.get("file_size") or 0) > 20 * 2**20:
        return None
    work = Path(tempfile.mkdtemp(dir=TMP))
    try:
        p = work / ("clip.mp3" if fmt == "mp3" else "clip.mp4")
        with requests.get(f"https://api.telegram.org/file/bot{TOKEN}/{f['file_path']}", stream=True, timeout=30) as r:
            r.raise_for_status()
            with open(p, "wb") as out:
                for ch in r.iter_content(1 << 16):
                    out.write(ch)
        return recognize_song(p, who)
    except Exception as e:
        print("[song] telegram fetch failed:", redact(repr(e))[:150], flush=True)
        return None
    finally:
        shutil.rmtree(work, ignore_errors=True)


def offer_song(chat_id, lang, music, how):
    """'Full song' button under a clip whose song we know (from the post's data or by its sound)."""
    if not music or not music.get("title"):
        return
    tx = T.get(lang, T["ru"])
    song = f"{music['artist']} — {music['title']}" if music.get("artist") else music["title"]
    lid = link_put("song:" + song, lang)
    tg("sendMessage", chat_id=chat_id, text=tx["song_offer"].format(song=song[:120]),
       reply_markup={"inline_keyboard": [[{"text": tx["song_btn"], "callback_data": f"fs:{lid}"}]]})
    log("song_offer", chat_id, lang=lang, detail=f"{how}: {song}"[:300])


SONG_BAD = ("live", "cover", "remix", "slowed", "sped up", "speed up", "karaoke", "instrumental", "8d", "reverb", "nightcore", "1 hour")


def pick_song(entries, query):
    """Best YouTube search hit for a song: 1-12 min long, title words match, the original version
    preferred over live/cover/remix/slowed uploads (unless the reel used that version)."""
    q = query.lower()
    words = [w for w in re.findall(r"\w+", q) if len(w) > 1]
    best, score = None, -99
    for i, e in enumerate(entries or []):
        if not e or not e.get("id"):
            continue
        d, t = e.get("duration") or 0, (e.get("title") or "").lower()
        if d and not 60 <= d <= 720:
            continue
        sc = sum(w in t for w in words) * 2 - i * 0.3
        sc += 2 if any(k in t for k in ("official audio", "audio", "lyric", "official video")) else 0
        sc -= sum(4 for k in SONG_BAD if k in t and k not in q)
        if sc > score:
            best, score = e, sc
    return best if best and score > 0 else None


def run_song(chat_id, msg_id, song, lang, reply_to=None):
    """'Full song' button: find the track on YouTube by artist and title, then the normal MP3 job."""
    import yt_dlp
    tx = T.get(lang, T["ru"])
    res, err = None, ""
    for use_proxy in ([False, True] if proxy() else [False]):
        o = {"quiet": True, "no_warnings": True, "skip_download": True, "extract_flat": "in_playlist"}
        if use_proxy:
            o["proxy"] = proxy()
        try:
            with yt_dlp.YoutubeDL(o) as y:
                res = y.extract_info(f"ytsearch8:{song}", download=False)
            if res and res.get("entries"):
                break
        except Exception as e:
            err = repr(e)[:200]
    hit = pick_song((res or {}).get("entries"), song)
    log("song", chat_id, lang=lang, detail=f"{song} -> {hit.get('title') if hit else 'none'} {err}"[:400])
    if not hit:
        tg("editMessageText", chat_id=chat_id, message_id=msg_id, text=tx["song_none"].format(song=song[:120]))
        return
    run_job(chat_id, msg_id, f"https://www.youtube.com/watch?v={hit['id']}", "mp3", lang, "bot", reply_to)


FB_VIDEO = re.compile(r"facebook\.com/(?:[^/?#]+/videos/|watch/?\?v=|reel/|video\.php\?v=|share/(?:v|r)/[A-Za-z0-9]{5,})|fb\.watch/[A-Za-z0-9_-]{4,}", re.I)


def fb_resolve(url):
    """Facebook share links (facebook.com/share/v/..., /share/r/..., fb.watch/...) are redirects. From a server
    Facebook often bounces them to '?_fb_noscript=1' with the id gone, so yt-dlp sees an empty link.
    Resolve them ourselves: the crawler user agent gets the real address (and og:url) without a login wall."""
    if not re.search(r"facebook\.com/share/|fb\.watch/", url, re.I):
        return url
    tries = [("facebookexternalhit/1.1 (+http://www.facebook.com/externalhit_uatext.php)", None),
             ("Mozilla/5.0 (iPhone; CPU iPhone OS 17_5 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.5 Mobile/15E148 Safari/604.1", proxy())]
    for ua, px in tries:
        try:
            r = requests.get(url, headers={"User-Agent": ua, "Accept-Language": "en-US,en;q=0.8"}, timeout=12, allow_redirects=True,
                             proxies={"http": px, "https": px} if px else None)
            for cand in [r.url] + [h.headers.get("location", "") for h in r.history] + \
                        re.findall(r'<meta[^>]+property="og:url"[^>]+content="([^"]+)"', r.text or "") + \
                        re.findall(r'"(https:\\?/\\?/www\.facebook\.com\\?/(?:reel|watch)[^"]+)"', r.text or ""):
                cand = html.unescape(cand.replace("\\/", "/"))
                if FB_VIDEO.search(cand) and "/share/" not in cand and "_fb_noscript" not in cand:
                    trace(f"[fb] share resolved -> {cand[:120]}")
                    return cand.split("&__")[0]
        except Exception as e:
            trace(f"[fb] resolve {repr(e)[:120]}")
    return url


def run_job(chat_id, msg_id, url, fmt, lang, source="bot", reply_to=None):
    t0 = time.time()
    REPLY.clear()
    BIZ.clear()
    new_job_state()
    if reply_to:
        REPLY["message_id"] = reply_to
    tx = T[lang]
    kind = clean_url(url)[1]
    if kind in AUDIO_ONLY:
        fmt = "mp3"
    if kind == "yt":
        rotate_cookies()   # at most every 6 h; keeps the YouTube login fresh between cron runs

    def status(key, kb=None, **kw):
        kw = {"svc": SVC.get(kind, "YouTube"), "m": MAX_DURATION // 60, "n": "?", **kw}
        d = {"reply_markup": kb} if kb else {}
        tg("editMessageText", chat_id=chat_id, message_id=msg_id, text=tx[key].format(**kw), **d)

    def fail_kb(err):
        """A failed download gets a button: try again, or take the sound when the video is too big."""
        if source != "bot":
            return None
        lid = link_put(url, lang)
        row = []
        if err in RETRYABLE or err in ("ig_restricted_retry",):
            row.append({"text": tx["again_btn"], "callback_data": f"rt:{lid}:{fmt}"})
        if fmt == "mp4" and err in ("too_big", "tg_timeout"):
            row.append({"text": tx["mp3_btn"], "callback_data": f"m3:{lid}"})
        return {"inline_keyboard": [row]} if row else None

    def ok_log(nbytes, detail=None):
        if kind == "yt":
            persist_cookies()
            detail = f"{detail or ''} [{_YT.get('mode') or 'proxy'}]".strip()
        log("job_ok", chat_id, lang=lang, platform=kind, fmt=fmt, source=source,
            ms=int((time.time() - t0) * 1000), bytes=nbytes, detail=detail)
        if source == "bot":
            retry_drop(chat_id, url)

    def fail_log(err, detail=None):
        proxy_watch(detail)
        trace(f"[job] fail err={err} url={url} detail={(detail or '')[:600]}")
        if err == "login" and kind == "yt":
            alert_admin("yt_login", cookies_dead_text())
        if err == "story_login":
            alert_admin("ig_session", IG_COOKIES_NEEDED, every=24 * 3600)
        log("job_refused" if err in REFUSED else "job_fail", chat_id, lang=lang, platform=kind, fmt=fmt, source=source,
            ms=int((time.time() - t0) * 1000), err=err, detail=detail)
        if source == "bot" and err in RETRYABLE:
            retry_enqueue(chat_id, url, fmt, lang, err)

    def done(cap=""):
        """The status message goes away. Buttons go right on the media: MP3 (for a video), Share, Support.
        Occasional lines (our channel every few downloads, support every 3 days, a sponsor) go into its caption.
        An album cannot carry buttons, so it gets one short note below instead."""
        tg("deleteMessage", chat_id=chat_id, message_id=msg_id)
        if source != "bot":
            return
        kb = share_kb(lang, chat_id)
        rows = list(kb["inline_keyboard"])
        extra = ""
        if chan_promo_due(chat_id):
            extra = tx["chan_line"]
            rows.append([{"text": tx["chan_btn"], "url": f"https://t.me/{CHANNEL.lstrip('@')}"}])
        elif support_due(chat_id):
            extra = tx["sup_line"]
        ad = ad_for(chat_id)
        if ad:
            extra = (extra + "\n\n" if extra else "") + f"📢 {ad['text']}"
            rows.append([{"text": ad["btn"], "url": ad["link"]}])
        kb = {"inline_keyboard": rows}
        r = {"ok": False}
        if len(SENT) == 1 and SENT[0].get("mid"):
            c = cap
            if extra:
                c = (cap[:1024 - len(extra) - 2] + "\n\n" + extra) if cap else extra
            r = tg("editMessageCaption", chat_id=chat_id, message_id=SENT[0]["mid"], caption=c[:1024], reply_markup=kb)
        if not r.get("ok"):
            body = tx["done"] + (f"\n\n{extra}" if extra else "")
            r = tg("sendMessage", chat_id=chat_id, text=body, reply_markup=kb, disable_web_page_preview=True)
        if r.get("ok") and ad:
            log("ad_view", chat_id, detail=ad["id"])
        growth_nudge(chat_id, lang)

    def finish(r, nbytes, note=None, cap="", head=""):
        if r.get("uncertain"):
            raise JobError("tg_timeout", detail=f"telegram upload unconfirmed: {r.get('description', '')}; "
                                                f"{r.get('_size', '?')} B, {r.get('_secs', '?')} s"[:300])
        if not r.get("ok"):
            if r.get("error_code") == 403:       # the user blocked the bot while we worked: nothing to tell them
                try:
                    b = _kv_set_of("promo_blocked"); b.add(int(chat_id)); kv_set("promo_blocked", json.dumps(sorted(b)))
                except Exception:
                    pass
                raise JobError("user_blocked", detail=f"telegram upload: {str(r)[:200]}")
            raise JobError("fail", detail=f"telegram upload: {str(r)[:300]}")
        if not str(note or "").startswith("fallback"):
            cache_put(url, fmt, head)
        done(cap)
        ok_log(nbytes, detail=note)

    def ladder(fn):
        """with_ladder plus one more pass after a pause when the service shows a login/bot wall."""
        try:
            return with_ladder(fn, kind, t0, lambda k: status("retry"))
        except JobError as e:
            if e.key in ("login", "blocked") and time.time() - t0 < 110:
                status("retry")
                time.sleep(6)
                return with_ladder(fn, kind, t0, lambda k: None)
            raise

    def ig_direct():
        """Instagram posts via ig.py: photos, carousels and videos. Returns True when handled."""
        import ig
        if ig.AUDIO_RE.search(url):
            raise JobError("ig_audio", detail="audio page link")
        if not ig.shortcode(url) and not ig.story_target(url):
            # a profile, tag or explore link: there is no single post to download
            raise JobError("ig_profile", detail="not a post, reel or story link")
        if ig.story_target(url):
            try:
                res = fetch_story_retry(url)
            except ig.IGError as e:   # yt-dlp needs the same login, so no point falling back to it
                raise JobError(e.key if e.key in ("story_login", "story_gone", "private", "blocked", "ig_hiccup") else "fail",
                               detail=f"story: {e.detail}")
        else:
            try:
                res = ig.fetch(url, cookies_file(), ydl_opts(work))
            except ig.IGError as e:
                if e.key == "ig_restricted":   # gated post: the generic yt-dlp pass would only fail the same way
                    raise JobError("ig_restricted", detail=e.detail)
                ig_errs.append(e.detail)
                return False
        items = res["items"]
        head = (f"📖 @{res['owner']}" if res.get("story") and re.fullmatch(r"[A-Za-z0-9._]{1,30}", res.get("owner") or "")
                else safe_text(res.get("caption"))[:300])
        cap = f"{head}\n\n{tx['credit']}".strip()
        vids = [i for i in items if i["type"] == "video"]
        if fmt == "mp3" and vids:
            status("download")
            src = work / "ig_src.mp4"
            ig.download(vids[0], src, 300 * 1024 * 1024, proxy())
            out = to_mp3(src, work / "audio.mp3", 192)
            status("upload")
            left = max(30, DEADLINE + 25 - (time.time() - t0))
            mu = res.get("music") or {}
            r = deliver("sendAudio", "audio", out, left, chat_id=chat_id, caption=cap,
                        title=(mu.get("title") or res.get("owner") or "Instagram")[:64], performer=(mu.get("artist") or "")[:64])
            finish(r, out.stat().st_size, "ig direct", cap, head)
            if source == "bot":   # reels carry a clip of a song: offer the whole track
                found = mu if mu.get("title") else recognize_song(out, chat_id)
                remember_music(url, fmt, found)
                offer_song(chat_id, lang, found, "ig tag" if mu.get("title") else "ig sound")
            return True
        if fmt == "mp3":
            tg("sendMessage", chat_id=chat_id, text=tx["photo_only_mp3"])
        status("upload")
        sent = send_by_url(chat_id, items, cap)
        if sent is True:
            cache_put(url, fmt, head)
            done(cap)
            ok_log(None, detail=f"ig by url: {len(items)} item(s)")
            if source == "bot" and vids:
                offer_song_video(res.get("music"), vids, None)
            return True
        if sent == "partial":   # some albums went out; do not resend them
            raise JobError("fail", detail="ig by url: only part of the album was accepted")
        status("download")
        files, skipped, total = [], 0, 0
        for n, it in enumerate(items):
            ext = "mp4" if it["type"] == "video" else "jpg"
            p = work / f"ig_{n:02d}.{ext}"
            try:
                if it["type"] == "video":
                    it = ig.pick_fitting(it, int(MAX_BYTES * 0.97), proxy())
                    if it.get("size") and it["size"] > SPLIT_MAX:
                        raise JobError("too_big", detail=f"ig: {it['size'] >> 20} MB")   # don't even download it
                    disk_guard(min(it.get("size") or SPLIT_MAX, SPLIT_MAX) + PART_MAX)
                    n_bytes = ig.download(it, p, SPLIT_MAX, proxy())
                    if n_bytes > MAX_BYTES:
                        # over Telegram's 50 MB: sent in parts at full quality (fast, no re-encode)
                        files.append((p, "bigvideo")); total += n_bytes
                        continue
                    total += n_bytes
                else:
                    total += ig.download(it, p, 10 * 1024 * 1024, proxy())
                files.append((p, it["type"]))
            except (ig.IGError, JobError):
                skipped += 1
        if not files:
            ig_errs.append(f"all {len(items)} items over the size limit")
            return False
        if skipped:
            tg("sendMessage", chat_id=chat_id, text=tx["skipped"].format(n=skipped))
        status("upload")
        left = max(30, DEADLINE + 25 - (time.time() - t0))
        r = send_media(chat_id, files, cap, left)
        finish(r, total, f"ig direct: {len(files)} item(s)", cap, head)
        if source == "bot":
            offer_song_video(res.get("music"), [f for f, t in files if t in ("video", "bigvideo")], True)
        return True

    def offer_song_video(tag, vids, local):
        """After a VIDEO went out: offer the full song too. Instagram's own tag first; otherwise listen to the
        clip — the local file if we have it, else fetch it back from Telegram (free, no proxy traffic)."""
        try:
            if not vids:
                return
            mu = tag if (tag or {}).get("title") else None
            how = "ig tag" if mu else "ig sound"
            if mu is None:
                if local and isinstance(vids[0], Path):
                    mu = recognize_song(vids[0], chat_id)
                else:
                    mu = song_from_telegram({"items": [x for x in ({"t": i["t"], "id": i["id"]} for i in SENT if i.get("id")) if x["t"] == "video"][:1]}, "mp4", chat_id)
            remember_music(url, fmt, mu)
            offer_song(chat_id, lang, mu, how)
        except Exception as e:
            trace(f"[song] video offer: {repr(e)[:150]}")

    def gallery_direct(why=None):
        """Posts from X, Threads, TikTok photos, Pinterest, VK, Reddit, Tumblr, Bluesky, Imgur: photos, albums, videos."""
        import gallery
        try:
            res = gallery.fetch(url, kind, proxy(), None)
        except gallery.GalleryError as e:
            ig_errs.append(f"gallery: {e.detail}")
            if e.key == "private" and why is None:
                raise JobError("x_no_video" if kind == "x" else "private", detail=e.detail)
            return False
        items, head = res["items"], safe_text(res.get("caption"))[:300]
        cap = f"{head}\n\n{tx['credit']}".strip()
        vids = [i for i in items if i["type"] == "video"]
        if fmt == "mp3":
            if not vids:
                tg("sendMessage", chat_id=chat_id, text=tx["photo_only_mp3"])
            else:
                status("download")
                src = work / "g_src.mp4"; gallery.download(vids[0], src, 300 * 1024 * 1024, kind, proxy())
                out = to_mp3(src, work / "audio.mp3", 192)
                status("upload")
                r = deliver("sendAudio", "audio", out, max(30, DEADLINE + 25 - (time.time() - t0)), chat_id=chat_id, caption=cap,
                            title=(res.get("owner") or SVC.get(kind, ""))[:64])
                finish(r, out.stat().st_size, f"{kind} gallery mp3", cap, head)
                return True
        status("upload")
        sent = send_by_url(chat_id, items, cap, host_ok=lambda u: gallery.host_ok(u, kind))
        if sent is True:
            cache_put(url, fmt, head); done(cap); ok_log(None, detail=f"{kind} by url: {len(items)} item(s)")
            return True
        if sent == "partial":
            raise JobError("fail", detail=f"{kind} by url: only part of the album was accepted")
        status("download")
        files, total = [], 0
        for n, it in enumerate(items):
            p = work / f"g_{n:02d}.{'mp4' if it['type'] == 'video' else 'jpg'}"
            try:
                nb = gallery.download(it, p, SPLIT_MAX if it["type"] == "video" else 10 * 1024 * 1024, kind, proxy())
                files.append((p, "bigvideo" if it["type"] == "video" and nb > MAX_BYTES else it["type"])); total += nb
            except Exception as e:
                ig_errs.append(f"gallery item: {repr(e)[:80]}")
        if not files:
            return False
        status("upload")
        r = send_media(chat_id, files, cap, max(30, DEADLINE + 25 - (time.time() - t0)))
        finish(r, total, f"{kind} gallery: {len(files)} item(s)", cap, head)
        return True

    ig_errs = []
    work = Path(tempfile.mkdtemp(dir=TMP))
    try:
        hit = cache_get(url, fmt)
        if hit:
            h0 = hit.get("head", "")
            hcap = f"{(h0 if h0.startswith('📖 @') else safe_text(h0))[:300]}\n\n{tx['credit']}".strip()
            if send_cached(chat_id, hit, hcap):
                done(hcap)
                ok_log(None, detail="cache")
                if source == "bot":
                    mu = hit.get("music")
                    if mu is None:                 # cached before songs were recognised: listen once, remember
                        mu = song_from_telegram(hit, fmt, chat_id)
                        remember_music(url, fmt, mu)
                    h0 = (hit.get("head") or "").lower()
                    if mu and not (kind == "yt" and mu["title"].lower() in h0 and fmt == "mp3"):
                        offer_song(chat_id, lang, mu, "cache")
                return
            SENT.clear()
            kv_set(media_key(url, fmt), "")     # stale file_id: download afresh
        tools()
        status("checking")
        if kind == "ig" and ig_direct():
            return
        import gallery
        if kind in gallery.FIRST and gallery_direct():
            return
        if kind == "fb":
            url = fb_resolve(url)
        if kind == "th":
            raise JobError("no_video", detail="threads: " + " | ".join(ig_errs))
        try:
            try:
                info = ladder(lambda c: probe(url, work, c))
            except JobError as e0:
                # TikTok's bot wall ("Unexpected response from webpage request") is intermittent: the same link
                # usually works a few seconds later (users who pressed "retry" got it). One quiet second try.
                if kind == "tt" and e0.key in ("login", "blocked", "fail") and time.time() - t0 < DEADLINE - 120:
                    trace(f"[tt] first try failed ({e0.key}), retrying once")
                    time.sleep(2.5)
                    info = ladder(lambda c: probe(url, work, c))
                else:
                    raise
        except JobError as e:
            if kind in gallery.KINDS and kind not in gallery.FIRST and e.key not in ("too_long", "live") and gallery_direct(e.key):
                return
            if ig_errs:
                e.detail = f"{e.detail} || direct: {' | '.join(ig_errs)}"
            raise
        if info.get("is_live"):
            raise JobError("live")
        dur = int(info.get("duration") or 0)
        title = (info.get("title") or "video")[:100]
        note = None
        if dur > MAX_DURATION:
            # over 30 min, video or sound: refused before downloading anything (proxy traffic costs money)
            raise JobError("too_long", detail=f"{dur // 60} min")
        status("download")
        if fmt == "mp3":
            kbps = 192 if dur <= 1800 else 128 if dur <= 3000 else 96
            if dur and kbps * 1000 / 8 * dur > MAX_BYTES:
                kbps = 64
            disk_guard(int(dur * (130 + kbps) * 1000 / 8) if dur else 60 * 2**20)
            path = ladder(lambda c: download_audio(url, work, c, kbps))
            if path.stat().st_size > MAX_BYTES:
                path = to_mp3(path, work / "audio_small.mp3", 48)
                if path.stat().st_size > MAX_BYTES:
                    raise JobError("too_big")
        else:
            h = fit_height(info, pick_height(info))
            disk_guard(disk_need(info, h))   # video + sound before merging
            while True:
                path = ladder(lambda c: download_video(url, work, c, h))
                if path.stat().st_size <= MAX_BYTES:
                    break
                lower = [x for x in (720, 480, 360, 240, 144) if x < h]
                if not lower:
                    # even 144p is over 50 MB: the sound still fits, send it instead of an error
                    tg("sendMessage", chat_id=chat_id, text=tx["fallback_mp3"])
                    fmt, note = "mp3", "fallback to mp3: too big"
                    kbps = 96 if dur <= 3600 else 64
                    path = to_mp3(path, work / "audio.mp3", kbps)
                    if path.stat().st_size > MAX_BYTES:
                        raise JobError("too_big")
                    break
                for f in work.iterdir():
                    if f.suffix in (".mp4", ".mkv", ".webm"):
                        f.unlink()
                h = lower[0]
        status("upload")
        cap = f"{safe_text(title)[:200]}\n\n{tx['credit']}"
        left = max(30, DEADLINE + 25 - (time.time() - t0))   # never outlive the function
        if fmt == "mp3":
            r = deliver("sendAudio", "audio", path, left, chat_id=chat_id, title=title, caption=cap,
                        performer=(info.get("uploader") or "")[:64], duration=dur)
        else:
            r = deliver("sendVideo", "video", path, left, chat_id=chat_id, caption=cap, supports_streaming="true",
                        duration=dur, width=info.get("width") or "", height=info.get("height") or "")
        finish(r, path.stat().st_size, note, cap, title)
        if source == "bot" and dur and dur <= 240:
            # a short clip (Shorts, a TikTok re-upload...) with a song behind it: YouTube's own tag, else listen
            mu = ({"title": info["track"], "artist": info.get("artist") or info.get("creator") or ""}
                  if info.get("track") else recognize_song(path, chat_id))
            is_song = bool(mu) and dur >= 90 and mu["title"].lower() in title.lower()   # this IS the song
            remember_music(url, fmt, None if is_song else mu)
            if mu and not is_song:
                offer_song(chat_id, lang, mu, "yt tag" if info.get("track") else "yt sound")
    except JobError as e:
        if e.key == "user_blocked":   # not our error: the user blocked the bot mid-download
            log("user_blocked", chat_id, lang=lang, platform=kind, source=source, detail=e.detail)
        else:
            status(e.key, kb=fail_kb(e.key), **e.kw)
            fail_log(e.key, e.detail)
    except Exception as e:  # noqa
        # a crash of ours (timeout, bad file, bug) is never "the video is private": say "try again" instead
        k = "timeout" if isinstance(e, subprocess.TimeoutExpired) else "fail"
        status(k, kb=fail_kb(k))
        fail_log(k, f"unexpected: {repr(e)[:500]}")
    finally:
        disk_release()
        shutil.rmtree(work, ignore_errors=True)  # nothing is kept on our side


# ---------- Telegram Business: auto-reply with Instagram videos ----------
def biz_only_mine(owner_id) -> bool:
    return bool(owner_id) and (kv_get(f"biz_mine:{owner_id}") or {}).get("v") == "1"


def biz_can_reply(conn: dict) -> bool:
    r = conn.get("rights")
    return bool(r.get("can_reply")) if isinstance(r, dict) else bool(conn.get("can_reply"))


def run_business_job(bc_id, chat_id, reply_to, url, owner_id, lang, source="business"):
    """Reply in the owner's private chat, on their behalf, with the media behind the link: Instagram posts,
    reels, carousels and stories, or a YouTube video (up to Telegram's 50 MB). Failures never reach that chat:
    they go to the owner's chat with the bot."""
    import ig
    t0 = time.time()
    tx = T.get(lang, T["ru"])
    kind = clean_url(url)[1]
    svc = SVC.get(kind, "YouTube")
    REPLY.clear(); REPLY["message_id"] = reply_to
    new_job_state()
    BIZ.clear()
    if bc_id:
        BIZ["business_connection_id"] = bc_id
    group = source == "group"
    cap = "📥 @" + BOT_USERNAME if group else ""   # in groups the bot speaks as itself: sign it

    def ok(nbytes, detail):
        if kind == "yt":
            persist_cookies()
        mids = ",".join(str(x.get("mid")) for x in SENT if x.get("mid"))   # where it landed, for "I don't see it" checks
        log("job_ok", owner_id, lang=lang, platform=kind, fmt="mp4", source=source, bytes=nbytes,
            ms=int((time.time() - t0) * 1000),
            detail=f"business {url}: {detail} | chat {chat_id} msg {mids or '?'} reply_to {reply_to}"[:600])

    def tell_owner(key, detail):
        reason = tx.get(key, tx["fail"]).format(svc=svc, m=MAX_DURATION // 60, n="?")
        BIZ.clear(); REPLY.clear()   # this message goes from the bot to the owner, not into their chat
        if not group:                # in groups failures stay silent
            tg("sendMessage", chat_id=owner_id, text=tx["biz_fail"].format(url=url, reason=reason),
               disable_web_page_preview=True)
        log("job_refused" if key in REFUSED else "job_fail", owner_id, lang=lang, platform=kind, fmt="mp4", source=source, err=key,
            ms=int((time.time() - t0) * 1000), detail=f"business {url}: {detail}"[:600])

    def left():
        return max(30, DEADLINE + 25 - (time.time() - t0))

    def check(r):
        if not (r.get("ok") or r.get("uncertain")):
            raise JobError("fail", detail=f"telegram: {str(r)[:300]}")

    work = Path(tempfile.mkdtemp(dir=TMP))
    try:
        hit = cache_get(url, "mp4")
        if hit:
            if send_cached(chat_id, hit, cap):
                return ok(None, "cache")
            SENT.clear()
        tools()
        if kind == "ig":
            res = fetch_story_retry(url) if ig.story_target(url) else ig.fetch(url, cookies_file(), ydl_opts(work))
            items = res["items"]
            head = (res.get("caption") or "").strip()[:300]
            sent = send_by_url(chat_id, items, cap)
            if sent is True:
                cache_put(url, "mp4", head)
                return ok(None, f"by url: {len(items)} item(s)")
            if sent == "partial":
                raise JobError("fail", detail="by url: only part of the album was accepted")
            files, total = [], 0
            for n, it in enumerate(items):
                p = work / f"b{n:02d}.{'mp4' if it['type'] == 'video' else 'jpg'}"
                try:
                    total += ig.download(it, p, MAX_BYTES if it["type"] == "video" else 10 * 1024 * 1024, proxy())
                    files.append((p, it["type"]))
                except ig.IGError:
                    pass
            if not files:
                raise JobError("too_big", detail=f"all {len(items)} item(s) over the size limit")
            check(send_media(chat_id, files, cap, left()))
            if len(files) == len(items):
                cache_put(url, "mp4", head)
            return ok(total, f"upload: {len(files)} of {len(items)} item(s)")
        # posts on other sites (photos, albums, videos) before the generic video path
        import gallery
        def biz_gallery():
            try:
                res = gallery.fetch(url, kind, proxy(), None)
            except gallery.GalleryError:
                return False
            items = res["items"]
            if send_by_url(chat_id, items, cap, host_ok=lambda u: gallery.host_ok(u, kind)) is True:
                cache_put(url, "mp4", (res.get("caption") or "")[:200])
                ok(None, f"{kind} gallery by url: {len(items)} item(s)")
                return True
            files, total = [], 0
            for n, it in enumerate(items):
                p = work / f"bg_{n:02d}.{'mp4' if it['type'] == 'video' else 'jpg'}"
                try:
                    total += gallery.download(it, p, MAX_BYTES if it["type"] == "video" else 10 * 1024 * 1024, kind, proxy())
                    files.append((p, it["type"]))
                except Exception:
                    pass
            if not files:
                return False
            check(send_media(chat_id, files, cap, left()))
            ok(total, f"{kind} gallery upload: {len(files)} item(s)")
            return True
        if kind in gallery.FIRST and biz_gallery():
            return
        # YouTube and other video sites: video only, squeezed under 50 MB
        try:
            info = with_ladder(lambda c: probe(url, work, c), kind, t0, lambda k: None)
        except JobError:
            if kind in gallery.KINDS and kind not in gallery.FIRST and biz_gallery():
                return
            raise
        if info.get("is_live"):
            raise JobError("live")
        dur = int(info.get("duration") or 0)
        if dur > MAX_DURATION:
            raise JobError("too_long")
        h = fit_height(info, min(pick_height(info), 720))   # private chats: speed over 1080p
        disk_guard(disk_need(info, h))
        while True:
            path = with_ladder(lambda c: download_video(url, work, c, h), kind, t0, lambda k: None)
            if path.stat().st_size <= MAX_BYTES:
                break
            lower = [x for x in (720, 480, 360, 240, 144) if x < h]
            if not lower:
                raise JobError("too_big")
            for f in work.iterdir():
                if f.suffix in (".mp4", ".mkv", ".webm"):
                    f.unlink()
            h = lower[0]
        r = deliver("sendVideo", "video", path, left(), chat_id=chat_id, caption=cap, supports_streaming="true", duration=dur,
                    width=info.get("width") or "", height=info.get("height") or "")
        check(r)
        if r.get("uncertain") and not r.get("ok"):
            # Telegram did not confirm in time: the video may or may not have reached the chat — tell the owner
            tell_owner("tg_timeout", f"youtube {h}p upload unconfirmed {r.get('_size')}B {r.get('_secs')}s: "
                                     f"{str(r.get('description'))[:150]}")
            return
        cache_put(url, "mp4", (info.get("title") or "")[:200])
        ok(path.stat().st_size, f"youtube {h}p {r.get('_size')}B {r.get('_secs')}s")
    except Exception as e:
        key = getattr(e, "key", None) or classify_error(str(e))
        if key not in tx:
            key = "fail"
        tell_owner(key, getattr(e, "detail", None) or repr(e))
        proxy_watch(getattr(e, "detail", None) or repr(e))
        if key == "login" and kind == "yt":
            alert_admin("yt_login", cookies_dead_text())
        if key == "story_login":
            alert_admin("ig_session", IG_COOKIES_NEEDED, every=24 * 3600)
    finally:
        BIZ.clear(); REPLY.clear(); disk_release()
        shutil.rmtree(work, ignore_errors=True)


IG_COOKIES_NEEDED = ("📸 <b>Для историй Instagram нужна сессия Instagram.</b>\n\n"
                     "Истории Instagram отдаёт только вошедшему пользователю. Сделай так один раз:\n"
                     "1. Chrome → окно инкогнито → войди в <b>запасной</b> Instagram-аккаунт.\n"
                     "2. «Get cookies.txt LOCALLY» → Export на instagram.com.\n"
                     "3. Закрой окно и пришли файл <code>cookies.txt</code> сюда.\n\n"
                     "Можно прислать вместе с cookies YouTube одним файлом — я сохраню оба.")


UPDATES = ["message", "callback_query", "business_connection", "business_message", "inline_query",
           "chosen_inline_result", "pre_checkout_query"]

PROFILE = {
    "": ("Скачать видео из Instagram и YouTube в Telegram: Reels, посты, фото, истории, Shorts. MP4 и MP3.",
         "📥 Linkster — скачивай видео и музыку из Instagram и YouTube прямо в Telegram.\n\n"
         "• Reels, посты, карусели, истории, Shorts и видео YouTube\n• MP4 или MP3 одним нажатием\n"
         "• Работает в группах и в любом чате: @linkster_bot <ссылка>\n"
         "• Telegram Premium: отвечает видео в твоих личных чатах (/business)\n\nПросто пришли ссылку 👇",
         [("start", "Как пользоваться"), ("menu", "Все возможности 📋"), ("sites", "Откуда можно скачивать 🌐"), ("group", "Добавить бота в группу 👥"), ("business", "Автозагрузка в личных чатах (Premium)"), ("support", "Поддержать бота звёздами ⭐"), ("lang", "Язык / Til / Language 🌐"), ("advertise", "Реклама в боте")]),
    "uz": ("Instagram va YouTube videolarini Telegramga yuklash: Reels, post, rasm, hikoya, Shorts. MP4 va MP3.",
           "📥 Linkster — Instagram va YouTube video va musiqalarini to'g'ridan-to'g'ri Telegramga yuklang.\n\n"
           "• Reels, postlar, karusellar, hikoyalar, Shorts va YouTube videolari\n• Bir bosishda MP4 yoki MP3\n"
           "• Guruhlarda va istalgan chatda ishlaydi: @linkster_bot <havola>\n"
           "• Telegram Premium: shaxsiy chatlarda video bilan javob beradi (/business)\n\nShunchaki havola yuboring 👇",
           [("start", "Qanday foydalanish"), ("menu", "Barcha imkoniyatlar 📋"), ("sites", "Qaysi saytlardan yuklash mumkin 🌐"), ("group", "Botni guruhga qo'shish 👥"), ("business", "Shaxsiy chatlarda avto-yuklash (Premium)"), ("support", "Botni qo'llab-quvvatlash ⭐"), ("lang", "Til / Язык / Language 🌐"), ("advertise", "Botda reklama")]),
    "en": ("Download Instagram and YouTube videos in Telegram: Reels, posts, photos, stories, Shorts. MP4 & MP3.",
           "📥 Linkster — download videos and music from Instagram and YouTube right in Telegram.\n\n"
           "• Reels, posts, carousels, stories, Shorts and YouTube videos\n• MP4 or MP3 in one tap\n"
           "• Works in groups and in any chat: @linkster_bot <link>\n"
           "• Telegram Premium: replies with the video in your private chats (/business)\n\nJust send a link 👇",
           [("start", "How to use"), ("menu", "All features 📋"), ("sites", "Supported sites 🌐"), ("group", "Add the bot to a group 👥"), ("business", "Auto-download in private chats (Premium)"), ("support", "Support the bot with Stars ⭐"), ("lang", "Language / Язык / Til 🌐"), ("advertise", "Advertise in the bot")]),
}


BOT_NAMES = {"": "Linkster: видео из Instagram и YouTube", "uz": "Linkster: Instagram va YouTube video",
             "en": "Linkster: Instagram & YouTube downloader"}


def ensure_profile():
    """Bot description, short description and command hints in ru (default), uz and en: what people see
    in Telegram search and before pressing Start."""
    res = {}
    for lang, (short, desc, cmds) in PROFILE.items():
        lc = {"language_code": lang} if lang else {}
        a = tg("setMyShortDescription", short_description=short, **lc).get("ok")
        b = tg("setMyDescription", description=desc, **lc).get("ok")
        c = tg("setMyCommands", commands=[{"command": k, "description": d} for k, d in cmds], **lc).get("ok")
        name = BOT_NAMES.get(lang)
        if name and (tg("getMyName", **lc).get("result") or {}).get("name") != name:
            tg("setMyName", name=name, **lc)      # keywords in the name: Telegram search matches names
        res[lang or "default"] = bool(a and b and c)
    return res


INDEXNOW_KEY = "a32aaa12f7c56b7b4f1443e8926982db"
SITE_PAGES = ["/ru", "/uz", "/en"]


def ping_indexnow(force=False):
    """Tell Bing, Yandex and the other IndexNow engines about the landing pages (weekly; no account needed)."""
    if not force and time.time() - float((kv_get("indexnow_last") or {}).get("v") or 0) < 7 * 86400:
        return "skip"
    host = "linkster-bot.vercel.app"
    body = {"host": host, "key": INDEXNOW_KEY, "keyLocation": f"https://{host}/{INDEXNOW_KEY}.txt",
            "urlList": [f"https://{host}{p}" for p in SITE_PAGES]}
    out = {}
    for ep in ("https://api.indexnow.org/indexnow", "https://yandex.com/indexnow"):
        try:
            out[ep.split("/")[2]] = requests.post(ep, json=body, timeout=10).status_code
        except Exception as e:
            out[ep.split("/")[2]] = repr(e)[:60]
    kv_set("indexnow_last", str(time.time()))
    return out


def ensure_webhook():
    """Make sure Telegram delivers business updates to our webhook (they must be listed in allowed_updates)."""
    info = tg("getWebhookInfo").get("result") or {}
    have = info.get("allowed_updates")
    if info.get("url") and (have is None or not set(UPDATES) <= set(have)):
        r = tg("setWebhook", url=info["url"], secret_token=SECRET, allowed_updates=UPDATES)
        return {"fixed": r.get("ok"), "was": have}
    return {"ok": True, "was": have}



# ---------- promo messages (retention) ----------
# promo.json holds dated messages; the daily 14:00 UTC (19:00 Tashkent) cron sends the one dated today,
# once, to everyone who pressed /start, except people who blocked the bot (Telegram refuses those anyway).
# Nothing goes out unless kv 'promo_enabled' is '1' (the owner approves the texts first).
def _kv_set_of(k):
    try:
        return set(json.loads((kv_get(k) or {}).get("v") or "[]"))
    except ValueError:
        return set()


def promo_opt(uid, off=True):
    ids = _kv_set_of("promo_off")
    (ids.add if off else ids.discard)(int(uid))
    kv_set("promo_off", json.dumps(sorted(ids)))


def promo_kb(lang, uid):
    tx = T.get(lang, T["ru"])
    kb = share_kb(lang, uid)["inline_keyboard"]
    kb[0][0]["text"] = tx["promo_share"]   # same designed share card
    return {"inline_keyboard": kb}   # no opt-out button: people can mute the chat in Telegram itself


def run_promo(date=None, only=None, force=False):
    """Send today's promo. only=<user id> sends just to that user (preview) and does not mark it sent."""
    from datetime import datetime, timedelta, timezone
    if not force and (kv_get("promo_enabled") or {}).get("v") != "1":
        return "disabled"
    date = date or (datetime.now(timezone.utc) + timedelta(hours=5)).strftime("%Y-%m-%d")
    items = json.loads((HERE / "promo.json").read_text())
    entry = next((i for i in items if i["date"] == date), None)
    if not entry:
        return f"nothing for {date}"
    if only:
        targets = [{"id": int(only), "lang": "ru"}]
    else:
        if (kv_get(f"promo_sent:{date}") or {}).get("v"):
            return "already sent"
        kv_set(f"promo_sent:{date}", str(time.time()))     # mark first: a retried cron must not double-send
        targets = _rpc("linkster_promo_targets") or []
    off, blocked = _kv_set_of("promo_off"), _kv_set_of("promo_blocked")
    sent, skipped, failed, retry, reasons = 0, 0, 0, [], []
    for t in targets:
        uid, lang = int(t["id"]), (t.get("lang") if t.get("lang") in ("uz", "en") else "ru")
        if not only and uid in blocked:
            skipped += 1
            continue
        r = tg("sendMessage", chat_id=uid, text=entry.get(lang) or entry["ru"], parse_mode="HTML", disable_web_page_preview=True,
               reply_markup=promo_kb(lang, uid))
        if r.get("ok"):
            sent += 1
        else:
            d = str(r.get("description") or "")
            if r.get("error_code") == 403 or "chat not found" in d or "deactivated" in d:
                blocked.add(uid)             # blocked the bot or deleted the account: never message again
                skipped += 1
            else:
                retry.append((uid, lang, d))
        time.sleep(0.05)
    if retry:
        time.sleep(5)                        # network hiccup: one more pass for whoever failed
        for uid, lang, d in retry:
            r = tg("sendMessage", chat_id=uid, text=entry.get(lang) or entry["ru"], parse_mode="HTML", disable_web_page_preview=True,
                   reply_markup=promo_kb(lang, uid))
            if r.get("ok"):
                sent += 1
            else:
                failed += 1
                reasons.append(str(r.get("description") or d)[:60])
            time.sleep(0.1)
    if not only:
        kv_set("promo_blocked", json.dumps(sorted(blocked)))
        from collections import Counter
        why = "; ".join(f"{k} ×{n}" for k, n in Counter(reasons).most_common(3))
        log("promo", admin_id(), detail=f"{date} {entry['topic']}: sent {sent}, skipped {skipped}, failed {failed} {why}"[:300])
        if admin_id():
            tg("sendMessage", chat_id=admin_id(),
               text=f"📣 Промо «{entry['topic']}» ({date}) отправлено: {sent} · пропущено (заблокировали бота): "
                    f"{skipped} · ошибок: {failed}" + (f"\nПричины: {why}" if why else ""))
    return f"sent {sent}, skipped {skipped}, failed {failed}"


# ---------- channel content plan ----------
# channel.json: dated posts for the public channel (the bot is its admin). Same daily cron as the promos.
CHANNEL = os.environ.get("CHANNEL_ID") or "@linkster_channel"
BOT_BTN = {"inline_keyboard": [[{"text": "📥 Открыть бота", "url": f"https://t.me/{BOT_USERNAME}"}]]}


def chan_text(t):
    """No inline keyboard on channel posts: a button under a post hides its comments bar. The bot link goes in the text."""
    return t if "linkster_bot" in t else f"{t}\n\n📥 @linkster_bot"


def chan_fix_buttons():
    """One-off: strip the old 'Open bot' buttons from posts already in the channel, so comments show again."""
    if (kv_get("chan_btn_fixed") or {}).get("v"):
        return "already"
    kv_set("chan_btn_fixed", "1")
    fixed = 0
    for mid in range(1, 120):
        r = tg("editMessageReplyMarkup", chat_id=CHANNEL, message_id=mid, reply_markup={"inline_keyboard": []})
        fixed += bool(r.get("ok"))
        time.sleep(0.04)
    return f"fixed {fixed}"


def run_channel(date=None, force=False):
    from datetime import datetime, timedelta, timezone
    if not force and (kv_get("channel_enabled") or {}).get("v") != "1":
        return "disabled"
    date = date or (datetime.now(timezone.utc) + timedelta(hours=5)).strftime("%Y-%m-%d")
    post = next((p for p in json.loads((HERE / "channel.json").read_text()) if p["date"] == date), None)
    if not post:
        return f"nothing for {date}"
    if (kv_get(f"chan_sent:{date}") or {}).get("v"):
        return "already posted"
    kv_set(f"chan_sent:{date}", str(time.time()))
    base = f"https://{os.environ.get('VERCEL_PROJECT_PRODUCTION_URL') or 'linkster-bot.vercel.app'}"
    if post["kind"] == "video":
        r = tg("sendVideo", chat_id=CHANNEL, video=f"{base}/{post['video']}", caption=chan_text(post["ru"]),
               parse_mode="HTML", supports_streaming=True)
    elif post["kind"] == "poll":
        r = tg("sendPoll", chat_id=CHANNEL, question=post["question"], options=[{"text": o} for o in post["options"]],
               is_anonymous=True)
    else:
        r = tg("sendMessage", chat_id=CHANNEL, text=chan_text(post["ru"]), parse_mode="HTML",
               disable_web_page_preview=True)
    ok = bool(r.get("ok"))
    log("channel", admin_id(), detail=f"{date} {post['kind']}: {'ok' if ok else str(r.get('description'))[:150]}")
    if not ok:
        n = int((kv_get(f"chan_try:{date}") or {}).get("v") or 0) + 1
        kv_set(f"chan_try:{date}", str(n))
        if n < 3:
            kv_set(f"chan_sent:{date}", "")      # free the slot: the next cron run posts it again
        if admin_id() and n >= 3:
            tg("sendMessage", chat_id=admin_id(), text=f"⚠️ Пост в канал ({date}) не ушёл после {n} попыток: "
                                                         f"{str(r.get('description'))[:200]}")
    return "ok" if ok else f"failed: {r.get('description')}"


def channel_catchup():
    """Called from the 4-hourly cron: re-posts today's or yesterday's channel post if its 20:00 run failed."""
    from datetime import datetime, timedelta, timezone
    now = datetime.now(timezone.utc) + timedelta(hours=5)
    for d in (now.strftime("%Y-%m-%d"), (now - timedelta(days=1)).strftime("%Y-%m-%d")):
        if (kv_get(f"chan_try:{d}") or {}).get("v") and not (kv_get(f"chan_sent:{d}") or {}).get("v"):
            return f"{d}: " + run_channel(d)
    return "nothing"


# ---------- monetization & growth automation ----------
# Ad slot: one sponsor line under the "done" message in private chats. Off unless the owner sets one with
# /ad_set; it stops by itself at its end date or impression cap. Clicks go through /api/r for counting.
def ad_get():
    try:
        return json.loads((kv_get("ad_slot") or {}).get("v") or "null")
    except ValueError:
        return None


def ad_for(uid):
    ad = ad_get()
    if not ad or not ad.get("on"):
        return None
    from datetime import datetime, timezone
    if ad.get("until") and datetime.now(timezone.utc).strftime("%Y-%m-%d") > ad["until"]:
        return None
    if ad.get("cap"):
        st = _rpc("linkster_growth") or {}
        if (st.get("ad_views7") or 0) >= ad["cap"]:
            return None
    base = f"https://{os.environ.get('VERCEL_PROJECT_PRODUCTION_URL') or 'linkster-bot.vercel.app'}"
    from urllib.parse import quote
    return {**ad, "link": f"{base}/api/r?a={quote(ad['id'])}&u={uid}"}


APP_URL = "https://linkster-bot.vercel.app/"
GROUP_URL = f"https://t.me/{BOT_USERNAME}?startgroup=1"   # Telegram opens its own list of the user's groups


def menu_kb(lang):
    tx = T.get(lang, T["ru"])
    return {"inline_keyboard": [
        [{"text": tx["m_group"], "url": GROUP_URL}],
        [{"text": tx["m_inline"], "callback_data": "m:inline"}, {"text": tx["m_mp3"], "callback_data": "m:mp3"}],
        [{"text": tx["m_biz"], "callback_data": "m:biz"}, {"text": tx["m_app"], "web_app": {"url": APP_URL}}],
        [{"text": tx["m_lang"], "callback_data": "m:lang"}, {"text": tx["m_sup"], "callback_data": "sup"}]]}


def menu_page(key, lang):
    """(text, keyboard) for one feature page; every page has an action button and a way back."""
    tx = T.get(lang, T["ru"])
    back = [{"text": tx["m_back"], "callback_data": "m:home"}]
    if key == "group":
        return tx["h_group"], {"inline_keyboard": [[{"text": tx["m_group"], "url": GROUP_URL}], back]}
    if key == "inline":
        return tx["h_inline"], {"inline_keyboard": [[{"text": tx["m_try"], "switch_inline_query": ""}], back]}
    if key == "mp3":
        return tx["h_mp3"], {"inline_keyboard": [back]}
    if key == "biz":
        return tx["biz_help"], {"inline_keyboard": [back]}
    if key == "app":
        return tx["h_app"], {"inline_keyboard": [[{"text": tx["app_btn"], "web_app": {"url": APP_URL}}], back]}
    if key == "lang":
        return tx["lang_ask"], {"inline_keyboard": [[{"text": "🇷🇺 Русский", "callback_data": "lang:ru"},
                                                     {"text": "🇺🇿 O'zbek", "callback_data": "lang:uz"},
                                                     {"text": "🇬🇧 English", "callback_data": "lang:en"}], back]}
    return tx["menu"], menu_kb(lang)


def feature_push(name="groups"):
    """One-off announcement of a feature to every reachable user, in their language, with the action button
    and the full feature menu one tap away. Runs once per name."""
    if (kv_get(f"fpush_sent:{name}") or {}).get("v"):
        return "already sent"
    kv_set(f"fpush_sent:{name}", str(time.time()))
    blocked = _kv_set_of("promo_blocked")
    sent = failed = 0
    for t in _rpc("linkster_promo_targets") or []:
        uid, lang = int(t["id"]), (t.get("lang") if t.get("lang") in ("uz", "en") else "ru")
        if uid in blocked:
            continue
        tx = T[lang]
        kb = {"inline_keyboard": [[{"text": tx["m_group"], "url": GROUP_URL}],
                                  [{"text": tx["m_back"], "callback_data": "m:home"}]]}
        r = tg("sendMessage", chat_id=uid, text=tx["fp_" + name], parse_mode="HTML", reply_markup=kb)
        if r.get("ok"):
            sent += 1
        else:
            failed += 1
            if r.get("error_code") == 403 or "chat not found" in str(r.get("description")):
                blocked.add(uid)
        time.sleep(0.05)
    kv_set("promo_blocked", json.dumps(sorted(blocked)))
    log("feature_push", admin_id(), detail=f"{name}: sent {sent}, failed {failed}")
    if admin_id():
        tg("sendMessage", chat_id=admin_id(), text=f"📣 Рассылка «{name}»: доставлено {sent}, не дошло {failed}.")
    return {"sent": sent, "failed": failed}


PROFILE_VER = "2026-12-30-sites"


def profile_sync():
    """New commands or descriptions reach Telegram within 5 minutes of a deploy, not at the next daily cron."""
    if (kv_get("profile_ver") or {}).get("v") == PROFILE_VER:
        return "ok"
    kv_set("profile_ver", PROFILE_VER)
    return ensure_profile()


def feature_push_queue():
    """kv fpush = name: the watchdog hands it to the worker (a long loop must not run in the 25 s watchdog)."""
    name = ((kv_get("fpush") or {}).get("v") or "").strip()
    if not name:
        return 0
    kv_set("fpush", "")
    kick_worker({"mode": "feature_push", "name": name})
    return name


def rate_ask(uid, lang="ru"):
    tx = T.get(lang, T["ru"])
    return tg("sendMessage", chat_id=uid, text=tx["rate_q"], reply_markup={"inline_keyboard": [[
        {"text": "⭐" * k, "callback_data": f"rate:{k}"} for k in (1, 2, 3)], [
        {"text": "⭐" * k, "callback_data": f"rate:{k}"} for k in (4, 5)]]})


def outbox_queue():
    """kv outbox = JSON list of {chat_id, url, fmt, lang, reply_to}: after a fix, offer those users a Retry
    button under their original link. Sent by the watchdog, at most 30 per run."""
    try:
        items = json.loads((kv_get("outbox") or {}).get("v") or "[]")
    except Exception:
        items = []
    if not items:
        return 0
    kv_set("outbox", json.dumps(items[30:]))      # the rest goes out on the next runs (was dropped before)
    for it in items[:30]:
        lang = it.get("lang") if it.get("lang") in T else "ru"
        kb = {"inline_keyboard": [[{"text": T[lang].get(it.get("btn") or "again_btn", T[lang]["again_btn"]),
                                    "callback_data": f"rt:{link_put(it['url'], lang)}:{it.get('fmt', 'mp4')}"}]]}
        r = tg("sendMessage", chat_id=it["chat_id"], text=T[lang].get(it.get("text") or "fixed_retry", T[lang]["fixed_retry"]), reply_markup=kb,
               reply_to_message_id=it.get("reply_to"), allow_sending_without_reply=True)
        log(it.get("log") or "retry_offer", it["chat_id"], lang=lang, detail="sent" if r.get("ok") else str(r)[:200])
    return len(items)


def rate_ask_queue():
    """Owner-requested re-rating prompts (kv rate_ask = "id,id"), sent by the watchdog. A new rating replaces
    the user's old one in the averages."""
    ids = [int(x) for x in ((kv_get("rate_ask") or {}).get("v") or "").split(",") if x.strip().isdigit()]
    if not ids:
        return 0
    kv_set("rate_ask", "")
    for uid in ids[:20]:
        r = rate_ask(uid, "ru")
        log("rate_ask", uid, detail="sent" if r.get("ok") else str(r)[:200])
    return len(ids)


def growth_nudge(uid, lang):
    """Private chat, per user, once each: after the 3rd successful download ask for a rating,
    after the 6th suggest adding the bot to a group. (People already past 3 under the old order,
    where the rating came at 6, still get the rating at 6.)"""
    try:
        k = f"okc:{uid}"
        n = int((kv_get(k) or {}).get("v") or 0) + 1
        kv_set(k, str(n))
        if n not in (3, 6):
            return
        asked = (kv_get(f"rasked:{uid}") or {}).get("v")
        if not asked:
            kv_set(f"rasked:{uid}", "1")
            rate_ask(uid, lang)
        elif n == 6:
            tx = T.get(lang, T["ru"])
            tg("sendMessage", chat_id=uid, text=tx["nudge_group"], parse_mode="HTML",
               reply_markup={"inline_keyboard": [[{"text": tx["nudge_group_btn"],
                                                   "url": f"https://t.me/{BOT_USERNAME}?startgroup=1"}]]})
            log("nudge", uid, detail="group")
    except Exception as e:
        trace(f"[nudge] {repr(e)[:150]}")


def lookup_users(ids):
    """Telegram names of users who started the bot (getChat works for them). For the owner only."""
    out = []
    for uid in ids[:50]:
        c = (tg("getChat", chat_id=int(uid)) or {}).get("result") or {}
        name = " ".join(x for x in (c.get("first_name"), c.get("last_name")) if x) or "—"
        out.append({"id": int(uid), "username": c.get("username"), "name": name})
    return out


def uid_by_code(code):
    import ids
    return ids.uid_of(code)


def new_ids(day_offset=0):
    """Telegram ids of people whose first /start was today (0) or yesterday (-1), Tashkent time."""
    try:
        return [int(x) for x in (_rpc("linkster_day_new", p_offset=int(day_offset)) or [])]
    except Exception:
        return []


def today_new_ids():
    try:
        return [int(x) for x in (_rpc("linkster_today_new") or [])]
    except Exception:
        return []


def run_watchdog():
    """Every 5 minutes (GitHub Actions ping): restart download jobs whose worker never started or died; after a
    second loss tell the user, with a button to try again. Also warns the owner when downloads start failing."""
    out = {"restarted": 0, "lost": 0}
    for j in job_rpc("stale") or []:
        p = j.get("payload") or {}
        if j.get("status") == "queued":
            kick_worker({**p, "attempt": j.get("attempts", 1)})
            out["restarted"] += 1
            continue
        out["lost"] += 1
        lang = p.get("lang", "ru")
        tx = T.get(lang, T["ru"])
        log("job_lost", p.get("chat_id") or p.get("owner"), lang=lang, source=p.get("source") or "bot",
            detail=str(p.get("url"))[:300])
        if p.get("mode") == "business":
            if p.get("source") != "group" and p.get("owner"):
                tg("sendMessage", chat_id=p["owner"], text=tx["biz_fail"].format(url=p.get("url"), reason=tx["lost"]),
                   disable_web_page_preview=True)
            continue
        kb = {"inline_keyboard": [[{"text": tx["again_btn"],
                                    "callback_data": f"rt:{link_put(p.get('url'), lang)}:{p.get('fmt', 'mp4')}"}]]}
        r = tg("editMessageText", chat_id=p.get("chat_id"), message_id=p.get("msg_id"), text=tx["lost"], reply_markup=kb)
        if not r.get("ok"):
            tg("sendMessage", chat_id=p.get("chat_id"), text=tx["lost"], reply_markup=kb)
    st = job_rpc("stats") or {}
    fail, ok = int(st.get("fail30") or 0), int(st.get("ok30") or 0)
    out.update(fail30=fail, ok30=ok)
    if fail >= 4 and fail > ok * 0.4:
        alert_admin("fail_spike", f"🚨 За 30 минут {fail} ошибок скачивания и {ok} успешных.\nЧаще всего: {st.get('top') or '—'}",
                    every=2 * 3600)
    if int(st.get("lost1h") or 0) >= 3:
        alert_admin("lost_spike", f"🚨 За час потеряно задач: {st.get('lost1h')} — воркер падает или упирается в лимит времени.",
                    every=2 * 3600)
    for check in (problems_digest, webhook_check, health_due, rate_ask_queue, feature_push_queue, profile_sync, outbox_queue):
        try:
            out[check.__name__] = check()
        except Exception as e:
            out[check.__name__] = repr(e)[:100]
    kv_set("watch_last", str(time.time()))     # the daily cron checks this: a silent watchdog is a problem too
    return out


ERR_RU = {"busy": "сервер занят", "login": "YouTube не пускает (вход/бот-защита)", "fail": "не скачалось",
          "timeout": "не успел по времени", "tg_timeout": "Telegram не принял файл вовремя", "too_big": "слишком большой",
          "private": "приватное/удалено", "ig_hiccup": "сбой Instagram (дана кнопка «Повторить»)", "ig_rate": "Instagram ограничил запросы", "lost": "задача потерялась"}


def problems_digest():
    """Every 5 min: each failed or lost download since the last check goes to the owner right away, with who it
    hit and why, so the owner knows before anyone complains."""
    aid = admin_id()
    last = float((kv_get("probs_last") or {}).get("v") or 0) or time.time() - 600
    now = time.time()
    from datetime import datetime, timezone
    rows = _rpc("linkster_problems_since",
                p_since=datetime.fromtimestamp(last, timezone.utc).isoformat()) or []
    kv_set("probs_last", str(now))
    if not rows or not aid:
        return len(rows)
    lines = [f"🔴 <b>Проблемы за последние минуты: {len(rows)}</b>"]
    for r in rows[:15]:
        name = ucode(r["user_id"]) if r.get("user_id") else "фоновая задача"
        nick = ""
        t = datetime.fromisoformat(r["ts"]).astimezone(timezone.utc).timestamp() + 5 * 3600
        when = time.strftime("%H:%M", time.gmtime(t))
        what = "потеряна задача" if r["kind"] == "job_lost" else "сбой кода" if r["kind"] == "crash" else \
            ERR_RU.get(r.get("err") or "", r.get("err") or "ошибка")
        plat = {"yt": "YouTube", "ig": "Instagram"}.get(r.get("platform"), r.get("platform") or "")
        det = html_escape((r.get("detail") or "")[:160])
        pf = f" · {plat} {r.get('fmt') or ''}".rstrip() if plat else ""
        lines.append(f"• {when} {html_escape(name + nick)}{pf} · <b>{what}</b>"
                     f"{' · ' + r['source'] if r.get('source') not in (None, 'bot') else ''}\n  <code>{det}</code>")
    if len(rows) > 15:
        lines.append(f"…и ещё {len(rows) - 15}")
    tg("sendMessage", chat_id=aid, text="\n".join(lines), parse_mode="HTML", disable_web_page_preview=True)
    return len(rows)


def webhook_check():
    """Telegram's own view: updates piling up or delivery errors mean users write and the bot doesn't answer."""
    w = (tg("getWebhookInfo") or {}).get("result") or {}
    pend, err_at = int(w.get("pending_update_count") or 0), int(w.get("last_error_date") or 0)
    if pend >= 5 or (err_at and time.time() - err_at < 600):
        alert_admin("webhook", f"🚨 Telegram не может достучаться до бота: в очереди {pend} сообщений"
                    f"{', последняя ошибка: ' + html_escape(w.get('last_error_message', '')) if err_at else ''}.", every=30 * 60)
    return {"pending": pend, "err_age": int(time.time() - err_at) if err_at else None}


def health_due():
    """YouTube/Instagram login checks every 2 h (they were daily): a dead login is caught before users hit it."""
    last = float((kv_get("health_last") or {}).get("v") or 0)
    if time.time() - last < 2 * 3600:
        return "skip"
    kv_set("health_last", str(time.time()))
    kick_worker({"mode": "health"})
    return "kicked"


def watchdog_alive_check():
    """Daily cron: if the 5-minute watchdog went silent (GitHub Actions stopped), nothing else would say so."""
    last = float((kv_get("watch_last") or {}).get("v") or 0)
    if last and time.time() - last > 30 * 60:
        alert_admin("watch_dead", f"🚨 Сторож не запускался {int((time.time() - last) // 60)} мин — проверь GitHub "
                    "Actions (keep-warm). Пока он молчит, о сбоях никто не узнает.", every=6 * 3600)


def growth_stats():
    return _rpc("linkster_growth") or {}


def weekly_report():
    """Monday 19:00 Tashkent: growth numbers for the owner, once per week."""
    from datetime import datetime, timedelta, timezone
    now = datetime.now(timezone.utc) + timedelta(hours=5)
    if now.weekday() != 0 or not admin_id():
        return "not monday"
    wk = now.strftime("%G-W%V")
    if (kv_get(f"report:{wk}") or {}).get("v"):
        return "already sent"
    kv_set(f"report:{wk}", "1")
    st = growth_stats()
    ok, fail = st.get("dl7", 0), st.get("fail7", 0)
    rate = f"{100 * ok / (ok + fail):.0f}%" if ok + fail else "—"
    ad = ad_get()
    lines = [f"📈 <b>Linkster за неделю</b> ({wk})", "",
             f"👤 Всего пользователей: <b>{st.get('users', 0)}</b> (новых за 7 дн: <b>{st.get('new7', 0)}</b>)",
             f"🔥 Активных: {st.get('active7', 0)} за 7 дн · {st.get('active30', 0)} за 30 дн",
             f"📥 Скачиваний: {ok} (успешно {rate})",
             f"🤝 По реф-ссылкам: {st.get('refs7', 0)} · в группах активны: {st.get('groups7', 0)}"]
    src = _rpc("linkster_start_sources", p_days=7) or {}
    if src:
        lines.append("📣 Посевы (новые /start по меткам): " + ", ".join(f"{k[3:]} — {v}" for k, v in src.items()))
    if ad and ad.get("on"):
        v, c = st.get("ad_views7", 0), st.get("ad_clicks7", 0)
        lines.append(f"📢 Реклама «{ad['id']}»: {v} показов, {c} кликов (CTR {100 * c / v:.1f}%)" if v else
                     f"📢 Реклама «{ad['id']}»: показов пока нет")
    tg("sendMessage", chat_id=admin_id(), text="\n".join(lines), parse_mode="HTML")
    return "sent"


# ---------- "try again" reminders ----------
# A download that failed for a temporary reason (bot wall, block, timeout) is queued; 2+ hours later the
# person gets one message with a button that runs it again. At most one reminder per person per day,
# none if they already got the video, none for permanent errors (private post, too long, ...).
# Not errors: the bot declined by its own rules or the link is not downloadable media. Logged as "job_refused",
# so they stay out of error statistics, alerts and retry reminders.
REFUSED = {"too_long", "ig_audio", "ig_profile", "live", "no_video", "no_audio", "story_gone", "x_no_video"}

RETRYABLE = {"login", "blocked", "fail", "timeout", "tg_timeout", "busy", "ig_hiccup"}
RETRY_AFTER, RETRY_STALE = 2 * 3600, 24 * 3600


def _queue():
    try:
        return json.loads((kv_get("retry_queue") or {}).get("v") or "[]")
    except ValueError:
        return []


def retry_enqueue(uid, url, fmt, lang, err):
    q = [i for i in _queue() if not (i["uid"] == uid and i["url"] == url)]
    import secrets
    q.append({"id": secrets.token_hex(4), "uid": uid, "url": url, "fmt": fmt, "lang": lang, "err": err,
              "ts": time.time()})
    kv_set("retry_queue", json.dumps(q[-200:]))


def retry_drop(uid, url):
    q = _queue()
    keep = [i for i in q if not (i["uid"] == uid and i["url"] == url)]
    if len(keep) != len(q):
        kv_set("retry_queue", json.dumps(keep))


def process_retries():
    """Run from the 4-hourly schedule. Returns a short summary."""
    now, q = time.time(), _queue()
    if not q:
        return "empty"
    keep, sent = [], 0
    try:
        pending = json.loads((kv_get("retry_sent") or {}).get("v") or "{}")
    except ValueError:
        pending = {}
    pending = {k: v for k, v in pending.items() if now - v.get("ts", 0) < 2 * 86400}
    for i in q:
        age = now - i["ts"]
        if age > RETRY_STALE:
            continue                                   # too old: let it go
        if age < RETRY_AFTER:
            keep.append(i); continue
        last = float((kv_get(f"retry_last:{i['uid']}") or {}).get("v") or 0)
        if now - last < 86400:
            continue                                   # already reminded today: drop, don't pile up
        tx = T.get(i["lang"], T["ru"])
        r = tg("sendMessage", chat_id=i["uid"], text=tx["retry_msg"].format(url=i["url"]),
               disable_web_page_preview=True,
               reply_markup={"inline_keyboard": [[{"text": tx["retry_btn"], "callback_data": f"rq:{i['id']}"}]]})
        if r.get("ok"):
            sent += 1
            kv_set(f"retry_last:{i['uid']}", str(now))
            pending[i["id"]] = {**i, "ts": now}
            log("retry_ping", i["uid"], lang=i["lang"], detail=i["err"])
    kv_set("retry_queue", json.dumps(keep))
    kv_set("retry_sent", json.dumps(pending))
    return f"sent {sent}, waiting {len(keep)}"


def retry_take(rid):
    try:
        pending = json.loads((kv_get("retry_sent") or {}).get("v") or "{}")
    except ValueError:
        return None
    it = pending.pop(rid, None)
    if it:
        kv_set("retry_sent", json.dumps(pending))
    return it


# ---------- YouTube in inline mode ----------
# An inline answer must come within seconds and can only point at media Telegram can fetch, which a YouTube
# page is not. So the inline result is a placeholder message; when it is sent (chosen_inline_result, or a tap
# on its button) the worker downloads the video, uploads it once to get a Telegram file_id, and swaps the
# placeholder for the video. The file_id is cached per video, so the next time inline answers instantly.
_YT_ID = re.compile(r"(?:youtu\.be/|/shorts/|/live/|[?&]v=|/embed/)([A-Za-z0-9_-]{11})")


def yt_id(url):
    m = _YT_ID.search(url or "")
    return m.group(1) if m else None


def yt_cached(vid):
    return (kv_get(f"ytfid:{vid}") or {}).get("v")


def run_inline_yt(inline_id, vid, lang, uid=None):
    tx = T.get(lang, T["ru"])
    if (kv_get(f"iyrun:{inline_id}") or {}).get("v"):
        return "already running"
    kv_set(f"iyrun:{inline_id}", "1")
    REPLY.clear(); BIZ.clear(); new_job_state()
    url, t0 = f"https://www.youtube.com/watch?v={vid}", time.time()
    work = Path(tempfile.mkdtemp(dir=TMP))
    try:
        fid = yt_cached(vid)
        if not fid:
            info = with_ladder(lambda c: probe(url, work, c), "yt", t0, lambda k: None)
            if info.get("is_live"):
                raise JobError("live")
            dur = int(info.get("duration") or 0)
            if dur > MAX_DURATION:
                raise JobError("too_long")
            h = fit_height(info, pick_height(info))
            disk_guard(disk_need(info, h))
            while True:
                path = with_ladder(lambda c: download_video(url, work, c, h), "yt", t0, lambda k: None)
                if path.stat().st_size <= MAX_BYTES:
                    break
                lower = [x for x in (720, 480, 360, 240, 144) if x < h]
                if not lower:
                    raise JobError("too_big")
                for f in work.iterdir():
                    if f.suffix in (".mp4", ".mkv", ".webm"):
                        f.unlink()
                h = lower[0]
            # Telegram needs the file on its side first: upload it silently to the owner, keep the file_id
            r = tg_upload("sendVideo", "video", path, timeout=max(30, DEADLINE - (time.time() - t0)),
                          chat_id=admin_id(), disable_notification="true", supports_streaming="true",
                          duration=dur, width=info.get("width") or "", height=info.get("height") or "")
            res = r.get("result") or {}
            fid = (res.get("video") or res.get("document") or {}).get("file_id")
            if not fid:
                raise JobError("fail", detail=f"inline upload: {str(r)[:200]}")
            tg("deleteMessage", chat_id=admin_id(), message_id=res["message_id"])
            kv_set(f"ytfid:{vid}", fid)
        r = tg("editMessageMedia", inline_message_id=inline_id,
               media={"type": "video", "media": fid, "caption": "📥 @linkster_bot", "supports_streaming": True},
               reply_markup={"inline_keyboard": []})
        if not r.get("ok"):
            raise JobError("fail", detail=f"inline edit: {str(r)[:200]}")
        log("job_ok", uid, lang=lang, platform="yt", fmt="mp4", source="inline", ms=int((time.time() - t0) * 1000),
            detail=f"inline {vid}")
        return "ok"
    except Exception as e:
        key = getattr(e, "key", None) or classify_error(str(e))
        key = key if key in tx else "fail"
        tg("editMessageText", inline_message_id=inline_id, text=tx[key], disable_web_page_preview=True)
        log("job_refused" if key in REFUSED else "job_fail", uid, lang=lang, platform="yt", fmt="mp4", source="inline", err=key,
            detail=getattr(e, "detail", None) or repr(e)[:300])
        return f"fail {key}"
    finally:
        disk_release()
        shutil.rmtree(work, ignore_errors=True)
