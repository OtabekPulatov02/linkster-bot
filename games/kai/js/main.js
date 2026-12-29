import * as THREE from 'three';
import { renderer, setScene, render, resize, envTex, makeSky, canvasTex, shadowSun } from './engine.js';
import { makeHero, animateHero } from './hero.js';

const $ = (id) => document.getElementById(id);
const tg = window.Telegram?.WebApp;
const inTG = !!(tg && tg.initData);   // opened inside Telegram (not a plain browser)
try { if (inTG) { tg.ready(); tg.expand(); tg.setHeaderColor?.('#07080d'); tg.setBackgroundColor?.('#07080d'); tg.disableVerticalSwipes?.(); } } catch (e) {}
const haptic = (k = 'light') => { if (!inTG) return; try { k === 'err' ? tg.HapticFeedback.notificationOccurred('error') : tg.HapticFeedback.impactOccurred(k); } catch (e) {} };

// ---- language: Telegram user language, else the browser
const code = (tg?.initDataUnsafe?.user?.language_code || navigator.language || 'ru').slice(0, 2);
const LANG = ['ru', 'uz', 'en'].includes(code) ? code : (['kk', 'ky', 'tg', 'be', 'uk'].includes(code) ? 'ru' : 'en');
const TX = {
  ru: { tag: '24 мира · 1 герой', coins: 'Монеты', title: 'Кай. Один герой — 24 мира', sub: 'Гонки, перестрелки, паркур и ещё 20 жанров — везде ты играешь за Кая.',
    worlds: 'Миры', play: 'Играть', soon: 'Скоро', score: 'Очки', again: 'Ещё раз', hub: 'Все миры', over: 'Игра окончена', best: 'Рекорд', newBest: 'Новый рекорд!', soonT: 'Этот мир ещё строится — скоро откроем.' },
  uz: { tag: '24 olam · 1 qahramon', coins: 'Tangalar', title: 'Kay. Bitta qahramon — 24 olam', sub: "Poyga, otishma, parkur va yana 20 janr — hammasida Kay bo'lib o'ynaysiz.",
    worlds: 'Olamlar', play: "O'ynash", soon: 'Tez orada', score: 'Ochko', again: 'Yana', hub: 'Barcha olamlar', over: "O'yin tugadi", best: 'Rekord', newBest: 'Yangi rekord!', soonT: "Bu olam hali qurilmoqda — tez orada ochiladi." },
  en: { tag: '24 worlds · 1 hero', coins: 'Coins', title: 'Kai. One hero — 24 worlds', sub: 'Racing, shootouts, parkour and 20 more genres — you play as Kai in every one.',
    worlds: 'Worlds', play: 'Play', soon: 'Soon', score: 'Score', again: 'Again', hub: 'All worlds', over: 'Game over', best: 'Best', newBest: 'New best!', soonT: 'This world is still being built — opening soon.' },
};
export const T = TX[LANG];
document.querySelectorAll('[data-t]').forEach(el => { el.textContent = T[el.dataset.t] || ''; });

const G = (ru, uz, en) => ({ ru, uz, en })[LANG];
const WORLDS = [
  { id: 'race', ic: '🏎️', name: G('Ночные гонки', 'Tungi poyga', 'Night Racing'), live: true },
  { id: 'shooter', ic: '🎯', name: G('Атака дронов', 'Dronlar hujumi', 'Drone Strike'), live: true },
  { id: 'runner', ic: '🏃', name: G('Неоновый забег', 'Neon yugurish', 'Neon Run'), live: true },
  { ic: '🎬', name: G('Сюжетный экшн', 'Syujetli ekshn', 'Story Action') }, { ic: '🥊', name: G('Боёвка', 'Jang', 'Brawler') },
  { ic: '🚁', name: G('Полёты', 'Parvoz', 'Flight') }, { ic: '🧗', name: G('Паркур', 'Parkur', 'Parkour') },
  { ic: '🔭', name: G('Снайпер', 'Snayper', 'Sniper') }, { ic: '🧟', name: G('Зомби', 'Zombi', 'Zombies') },
  { ic: '⚽', name: G('Футбол', 'Futbol', 'Football') }, { ic: '🏀', name: G('Баскетбол', 'Basketbol', 'Basketball') },
  { ic: '🛹', name: G('Скейт', 'Skeyt', 'Skate') }, { ic: '💨', name: G('Дрифт', 'Drift', 'Drift') },
  { ic: '🏍️', name: G('Мото', 'Moto', 'Moto') }, { ic: '🕶️', name: G('Стелс', 'Stels', 'Stealth') },
  { ic: '🚀', name: G('Космос', 'Kosmos', 'Space') }, { ic: '🏗️', name: G('Симулятор', 'Simulyator', 'Simulator') },
  { ic: '🏕️', name: G('Выживание', 'Omon qolish', 'Survival') }, { ic: '🛡️', name: G('Оборона башен', 'Minora himoyasi', 'Tower Defense') },
  { ic: '🎣', name: G('Рыбалка', 'Baliq ovi', 'Fishing') }, { ic: '👻', name: G('Хоррор', 'Horror', 'Horror') },
  { ic: '🎵', name: G('Ритм', 'Ritm', 'Rhythm') }, { ic: '🧩', name: G('Головоломки', 'Boshqotirma', 'Puzzles') },
  { ic: '🌍', name: G('Песочница', 'Sandbox', 'Sandbox') },
];

// ---- storage (best scores, coins); may be unavailable in some webviews
const store = { get(k, d) { try { return JSON.parse(localStorage.getItem('kai_' + k)) ?? d; } catch (e) { return d; } },
  set(k, v) { try { localStorage.setItem('kai_' + k, JSON.stringify(v)); } catch (e) {} } };
let coins = store.get('coins', 0);
const showCoins = () => { $('coins').textContent = coins; };
showCoins();

function toast(msg) { const t = $('toast'); t.textContent = msg; t.classList.remove('hide'); clearTimeout(toast.h); toast.h = setTimeout(() => t.classList.add('hide'), 2200); }

// ---------------- hub scene
const hub = (() => {
  const scene = new THREE.Scene();
  scene.environment = envTex;
  scene.environmentIntensity = 0.35;
  scene.add(makeSky(0x0c1024, 0x241433, 0x07080d, new THREE.Vector3(0.4, 0.25, -1), 0xff7a2a, 0.02));
  scene.fog = new THREE.Fog(0x120d1d, 14, 40);
  const cam = new THREE.PerspectiveCamera(36, innerWidth / innerHeight, 0.1, 2000);

  // stage: glossy disc, glowing ring
  const disc = new THREE.Mesh(new THREE.CylinderGeometry(2.1, 2.25, 0.22, 72),
    new THREE.MeshPhysicalMaterial({ color: 0x15171f, roughness: 0.22, metalness: 0.6, clearcoat: 1, clearcoatRoughness: 0.15 }));
  disc.position.y = -0.11; disc.receiveShadow = true; scene.add(disc);
  const ring = new THREE.Mesh(new THREE.TorusGeometry(2.17, 0.025, 12, 120), new THREE.MeshBasicMaterial({ color: 0xff7a1a }));
  ring.rotation.x = Math.PI / 2; ring.position.y = 0.005; scene.add(ring);
  const floor = new THREE.Mesh(new THREE.CircleGeometry(40, 64), new THREE.MeshStandardMaterial({ color: 0x0b0c12, roughness: 0.9 }));
  floor.rotation.x = -Math.PI / 2; floor.position.y = -0.22; floor.receiveShadow = true; scene.add(floor);
  // background pillars with light strips, for depth
  for (let i = 0; i < 14; i++) {
    const a = Math.PI * (0.55 + (i / 13) * 0.9), r = 11 + (i % 3) * 2.5, hgt = 3 + (i * 7 % 5);   // only behind the hero
    const p = new THREE.Mesh(new THREE.BoxGeometry(0.7, hgt, 0.7), new THREE.MeshStandardMaterial({ color: 0x12141c, roughness: 0.6, metalness: 0.4 }));
    p.position.set(Math.sin(a) * r, hgt / 2 - 0.22, Math.cos(a) * r - 3); scene.add(p);
    const s = new THREE.Mesh(new THREE.BoxGeometry(0.06, hgt * 0.8, 0.72), new THREE.MeshBasicMaterial({ color: i % 2 ? 0x00e5ff : 0xff7a1a }));
    s.position.copy(p.position); scene.add(s);
  }
  const key = shadowSun(0xfff1e0, 2.6, new THREE.Vector3(3, 7, 5), 4, 1024); scene.add(key);
  const rimA = new THREE.SpotLight(0xff7a1a, 60, 14, 0.6, 0.6); rimA.position.set(-3, 3.5, -3); rimA.target.position.set(0, 1, 0); scene.add(rimA, rimA.target);
  const rimB = new THREE.SpotLight(0x00e5ff, 50, 14, 0.6, 0.6); rimB.position.set(3.2, 2.8, -2.5); rimB.target.position.set(0, 1, 0); scene.add(rimB, rimB.target);
  scene.add(new THREE.HemisphereLight(0x6a7cff, 0x1a0f10, 0.5));

  const hero = makeHero(); scene.add(hero.root);
  let t = 0, waveAt = 2.5;
  return {
    scene, cam, hero,
    update(dt) {
      t += dt;
      const narrow = innerWidth / innerHeight < 0.8;
      // hero stands in the upper-right part of the screen, above the cards sheet and beside the title
      const d = narrow ? 8.4 : 7.2;
      cam.position.set(Math.sin(t * 0.12) * 0.5, 1.35, d);
      cam.lookAt(0, 0.95, 0);
      const w = innerWidth, h = innerHeight;
      cam.setViewOffset(w, h, narrow ? -w * 0.25 : -w * 0.2, narrow ? h * 0.19 : h * 0.16, w, h);
      hero.root.rotation.y = -0.45 + Math.sin(t * 0.3) * 0.35;
      ring.material.color.setHSL(0.07, 1, 0.5 + Math.sin(t * 2) * 0.08);
      const pose = (t > waveAt && t < waveAt + 2.2) ? 'wave' : 'idle';
      if (t > waveAt + 9) waveAt = t + 1;
      animateHero(hero, dt, pose);
    },
  };
})();

// ---------------- cards
function buildCards() {
  const live = WORLDS.filter(w => w.live).length;
  $('cards').parentElement.querySelector('h2').innerHTML = `${T.worlds} <small>${live}/${WORLDS.length}</small>`;
  $('cards').innerHTML = WORLDS.map((w, i) => `<button class="card ${w.live ? 'live' : 'soon'}" data-i="${i}">
    <span class="ic">${w.ic}</span><span><b>${w.name}</b><br><i>${w.live ? '▶ ' + T.play : T.soon}</i></span></button>`).join('');
  $('cards').onclick = (e) => {
    const b = e.target.closest('.card'); if (!b) return;
    const w = WORLDS[+b.dataset.i]; haptic('light');
    if (w.live) startGame(w.id); else toast(`${w.ic} ${w.name}: ${T.soonT}`);
  };
}

// ---------------- game manager
let current = null, mode = 'hub', paused = false;
const api = {
  T, LANG, haptic,
  score(n) { $('score').textContent = Math.floor(n); },
  extra(html) { $('extra').innerHTML = html; },
  hp(f) { $('bar').classList.remove('hide'); $('bar').firstElementChild.style.width = `${Math.max(0, f) * 100}%`; },
  hint(text, ms = 3500) { const h = $('hint'); h.textContent = text; h.style.opacity = 1; clearTimeout(api._h); api._h = setTimeout(() => { h.style.opacity = 0; }, ms); },
  coin(n = 1) { coins += n; store.set('coins', coins); showCoins(); },
  over(score) {
    if (mode !== 'game') return;
    mode = 'over'; haptic('err');
    const id = current.id, best = store.get('best_' + id, 0);
    const nb = score > best; if (nb) store.set('best_' + id, Math.floor(score));
    $('overTitle').textContent = T.over;
    $('overScore').textContent = Math.floor(score);
    $('overBest').textContent = nb ? `🏆 ${T.newBest}` : `${T.best}: ${best}`;
    $('over').classList.remove('hide');
  },
};

const loaders = { race: () => import('./race.js'), shooter: () => import('./shooter.js'), runner: () => import('./runner.js') };
async function startGame(id) {
  const modl = await loaders[id]();
  current?.dispose?.();
  $('bar').classList.add('hide'); $('extra').innerHTML = ''; api.score(0);
  current = modl.create(api); current.id = id;
  setScene(current.scene, current.cam, current.bloom);
  resize(current.cam);
  mode = 'game';
  $('hub').classList.add('hide'); $('over').classList.add('hide'); $('hud').classList.remove('hide');
  try { inTG && tg.BackButton.show(); } catch (e) {}
}
function toHub() {
  current?.dispose?.(); current = null; mode = 'hub';
  setScene(hub.scene, hub.cam, { strength: 0.55, radius: 0.55, threshold: 0.9 }); resize(hub.cam);
  $('hud').classList.add('hide'); $('over').classList.add('hide'); $('hub').classList.remove('hide');
  try { inTG && tg.BackButton.hide(); } catch (e) {}
}
$('back').onclick = () => { haptic('light'); toHub(); };
$('toHub').onclick = toHub;
$('again').onclick = () => startGame(current.id);
try { inTG && tg.BackButton.onClick(toHub); } catch (e) {}

// ---------------- input: taps, swipes, keys are forwarded to the running game
let sx = 0, sy = 0, st = 0, dragging = false;
renderer.domElement.addEventListener('pointerdown', (e) => { sx = e.clientX; sy = e.clientY; st = performance.now(); dragging = true; if (mode === 'game') current.onDown?.(e.clientX, e.clientY); });
renderer.domElement.addEventListener('pointermove', (e) => { if (dragging && mode === 'game') current.onMove?.(e.clientX, e.clientY, e.clientX - sx, e.clientY - sy); });
renderer.domElement.addEventListener('pointerup', (e) => {
  dragging = false; if (mode !== 'game') return;
  const dx = e.clientX - sx, dy = e.clientY - sy, d = Math.hypot(dx, dy);
  current.onUp?.(e.clientX, e.clientY);
  if (d > 28 && performance.now() - st < 600) current.onSwipe?.(Math.abs(dx) > Math.abs(dy) ? (dx > 0 ? 'right' : 'left') : (dy > 0 ? 'down' : 'up'));
  else if (d <= 28) current.onTap?.(e.clientX, e.clientY);
});
addEventListener('keydown', (e) => {
  if (mode !== 'game') return;
  const k = { ArrowLeft: 'left', a: 'left', ArrowRight: 'right', d: 'right', ArrowUp: 'up', w: 'up', ' ': 'up', ArrowDown: 'down', s: 'down' }[e.key];
  if (k) { e.preventDefault(); current.onSwipe?.(k); current.onKey?.(k, true); }
});
addEventListener('keyup', (e) => { if (mode === 'game') { const k = { ArrowLeft: 'left', ArrowRight: 'right' }[e.key]; if (k) current.onKey?.(k, false); } });
addEventListener('resize', () => resize(mode === 'hub' ? hub.cam : current?.cam));
document.addEventListener('visibilitychange', () => { paused = document.hidden; clock.getDelta(); });

// ---------------- loop
const clock = new THREE.Clock();
function frame() {
  requestAnimationFrame(frame);
  if (paused) return;
  const dt = Math.min(clock.getDelta(), 1 / 30);
  if (mode === 'hub') hub.update(dt); else if (current) current.update(dt, mode === 'over');
  render();
}

buildCards();
toHub();
frame();
setTimeout(() => { $('loader').style.opacity = 0; setTimeout(() => $('loader').remove(), 500); }, 350);

// deep links for testing / bot buttons: ?game=race
const q = new URLSearchParams(location.search);
const want = q.get('game') || tg?.initDataUnsafe?.start_param;
if (want && loaders[want]) startGame(want);
window.__kai = { startGame, toHub, api, hub };
