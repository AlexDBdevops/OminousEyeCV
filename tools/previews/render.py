#!/usr/bin/env python3
"""Genera el vídeo de AiRust de la sección Proyectos.

Usa las pantallas reales de airust-gui 0.19.7 (tools/previews/airust/, sacadas con su modo
`--captura … --escena …` y la tele de casa) y las alterna con una simulación de la tele para
contar cómo se conecta: el código de 4 cifras en la tele, la conexión segura, el envío de los
escritorios virtuales y el escritorio ya en la tele. Sobre la ventana real solo se añade el
puntero con sus clics.

Uso:  python3 tools/previews/render.py
Salida: static/assets/projects/airust.{webm,mp4} y airust-poster.webp
Requiere Pillow y ffmpeg (h264_nvenc si hay GPU NVIDIA; si no, libx264).
"""
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "static" / "assets" / "projects"
W, H, FPS = 1280, 720, 30

# Paleta de la web (static/style.css)
BASE = (14, 11, 19)
TEXT = (205, 194, 182)
STRONG = (224, 211, 197)
SOFT = (154, 143, 134)
LINE = (58, 42, 40)
FLESH = (210, 88, 74)
BLOOD = (124, 27, 24)
VIOLET = (164, 125, 190)
GOOD = (122, 196, 140)
TV_BG = (17, 16, 21)
TV_BOX = (29, 26, 37)
TV_EDGE = (84, 74, 102)

FONTS = {
    "sans": "/usr/share/fonts/google-noto/NotoSans-Regular.ttf",
    "bold": "/usr/share/fonts/google-noto/NotoSans-Bold.ttf",
    "display": str(ROOT / "static/fonts/rakkas.woff2"),
}
_fonts = {}


def font(name, size):
    key = (name, size)
    if key not in _fonts:
        _fonts[key] = ImageFont.truetype(FONTS[name], size)
    return _fonts[key]


def clamp(v, a=0.0, b=1.0):
    return max(a, min(b, v))


def ease(v):
    v = clamp(v)
    return v * v * (3 - 2 * v)


def ramp(t, t0, dur=0.35):
    return ease((t - t0) / dur)


def mix(c1, c2, k):
    return tuple(round(a + (b - a) * k) for a, b in zip(c1, c2))


def background():
    """Fondo: negro violáceo con un brillo suave y unas pistas de circuito muy tenues."""
    im = Image.new("RGB", (W, H), BASE)
    glow = Image.new("RGB", (W, H), BASE)
    g = ImageDraw.Draw(glow)
    g.ellipse((-200, -300, 900, 520), fill=(40, 24, 52))
    g.ellipse((700, 380, 1600, 1100), fill=(46, 20, 26))
    glow = glow.filter(ImageFilter.GaussianBlur(160))
    im = Image.blend(im, glow, 0.9)
    d = ImageDraw.Draw(im)
    for x0, y0, pts in [(0, 610, [(140, 610), (190, 560), (420, 560)]), (1280, 90, [(1180, 90), (1130, 140), (1130, 300)])]:
        d.line([(x0, y0)] + pts, fill=(36, 27, 44), width=2)
        d.ellipse((pts[-1][0] - 4, pts[-1][1] - 4, pts[-1][0] + 4, pts[-1][1] + 4), fill=(52, 38, 64))
    return im


BG = None


def overlay(im, alpha, draw_fn):
    """Dibuja en una capa aparte y la funde con la opacidad dada (avisos, clics)."""
    if alpha <= 0:
        return
    layer = Image.new("RGBA", im.size, (0, 0, 0, 0))
    draw_fn(ImageDraw.Draw(layer), layer)
    if alpha < 1:
        a = layer.getchannel("A").point(lambda v: int(v * alpha))
        layer.putalpha(a)
    im.alpha_composite(layer)


# ───────────────────────────── ventana real de AiRust ─────────────────────────────
AR_DIR = Path(__file__).resolve().parent / "airust"
SCALE = 0.72
WIN_W, WIN_H = round(1680 * SCALE), round((49 + 887) * SCALE)
WIN_X, WIN_Y = (W - WIN_W) // 2, (H - WIN_H) // 2
_imgs = {}


def ar_img(name):
    if name not in _imgs:
        _imgs[name] = Image.open(AR_DIR / f"{name}.png").convert("RGB")
    return _imgs[name]


def cursor(d, x, y):
    pts = [(x, y), (x, y + 22), (x + 6, y + 17), (x + 10, y + 26), (x + 14, y + 24), (x + 10, y + 15), (x + 17, y + 15)]
    d.polygon(pts, fill=(240, 234, 228), outline=(20, 16, 24))


def app_frame(scene, seg_t, path, click):
    """Ventana real de airust-gui con la escena `scene` y el puntero recorriendo `path`."""
    im = BG.copy().convert("RGBA")
    bar, content = ar_img("titlebar"), ar_img(scene)
    win = Image.new("RGB", (content.width, bar.height + content.height))
    win.paste(bar, (0, 0))
    win.paste(content, (0, bar.height))
    win = win.resize((WIN_W, WIN_H), Image.LANCZOS)
    shadow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(shadow).rounded_rectangle((WIN_X - 2, WIN_Y + 10, WIN_X + WIN_W + 2, WIN_Y + WIN_H + 14), 12, fill=(0, 0, 0, 150))
    im.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(18)))
    mask = Image.new("L", (WIN_W, WIN_H), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, WIN_W - 1, WIN_H - 1), 8, fill=255)
    im.paste(win, (WIN_X, WIN_Y), mask)
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((WIN_X, WIN_Y, WIN_X + WIN_W - 1, WIN_Y + WIN_H - 1), 8, outline=(83, 86, 89), width=1)
    px, py = path[0][1:]
    for (ta, xa, ya), (tb, xb, yb) in zip(path, path[1:]):
        if seg_t >= tb:
            px, py = xb, yb
        elif seg_t >= ta:
            k = ease((seg_t - ta) / (tb - ta))
            px, py = xa + (xb - xa) * k, ya + (yb - ya) * k
            break
    x, y = WIN_X + px * SCALE, WIN_Y + (49 + py) * SCALE
    if click is not None and click <= seg_t < click + 0.45:
        r, a = 6 + (seg_t - click) / 0.45 * 22, 1 - (seg_t - click) / 0.45
        overlay(im, a, lambda dd, _: dd.ellipse((x - r, y - r, x + r, y + r), outline=FLESH + (255,), width=3))
    if py > 0 and not (click is not None and seg_t >= click + 0.15):
        cursor(d, x, y)
    return im.convert("RGB")


# ───────────────────────────── simulación de la tele ─────────────────────────────
TV_W, TV_H = 1000, 562
TV_X, TV_Y = (W - TV_W) // 2, 42  # pantalla; el marco y el pie se dibujan alrededor


def airplay_badge(d, cx, cy, r, color):
    """Icono AirPlay esquemático: pantalla y triángulo."""
    d.rounded_rectangle((cx - r, cy - r * 0.75, cx + r, cy + r * 0.55), radius=4, outline=color, width=3)
    d.polygon([(cx - r * 0.42, cy + r * 0.78), (cx + r * 0.42, cy + r * 0.78), (cx, cy + r * 0.3)], fill=color)


def tv_code(t):
    s = Image.new("RGB", (TV_W, TV_H), TV_BG)
    d = ImageDraw.Draw(s)
    airplay_badge(d, TV_W / 2, 92, 26, (168, 156, 185))
    d.text((TV_W / 2, 140), "AirPlay", font=font("bold", 20), fill=(176, 162, 194), anchor="ms")
    d.text((TV_W / 2, 236), "Introduce este código en tu dispositivo", font=font("sans", 27), fill=STRONG, anchor="ms")
    code = "5309"
    bw, bh, gap = 92, 122, 18
    x0 = (TV_W - (bw * 4 + gap * 3)) / 2
    y0 = 280
    for i, ch in enumerate(code):
        bx = x0 + i * (bw + gap)
        d.rounded_rectangle((bx, y0, bx + bw, y0 + bh), radius=10, fill=TV_BOX, outline=TV_EDGE, width=2)
        d.text((bx + bw / 2, y0 + bh / 2 - 4), ch, font=font("bold", 66), fill=STRONG, anchor="mm")
    d.text((TV_W / 2, 474), "Ajustes › Redes › AirPlay", font=font("sans", 16), fill=(116, 106, 128), anchor="ms")
    d.text((TV_W - 34, TV_H - 24), "55PUS8400/12", font=font("sans", 15), fill=(104, 96, 114), anchor="rs")
    return s


def tv_connecting(t):
    s = Image.new("RGB", (TV_W, TV_H), (14, 13, 18))
    d = ImageDraw.Draw(s)
    if t < 0.95:
        # anillo girando
        cx, cy, r = TV_W / 2, 232, 38
        d.ellipse((cx - r, cy - r, cx + r, cy + r), outline=(52, 44, 62), width=5)
        a0 = (t * 330) % 360
        d.arc((cx - r, cy - r, cx + r, cy + r), a0, a0 + 110, fill=FLESH, width=6)
        d.text((TV_W / 2, 318), "Conectando con la tele…", font=font("sans", 29), fill=STRONG, anchor="ms")
        d.text((TV_W / 2, 358), "Estableciendo conexión segura con 55PUS8400/12", font=font("sans", 16), fill=SOFT, anchor="ms")
    else:
        k = ramp(t, 0.95, 0.25)
        cx, cy, r = TV_W / 2, 228, 36
        d.ellipse((cx - r, cy - r, cx + r, cy + r), outline=mix((14, 13, 18), GOOD, k), width=4)
        pts = [(cx - 16, cy + 1), (cx - 4, cy + 13), (cx + 18, cy - 12)]
        d.line(pts, fill=mix((14, 13, 18), GOOD, k), width=5, joint="curve")
        d.text((TV_W / 2, 314), "Conexión segura con la tele lista", font=font("sans", 29), fill=mix((14, 13, 18), STRONG, k), anchor="ms")
        d.text((TV_W / 2, 354), "55PUS8400/12 · 192.168.50.29", font=font("sans", 16), fill=mix((14, 13, 18), SOFT, k), anchor="ms")
    return s


def desktop(t, which):
    """Escritorio virtual de la tele: 1 con Spotify, 2 con Firefox."""
    s = Image.new("RGB", (TV_W, TV_H), (20, 14, 27))
    d = ImageDraw.Draw(s)
    # resplandor suave
    g = Image.new("RGB", (TV_W, TV_H), (20, 14, 27))
    gd = ImageDraw.Draw(g)
    gd.ellipse((-120, -180, 520, 380), fill=(38, 23, 50))
    gd.ellipse((640, 320, 1200, 760), fill=(42, 20, 26))
    s = Image.blend(s, g.filter(ImageFilter.GaussianBlur(90)), 0.9)
    d = ImageDraw.Draw(s)
    # barra de tareas común a todos los escritorios
    th = 36
    d.rectangle((0, TV_H - th, TV_W, TV_H), fill=(13, 11, 17))
    for i in range(5):
        d.rounded_rectangle((16 + i * 28, TV_H - 27, 34 + i * 28, TV_H - 13), 3, fill=(58, 46, 70))
    for i in range(8):
        px = TV_W - 8 * 30 - 12 + i * 30
        active = i == (0 if which == 1 else 1)
        stretched = i in (0, 4, 5) and which == 1
        fill = FLESH if active else ((92, 56, 50) if stretched else (44, 36, 54))
        d.rounded_rectangle((px, TV_H - 26, px + 22, TV_H - 14), 3, fill=fill)
        d.text((px + 11, TV_H - 20), str(i + 1), font=font("bold", 8), fill=(245, 235, 228) if active or stretched else (130, 120, 142), anchor="mm")
    # etiqueta del escritorio
    label = "Escritorio 1 · Spotify" if which == 1 else "Escritorio 2 · Firefox"
    d.rounded_rectangle((16, 16, 16 + 30 + 9 * len(label), 50), 16, fill=(20, 16, 28))
    d.ellipse((30, 28, 40, 38), fill=FLESH)
    d.text((48, 33), label, font=font("sans", 15), fill=TEXT, anchor="lm")

    if which == 1:
        # ventana de Spotify
        x0, y0, x1, y1 = 114, 68, 886, 476
        d.rounded_rectangle((x0 - 1, y0 - 1, x1 + 1, y1 + 1), 8, fill=(11, 10, 14), outline=(52, 42, 62))
        d.rectangle((x0, y0, x1, y0 + 34), fill=(29, 24, 37))
        for i, c in enumerate([FLESH, (96, 82, 110), (96, 82, 110)]):
            d.ellipse((x0 + 16 + i * 18, y0 + 12, x0 + 26 + i * 18, y0 + 22), fill=c)
        d.text((x0 + 84, y0 + 17), "Spotify Premium", font=font("bold", 14), fill=TEXT, anchor="lm")
        # barra lateral
        d.rectangle((x0, y0 + 34, x0 + 170, y1), fill=(17, 14, 22))
        for i, w in enumerate([78, 64, 82, 58, 72]):
            d.rounded_rectangle((x0 + 20, y0 + 60 + i * 32, x0 + 20 + w, y0 + 68 + i * 32), 4, fill=FLESH if i == 0 else (74, 62, 88))
        # portada / disco
        cx, cy = (x0 + 170 + x1) / 2, y0 + 205
        d.ellipse((cx - 118, cy - 118, cx + 118, cy + 118), fill=(22, 17, 30), outline=(70, 54, 84), width=2)
        for rr in range(100, 30, -14):
            d.ellipse((cx - rr, cy - rr, cx + rr, cy + rr), outline=(31, 24, 40), width=1)
        d.ellipse((cx - 40, cy - 40, cx + 40, cy + 40), fill=FLESH)
        d.ellipse((cx - 8, cy - 8, cx + 8, cy + 8), fill=(17, 14, 22))
        d.text((cx, y1 - 78), "Una canción qualquiera", font=font("bold", 19), fill=STRONG, anchor="ms")
        d.text((cx, y1 - 52), "Un grupo inventado · 3:42", font=font("sans", 14), fill=SOFT, anchor="ms")
        # barra de progreso
        d.rounded_rectangle((cx - 170, y1 - 30, cx + 170, y1 - 24), 3, fill=(52, 42, 62))
        d.rounded_rectangle((cx - 170, y1 - 30, cx + 12, y1 - 24), 3, fill=STRONG)
    else:
        # ventana de Firefox
        x0, y0, x1, y1 = 110, 64, 890, 480
        d.rounded_rectangle((x0 - 1, y0 - 1, x1 + 1, y1 + 1), 8, fill=(11, 10, 14), outline=(52, 42, 62))
        d.rectangle((x0, y0, x1, y0 + 34), fill=(29, 24, 37))
        d.rounded_rectangle((x0 + 16, y0 + 7, x0 + 250, y0 + 27), 5, fill=(18, 15, 24))
        d.text((x0 + 28, y0 + 17), "Infraestructura · DevOps — CV", font=font("sans", 12), fill=TEXT, anchor="lm")
        d.ellipse((x0 + 274, y0 + 10, x0 + 288, y0 + 24), fill=FLESH)
        d.rectangle((x0, y0 + 34, x0 + 760, y0 + 68), fill=(21, 17, 28))
        d.rounded_rectangle((x0 + 58, y0 + 42, x0 + 742, y0 + 62), 5, fill=(15, 12, 20))
        d.text((x0 + 70, y0 + 52), "https://alejandro-diaz-benjumea.pages.dev", font=font("sans", 12), fill=SOFT, anchor="lm")
        # página: la portada del CV en miniatura
        d.rectangle((x0, y0 + 68, x1, y1), fill=(14, 11, 19))
        d.text((x0 + 46, y0 + 110), "Alejandro", font=font("display", 38), fill=STRONG, anchor="lm")
        d.text((x0 + 46, y0 + 150), "Díaz Benjumea", font=font("display", 34), fill=STRONG, anchor="lm")
        d.text((x0 + 46, y0 + 190), "Infraestructura · DevOps", font=font("bold", 13), fill=FLESH, anchor="lm")
        cx, cy = x1 - 170, y0 + 190
        d.ellipse((cx - 42, cy - 42, cx + 42, cy + 42), fill=(36, 26, 44), outline=STRONG, width=2)
        d.ellipse((cx - 17, cy - 17, cx + 17, cy + 17), fill=FLESH)
        d.ellipse((cx - 6, cy - 6, cx + 6, cy + 6), fill=(14, 11, 19))
        for i, w in enumerate([230, 180, 210, 140]):
            d.rounded_rectangle((x0 + 46, y0 + 230 + i * 20, x0 + 46 + w, y0 + 236 + i * 20), 3, fill=(62, 52, 76))
    # cursor en movimiento
    cx = 830 - 70 * ease((t - 1.5) / 1.7) if which == 2 else 590 + 40 * ease(t / 1.6)
    cy = 400 - 30 * ease((t - 1.5) / 1.7) if which == 2 else 330
    cursor(d, cx, cy)
    return s, s


def tv_desktop(t):
    """Cambia del escritorio 1 al 2 deslizando, como al pasar por las pestañas."""
    p = clamp((t - 1.65) / 0.4)
    if p <= 0:
        return desktop(t, 1)[0]
    if p >= 1:
        return desktop(t, 2)[0]
    a = desktop(t, 1)[0]
    b = desktop(t, 2)[0]
    out = Image.new("RGB", (TV_W, TV_H), (14, 11, 18))
    off = round(ease(p) * TV_W)
    out.paste(a, (-off, 0))
    out.paste(b, (TV_W - off, 0))
    return out


def tv_frame(phase, seg_t):
    im = BG.copy().convert("RGBA")
    # marco y pie del televisor
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((TV_X - 26, TV_Y - 26, TV_X + TV_W + 26, TV_Y + TV_H + 26), 16, fill=(9, 8, 11), outline=(48, 42, 56), width=2)
    d.polygon([(W / 2 - 62, TV_Y + TV_H + 26), (W / 2 + 62, TV_Y + TV_H + 26), (W / 2 + 110, TV_Y + TV_H + 82), (W / 2 - 110, TV_Y + TV_H + 82)], fill=(20, 17, 25))
    d.rounded_rectangle((W / 2 - 160, TV_Y + TV_H + 80, W / 2 + 160, TV_Y + TV_H + 88), 4, fill=(30, 26, 37))
    d.text((W / 2, TV_Y + TV_H + 12), "PHILIPS", font=font("bold", 12), fill=(104, 98, 112), anchor="mm")
    screen = tv_code(seg_t) if phase == "code" else tv_connecting(seg_t) if phase == "connecting" else tv_desktop(seg_t)
    mask = Image.new("L", (TV_W, TV_H), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, TV_W - 1, TV_H - 1), 4, fill=255)
    im.paste(screen, (TV_X, TV_Y), mask)
    return im.convert("RGB")


# ───────────────────────────── plan de planos ─────────────────────────────
# (tipo, escena/fase, desde, hasta, puntero [(t_local,x,y) en la captura 1680x887], clic)
SEGMENTS = [
    ("app", "teles", 0.0, 1.9, [(0.0, 1250, 560), (1.3, 835, 375)], 1.5),
    ("tv", "code", 1.9, 3.6, None, None),
    ("app", "codigo", 3.6, 5.5, [(0.0, 835, 375), (1.05, 660, 548)], 1.75),
    ("app", "conectando", 5.5, 7.5, [(0.0, 660, 548)], None),
    ("tv", "connecting", 7.5, 9.0, None, None),
    ("app", "editor", 9.0, 11.0, [(0.0, 1100, 560), (1.7, 1566, 830)], 10.8),
    ("app", "enviando", 11.0, 13.0, [(0.0, 1566, 830), (1.15, 900, 430), (1.9, 860, -4)], None),
    ("tv", "desktop", 13.0, 16.2, None, None),
]
AR_DUR = SEGMENTS[-1][3]


def frame_at(t):
    for kind, name, start, end, path, click in SEGMENTS:
        if start <= t < end:
            if kind == "app":
                local = t - start
                pts = [(a - start, x, y) for a, x, y in path]
                return app_frame(name, local, pts, None if click is None else click - start)
            return tv_frame(name, t - start)
    return frame_at(AR_DUR - 0.01)


# ───────────────────────────── salida ─────────────────────────────
def has_encoder(name):
    return name in subprocess.run(["ffmpeg", "-hide_banner", "-encoders"], capture_output=True, text=True).stdout


def poster_frame(t=2.8):
    global BG
    BG = background()
    return frame_at(t)


def render():
    global BG
    BG = background()
    OUT.mkdir(parents=True, exist_ok=True)
    name = "airust"
    raw = OUT / f".{name}.mkv"
    n = int(AR_DUR * FPS)
    enc = subprocess.Popen(
        ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
         "-i", "-", "-c:v", "ffv1", str(raw)], stdin=subprocess.PIPE)
    fade = 0.35
    cut = 0.16
    for i in range(n):
        t = i / FPS
        im = frame_at(t)
        # fundido rápido entre planos (app ↔ tele)
        for _, _, start, _, _, _ in SEGMENTS[1:]:
            if abs(t - start) < cut:
                k = ease((t - (start - cut)) / (2 * cut))
                im = Image.blend(frame_at(start - 0.02), frame_at(start + 0.02), k)
                break
        k = min(clamp(t / fade), clamp((AR_DUR - t) / fade))
        if k < 1:
            im = Image.blend(Image.new("RGB", (W, H), BASE), im, k)
        enc.stdin.write(im.tobytes())
    enc.stdin.close()
    enc.wait()
    poster_frame().save(OUT / f"{name}-poster.webp", quality=84, method=6)
    webm, mp4 = OUT / f"{name}.webm", OUT / f"{name}.mp4"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(raw), "-c:v", "libvpx-vp9", "-b:v", "0", "-crf", "35",
                    "-row-mt", "1", "-deadline", "good", "-cpu-used", "2", "-pix_fmt", "yuv420p", "-an", str(webm)], check=True)
    base = ["ffmpeg", "-y", "-loglevel", "error", "-i", str(raw)]
    tail = ["-profile:v", "high", "-pix_fmt", "yuv420p", "-movflags", "+faststart", "-an", str(mp4)]
    nvenc = ["-c:v", "h264_nvenc", "-preset", "p7", "-rc", "vbr", "-cq", "30", "-b:v", "0"]
    x264 = ["-c:v", "libx264", "-preset", "slow", "-crf", "25"]
    # NVENC si hay GPU NVIDIA (Inferno); si no, libx264
    if not (has_encoder("h264_nvenc") and subprocess.run(base + nvenc + tail, capture_output=True).returncode == 0):
        subprocess.run(base + x264 + tail, check=True)
    raw.unlink()
    for p in (webm, mp4, OUT / f"{name}-poster.webp"):
        print(f"{p.relative_to(ROOT)}  {p.stat().st_size // 1024} KB")


if __name__ == "__main__":
    render()
