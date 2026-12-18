#!/usr/bin/env python3
"""Genera los vídeos de la sección Proyectos (OpenCode plugins y AiRust).

No son grabaciones de pantalla: son recreaciones fotograma a fotograma de cada interfaz, con
los textos reales del código de cada proyecto (work-indicator, mission-control, AiRust). Así
el vídeo es nítido, ligero, sin datos personales y se puede regenerar idéntico.

Sin cabeceras dentro del vídeo: el nombre, el lema y el estado los pone la tarjeta de la web.

Uso:  python3 tools/previews/render.py [workindicator|missioncontrol|airust ...]
Salida: static/assets/projects/<id>.webm, <id>.mp4 y <id>-poster.webp
Requiere Pillow y ffmpeg (h264_nvenc si hay GPU NVIDIA; si no, libx264).
"""
import math
import subprocess
import sys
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
VIOLET_DIM = (70, 52, 86)
GOOD = (122, 196, 140)
PANEL = (20, 17, 26)
PANEL2 = (26, 22, 34)

FONTS = {
    "mono": "/usr/share/fonts/source-foundry-hack-fonts/Hack-Regular.ttf",
    "monob": "/usr/share/fonts/source-foundry-hack-fonts/Hack-Bold.ttf",
    "sans": str(ROOT / "static/fonts/atkinson.woff2"),
    "noto": "/usr/share/fonts/google-noto/NotoSans-Regular.ttf",
    "notob": "/usr/share/fonts/google-noto/NotoSans-Bold.ttf",
    "sym": "/usr/share/fonts/google-noto/NotoSansSymbols2-Regular.ttf",
    "display": str(ROOT / "static/fonts/rakkas.woff2"),
}
_cache = {}


def font(name, size):
    key = (name, size)
    if key not in _cache:
        _cache[key] = ImageFont.truetype(FONTS[name], size)
    return _cache[key]


_glyph = {}


def has_glyph(f, ch):
    key = (id(f), ch)
    if key not in _glyph:
        notdef = f.getmask("\U0010fffd")
        m = f.getmask(ch)
        _glyph[key] = ch == " " or not (m.size == notdef.size and bytes(m) == bytes(notdef))
    return _glyph[key]


def text(d, xy, s, f, fill, anchor="ls"):
    """Texto con respaldo por carácter (braille del spinner, flechas…). Devuelve el ancho."""
    x, y = xy
    if anchor[0] in "mr":
        w = text_w(s, f)
        x -= w / 2 if anchor[0] == "m" else w
    sym = font("sym", round(f.size * 1.3))
    run, run_f = "", f
    for ch in s + "\0":
        cf = f if ch == "\0" or has_glyph(f, ch) else sym
        if ch == "\0" or cf is not run_f:
            if run:
                d.text((x, y), run, font=run_f, fill=fill, anchor="l" + anchor[1])
                x += run_f.getlength(run)
            run, run_f = "", cf
        if ch != "\0":
            run += ch
    return x - xy[0]


def text_w(s, f):
    sym = font("sym", round(f.size * 1.3))
    return sum((f if has_glyph(f, ch) else sym).getlength(ch) for ch in s)


def wrap(s, f, width):
    lines, cur = [], ""
    for word in s.split(" "):
        test = (cur + " " + word).strip()
        if text_w(test, f) > width and cur:
            lines.append(cur)
            cur = word
        else:
            cur = test
    return lines + [cur]


def clamp(v, a=0.0, b=1.0):
    return max(a, min(b, v))


def ease(v):
    v = clamp(v)
    return v * v * (3 - 2 * v)


def ramp(t, t0, dur=0.35):
    return ease((t - t0) / dur)


def mix(c1, c2, k):
    return tuple(round(a + (b - a) * k) for a, b in zip(c1, c2))


SPIN = ["⠋", "⠙", "⠹", "⠸", "⠼", "⠴", "⠦", "⠧", "⠇", "⠏"]


def spin(t, every=0.1):
    return SPIN[int(t / every) % len(SPIN)]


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


# ───────────────────────────── ventana de terminal (WezTerm) ─────────────────────────────
WIN = (40, 34, 1240, 686)


def terminal(d, tabs, active=0):
    x0, y0, x1, y1 = WIN
    d.rounded_rectangle(WIN, 12, fill=(16, 13, 21), outline=(48, 38, 58), width=1)
    d.rounded_rectangle((x0, y0, x1, y0 + 40), 12, fill=(23, 19, 30))
    d.rectangle((x0, y0 + 28, x1, y0 + 40), fill=(23, 19, 30))
    d.line((x0, y0 + 40, x1, y0 + 40), fill=(42, 33, 50))
    x = x0 + 14
    f = font("noto", 14)
    for i, title in enumerate(tabs):
        w = max(200, int(text_w(title, f)) + 36)
        if i == active:
            d.rounded_rectangle((x, y0 + 7, x + w, y0 + 40), 7, fill=(16, 13, 21))
            d.rectangle((x, y0 + 30, x + w, y0 + 41), fill=(16, 13, 21))
        text(d, (x + 18, y0 + 28), title, f, STRONG if i == active else SOFT)
        x += w + 6
    for i, c in enumerate([(70, 60, 80), (70, 60, 80), (70, 60, 80)]):
        cx = x1 - 26 - i * 22
        d.ellipse((cx - 6, y0 + 15, cx + 6, y0 + 27), outline=c, width=2)


# Área de la TUI de OpenCode dentro de la terminal
MAIN_X, MAIN_R = 72, 880
SIDE_X = 905
TOP = 100
MONO = 16
LH = 26


def user_msg(d, y, msg, f):
    lines = wrap(msg, f, MAIN_R - MAIN_X - 40)
    h = 22 + len(lines) * LH
    d.rectangle((MAIN_X, y, MAIN_R, y + h), fill=(27, 21, 31))
    d.rectangle((MAIN_X, y, MAIN_X + 3, y + h), fill=FLESH)
    for i, l in enumerate(lines):
        text(d, (MAIN_X + 22, y + 30 + i * LH), l, f, STRONG)
    return y + h + 20


def tool_line(d, y, icon, label, detail, f, alpha=1.0, color=SOFT):
    c = mix(BASE, color, alpha)
    w = text(d, (MAIN_X + 4, y), icon + " ", f, mix(BASE, VIOLET, alpha))
    w += text(d, (MAIN_X + 4 + w, y), label, f, mix(BASE, TEXT, alpha))
    if detail:
        text(d, (MAIN_X + 4 + w + 12, y), detail, f, c)


def prompt_box(d, placeholder, agent, model, right_parts):
    f = font("mono", MONO)
    y0, y1 = 576, 628
    d.rectangle((MAIN_X, y0, MAIN_R, y1), fill=(22, 18, 28))
    d.rectangle((MAIN_X, y0, MAIN_X + 3, y1), fill=VIOLET)
    text(d, (MAIN_X + 22, y0 + 33), placeholder, f, (98, 88, 104))
    y = 658
    w = text(d, (MAIN_X + 4, y), agent, font("monob", 15), FLESH)
    text(d, (MAIN_X + 4 + w + 12, y), model, font("mono", 15), SOFT)
    x = MAIN_R
    for s, col, fn in reversed(right_parts):
        x -= text_w(s, font(fn, 15))
        text(d, (x, y), s, font(fn, 15), col)
        x -= 16


def sidebar(d, title, rows):
    d.line((SIDE_X - 12, TOP - 10, SIDE_X - 12, 670), fill=(40, 32, 48))
    y = TOP + 18
    for l in wrap(title, font("monob", 15), 300)[:2]:
        text(d, (SIDE_X + 8, y), l, font("monob", 15), STRONG)
        y += 24
    y += 14
    for label, value, col in rows:
        if label:
            text(d, (SIDE_X + 8, y), label, font("mono", 14), SOFT)
            y += 22
        text(d, (SIDE_X + 8, y), value, font("mono", 15), col)
        y += 34


def fmt_elapsed(sec):
    sec = int(sec)
    return f"{sec // 60}m {sec % 60:02d}s" if sec >= 60 else f"{sec}s"


# ───────────────────────────── 1. opencode-work-indicator ─────────────────────────────
WI_TITLE = "Migrate the deployment to Cloudflare"
WI_DUR = 10.5
WI_DONE = 7.6


def frame_workindicator(t):
    im = BG.copy().convert("RGBA")
    d = ImageDraw.Draw(im)
    busy = t < WI_DONE
    elapsed = 3 + t * 11 if busy else 3 + WI_DONE * 11  # tiempo acelerado: ~1m 27s al terminar
    title_spin = SPIN[int(t / 0.25) % 10]  # el título se refresca menos que el spinner del pie
    tab = f"{title_spin} OC | {WI_TITLE}" if busy else f"OC | {WI_TITLE}"
    terminal(d, [tab, "OC | Review the Helm chart"])

    f = font("mono", MONO)
    y = user_msg(d, TOP + 6, "Migrate the deployment to Cloudflare Pages and keep a preview URL for every branch", f)
    steps = [
        (0.6, "→", "Read", "infra/main.tf"),
        (1.6, "→", "Read", ".github/workflows/deploy.yml"),
        (2.7, "←", "Edit", "infra/main.tf  +18 −3"),
        (3.8, "$", "terraform plan", "1 to add, 0 to change"),
        (4.9, "←", "Edit", ".github/workflows/deploy.yml  +12 −4"),
        (6.0, "$", "go test ./...", "ok  cvweb  0.094s"),
        (7.1, "←", "Edit", "README.md  +6 −1"),
    ]
    for t0, icon, label, detail in steps:
        a = ramp(t, t0, 0.3)
        if a > 0:
            tool_line(d, y, icon, label, detail, f, a)
            y += LH + 6
    if not busy:
        a = ramp(t, WI_DONE, 0.4)
        y += 10
        for l in wrap("Done. Pages project in Terraform, previews per branch, tests green.", f, MAIN_R - MAIN_X - 20):
            text(d, (MAIN_X + 4, y), l, f, mix(BASE, TEXT, a))
            y += LH

    right = []
    if busy:
        right = [(f"{spin(t)} working · {fmt_elapsed(elapsed)}", FLESH, "monob")]
    prompt_box(d, "Ask anything…", "Build", "deepseek-v4.1-flash", right)

    sidebar(d, WI_TITLE, [
        ("Context", "41,286 tokens · 32%", TEXT),
        ("Cost", "$0.00", TEXT),
        ("Status", f"{spin(t)} working · {fmt_elapsed(elapsed)}" if busy else "idle", FLESH if busy else SOFT),
    ])

    # Aviso de escritorio (solo con la terminal sin foco): "Session completed"
    a = ramp(t, WI_DONE + 0.25, 0.4)
    if a > 0:
        slide = (1 - a) * 60

        def notif(dd, layer):
            x0, y0 = 838 + slide, 470
            dd.rounded_rectangle((x0, y0, x0 + 374, y0 + 104), 12, fill=(30, 25, 38, 245), outline=(70, 56, 84, 255))
            dd.rounded_rectangle((x0 + 18, y0 + 18, x0 + 50, y0 + 50), 8, fill=(40, 33, 50, 255))
            text(dd, (x0 + 34, y0 + 41), "OC", font("monob", 13), STRONG, "ms")
            text(dd, (x0 + 66, y0 + 30), "OpenCode", font("noto", 13), SOFT)
            text(dd, (x0 + 66, y0 + 56), "Session completed", font("notob", 17), STRONG)
            text(dd, (x0 + 66, y0 + 82), WI_TITLE, font("noto", 15), TEXT)
        overlay(im, a, notif)
    return im.convert("RGB")


# ───────────────────────────── 2. opencode-mission-control ─────────────────────────────
MC_TITLE = "Add tests to the config parser"
MC_FAIL = 2.9
MC_SWITCH = 3.5
MC_CONSOLE = 7.0
MC_DUR = 11.0
FROM = "opencode/deepseek-v4.1-flash-free"
TO = "openrouter/google/gemma-4-31b-it:free"


def frame_missioncontrol(t):
    im = BG.copy().convert("RGBA")
    d = ImageDraw.Draw(im)
    switched = t >= MC_SWITCH
    stalled = MC_FAIL <= t < MC_SWITCH
    tab = (f"{SPIN[int(t / 0.25) % 10]} " if not stalled else "") + f"OC | {MC_TITLE}"
    terminal(d, [tab])
    f = font("mono", MONO)
    fs = font("mono", 15)
    y = user_msg(d, TOP + 6, "Add table tests to the config parser and cover the error paths", f)
    for t0, icon, label, detail in [(0.5, "→", "Read", "internal/config/parse.go"), (1.5, "←", "Write", "internal/config/parse_test.go  +64")]:
        a = ramp(t, t0, 0.3)
        if a > 0:
            tool_line(d, y, icon, label, detail, f, a)
            y += LH + 6
    a = ramp(t, MC_FAIL, 0.25)
    if a > 0:
        text(d, (MAIN_X + 4, y), "✖ " + FROM + ": Free usage limit reached", f, mix(BASE, FLESH, a))
        y += LH + 14
    a = ramp(t, MC_SWITCH + 0.6, 0.35)
    if a > 0:
        resume = (f"[cambio automático de modelo] {FROM} ha fallado (quota). Ahora eres {TO}. "
                  "Continúa exactamente donde se quedó la tarea anterior, sin repetir lo ya hecho.")
        lines = wrap(resume, fs, MAIN_R - MAIN_X - 40)
        h = 18 + len(lines) * 23
        d.rectangle((MAIN_X, y, MAIN_R, y + h), fill=mix(BASE, (27, 21, 31), a))
        d.rectangle((MAIN_X, y, MAIN_X + 3, y + h), fill=mix(BASE, VIOLET, a))
        for i, l in enumerate(lines):
            text(d, (MAIN_X + 22, y + 27 + i * 23), l, fs, mix(BASE, TEXT, a))
        y += h + 18
    for t0, icon, label, detail in [(5.0, "$", "go test ./internal/config/", "ok  0.012s"), (6.0, "←", "Edit", "internal/config/parse_test.go  +21")]:
        a = ramp(t, t0, 0.3)
        if a > 0:
            tool_line(d, y, icon, label, detail, f, a)
            y += LH + 6

    model = TO if switched else FROM
    right = [] if stalled else [(f"{spin(t)}", FLESH, "monob")]
    prompt_box(d, "Ask anything…", "Build", model, right)
    # Resumen de una línea del plugin, bajo el pie
    if switched:
        a = ramp(t, MC_SWITCH, 0.3)
        summary = "◆ 1 en marcha · aparcados: deepseek-v4.1-flash-free · último cambio deepseek-v4.1-flash-free → gemma-4-31b-it:free"
        sf = font("mono", 11)
        text(d, (MAIN_X + 4, 678), summary, sf, mix(BASE, VIOLET, a))

    sidebar(d, MC_TITLE, [
        ("Model", (TO if switched else FROM).split("/", 1)[1], TEXT),
        ("Parked", "deepseek-v4.1-flash-free · 24h" if switched else "—", FLESH if switched else SOFT),
        ("Console", "/control  ·  <leader>p", SOFT),
    ])

    # Toast de OpenCode: "Cambio automático de modelo"
    a = ramp(t, MC_SWITCH + 0.1, 0.3) * (1 - ramp(t, MC_CONSOLE - 0.4, 0.3))
    if a > 0:
        def toast(dd, layer):
            x0, y0, w = 806, 64, 410
            msg = wrap(f"{FROM} → {TO} (cuota agotada)", font("mono", 14), w - 40)
            h = 60 + len(msg) * 21
            dd.rectangle((x0, y0, x0 + w, y0 + h), fill=(31, 26, 40, 255), outline=(66, 52, 80, 255))
            dd.rectangle((x0, y0, x0 + 4, y0 + h), fill=VIOLET + (255,))
            text(dd, (x0 + 20, y0 + 30), "Cambio automático de modelo", font("monob", 15), STRONG)
            for i, l in enumerate(msg):
                text(dd, (x0 + 20, y0 + 56 + i * 21), l, font("mono", 14), TEXT)
        overlay(im, a, toast)

    # Consola de control (/control)
    a = ramp(t, MC_CONSOLE, 0.35)
    if a > 0:
        def console(dd, layer):
            dd.rectangle((WIN[0], WIN[1] + 41, WIN[2], WIN[3]), fill=(8, 6, 11, 170))
            x0, y0, x1, y1 = 150, 150, 1130, 600
            dd.rectangle((x0, y0, x1, y1), fill=(24, 20, 31, 255), outline=(66, 52, 80, 255))
            ft, fr, fd = font("monob", 15), font("mono", 15), font("mono", 13)
            text(dd, (x0 + 26, y0 + 38), "Consola de control · 1 trabajando · 0 con error · 1 modelos aparcados", ft, STRONG)
            dd.line((x0 + 20, y0 + 56, x1 - 20, y0 + 56), fill=(50, 40, 60, 255))
            yy = y0 + 92
            rows = [
                ("▶ Trabajando (1)", MC_TITLE, f"build · {TO.split('/', 1)[1]} · 0.000 $ · ahora", True),
                ("⚠ Modelos aparcados", FROM, "cuota agotada · vuelve en 23h 59m · 1 fallos · Enter = rehabilitar", False),
                ("☰ Registro (fallos y cambios automáticos)", f"14:02 {FROM} → {TO}", "cuota agotada · Free usage limit reached", False),
            ]
            for cat, title, desc, sel in rows:
                text(dd, (x0 + 26, yy), cat, fd, VIOLET)
                yy += 14
                if sel:
                    dd.rectangle((x0 + 18, yy, x1 - 18, yy + 54), fill=(58, 32, 40, 255))
                text(dd, (x0 + 34, yy + 24), title, fr, STRONG)
                text(dd, (x0 + 34, yy + 45), desc, fd, SOFT)
                yy += 84
            dd.line((x0 + 20, y1 - 46, x1 - 20, y1 - 46), fill=(50, 40, 60, 255))
            xx = x0 + 26
            for key, label in [("ctrl+o", "Cambiar modelo"), ("ctrl+r", "Refrescar"), ("ctrl+x", "Limpiar avisos")]:
                xx += text(dd, (xx, y1 - 18), key, font("monob", 13), FLESH) + 8
                xx += text(dd, (xx, y1 - 18), label, fd, SOFT) + 28
        overlay(im, a, console)
    return im.convert("RGB")


# ───────────────────────────── 3. AiRust ─────────────────────────────
AR_DUR = 11.0
APP = (52, 44, 572, 684)
TV = (640, 120, 1236, 455)
PIN = "5309"


def eye_icon(d, cx, cy, r):
    d.chord((cx - r, cy - r * 0.62, cx + r, cy + r * 0.62), 0, 360, fill=(36, 26, 34), outline=STRONG, width=2)
    d.ellipse((cx - r * 0.42, cy - r * 0.42, cx + r * 0.42, cy + r * 0.42), fill=FLESH)
    d.ellipse((cx - r * 0.17, cy - r * 0.17, cx + r * 0.17, cy + r * 0.17), fill=BASE)


def button(d, box, label, primary=True, pressed=0.0):
    fill = mix(FLESH, BLOOD, pressed) if primary else PANEL2
    d.rounded_rectangle(box, 6, fill=fill, outline=None if primary else LINE)
    cx, cy = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
    text(d, (cx, cy + 6), label, font("notob", 16 if primary else 15), (245, 232, 222) if primary else TEXT, "ms")


def cursor(d, x, y):
    pts = [(x, y), (x, y + 22), (x + 6, y + 17), (x + 10, y + 26), (x + 14, y + 24), (x + 10, y + 15), (x + 17, y + 15)]
    d.polygon(pts, fill=(240, 234, 228), outline=(20, 16, 24))


def tv_desktop(d, box, k, cur=None, win_dx=0):
    x0, y0, x1, y1 = box
    sky = mix((10, 8, 14), (34, 22, 44), k)
    d.rectangle(box, fill=sky)
    # barra de KDE (común a todos los escritorios virtuales) y dos ventanas
    d.rectangle((x0, y1 - 22, x1, y1), fill=mix((10, 8, 14), (22, 18, 30), k))
    for i in range(5):
        d.rounded_rectangle((x0 + 14 + i * 26, y1 - 17, x0 + 32 + i * 26, y1 - 5), 3, fill=mix((10, 8, 14), (60, 48, 72), k))
    wx = x0 + 40 + win_dx
    d.rectangle((wx, y0 + 34, wx + 250, y0 + 190), fill=mix((10, 8, 14), (18, 15, 24), k), outline=mix((10, 8, 14), (64, 52, 76), k))
    d.rectangle((wx, y0 + 34, wx + 250, y0 + 52), fill=mix((10, 8, 14), (30, 25, 38), k))
    for i, w in enumerate([150, 200, 120, 180, 90]):
        d.rectangle((wx + 12, y0 + 66 + i * 22, wx + 12 + w, y0 + 74 + i * 22), fill=mix((10, 8, 14), (FLESH if i == 0 else (110, 98, 120)), k))
    d.rectangle((x0 + 330, y0 + 70, x1 - 40, y1 - 50), fill=mix((10, 8, 14), (26, 21, 32), k), outline=mix((10, 8, 14), (64, 52, 76), k))
    d.ellipse((x0 + 400, y0 + 110, x0 + 470, y0 + 180), outline=mix((10, 8, 14), FLESH, k), width=3)
    text(d, (x0 + 360, y1 - 70), "Escritorio 1", font("noto", 13), mix((10, 8, 14), SOFT, k))
    if cur:
        cursor(d, *cur)


def frame_airust(t):
    im = BG.copy().convert("RGBA")
    d = ImageDraw.Draw(im)
    x0, y0, x1, y1 = APP
    # ventana de la app
    d.rounded_rectangle(APP, 12, fill=(16, 13, 21), outline=(48, 38, 58))
    d.rounded_rectangle((x0, y0, x1, y0 + 38), 12, fill=(23, 19, 30))
    d.rectangle((x0, y0 + 26, x1, y0 + 38), fill=(23, 19, 30))
    sending = t >= 6.7
    win_title = "Airust — enviando a la tele" if sending else ("Airust — preparando el envío…" if t >= 4.7 else "Airust — sin enviar")
    text(d, ((x0 + x1) / 2, y0 + 25), win_title, font("noto", 14), SOFT, "ms")
    eye_icon(d, x0 + 46, y0 + 82, 22)
    text(d, (x0 + 80, y0 + 92), "Airust", font("display", 34), STRONG)
    text(d, (x0 + 196, y0 + 90), "pantalla y escritorios a la tele", font("noto", 14), SOFT)
    d.line((x0 + 24, y0 + 122, x1 - 24, y0 + 122), fill=LINE, width=2)

    fx = font("noto", 16)
    fb = font("notob", 16)
    cx = x0 + 28
    yy = y0 + 160
    # 1) Búsqueda
    text(d, (cx, yy), "Tele", font("notob", 13), VIOLET)
    yy += 30
    if t < 1.4:
        text(d, (cx, yy), f"{spin(t)}  Buscando tu tele…", fx, TEXT)
    else:
        a = ramp(t, 1.4, 0.3)
        d.rounded_rectangle((cx - 6, yy - 24, x1 - 28, yy + 18), 6, fill=mix((16, 13, 21), PANEL2, a), outline=mix((16, 13, 21), FLESH, a))
        text(d, (cx + 8, yy + 2), "Philips 55PUS8400", fb, mix(BASE, STRONG, a))
        paired = "emparejada" if t >= 5.6 else "AirPlay · sin emparejar"
        text(d, (x1 - 40, yy + 2), paired, font("noto", 13), mix(BASE, GOOD if t >= 5.6 else SOFT, a), "rs")
    yy += 56

    # 2) Código / conexión / modo
    if t < 2.3:
        button(d, (cx, yy, cx + 210, yy + 44), "Enviar a la tele", True, ramp(t, 1.95, 0.12) * (1 - ramp(t, 2.15, 0.12)))
    elif t < 4.7:
        text(d, (cx, yy), "Código de la tele", font("notob", 13), VIOLET)
        text(d, (cx, yy + 28), "Escribe el código de 4 cifras que sale en la tele.", fx, TEXT)
        typed = sum(1 for k in range(4) if t >= 2.9 + k * 0.4)
        for k in range(4):
            bx = cx + k * 62
            on = k < typed
            d.rounded_rectangle((bx, yy + 48, bx + 50, yy + 106), 6, fill=PANEL2, outline=FLESH if k == typed else LINE, width=2)
            if on:
                text(d, (bx + 25, yy + 88), PIN[k], font("notob", 28), STRONG, "ms")
    else:
        text(d, (cx, yy), "Conexión", font("notob", 13), VIOLET)
        if t < 5.6:
            text(d, (cx, yy + 30), f"{spin(t)}  Conectando con la tele. Puede tardar medio minuto…", fx, TEXT)
        else:
            text(d, (cx, yy + 30), "✓ Conexión segura con la tele lista.", fx, GOOD)
        yy += 62
        a = ramp(t, 5.8, 0.3)
        if a > 0:
            text(d, (cx, yy), "¿Qué mandas?", font("notob", 13), mix(BASE, VIOLET, a))
            for i, label in enumerate(["Copiar mi pantalla", "Escritorios extra"]):
                ry = yy + 30 + i * 34
                sel = i == 1
                d.ellipse((cx, ry - 14, cx + 16, ry + 2), outline=mix(BASE, FLESH if sel else SOFT, a), width=2)
                if sel:
                    d.ellipse((cx + 4, ry - 10, cx + 12, ry - 2), fill=mix(BASE, FLESH, a))
                text(d, (cx + 28, ry), label, fx, mix(BASE, STRONG if sel else TEXT, a))
            text(d, (cx + 230, yy + 64), "¿Cuántos?", fx, mix(BASE, SOFT, a))
            d.rounded_rectangle((cx + 320, yy + 44, cx + 372, yy + 74), 5, fill=mix(BASE, PANEL2, a), outline=mix(BASE, LINE, a))
            text(d, (cx + 346, yy + 66), "2", fb, mix(BASE, STRONG, a), "ms")
            yy += 104
            if not sending:
                button(d, (cx, yy, cx + 210, yy + 44), "Enviar a la tele", True, ramp(t, 6.4, 0.12) * (1 - ramp(t, 6.6, 0.1)))
            else:
                msg = "Enviando 2 escritorio(s) virtual(es)…" if t < 7.6 else "En la tele. Lleva el ratón hacia la derecha para pasar a los escritorios."
                for i, l in enumerate(wrap(msg, fx, x1 - cx - 30)):
                    text(d, (cx, yy + 20 + i * 24), l, fx, TEXT)
                button(d, (cx, yy + 64, cx + 340, yy + 104), "Devolver a la pantalla del ordenador", False)

    # píldora inferior de estado
    pill = "enviando a la tele" if sending else ("conectando…" if t >= 4.7 else "sin enviar")
    pw = text_w(pill, font("noto", 14)) + 54
    px = (x0 + x1) / 2 - pw / 2
    d.rounded_rectangle((px, y1 - 52, px + pw, y1 - 20), 16, fill=PANEL2, outline=LINE)
    dot = GOOD if sending else (FLESH if t >= 4.7 else SOFT)
    d.ellipse((px + 16, y1 - 41, px + 26, y1 - 31), fill=dot)
    text(d, (px + 36, y1 - 30), pill, font("noto", 14), TEXT)

    # La tele
    tx0, ty0, tx1, ty1 = TV
    d.rounded_rectangle((tx0 - 14, ty0 - 14, tx1 + 14, ty1 + 24), 10, fill=(8, 7, 10), outline=(40, 34, 46))
    d.polygon([((tx0 + tx1) / 2 - 70, ty1 + 24), ((tx0 + tx1) / 2 + 70, ty1 + 24), ((tx0 + tx1) / 2 + 110, ty1 + 74), ((tx0 + tx1) / 2 - 110, ty1 + 74)], fill=(20, 17, 24))
    d.rectangle((tx0 + 140, ty1 + 74, tx1 - 140, ty1 + 80), fill=(30, 26, 36))
    text(d, ((tx0 + tx1) / 2, ty1 + 16), "PHILIPS", font("notob", 11), (90, 84, 96), "ms")
    if t < 2.3:
        d.rectangle(TV, fill=(6, 5, 8))
        text(d, ((tx0 + tx1) / 2, (ty0 + ty1) / 2), "AirPlay", font("noto", 18), (60, 54, 66), "ms")
    elif t < 4.7:
        d.rectangle(TV, fill=(18, 18, 22))
        a = ramp(t, 2.3, 0.3)
        text(d, ((tx0 + tx1) / 2, ty0 + 120), "Introduce este código en tu dispositivo", font("noto", 18), mix((18, 18, 22), TEXT, a), "ms")
        text(d, ((tx0 + tx1) / 2, ty0 + 200), "  ".join(PIN), font("notob", 54), mix((18, 18, 22), (240, 240, 240), a), "ms")
    elif not sending:
        d.rectangle(TV, fill=(6, 5, 8))
        text(d, ((tx0 + tx1) / 2, (ty0 + ty1) / 2), f"{spin(t)}", font("noto", 26), (90, 84, 96), "ms")
    else:
        k = ramp(t, 6.8, 0.6)
        # el ratón cruza el borde derecho del portátil y aparece en la tele
        cur = None
        if t >= 8.2:
            p = ease((t - 8.2) / 1.2)
            cur = (tx0 + 20 + p * 120, ty0 + 60 + p * 10)
        tv_desktop(d, TV, k, cur, win_dx=int(ease((t - 9.0) / 1.0) * 60) if t >= 9.0 else 0)
    if sending and 7.6 <= t < 8.2:
        p = ease((t - 7.6) / 0.6)
        cursor(d, 440 + p * 150, 520 - p * 120)

    # brillo de la pantalla de la tele
    return im.convert("RGB")


# ───────────────────────────── salida ─────────────────────────────
VIDEOS = {
    "workindicator": (frame_workindicator, WI_DUR, 9.0),
    "missioncontrol": (frame_missioncontrol, MC_DUR, 8.5),
    "airust": (frame_airust, AR_DUR, 9.6),
}


def has_encoder(name):
    out = subprocess.run(["ffmpeg", "-hide_banner", "-encoders"], capture_output=True, text=True).stdout
    return name in out


def render(name):
    global BG
    BG = background()
    fn, dur, poster_t = VIDEOS[name]
    OUT.mkdir(parents=True, exist_ok=True)
    raw = OUT / f".{name}.mkv"
    n = int(dur * FPS)
    enc = subprocess.Popen(
        ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
         "-i", "-", "-c:v", "ffv1", str(raw)], stdin=subprocess.PIPE)
    fade = 0.35
    for i in range(n):
        t = i / FPS
        im = fn(t)
        k = min(clamp(t / fade), clamp((dur - t) / fade))
        if k < 1:
            im = Image.blend(Image.new("RGB", (W, H), BASE), im, k)
        enc.stdin.write(im.tobytes())
    enc.stdin.close()
    enc.wait()
    fn(poster_t).save(OUT / f"{name}-poster.webp", quality=82, method=6)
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
    # FRAMES=<dir>: solo fotogramas sueltos en ese directorio, para revisar el encuadre
    import os
    frames = os.environ.get("FRAMES")
    for nm in sys.argv[1:] or list(VIDEOS):
        if frames:
            BG = background()
            fn, dur, _ = VIDEOS[nm]
            for s in [1.0, 3.2, 4.5, 6.2, 8.0, 9.8]:
                fn(min(s, dur - 0.5)).save(f"{frames}/{nm}-{s:.1f}.png")
        else:
            render(nm)
