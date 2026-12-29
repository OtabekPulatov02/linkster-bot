import * as THREE from 'three';
import { renderer, setScene, render, resize, envTex, makeSky, canvasTex, shadowSun } from './engine.js';
import { preloadHero, makeHero3D, updateHero3D } from './hero3d.js';

const $ = (id) => document.getElementById(id);
const tg = window.Telegram?.WebApp;
const inTG = !!(tg && tg.initData);   // opened inside Telegram (not a plain browser)
try { if (inTG) { tg.ready(); tg.expand(); tg.setHeaderColor?.('#07080d'); tg.setBackgroundColor?.('#07080d'); tg.disableVerticalSwipes?.(); } } catch (e) {}
const haptic = (k = 'light') => { if (!inTG) return; try { k === 'err' ? tg.HapticFeedback.notificationOccurred('error') : tg.HapticFeedback.impactOccurred(k); } catch (e) {} };

// ---- language: Telegram user language, else the browser
const code = (tg?.initDataUnsafe?.user?.language_code || navigator.language || 'ru').slice(0, 2);
const LANG = ['ru', 'uz', 'en'].includes(code) ? code : (['kk', 'ky', 'tg', 'be', 'uk'].includes(code) ? 'ru' : 'en');
const TX = {
  ru: { tag: '24 игры, 1 герой', coins: 'Монеты', title: 'Кай', sub: 'Один персонаж в 24 играх. Сейчас открыты гонки, перестрелка и забег.',
    worlds: 'Миры', play: 'Играть', soon: 'Скоро', score: 'Очки', again: 'Ещё раз', hub: 'Все миры', over: 'Игра окончена', best: 'Рекорд', newBest: 'Новый рекорд!', soonT: 'В разработке.' },
  uz: { tag: "24 o'yin, 1 qahramon", coins: 'Tangalar', title: 'Kay', sub: "Bitta qahramon, 24 o'yin. Hozir poyga, otishma va yugurish ochiq.",
    worlds: 'Olamlar', play: "O'ynash", soon: 'Tez orada', score: 'Ochko', again: 'Yana', hub: 'Barcha olamlar', over: "O'yin tugadi", best: 'Rekord', newBest: 'Yangi rekord!', soonT: 'Ishlab chiqilmoqda.' },
  en: { tag: '24 games, 1 hero', coins: 'Coins', title: 'Kai', sub: 'One character across 24 games. Racing, the rooftop shootout and the run are open now.',
    worlds: 'Worlds', play: 'Play', soon: 'Soon', score: 'Score', again: 'Again', hub: 'All worlds', over: 'Game over', best: 'Best', newBest: 'New best!', soonT: 'In development.' },
};
export const T = TX[LANG];
document.querySelectorAll('[data-t]').forEach(el => { el.textContent = T[el.dataset.t] || ''; });

const G = (ru, uz, en) => ({ ru, uz, en })[LANG];
// one line per world: what Kai does there and the core mechanic (plain, no hype)
const W = (id, ic, n, p, live = false) => ({ id, ic, name: G(...n), pitch: G(...p), live });
const WORLDS = [
  W('race', '🏎️', ['Ночные гонки', 'Tungi poyga', 'Night Racing'], ['Шоссе ночью: меняй полосу, объезжай машины, собирай монеты.', "Tungi shosse: qatorni almashtiring, mashinalarni aylanib o'ting, tangalarni yig'ing.", 'A night highway: switch lanes, dodge traffic, grab coins.'], true),
  W('shooter', '🎯', ['Атака дронов', 'Dronlar hujumi', 'Drone Strike'], ['Крыша, волны дронов. Нажми на дрон, чтобы выстрелить.', "Tom, dronlar to'lqini. Otish uchun dronga bosing.", 'A rooftop and waves of drones. Tap a drone to fire.'], true),
  W('runner', '🏃', ['Неоновый забег', 'Neon yugurish', 'Neon Run'], ['Мост над городом: прыжок через барьер, подкат под ворота.', "Shahar ustidagi ko'prik: to'siqdan sakrash, darvoza ostidan sirpanish.", 'A bridge over the city: jump the barriers, slide under the gates.'], true),
  W(0, '🎬', ['Сюжетный экшн', 'Syujetli ekshn', 'Story Action'], ['Кай ищет пропавшего брата в портовом городе. 8 глав, погони, выбор в диалогах меняет финал.', "Kay port shahrida yo'qolgan akasini qidiradi. 8 bob, quvlashlar, dialogdagi tanlov finalni o'zgartiradi.", 'Kai searches a port city for his missing brother. 8 chapters, chases, dialogue choices change the ending.']),
  W(0, '🥊', ['Боёвка', 'Jang', 'Brawler'], ['Уличные бои один на один: связки ударов, блок, уклон свайпом. 30 соперников, у каждого свой стиль.', "Ko'chada yakkama-yakka jang: zarbalar, blok, svayp bilan chetlanish. 30 raqib.", 'One-on-one street fights: combos, block, swipe to dodge. 30 rivals, each with a style.']),
  W(0, '🪂', ['Вингсьют', 'Vingsyut', 'Wingsuit'], ['Прыжок с горы и полёт через кольца между скал. Наклон телефона — руль.', "Tog'dan sakrab, qoyalar orasidagi halqalardan uchish. Telefonni egish — rul.", 'Jump off a mountain and fly through rings between cliffs. Tilt the phone to steer.']),
  W(0, '🧗', ['Паркур', 'Parkur', 'Parkour'], ['Крыши, стены и краны. Прыжки по таймингу, бег по стене, сальто за очки.', "Tomlar, devorlar, kranlar. Vaqtida sakrash, devorda yugurish, saltolar.", 'Roofs, walls and cranes. Timed jumps, wall runs, flips for points.']),
  W(0, '🔭', ['Снайпер', 'Snayper', 'Sniper'], ['Один выстрел на задание: учитывай ветер и расстояние, цель видна 3 секунды.', "Har topshiriqqa bitta o'q: shamol va masofani hisobga oling, nishon 3 soniya ko'rinadi.", 'One shot per mission: read wind and range, the target shows for 3 seconds.']),
  W(0, '🧟', ['Зомби', 'Zombi', 'Zombies'], ['Ночь в супермаркете: баррикады из полок, мало патронов, держись до рассвета.', "Supermarketda tun: javonlardan barrikada, o'q kam, tonggacha chidang.", 'A night in a supermarket: shelf barricades, little ammo, hold out till dawn.']),
  W(0, '⚽', ['Футбол', 'Futbol', 'Football'], ['Пенальти и штрафные. Свайп задаёт силу и подкрутку, вратарь запоминает твои удары.', "Penalti va jarima zarbalari. Svayp kuch va aylanishni beradi, darvozabon zarbalaringizni eslaydi.", 'Penalties and free kicks. Swipe sets power and curl; the keeper learns your shots.']),
  W(0, '🏀', ['Баскетбол', 'Basketbol', 'Basketball'], ['Броски с разных точек на время. После серии попаданий открывается данк.', "Turli nuqtalardan vaqtga otish. Ketma-ket tushirsangiz, dank ochiladi.", 'Timed shots from different spots. A streak unlocks the dunk.']),
  W(0, '🛹', ['Скейт', 'Skeyt', 'Skate'], ['Скейтпарк: олли, кикфлипы, слайды по перилам. Трюки складываются в комбо.', "Skeytpark: olli, kikflip, panjara bo'ylab sirpanish. Tryuklar kombo bo'ladi.", 'A skatepark: ollies, kickflips, rail slides. Tricks chain into combos.']),
  W(0, '💨', ['Дрифт', 'Drift', 'Drift'], ['Горный серпантин ночью. Держи занос как можно дольше и не задень отбойник.', "Tungi tog' yo'li. Zanosni iloji boricha uzoq ushlang, to'siqqa tegmang.", 'A mountain pass at night. Hold the drift as long as you can without touching the rail.']),
  W(0, '🏍️', ['Мотокросс', 'Motokross', 'Motocross'], ['Пустыня и трамплины. Баланс наклоном, приземляйся на оба колеса.', "Cho'l va tramplinlar. Muvozanat egish bilan, ikki g'ildirakka qo'ning.", 'Desert jumps. Balance by tilting, land on both wheels.']),
  W(0, '🕶️', ['Стелс', 'Stels', 'Stealth'], ['Пробраться в офис корпорации: тени, камеры с зоной обзора, отвлечение охраны.', "Korporatsiya ofisiga kirish: soyalar, kameralar, qo'riqchini chalg'itish.", 'Sneak into a corporate office: shadows, camera cones, distracting guards.']),
  W(0, '🚀', ['Космос', 'Kosmos', 'Space'], ['Челнок, поле астероидов и ручная стыковка со станцией.', "Kema, asteroidlar maydoni va stansiyaga qo'lda ulanish.", 'A shuttle, an asteroid field and a manual docking with the station.']),
  W(0, '☕', ['Кофейня', 'Qahvaxona', 'Coffee Shop'], ['Симулятор: заказы, рецепты, ремонт зала, найм бариста.', "Simulyator: buyurtmalar, retseptlar, zalni ta'mirlash, barista yollash.", 'A sim: orders, recipes, renovating the room, hiring baristas.']),
  W(0, '🏝️', ['Выживание', 'Omon qolish', 'Survival'], ['Остров после крушения: вода, огонь, укрытие, крафт из обломков, день и ночь.', "Halokatdan keyingi orol: suv, olov, boshpana, siniqlardan hunarmandchilik.", 'An island after a crash: water, fire, shelter, crafting from wreckage, day and night.']),
  W(0, '🛡️', ['Оборона', 'Mudofaa', 'Tower Defense'], ['Дроны атакуют город. Ставь турели на крышах, а Кай бегает и чинит их.', "Dronlar shaharga hujum qiladi. Tomlarga turel qo'ying, Kay ularni tuzatadi.", 'Drones attack the city. Place turrets on roofs while Kai runs to repair them.']),
  W(0, '🎣', ['Рыбалка', 'Baliq ovi', 'Fishing'], ['Горное озеро: заброс, подсечка по натяжению лески, 40 видов рыбы.', "Tog' ko'li: tashlash, ip tarangligi bo'yicha ilish, 40 xil baliq.", 'A mountain lake: cast, strike by line tension, 40 kinds of fish.']),
  W(0, '🔦', ['Хоррор', 'Horror', 'Horror'], ['Заброшенная больница и фонарик с садящейся батареей. Опасность слышно раньше, чем видно.', "Tashlandiq kasalxona va o'chayotgan fonar. Xavf ko'rinishidan oldin eshitiladi.", 'An abandoned hospital and a flashlight with a dying battery. You hear danger before you see it.']),
  W(0, '🎵', ['Ритм', 'Ritm', 'Rhythm'], ['Кай танцует под трек: нажимай в такт, комбо меняют движения и свет на сцене.', "Kay trek ostida raqs tushadi: ritmda bosing, kombolar harakat va chiroqni o'zgartiradi.", 'Kai dances to a track: tap on the beat; combos change his moves and the stage lights.']),
  W(0, '🧩', ['Головоломки', 'Boshqotirma', 'Puzzles'], ['Комнаты-механизмы: поворачивай зеркала и двигай платформы, чтобы довести луч до двери.', "Mexanizm xonalar: nurni eshikka yetkazish uchun ko'zgu va platformalarni suring.", 'Machine rooms: turn mirrors and move platforms to guide a beam to the door.']),
  W(0, '🏙️', ['Песочница', 'Sandbox', 'Sandbox'], ['Свой район: строй дома, расставляй машины и прохожих, зови друзей по ссылке.', "O'z mahallangiz: uylar quring, mashina va odamlarni joylang, do'stlarni havola orqali chaqiring.", 'Your own district: build houses, place cars and people, invite friends by link.']),
];

// ---- storage (best scores, coins); may be unavailable in some webviews
const store = { get(k, d) { try { return JSON.parse(localStorage.getItem('kai_' + k)) ?? d; } catch (e) { return d; } },
  set(k, v) { try { localStorage.setItem('kai_' + k, JSON.stringify(v)); } catch (e) {} } };
let coins = store.get('coins', 0);
const showCoins = () => { $('coins').textContent = coins; };
showCoins();

function toast(html, ms = 2200) { const t = $('toast'); t.innerHTML = html; t.classList.remove('hide'); clearTimeout(toast.h); toast.h = setTimeout(() => t.classList.add('hide'), ms); }

// ---------------- hub scene
await preloadHero();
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

  const hero = makeHero3D(); scene.add(hero.root);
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
      updateHero3D(hero, dt, pose);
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
    if (w.live) startGame(w.id); else toast(`<b>${w.ic} ${w.name}</b><br>${w.pitch}<br><small>${T.soonT}</small>`, 5000);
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
