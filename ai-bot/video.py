"""Scripted videos: the model writes a scene list, this renders it frame by frame (Pillow) and encodes H.264 (ffmpeg).

spec = {"format": "9:16"|"16:9"|"1:1", "accent": "#7c5cff",
        "scenes": [{"title": "...", "text": "...", "bg": "#101020" | ["#1a1040", "#0a0a14"],
                    "image": <PIL.Image or None>, "duration": 3.5, "anim": "fade|slide|zoom|type"}]}
"""
import io, os, subprocess
from PIL import Image, ImageDraw, ImageFont, ImageFilter

FONTS = os.path.join(os.path.dirname(__file__), "fonts")
FPS = 30
SIZES = {"9:16": (720, 1280), "16:9": (1280, 720), "1:1": (1080, 1080)}
XF = 0.45   # crossfade seconds


def font(bold, size):
    return ImageFont.truetype(os.path.join(FONTS, "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"), size)


def hexrgb(h, default=(16, 16, 28)):
    try:
        h = str(h).lstrip("#")
        if len(h) == 3:
            h = "".join(c * 2 for c in h)
        return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))
    except Exception:
        return default


def wrap(draw, text, f, width):
    out = []
    for para in (text or "").split("\n"):
        line = ""
        for w in para.split():
            t = (line + " " + w).strip()
            if draw.textlength(t, font=f) <= width or not line:
                line = t
            else:
                out.append(line); line = w
        out.append(line)
    return [l for l in out if l is not None]


def gradient(W, H, c1, c2):
    top, bot = Image.new("RGB", (1, 2)), None
    top.putpixel((0, 0), c1); top.putpixel((0, 1), c2)
    g = top.resize((W, H), Image.BILINEAR)
    # soft glow so flat colours don't look cheap
    glow = Image.new("RGB", (W, H), (0, 0, 0))
    d = ImageDraw.Draw(glow)
    r = int(min(W, H) * 0.55)
    d.ellipse((W * 0.65 - r, H * 0.2 - r, W * 0.65 + r, H * 0.2 + r), fill=tuple(min(255, int(c * 1.6) + 18) for c in c1))
    glow = glow.filter(ImageFilter.GaussianBlur(r * 0.45))
    return Image.blend(g, Image.composite(glow, g, glow.convert("L")), 0.45)


def text_layer(W, H, title, text, accent):
    L = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(L)
    m = int(W * 0.08)
    tw = W - 2 * m
    ts = int(min(W, H) * (0.085 if len(title or "") < 40 else 0.065))
    bs = int(min(W, H) * 0.042)
    tf, bf = font(True, ts), font(False, bs)
    tl = wrap(d, title, tf, tw) if title else []
    bl = wrap(d, text, bf, tw) if text else []
    th = len(tl) * int(ts * 1.18)
    bh = len(bl) * int(bs * 1.45)
    gap = int(bs * 1.1) if tl and bl else 0
    y = (H - (th + gap + bh)) // 2
    if tl:
        d.rounded_rectangle((m, y - int(ts * 0.45), m + int(W * 0.12), y - int(ts * 0.3)), radius=4, fill=accent + (255,))
    for l in tl:
        d.text((m + 3, y + 3), l, font=tf, fill=(0, 0, 0, 120))
        d.text((m, y), l, font=tf, fill=(255, 255, 255, 255)); y += int(ts * 1.18)
    y += gap
    for l in bl:
        d.text((m, y), l, font=bf, fill=(225, 225, 238, 255)); y += int(bs * 1.45)
    return L


def ease(x):
    x = max(0.0, min(1.0, x))
    return 1 - (1 - x) ** 3


def prepare(spec):
    W, H = SIZES.get(spec.get("format"), SIZES["9:16"])
    accent = hexrgb(spec.get("accent") or "#7c5cff", (124, 92, 255))
    out = []
    for s in (spec.get("scenes") or [])[:20]:
        dur = max(1.5, min(10.0, float(s.get("duration") or 3.5)))
        bg = s.get("bg")
        img = s.get("image")
        if img is not None:
            img = img.convert("RGB")
            k = max(W / img.width, H / img.height) * 1.12
            img = img.resize((int(img.width * k) + 1, int(img.height * k) + 1), Image.LANCZOS)
            base = None
        else:
            c1, c2 = (bg if isinstance(bg, list) and len(bg) >= 2 else [bg or "#1a1440", "#07070d"])[:2]
            base = gradient(W, H, hexrgb(c1), hexrgb(c2, (7, 7, 13)))
        out.append({"dur": dur, "img": img, "base": base, "anim": s.get("anim") or "slide",
                    "txt": text_layer(W, H, s.get("title"), s.get("text"), accent)})
    return W, H, out


def frame(sc, t, W, H):
    p = t / sc["dur"]
    if sc["img"] is not None:
        im = sc["img"]
        z = 1.0 + 0.10 * p                     # slow Ken Burns push-in
        cw, ch = int(W * 1.12 / z), int(H * 1.12 / z)
        cw, ch = min(cw, im.width), min(ch, im.height)
        x = int((im.width - cw) * (0.3 + 0.4 * p)); y = (im.height - ch) // 2
        bg = im.crop((x, y, x + cw, y + ch)).resize((W, H), Image.BILINEAR)
        shade = Image.new("RGB", (W, H), (0, 0, 0))
        bg = Image.blend(bg, shade, 0.42)
    else:
        bg = sc["base"].copy()
    a = ease(t / 0.7)
    L = sc["txt"]
    anim = sc["anim"]
    if anim == "zoom":
        k = 0.92 + 0.08 * a
        L2 = L.resize((int(W * k), int(H * k)), Image.BILINEAR)
        lay = Image.new("RGBA", (W, H), (0, 0, 0, 0)); lay.paste(L2, ((W - L2.width) // 2, (H - L2.height) // 2))
        L = lay
    elif anim == "type":
        L = L.crop((0, 0, max(1, int(W * ease(t / 1.2))), H)); lay = Image.new("RGBA", (W, H), (0, 0, 0, 0)); lay.paste(L, (0, 0)); L = lay
    elif anim == "slide":
        lay = Image.new("RGBA", (W, H), (0, 0, 0, 0)); lay.paste(L, (0, int((1 - a) * H * 0.06))); L = lay
    if anim != "type" and a < 1:
        r, g, b, al = L.split(); al = al.point(lambda v: int(v * a)); L = Image.merge("RGBA", (r, g, b, al))
    bg = bg.convert("RGBA"); bg.alpha_composite(L)
    return bg.convert("RGB")


def render(spec, path):
    """Write an MP4 to path; returns its duration in seconds."""
    import imageio_ffmpeg
    W, H, scenes = prepare(spec)
    if not scenes:
        raise ValueError("no scenes")
    ff = imageio_ffmpeg.get_ffmpeg_exe()
    cmd = [ff, "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
           "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-pix_fmt", "yuv420p", "-movflags", "+faststart", path]
    pr = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    total = 0.0
    try:
        for i, sc in enumerate(scenes):
            n = int(sc["dur"] * FPS)
            nxt = scenes[i + 1] if i + 1 < len(scenes) else None
            for f in range(n):
                t = f / FPS
                im = frame(sc, t, W, H)
                left = sc["dur"] - t
                if nxt is not None and left < XF:      # crossfade into the next scene's first frame
                    im = Image.blend(im, frame(nxt, 0.0, W, H), 1 - left / XF)
                if nxt is None and left < 0.5:         # fade out at the very end
                    im = Image.blend(im, Image.new("RGB", (W, H), (0, 0, 0)), 1 - left / 0.5)
                pr.stdin.write(im.tobytes())
            total += sc["dur"]
    finally:
        pr.stdin.close(); pr.wait(timeout=120)
    if pr.returncode != 0:
        raise RuntimeError("ffmpeg failed")
    return total, W, H
