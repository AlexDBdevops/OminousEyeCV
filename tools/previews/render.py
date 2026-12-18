#!/usr/bin/env python3
"""Genera el vídeo de AiRust de la sección Proyectos.

Usa las pantallas reales de airust-gui 0.19.7 (tools/previews/airust/, sacadas con su modo
`--captura … --escena …` y la tele de casa) y una simulación del televisor para contar cómo
funciona: la conexión por AirPlay con el código de la tele, el modo «Copiar mi pantalla» y,
como novedad, «Escritorios extra» con pruebas de 2, 4 y 8 escritorios colocados en la tele
según la distribución de la app, cada uno con sus aplicaciones dentro. Sobre la ventana real
solo se añade el puntero con sus clics.

Uso:  python3 tools/previews/render.py
Salida: static/assets/projects/airust.{webm,mp4} y airust-poster.webp
Requiere Pillow y ffmpeg (h264_nvenc si hay GPU NVIDIA; si no, libx264).
"""
import math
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
WIN_BG = (17, 14, 23)
WIN_TITLE = (30, 25, 38)
WIN_EDGE = (52, 44, 64)

FONTS = {
    "sans": "/usr/share/fonts/google-noto/NotoSans-Regular.ttf",
    "bold": "/usr/share/fonts/google-noto/NotoSans-Bold.ttf",
    "display": str(ROOT / "static/fonts/rakkas.woff2"),
}
_fonts = {}


def font(name, size):
    size = max(1, int(round(size)))
    key = (name, size)
    if key not in _fonts:
        _fonts[key] = ImageFont.truetype(FONTS[name], size)
    return _fonts[key]


def clamp(v, a=0.0, b=1.0):
    return max(a, min(b, v))


def ease(v):
    v = clamp(v)
    return v * v * (3 - 2 * v)


def mix(c1, c2, k):
    return tuple(round(a + (b - a) * k) for a, b in zip(c1, c2))


def bar(d, x0, y0, x1, y1, fill, rad=None):
    r = min((y1 - y0) / 2, 4) if rad is None else rad
    d.rounded_rectangle((x0, y0, x1, y1), max(1, r), fill=fill)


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
    bar_img, content = ar_img("titlebar"), ar_img(scene)
    win = Image.new("RGB", (content.width, bar_img.height + content.height))
    win.paste(bar_img, (0, 0))
    win.paste(content, (0, bar_img.height))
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
SCW, SCH = 1000, 562  # resolución interna de la pantalla simulada (se reduce al marco)
TV_W, TV_H = 920, 518
TV_X, TV_Y = (W - TV_W) // 2, 62
KIND_TITLES = {
    "spotify": "Spotify", "firefox": "Mozilla Firefox", "konsole": "Konsole", "discord": "Discord",
    "dolphin": "Dolphin", "vlc": "VLC", "libreoffice": "LibreOffice Writer", "gimp": "GIMP",
}
APPS = ["spotify", "firefox", "konsole", "discord", "dolphin", "vlc", "libreoffice", "gimp"]
APP_NAMES = {k: (KIND_TITLES[k].split()[0] if k != "firefox" else "Firefox") for k in APPS}


def airplay_badge(d, cx, cy, r, color):
    d.rounded_rectangle((cx - r, cy - r * 0.75, cx + r, cy + r * 0.55), radius=4, outline=color, width=3)
    d.polygon([(cx - r * 0.42, cy + r * 0.78), (cx + r * 0.42, cy + r * 0.78), (cx, cy + r * 0.3)], fill=color)


def draw_window(d, box, kind, t, label=None):
    """Ventana de una aplicación simulada, adaptable a cualquier tamaño de escritorio."""
    x0, y0, x1, y1 = box
    w, h = x1 - x0, y1 - y0
    if w < 26 or h < 22:
        return
    rad = clamp(w * 0.02, 3, 7)
    d.rounded_rectangle(box, rad, fill=WIN_BG, outline=WIN_EDGE, width=1)
    # sombra interior de la barra de título
    th = clamp(h * 0.105, 15, 27)
    d.rounded_rectangle((x0, y0, x1, y0 + th), rad, fill=WIN_TITLE)
    d.rectangle((x0, y0 + max(0, th - rad), x1, y0 + th), fill=WIN_TITLE)
    r = clamp(th * 0.11, 1.5, 2.8)
    if w > 70:
        for i, c in enumerate([FLESH, (110, 94, 124), (110, 94, 124)]):
            cx, cy = x0 + th * 0.42 + i * th * 0.5, y0 + th * 0.5
            d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=c)
    title = label or KIND_TITLES[kind]
    tf_sz = clamp(th * 0.56, 8, 13)
    d.text(((x0 + x1) / 2, y0 + th / 2), title, font=font("bold", tf_sz), fill=TEXT, anchor="mm")
    pad = clamp(min(w, h) * 0.035, 3, 7)
    cx0, cy0, cx1, cy1 = x0 + pad, y0 + th + pad, x1 - pad, y1 - pad
    cw, ch = cx1 - cx0, cy1 - cy0
    if cw < 14 or ch < 12:
        return

    if kind == "spotify":
        side = cw * 0.30 if cw > 190 else 0
        if side:
            d.rounded_rectangle((cx0, cy0, cx0 + side, cy1), 3, fill=(12, 10, 17))
            for i in range(5):
                yy = cy0 + ch * (0.12 + i * 0.17)
                bw = side * (0.62 if i else 0.72)
                bar(d, cx0 + side * 0.14, yy - ch * 0.025, cx0 + side * 0.14 + bw, yy + ch * 0.025,
                    FLESH if i == 0 else (74, 62, 88))
        mx0 = cx0 + side + (pad if side else 0)
        mw = cx1 - mx0
        cx, cy = (mx0 + cx1) / 2, cy0 + ch * 0.40
        rr = min(mw, ch) * 0.27
        d.ellipse((cx - rr, cy - rr, cx + rr, cy + rr), fill=(22, 17, 30), outline=(70, 54, 84), width=1)
        for f in (0.78, 0.56):
            d.ellipse((cx - rr * f, cy - rr * f, cx + rr * f, cy + rr * f), outline=(33, 26, 42), width=1)
        # surco que gira despacio
        ang = t * 1.6
        d.arc((cx - rr * 0.78, cy - rr * 0.78, cx + rr * 0.78, cy + rr * 0.78),
              math.degrees(ang) % 360, math.degrees(ang) % 360 + 40, fill=(64, 50, 78), width=2)
        d.ellipse((cx - rr * 0.36, cy - rr * 0.36, cx + rr * 0.36, cy + rr * 0.36), fill=FLESH)
        d.ellipse((cx - rr * 0.10, cy - rr * 0.10, cx + rr * 0.10, cy + rr * 0.10), fill=(17, 14, 22))
        by = cy0 + ch * 0.80
        bar(d, cx - mw * 0.30, by, cx + mw * 0.30, by + max(2, ch * 0.05), STRONG)
        bar(d, cx - mw * 0.20, by + ch * 0.09, cx + mw * 0.20, by + ch * 0.09 + max(2, ch * 0.04), (96, 86, 108))
        pb = cy1 - ch * 0.07
        bar(d, cx - mw * 0.38, pb, cx + mw * 0.38, pb + max(2, ch * 0.035), (52, 42, 62))
        prog = (t * 0.08) % 1
        bar(d, cx - mw * 0.38, pb, cx - mw * 0.38 + mw * 0.76 * (0.25 + prog * 0.6), pb + max(2, ch * 0.035), STRONG)

    elif kind == "firefox":
        ub = clamp(ch * 0.14, 13, 25)
        d.rounded_rectangle((cx0, cy0, cx1, cy0 + ub), 4, fill=(12, 10, 17), outline=(44, 36, 54))
        for i in range(3):
            d.ellipse((cx0 + ub * 0.35 + i * ub * 0.36 - 2, cy0 + ub / 2 - 2, cx0 + ub * 0.35 + i * ub * 0.36 + 2, cy0 + ub / 2 + 2),
                      fill=FLESH if i == 0 else (90, 78, 102))
        if cw > 190:
            d.text((cx0 + ub * 1.7, cy0 + ub / 2), "alejandro-diaz-benjumea.pages.dev", font=font("sans", clamp(ub * 0.5, 7, 10)), fill=SOFT, anchor="lm")
        d.rounded_rectangle((cx0, cy0 + ub + 2, cx1, cy1), 3, fill=(13, 10, 18))
        if cw > 220 and ch > 110:
            d.text((cx0 + cw * 0.08, cy0 + ub + ch * 0.16), "Alejandro", font=font("display", clamp(cw * 0.115, 14, 34)), fill=STRONG, anchor="lm")
            d.text((cx0 + cw * 0.08, cy0 + ub + ch * 0.32), "Díaz Benjumea", font=font("display", clamp(cw * 0.098, 12, 30)), fill=STRONG, anchor="lm")
            d.text((cx0 + cw * 0.08, cy0 + ub + ch * 0.43), "Infraestructura · DevOps", font=font("bold", clamp(cw * 0.034, 8, 12)), fill=FLESH, anchor="lm")
            for i, fw in enumerate([0.44, 0.36, 0.40]):
                bar(d, cx0 + cw * 0.08, cy0 + ub + ch * (0.53 + i * 0.07), cx0 + cw * (0.08 + fw), cy0 + ub + ch * (0.53 + i * 0.07) + 4, (62, 52, 76))
        else:
            for i in range(3):
                bar(d, cx0 + cw * 0.10, cy0 + ub + ch * (0.28 + i * 0.18), cx0 + cw * (0.10 + 0.6 - i * 0.1), cy0 + ub + ch * (0.28 + i * 0.18) + max(3, ch * 0.07), (62, 52, 76))
        ex, ey, er = cx1 - cw * 0.20, cy0 + ub + ch * 0.34, min(cw, ch) * 0.115
        if er > 8:
            d.ellipse((ex - er, ey - er, ex + er, ey + er), fill=(36, 26, 44), outline=STRONG, width=max(1, int(er * 0.08)))
            d.ellipse((ex - er * 0.42, ey - er * 0.42, ex + er * 0.42, ey + er * 0.42), fill=FLESH)
            d.ellipse((ex - er * 0.15, ey - er * 0.15, ex + er * 0.15, ey + er * 0.15), fill=(13, 10, 18))

    elif kind == "konsole":
        d.rounded_rectangle((cx0, cy0, cx1, cy1), 3, fill=(10, 9, 14))
        fs = clamp(ch * 0.115, 7.5, 13)
        lh = fs * 1.65
        lines = [("$ ", FLESH, "go test ./..."), ("ok  cvweb  0.094s", GOOD, None), ("$ ", FLESH, "git status"), ("nothing to commit", SOFT, None)]
        for i, (a, c, b) in enumerate(lines):
            yy = cy0 + lh * (i + 0.15)
            if yy + lh > cy1:
                break
            if b is not None:
                xx = cx0 + cw * 0.05
                d.text((xx, yy), a, font=font("bold", fs), fill=c, anchor="la")
                xx += d.textlength(a, font=font("bold", fs))
                d.text((xx, yy), b, font=font("sans", fs), fill=TEXT, anchor="la")
            else:
                d.text((cx0 + cw * 0.05, yy), a if c != SOFT else "nothing to commit", font=font("sans", fs), fill=c if c != SOFT else SOFT, anchor="la")
        # cursor parpadeante
        if (t * 2) % 2 < 1 and ch > 40:
            bar(d, cx0 + cw * 0.05, cy1 - lh * 0.5, cx0 + cw * 0.05 + max(3, cw * 0.035), cy1 - lh * 0.35, GOOD)

    elif kind == "discord":
        rail = cw * 0.14
        d.rounded_rectangle((cx0, cy0, cx0 + rail, cy1), 3, fill=(12, 10, 18))
        for i in range(3):
            rr = rail * 0.22
            cyy = cy0 + rail * 0.55 + i * rail * 1.15
            d.ellipse((cx0 + rail / 2 - rr, cyy - rr, cx0 + rail / 2 + rr, cyy + rr), fill=FLESH if i == 0 else (66, 54, 82))
        chx = cx0 + rail
        chw = cw * 0.25
        d.rectangle((chx, cy0, chx + chw, cy1), fill=(14, 12, 20))
        for i in range(4):
            yy = cy0 + ch * (0.16 + i * 0.18)
            bar(d, chx + chw * 0.16, yy, chx + chw * (0.78 if i else 0.66), yy + max(2.5, ch * 0.035), TEXT if i == 0 else (72, 60, 86))
        mx0 = chx + chw + pad
        avail = cx1 - mx0
        for i in range(3):
            yy = cy0 + ch * (0.13 + i * 0.29)
            if yy + ch * 0.2 > cy1:
                break
            rr = clamp(ch * 0.075, 4, 12)
            d.ellipse((mx0 + cw * 0.03, yy, mx0 + cw * 0.03 + rr * 2, yy + rr * 2), fill=FLESH if i == 0 else VIOLET)
            bx = mx0 + cw * 0.03 + rr * 2.7
            bw = min(avail * (0.65 - i * 0.08), cx1 - bx - cw * 0.03)
            if bw > 10:
                d.rounded_rectangle((bx, yy, bx + bw, yy + ch * 0.19), 4, fill=(26, 21, 34))
                bar(d, bx + 6, yy + ch * 0.055, bx + bw * 0.72, yy + ch * 0.055 + 3, (108, 96, 124))
                bar(d, bx + 6, yy + ch * 0.12, bx + bw * 0.46, yy + ch * 0.12 + 3, (74, 64, 90))

    elif kind == "dolphin":
        side = cw * 0.25 if cw > 150 else 0
        if side:
            d.rounded_rectangle((cx0, cy0, cx0 + side, cy1), 3, fill=(12, 10, 17))
            for i in range(4):
                yy = cy0 + ch * (0.14 + i * 0.20)
                d.rounded_rectangle((cx0 + side * 0.12, yy, cx0 + side * 0.30, yy + ch * 0.075), 2, fill=FLESH if i == 0 else (86, 72, 104))
                bar(d, cx0 + side * 0.38, yy + ch * 0.015, cx0 + side * 0.82, yy + ch * 0.06, (92, 82, 106))
        mx0 = cx0 + side + (pad if side else 0)
        mw = cx1 - mx0
        cols = 2 if mw < 260 else 3
        rows = 2
        cwid = mw / cols
        chei = ch / rows
        colors = [FLESH, VIOLET, (154, 143, 134), (122, 196, 140), (210, 160, 96), (164, 125, 190)]
        for k in range(cols * rows):
            fx = mx0 + (k % cols) * cwid
            fy = cy0 + (k // cols) * chei
            fw, fh = cwid * 0.62, chei * 0.42
            if fw < 8 or fh < 6:
                continue
            fx += (cwid - fw) / 2
            fy += (chei - fh) / 2 - chei * 0.08
            col = colors[k % len(colors)]
            d.rounded_rectangle((fx, fy + fh * 0.18, fx + fw, fy + fh), 3, fill=col)
            d.rounded_rectangle((fx, fy, fx + fw * 0.46, fy + fh * 0.35), 2, fill=col)
            bar(d, fx + fw * 0.12, fy + fh + max(3, chei * 0.07), fx + fw * 0.78, fy + fh + max(3, chei * 0.07) + 3, (96, 86, 110))

    elif kind == "vlc":
        d.rounded_rectangle((cx0, cy0, cx1, cy1), 3, fill=(11, 10, 15))
        cx, cy = (cx0 + cx1) / 2, cy0 + ch * 0.44
        rw, rh = min(cw * 0.22, ch * 0.26), min(ch * 0.34, cw * 0.30)
        d.polygon([(cx - rw * 0.16, cy - rh), (cx + rw * 0.16, cy - rh), (cx + rw, cy + rh), (cx - rw, cy + rh)], fill=(238, 138, 44))
        d.polygon([(cx - rw * 0.55, cy + rh * 0.22), (cx + rw * 0.55, cy + rh * 0.22), (cx + rw * 0.86, cy + rh * 0.48), (cx - rw * 0.86, cy + rh * 0.48)], fill=(250, 228, 212))
        d.polygon([(cx - rw * 0.30, cy - rh * 0.15), (cx + rw * 0.30, cy - rh * 0.15), (cx + rw * 0.62, cy + rh * 0.06), (cx - rw * 0.62, cy + rh * 0.06)], fill=(244, 174, 62))
        pb = cy1 - ch * 0.15
        d.polygon([(cx0 + cw * 0.07, pb - ch * 0.06), (cx0 + cw * 0.12, pb), (cx0 + cw * 0.07, pb + ch * 0.06)], fill=STRONG)
        bar(d, cx0 + cw * 0.17, pb - 2, cx1 - cw * 0.13, pb + 2, (54, 44, 66))
        prog = 0.25 + ((t * 0.07) % 1) * 0.65
        bar(d, cx0 + cw * 0.17, pb - 2, cx0 + cw * 0.17 + (cw * 0.70) * prog, pb + 2, FLESH)
        if cw > 160:
            d.text((cx1 - cw * 0.03, pb), "0:42", font=font("sans", clamp(ch * 0.06, 7, 10)), fill=SOFT, anchor="rm")

    elif kind == "libreoffice":
        d.rounded_rectangle((cx0, cy0, cx1, cy1), 3, fill=(17, 14, 22))
        thb = clamp(ch * 0.12, 10, 18)
        for i, c in enumerate([(92, 80, 108), (92, 80, 108), FLESH, (92, 80, 108)]):
            d.rounded_rectangle((cx0 + 5 + i * thb * 1.15, cy0 + thb * 0.22, cx0 + 5 + i * thb * 1.15 + thb * 0.6, cy0 + thb * 0.82), 2, fill=c)
        px0, py0 = cx0 + cw * 0.12, cy0 + thb + pad * 0.6
        px1, py1 = cx1 - cw * 0.12, cy1
        d.rounded_rectangle((px0, py0, px1, py1), 3, fill=(35, 30, 41), outline=(68, 58, 82))
        pwid = px1 - px0
        bar(d, px0 + pwid * 0.12, py0 + (py1 - py0) * 0.16, px0 + pwid * 0.66, py0 + (py1 - py0) * 0.16 + 4, STRONG)
        for i in range(4):
            yy = py0 + (py1 - py0) * (0.30 + i * 0.14)
            bar(d, px0 + pwid * 0.12, yy, px0 + pwid * (0.86 - (i % 2) * 0.16), yy + 3, (104, 92, 122))

    elif kind == "gimp":
        d.rounded_rectangle((cx0, cy0, cx1, cy1), 3, fill=(13, 11, 18))
        tools = cw * 0.15 if cw > 120 else 0
        if tools:
            d.rounded_rectangle((cx0, cy0, cx0 + tools, cy1), 2, fill=(11, 9, 15))
            cols = [FLESH, STRONG, VIOLET, SOFT, GOOD, (96, 84, 112)]
            tw = tools * 0.44
            for i in range(6):
                tx = cx0 + tools * 0.28 + (i % 2) * tools * 0.42
                ty = cy0 + ch * 0.14 + (i // 2) * ch * 0.17
                d.rounded_rectangle((tx, ty, tx + tw, ty + tw), 2, fill=cols[i])
        mx0 = cx0 + tools + (pad if tools else 0)
        d.rounded_rectangle((mx0, cy0, cx1, cy1), 3, fill=(21, 17, 27), outline=(52, 42, 62))
        cx, cy = (mx0 + cx1) / 2, (cy0 + cy1) / 2
        er = min(cx1 - mx0, ch) * 0.28
        d.ellipse((cx - er, cy - er * 0.62, cx + er, cy + er * 0.62), fill=(36, 26, 44), outline=STRONG, width=max(1, int(er * 0.07)))
        d.ellipse((cx - er * 0.40, cy - er * 0.40, cx + er * 0.40, cy + er * 0.40), fill=FLESH)
        d.ellipse((cx - er * 0.15, cy - er * 0.15, cx + er * 0.15, cy + er * 0.15), fill=(13, 11, 18))


# ── pantallas de la tele ──
def tv_code(t):
    s = Image.new("RGB", (SCW, SCH), (17, 16, 21))
    d = ImageDraw.Draw(s)
    airplay_badge(d, SCW / 2, 92, 26, (168, 156, 185))
    d.text((SCW / 2, 140), "AirPlay", font=font("bold", 20), fill=(176, 162, 194), anchor="ms")
    d.text((SCW / 2, 236), "Introduce este código en tu dispositivo", font=font("sans", 27), fill=STRONG, anchor="ms")
    code = "5309"
    bw, bh, gap = 92, 122, 18
    x0 = (SCW - (bw * 4 + gap * 3)) / 2
    for i, ch in enumerate(code):
        bx = x0 + i * (bw + gap)
        d.rounded_rectangle((bx, 280, bx + bw, 280 + bh), radius=10, fill=(29, 26, 37), outline=(84, 74, 102), width=2)
        d.text((bx + bw / 2, 280 + bh / 2 - 4), ch, font=font("bold", 66), fill=STRONG, anchor="mm")
    d.text((SCW / 2, 474), "Ajustes › Redes › AirPlay", font=font("sans", 16), fill=(116, 106, 128), anchor="ms")
    d.text((SCW - 34, SCH - 24), "55PUS8400/12", font=font("sans", 15), fill=(104, 96, 114), anchor="rs")
    return s


def tv_connecting(t):
    s = Image.new("RGB", (SCW, SCH), (14, 13, 18))
    d = ImageDraw.Draw(s)
    if t < 0.85:
        cx, cy, r = SCW / 2, 232, 38
        d.ellipse((cx - r, cy - r, cx + r, cy + r), outline=(52, 44, 62), width=5)
        a0 = (t * 330) % 360
        d.arc((cx - r, cy - r, cx + r, cy + r), a0, a0 + 110, fill=FLESH, width=6)
        d.text((SCW / 2, 318), "Conectando con la tele…", font=font("sans", 29), fill=STRONG, anchor="ms")
        d.text((SCW / 2, 358), "Estableciendo conexión segura con 55PUS8400/12", font=font("sans", 16), fill=SOFT, anchor="ms")
    else:
        k = ease((t - 0.85) / 0.25)
        cx, cy, r = SCW / 2, 228, 36
        d.ellipse((cx - r, cy - r, cx + r, cy + r), outline=mix((14, 13, 18), GOOD, k), width=4)
        d.line([(cx - 16, cy + 1), (cx - 4, cy + 13), (cx + 18, cy - 12)], fill=mix((14, 13, 18), GOOD, k), width=5, joint="curve")
        d.text((SCW / 2, 314), "Conexión segura con la tele lista", font=font("sans", 29), fill=mix((14, 13, 18), STRONG, k), anchor="ms")
        d.text((SCW / 2, 354), "55PUS8400/12 · 192.168.50.29", font=font("sans", 16), fill=mix((14, 13, 18), SOFT, k), anchor="ms")
    return s


def mirror_desktop(t):
    """Lo que muestra la tele en modo «Copiar mi pantalla»: el escritorio entero con sus apps."""
    s = Image.new("RGB", (SCW, SCH), (20, 14, 27))
    g = Image.new("RGB", (SCW, SCH), (20, 14, 27))
    gd = ImageDraw.Draw(g)
    gd.ellipse((-120, -180, 520, 380), fill=(38, 23, 50))
    gd.ellipse((640, 300, 1220, 760), fill=(42, 20, 26))
    s = Image.blend(s, g.filter(ImageFilter.GaussianBlur(90)), 0.9)
    d = ImageDraw.Draw(s)
    th = 32
    d.rectangle((0, SCH - th, SCW, SCH), fill=(13, 11, 17))
    for i in range(4):
        d.rounded_rectangle((14 + i * 26, SCH - 24, 32 + i * 26, SCH - 10), 3, fill=(64, 52, 78) if i else FLESH)
    x = 150
    for name in ["Spotify", "Mozilla Firefox", "Konsole"]:
        w = d.textlength(name, font=font("sans", 11)) + 26
        d.rounded_rectangle((x, SCH - 26, x + w, SCH - 8), 4, fill=(30, 25, 40))
        d.text((x + w / 2, SCH - 17), name, font=font("sans", 11), fill=TEXT, anchor="mm")
        x += w + 8
    d.text((SCW - 16, SCH - 17), "18:04", font=font("sans", 12), fill=SOFT, anchor="rm")
    draw_window(d, (42, 40, 486, 412), "firefox", t)
    draw_window(d, (520, 54, 952, 356), "spotify", t)
    draw_window(d, (470, 330, 958, 522), "konsole", t)
    # cursor sobre el escritorio
    cx = 560 + 90 * ease((t - 0.4) / 2.0)
    cy = 390 + 30 * math.sin(t * 1.5)
    cursor(d, cx, cy)
    return s


def tile_desktop(d, box, idx, kind, t):
    x0, y0, x1, y1 = box
    w, h = x1 - x0, y1 - y0
    rad = clamp(min(w, h) * 0.025, 3, 7)
    d.rounded_rectangle(box, rad, fill=(21, 15, 29), outline=(56, 44, 68), width=1)
    # barra de tareas del escritorio virtual
    th = clamp(h * 0.05, 9, 15)
    d.rounded_rectangle((x1 - rad - 1, y1 - th, x1 - 1, y1 - 1), rad, fill=(14, 12, 19))
    d.rectangle((x0 + 1, y1 - th, x1 - 1, y1 - 1), fill=(14, 12, 19))
    for i in range(3):
        cx = x0 + th * 0.85 + i * th * 0.85
        cy = y1 - th / 2
        d.ellipse((cx - th * 0.13, cy - th * 0.13, cx + th * 0.13, cy + th * 0.13), fill=FLESH if i == 0 else (72, 60, 88))
    # etiqueta del escritorio: número y aplicación
    tag_h = clamp(h * 0.06, 15, 20)
    cy = y0 + 5 + tag_h / 2
    nbox = tag_h * 0.78
    d.rounded_rectangle((x0 + 8, cy - nbox / 2, x0 + 8 + nbox, cy + nbox / 2), 4, fill=FLESH)
    d.text((x0 + 8 + nbox / 2, cy - 0.5), str(idx + 1), font=font("bold", clamp(nbox * 0.64, 8, 12)), fill=(24, 15, 20), anchor="mm")
    name = APP_NAMES[kind]
    fs = clamp(w * 0.058, 9, 14)
    d.text((x0 + 8 + nbox + 7, cy), name, font=font("bold", fs), fill=TEXT, anchor="lm")
    # ventana de la app dentro del escritorio
    mx = max(5, w * 0.045)
    top = y0 + 5 + tag_h + 5
    bottom = y1 - th - max(4, h * 0.02)
    draw_window(d, (x0 + mx, top, x1 - mx, bottom), kind, t, label=None)


TILE_LAYOUTS = {
    2: [(0.0, 0.0, 0.5, 1.0), (0.5, 0.0, 0.5, 1.0)],
    4: [(0.0, 0.0, 0.5, 0.5), (0.5, 0.0, 0.5, 0.5), (0.0, 0.5, 0.5, 0.5), (0.5, 0.5, 0.5, 0.5)],
    8: [(i % 4 / 4.0, (i // 4) / 2.0, 0.25, 0.5) for i in range(8)],
}


def tv_tiles(n, t):
    s = Image.new("RGB", (SCW, SCH), (2, 2, 5))
    d = ImageDraw.Draw(s)
    gap = 4
    for i, (fx, fy, fw, fh) in enumerate(TILE_LAYOUTS[n]):
        bx = (fx * SCW + gap, fy * SCH + gap, (fx + fw) * SCW - gap, (fy + fh) * SCH - gap)
        tile_desktop(d, bx, i, APPS[i], t)
    return s


def tv_caption(text):
    f = font("bold", 16)
    tw = font("bold", 16).getlength(text)
    w = tw + 46
    x = (W - w) / 2
    layer = Image.new("RGBA", (W, 36), (0, 0, 0, 0))
    ld = ImageDraw.Draw(layer)
    ld.rounded_rectangle((x, 2, x + w, 32), 15, fill=(22, 17, 31, 235), outline=(72, 58, 88, 255), width=1)
    ld.ellipse((x + 15, 12, x + 25, 22), fill=FLESH)
    ld.text((x + 33, 17), text, font=f, fill=STRONG, anchor="lm")
    return layer


TV_CAPTIONS = {
    "code": "55PUS8400/12 · AirPlay",
    "connecting": "55PUS8400/12 · Conexión segura",
    "mirror": "Copiar mi pantalla",
    "two": "Escritorios extra · 2 escritorios · Lado a lado",
    "four": "Escritorios extra · 4 escritorios · Cuadrícula 2×2",
    "eight": "Escritorios extra · 8 escritorios · Cuadrícula 4×2",
}


def tv_frame(phase, seg_t):
    im = BG.copy().convert("RGBA")
    d = ImageDraw.Draw(im)
    # marco y pie del televisor
    d.rounded_rectangle((TV_X - 24, TV_Y - 22, TV_X + TV_W + 24, TV_Y + TV_H + 22), 14, fill=(9, 8, 11), outline=(48, 42, 56), width=2)
    d.polygon([(W / 2 - 58, TV_Y + TV_H + 22), (W / 2 + 58, TV_Y + TV_H + 22), (W / 2 + 104, TV_Y + TV_H + 76), (W / 2 - 104, TV_Y + TV_H + 76)], fill=(20, 17, 25))
    d.rounded_rectangle((W / 2 - 150, TV_Y + TV_H + 73, W / 2 + 150, TV_Y + TV_H + 81), 4, fill=(30, 26, 37))
    d.text((W / 2, TV_Y + TV_H + 10), "PHILIPS", font=font("bold", 11), fill=(104, 98, 112), anchor="mm")
    if phase == "code":
        screen = tv_code(seg_t)
    elif phase == "connecting":
        screen = tv_connecting(seg_t)
    elif phase == "mirror":
        screen = mirror_desktop(seg_t)
    elif phase == "two":
        screen = tv_tiles(2, seg_t)
    elif phase == "four":
        screen = tv_tiles(4, seg_t)
    else:
        screen = tv_tiles(8, seg_t)
    screen = screen.resize((TV_W, TV_H), Image.LANCZOS)
    mask = Image.new("L", (TV_W, TV_H), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, TV_W - 1, TV_H - 1), 4, fill=255)
    im.paste(screen, (TV_X, TV_Y), mask)
    im.alpha_composite(tv_caption(TV_CAPTIONS[phase]), (0, 4))
    return im.convert("RGB")


# ───────────────────────────── plan de planos ─────────────────────────────
# (tipo, escena/fase, desde, hasta, puntero [(t, x, y) en la captura 1680x887 desde el inicio del plano], clic)
SEGMENTS = [
    ("app", "teles", 0.0, 1.6, [(0.0, 1250, 560), (1.0, 835, 375)], 1.2),
    ("tv", "code", 1.6, 3.0, None, None),
    ("app", "codigo", 3.0, 4.6, [(0.0, 835, 375), (0.85, 660, 548)], 1.15),
    ("app", "conectando", 4.6, 5.8, [(0.0, 660, 548)], None),
    ("tv", "connecting", 5.8, 7.1, None, None),
    # primero: copiar la pantalla (mirror)
    ("app", "espejo", 7.1, 8.8, [(0.0, 1000, 430), (0.85, 1566, 830)], 1.4),
    ("tv", "mirror", 8.8, 11.4, None, None),
    # lo novedoso: escritorios extra con 2, 4 y 8 escritorios
    ("app", "dos", 11.4, 13.0, [(0.0, 900, 560), (0.95, 1566, 830)], 1.25),
    ("tv", "two", 13.0, 15.2, None, None),
    ("app", "cuatro", 15.2, 16.8, [(0.0, 1120, 480), (0.95, 1566, 830)], 1.25),
    ("tv", "four", 16.8, 19.0, None, None),
    ("app", "ocho", 19.0, 20.6, [(0.0, 900, 380), (0.95, 1566, 830)], 1.25),
    ("tv", "eight", 20.6, 24.0, None, None),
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
    fade, cut = 0.35, 0.16
    for i in range(n):
        t = i / FPS
        im = frame_at(t)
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
    # póster: la tele con 8 escritorios, la parte más llamativa
    frame_at(22.4).save(OUT / f"{name}-poster.webp", quality=84, method=6)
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
