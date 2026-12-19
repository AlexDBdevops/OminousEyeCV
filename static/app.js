const root = document.documentElement, $ = s => document.querySelector(s), $$ = s => [...document.querySelectorAll(s)];
const reducedMotion = matchMedia('(prefers-reduced-motion: reduce)').matches, compact = matchMedia('(max-width: 860px)');
const bootStarted = performance.now(), MIN_BOOT_MS = 1000, boot = $('#bootloader'), bootFill = $('#boot-progress'), bootPercent = $('#boot-percent'), bootMeter = $('.boot-meter'), bootLabel = $('#boot-label');
const bootCopy = [
  ['Waking the eye', 'Despertando el ojo'],
  ['Weaving the signal', 'Trazando la señal'],
  ['Building the iris', 'Construyendo el iris'],
  ['Calibrating focus', 'Calibrando el enfoque'],
  ['Eye online', 'Ojo en línea'],
];
let bootTarget = 8, bootValue = 0;
// Both languages stay in the label, so switching language while it loads still works
const bootText = index => bootLabel.replaceChildren(...bootCopy[index].map((text, i) => {
  const span = document.createElement('span');
  span.dataset.lang = i ? 'es' : 'en'; span.textContent = text;
  return span;
}));
// Until the page is shown, screen readers and the keyboard stay out of what is underneath
const main = $('main');
main.inert = true; main.setAttribute('aria-busy', 'true');
// Never more than a few seconds behind the loader: if the eye is slow, the text goes first
// and the eye fades in when it is ready (the inline script in <head> is the last resort).
setTimeout(finishBoot, 4500);

const paintBoot = () => {
  bootValue += (bootTarget - bootValue) * 0.045;
  const value = Math.min(99, Math.floor(bootValue));
  bootFill.style.width = `${value}%`; bootPercent.textContent = `${String(value).padStart(2, '0')}%`;
  bootMeter.setAttribute('aria-valuenow', value);
  if (root.classList.contains('booting')) requestAnimationFrame(paintBoot);
};
requestAnimationFrame(paintBoot);
const bootStage = index => { bootTarget = [18, 38, 67, 91, 100][index]; bootText(index) };
let bootFinished = false;
async function finishBoot() {
  if (bootFinished) return;
  bootFinished = true; bootStage(4);
  await new Promise(resolve => setTimeout(resolve, Math.max(0, MIN_BOOT_MS - (performance.now() - bootStarted))));
  bootValue = 100; bootFill.style.width = '100%'; bootPercent.textContent = '100%'; bootMeter.setAttribute('aria-valuenow', 100);
  requestAnimationFrame(() => {
    boot.classList.add('leaving');
    root.classList.remove('booting');
    main.inert = false; main.removeAttribute('aria-busy');
    setTimeout(() => boot.remove(), 900);
  });
}

// Background
import('./pcb.js').then(m => m.board($('#still-board'), $('#rain'), reducedMotion));

// Language
// Each language has its own address (/ and /es/); the switch changes the text in place and keeps
// the address in step, so a copied link opens in the language that was on screen.
const showLang = () => {
  const path = root.lang === 'es' ? '/es/' : '/', link = $('#lang');
  if (location.pathname !== path && (location.pathname === '/' || location.pathname === '/es/')) history.replaceState(null, '', path + location.hash);
  link.href = root.lang === 'es' ? '/' : '/es/';
};
showLang();
$('#lang').addEventListener('click', e => {
  e.preventDefault();
  root.lang = root.lang === 'es' ? 'en' : 'es';
  try { localStorage.setItem('lang', root.lang) } catch (e) { /* private mode */ }
  showLang();
});

// DevOps / Sysadmin
const tabs = $$('[role=tab]');
function select(tab) {
  tabs.forEach(t => {
    const on = t === tab;
    t.setAttribute('aria-selected', on); t.tabIndex = on ? 0 : -1;
    document.getElementById(t.getAttribute('aria-controls')).classList.toggle('on', on);
  });
}

// The dial around the eye, the buttons next to it and the tabs are the same choice
const picks = $$('#pick button'), see = $('#see');
let chosen = 0, machine;
function choose(i) {
  chosen = i;
  picks.forEach((b, j) => b.setAttribute('aria-pressed', j === i));
  see.hash = tabs[i] ? 'experience' : 'babylonia';
  see.querySelector(':scope > span:last-child').textContent = picks[i].firstElementChild.textContent;
  if (tabs[i]) select(tabs[i]);
  machine?.turn(i);
}
picks.forEach((b, i) => b.addEventListener('click', () => choose(i)));

tabs.forEach((t, i) => {
  t.addEventListener('click', () => choose(i));
  t.addEventListener('keydown', e => {
    const to = { ArrowRight: i + 1, ArrowLeft: i - 1, Home: 0, End: tabs.length - 1 }[e.key];
    if (to === undefined) return;
    e.preventDefault();
    const n = (to + tabs.length) % tabs.length; choose(n); tabs[n].focus();
  });
});

// Skill levels fill in when they come into view
new IntersectionObserver((en, o) => { if (en[0].isIntersecting) { en[0].target.classList.add('vis'); o.disconnect() } }, { threshold: 0.15 }).observe($('.skills'));

// Copy the address
$$('.copy').forEach(b => b.addEventListener('click', () => navigator.clipboard?.writeText(b.dataset.copy).then(() => {
  const [a, c] = [b.querySelector('.c0'), b.querySelector('.c1')];
  a.hidden = true; c.hidden = false;
  setTimeout(() => { a.hidden = false; c.hidden = true }, 1600);
})));

// Project videos: play when visible, pause when not; respect reduced-motion
const projectVideos = $$('.project-video');
if (projectVideos.length) {
  if (reducedMotion) {
    projectVideos.forEach(v => { v.removeAttribute('loop'); v.pause(); v.controls = true });
  } else {
    const videoIO = new IntersectionObserver(entries => {
      entries.forEach(e => {
        const v = e.target;
        if (e.isIntersecting && e.intersectionRatio > 0.3) {
          v.play().catch(() => {}); // autoplay policy may reject
        } else {
          v.pause();
        }
      });
    }, { threshold: [0, 0.3, 0.5, 1], rootMargin: '100px' });
    projectVideos.forEach(v => videoIO.observe(v));
  }
}

// Babylonia: the scroll position is the only state. It takes the eye apart first and then goes
// through the nine parts; choosing a part just scrolls to its place.
const track = $('#track'), stage = $('#stage'), hero = $('#hero'), name = $('h1'), intro = $('.hero-text'), layers = $$('.layer'), OPEN = 0.16, END = 0.95;
const progress = () => Math.min(1, Math.max(0, -track.getBoundingClientRect().top / (track.offsetHeight - innerHeight)));
const layerAt = p => p < OPEN ? -1 : Math.min(layers.length - 1, Math.floor((p - OPEN) / (END - OPEN) * layers.length));
function goTo(i) {
  const p = OPEN + (i + 0.5) / layers.length * (END - OPEN);
  scrollTo({ top: scrollY + track.getBoundingClientRect().top + p * (track.offsetHeight - innerHeight), behavior: reducedMotion ? 'auto' : 'smooth' });
}
layers.forEach((l, i) => l.querySelector('button').addEventListener('click', () => { if (!root.classList.contains('no3d')) goTo(i) }));
let current = -2;
function sync() {
  const i = Math.max(0, layerAt(progress()));
  if (i === current) return;
  current = i;
  layers.forEach((l, j) => { l.classList.toggle('on', j === i); l.querySelector('button').toggleAttribute('aria-current', j === i) });
}
let syncing = 0;
const onScroll = () => { if (!syncing) syncing = requestAnimationFrame(() => { syncing = 0; sync() }) };
addEventListener('scroll', onScroll, { passive: true });
sync();

const canvas = $('#machine');

// The sections have no background of their own, so the eye is trimmed to the one it belongs to
const trim = (top, bottom) => { canvas.style.clipPath = `inset(${Math.max(0, top).toFixed(0)}px 0 ${Math.max(0, canvas.clientHeight - bottom).toFixed(0)}px)` };

// Where the eye goes: centre and size for each part of the page
function view() {
  const c = compact.matches;
  if (stage.getBoundingClientRect().top < innerHeight && track.getBoundingClientRect().bottom > 0) {
    const p = progress(), box = stage.getBoundingClientRect(), y = box.top / innerHeight;
    trim(box.top, box.bottom + 24);
    return { lab: true, x: c ? 0.5 : 0.67, y: (c ? 0.29 : 0.5) + y, dist: c ? 13 : 8.6, back: c ? 0.45 : 0.62, explode: Math.min(1, p / OPEN), layer: layerAt(p) };
  }
  trim(0, hero.getBoundingClientRect().bottom + 24);
  const rest = { lab: false, back: 0.4, explode: 0, layer: -1 };
  if (!c) return { ...rest, x: 0.74, y: 0.5 + hero.getBoundingClientRect().top / innerHeight, dist: Math.max(8.5, 15 * innerHeight / innerWidth) };
  // On narrow screens it fills the gap between the name and the text
  const top = name.getBoundingClientRect().bottom, bottom = intro.getBoundingClientRect().top;
  return { ...rest, x: 0.5, y: (top + bottom) / 2 / innerHeight, dist: Math.max(8.4 * innerHeight / (bottom - top), 8 * innerHeight / innerWidth) };
}

// The 3D part loads after the text. If it cannot be drawn, or the graphics driver gives up halfway,
// a still picture takes its place and the nine parts become a plain list.
function flat(why) {
  root.classList.add('no3d');
  root.dataset.no3d = why;
  removeEventListener('scroll', onScroll);
  layers.forEach(l => l.classList.remove('on'));
}
try {
  if (navigator.connection?.saveData) throw new Error('data saver');
  if (!document.createElement('canvas').getContext('webgl2')) throw new Error('no WebGL 2');
  bootStage(1);
  const [{ mount }] = await Promise.all([import('./machine.js'), document.fonts.load('400 176px Rakkas').catch(() => {})]);
  bootStage(2);
  machine = await mount(canvas, { dial: { surface: $('#dial'), names: picks.map(b => b.firstElementChild.textContent), select: choose }, view, reducedMotion, surface: $('#view'), pick: goTo, lost: () => flat('context lost'), back: () => location.reload() });
  bootStage(3);
  machine.turn(chosen);
  canvas.classList.add('ready');
  // Draw only while the hero or Babylonia is on screen
  const seen = new Set(), update = () => { canvas.style.visibility = seen.size ? '' : 'hidden'; seen.size && !document.hidden ? machine.start() : machine.stop() };
  const io = new IntersectionObserver(es => { es.forEach(e => seen[e.isIntersecting ? 'add' : 'delete'](e.target)); update() });
  [hero, track].forEach(e => io.observe(e));
  document.addEventListener('visibilitychange', update);
  await finishBoot();
} catch (e) {
  flat(e.message);
  await finishBoot();
}
