import io
import os
import random
import shutil
import subprocess
from pathlib import Path
import httpx
from PIL import Image, ImageDraw, ImageFont, ImageFilter

FONT_DIR = Path(__file__).parent / "fonts"
FONTS = {
    "bold_condensed": ["Anton-Regular.ttf", "BebasNeue-Regular.ttf"],
    "script": ["Pacifico-Regular.ttf", "Lobster-Regular.ttf"],
    "retro": ["Righteous-Regular.ttf"],
    "slab": ["AlfaSlabOne-Regular.ttf"],
    "display_serif": ["AbrilFatface-Regular.ttf"],
}
FONT_LICENSE = "Tüm fontlar SIL Open Font License 1.1 (ticari kullanım serbest) — Google Fonts."
DATA_DIR = Path(os.environ["DATA_DIR"])


def font_path(style: str, seed: int = 0) -> Path:
    opts = FONTS.get(style) or FONTS["bold_condensed"]
    return FONT_DIR / opts[seed % len(opts)]


def hex_rgb(h: str, fallback=(30, 30, 30)):
    try:
        h = h.lstrip("#")
        return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))
    except Exception:
        return fallback


def luminance(rgb):
    return (0.2126 * rgb[0] + 0.7152 * rgb[1] + 0.0722 * rgb[2]) / 255


def _wrap(text: str, max_lines=3):
    words = text.split()
    if len(words) <= 3:
        return [text]
    per = max(1, round(len(words) / min(max_lines, max(1, len(words) // 2))))
    return [" ".join(words[i:i + per]) for i in range(0, len(words), per)][:max_lines + 1]


def _fit(draw, lines, fpath, box_w, box_h, spacing=0.18):
    lo, hi = 8, 1200
    best = None
    while lo <= hi:
        mid = (lo + hi) // 2
        f = ImageFont.truetype(str(fpath), mid)
        widths, heights = zip(*[(draw.textbbox((0, 0), ln, font=f)[2:]) for ln in lines])
        total_h = sum(heights) + int(mid * spacing) * (len(lines) - 1)
        if max(widths) <= box_w and total_h <= box_h:
            best = (f, mid, total_h)
            lo = mid + 1
        else:
            hi = mid - 1
    return best


def _heart(d, cx, cy, s, fill):
    d.ellipse([cx - s, cy - s * 0.6, cx, cy + s * 0.4], fill=fill)
    d.ellipse([cx, cy - s * 0.6, cx + s, cy + s * 0.4], fill=fill)
    d.polygon([(cx - s * 0.97, cy), (cx + s * 0.97, cy), (cx, cy + s * 1.1)], fill=fill)


def _star(d, cx, cy, s, fill):
    import math
    pts = []
    for i in range(10):
        r = s if i % 2 == 0 else s * 0.45
        a = math.pi / 2 + i * math.pi / 5
        pts.append((cx + r * math.cos(a), cy - r * math.sin(a)))
    d.polygon(pts, fill=fill)


def _motif(d, motif, cx, y, w, s, color):
    if motif == "hearts":
        for i, dx in enumerate((-1, 0, 1)):
            _heart(d, cx + dx * s * 2.6, y, s * (1.2 if dx == 0 else 0.8), color)
    elif motif == "stars":
        for dx in (-1, 0, 1):
            _star(d, cx + dx * s * 2.6, y, s * (1.2 if dx == 0 else 0.8), color)
    elif motif == "pickleball":
        d.ellipse([cx - s * 1.4, y - s * 1.4, cx + s * 1.4, y + s * 1.4], fill=color)
        for ox, oy in ((-0.5, -0.4), (0.45, -0.5), (0, 0.4), (-0.6, 0.55), (0.6, 0.4)):
            r = s * 0.22
            d.ellipse([cx + ox * s - r, y + oy * s - r, cx + ox * s + r, y + oy * s + r], fill=(0, 0, 0, 0))
    elif motif == "lines":
        lw = max(4, int(s * 0.25))
        d.line([cx - w * 0.4, y, cx - s * 1.5, y], fill=color, width=lw)
        d.line([cx + s * 1.5, y, cx + w * 0.4, y], fill=color, width=lw)
        _star(d, cx, y, s * 0.8, color)
    elif motif == "dots":
        for dx in range(-3, 4):
            r = s * 0.35
            d.ellipse([cx + dx * s * 1.4 - r, y - r, cx + dx * s * 1.4 + r, y + r], fill=color)


def render_print(concept: dict, W: int, H: int, product_type: str, seed: int = 0) -> Image.Image:
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    pal = concept.get("palette") or {}
    text_c = hex_rgb(pal.get("text", "#1d1d1f"))
    if product_type == "mug" and luminance(text_c) > 0.75:
        text_c = tuple(int(c * 0.35) for c in text_c)
    accent = hex_rgb(pal.get("accent", "#d62839"))
    both = product_type == "mug" and concept.get("layout", "both_sides") == "both_sides"
    panels = [W * 0.25, W * 0.75] if both else [W * 0.5]
    panel_w = W * (0.40 if both else 0.80)
    box_h = H * 0.64
    lines = _wrap(concept.get("quote", "").strip() or "Hello")
    fpath = font_path(concept.get("font_style", "bold_condensed"), seed)
    fit = _fit(d, lines, fpath, panel_w * 0.92, box_h * 0.80)
    if not fit:
        raise ValueError("Metin baskı alanına sığmıyor")
    f, size, total_h = fit
    sub = (concept.get("subtext") or "").strip()
    sub_f = ImageFont.truetype(str(font_path("retro")), max(12, int(size * 0.34))) if sub else None
    motif_s = size * 0.28
    block_h = total_h + (sub_f.size * 1.6 if sub else 0) + motif_s * 3.2
    for cx in panels:
        y = (H - block_h) / 2 + motif_s * 1.4
        _motif(d, concept.get("motif", "none"), cx, y, panel_w, motif_s, accent)
        y += motif_s * 2.2
        for ln in lines:
            bb = d.textbbox((0, 0), ln, font=f)
            d.text((cx - (bb[2] - bb[0]) / 2 - bb[0], y - bb[1]), ln, font=f, fill=text_c)
            y += (bb[3] - bb[1]) + int(size * 0.18)
        if sub:
            bb = d.textbbox((0, 0), sub, font=sub_f)
            d.text((cx - (bb[2] - bb[0]) / 2 - bb[0], y + sub_f.size * 0.4 - bb[1]), sub, font=sub_f, fill=accent)
    return img


def validate_print(img: Image.Image, W: int, H: int, product_type: str) -> list[dict]:
    checks = []
    checks.append({"name": "Piksel ölçüsü", "ok": img.size == (W, H), "detail": f"{img.size[0]}×{img.size[1]} / gerekli {W}×{H}"})
    bbox = img.getchannel("A").getbbox()
    checks.append({"name": "Boş olmayan tasarım", "ok": bbox is not None, "detail": str(bbox)})
    if bbox:
        mx, my = W * 0.03, H * 0.04
        inside = bbox[0] >= mx and bbox[1] >= my and bbox[2] <= W - mx and bbox[3] <= H - my
        checks.append({"name": "Güvenli alan / taşma", "ok": inside, "detail": f"kenar boşluğu ≥ %3 yatay, %4 dikey"})
        if product_type == "mug":
            seam = img.crop((0, 0, int(W * 0.03), H)).getchannel("A").getbbox() or img.crop((int(W * 0.97), 0, W, H)).getchannel("A").getbbox()
            checks.append({"name": "Kupa sap/dikiş bölgesi boş", "ok": seam is None, "detail": "sarma alanının kenarları sap bölgesidir"})
    checks.append({"name": "Şeffaf arka plan", "ok": img.mode == "RGBA", "detail": img.mode})
    return checks


def validate_upload(img: Image.Image, W: int, H: int) -> dict:
    ok = img.size[0] >= W and img.size[1] >= H
    return {"ok": ok, "detail": f"Yüklenen {img.size[0]}×{img.size[1]}, gerekli en az {W}×{H}. DPI metadata değiştirmek çözünürlüğü artırmaz."}


def item_dir(job_id: int, idx: int) -> Path:
    p = DATA_DIR / "products" / f"job{job_id}_item{idx:03d}"
    p.mkdir(parents=True, exist_ok=True)
    return p


def fetch_image(url: str) -> Image.Image:
    r = httpx.get(url, timeout=60, follow_redirects=True)
    r.raise_for_status()
    return Image.open(io.BytesIO(r.content)).convert("RGBA")


def cutout(img: Image.Image) -> Image.Image:
    """Remove the flat studio background around the real mockup without touching the product."""
    im = img.copy()
    w, h = im.size
    for xy in ((0, 0), (w - 1, 0), (0, h - 1), (w - 1, h - 1)):
        ImageDraw.floodfill(im, xy, (0, 0, 0, 0), thresh=22)
    return im


def _gradient(size, top, bottom):
    w, h = size
    base = Image.new("RGB", size, top)
    d = ImageDraw.Draw(base)
    for y in range(h):
        t = y / h
        d.line([(0, y), (w, y)], fill=tuple(int(top[i] + (bottom[i] - top[i]) * t) for i in range(3)))
    return base


def _soft(rgb, k=0.82):
    return tuple(int(c + (255 - c) * k) for c in rgb)


def _place(canvas: Image.Image, product: Image.Image, box_h: float, cy: float, shadow=True):
    W, H = canvas.size
    p = product.copy()
    bb = p.getchannel("A").getbbox()
    if bb:
        p = p.crop(bb)
    p.thumbnail((int(W * 0.86), int(H * box_h)))
    x, y = (W - p.size[0]) // 2, int(H * cy - p.size[1] / 2)
    if shadow:
        sh = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
        sd = ImageDraw.Draw(sh)
        sd.ellipse([x + p.size[0] * 0.12, y + p.size[1] * 0.9, x + p.size[0] * 0.88, y + p.size[1] * 1.02], fill=(0, 0, 0, 90))
        canvas.alpha_composite(sh.filter(ImageFilter.GaussianBlur(W // 60)))
    canvas.alpha_composite(p, (x, y))


def _headline(canvas, text, y, size, color, style="retro"):
    if not text:
        return
    d = ImageDraw.Draw(canvas)
    W = canvas.size[0]
    f = ImageFont.truetype(str(font_path(style)), size)
    while d.textbbox((0, 0), text, font=f)[2] > W * 0.88 and size > 20:
        size -= 4
        f = ImageFont.truetype(str(font_path(style)), size)
    bb = d.textbbox((0, 0), text, font=f)
    d.text(((W - bb[2]) / 2, y), text, font=f, fill=color)


def cover_image(mockup: Image.Image, concept: dict, out: Path):
    pal = concept.get("palette") or {}
    acc = hex_rgb(pal.get("accent", "#d62839"))
    c = _gradient((2000, 2000), _soft(acc, 0.9), _soft(acc, 0.7)).convert("RGBA")
    d = ImageDraw.Draw(c)
    d.ellipse([300, 260, 1700, 1660], fill=_soft(acc, 0.95) + (255,))
    _place(c, cutout(mockup), 0.74, 0.54)
    _headline(c, concept.get("cover_badge", ""), 70, 110, hex_rgb(pal.get("text", "#1d1d1f")))
    c.convert("RGB").save(out, "JPEG", quality=92)


def lifestyle_image(mockup: Image.Image, concept: dict, out: Path, seed: int = 0):
    rnd = random.Random(seed)
    pal = concept.get("palette") or {}
    acc = hex_rgb(pal.get("accent", "#d62839"))
    wall = _soft(hex_rgb(pal.get("background_hint", "#f3e9dc")), 0.55)
    c = _gradient((2000, 2000), wall, _soft(wall, 0.3)).convert("RGBA")
    d = ImageDraw.Draw(c)
    table_top = 1240
    wood = (156, 110, 74)
    for y in range(table_top, 2000):
        t = (y - table_top) / 760
        d.line([(0, y), (2000, y)], fill=tuple(int(v * (1 - 0.25 * t)) for v in wood) + (255,))
    for _ in range(26):
        y = rnd.randint(table_top + 10, 1990)
        d.line([(0, y), (2000, y + rnd.randint(-6, 6))], fill=(120, 82, 54, 120), width=rnd.randint(2, 5))
    d.rectangle([1380, 1050, 1820, 1280], fill=_soft(acc, 0.4) + (255,))
    d.rectangle([1400, 980, 1800, 1060], fill=(245, 240, 232, 255))
    for _ in range(5):
        x, y, s = rnd.randint(140, 520), rnd.randint(1500, 1800), rnd.randint(26, 44)
        _heart(d, x, y, s, acc + (230,)) if concept.get("motif") == "hearts" else d.ellipse([x - s, y - s * 0.6, x + s, y + s * 0.6], fill=(92, 58, 33, 255))
    _place(c, cutout(mockup), 0.66, 0.60)
    c.convert("RGB").save(out, "JPEG", quality=92)


def social_image(mockup: Image.Image, concept: dict, size: tuple, headline: str, out: Path):
    pal = concept.get("palette") or {}
    acc = hex_rgb(pal.get("accent", "#d62839"))
    W, H = size
    c = _gradient(size, _soft(acc, 0.88), _soft(acc, 0.6)).convert("RGBA")
    _place(c, cutout(mockup), 0.58, 0.56)
    _headline(c, headline, int(H * 0.06), int(W * 0.085), hex_rgb(pal.get("text", "#1d1d1f")), "display_serif")
    d = ImageDraw.Draw(c)
    d.rectangle([0, H - int(H * 0.08), W, H], fill=acc + (255,))
    _headline(c, "KzlyStore on Etsy", H - int(H * 0.068), int(W * 0.045), (255, 255, 255))
    c.convert("RGB").save(out, "JPEG", quality=90)


def ffmpeg_available() -> bool:
    return shutil.which("ffmpeg") is not None


def make_video(images: list[Path], out: Path):
    if not ffmpeg_available():
        raise RuntimeError("FFmpeg kurulu değil — video oluşturulamadı.")
    lst = out.with_suffix(".txt")
    lst.write_text("".join(f"file '{p}'\nduration 2.5\n" for p in images) + f"file '{images[-1]}'\n")
    subprocess.run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(lst), "-vf",
                    "scale=1080:1920:force_original_aspect_ratio=decrease,pad=1080:1920:(ow-iw)/2:(oh-ih)/2,format=yuv420p",
                    "-r", "30", str(out)], check=True, capture_output=True, timeout=180)
