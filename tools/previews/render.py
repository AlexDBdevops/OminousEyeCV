#!/usr/bin/env python3
"""Genera el vídeo de AiRust de la sección Proyectos.

Usa pantallas reales de airust-gui 0.19.7 (tools/previews/airust/, sacadas con su modo
`--captura … --escena …` y la tele de casa); aquí solo se enmarcan, se encadenan y se añade
el puntero con sus clics. Los vídeos de los plugins de OpenCode salen de
tools/previews/opencode.py.

Uso:  python3 tools/previews/render.py
Salida: static/assets/projects/airust.{webm,mp4} y airust-poster.webp
Requiere Pillow y ffmpeg (h264_nvenc si hay GPU NVIDIA; si no, libx264).
"""
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "static" / "assets" / "projects"
W, H, FPS = 1280, 720, 30

BASE = (14, 11, 19)
FLESH = (210, 88, 74)


def clamp(v, a=0.0, b=1.0):
    return max(a, min(b, v))


def ease(v):
    v = clamp(v)
    return v * v * (3 - 2 * v)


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
    """Dibuja en una capa aparte y la funde con la opacidad dada (avisos, diálogos)."""
    if alpha <= 0:
        return
    layer = Image.new("RGBA", im.size, (0, 0, 0, 0))
    draw_fn(ImageDraw.Draw(layer), layer)
    if alpha < 1:
        a = layer.getchannel("A").point(lambda v: int(v * alpha))
        layer.putalpha(a)
    im.alpha_composite(layer)


# ───────────────────────────── AiRust ─────────────────────────────
# Pantallas reales de airust-gui 0.19.7, sacadas con su propio modo de capturas
# (`airust-gui --captura x.ppm --escena <escena>`) con la tele de casa (Philips 55PUS8400/12),
# 8 escritorios y la tele encima del portátil. Aquí solo se enmarcan, se encadenan y se añade
# el puntero con sus clics.
AR_DIR = Path(__file__).resolve().parent / "airust"
AR_DUR = 12.5
# (escena, desde, puntero: lista de (t, x, y) en píxeles de la captura 1680x887, clic en t)
AR_SCENES = [
    ("teles", 0.0, [(0.0, 1250, 560), (1.4, 834, 372)], 1.6),
    ("editor", 2.0, [(2.0, 834, 372), (3.0, 552, 252), (3.9, 856, 252), (5.6, 1590, 830)], 5.85),
    ("conectando", 6.2, [(6.2, 1590, 830)], None),
    ("enviando", 8.2, [(8.2, 1590, 830), (9.8, 880, 420), (11.4, 860, -4)], None),
]
_ar = {}


def ar_img(name):
    if name not in _ar:
        _ar[name] = Image.open(AR_DIR / f"{name}.png").convert("RGB")
    return _ar[name]


def ar_window(scene_a):
    """Ventana completa: barra de título real + contenido de la escena."""
    content = ar_img(scene_a)
    bar = ar_img("titlebar")
    win = Image.new("RGB", (content.width, bar.height + content.height))
    win.paste(bar, (0, 0))
    win.paste(content, (0, bar.height))
    return win


AR_SCALE = 0.72
AR_W, AR_H = round(1680 * AR_SCALE), round((49 + 887) * AR_SCALE)
AR_X, AR_Y = (W - AR_W) // 2, (H - AR_H) // 2


def ar_pointer(t):
    for i, (_, t0, path, click) in enumerate(AR_SCENES):
        nxt = AR_SCENES[i + 1][1] if i + 1 < len(AR_SCENES) else AR_DUR
        if t0 <= t < nxt:
            pos = path[0][1:]
            for (ta, xa, ya), (tb, xb, yb) in zip(path, path[1:]):
                if t >= tb:
                    pos = (xb, yb)
                elif t >= ta:
                    k = ease((t - ta) / (tb - ta))
                    pos = (xa + (xb - xa) * k, ya + (yb - ya) * k)
                    break
            return pos, click
    return AR_SCENES[-1][2][-1][1:], None


def cursor(d, x, y):
    pts = [(x, y), (x, y + 22), (x + 6, y + 17), (x + 10, y + 26), (x + 14, y + 24), (x + 10, y + 15), (x + 17, y + 15)]
    d.polygon(pts, fill=(240, 234, 228), outline=(20, 16, 24))


def frame_airust(t):
    im = BG.copy().convert("RGBA")
    idx = max(i for i, sc in enumerate(AR_SCENES) if sc[1] <= t)
    name = AR_SCENES[idx][0]
    # cambio seco entre pantallas, como en la app
    win = ar_window(name).resize((AR_W, AR_H), Image.LANCZOS)
    # sombra y esquinas redondeadas como en KDE
    shadow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(shadow).rounded_rectangle((AR_X - 2, AR_Y + 10, AR_X + AR_W + 2, AR_Y + AR_H + 14), 12, fill=(0, 0, 0, 150))
    im.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(18)))
    mask = Image.new("L", (AR_W, AR_H), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, AR_W - 1, AR_H - 1), 8, fill=255)
    im.paste(win, (AR_X, AR_Y), mask)
    d = ImageDraw.Draw(im)
    ImageDraw.Draw(im).rounded_rectangle((AR_X, AR_Y, AR_X + AR_W - 1, AR_Y + AR_H - 1), 8, outline=(83, 86, 89), width=1)

    (px, py), click = ar_pointer(t)
    x, y = AR_X + px * AR_SCALE, AR_Y + (49 + py) * AR_SCALE
    if click is not None and click <= t < click + 0.45:
        r = 6 + (t - click) / 0.45 * 22
        a = 1 - (t - click) / 0.45
        overlay(im, a, lambda dd, _: dd.ellipse((x - r, y - r, x + r, y + r), outline=FLESH + (255,), width=3))
    # al final el ratón sale por el borde de arriba, hacia la tele
    if py > 0:
        cursor(d, x, y)
    return im.convert("RGB")


def has_encoder(name):
    out = subprocess.run(["ffmpeg", "-hide_banner", "-encoders"], capture_output=True, text=True).stdout
    return name in out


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
    for i in range(n):
        t = i / FPS
        im = frame_airust(t)
        k = min(clamp(t / fade), clamp((AR_DUR - t) / fade))
        if k < 1:
            im = Image.blend(Image.new("RGB", (W, H), BASE), im, k)
        enc.stdin.write(im.tobytes())
    enc.stdin.close()
    enc.wait()
    frame_airust(9.9).save(OUT / f"{name}-poster.webp", quality=82, method=6)
    webm, mp4 = OUT / f"{name}.webm", OUT / f"{name}.mp4"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(raw), "-c:v", "libvpx-vp9", "-b:v", "0", "-crf", "36",
                    "-row-mt", "1", "-deadline", "good", "-cpu-used", "2", "-pix_fmt", "yuv420p", "-an", str(webm)], check=True)
    base = ["ffmpeg", "-y", "-loglevel", "error", "-i", str(raw)]
    tail = ["-profile:v", "high", "-pix_fmt", "yuv420p", "-movflags", "+faststart", "-an", str(mp4)]
    nvenc = ["-c:v", "h264_nvenc", "-preset", "p7", "-rc", "vbr", "-cq", "30", "-b:v", "0"]
    x264 = ["-c:v", "libx264", "-preset", "slow", "-crf", "26"]
    # NVENC si hay GPU NVIDIA (Inferno); si no, libx264: son 10 s a 720p
    if not (has_encoder("h264_nvenc") and subprocess.run(base + nvenc + tail, capture_output=True).returncode == 0):
        subprocess.run(base + x264 + tail, check=True)
    raw.unlink()
    for p in (webm, mp4, OUT / f"{name}-poster.webp"):
        print(f"{p.relative_to(ROOT)}  {p.stat().st_size // 1024} KB")


if __name__ == "__main__":
    render()
