#!/usr/bin/env python3
"""Genera los vídeos de los dos plugins de OpenCode de la sección Proyectos.

No son maquetas dibujadas: se arranca la TUI real de OpenCode en tmux, con los dos plugins
instalados (work-indicator y mission-control), en un HOME aislado y contra un proveedor local
simulado que responde en streaming. Así no se toca la configuración del usuario, ni su estado,
ni se gasta cuota. Los textos de la tarea son de demo (un proyecto inventado).

  workindicator   una sesión trabajando: spinner y tiempo en el pie, en el título de la
                  pestaña y en la sección Status de la barra lateral; al acabar, "✓ done".
  missioncontrol  el primer modelo contesta 429 (cuota agotada): toast "Cambio automático de
                  modelo", cambio al siguiente modelo sano, la sesión continúa sola y la
                  consola /control enseña el modelo aparcado y el registro.

Uso:  python3 tools/previews/opencode.py
Salida: static/assets/projects/{workindicator,missioncontrol}.{webm,mp4} y *-poster.webp
Requiere: opencode, tmux, git, Pillow, ffmpeg y los dos plugins en
~/.config/opencode/plugins/{work-indicator,mission-control} (este último con el último commit
de la rama con el arreglo del pie).
"""
import json, os, re, shutil, subprocess, sys, threading, time, unicodedata
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "static" / "assets" / "projects"
WORK = Path(os.environ.get("PREVIEW_WORK", Path.home() / ".cache/oc-demo-previews"))
PLUGINS = Path.home() / ".config" / "opencode" / "plugins"
TMUX = ["tmux", "-L", "ocdemo"]
COLS, ROWS = 160, 42

# ───────────────────────────── proveedor local simulado ─────────────────────────────
def sse(delta, finish=None):
    d = {"id": "chatcmpl-1", "object": "chat.completion.chunk", "created": int(time.time()), "model": "demo",
         "choices": [{"index": 0, "delta": delta, "finish_reason": finish}]}
    return ("data: " + json.dumps(d) + "\n\n").encode()


def text_of(m):
    c = m.get("content")
    if isinstance(c, str):
        return c
    if isinstance(c, list):
        return "".join(p.get("text", "") for p in c if isinstance(p, dict))
    return ""


class FakeLLM(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *a):
        pass

    def send(self, code, body, ctype):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        self.send(200, json.dumps({"object": "list", "data": [{"id": "demo-1", "object": "model"}]}).encode(), "application/json")

    def do_POST(self):
        n = int(self.headers.get("Content-Length", "0"))
        req = json.loads(self.rfile.read(n) or b"{}")
        model, msgs = req.get("model"), req.get("messages", [])
        if not self.path.endswith("/chat/completions"):
            return self.send(404, b"{}", "application/json")
        sys_txt = " ".join(text_of(m) for m in msgs if m.get("role") == "system")
        if "name conversations" in sys_txt.lower():
            user = [text_of(m) for m in msgs if m.get("role") == "user"][-1].lower()
            title = ("Cloudflare Pages deploy and previews" if "cloudflare" in user
                     else "Add tests to the config parser" if ("parser" in user or "tests" in user) else "Demo task")
            return self.send(200, sse({"role": "assistant", "content": title}) + sse({}, "stop") + b"data: [DONE]\n\n", "text/event-stream")
        if model == "flaky-1":
            err = {"error": {"message": "Free usage limit reached. Quota exhausted for this model.",
                             "type": "insufficient_quota", "code": "insufficient_quota"}}
            return self.send(429, json.dumps(err).encode(), "application/json")
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Connection", "close")
        self.end_headers()

        def out(delta, finish=None, delay=0.0):
            self.wfile.write(sse(delta, finish)); self.wfile.flush()
            if delay:
                time.sleep(delay)

        def words(text, pace):
            for tok in text.split(" "):
                out({"content": tok + " "}, None, pace)

        def read_call(cid, path):
            out({"tool_calls": [{"index": 0, "id": cid, "type": "function", "function": {"name": "read", "arguments": ""}}]})
            out({"tool_calls": [{"index": 0, "function": {"arguments": json.dumps({"filePath": path})}}]})
            out({}, "tool_calls")

        try:
            self.wfile.write(b": keepalive\n\n"); self.wfile.flush()
            users = [text_of(m) for m in msgs if m.get("role") == "user"]
            ntool = sum(1 for m in msgs if m.get("role") == "tool")
            tests = any("tests" in u.lower() or "parser" in u.lower() for u in users)
            if tests:
                if ntool == 0:
                    out({"role": "assistant", "content": ""})
                    words("I'll start by reading the parser and its tests.", 0.18)
                    time.sleep(0.4); read_call("call_1", "internal/config/parse.go")
                elif ntool == 1:
                    words("Now I'll write table-driven tests for the happy path and the error cases.", 0.18)
                    time.sleep(0.3); read_call("call_2", "internal/config/parse_test.go")
                else:
                    words("Done. The parser now has table tests covering valid lines, comments, missing separators and non-numeric values.", 0.16)
                    out({}, "stop")
            else:
                if ntool == 0:
                    out({"role": "assistant", "content": ""})
                    words("Let me look at the deployment workflow and the Terraform config first.", 0.18)
                    time.sleep(0.4); read_call("call_1", "infra/main.tf")
                elif ntool == 1:
                    words("I'll add a deploy job using wrangler pages deploy with the branch as preview name, and keep Terraform for the project.", 0.17)
                    time.sleep(0.4); read_call("call_2", ".github/workflows/deploy.yml")
                else:
                    words("Done. Every branch now gets its own preview URL and merging into main publishes the site.", 0.17)
                    out({}, "stop")
            self.wfile.write(b"data: [DONE]\n\n"); self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError):
            pass


# ───────────────────────────── proyecto de demo y HOME aislado ─────────────────────────────
FILES = {
    "infra/main.tf": '''terraform {
  required_providers {
    cloudflare = { source = "cloudflare/cloudflare", version = "~> 5.0" }
  }
}

variable "account_id" { type = string }

resource "cloudflare_pages_project" "site" {
  account_id        = var.account_id
  name              = "demo-site"
  production_branch = "main"
}
''',
    ".github/workflows/deploy.yml": '''name: deploy
on: { push: { branches: ['**'] } }
jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - run: go test ./...
''',
    "internal/config/parse.go": '''package config

import (
	"fmt"
	"strconv"
	"strings"
)

// Parse reads "key=value" lines; blank lines and # comments are ignored.
func Parse(src string) (map[string]int, error) {
	out := map[string]int{}
	for i, line := range strings.Split(src, "\\n") {
		line = strings.TrimSpace(line)
		if line == "" || strings.HasPrefix(line, "#") {
			continue
		}
		k, v, ok := strings.Cut(line, "=")
		if !ok {
			return nil, fmt.Errorf("line %d: missing '='", i+1)
		}
		n, err := strconv.Atoi(strings.TrimSpace(v))
		if err != nil {
			return nil, fmt.Errorf("line %d: %w", i+1, err)
		}
		out[strings.TrimSpace(k)] = n
	}
	return out, nil
}
''',
    "go.mod": "module example.com/demo\n\ngo 1.26\n",
    "README.md": "# demo-site\n\nA small static site.\n",
}


def demo_project(name, config):
    d = WORK / name
    if not (d / ".git").exists():
        d.mkdir(parents=True, exist_ok=True)
        for rel, txt in FILES.items():
            (d / rel).parent.mkdir(parents=True, exist_ok=True)
            (d / rel).write_text(txt)
        subprocess.run(["git", "init", "-q", "-b", "main"], cwd=d, check=True)
        subprocess.run(["git", "add", "-A"], cwd=d, check=True)
        subprocess.run(["git", "-c", "user.name=demo", "-c", "user.email=demo@example.com", "commit", "-qm", "init"], cwd=d, check=True)
    (d / "opencode.json").write_text(json.dumps(config, indent=2))
    return d


BASE = "http://127.0.0.1:8787/v1"
WI_CONFIG = {
    "$schema": "https://opencode.ai/config.json", "model": "demo/demo-1",
    "providers": {"demo": {"name": "Demo local", "package": "@ai-sdk/openai-compatible",
                           "settings": {"baseURL": BASE, "apiKey": "x"},
                           "models": {"demo-1": {"name": "Demo 1"}}}}}
MC_CONFIG = {
    "$schema": "https://opencode.ai/config.json", "model": "flaky/flaky-1",
    "providers": {
        "flaky": {"name": "Demo Free", "package": "@ai-sdk/openai-compatible",
                  "settings": {"baseURL": BASE, "apiKey": "x"},
                  "models": {"flaky-1": {"name": "flash-free"}}},
        # El primer eslabón de la cadena por defecto de mission-control, servido en local:
        # tras aparcar flaky-1 la sesión cambia aquí y continúa sola.
        "opencode": {"name": "OpenCode Zen", "package": "@ai-sdk/openai-compatible",
                     "settings": {"baseURL": BASE, "apiKey": "x"},
                     "models": {"deepseek-v4.1-flash-free": {"name": "DeepSeek V4.1 Flash Free"}}},
    },
}


def setup_home(name):
    home = WORK / f"home-{name}"
    if home.exists():
        shutil.rmtree(home)
    cfg = home / ".config/opencode"
    pdir = cfg / "plugins"
    pdir.mkdir(parents=True)
    (home / "run").mkdir(mode=0o700)
    (pdir / "work-indicator").symlink_to(PLUGINS / "work-indicator")
    (pdir / "mission-control").symlink_to(PLUGINS / "mission-control")
    cli = {"$schema": "https://opencode.ai/v2/cli.json", "animations": True,
           "plugins": [{"package": "./plugins/work-indicator", "options": {"closeButton": False}},
                       {"package": "./plugins/mission-control"}]}
    (cfg / "cli.json").write_text(json.dumps(cli, indent=2))
    return home


def tmux(*args):
    return subprocess.run(TMUX + list(args), capture_output=True, text=True)


def pane():
    return tmux("capture-pane", "-t", "ocdemo", "-e", "-p").stdout


def start_scenario(name, cwd):
    tmux("kill-session", "-t", "ocdemo")
    time.sleep(0.4)
    home = setup_home(name)
    env = {"HOME": str(home), "XDG_CONFIG_HOME": str(home / ".config"), "XDG_DATA_HOME": str(home / ".local/share"),
           "XDG_STATE_HOME": str(home / ".local/state"), "XDG_CACHE_HOME": str(home / ".cache"),
           "XDG_RUNTIME_DIR": str(home / "run"), "COLORTERM": "truecolor"}
    envs = " ".join(f"{k}='{v}'" for k, v in env.items())
    cmd = f"cd {cwd} && env {envs} opencode --standalone --auto"
    tmux("-f", "/dev/null", "new-session", "-d", "-s", "ocdemo", "-x", str(COLS), "-y", str(ROWS), "-e", "COLORTERM=truecolor", cmd)
    for _ in range(100):
        time.sleep(0.2)
        if "Ask anything" in pane():
            time.sleep(1.2)
            return
    raise SystemExit(f"{name}: la TUI no arrancó")


def send(text):
    tmux("send-keys", "-t", "ocdemo", "-l", text)
    time.sleep(0.05)
    tmux("send-keys", "-t", "ocdemo", "Enter")


def record(path, duration=None, until_done=False, extra=0.0, dt=0.12):
    frames, t0, done_at = [], time.time(), None
    while True:
        t = time.time() - t0
        p = pane()
        frames.append({"t": round(t, 3), "pane": p})
        if until_done and done_at is None and ("✓ done" in p or "✗ failed" in p):
            done_at = t
        if until_done:
            if done_at is not None and t >= done_at + extra:
                break
            if t > 60:
                break
        elif duration is not None and t >= duration:
            break
        time.sleep(max(0.0, dt - (time.time() - t0 - t)))
    path.write_text("\n".join(json.dumps(f) for f in frames))
    return frames


def capture():
    WORK.mkdir(parents=True, exist_ok=True)
    if not (PLUGINS / "work-indicator").exists() or not (PLUGINS / "mission-control").exists():
        raise SystemExit("faltan los plugins en ~/.config/opencode/plugins/{work-indicator,mission-control}")
    wi = demo_project("infra-wi", WI_CONFIG)
    mc = demo_project("infra-mc", MC_CONFIG)
    srv = ThreadingHTTPServer(("127.0.0.1", 8787), FakeLLM)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        start_scenario("wi", wi)
        send("Add a Cloudflare Pages deploy to the workflow and keep a preview URL per branch")
        record(WORK / "cap-wi.jsonl", until_done=True, extra=2.6)
        tmux("kill-session", "-t", "ocdemo")

        start_scenario("mc", mc)
        send("Add table tests to the config parser and cover the error paths")
        record(WORK / "cap-mc.jsonl", until_done=True, extra=1.2)
        time.sleep(0.2)
        send("/control")
        record(WORK / "cap-mc-console.jsonl", duration=3.4)
        tmux("kill-session", "-t", "ocdemo")
    finally:
        srv.shutdown()


# ───────────────────────────── ANSI → imagen ─────────────────────────────
OUT_W, OUT_H = 1280, 720
FONT = "/usr/share/fonts/google-noto/NotoSansMono-Regular.ttf"
BOLD = "/usr/share/fonts/google-noto/NotoSansMono-Bold.ttf"
SYM = "/usr/share/fonts/google-noto/NotoSansSymbols2-Regular.ttf"
SIZE, CH = 14, 17.0
BG, FG = (8, 8, 8), (230, 230, 230)
_fonts, _fallback = {}, {}


def font(path, size=SIZE):
    if (path, size) not in _fonts:
        _fonts[(path, size)] = ImageFont.truetype(path, size)
    return _fonts[(path, size)]


ADV = font(FONT).getlength("M")


def has_glyph(f, ch):
    key = (id(f), ch)
    if key not in _fallback:
        notdef = f.getmask("\U0010fffd")
        m = f.getmask(ch)
        _fallback[key] = ch == " " or not (m.size == notdef.size and bytes(m) == bytes(notdef))
    return _fallback[key]


def xterm256(n):
    base = [(0, 0, 0), (205, 49, 49), (13, 188, 121), (229, 229, 16), (36, 114, 200), (188, 63, 188), (17, 168, 205), (229, 229, 229),
            (102, 102, 102), (241, 76, 76), (35, 209, 139), (245, 245, 67), (59, 142, 234), (214, 112, 214), (41, 184, 219), (255, 255, 255)]
    if n < 16:
        return base[n]
    if n < 232:
        n -= 16
        conv = lambda v: 0 if v == 0 else 55 + v * 40
        return (conv(n // 36), conv((n // 6) % 6), conv(n % 6))
    v = 8 + (n - 232) * 10
    return (v, v, v)


def parse_ansi(text):
    """Filas de celdas: (ch, fg, bg, bold, dim, italic, underline, reverse)."""
    rows = []
    for raw in text.split("\n"):
        fg, bg = FG, BG
        bold = dim = italic = underline = reverse = False
        cells, i = [], 0
        while i < len(raw):
            if raw[i] == "\x1b" and i + 1 < len(raw) and raw[i + 1] == "[":
                m = re.match(r"\x1b\[([0-9;]*)m", raw[i:])
                if not m:
                    i += 1
                    continue
                params = [int(x) for x in m.group(1).split(";") if x != ""] or [0]
                j = 0
                while j < len(params):
                    p = params[j]
                    if p == 0:
                        fg, bg, bold, dim, italic, underline, reverse = FG, BG, False, False, False, False, False
                    elif p == 1: bold = True
                    elif p == 2: dim = True
                    elif p == 3: italic = True
                    elif p == 4: underline = True
                    elif p == 7: reverse = True
                    elif p == 22: bold = dim = False
                    elif p == 23: italic = False
                    elif p == 24: underline = False
                    elif p == 27: reverse = False
                    elif p == 39: fg = FG
                    elif p == 49: bg = BG
                    elif 30 <= p <= 37: fg = xterm256(p - 30)
                    elif 90 <= p <= 97: fg = xterm256(p - 90 + 8)
                    elif 40 <= p <= 47: bg = xterm256(p - 40)
                    elif 100 <= p <= 107: bg = xterm256(p - 100 + 8)
                    elif p == 38 and j + 1 < len(params) and params[j + 1] == 2:
                        fg = tuple(params[j + 2:j + 5]); j += 4
                    elif p == 48 and j + 1 < len(params) and params[j + 1] == 2:
                        bg = tuple(params[j + 2:j + 5]); j += 4
                    elif p == 38 and j + 1 < len(params) and params[j + 1] == 5:
                        fg = xterm256(params[j + 2]); j += 2
                    elif p == 48 and j + 1 < len(params) and params[j + 1] == 5:
                        bg = xterm256(params[j + 2]); j += 2
                    j += 1
                i += len(m.group(0))
                continue
            cells.append((raw[i], fg, bg, bold, dim, italic, underline, reverse))
            i += 1
        rows.append(cells)
    while len(rows) < ROWS:
        rows.append([])
    return rows[:ROWS]


def render_pane(text):
    rows = parse_ansi(text)
    f_reg, f_bold, f_sym = font(FONT), font(BOLD), font(SYM)
    native_w, native_h = round(COLS * ADV) + 2, round(ROWS * CH) + 2
    im = Image.new("RGB", (native_w, native_h), BG)
    d = ImageDraw.Draw(im)
    for ry, cells in enumerate(rows):
        y = ry * CH
        cx = 0
        while cx < len(cells):  # fondos por tramos
            bg = cells[cx][2]
            x2 = cx
            while x2 < len(cells) and cells[x2][2] == bg:
                x2 += 1
            if bg != BG:
                d.rectangle((cx * ADV, y, x2 * ADV - 0.01, y + CH - 0.5), fill=bg)
            cx = x2
        cx = 0
        while cx < len(cells):  # texto: tramos con el mismo estilo
            ch, fg, bg, bold, dim, italic, underline, reverse = cells[cx]
            color = tuple(int(v * 0.62) for v in fg) if dim else fg
            if reverse:
                color, bg = bg, color
            k = cx
            run = ""
            while k < len(cells):
                c2 = cells[k]
                if c2[1:] != cells[cx][1:] or c2[0] != " " and (not has_glyph(f_bold if bold else f_reg, c2[0]) or unicodedata.east_asian_width(c2[0]) in "WF"):
                    break
                run += c2[0]
                k += 1
            if k == cx:  # glifo que no está en la fuente principal
                d.text((round(cx * ADV), y + 1), ch, font=f_sym, fill=color)
                cx += 1
                continue
            if run.strip():
                f_use = f_bold if bold else f_reg
                d.text((round(cx * ADV), y + 1), run, font=f_use, fill=color)
                if underline:
                    d.line((cx * ADV, y + CH - 2, cx * ADV + d.textlength(run, font=f_use), y + CH - 2), fill=color, width=1)
            cx = k
    s = OUT_W / native_w
    new_h = round(native_h * s)
    out = Image.new("RGB", (OUT_W, OUT_H), BG)
    out.paste(im.resize((OUT_W, new_h), Image.LANCZOS), (0, (OUT_H - new_h) // 2))
    return out


# ───────────────────────────── codificación ─────────────────────────────
def load(name):
    return [json.loads(l) for l in open(WORK / name)]


def pick(frames, t):
    lo, hi = 0, len(frames) - 1
    while lo < hi:
        mid = (lo + hi + 1) // 2
        if frames[mid]["t"] <= t:
            lo = mid
        else:
            hi = mid - 1
    return lo


def has_encoder(name):
    return name in subprocess.run(["ffmpeg", "-hide_banner", "-encoders"], capture_output=True, text=True).stdout


def encode(name, frames, poster_t):
    OUT.mkdir(parents=True, exist_ok=True)
    duration, n = frames[-1]["t"], int(frames[-1]["t"] * 30)
    raw = OUT / f".{name}.mkv"
    enc = subprocess.Popen(
        ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{OUT_W}x{OUT_H}", "-r", "30",
         "-i", "-", "-c:v", "ffv1", str(raw)], stdin=subprocess.PIPE)
    cache, last_idx, last_im = {}, -1, None
    fade = 0.4
    for i in range(n):
        t = i / 30
        idx = pick(frames, t)
        if idx != last_idx:
            key = frames[idx]["pane"]
            if key not in cache:
                cache[key] = render_pane(key)
            last_im, last_idx = cache[key], idx
        im = last_im
        k = min(max(0.0, min(1.0, t / fade)), max(0.0, min(1.0, (duration - t) / fade)))
        if k < 1:
            im = Image.blend(Image.new("RGB", (OUT_W, OUT_H), BG), im, k)
        enc.stdin.write(im.tobytes())
    enc.stdin.close(); enc.wait()
    render_pane(frames[pick(frames, poster_t)]["pane"]).save(OUT / f"{name}-poster.webp", quality=84, method=6)
    webm, mp4 = OUT / f"{name}.webm", OUT / f"{name}.mp4"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(raw), "-c:v", "libvpx-vp9", "-b:v", "0", "-crf", "34",
                    "-row-mt", "1", "-deadline", "good", "-cpu-used", "2", "-pix_fmt", "yuv420p", "-an", str(webm)], check=True)
    base = ["ffmpeg", "-y", "-loglevel", "error", "-i", str(raw)]
    tail = ["-profile:v", "high", "-pix_fmt", "yuv420p", "-movflags", "+faststart", "-an", str(mp4)]
    nv = ["-c:v", "h264_nvenc", "-preset", "p7", "-rc", "vbr", "-cq", "30", "-b:v", "0"]
    x264 = ["-c:v", "libx264", "-preset", "slow", "-crf", "24"]
    if not (has_encoder("h264_nvenc") and subprocess.run(base + nv + tail, capture_output=True).returncode == 0):
        subprocess.run(base + x264 + tail, check=True)
    raw.unlink()
    for p in (webm, mp4, OUT / f"{name}-poster.webp"):
        print(f"{p.relative_to(ROOT)}  {p.stat().st_size // 1024} KB")


def main():
    capture()
    encode("workindicator", load("cap-wi.jsonl"), 5.2)
    mc = load("cap-mc.jsonl")
    off = mc[-1]["t"] + 0.35
    console = [{"t": round(c["t"] + off, 3), "pane": c["pane"]} for c in load("cap-mc-console.jsonl")]
    encode("missioncontrol", mc + console, 2.0)


if __name__ == "__main__":
    main()
