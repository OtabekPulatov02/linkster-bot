"""Free model providers behind one call, with fallback when one is rate-limited or down.

Text/tools: Gemini → Groq → OpenRouter (free) → Cloudflare Workers AI.  Vision: Gemini (others get the text only).
Voice: Groq Whisper → Cloudflare Whisper.  Images: Cloudflare FLUX → Pollinations.
Every key comes from env (set in Vercel), never from code.
"""
import base64, io, json, os, time, urllib.parse
import requests

E = os.environ.get
CF_ACC = lambda: E("CLOUDFLARE_ACCOUNT_ID", "")


def providers():
    out = []
    if E("GEMINI_API_KEY"):
        out.append(dict(name="gemini", url="https://generativelanguage.googleapis.com/v1beta/openai/chat/completions",
                        key=E("GEMINI_API_KEY"), model=E("GEMINI_MODEL", "gemini-flash-latest"), vision=True))
        out.append(dict(name="gemini-lite", url="https://generativelanguage.googleapis.com/v1beta/openai/chat/completions",
                        key=E("GEMINI_API_KEY"), model=E("GEMINI_MODEL_2", "gemini-flash-lite-latest"), vision=True))
    if E("GROQ_API_KEY"):
        out.append(dict(name="groq", url="https://api.groq.com/openai/v1/chat/completions",
                        key=E("GROQ_API_KEY"), model=E("GROQ_MODEL", "openai/gpt-oss-120b"), vision=False))
    if E("OPENROUTER_API_KEY"):
        out.append(dict(name="openrouter", url="https://openrouter.ai/api/v1/chat/completions",
                        key=E("OPENROUTER_API_KEY"), model=E("OPENROUTER_MODEL", "openrouter/free"), vision=False))
    if E("CLOUDFLARE_API_TOKEN") and CF_ACC():
        out.append(dict(name="cloudflare", url=f"https://api.cloudflare.com/client/v4/accounts/{CF_ACC()}/ai/v1/chat/completions",
                        key=E("CLOUDFLARE_API_TOKEN"), model=E("CF_MODEL", "@cf/meta/llama-3.3-70b-instruct-fp8-fast"), vision=False))
    return out


class AIError(Exception):
    pass


def _textonly(messages):
    out = []
    for m in messages:
        c = m.get("content")
        if isinstance(c, list):
            parts = [p.get("text", "") for p in c if p.get("type") == "text"]
            if any(p.get("type") == "image_url" for p in c):
                parts.append("[the user attached an image; this model can't see it — say so briefly if it matters]")
            m = {**m, "content": "\n".join(parts)}
        out.append(m)
    return out


def chat(messages, tools=None, max_tokens=4096, deadline=None):
    """-> (message dict with content/tool_calls, provider name)."""
    errs = []
    has_img = any(isinstance(m.get("content"), list) for m in messages)
    for p in providers():
        if deadline and time.time() > deadline:
            break
        msgs = messages if p["vision"] else _textonly(messages)
        body = {"model": p["model"], "messages": msgs, "max_tokens": max_tokens, "temperature": 0.7}
        if tools:
            body["tools"] = tools; body["tool_choice"] = "auto"
        try:
            r = requests.post(p["url"], json=body, timeout=90,
                              headers={"Authorization": "Bearer " + p["key"], "Content-Type": "application/json"})
            if r.status_code != 200:
                errs.append(f"{p['name']} {r.status_code} {r.text[:160]}"); continue
            msg = (r.json().get("choices") or [{}])[0].get("message") or {}
            if not (msg.get("content") or msg.get("tool_calls")):
                errs.append(f"{p['name']} empty"); continue
            if has_img and not p["vision"]:
                msg["_novision"] = True
            return msg, p["name"]
        except Exception as e:
            errs.append(f"{p['name']} {repr(e)[:120]}")
    raise AIError(" | ".join(errs) or "no providers configured")


# ---------- voice ----------
def transcribe(data, filename="voice.ogg"):
    errs = []
    if E("GROQ_API_KEY"):
        try:
            r = requests.post("https://api.groq.com/openai/v1/audio/transcriptions", timeout=60,
                              headers={"Authorization": "Bearer " + E("GROQ_API_KEY")},
                              files={"file": (filename, data)}, data={"model": "whisper-large-v3-turbo"})
            if r.status_code == 200:
                return (r.json().get("text") or "").strip()
            errs.append(f"groq {r.status_code}")
        except Exception as e:
            errs.append(repr(e)[:80])
    if E("CLOUDFLARE_API_TOKEN") and CF_ACC():
        try:
            r = requests.post(f"https://api.cloudflare.com/client/v4/accounts/{CF_ACC()}/ai/run/@cf/openai/whisper-large-v3-turbo",
                              timeout=60, headers={"Authorization": "Bearer " + E("CLOUDFLARE_API_TOKEN")},
                              json={"audio": base64.b64encode(data).decode()})
            if r.status_code == 200:
                return ((r.json().get("result") or {}).get("text") or "").strip()
            errs.append(f"cf {r.status_code}")
        except Exception as e:
            errs.append(repr(e)[:80])
    raise AIError("transcribe: " + " | ".join(errs or ["no providers"]))


# ---------- images ----------
DIMS = {"1:1": (1024, 1024), "16:9": (1344, 768), "9:16": (768, 1344), "4:3": (1152, 864), "3:4": (864, 1152)}


def _crop(img_bytes, aspect):
    from PIL import Image
    im = Image.open(io.BytesIO(img_bytes)).convert("RGB")
    W, H = DIMS.get(aspect, DIMS["1:1"])
    k = max(W / im.width, H / im.height)
    im = im.resize((int(im.width * k) + 1, int(im.height * k) + 1), Image.LANCZOS)
    x, y = (im.width - W) // 2, (im.height - H) // 2
    im = im.crop((x, y, x + W, y + H))
    b = io.BytesIO(); im.save(b, "JPEG", quality=92); return b.getvalue()


def image(prompt, aspect="1:1", seed=None):
    """-> JPEG/PNG bytes."""
    errs = []
    W, H = DIMS.get(aspect, DIMS["1:1"])
    order = ["cf", "pol"] if aspect == "1:1" else ["pol", "cf"]
    for src in order:
        try:
            if src == "cf" and E("CLOUDFLARE_API_TOKEN") and CF_ACC():
                r = requests.post(f"https://api.cloudflare.com/client/v4/accounts/{CF_ACC()}/ai/run/@cf/black-forest-labs/flux-1-schnell",
                                  timeout=60, headers={"Authorization": "Bearer " + E("CLOUDFLARE_API_TOKEN")},
                                  json={"prompt": prompt[:2000], "steps": 6, **({"seed": seed} if seed else {})})
                if r.status_code == 200 and (r.json().get("result") or {}).get("image"):
                    raw = base64.b64decode(r.json()["result"]["image"])
                    return raw if aspect == "1:1" else _crop(raw, aspect)
                errs.append(f"cf {r.status_code} {r.text[:100]}")
            elif src == "pol":
                q = urllib.parse.quote(prompt[:1500])
                params = {"width": W, "height": H, "nologo": "true", "model": "flux", "seed": seed or int(time.time()) % 100000}
                if E("POLLINATIONS_TOKEN"):
                    params["token"] = E("POLLINATIONS_TOKEN")
                r = requests.get(f"https://image.pollinations.ai/prompt/{q}", params=params, timeout=75)
                if r.status_code == 200 and r.headers.get("content-type", "").startswith("image/") and len(r.content) > 5000:
                    return r.content
                errs.append(f"pollinations {r.status_code}")
        except Exception as e:
            errs.append(f"{src} {repr(e)[:100]}")
    raise AIError("image: " + " | ".join(errs or ["no providers"]))
