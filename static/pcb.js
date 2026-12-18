// The page background: a circuit board whose traces rain down like the code in The Matrix.
// Traces wander independently and braid together through curved branches. Instead of digits
// they carry bits: a ring is a 0, a filled pad is a 1. Pulses run down the traces as the page scrolls.
// The palette is Ominous violet and plum over a black solder mask.
const P = 15, ROWS = 96, TILE = P * ROWS; // grid pitch, and the height after which the board repeats
const SPARE = 240, STEP = 1000 / 30; // pulse texture refresh; the canvases themselves track scroll on every animation frame
const DRIFT = 0.45; // the board moves slower than the text, so it reads as something behind it
const COLOURS = {
  violet: { trace: '#221836', pad: '#35264f', pulse: '150,112,214' }, // the brand purple
  plum: { trace: '#2d1a2c', pad: '#432640', pulse: '190,108,168' }, // the red seams, toned down
};

let seed;
const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
const pick = (a, b) => a + Math.floor(rnd() * (b - a + 1));

// One bus: several lanes that share the same turns. Its room to dodge is the gap on its right,
// so two buses never touch.
function bus(x0, lanes, room) {
  const shift = new Array(ROWS + 1).fill(0); // lanes moved to the right at each row
  for (let row = pick(3, 20), at = 0; row < ROWS - room - 4; row += pick(9, 26)) {
    const to = pick(0, room), step = Math.sign(to - at);
    for (let i = 1; i <= Math.abs(to - at); i++) shift[row + i] = at + step * i;
    shift.fill(to, row + Math.abs(to - at));
    at = to;
  }
  // come back to the start before the board repeats
  for (let i = 0; i <= room; i++) shift[ROWS - i] = Math.min(shift[ROWS - i], i);
  const metal = rnd() < 0.2 ? 'plum' : 'violet';
  return Array.from({ length: lanes }, (_, k) => {
    const cuts = [], bits = [];
    const phase = rnd() * Math.PI * 2, drift = 0.3 + rnd() * 0.18;
    if (rnd() < 0.6) { const a = pick(6, ROWS - 30); cuts.push([a, a + pick(3, 14)]) } // where the trace dives to another layer
    for (let r = pick(2, 14); r < ROWS - 2; r += pick(5, 19)) for (let n = pick(1, 5); n-- && r < ROWS - 2; r++) {
      if (shift[r] === shift[r - 1] && shift[r] === shift[r + 1] && !cuts.some(([a, b]) => r >= a - 1 && r <= b + 1)) bits.push({ r, one: rnd() < 0.5 });
    }
    return {
      metal, cuts, bits, lit: new Map(bits.map(({ r, one }) => [r, one])),
      x: r => {
        const row = ((r % ROWS) + ROWS) % ROWS, cycle = row / ROWS * Math.PI * 2;
        const sway = Math.sin(cycle + phase) * drift + Math.sin(cycle * 2 - phase * 0.7) * 0.17;
        return (x0 + k + shift[row] + sway) * P + 0.5;
      },
      cut: r => cuts.some(([a, b]) => r >= a && r < b),
      // pulses: where they start, how long they are and how fast they fall
      pulses: rnd() < 0.34 ? [{ at: rnd() * ROWS, length: pick(9, 22), pace: 0.5 + rnd() * 0.9, power: 0.3 + rnd() * 0.35 }] : [],
    };
  });
}

function pad(g, x, y, one, colour) {
  g.fillStyle = g.strokeStyle = colour;
  g.beginPath();
  if (one) { g.roundRect(x - 2.5, y - 4.5, 5, 9, 2); g.fill() } else { g.arc(x, y, 3.2, 0, 7); g.lineWidth = 1.5; g.stroke() }
}

function etchedTrace(g, path, metal) {
  const plum = metal === 'plum';
  const glow = plum ? 'rgba(190,108,168,.24)' : 'rgba(150,112,214,.24)';
  const body = plum ? 'rgba(203,112,174,.82)' : 'rgba(161,124,224,.84)';
  const edge = plum ? 'rgba(255,190,220,.72)' : 'rgba(218,198,255,.72)';
  g.save();
  g.lineCap = g.lineJoin = 'round';
  g.strokeStyle = glow; g.lineWidth = 7; g.shadowColor = glow; g.shadowBlur = 9; g.stroke(path);
  g.shadowBlur = 0; g.strokeStyle = body; g.lineWidth = 2.8; g.stroke(path);
  g.strokeStyle = edge; g.lineWidth = 0.8; g.stroke(path);
  g.restore();
}

function via(g, x, y, metal) {
  const colour = metal === 'plum' ? '#d77ab5' : '#aa8be7';
  g.save();
  g.shadowColor = colour; g.shadowBlur = 7;
  g.fillStyle = '#0e0b13'; g.strokeStyle = colour; g.lineWidth = 1.7;
  g.beginPath(); g.arc(x, y, 4.8, 0, Math.PI * 2); g.fill(); g.stroke();
  g.shadowBlur = 0; g.lineWidth = 0.8; g.strokeStyle = 'rgba(241,218,255,.78)';
  g.beginPath(); g.arc(x, y, 2.3, 0, Math.PI * 2); g.stroke();
  g.fillStyle = colour; g.beginPath(); g.arc(x, y, 0.9, 0, Math.PI * 2); g.fill();
  g.restore();
}

// Curved cross-links turn the long traces into one connected mesh instead of parallel roads.
function weave(g, lanes, tiles) {
  for (let i = 0; i < lanes.length - 1; i++) {
    if (rnd() > 0.62) continue;
    const span = pick(1, Math.min(8, lanes.length - i - 1)), from = lanes[i], to = lanes[i + span];
    const start = pick(6, ROWS - 27), length = pick(8, 21), end = start + length;
    if (from.cut(start) || to.cut(end)) continue;
    const x1 = from.x(start), x2 = to.x(end), y1 = start * P, y2 = end * P;
    const bend = (rnd() - 0.5) * Math.max(P * 2, Math.abs(x2 - x1) * 0.65);
    for (let tile = 0; tile < tiles; tile++) {
      const offset = tile * TILE, a = y1 + offset, b = y2 + offset, path = new Path2D();
      path.moveTo(x1, a);
      path.bezierCurveTo(x1 + bend, a + (b - a) * 0.32, x2 + bend, b - (b - a) * 0.32, x2, b);
      etchedTrace(g, path, from.metal);
      via(g, x1, a, from.metal); via(g, x2, b, to.metal);
    }
    // Occasional side branch: a trace forks into another run and ends at a solder pad.
    if (rnd() < 0.58 && span > 1) {
      const branch = lanes[i + Math.max(1, Math.floor(span / 2))], row = start + Math.floor(length * 0.55);
      if (!branch.cut(row)) for (let tile = 0; tile < tiles; tile++) {
        const y = row * P + tile * TILE, x = branch.x(row), path = new Path2D();
        path.moveTo((x1 + x2) / 2 + bend * 0.75, y);
        path.quadraticCurveTo(x, y + P * 2, x, y + P * 4);
        etchedTrace(g, path, branch.metal); via(g, x, y + P * 4, branch.metal);
      }
    }
  }
}

export function board(still, rain, calm) {
  const a = still.getContext('2d', { alpha: false }), b = rain.getContext('2d');
  // With reduced motion there is no parallax: the board scrolls with the page like any background
  const SPEED = calm ? 1 : DRIFT;
  let w = 0, h = 0, lanes = [], time = 0, last = 0, ticking = false, rainTop = NaN, rainAt = 0, later = 0, scrollFrame = 0;

  function lay() {
    w = innerWidth; h = innerHeight;
    const ratio = Math.min(1.5, devicePixelRatio || 1); // a 2x board is ~50 MB for a dim background
    still.width = w * ratio; still.height = (h + TILE) * ratio;
    still.style.height = h + TILE + 'px';
    rain.width = w; rain.height = h + 2 * SPARE;
    rain.style.height = h + 2 * SPARE + 'px';
    seed = 4242; // the same board on every visit
    lanes = [];
    for (let x = -2; x * P < w;) { const n = pick(1, 5), room = pick(1, 5); lanes.push(...bus(x, n, room)); x += n + room + 1 }
    a.setTransform(ratio, 0, 0, ratio, 0, 0);
    a.fillStyle = '#0e0b13'; a.fillRect(0, 0, w, h + TILE);
    a.lineWidth = 1.5; a.lineJoin = 'round';
    for (const l of lanes) {
      const { trace, pad: ink } = COLOURS[l.metal], rows = Math.ceil((h + TILE) / P) + 1;
      a.strokeStyle = trace; a.beginPath();
      for (let r = 0, down = false; r <= rows; r++) {
        if (l.cut(r % ROWS)) { down = false; continue }
        down ? a.lineTo(l.x(r), r * P) : a.moveTo(l.x(r), r * P); down = true;
      }
      a.stroke();
      for (let t = 0; t * TILE < h + TILE; t++) {
        for (const { r, one } of l.bits) pad(a, l.x(r), r * P + t * TILE, one, ink);
        for (const c of l.cuts) for (const r of [c[0] - 1, c[1]]) { a.fillStyle = ink; a.beginPath(); a.arc(l.x(r), r * P + t * TILE, 4.2, 0, 7); a.fill(); a.fillStyle = '#0e0b13'; a.beginPath(); a.arc(l.x(r), r * P + t * TILE, 1.6, 0, 7); a.fill() }
      }
    }
    weave(a, lanes, Math.ceil((h + TILE) / TILE));
    rainTop = NaN;
  }

  function slide() {
    const top = scrollY * SPEED, now = performance.now();
    still.style.transform = `translate3d(0,${-(top % TILE)}px,0)`;
    if (now - rainAt >= STEP || !(Math.abs(top - rainTop) < SPARE)) pour(top, now);
    else if (!later) later = setTimeout(() => { later = 0; slide() }, STEP); // never leave the last bit of a scroll undrawn
    rain.style.transform = `translate3d(0,${rainTop - top - SPARE}px,0)`;
  }

  function pour(real, now) {
    if (later) { clearTimeout(later); later = 0 }
    rainTop = real; rainAt = now;
    const top = real - SPARE, h = rain.height;
    b.clearRect(0, 0, w, h);
    b.lineWidth = 1.8;
    const first = top / P, seen = h / P;
    // Everything of the same colour and brightness goes into one path: a dozen strokes instead of hundreds
    const ink = {};
    const at = (metal, alpha) => {
      const level = Math.round(Math.min(1, alpha) * 8);
      return level && (ink[metal + level] ??= { colour: `rgba(${COLOURS[metal].pulse},${level / 8})`, line: new Path2D(), dots: new Path2D() });
    };
    for (const l of lanes) for (const p of l.pulses) {
      // The head falls with the scroll, and on its own when motion is welcome
      const fall = p.at + p.pace * (scrollY / P * 0.9 + time * 7);
      for (let head = fall - Math.floor((fall - first) / ROWS) * ROWS; head - p.length < first + seen; head += ROWS) {
        const end = Math.floor(head);
        for (let i = 0; i < p.length; i++) {
          const r = end - i, y = r * P - top, row = ((r % ROWS) + ROWS) % ROWS;
          if (y < -P || y > h + P || l.cut(row) || l.cut((row + ROWS - 1) % ROWS)) continue;
          const to = at(l.metal, p.power * (1 - i / p.length) ** 1.6);
          if (to) { to.line.moveTo(l.x(r - 1), y - P); to.line.lineTo(l.x(r), y) }
          const bit = l.lit.get(row); // bits light up as the pulse goes through
          const on = bit !== undefined && at(l.metal, p.power * 1.5 * (1 - i / p.length));
          if (!on) continue;
          if (bit) on.dots.rect(l.x(r) - 2.5, y - 4.5, 5, 9); else { on.line.moveTo(l.x(r) + 3.2, y); on.line.arc(l.x(r), y, 3.2, 0, 7) }
        }
      }
    }
    for (const { colour, line, dots } of Object.values(ink)) { b.strokeStyle = b.fillStyle = colour; b.stroke(line); b.fill(dots) }
  }

  function tick(now) {
    if (document.hidden || calm) { ticking = false; return }
    requestAnimationFrame(tick);
    if (now - last < STEP) return;
    time += Math.min(0.1, Math.max(0, now - last) / 1000); last = now;
    slide();
  }
  const wake = () => { if (!calm && !ticking && !document.hidden) { ticking = true; last = performance.now(); requestAnimationFrame(tick) } };
  const onScroll = () => {
    if (scrollFrame) return;
    scrollFrame = requestAnimationFrame(() => { scrollFrame = 0; slide() });
  };

  let width = innerWidth;
  lay(); slide(); wake();
  addEventListener('scroll', onScroll, { passive: true });
  // Phones change the height every time their address bar hides: lay a new board only if it falls short
  // and wait until the window stops changing: laying the board is the expensive part
  let settle = 0;
  addEventListener('resize', () => {
    clearTimeout(settle);
    settle = setTimeout(() => { if (innerWidth !== width || innerHeight > h) { width = innerWidth; lay(); slide() } }, 150);
  });
  document.addEventListener('visibilitychange', wake);
}
