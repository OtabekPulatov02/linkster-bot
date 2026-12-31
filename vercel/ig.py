"""Instagram post media without yt-dlp: photos, carousels and videos.

Two public, login-free sources are tried in order, then the same with cookies when
COOKIES_B64 holds an instagram.com session:
  1. the web GraphQL endpoint (the one instagram.com itself calls for a post);
  2. the /embed/captioned/ page, which carries the same media JSON for public posts.
Returns {"items": [{"type": "photo"|"video", "url", "w", "h"}...], "caption", "owner"} or raises IGError.
"""
import html, json, re
from http.cookiejar import MozillaCookieJar

import requests
from urllib.parse import urlparse

SC_RE = re.compile(r"instagram\.com/(?:[A-Za-z0-9_.]+/)?(?:p|reel|reels|tv)/(?!audio/)([A-Za-z0-9_-]{5,})")
AUDIO_RE = re.compile(r"instagram\.com/reels?/audio/")
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
      "Chrome/131.0.0.0 Safari/537.36")
APP_ID = "936619743392459"
DOC_ID = "8845758582119845"


STORY_RE = re.compile(r"instagram\.com/stories/(?!highlights/)([A-Za-z0-9_.]+)(?:/(\d+))?")
HIGHLIGHT_RE = re.compile(r"instagram\.com/stories/highlights/(\d+)")
SHARE_RE = re.compile(r"instagram\.com/s/([A-Za-z0-9_=-]+)")


class IGError(Exception):
    def __init__(self, key, detail=""):
        super().__init__(f"{key}: {detail}")
        self.key, self.detail = key, detail


def shortcode(url):
    m = SC_RE.search(url or "")
    return m.group(1) if m else None


def _session(cookie_path=None, proxy=None):
    s = requests.Session()
    s.headers.update({"User-Agent": UA, "Accept-Language": "en-US,en;q=0.9"})
    if proxy:
        s.proxies.update({"http": proxy, "https": proxy})
    if cookie_path:
        try:
            jar = MozillaCookieJar(cookie_path)
            jar.load(ignore_discard=True, ignore_expires=True)
            for c in jar:
                if "instagram.com" in c.domain:
                    s.cookies.set(c.name, c.value, domain=c.domain, path=c.path)
        except Exception:
            pass
    return s


def _logged_in(s):
    return any(c.name == "sessionid" for c in s.cookies)


def _items_from_node(node):
    """xdt_shortcode_media / shortcode_media -> items."""
    def one(n):
        if n.get("is_video") and n.get("video_url"):
            d = n.get("dimensions") or {}
            return {"type": "video", "url": n["video_url"], "w": d.get("width"), "h": d.get("height"),
                    "thumb": n.get("display_url")}
        res = n.get("display_resources") or []
        best = max(res, key=lambda r: r.get("config_width") or 0)["src"] if res else n.get("display_url")
        d = n.get("dimensions") or {}
        return {"type": "photo", "url": best, "w": d.get("width"), "h": d.get("height")} if best else None

    kids = ((node.get("edge_sidecar_to_children") or {}).get("edges")) or []
    items = [one(e.get("node") or {}) for e in kids] if kids else [one(node)]
    items = [i for i in items if i]
    cap = ""
    try:
        cap = node["edge_media_to_caption"]["edges"][0]["node"]["text"]
    except Exception:
        pass
    owner = (node.get("owner") or {}).get("username") or ""
    return {"items": items, "caption": cap, "owner": owner, "music": music_of(node)}


def _graphql(s, sc):
    h = {"X-IG-App-ID": APP_ID, "X-ASBD-ID": "129477", "X-IG-WWW-Claim": "0", "X-Requested-With": "XMLHttpRequest",
         "Origin": "https://www.instagram.com", "Referer": f"https://www.instagram.com/p/{sc}/",
         "Content-Type": "application/x-www-form-urlencoded", "Accept": "*/*"}
    csrf = s.cookies.get("csrftoken")
    if csrf:
        h["X-CSRFToken"] = csrf
    r = s.post("https://www.instagram.com/graphql/query/", headers=h, timeout=15,
               data={"doc_id": DOC_ID, "variables": json.dumps({"shortcode": sc, "fetch_tagged_user_count": None,
                                                                "hoisted_comment_id": None, "hoisted_reply_id": None})})
    if r.status_code != 200 or not r.text.lstrip().startswith("{"):
        raise IGError("blocked", f"graphql http {r.status_code}")
    data = (r.json().get("data") or {})
    node = data.get("xdt_shortcode_media") or data.get("shortcode_media")
    if not node:
        raise IGError("private", "graphql: no media (private, removed or login wall)")
    return _items_from_node(node)


def _embed(s, sc):
    r = s.get(f"https://www.instagram.com/p/{sc}/embed/captioned/", timeout=15,
              headers={"Referer": "https://www.instagram.com/"})
    if r.status_code != 200:
        raise IGError("blocked", f"embed http {r.status_code}")
    t = r.text
    # newer embeds carry the full media node as escaped JSON inside a script
    m = re.search(r'\\"shortcode_media\\":(\{.*?\}),\\"(?:viewer|preview)', t) or None
    for blob in re.findall(r'"contextJSON":"((?:[^"\\]|\\.)*)"', t):
        try:
            ctx = json.loads(json.loads(f'"{blob}"'))
            node = (ctx.get("gql_data") or {}).get("shortcode_media") or ctx.get("context", {}).get("media")
            if node:
                return _items_from_node(node)
        except Exception:
            continue
    # fallback: single image / video tags rendered in the embed
    vids = re.findall(r'"video_url":"([^"]+)"', t)
    if vids:
        return {"items": [{"type": "video", "url": json.loads(f'"{vids[0]}"')}], "caption": "", "owner": ""}
    imgs = re.findall(r'class="EmbeddedMediaImage"[^>]*src="([^"]+)"', t) or re.findall(r'<img[^>]+class="EmbeddedMediaImage"[^>]+src="([^"]+)"', t)
    if imgs:
        return {"items": [{"type": "photo", "url": html.unescape(imgs[0])}], "caption": "", "owner": ""}
    if "is_video" in t and "video_url" not in t:
        raise IGError("login", "embed: video hidden without login")
    raise IGError("private", "embed: no media found")


def _best(cands, key="width"):
    cands = [c for c in (cands or []) if c.get("url")]
    return max(cands, key=lambda c: c.get(key) or 0) if cands else None


def music_of(m):
    """The licensed song a reel uses, as {'title', 'artist'}; None for the creator's own sound or no music.
    API media: clips_metadata.music_info.music_asset_info; web GraphQL: clips_music_attribution_info."""
    try:
        cm = m.get("clips_metadata") or {}
        a = ((cm.get("music_info") or {}).get("music_asset_info") or {})
        if a.get("title"):
            return {"title": a["title"].strip(), "artist": (a.get("display_artist") or "").strip()}
        g = m.get("clips_music_attribution_info") or {}
        if g.get("song_name") and not g.get("uses_original_audio"):
            return {"title": g["song_name"].strip(), "artist": (g.get("artist_name") or "").strip()}
    except Exception:
        pass
    return None


def _items_from_product(p):
    """Instagram API media item (as yt-dlp receives it) -> items."""
    def one(m):
        v = _best(m.get("video_versions"))
        img = _best((m.get("image_versions2") or {}).get("candidates"))
        if v:
            # every quality Instagram offers, best first: a long reel can then be sent in a version that
            # already fits the bot's 50 MB limit instead of being re-encoded (slow) on our server
            alts = sorted({c["url"]: c for c in (m.get("video_versions") or []) if c.get("url")}.values(),
                          key=lambda c: -(c.get("width") or 0))
            return {"type": "video", "url": v["url"], "w": v.get("width"), "h": v.get("height"),
                    "thumb": img and img["url"], "alts": [{"url": c["url"], "w": c.get("width"), "h": c.get("height")} for c in alts]}
        if img:
            return {"type": "photo", "url": img["url"], "w": img.get("width"), "h": img.get("height")}
        return None
    kids = p.get("carousel_media") or []
    items = [i for i in (one(m) for m in (kids or [p])) if i]
    return {"items": items, "caption": ((p.get("caption") or {}).get("text") or ""),
            "owner": ((p.get("user") or {}).get("username") or ""), "music": music_of(p)}


def _ytdlp(url, ydl_params):
    """Let yt-dlp's Instagram extractor do the hard part (tokens, cookies, fallbacks) and keep the raw
    media it found, instead of letting it fail with 'There is no video in this post' on photos."""
    import yt_dlp
    from yt_dlp.extractor.instagram import InstagramIE
    got = {}

    class Capture(InstagramIE):
        def _extract_product(self, product_info, video_id=None, get_comments=True):
            got["p"] = product_info[0] if isinstance(product_info, list) else product_info
            return {"id": video_id or "x", "formats": [{"url": "https://example.invalid/x.mp4"}]}

    with yt_dlp.YoutubeDL({**ydl_params, "skip_download": True}) as y:
        ie = Capture(y)
        try:
            ie.extract(url)
        except Exception as e:
            if "p" not in got:
                raise IGError("login" if "login" in str(e).lower() or "empty media" in str(e).lower() else "private",
                              f"yt-dlp: {str(e)[:250]}")
    if "p" not in got:
        raise IGError("private", "yt-dlp: no media")
    return _items_from_product(got["p"])


def fetch(url, cookie_path=None, ydl_params=None, proxy=None):
    """Cheapest first: anonymous from the server's own IP (free), then anonymous through the paid residential
    proxy (Instagram rate-limits and checkpoints datacenter IPs), then with the Instagram session (through the
    proxy when there is one: a session used from datacenter IPs gets a checkpoint page)."""
    sc = shortcode(url)
    if not sc:
        raise IGError("unsupported", "not a post/reel link")
    proxy = proxy or (ydl_params or {}).get("proxy")
    errs = []

    def done(res):
        res["shortcode"] = sc
        return res

    def ytdlp(tag, params):
        try:
            res = _ytdlp(url, params)
            return res if res["items"] else None
        except IGError as e:
            errs.append(f"yt-dlp {tag}: {e.detail}")
        except Exception as e:
            errs.append(f"yt-dlp {tag}: {repr(e)[:200]}")

    def web(tag, s):
        for fn in (_graphql, _embed):
            try:
                res = fn(s, sc)
                if res["items"]:
                    return res
            except IGError as e:
                errs.append(f"{fn.__name__} {tag}: {e.detail}")
            except Exception as e:
                errs.append(f"{fn.__name__} {tag}: {repr(e)[:150]}")

    base = {k: v for k, v in (ydl_params or {}).items() if k not in ("cookiefile", "proxy")}
    steps = []
    if ydl_params is not None:
        steps.append(lambda: ytdlp("anon", base))
    steps.append(lambda: web("anon", _session()))
    if proxy:
        if ydl_params is not None:
            steps.append(lambda: ytdlp("anon+proxy", {**base, "proxy": proxy}))
        steps.append(lambda: web("anon+proxy", _session(proxy=proxy)))
    if cookie_path:
        s2 = _session(cookie_path, proxy)
        if _logged_in(s2):
            if ydl_params is not None:
                steps.append(lambda: ytdlp("cookies" + ("+proxy" if proxy else ""),
                                           {**base, "cookiefile": ydl_params.get("cookiefile") or cookie_path,
                                            **({"proxy": proxy} if proxy else {})}))
            steps.append(lambda: web("cookies" + ("+proxy" if proxy else ""), s2))
    for step in steps:
        res = step()
        if res:
            return done(res)
    if any("available to everyone" in e for e in errs) or (
            proxy and any("anon+proxy" in e and "empty media response" in e for e in errs)):
        # a clean residential IP still gets nothing without login: the post itself is gated
        raise IGError("ig_restricted", " | ".join(errs))
    key = "login" if any("login" in e or "http 4" in e or "rate-limit" in e for e in errs) else "private"
    raise IGError(key, " | ".join(errs))


def story_target(url):
    """('user', name, story_id|None) | ('highlight', id, story_id|None) | None"""
    m = HIGHLIGHT_RE.search(url or "")
    if m:
        return ("highlight", m.group(1), None)
    m = SHARE_RE.search(url or "")
    if m:   # share links: /s/<base64 "highlight:<id>">?story_media_id=<pk>_<uid>
        import base64
        try:
            raw = base64.urlsafe_b64decode(m.group(1) + "=" * (-len(m.group(1)) % 4)).decode()
        except Exception:
            raw = ""
        if raw.startswith("highlight:"):
            sm = re.search(r"story_media_id=(\d+)", url)
            return ("highlight", raw.split(":", 1)[1], sm and sm.group(1))
        return None
    m = STORY_RE.search(url or "")
    if m:
        return ("user", m.group(1), m.group(2))
    return None


MOBILE_UA = "Instagram 309.1.0.41.113 Android (33/13; 420dpi; 1080x2340; samsung; SM-G991B; o1s; exynos2100; en_US; 541635890)"


def _api(s, path, params=None, mobile=False):
    """Instagram private API with the user's session. mobile=True goes to i.instagram.com as the Android app,
    which Instagram throttles separately from the web endpoint."""
    if mobile:
        h = {"User-Agent": MOBILE_UA, "X-IG-App-ID": "567067343352427", "Accept": "*/*"}
        base = "https://i.instagram.com/api/v1"
    else:
        h = {"X-IG-App-ID": APP_ID, "X-ASBD-ID": "129477", "X-Requested-With": "XMLHttpRequest",
             "Referer": "https://www.instagram.com/", "Accept": "*/*"}
        base = "https://www.instagram.com/api/v1"
    if s.cookies.get("csrftoken"):
        h["X-CSRFToken"] = s.cookies.get("csrftoken")
    r = s.get(f"{base}/{path}", params=params, headers=h, timeout=15)
    if r.status_code in (401, 403) or "login_required" in r.text[:300]:
        raise IGError("story_login", f"{path}: http {r.status_code} {r.text[:120]}")
    if r.status_code == 404:
        raise IGError("story_gone", f"{path}: 404")
    if r.status_code != 200 or not r.text.lstrip().startswith("{"):
        # say what came back instead of JSON: a login page, a checkpoint, or a throttle page
        import re as _re
        title = _re.search(r"<title[^>]*>([^<]{0,80})", r.text or "")
        where = urlparse(r.url).path if r.url else ""
        hint = "login" if "/accounts/login" in where else ("checkpoint" if "challenge" in where or "checkpoint" in where
                                                           else "")
        if hint == "login":
            raise IGError("story_login", f"{path}: redirected to login")
        raise IGError("blocked", f"{path}: http {r.status_code}{' ' + hint if hint else ''}"
                                 f"{' title=' + title.group(1).strip() if title else ''} at {where[:60]}")
    return r.json()


def _uid_fallback(s, username, errs):
    """Account id without users/web_profile_info (the endpoint servers get 429 on): the search endpoints,
    then the profile page itself, which carries the id in its markup."""
    want = username.lower()
    for url, params, mobile in (("https://www.instagram.com/web/search/topsearch/", {"query": username, "context": "user"}, False),
                                ("https://i.instagram.com/api/v1/users/search/", {"q": username, "count": 5}, True)):
        try:
            h = ({"User-Agent": MOBILE_UA, "X-IG-App-ID": "567067343352427"} if mobile else
                 {"X-IG-App-ID": APP_ID, "X-Requested-With": "XMLHttpRequest", "Referer": "https://www.instagram.com/"})
            r = s.get(url, params=params, headers=h, timeout=12)
            if r.status_code == 200 and r.text.lstrip().startswith("{"):
                j = r.json()
                for it in (j.get("users") or []):
                    uu = it.get("user") or it
                    if str(uu.get("username", "")).lower() == want and (uu.get("pk") or uu.get("pk_id") or uu.get("id")):
                        return str(uu.get("pk") or uu.get("pk_id") or uu.get("id"))
            errs.append(f"search {'app' if mobile else 'web'}: http {r.status_code}")
        except Exception as e:
            errs.append(f"search: {repr(e)[:60]}")
    try:
        r = s.get(f"https://www.instagram.com/{username}/", timeout=12, headers={"Referer": "https://www.instagram.com/"})
        m = (re.search(r'"profilePage_(\d+)"', r.text) or re.search(r'"profile_id":"(\d+)"', r.text)
             or re.search(r'"user_id":"(\d+)"', r.text) or re.search(r'"id":"(\d+)","username":"' + re.escape(username) + '"', r.text))
        if m:
            return m.group(1)
        errs.append(f"profile page: http {r.status_code} no id")
    except Exception as e:
        errs.append(f"profile page: {repr(e)[:60]}")
    return None


def fetch_story(url, cookie_path=None, proxy=None, uid_cache=None):
    """Stories and highlights of public accounts. Instagram serves them only to a logged-in session,
    so this needs an instagram.com sessionid in the cookies."""
    t = story_target(url)
    if not t:
        raise IGError("unsupported", "not a story link")
    s = _session(cookie_path, proxy)
    if not _logged_in(s):
        raise IGError("story_login", "no instagram session in cookies")
    kind, ref, sid = t
    owner = ref if kind == "user" else ""
    errs, hiccup = [], False
    if sid:
        # a single story: ask for that media directly (web, then the app endpoint); no username lookup,
        # which Instagram rate-limits hard for servers
        for mobile in (False, True):
            try:
                info = _api(s, f"media/{sid}/info/", mobile=mobile)
                media = info.get("items") or []
                if media:
                    items = []
                    for m in media:
                        items += _items_from_product(m)["items"]
                    owner = owner or ((media[0].get("user") or {}).get("username") or "")
                    return {"items": items, "caption": "", "owner": owner, "story": True}
                msg = str(info.get("message") or "")
                low = msg.lower()
                # "We're sorry, but something went wrong. Please try again." is Instagram's generic hiccup, not a
                # verdict on the story: keep going (app endpoint, then the owner's story tray)
                transient = any(w in low for w in ("something went wrong", "try again", "please wait", "rate"))
                if not transient and any(w in low for w in ("unavailable", "not available", "deleted", "expired",
                                                            "doesn't exist", "does not exist", "not found")):
                    # Instagram said plainly that this story is gone (expired or deleted): no point in more lookups
                    raise IGError("story_gone", f"media {sid}: {msg[:80]}")
                hiccup = hiccup or transient
                errs.append(f"media info {'app' if mobile else 'web'}: no items "
                            f"(status={info.get('status')} msg={msg[:60]} keys={list(info)[:6]})")
            except IGError as e:
                if e.key in ("story_login", "story_gone"):
                    raise
                errs.append(f"{'app' if mobile else 'web'} {e.detail}")
    if kind == "user" and uid_cache and uid_cache.get(ref):
        # we already know this account's id: skip the profile lookup Instagram rate-limits hardest
        reel_id = str(uid_cache.get(ref))
    elif kind == "user" and (uid := _uid_fallback(s, ref, errs)):
        reel_id = uid
        if uid_cache:
            uid_cache.set(ref, uid)
    elif kind == "user":
        u, last = None, None
        for mobile in (False, True):
            try:
                u = (_api(s, "users/web_profile_info/", {"username": ref}, mobile=mobile).get("data") or {}).get("user")
                if u:
                    break
            except IGError as e:
                last = e
                errs.append(f"profile {'app' if mobile else 'web'}: {e.detail}")
        if not u and last:
            raise IGError(last.key, " | ".join(errs))
        if not u:
            raise IGError("story_gone", f"user {ref} not found")
        if u.get("is_private") and not (u.get("followed_by_viewer")):
            raise IGError("private", f"user {ref} is private")
        reel_id = u["id"]
        if uid_cache:
            uid_cache.set(ref, reel_id)
    else:
        reel_id = f"highlight:{ref}"
    try:
        data = _api(s, "feed/reels_media/", {"reel_ids": reel_id})
    except IGError as e:
        errs.append(f"reels web: {e.detail}")
        try:
            data = _api(s, "feed/reels_media/", {"reel_ids": reel_id}, mobile=True)
        except IGError as e2:
            raise IGError(e2.key, " | ".join(errs + [f"reels app: {e2.detail}"]))
    reel = (data.get("reels") or {}).get(reel_id) or next(iter(data.get("reels_media") or []), None) or {}
    media = reel.get("items") or []
    owner = owner or ((reel.get("user") or {}).get("username") or "")
    if sid:
        media = [m for m in media if str(m.get("pk")) == sid or str(m.get("id", "")).split("_")[0] == sid]
    if not media:
        if hiccup:   # Instagram stumbled on the direct lookup: retry on a fresh IP rather than call it gone
            raise IGError("ig_hiccup", " | ".join(errs + [f"{reel_id}: no items with id {sid}"]))
        raise IGError("story_gone", f"{reel_id}: no items{' with id ' + sid if sid else ''}")
    items = []
    for m in media:
        items += _items_from_product(m)["items"]
    return {"items": items, "caption": "", "owner": owner, "story": True}


MEDIA_HOSTS = ("cdninstagram.com", "fbcdn.net", "instagram.com")


def media_host_ok(u):
    """Only Instagram's own CDN: a parsed answer can never make the bot fetch or forward anything else."""
    from urllib.parse import urlparse
    try:
        p = urlparse(u)
        h = (p.hostname or "").lower()
        return p.scheme == "https" and any(h == d or h.endswith("." + d) for d in MEDIA_HOSTS)
    except Exception:
        return False


def remote_size(u, proxy=None):
    """Content-Length of a CDN file (HEAD, direct first), or None."""
    for px in ([None, proxy] if proxy else [None]):
        try:
            r = requests.head(u, timeout=10, allow_redirects=True, proxies={"http": px, "https": px} if px else None,
                              headers={"User-Agent": UA, "Referer": "https://www.instagram.com/"})
            if r.ok and r.headers.get("Content-Length"):
                return int(r.headers["Content-Length"])
        except Exception:
            pass
    return None


def pick_fitting(item, limit, proxy=None):
    """Largest offered quality that fits `limit` bytes; the item itself if nothing is known."""
    alts = [a for a in (item.get("alts") or []) if media_host_ok(a["url"])]
    if len(alts) < 2:
        return item
    for a in alts:
        n = remote_size(a["url"], proxy)
        if n is not None and n <= limit:
            return {**item, **a, "size": n}
    n = remote_size(alts[-1]["url"], proxy)
    return {**item, **alts[-1], "size": n}   # nothing fits: the smallest one, sent in parts


def download(item, path, max_bytes, proxy=None):
    """Stream one media file to path; returns size. Raises IGError('too_big').
    The CDN is tried directly (free); the residential proxy only if the CDN refuses the server."""
    if not media_host_ok(item.get("url", "")):
        raise IGError("fail", f"refused media host: {str(item.get('url'))[:80]}")
    last = None
    for px in ([None, proxy] if proxy else [None]):
        try:
            with requests.get(item["url"], stream=True, timeout=30, proxies={"http": px, "https": px} if px else None,
                              headers={"User-Agent": UA, "Referer": "https://www.instagram.com/"}) as r:
                r.raise_for_status()
                n = 0
                with open(path, "wb") as f:
                    for chunk in r.iter_content(1 << 16):
                        n += len(chunk)
                        if n > max_bytes:
                            raise IGError("too_big", f"{n} bytes")
                        f.write(chunk)
            return n
        except IGError:
            raise
        except Exception as e:
            last = e
    raise last
