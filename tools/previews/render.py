#!/usr/bin/env python3
"""Genera los vídeos de la sección Proyectos (OpenCode plugins y AiRust).

Los dos plugins son recreaciones fotograma a fotograma de la TUI de OpenCode con los textos reales
de su código. AiRust usa pantallas reales de airust-gui 0.19.7 (tools/previews/airust/, sacadas con
su modo `--captura … --escena …` y la tele de casa); aquí solo se enmarcan y se añade el puntero.
Así los vídeos son nítidos, ligeros y se pueden regenerar idénticos.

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


def ar_window(scene_a, scene_b, k):
    """Ventana completa (barra de título real + contenido), fundiendo de una escena a otra."""
    content = ar_img(scene_a) if scene_b is None or k <= 0 else Image.blend(ar_img(scene_a), ar_img(scene_b), ease(k))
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


def frame_airust(t):
    im = BG.copy().convert("RGBA")
    # escena actual y fundido con la siguiente en los últimos 0,3 s
    idx = max(i for i, sc in enumerate(AR_SCENES) if sc[1] <= t)
    name = AR_SCENES[idx][0]
    nxt = AR_SCENES[idx + 1] if idx + 1 < len(AR_SCENES) else None
    # cambio seco entre pantallas, como en la app
    win = ar_window(name, None, 0).resize((AR_W, AR_H), Image.LANCZOS)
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


def cursor(d, x, y):
    pts = [(x, y), (x, y + 22), (x + 6, y + 17), (x + 10, y + 26), (x + 14, y + 24), (x + 10, y + 15), (x + 17, y + 15)]
    d.polygon(pts, fill=(240, 234, 228), outline=(20, 16, 24))


# ───────────────────────────── salida ─────────────────────────────
VIDEOS = {
    "workindicator": (frame_workindicator, WI_DUR, 9.0),
    "missioncontrol": (frame_missioncontrol, MC_DUR, 8.5),
    "airust": (frame_airust, AR_DUR, 9.9),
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
