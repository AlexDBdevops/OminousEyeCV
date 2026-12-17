// The eye: half flesh, half machine. It follows the pointer and comes apart into nine anatomical parts.
// Geometry and textures are generated here, so the site ships no 3D model and no image.
// Built into static/machine.js (npm run build).
import {
  ACESFilmicToneMapping, BoxGeometry, BufferAttribute, BufferGeometry, CanvasTexture, CatmullRomCurve3, CircleGeometry, Color, CylinderGeometry,
  DirectionalLight, DoubleSide, DynamicDrawUsage, ExtrudeGeometry, Group, HemisphereLight, InstancedMesh, LatheGeometry, MathUtils, Matrix4, Mesh,
  MeshBasicMaterial, MeshPhysicalMaterial, MeshStandardMaterial, PCFShadowMap, PerspectiveCamera, PMREMGenerator, Quaternion,
  Raycaster, RepeatWrapping, Scene, Shape, SphereGeometry, SRGBColorSpace, TorusGeometry, TubeGeometry, Vector2, Vector3, WebGLRenderer,
} from 'three';

const TAU = Math.PI * 2, BACK = 2.05, { lerp, clamp, smoothstep } = MathUtils;
const V = (x = 0, y = 0, z = 0) => new Vector3(x, y, z);
// Eases a towards b. dt never goes negative: a first frame stamped before start() must not blow this up.
const ease = (a, b, speed, dt) => a + (b - a) * (1 - Math.exp(-speed * Math.max(0, dt)));

// Same eye on every visit
let seed = 7;
const rnd = (a = 1, b = 0) => { seed = (seed * 16807) % 2147483647; return b + (a - b) * (seed / 2147483647) };
const wobble = a => Math.sin(a * 3 + 1.3) * 0.5 + Math.sin(a * 7 + 0.4) * 0.3 + Math.sin(a * 13 + 2.2) * 0.2 + Math.sin(a * 29) * 0.12;

/* ---------- textures ---------- */

function paint(w, h, draw, srgb = true) {
  const c = document.createElement('canvas');
  c.width = w; c.height = h;
  draw(c.getContext('2d'), w, h);
  const t = new CanvasTexture(c);
  t.wrapS = t.wrapT = RepeatWrapping; t.anisotropy = 4;
  if (srgb) t.colorSpace = SRGBColorSpace;
  return t;
}

// Blood vessels: each one wanders, thins out and forks. x wraps around the eye, y goes front (0) to back (h).
function vessels(g, w, x, y, angle, width, length, colour) {
  g.strokeStyle = colour; g.lineCap = 'round';
  while (length-- > 0 && width > 0.25) {
    angle += rnd(0.5, -0.5);
    const nx = x + Math.cos(angle) * 6, ny = y + Math.sin(angle) * 6;
    g.lineWidth = width;
    for (const o of [-w, 0, w]) { g.beginPath(); g.moveTo(x + o, y); g.lineTo(nx + o, ny); g.stroke() }
    x = nx; y = ny; width *= 0.985;
    if (rnd() < 0.085) vessels(g, w, x, y, angle + (rnd() < 0.5 ? 0.75 : -0.75), width * 0.68, length * 0.65, colour);
  }
}
const stain = (g, x, y, r, colour) => { const f = g.createRadialGradient(x, y, 0, x, y, r); f.addColorStop(0, colour); f.addColorStop(1, 'rgba(0,0,0,0)'); g.fillStyle = f; g.fillRect(x - r, y - r, r * 2, r * 2) };

const scleraMap = () => paint(2048, 1024, (g, w, h) => {
  const f = g.createLinearGradient(0, 0, 0, h);
  [[0, '#a88d7c'], [0.15, '#b9a48f'], [0.3, '#b59a86'], [0.45, '#a2705f'], [0.62, '#7c2f28'], [1, '#4a100f']].forEach(s => f.addColorStop(...s));
  g.fillStyle = f; g.fillRect(0, 0, w, h);
  for (let i = 0; i < 260; i++) stain(g, rnd(w), rnd(h * 0.95, h * 0.12), rnd(90, 20), rnd() < 0.6 ? 'rgba(150,44,34,.13)' : 'rgba(205,178,120,.13)');
  for (let i = 0; i < 70; i++) vessels(g, w, rnd(w), h * rnd(0.62, 0.45), -Math.PI / 2 + rnd(0.5, -0.5), rnd(6, 2), rnd(75, 35), `rgba(${rnd(150, 105) | 0},18,20,${rnd(0.8, 0.4)})`);
  for (let i = 0; i < 90; i++) vessels(g, w, rnd(w), h * rnd(0.42, 0.28), -Math.PI / 2 + rnd(0.9, -0.9), rnd(2, 0.8), rnd(40, 16), 'rgba(168,32,30,.55)');
});

const retinaMap = () => paint(1024, 512, (g, w, h) => {
  g.fillStyle = '#7d2412'; g.fillRect(0, 0, w, h);
  for (let i = 0; i < 200; i++) stain(g, rnd(w), rnd(h), rnd(70, 20), rnd() < 0.5 ? 'rgba(214,96,38,.18)' : 'rgba(60,6,6,.25)');
  for (let i = 0; i < 26; i++) vessels(g, w, i / 26 * w, h * 0.97, -Math.PI / 2 + rnd(0.3, -0.3), rnd(7, 3), 80, i % 2 ? 'rgba(74,6,10,.9)' : 'rgba(150,20,18,.9)');
});

const pcbMap = () => paint(1024, 512, (g, w, h) => {
  g.strokeStyle = 'rgba(116, 78, 190, .7)';
  g.fillStyle = 'rgba(174, 123, 236, .8)';
  g.lineWidth = 3;
  for (let x = 20; x < w; x += 128) {
    const y = 32 + (Math.floor(x / 128) % 3) * 32;
    g.beginPath(); g.moveTo(x, 0); g.lineTo(x, y); g.lineTo(x + 48, y + 40);
    g.lineTo(x + 48, y + 120); g.lineTo(x + 96, y + 168); g.lineTo(x + 96, h);
    g.stroke();
    for (const [px, py] of [[x, y], [x + 48, y + 120], [x + 96, y + 168]]) {
      g.beginPath(); g.arc(px, py, 7, 0, TAU); g.fill();
      g.beginPath(); g.arc(px, py, 13, 0, TAU); g.stroke();
    }
  }
}, false);

// Fibres along y: muscle, tendon, nerve
const fibreMap = (base, tones, tendon, srgb = true) => paint(512, 1024, (g, w, h) => {
  g.fillStyle = base; g.fillRect(0, 0, w, h);
  for (let i = 0; i < 1500; i++) {
    const x = rnd(w), y = rnd(h, -h * 0.3), l = rnd(420, 60), s = rnd(7, -7);
    g.strokeStyle = tones[Math.floor(rnd(tones.length - 0.01))]; g.globalAlpha = rnd(0.6, 0.12); g.lineWidth = rnd(5, 0.7);
    g.beginPath(); g.moveTo(x, y); g.bezierCurveTo(x + s, y + l * 0.3, x - s, y + l * 0.6, x + s * 0.5, y + l); g.stroke();
  }
  g.globalAlpha = 1;
  if (tendon) { const f = g.createLinearGradient(0, h, 0, h * 0.8); f.addColorStop(0, tendon); f.addColorStop(1, 'rgba(0,0,0,0)'); g.fillStyle = f; g.fillRect(0, h * 0.8, w, h * 0.2) }
}, srgb);

// Iris in polar coordinates: x is the angle, y goes from the rim (0) to the pupil (h)
const irisMap = () => paint(2048, 512, (g, w, h) => {
  const f = g.createLinearGradient(0, 0, 0, h);
  [[0, '#0b1214'], [0.1, '#1f3438'], [0.4, '#4d7276'], [0.68, '#7d8c78'], [0.82, '#a0622a'], [0.95, '#5c2310'], [1, '#150604']].forEach(s => f.addColorStop(...s));
  g.fillStyle = f; g.fillRect(0, 0, w, h);
  for (let i = 0; i < 2600; i++) {
    const x = rnd(w), y0 = rnd(h * 0.5), l = rnd(h * 0.6, h * 0.15), d = rnd(16, -16), light = rnd() < 0.55;
    g.strokeStyle = light ? `rgba(${rnd(205, 130) | 0},${rnd(215, 165) | 0},${rnd(200, 150) | 0},${rnd(0.36, 0.06)})` : `rgba(8,20,24,${rnd(0.5, 0.12)})`;
    g.lineWidth = rnd(3, 0.6);
    g.beginPath(); g.moveTo(x, y0); g.bezierCurveTo(x + d, y0 + l * 0.4, x - d, y0 + l * 0.7, x + d * 0.4, y0 + l); g.stroke();
  }
  for (let i = 0; i < 46; i++) stain(g, rnd(w), rnd(h * 0.65, h * 0.35), rnd(34, 10), 'rgba(10,16,18,.6)'); // crypts
});

/* ---------- geometry ---------- */

function build(pos, idx, uv, col) {
  const g = new BufferGeometry();
  g.setAttribute('position', new BufferAttribute(new Float32Array(pos), 3));
  g.setAttribute('uv', new BufferAttribute(new Float32Array(uv), 2));
  if (col) g.setAttribute('color', new BufferAttribute(new Float32Array(col), 3));
  g.setIndex(idx);
  g.computeVertexNormals();
  return g;
}

// Piece of a spherical shell with real thickness. Axis on +Z, polar angle t0..t1, around it p0..p1.
// torn(phi) moves the front edge, inner is the tint of the inside face.
function shell(R, t0, t1, p0, p1, thick, { nu = 20, nv = 20, torn = () => 0, inner = [0.35, 0.08, 0.07], lump = 0 } = {}) {
  const cuts = n => [0, 0.02, ...Array.from({ length: n - 1 }, (_, i) => (i + 1) / n), 0.98, 1];
  const us = cuts(nu), vs = cuts(nv), pos = [], idx = [], uv = [], col = [];
  const vert = (u, v, inside) => {
    const p = lerp(p0, p1, u), t = lerp(t0 + torn(p), t1, v), edge = u === 0 || u === 1 || v === 0 || v === 1;
    const r = R - (inside ? thick : edge ? thick * 0.4 : 0) + (inside ? 0 : lump * wobble(p * 2 + t * 3) * Math.sin(v * Math.PI));
    pos.push(r * Math.sin(t) * Math.cos(p), r * Math.sin(t) * Math.sin(p), r * Math.cos(t));
    uv.push(p / TAU, 1 - t / Math.PI);
    col.push(...(inside ? inner : [1, 1, 1]));
  };
  const grid = (f, cols, rows, flip) => {
    const b = pos.length / 3;
    for (let j = 0; j < rows; j++) for (let i = 0; i < cols; i++) f(i, j);
    for (let j = 0; j < rows - 1; j++) for (let i = 0; i < cols - 1; i++) {
      const a = b + j * cols + i, c = a + cols;
      flip ? idx.push(a, c, a + 1, a + 1, c, c + 1) : idx.push(a, a + 1, c, a + 1, c + 1, c);
    }
  };
  const U = us.length, W = vs.length;
  grid((i, j) => vert(us[i], vs[j], false), U, W, true);
  grid((i, j) => vert(us[i], vs[j], true), U, W, false);
  for (const end of [0, 1]) {
    grid((i, j) => vert(us[i], end, j === 0), U, 2, end === 1);
    grid((i, j) => vert(end, vs[i], j === 0), W, 2, end === 0);
  }
  return build(pos, idx, uv, col);
}

// Machined ring, axis on +Z, flat facets along the profile and smooth around
function ring(r0, r1, h, c = 0.012, n = 72) {
  const g = new LatheGeometry([[r0 + c, -h / 2], [r1 - c, -h / 2], [r1, -h / 2 + c], [r1, h / 2 - c], [r1 - c, h / 2], [r0 + c, h / 2], [r0, h / 2 - c], [r0, -h / 2 + c], [r0 + c, -h / 2]].map(p => new Vector2(...p)), n).toNonIndexed();
  const p = g.attributes.position, m = g.attributes.normal, a = V(), b = V(), d = V();
  for (let i = 0; i < p.count; i += 3) {
    a.fromBufferAttribute(p, i); b.fromBufferAttribute(p, i + 1); d.fromBufferAttribute(p, i + 2);
    const f = b.clone().sub(a).cross(d.clone().sub(a)).normalize(), mid = a.clone().add(b).add(d);
    const out = Math.sign(f.x * mid.x + f.z * mid.z) * Math.hypot(f.x, f.z);
    [a, b, d].forEach((v, k) => { const l = Math.hypot(v.x, v.z) || 1; m.setXYZ(i + k, v.x / l * out, f.y, v.z / l * out) });
  }
  return g.rotateX(Math.PI / 2);
}

// A tube recomputed every frame, so muscles stay attached while the eye turns.
// shape(s, point) writes the centre for s in 0..1 and returns [half width, half thickness].
class Strand {
  constructor(material, n = 30, m = 12) {
    this.n = n; this.m = m;
    const count = (n + 1) * (m + 1), uv = [], idx = [];
    for (let i = 0; i <= n; i++) for (let j = 0; j <= m; j++) {
      uv.push(j / m, i / n);
      if (i < n && j < m) { const a = i * (m + 1) + j, b = a + m + 1; idx.push(a, b, a + 1, a + 1, b, b + 1) }
    }
    const g = this.geometry = new BufferGeometry();
    for (const k of ['position', 'normal']) g.setAttribute(k, new BufferAttribute(new Float32Array(count * 3), 3).setUsage(DynamicDrawUsage));
    g.setAttribute('uv', new BufferAttribute(new Float32Array(uv), 2));
    g.setIndex(idx);
    this.mesh = new Mesh(g, material);
    this.mesh.frustumCulled = false; this.mesh.castShadow = this.mesh.receiveShadow = true;
    this.cos = Array.from({ length: m + 1 }, (_, j) => Math.cos(j / m * TAU)); this.sin = Array.from({ length: m + 1 }, (_, j) => Math.sin(j / m * TAU));
    this.p = Array.from({ length: n + 1 }, () => V()); this.r = [];
  }
  update(shape, outward) {
    const { n, m, p, r } = this, P = this.geometry.attributes.position.array, N = this.geometry.attributes.normal.array;
    for (let i = 0; i <= n; i++) r[i] = shape(i / n, p[i]);
    for (let i = 0, k = 0; i <= n; i++) {
      T.copy(p[Math.min(n, i + 1)]).sub(p[Math.max(0, i - 1)]).normalize();
      A.copy(outward).addScaledVector(T, -outward.dot(T)).normalize(); // thickness
      B.crossVectors(T, A); // width
      const o = p[i], w = r[i][0], h = r[i][1];
      for (let j = 0; j <= m; j++, k += 3) {
        const c = this.cos[j], s = this.sin[j], cw = c * w, sh = s * h, ch = c * h, sw = s * w;
        P[k] = o.x + B.x * cw + A.x * sh; P[k + 1] = o.y + B.y * cw + A.y * sh; P[k + 2] = o.z + B.z * cw + A.z * sh;
        N[k] = B.x * ch + A.x * sw; N[k + 1] = B.y * ch + A.y * sw; N[k + 2] = B.z * ch + A.z * sw;
      }
    }
    this.geometry.attributes.position.needsUpdate = this.geometry.attributes.normal.needsUpdate = true;
  }
}
const T = V(), A = V(), B = V();

/* ---------- scene ---------- */

const pause = () => new Promise(r => setTimeout(r));

export async function mount(canvas, opts) {
  const calm = opts.reducedMotion; // nothing moves on its own; it still answers to pointer and scroll
  const renderer = new WebGLRenderer({ canvas, alpha: true, antialias: true, powerPreference: 'high-performance' });
  renderer.toneMapping = ACESFilmicToneMapping;
  renderer.debug.checkShaderErrors = false; // asking for errors forces the compiler to finish on the spot
  const small = matchMedia('(max-width: 860px)').matches;
  renderer.shadowMap.enabled = !small;
  renderer.shadowMap.type = PCFShadowMap;

  const scene = new Scene(), camera = new PerspectiveCamera(26, 1, 0.1, 80);
  scene.environment = theatre(renderer);
  await pause();
  const key = new DirectionalLight(0xffe2cc, 2.3);
  key.position.set(-4, 5, 5.5);
  key.castShadow = true;
  key.shadow.mapSize.set(1024, 1024);
  Object.assign(key.shadow.camera, { left: -4.5, right: 4.5, top: 4, bottom: -4, near: 1, far: 18 });
  key.shadow.bias = -0.0008; key.shadow.normalBias = 0.025;
  const back = new DirectionalLight(0x9fc4cf, 2.2);
  back.position.set(5, 3, -5);
  scene.add(new HemisphereLight(0xcfd8da, 0x5a1612, 0.55), key, back);

  /* materials: every part gets its own copies, so it can be lit or dimmed alone */
  // Painted and uploaded one at a time, so the page keeps answering in between
  const maps = [];
  for (const make of [
    () => fibreMap('#5a1210', ['#8f2a22', '#b04a3a', '#3a0808', '#c9745c', '#701916'], 'rgba(196,168,146,.95)'),
    () => fibreMap('#777', ['#bbb', '#333', '#999', '#444'], '', false),
    () => fibreMap('#8c6a55', ['#b59478', '#6a3a30', '#c9b095', '#7c2a24'], ''),
    scleraMap, irisMap, retinaMap,
  ]) { const t = make(); renderer.initTexture(t); maps.push(t); await pause() }
  const [fibres, fibreBump, nerveFibres, whiteMap, tissue, fundus] = maps;
  const raw = (o = {}) => new MeshPhysicalMaterial({ map: fibres, bumpMap: fibreBump, bumpScale: 2.2, roughness: 0.46, clearcoat: 1, clearcoatRoughness: 0.2, side: DoubleSide, ...o });
  const steel = (o = {}) => new MeshStandardMaterial({ color: 0x8b9396, roughness: 0.3, metalness: 1, ...o });
  const dark = () => new MeshStandardMaterial({ color: 0x23282a, roughness: 0.48, metalness: 0.85 });
  const copper = () => new MeshStandardMaterial({ color: 0xb86b3c, roughness: 0.32, metalness: 1 });
  const led = () => new MeshBasicMaterial({ color: 0xff2a14 });

  const root = new Group(), globe = new Group();
  scene.add(root); root.add(globe);
  const names = ['lids', 'cornea', 'iris', 'lens', 'core', 'retina', 'sclera', 'muscles', 'nerve'];
  const parts = names.map(name => ({ name, g: new Group(), light: 1, mats: [], at: V() }));
  const [lids, cornea, iris, lens, core, retina, sclera, muscles, nerve] = parts;
  parts.forEach((p, i) => { p.g.userData.part = i; ([lids, muscles, nerve].includes(p) ? root : globe).add(p.g) });
  const add = (parent, geo, m, x = 0, y = 0, z = 0) => {
    const o = new Mesh(geo, m);
    o.position.set(x, y, z); o.castShadow = o.receiveShadow = !m.transparent;
    parent.add(o);
    return o;
  };

  /* sclera: six sectors stapled together, one of them replaced with steel */
  const white = new MeshPhysicalMaterial({ map: whiteMap, vertexColors: true, roughness: 0.34, clearcoat: 1, clearcoatRoughness: 0.09, side: DoubleSide });
  const pcb = new MeshBasicMaterial({ map: pcbMap(), transparent: true, opacity: 0.42, side: DoubleSide, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -1 });
  const OPEN = 0.46, sectors = [];
  const plateSteel = steel({ roughness: 0.38, vertexColors: true, side: DoubleSide }), bolt = dark(), staple = steel();
  for (let i = 0; i < 6; i++) {
    const a = i / 6 * TAU + 0.5, b = a + TAU / 6, mid = (a + b) / 2, implant = i === 1;
    const s = new Group(); sclera.g.add(s); sectors.push({ s, dir: V(Math.cos(mid), Math.sin(mid), 0) });
    add(s, shell(implant ? 1.012 : 1, OPEN, 2.72, a + 0.006, b - 0.006, implant ? 0.07 : 0.06, { inner: implant ? [0.25, 0.25, 0.25] : [0.5, 0.08, 0.07] }), implant ? plateSteel : white);
    add(s, shell(implant ? 1.022 : 1.01, OPEN, 2.72, a + 0.006, b - 0.006, 0.008), pcb);
    if (!implant) continue;
    const on = (t, p, r = 1.02) => V(r * Math.sin(t) * Math.cos(p), r * Math.sin(t) * Math.sin(p), r * Math.cos(t));
    for (const t of [0.6, 0.95, 1.3, 1.65]) for (const p of [a + 0.13, b - 0.13]) {
      const o = add(s, new CylinderGeometry(0.026, 0.03, 0.03, 6), bolt);
      o.position.copy(on(t, p)); o.quaternion.setFromUnitVectors(V(0, 1, 0), on(t, p, 1).normalize());
    }
    for (const edge of [a, b]) for (let t = 0.62; t < 2; t += 0.16) { // staples biting into the flesh on both sides
      const o = add(s, new TorusGeometry(0.062, 0.011, 6, 12, Math.PI), staple), n = on(t, edge, 1).normalize();
      const x = V(-Math.sin(edge), Math.cos(edge), 0);
      o.quaternion.setFromRotationMatrix(new Matrix4().makeBasis(x, n, x.clone().cross(n))); o.position.copy(n).multiplyScalar(0.995);
    }
    const slot = add(s, new BoxGeometry(0.2, 0.05, 0.02), led());
    slot.position.copy(on(0.78, mid, 1.018)); slot.lookAt(on(0.78, mid, 3)); slot.scale.set(0.8, 0.35, 1);
  }

  /* cornea: refractive, iridescent lens with etched traces over the iris */
  const corneaZ = 0.49, corneaR = 0.6;
  const corneaPoint = (phi, theta, lift = 0.006) => V(
    corneaR * Math.sin(phi) * Math.cos(theta),
    -corneaR * Math.sin(phi) * Math.sin(theta),
    corneaZ + corneaR * Math.cos(phi) + lift,
  );
  add(cornea.g, new SphereGeometry(corneaR, 72, 32, 0, TAU, 0, 0.84).rotateX(Math.PI / 2),
    new MeshPhysicalMaterial({
      color: 0xded1e8, roughness: 0.025, transparent: true, opacity: 0.24,
      clearcoat: 1, clearcoatRoughness: 0.015, envMapIntensity: 1.7,
      iridescence: 0.82, iridescenceIOR: 1.32, iridescenceThicknessRange: [120, 480],
      depthWrite: false,
    }), 0, 0, corneaZ);
  const etch = [0x9f70dc, 0x7bb6c5, 0xd795bf].map(color => new MeshBasicMaterial({ color, transparent: true, opacity: 0.52, depthWrite: false }));
  // Fine concentric circuits and radial branches follow the dome instead of sitting on a flat disc.
  for (let i = 0; i < 5; i++) {
    const phi = 0.28 + i * 0.105;
    const points = Array.from({ length: 97 }, (_, j) => corneaPoint(phi, j / 96 * TAU));
    add(cornea.g, new TubeGeometry(new CatmullRomCurve3(points, true), 96, 0.003, 5, true), etch[i % etch.length]);
  }
  for (let i = 0; i < 16; i++) {
    const theta = i / 16 * TAU, points = [];
    for (let j = 0; j <= 24; j++) points.push(corneaPoint(0.22 + j / 24 * 0.56, theta));
    add(cornea.g, new TubeGeometry(new CatmullRomCurve3(points), 32, 0.0025, 5, false), etch[(i + 1) % etch.length]);
    if (i % 2 === 0) {
      const pad = add(cornea.g, new SphereGeometry(0.009, 10, 8), etch[2]);
      pad.position.copy(corneaPoint(0.7, theta, 0.009));
    }
  }

  /* iris: living tissue clamped in a steel ring; the pupil really opens */
  const RIM = 0.435, NA = 120, NR = 10, ip = [], iu = [], ii = [];
  for (let j = 0; j <= NR; j++) for (let i = 0; i <= NA; i++) {
    ip.push(0, 0, 0); iu.push(i / NA, 1 - j / NR);
    if (j < NR && i < NA) { const a = j * (NA + 1) + i, b = a + NA + 1; ii.push(a, a + 1, b, a + 1, b + 1, b) }
  }
  const irisGeo = build(ip, ii, iu);
  const disc = add(iris.g, irisGeo, new MeshPhysicalMaterial({ map: tissue, bumpMap: tissue, bumpScale: 3, roughness: 0.5, clearcoat: 0.5, side: DoubleSide }), 0, 0, 0.83);
  disc.castShadow = false;
  function dilate(pupil) {
    const p = irisGeo.attributes.position;
    for (let j = 0, k = 0; j <= NR; j++) for (let i = 0; i <= NA; i++, k++) {
      const v = j / NR, a = i / NA * TAU, r = lerp(RIM, pupil * (1 + 0.025 * wobble(a * 2)), v);
      p.setXYZ(k, Math.cos(a) * r, Math.sin(a) * r, 0.05 * Math.sin(v * 2.6) - 0.02 * v + 0.006 * Math.sin(a * 40) * Math.sin(v * Math.PI));
    }
    p.needsUpdate = true; irisGeo.computeVertexNormals();
  }
  const well = add(iris.g, new CircleGeometry(0.34, 48), new MeshBasicMaterial({ color: 0x020101 }), 0, 0, 0.79);
  const spark = add(iris.g, new CircleGeometry(0.016, 20), led(), 0, 0, 0.795);
  add(iris.g, ring(0.425, 0.5, 0.06), steel(), 0, 0, 0.875);
  const teeth = new InstancedMesh(new BoxGeometry(0.011, 0.034, 0.02), dark(), 60), m4 = new Matrix4();
  for (let i = 0; i < 60; i++) teeth.setMatrixAt(i, m4.makeRotationZ(i / 60 * TAU - Math.PI / 2).setPosition(Math.cos(i / 60 * TAU) * 0.464, Math.sin(i / 60 * TAU) * 0.464, 0.9));
  iris.g.add(teeth);

  /* lens */
  add(lens.g, new SphereGeometry(0.34, 48, 24).scale(1, 1, 0.42), new MeshPhysicalMaterial({ color: 0xd98a3d, roughness: 0.06, transparent: true, opacity: 0.55, clearcoat: 1 }), 0, 0, 0.62);
  add(lens.g, ring(0.345, 0.4, 0.07), steel(), 0, 0, 0.62);
  const hairs = new InstancedMesh(new CylinderGeometry(0.004, 0.007, 0.2, 5), new MeshPhysicalMaterial({ color: 0x9a3a30, roughness: 0.4, clearcoat: 1 }), 48);
  for (let i = 0; i < 48; i++) hairs.setMatrixAt(i, m4.makeRotationZ(i / 48 * TAU - Math.PI / 2).setPosition(Math.cos(i / 48 * TAU) * 0.48, Math.sin(i / 48 * TAU) * 0.48, 0.62));
  lens.g.add(hairs);

  /* core: the machine floating where the jelly was */
  const gyro = [0.5, 0.41, 0.32].map((r, i) => add(core.g, ring(r - 0.045, r, 0.07 - i * 0.012), i === 1 ? copper() : steel()));
  const engine = add(core.g, new SphereGeometry(0.2, 32, 20), dark());
  for (let i = 0; i < 3; i++) add(engine, new TorusGeometry(0.203, 0.012, 8, 40), i === 1 ? led() : steel()).rotation.set(i * 1.1, i * 0.9, 0);
  add(core.g, new SphereGeometry(0.66, 40, 28), new MeshPhysicalMaterial({ color: 0x8a1a16, roughness: 0.12, transparent: true, opacity: 0.2, clearcoat: 1, depthWrite: false }));

  /* retina: vessels and an implanted array of electrodes */
  add(retina.g, shell(0.86, 1.35, 3.1, 0, TAU, 0.03, { nu: 56, nv: 18, inner: [1.5, 1.4, 1.3] }), new MeshPhysicalMaterial({ map: fundus, vertexColors: true, roughness: 0.4, clearcoat: 1, clearcoatRoughness: 0.2, side: DoubleSide }));
  const pins = new InstancedMesh(new CylinderGeometry(0.012, 0.012, 0.07, 8), copper(), 61), q4 = new Quaternion(), up = V(0, 1, 0), one = V(1, 1, 1);
  for (let i = 0; i < 61; i++) {
    const t = Math.PI - 0.07 * Math.sqrt(i) - 0.05, p = i * 2.39996, n = V(Math.sin(t) * Math.cos(p), Math.sin(t) * Math.sin(p), Math.cos(t));
    pins.setMatrixAt(i, m4.compose(n.clone().multiplyScalar(0.8), q4.setFromUnitVectors(up, n), one));
  }
  retina.g.add(pins);

  /* lids: torn flesh, held open with steel hooks */
  const lidFlesh = raw({ vertexColors: true, bumpScale: 1.4 }), hook = steel({ roughness: 0.22, side: DoubleSide });
  const lidGroups = [1, -1].map(s => {
    const g = new Group(); lids.g.add(g);
    // Clearances, from the inside out: cornea 1.09, muscles 1.09, lower lid from 1.11, upper lid from 1.2.
    // The back is open: that is where the muscles leave.
    const R = s > 0 ? 1.26 : 1.165, front = s > 0 ? -Math.PI / 2 : Math.PI / 2, reach = 1.78;
    const geo = shell(R, 0.02, Math.PI * 0.52, front - reach, front + reach, 0.055, { nu: 60, nv: 16, lump: s > 0 ? 0.03 : 0.01, inner: [0.55, 0.14, 0.12] });
    // the shell axis is +Z: stand it on Y, then tear its border
    const a = geo.attributes.position, v = V();
    for (let i = 0; i < a.count; i++) {
      v.fromBufferAttribute(a, i);
      const low = smoothstep(Math.acos(clamp(v.z / v.length(), -1, 1)), 1.05, 1.6), ang = Math.atan2(v.y, v.x) + (s > 0 ? 0 : Math.PI);
      const swell = 1 + low * (s > 0 ? 0.05 : 0.02), tear = low * (0.05 + 0.09 * wobble(ang * 1.5));
      a.setXYZ(i, v.x * swell, v.y * swell, v.z + tear);
    }
    geo.rotateX(-Math.PI / 2); if (s < 0) geo.rotateX(Math.PI);
    geo.computeVertexNormals();
    const uv = geo.attributes.uv;
    for (let i = 0; i < uv.count; i++) uv.setXY(i, uv.getX(i) * 5, uv.getY(i) * 1.6);
    add(g, geo, lidFlesh);
    for (const x of [-0.45, 0, 0.45]) { // surgical hooks: the wire lies on the lid and bites its border
      const out = y => Math.sqrt((R * 1.05 + 0.05) ** 2 - y * y) - R; // just over the skin
      const wire = new CatmullRomCurve3([[0.8, out(0.8)], [0.5, out(0.5)], [0.2, out(0.2)], [0.02, out(0)], [-0.09, 0.05], [-0.09, -0.02], [-0.02, -0.06]].map(([y, z]) => V(0, y, z)));
      const h = add(g, new TubeGeometry(wire, 40, 0.017, 8), hook), turned = Math.asin(x / R);
      h.position.set(x, s * 0.05, R * Math.cos(turned)); h.rotation.y = turned; h.scale.y = s;
    }
    return g;
  });

  /* muscles: four of flesh and two replaced by pistons */
  const pull = [0, 1, 2, 3, 4, 5].map(i => {
    const a = i / 6 * TAU + 0.2, out = V(Math.cos(a), Math.sin(a), 0), machine = i === 1 || i === 4;
    if (!machine) { const s = new Strand(raw(), 26, 12); muscles.g.add(s.mesh); return { a, out, s } }
    const rod = add(muscles.g, new CylinderGeometry(0.04, 0.04, 1, 16), steel({ roughness: 0.15 })), tube = add(muscles.g, new CylinderGeometry(0.095, 0.095, 1, 20), dark());
    const cap = add(muscles.g, new CylinderGeometry(0.115, 0.115, 0.1, 20), steel()), eyelet = add(muscles.g, new TorusGeometry(0.07, 0.028, 10, 24), steel());
    return { a, out, rod, tube, cap, eyelet };
  });

  /* optic nerve: living bundles and cable, braided and cut */
  const cords = Array.from({ length: 11 }, (_, i) => {
    const flesh = i % 3 !== 1, a = i * 2.4, r = i ? 0.075 + 0.055 * ((i * 7) % 3) / 2 : 0;
    const m = flesh ? raw({ map: nerveFibres }) : i % 2 ? new MeshStandardMaterial({ color: 0x15181a, roughness: 0.55 }) : copper();
    const s = new Strand(m, 22, 7); nerve.g.add(s.mesh); s.mesh.castShadow = false;
    return { s, a, r, w: flesh ? 0.075 : 0.036, len: 2 + rnd(0.75) };
  });

  // blood: a few drops that stretch from the lower lid
  const blood = new MeshPhysicalMaterial({ color: 0x4a0405, roughness: 0.08, clearcoat: 1 });
  const dripShape = new LatheGeometry([[0, 0], [0.05, 0.03], [0.062, 0.08], [0.045, 0.16], [0.02, 0.32], [0.011, 0.7], [0.018, 1]].map(p => new Vector2(...p)), 14);
  const drips = [[-0.5, 0.3], [-0.16, 0.55], [0.1, 0.24], [0.44, 0.42]].map(([x, l], i) => { const o = add(lidGroups[1], dripShape, blood); o.userData = { x, l, i }; return o });

  /* dial: the sections of the page on a steel ring around the eye; the one at the top is chosen */
  const dial = new Group(), wheel = new Group(), names3 = opts.dial.names, STEP = TAU / names3.length, IN = 1.42, OUT = 1.72;
  scene.add(dial); dial.add(wheel);
  const slices = names3.map((name, i) => {
    const mid = Math.PI / 2 - i * STEP, half = STEP / 2 - 0.012, sh = new Shape();
    sh.absarc(0, 0, OUT - 0.02, mid - half, mid + half, false); sh.absarc(0, 0, IN + 0.02, mid + half, mid - half, true); sh.closePath();
    const face = new MeshStandardMaterial({ color: 0x1d1b1b, roughness: 0.42, metalness: 0.8 });
    const o = add(wheel, new ExtrudeGeometry(sh, { depth: 0.05, bevelSize: 0.012, bevelThickness: 0.012, bevelSegments: 2, curveSegments: 60 }), face);
    o.userData.slice = i;
    // the name, bent along the ring
    const ink = paint(2048, 188, (g, w, h) => { g.font = '400 176px Rakkas, serif'; g.letterSpacing = '12px'; g.textAlign = 'center'; g.textBaseline = 'middle'; g.fillStyle = '#fff'; g.fillText(name.toUpperCase(), w / 2, h * 0.54) });
    const pos = [], uv = [], idx = [], N = 64;
    for (let j = 0; j <= N; j++) { const a = mid + half - j / N * half * 2; for (const r of [IN + 0.01, OUT - 0.01]) { pos.push(Math.cos(a) * r, Math.sin(a) * r, 0.068); uv.push(j / N, r > 1.5 ? 1 : 0) } if (j < N) { const b = j * 2; idx.push(b, b + 2, b + 1, b + 1, b + 2, b + 3) } }
    const letters = new MeshBasicMaterial({ map: ink, transparent: true, color: 0x8d8078, depthWrite: false });
    wheel.add(new Mesh(build(pos, idx, uv), letters));
    return { o, face, letters, on: i === 0 ? 1 : 0 };
  });
  add(wheel, ring(OUT + 0.005, OUT + 0.045, 0.1, 0.012, 120), steel(), 0, 0, 0.02);
  add(wheel, ring(IN - 0.035, IN, 0.1, 0.012, 120), steel(), 0, 0, 0.02);
  const notches = new InstancedMesh(new BoxGeometry(0.006, 0.03, 0.02), dark(), 120);
  for (let i = 0; i < 120; i++) { const a = i / 120 * TAU; notches.setMatrixAt(i, m4.makeRotationZ(a - Math.PI / 2).setPosition(Math.cos(a) * (OUT + 0.025), Math.sin(a) * (OUT + 0.025), 0.065)) }
  wheel.add(notches);
  const pin = add(dial, new CylinderGeometry(0.055, 0.055, 0.06, 3), led(), 0, OUT + 0.1, 0.03); pin.rotation.set(Math.PI / 2, 0, 0); pin.scale.set(0.9, 1, 1.2);
  const faceOff = new Color(0x1d1b1b), faceOn = new Color(0x8a1a15), inkOff = new Color(0x8d8078), inkOn = new Color(0xf0e2d6);
  const D = { at: 0, angle: 0, grab: null };
  const around = ev => { const v = opts.view(), x = ev.clientX - v.x * w, y = v.y * h - ev.clientY, unit = h / (0.4617 * v.dist); return { a: Math.atan2(y, x), r: Math.hypot(x, y) / unit } };
  const onRing = ev => { const { r } = around(ev); return r > IN - 0.12 && r < OUT + 0.16 };
  const pad = opts.dial.surface;
  pad.addEventListener('pointerdown', ev => { if (!onRing(ev)) return; D.grab = { a: around(ev).a, moved: 0 }; pad.setPointerCapture(ev.pointerId) });
  pad.addEventListener('pointermove', ev => {
    pad.style.cursor = D.grab ? 'grabbing' : onRing(ev) ? 'grab' : '';
    if (!D.grab) return;
    const { a } = around(ev), d = ((a - D.grab.a + Math.PI * 3) % TAU) - Math.PI;
    D.angle += d; D.grab.moved += Math.abs(d); D.grab.a = a;
  });
  const release = ev => {
    if (!D.grab) return;
    const tap = D.grab.moved < 0.04 && ev.type === 'pointerup'; D.grab = null;
    // a tap takes the slice under the finger; a spin, the one left nearest to the top
    const a = tap ? Math.PI / 2 - around(ev).a + D.angle : D.angle, n = names3.length;
    opts.dial.select(((Math.round(a / STEP) % n) + n) % n);
  };
  ['pointerup', 'pointercancel'].forEach(n => pad.addEventListener(n, release));

  parts.forEach(p => p.g.traverse(o => { if (o.material && !p.mats.some(x => x.m === o.material)) p.mats.push({ m: o.material, c: o.material.color.clone(), e: o.material.envMapIntensity ?? 1 }) }));

  /* ---------- loop ---------- */

  let ready = false, idle = 0, state = '', w = 0, h = 0, ratio = Math.min(devicePixelRatio || 1, 1.5), running = false, last = 0, spent = 0, frames = 0, before = 0, tuned = false;
  const S = { e: calm ? 0 : 0.55, t: 0, gx: 0, gy: 0, pupil: 0.16, blink: 0, next: 3, yaw: -0.5, dist: 0, pan: V(), zoom: 1, spread: 0.62, front: 1 };
  const pointer = { x: 0, y: 0, seen: false }, drag = { x: 0, y: 0 };

  function resize() {
    w = canvas.clientWidth; h = canvas.clientHeight;
    if (!w || !h) return;
    renderer.setPixelRatio(ratio);
    renderer.setSize(w, h, false); // this wipes the canvas...
    state = ''; idle = 0; // ...so it has to be drawn again even if nothing moved
    camera.aspect = w / h;
  }
  new ResizeObserver(() => { resize(); if (w && h) draw(0) }).observe(canvas);
  resize();
  const track = ev => { pointer.x = ev.clientX; pointer.y = ev.clientY; pointer.seen = true };
  addEventListener('pointermove', track, { passive: true });
  addEventListener('pointerdown', track, { passive: true });

  // Drag turns it; a plain click on a part picks its layer
  const ray = new Raycaster();
  let grab = null;
  opts.surface.addEventListener('pointerdown', ev => { grab = { x: ev.clientX, y: ev.clientY, moved: 0 }; opts.surface.setPointerCapture(ev.pointerId) });
  opts.surface.addEventListener('pointermove', ev => {
    if (!grab) return;
    const dx = ev.clientX - grab.x, dy = ev.clientY - grab.y;
    grab.moved += Math.abs(dx) + Math.abs(dy);
    drag.x += dx * 0.008; drag.y = clamp(drag.y + dy * 0.005, -0.9, 0.9);
    grab.x = ev.clientX; grab.y = ev.clientY;
  });
  const drop = ev => {
    if (grab && grab.moved < 6 && ev.type === 'pointerup') {
      ray.setFromCamera(new Vector2(ev.clientX / w * 2 - 1, 1 - ev.clientY / h * 2), camera);
      for (let o = ray.intersectObject(root, true)[0]?.object; o; o = o.parent) if (o.userData.part !== undefined) { opts.pick(o.userData.part); break }
    }
    grab = null;
  };
  ['pointerup', 'pointercancel'].forEach(n => opts.surface.addEventListener(n, drop));

  function frame(now) {
    if (!running) return;
    requestAnimationFrame(frame);
    const raw = Math.max(0, (now - last) / 1000);
    last = now;
    // If the device cannot keep up, trade sharpness for smoothness. When a lower resolution does not
    // help, the limit is the screen or a battery saver: go back to the sharper one and stop trying.
    if (!tuned && raw < 0.5) { frames++; spent += raw }
    if (frames === 60) {
      const mean = spent / 60;
      if (before && mean > before * 0.9) { ratio /= 0.8; tuned = true; resize() }
      else if (mean > 0.024 && ratio > 0.8) { before = mean; ratio *= 0.8; resize() }
      else if (S.t > 6) tuned = true;
      frames = spent = 0;
    }
    draw(Math.min(0.05, raw));
  }

  let drawn = 0;
  const insert = V(), from = V(), apex = V(), mid = V(), dir = V(), tmp = V(), turn = new Quaternion(), half = new Quaternion();
  function draw(dt) {
    if (!ready || !w || !h) return;
    const v = opts.view();
    // With reduced motion a settled eye is a still image: do not draw it again until something changes
    if (calm && dt) {
      const now = [w, h, pointer.x, pointer.y, drag.x, drag.y, D.at, D.angle.toFixed(3), ...Object.values(v)].join();
      idle = now === state ? idle + dt : 0; state = now;
      if (idle > 1.5) return;
    }
    const lab = v.lab, quick = calm ? 4 : 1; // where the page wants the eye, see app.js
    S.t += dt;
    const clock = calm ? 0 : S.t, beat = calm ? 0 : Math.pow(Math.max(0, Math.sin(clock * 3.4)), 8);
    S.e = ease(S.e, v.explode, (S.t < 2.5 && !lab ? 2.4 : 5) * quick, dt);
    const e = S.e, k = smoothstep(e, 0, 1);

    // gaze
    const gx = pointer.seen ? clamp((pointer.x - v.x * w) / (w * 0.42), -1, 1) : -0.45 + Math.sin(clock * 0.5) * 0.25;
    const gy = pointer.seen ? clamp((pointer.y - v.y * h) / (h * 0.5), -1, 1) : 0.05;
    S.gx = ease(S.gx, gx, 9 * quick, dt); S.gy = ease(S.gy, gy, 9 * quick, dt);
    const free = 1 - k * 0.8;
    globe.rotation.set(S.gy * 0.5 * free, (S.gx * 0.54 + (lab ? 0 : 0.4)) * free, 0);
    if (!calm && !lab) { globe.rotation.x += Math.sin(clock * 23) * 0.0025; globe.rotation.y += Math.sin(clock * 31) * 0.0025 }
    const near = pointer.seen ? 1 - Math.min(1, Math.hypot(pointer.x - v.x * w, pointer.y - v.y * h) / (Math.min(w, h) * 0.6)) : 0.35;
    S.pupil = ease(S.pupil, 0.1 + near * 0.15 + beat * 0.006, 5 * quick, dt);
    if (Math.abs(S.pupil - drawn) > 0.0015) dilate(drawn = S.pupil);
    // closed, nobody sees the inside
    lens.g.visible = core.g.visible = retina.g.visible = k > 0.004;
    well.scale.setScalar(Math.max(0.001, 1 - k)); spark.scale.setScalar(Math.max(0.001, (0.7 + near + beat * 0.4) * (1 - k)));

    // lids
    if (!calm && (S.next -= dt) < 0) { S.blink = 1; S.next = 2.6 + Math.abs(Math.sin(S.t * 12.9)) * 5 }
    S.blink = Math.max(0, S.blink - dt * 4.2);
    const shut = Math.sin(S.blink * Math.PI) * (1 - k);
    lidGroups[0].rotation.x = lerp(-0.66 + S.gy * 0.2, 0.02, shut); lidGroups[1].rotation.x = lerp(0.8 + S.gy * 0.14, 0, shut);
    lidGroups[0].position.set(0, (0.7 + S.spread) * k, 0.1 * k); lidGroups[1].position.set(0, -(0.7 + S.spread) * k, 0.1 * k);
    for (const d of drips) {
      const { x, l, i } = d.userData, f = calm ? 0.8 : (clock * 0.09 + i * 0.27) % 1, z = Math.sqrt(1.17 ** 2 - x * x) * 0.9;
      const s = l * (0.35 + 0.9 * f) * (1 - k);
      d.scale.set(1, Math.max(0.001, s), 1); d.position.set(x, -0.42 - s, z); d.rotation.x = -lidGroups[1].rotation.x;
      d.position.applyAxisAngle(tmp.set(1, 0, 0), -lidGroups[1].rotation.x * 0.6); d.visible = k < 0.6;
    }

    // dial
    dial.visible = !lab;
    if (!lab) {
      if (!D.grab) { const off = ((D.at * STEP - D.angle) % TAU + TAU * 1.5) % TAU - Math.PI; D.angle = ease(D.angle, D.angle + off, 5 * quick, dt) } // shortest way round
      wheel.rotation.z = D.angle;
      dial.position.set(0, 0, -0.3); dial.rotation.set(-0.04 + S.gy * 0.05, -0.1 + S.gx * 0.07, 0);
      slices.forEach((s, i) => { s.on = ease(s.on, i === D.at ? 1 : 0, 7 * quick, dt); s.face.color.lerpColors(faceOff, faceOn, s.on); s.letters.color.lerpColors(inkOff, inkOn, s.on) });
    }

    // the anatomical row: from the cornea at the front to the nerve at the back
    S.front = ease(S.front, v.layer < 4 ? 1 : [0.42, 0.42, 0.8, 0.12, 0.12][v.layer - 4], 4 * quick, dt); // out of the way of the text
    cornea.g.position.z = 2.75 * k * S.front; iris.g.position.z = 1.95 * k * S.front; lens.g.position.z = 1.35 * k * S.front; retina.g.position.z = -0.95 * k;
    // the shell opens wider when what matters is inside it
    S.spread = ease(S.spread, v.layer === 4 || v.layer === 5 ? 1.5 : 0.75, 4 * quick, dt);
    for (const { s, dir: d } of sectors) s.position.copy(d).multiplyScalar(S.spread * k);
    const spin = clock * 0.5 + k * 1.2;
    gyro[0].rotation.set(spin, 0.4, 0); gyro[1].rotation.set(0.6, spin * 1.3, 0); gyro[2].rotation.set(spin * 1.7, 1, spin); engine.rotation.y = -spin;

    // muscles hold on to the globe, wherever it looks
    turn.setFromEuler(globe.rotation);
    apex.set(0.12, 0.05, -2.75 - 0.95 * k);
    pull.forEach((u, i) => {
      dir.copy(u.out);
      from.copy(apex).addScaledVector(dir, 0.2 + 0.75 * k);
      const c = 1 + beat * 0.05 * (i % 2 ? 1 : -1);
      // a point lying on the globe, at polar angle t from the pupil; held = how much it follows the gaze
      const onGlobe = (p, t, r, held) => {
        p.copy(dir).multiplyScalar(Math.sin(t) * r); p.z = Math.cos(t) * r;
        p.applyQuaternion(half.identity().slerp(turn, held)).addScaledVector(dir, 0.7 * k); p.z -= 1.55 * k;
        return p;
      };
      if (u.s) {
        // from the insertion (s = 1) it hugs the globe, and past its equator it leaves for the apex
        onGlobe(insert, BACK, 1.05, 0);
        mid.copy(insert).addScaledVector(dir, Math.cos(BACK) * 0.75); mid.z -= Math.sin(BACK) * 0.75;
        u.s.update((s, p) => {
          if (s > 0.5) {
            const q = (s - 0.5) * 2, flat = 1 - smoothstep(q, 0.45, 1), thick = 0.006 + 0.036 * flat;
            onGlobe(p, lerp(BACK, 1.52, q), 1 + thick * 0.9, q * q);
            return [0.22 + 0.05 * q, thick];
          }
          const q = s * 2, a = (1 - q) * (1 - q), b = 2 * q * (1 - q), d = q * q, belly = Math.sin(Math.PI * q), cut = smoothstep(q, 0, 0.08);
          p.set(0, 0, 0).addScaledVector(from, a).addScaledVector(mid, b).addScaledVector(insert, d);
          return [lerp(0.07, 0.22, smoothstep(q, 0, 0.8)) * cut, (lerp(0.035, 0.042, q) + 0.07 * belly * c) * cut];
        }, dir);
        return;
      }
      onGlobe(insert, 2.15, 1.12, 0.6);
      from.addScaledVector(dir, 0.35);
      tmp.copy(insert).sub(from); const len = tmp.length(); tmp.normalize();
      for (const [o, at, l] of [[u.rod, 0.72, len * 0.56], [u.tube, 0.28, len * 0.5]]) { o.position.lerpVectors(from, insert, at); o.scale.y = l; o.quaternion.setFromUnitVectors(up, tmp) }
      u.cap.position.lerpVectors(from, insert, 0.53); u.cap.quaternion.copy(u.rod.quaternion);
      u.eyelet.position.copy(insert); u.eyelet.lookAt(apex);
    });
    for (const c of cords) c.s.update((s, p) => {
      const a = c.a + s * 2.6, r = c.r * (1 + k * 3.4 * s) + s * s * 0.16 * (c.r > 0 ? 1 : 0), z = -0.9 - s * c.len;
      p.set(Math.cos(a) * r, Math.sin(a) * r, z).lerp(tmp.set(Math.cos(a) * r, Math.sin(a) * r, z).applyQuaternion(turn), Math.pow(1 - s, 2));
      p.y -= 0.28 * s * s - 0.05 * Math.sin(clock * 1.1 + c.a + s * 3) * s; p.z -= 2.1 * k; p.x += 0.12 * s * s;
      const tip = 1 - 0.75 * smoothstep(s, 0.9, 1);
      return [c.w * tip, c.w * tip];
    }, up);

    // light the chosen part, leave the others in the dark
    const chosen = v.layer;
    parts.forEach((p, i) => {
      p.light = ease(p.light, chosen < 0 || chosen === i ? 1 : 0.42, 6 * quick, dt);
      if (Math.abs(p.light - p.shown) < 0.002) return;
      p.shown = p.light;
      for (const { m, c, e: env } of p.mats) { m.color.copy(c).multiplyScalar(p.light); m.envMapIntensity = env * p.light }
      if (p === cornea) p.mats[0].m.opacity = chosen === 1 ? 0.16 + 0.22 * p.light : 0.16;
    });

    // frame it: the row slides until the chosen part is in front of you
    const row = [0.5, 3.2, 2.75, 1.95, 0, -1.5, 0, -2.9, -3.1][chosen] ?? 0;
    S.yaw = ease(S.yaw, lab ? lerp(-0.5, [-0.8, -0.72, -0.62, -0.66, -0.8, -0.7, -0.75, -1.2, -1.25][chosen] ?? -0.98, k) : -0.62, 4 * quick, dt);
    drag.y = grab ? drag.y : ease(drag.y, 0, 0.8, dt); if (!lab) drag.x = ease(drag.x, 0, 2, dt);
    root.rotation.set(0.1 + drag.y + (lab ? 0.12 * k : 0), S.yaw + drag.x, 0);
    tmp.set(0, 0, -(row - (lab ? -0.4 * k : 0)) * 0.8).applyEuler(root.rotation);
    S.pan.x = ease(S.pan.x, tmp.x, 4 * quick, dt); S.pan.y = ease(S.pan.y, tmp.y, 4 * quick, dt); S.pan.z = ease(S.pan.z, tmp.z, 4 * quick, dt);
    root.position.copy(S.pan); root.position.y += Math.sin(clock * 0.7) * 0.025;
    S.zoom = ease(S.zoom, [0.95, 0.5, 0.46, 0.46, 0.72, 0.72, 0.95, 0.95, 1][chosen] ?? 1, 3 * quick, dt);
    camera.position.set(0, 0, v.dist * (1 + k * v.back) * S.zoom);
    camera.setViewOffset(w, h, (0.5 - v.x) * w, (0.5 - v.y) * h, w, h);
    renderer.render(scene, camera);
  }

  // If the graphics driver drops the context the page must know, instead of showing a hole
  canvas.addEventListener('webglcontextlost', ev => { ev.preventDefault(); running = false; opts.lost() });
  canvas.addEventListener('webglcontextrestored', () => opts.back());

  // Shaders take seconds to build on a modest graphics card: let the driver do it without freezing the page
  await renderer.compileAsync(scene, camera);
  ready = true;
  draw(0);
  return {
    start() { if (!running) { running = true; state = ''; idle = 0; last = performance.now(); requestAnimationFrame(frame) } },
    stop() { running = false },
    turn(i) { D.at = i },
  };
}

// Operating-theatre surroundings for the reflections: dark room, a few hard lamps
function theatre(renderer) {
  const s = new Scene(), box = new BoxGeometry(1, 1, 1);
  const add = (c, i, p, d) => { const m = new Mesh(box, new MeshBasicMaterial({ color: new Color(c).multiplyScalar(i), side: DoubleSide })); m.position.set(...p); m.scale.set(...d); s.add(m) };
  add(0x2a2322, 0.5, [0, 0, 0], [24, 24, 24]);
  add(0xfff2e4, 11, [-4, 8, 4], [3, 0.2, 2]);
  add(0xfff2e4, 8, [-8, 3, 5], [0.2, 3, 0.7]);
  add(0xb9d6de, 7, [9, 2, -2], [0.2, 8, 0.8]);
  add(0xffffff, 3.5, [1, 3, 10], [2.2, 0.5, 0.2]);
  add(0x7a0d08, 2, [0, -9, 0], [10, 0.2, 10]);
  const g = new PMREMGenerator(renderer), t = g.fromScene(s, 0.02).texture;
  g.dispose();
  return t;
}
