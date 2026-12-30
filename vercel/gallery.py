"""Posts beyond Instagram: photos, albums and videos from X, Threads, TikTok photo posts, Pinterest, VK, Reddit,
Tumblr, Bluesky, Imgur… Used when yt-dlp finds no video (or first, for X, where the fxtwitter API also sees
sensitive posts). Every media URL must come from that site's own CDN: a parsed answer can never make the bot
fetch or forward something else."""
import json, re
from urllib.parse import urlparse
import requests

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
CDN = {
    "x": ("twimg.com",),
    "th": ("cdninstagram.com", "fbcdn.net"),
    "tt": ("tiktokcdn.com", "tiktokcdn-us.com", "tiktokcdn-eu.com", "tiktokv.com", "ibyteimg.com", "muscdn.com", "byteoversea.com", "tiktok.com"),
    "pin": ("pinimg.com",),
    "vk": ("userapi.com", "vkuserphoto.ru", "vkuservideo.net", "vk.me", "vkuseraudio.net", "vk-cdn.net", "mycdn.me", "okcdn.ru"),
    "ok": ("mycdn.me", "okcdn.ru", "ok.ru"),
    "fb": ("fbcdn.net",),
    "rd": ("redd.it", "redditmedia.com", "redditstatic.com", "imgur.com"),
    "tb": ("tumblr.com",),
    "bs": ("bsky.app", "bsky.network", "cdn.bsky.app"),
    "im": ("imgur.com",),
}
KINDS = set(CDN)            # sites whose posts can be photos / albums
FIRST = {"x", "th"}          # try these before yt-dlp (it cannot read photo posts or Threads at all)
IMG = re.compile(r"\.(jpe?g|png|webp|gif)(\?|$)", re.I)
VID = re.compile(r"\.(mp4|mov|m4v|webm)(\?|$)", re.I)


class GalleryError(Exception):
    def __init__(self, key, detail=""):
        super().__init__(detail); self.key = key; self.detail = detail


def host_ok(u, kind):
    try:
        p = urlparse(u); h = (p.hostname or "").lower()
        return p.scheme == "https" and any(h == d or h.endswith("." + d) for d in CDN.get(kind, ()))
    except Exception:
        return False


def _px(proxy):
    return {"http": proxy, "https": proxy} if proxy else None


def _fx(url, proxy):
    """X via api.fxtwitter.com: text, photos, videos (also posts marked sensitive)."""
    m = re.search(r"/([A-Za-z0-9_]{1,30})/status/(\d+)", url)
    if not m:
        return None
    r = requests.get(f"https://api.fxtwitter.com/{m.group(1)}/status/{m.group(2)}", headers={"User-Agent": UA}, timeout=15, proxies=_px(proxy))
    d = r.json() if r.ok else {}
    if d.get("code") == 404:
        raise GalleryError("private", "fxtwitter: post not found")
    tw = d.get("tweet") or {}
    media = tw.get("media") or {}
    items = []
    for it in media.get("all") or (media.get("photos") or []) + (media.get("videos") or []):
        t = it.get("type")
        if t == "photo":
            items.append({"type": "photo", "url": it.get("url")})
        elif t in ("video", "gif"):
            items.append({"type": "video", "url": it.get("url"), "thumb": it.get("thumbnail_url")})
    if not items and tw.get("quote"):
        q = tw["quote"].get("media") or {}
        for it in q.get("all") or []:
            items.append({"type": "photo" if it.get("type") == "photo" else "video", "url": it.get("url")})
    return {"items": items, "caption": (tw.get("text") or "")[:300], "owner": (tw.get("author") or {}).get("screen_name")}


CRAWLER = "facebookexternalhit/1.1 (+http://www.facebook.com/externalhit_uatext.php)"


def _embedded(html):
    """Instagram-family pages (Threads) embed the post as JSON: video_versions / image_versions2 candidates."""
    items = []
    for m in re.finditer(r'"video_versions":\[\{[^\]]*?"url":"([^"]+)"', html):
        items.append({"type": "video", "url": m.group(1).encode().decode("unicode_escape").replace("\\/", "/")})
    if not items:
        for m in re.finditer(r'"image_versions2":\{"candidates":\[\{[^\]]*?"url":"([^"]+)"', html):
            items.append({"type": "photo", "url": m.group(1).encode().decode("unicode_escape").replace("\\/", "/")})
    return [i for i in items if "rsrc.php" not in i["url"]]


def _og(url, kind, proxy):
    """Any public page: embedded post JSON, else Open Graph / Twitter-card media (Threads, Pinterest, VK posts…)."""
    r = requests.get(url, headers={"User-Agent": CRAWLER if kind == "th" else UA, "Accept-Language": "en"}, timeout=15,
                     proxies=_px(proxy), allow_redirects=True)
    if not r.ok:
        return None
    html = r.text
    emb = _embedded(html) if kind == "th" else []
    def meta(prop):
        return [m.group(1) for m in re.finditer(r'<meta[^>]+(?:property|name)=["\']' + re.escape(prop) + r'["\'][^>]+content=["\']([^"\']+)', html)] + \
               [m.group(1) for m in re.finditer(r'<meta[^>]+content=["\']([^"\']+)["\'][^>]+(?:property|name)=["\']' + re.escape(prop) + r'["\']', html)]
    items = emb or [{"type": "video", "url": u} for u in meta("og:video:secure_url") + meta("og:video") if u.startswith("https")]
    if not items:
        items = [{"type": "photo", "url": u.replace("&amp;", "&")} for u in meta("og:image") + meta("twitter:image")
                 if u.startswith("https") and "rsrc.php" not in u]
    cap = (meta("og:description") or meta("og:title") or [""])[0]
    return {"items": items, "caption": cap.replace("&amp;", "&").replace("&#39;", "'").replace("&quot;", '"')[:300]}


def _gdl(url, proxy, cookies=None):
    """gallery-dl, in-process, in "collect URLs" mode: albums on Reddit, Tumblr, Bluesky, Imgur, VK, TikTok photos…"""
    from gallery_dl import config, job
    config.clear()
    config.set(("extractor",), "image-range", "1-10")
    config.set(("extractor",), "timeout", 20)
    config.set(("extractor",), "videos", True)
    if proxy:
        config.set(("extractor",), "proxy", proxy)
    if cookies:
        config.set(("extractor",), "cookies", cookies)

    class Collect(job.UrlJob):
        def __init__(self, u):
            super().__init__(u); self.found = []

        def handle_url(self, u, kwdict=None):
            self.found.append(u)

    j = Collect(url)
    j.run()
    items = [{"type": "video" if VID.search(u) else "photo", "url": u} for u in j.found if u.startswith("https://")]
    return {"items": items, "caption": ""}


def fetch(url, kind, proxy=None, cookies=None):
    """{'items': [{'type': 'photo'|'video', 'url'}], 'caption'} with only CDN-hosted media, up to 10."""
    tried = []
    order = {"x": [_fx, _gdl], "th": [_og]}.get(kind, [_gdl, _og])
    for fn in order:
        try:
            res = fn(url, proxy, cookies) if fn is _gdl else fn(url, proxy) if fn is _fx else fn(url, kind, proxy)
        except GalleryError:
            raise
        except Exception as e:
            tried.append(f"{fn.__name__}: {repr(e)[:120]}")
            continue
        if res and res.get("items"):
            seen, items = set(), []
            for it in res["items"]:
                u = it.get("url") or ""
                if u in seen or not host_ok(u, kind):
                    continue
                seen.add(u); items.append(it)
            if items:
                res["items"] = items[:10]
                return res
            tried.append(f"{fn.__name__}: media outside the site's CDN")
        else:
            tried.append(f"{fn.__name__}: nothing")
    raise GalleryError("no_media", "; ".join(tried)[:400])


def download(item, path, max_bytes, kind, proxy=None):
    if not host_ok(item.get("url", ""), kind):
        raise GalleryError("fail", "refused media host")
    last = None
    for px in ([None, proxy] if proxy else [None]):
        try:
            with requests.get(item["url"], stream=True, timeout=30, proxies=_px(px), headers={"User-Agent": UA}) as r:
                r.raise_for_status()
                n = 0
                with open(path, "wb") as f:
                    for chunk in r.iter_content(1 << 16):
                        n += len(chunk)
                        if n > max_bytes:
                            raise GalleryError("too_big", f"{n} bytes")
                        f.write(chunk)
            return n
        except GalleryError:
            raise
        except Exception as e:
            last = e
    raise last
