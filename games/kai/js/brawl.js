// Chapter 4 "Street Fights": one-on-one in a neon alley behind the arcade.
// Tap: jab/cross combo · swipe ↑: kick · swipe ↓: block · swipe ←: dodge back · swipe →: dash in.
// Dodge or block a telegraphed attack (the rival flashes red) to open a counter window. Fill RAGE for a finisher.
import * as THREE from 'three';
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js';
import { envTex, makeSky, canvasTex, noise, shadowSun, Bursts } from './engine.js';
import { makeActor, loop, once, updateActor, flash } from './actors.js';
import { clone } from './props.js';
import { skyEnv, pbrify, lightShaft, SmokeVolumes, weather, Debris, instanced, crispShadows, Q } from './fx.js';

// slices of the Moveset clips (fractions of the clip): [from, to, hit-at]
const MOVES = {
  jab: ['punch', 0.06, 0.22, 0.15], cross: ['punch', 0.3, 0.47, 0.4], kick: ['kick', 0.22, 0.62, 0.45],
};
const RIVAL = {
  bull: { hp: 140, dmg: 0.16, speed: 0.75, wind: 0.75, rest: [1.6, 2.6], block: 0.15, dodge: 0.0, combo: 1 },
  wasp: { hp: 90, dmg: 0.08, speed: 1.35, wind: 0.42, rest: [0.7, 1.4], block: 0.1, dodge: 0.35, combo: 3 },
  razor: { hp: 160, dmg: 0.12, speed: 1.1, wind: 0.5, rest: [0.9, 1.7], block: 0.35, dodge: 0.2, combo: 2 },
};

function brickTex() {
  return canvasTex(512, 512, (g, w, h) => {
    noise(g, w, h, '#2b1a22', 0.2, 12000, 2);
    for (let y = 0; y < h; y += 32) for (let x = (y / 32) % 2 ? -32 : 0; x < w; x += 64) {
      g.fillStyle = `rgba(${90 + Math.random() * 40},${40 + Math.random() * 20},${40 + Math.random() * 20},.55)`; g.fillRect(x + 2, y + 2, 60, 28);
    }
  }, [6, 2]);
}
function neonText(text, c, w = 1024, h = 256, size = 150) {
  const t = canvasTex(w, h, (g) => { g.clearRect(0, 0, w, h); g.font = `900 ${size}px Arial Black, Arial`; g.textAlign = 'center'; g.textBaseline = 'middle'; g.shadowColor = c; g.shadowBlur = 36; g.fillStyle = c; g.fillText(text, w / 2, h / 2); });
  return new THREE.MeshBasicMaterial({ map: t, transparent: true, toneMapped: false, depthWrite: false });
}

export function create(api, M) {
  const L = api.LANG, tx = (ru, uz, en) => ({ ru, uz, en })[L];
  const R = RIVAL[M.rival];
  const scene = new THREE.Scene();
  { // image-based lighting from the alley's own neon: a dark dome with pink and cyan strips, prefiltered
    const neonA = new THREE.Mesh(new THREE.PlaneGeometry(30, 4), new THREE.MeshBasicMaterial({ color: new THREE.Color(0xff2d8a).multiplyScalar(4), side: THREE.DoubleSide }));
    neonA.position.set(-20, 6, 0); neonA.lookAt(0, 6, 0);
    const neonB = neonA.clone(); neonB.material = new THREE.MeshBasicMaterial({ color: new THREE.Color(0x00e5ff).multiplyScalar(4), side: THREE.DoubleSide }); neonB.position.set(20, 6, 0); neonB.lookAt(0, 6, 0);
    scene.environment = skyEnv(makeSky(0x05040a, 0x140a1e, 0x050307), [neonA, neonB]); scene.environmentIntensity = 0.7;
  }
  scene.background = new THREE.Color(0x07050c);
  scene.fog = new THREE.Fog(0x120818, 8, 30);
  const cam = new THREE.PerspectiveCamera(45, innerWidth / innerHeight, 0.1, 200);
  scene.add(new THREE.HemisphereLight(0x8a6dff, 0x1a0a10, 0.55));
  const key = crispShadows(shadowSun(0xffe0d0, 1.1, new THREE.Vector3(2, 8, 6), 6, 1024), 6, 2048); scene.add(key, key.target);
  const pink = new THREE.SpotLight(0xff2d8a, 45, 18, 0.7, 0.6); pink.position.set(-4, 5, 2); pink.target.position.set(0, 0, 0); scene.add(pink, pink.target);
  const cyan = new THREE.SpotLight(0x00e5ff, 40, 18, 0.7, 0.6); cyan.position.set(4, 5, 1); cyan.target.position.set(0, 0, 0); scene.add(cyan, cyan.target);

  // alley: wet floor, brick walls, arcade sign, dumpster, barrels, cables, steam
  const floor = new THREE.Mesh(new THREE.PlaneGeometry(40, 20), pbrify(new THREE.MeshPhysicalMaterial({ color: 0x121016, roughness: 0.25, metalness: 0.2, clearcoat: 1, clearcoatRoughness: 0.15 }), 'asphalt', [6, 3]));
  floor.rotation.x = -Math.PI / 2; floor.receiveShadow = true; scene.add(floor);
  const wall = new THREE.Mesh(new THREE.PlaneGeometry(40, 12), pbrify(new THREE.MeshStandardMaterial({ map: brickTex(), roughness: 0.9 }), 'concrete', [6, 2]));
  wall.position.set(0, 6, -3.2); wall.receiveShadow = true; scene.add(wall);
  const sign = new THREE.Mesh(new THREE.PlaneGeometry(6.5, 1.6), neonText('ARCADE', '#00e5ff')); sign.position.set(-1.8, 3.6, -3.15); scene.add(sign);
  const sign2 = new THREE.Mesh(new THREE.PlaneGeometry(3.2, 0.9), neonText('OPEN 24H', '#ff2d8a', 1024, 256, 120)); sign2.position.set(3.2, 2.6, -3.15); scene.add(sign2);
  const door = new THREE.Mesh(new THREE.PlaneGeometry(1.3, 2.3), new THREE.MeshStandardMaterial({ color: 0x0a1418, emissive: 0x00e5ff, emissiveIntensity: 0.15 })); door.position.set(1.4, 1.15, -3.14); scene.add(door);
  const metal = new THREE.MeshStandardMaterial({ color: 0x2c5a3a, roughness: 0.6, metalness: 0.5 });
  const dump = new THREE.Mesh(new RoundedBoxGeometry(2.2, 1.3, 1.1, 3, 0.06), metal); dump.position.set(-4.2, 0.65, -2.3); dump.castShadow = true; scene.add(dump);
  const barrelM = new THREE.MeshStandardMaterial({ color: 0x7a2a1a, roughness: 0.5, metalness: 0.6 });
  for (const [x, z] of [[4.4, -2.2], [5.1, -1.6], [-6, -1.2]]) { const b = new THREE.Mesh(new THREE.CylinderGeometry(0.32, 0.32, 0.95, 18), barrelM); b.position.set(x, 0.48, z); b.castShadow = true; scene.add(b); }
  const fire = new THREE.PointLight(0xff7a2a, 12, 5); fire.position.set(5.1, 1.2, -1.6); scene.add(fire);
  for (const x of [-7, 7]) { const p = clone('palm'); p.scale.setScalar(0.7); p.position.set(x, 0, -2.8); scene.add(p); }
  // crowd silhouettes along the back
  const crowdM = new THREE.MeshStandardMaterial({ color: 0x050407, roughness: 1 });
  for (let i = 0; i < 14; i++) {
    const h = 1.5 + Math.random() * 0.35, g = new THREE.Group();
    const body = new THREE.Mesh(new THREE.CapsuleGeometry(0.22, h - 0.7, 4, 8), crowdM); body.position.y = h / 2; g.add(body);
    const head = new THREE.Mesh(new THREE.SphereGeometry(0.15, 10, 8), crowdM); head.position.y = h + 0.05; g.add(head);
    g.position.set(-6.5 + i * 1.0 + Math.random() * 0.3, 0, -2.3 - Math.random() * 0.6); g.userData.ph = Math.random() * 6; scene.add(g);
    (scene.userData.crowd ||= []).push(g);
  }
  const steam = new Bursts(scene, 300), fx = new Bursts(scene, 500);
  // volumetric beams from the two spotlights
  const shafts = [];
  for (const [sp, c] of [[pink, 0xff6ab0], [cyan, 0x7ff0ff]]) {
    const b = lightShaft(c, { length: 7, radius: 2.8, strength: 0.22 }); b.position.copy(sp.position); b.lookAt(0, 0, 0); b.rotateX(-Math.PI / 2); scene.add(b); shafts.push(b);
  }
  const vol = new SmokeVolumes(scene, 6), debris = new Debris(scene, 120);
  const rain = weather('rain', { count: 3500, box: [22, 12, 10], center: new THREE.Vector3(0, 6, 0), wind: [-1, 0] }); scene.add(rain);
  const embers = weather('embers', { count: 300, box: [1.2, 3, 1.2], center: new THREE.Vector3(5.1, 2.2, -1.6) }); scene.add(embers);
  // GPU-instanced litter on the wet floor: cans and paper scraps (one draw call each)
  { const T = []; for (let i = 0; i < Math.round(260 * Q); i++) T.push({ p: new THREE.Vector3((Math.random() - 0.5) * 18, 0.02, -3 + Math.random() * 5), r: Math.random() * 6.28, s: 0.6 + Math.random() * 0.8 });
    const can = new THREE.CylinderGeometry(0.035, 0.035, 0.12, 8); can.rotateZ(Math.PI / 2); can.translate(0, 0.035, 0);
    scene.add(instanced({ geometry: can, material: new THREE.MeshStandardMaterial({ color: 0x9aa0aa, metalness: 0.9, roughness: 0.35 }) }, T.slice(0, T.length / 2), { tint: 0xcc4444 }));
    const paper = new THREE.PlaneGeometry(0.16, 0.12); paper.rotateX(-Math.PI / 2); paper.translate(0, 0.005, 0);
    scene.add(instanced({ geometry: paper, material: new THREE.MeshStandardMaterial({ color: 0xd8d2c0, roughness: 0.9, side: THREE.DoubleSide }) }, T.slice(T.length / 2))); }
  // stack of crates behind the rival: the KO sends him through them (procedural destruction)
  const crateM = new THREE.MeshStandardMaterial({ color: 0x8a5a32, roughness: 0.8, ...{} });
  const crates = [];
  for (const [x, y, z] of [[2.9, 0.35, -1.9], [3.6, 0.35, -2.0], [3.25, 1.05, -1.95]]) { const c = new THREE.Mesh(new RoundedBoxGeometry(0.7, 0.7, 0.7, 2, 0.03), crateM); c.position.set(x, y, z); c.rotation.y = Math.random() * 0.3; c.castShadow = true; scene.add(c); crates.push(c); }
  let steamT = 0, t_ = 0;

  // fighters
  const kai = makeActor('kai'); kai.root.position.set(-1.1, 0, 0); kai.root.rotation.y = Math.PI / 2; scene.add(kai.root); loop(kai, 'guard');
  const foe = makeActor(M.rival); foe.root.position.set(1.1, 0, 0); foe.root.rotation.y = -Math.PI / 2; scene.add(foe.root); loop(foe, 'guard');
  const ring = new THREE.Mesh(new THREE.RingGeometry(0.45, 0.52, 40), new THREE.MeshBasicMaterial({ color: 0xff2040, transparent: true, opacity: 0, toneMapped: false }));
  ring.rotation.x = -Math.PI / 2; ring.position.y = 0.02; scene.add(ring);

  let hp = 1, foeHP = R.hp, rage = 0, t = 0, alive = true, done = false, shake = 0, hitsTaken = 0;
  let kx = -1.1, fx_ = 1.1, kState = 'idle', kTimer = 0, kMove = null, kHitDone = false, combo = 0, comboT = 0, blockT = 0, dodgeT = 0;
  let fState = 'rest', fTimer = 1.5, fMove = null, fHitDone = false, fLeft = 0, stun = 0, counter = 0;
  const nameRival = { bull: tx('Бык', 'Buqa', 'Bull'), wasp: tx('Оса', 'Ari', 'Wasp'), razor: tx('Бритва', 'Ustara', 'Razor') }[M.rival];
  api.hp(1);
  api.hint(tx('Тап — удар · ↑ ногой · ↓ блок · ← уклон · → рывок', 'Tap — zarba · ↑ tepish · ↓ blok · ← chetlanish · → otilish', 'Tap: punch · ↑ kick · ↓ block · ← dodge · → dash'), 5000);

  function kaiStart(name) {
    const [clip, from, to] = MOVES[name];
    kMove = MOVES[name]; kHitDone = false; kState = 'attack';
    const len = once(kai, clip, { from, to, speed: name === 'kick' ? 1.6 : 1.5 });
    kai._onceEnd = 'guard'; kTimer = len;
  }
  function attack(kind) {
    if (!alive || done || kState === 'attack' || stun > 0) return;
    if (kind === 'punch') { kaiStart(combo % 2 ? 'cross' : 'jab'); combo++; comboT = 0.9; }
    else kaiStart('kick');
  }
  function dmgFoe(base, label) {
    let d = base * (counter > 0 ? 2 : 1) * (fState === 'stun' ? 1.4 : 1);
    if (fState === 'guard') { d *= 0.25; fx.emit(foe.root.position.clone().setY(1.4), 10, 0x9ff6ff, 3); }
    foeHP -= d; flash(foe, 0xffffff, 0.08); shake = Math.max(shake, d > 10 ? 0.25 : 0.12); api.haptic(d > 10 ? 'heavy' : 'medium');
    fx.emit(foe.root.position.clone().setY(1.45).add(new THREE.Vector3(-0.2, 0, 0)), Math.min(60, 8 + d * 2), counter > 0 ? 0xffd166 : 0xff8a3a, 5, 1);
    fx_ += d > 10 ? 0.45 : 0.15;
    rage = Math.min(1, rage + d / 60);
    if (counter > 0 && label) api.hint(tx('Контрудар!', 'Qarshi zarba!', 'Counter!'), 700);
    if (fState === 'windup' && d >= 8) { fState = 'rest'; fTimer = 0.8; ring.material.opacity = 0; }   // interrupted
    if (foeHP <= 0) ko();
  }
  function ko() {
    if (done) return; done = true; foeHP = 0;
    fx.emit(foe.root.position.clone().setY(1.3), 120, 0xffd166, 8, 2); shake = 0.5;
    foe.ko = 0.0001; loop(foe, 'idle');
    setTimeout(() => { for (const c of crates) debris.shatter(c, { pieces: 9, force: 5, dir: new THREE.Vector3(1, 0.4, -0.3) }); vol.puff(new THREE.Vector3(3.2, 0.8, -1.9), 2.4, { dur: 2, tint: 0x9a8a7a, rise: 0.5 }); shake = 0.4; }, 350);
    setTimeout(() => { once(kai, 'chest_pound', { speed: 1 }); kai._onceEnd = 'fist_pump'; }, 600);
    const stars = hp > 0.75 ? 3 : hp > 0.4 ? 2 : 1;
    setTimeout(() => api.win(stars, Math.round(hp * 1000 + R.hp * 5)), 1500);
  }
  function useRage() {
    if (rage < 1 || !alive || done || kState === 'attack') return;
    rage = 0; api.haptic('heavy'); shake = 0.4;
    // finisher: cross + kick in a row, unblockable
    kaiStart('cross'); setTimeout(() => { if (!done) { kaiStart('kick'); kai.finisher = true; } }, 380);
    fState = 'stun'; stun = 0; fTimer = 1.4; counter = 1.4;
    fx.emit(kai.root.position.clone().setY(1.2), 120, 0xff2d8a, 9, 1);
  }

  return {
    scene, cam, bloom: { strength: 0.6, radius: 0.5, threshold: 0.92 },
    onTap() { attack('punch'); },
    onSwipe(d) {
      if (!alive || done) return;
      if (d === 'up') attack('kick');
      if (d === 'down' && kState !== 'attack') { blockT = 0.9; kState = 'block'; once(kai, 'block', { from: 0.1, to: 0.45, speed: 1.2, hold: true }); api.haptic('light'); }
      if (d === 'left' && kState !== 'attack') { dodgeT = 0.45; kState = 'dodge'; kx -= 0.7; once(kai, 'dodge', { from: 0.2, to: 0.42, speed: 1.4 }); kai._onceEnd = 'guard'; api.haptic('light'); }
      if (d === 'right' && kState !== 'attack') { kx += 0.6; api.haptic('light'); }
    },
    update(dt) {
      t += dt;
      // ---- Kai
      comboT -= dt; if (comboT <= 0) combo = 0;
      blockT = Math.max(0, blockT - dt); dodgeT = Math.max(0, dodgeT - dt); stun = Math.max(0, stun - dt); counter = Math.max(0, counter - dt);
      if (kState === 'block' && blockT <= 0) { kState = 'idle'; loop(kai, 'guard'); kai.busy = 0; }
      if (kState === 'dodge' && dodgeT <= 0) kState = 'idle';
      if (kState === 'attack') {
        kTimer -= dt;
        const hitAt = kMove[3];
        const elapsed = (kai.actions[kMove[0]].time / kai.actions[kMove[0]].getClip().duration);
        if (!kHitDone && elapsed >= hitAt) {
          kHitDone = true;
          const reach = kMove === MOVES.kick ? 1.55 : 1.25;
          if (Math.abs(fx_ - kx) < reach && foeHP > 0) {
            if (fState === 'dodging') fx.emit(foe.root.position.clone().setY(1.4), 8, 0x9ff6ff, 2);
            else dmgFoe(kMove === MOVES.kick ? 13 : 7, true);
            if (kai.finisher && kMove === MOVES.kick) { dmgFoe(28, false); kai.finisher = false; }
          }
        }
        if (kTimer <= 0) { kState = 'idle'; loop(kai, 'guard'); }
      }
      // ---- rival AI: rest → approach → wind-up (telegraph) → strike → rest; sometimes guards or dodges
      fTimer -= dt;
      const gap = fx_ - kx;
      if (!done && alive) {
        if (fState === 'rest' || fState === 'guard' || fState === 'dodging') {
          if (gap > 1.25) { fx_ -= R.speed * 0.9 * dt; loop(foe, 'walk', 0.2, 0.9); }
          else if (gap < 0.95) { fx_ += 0.6 * dt; loop(foe, 'guard'); }
          else loop(foe, fState === 'guard' ? 'block' : 'guard');
          if (kState === 'attack' && fState === 'rest' && Math.random() < dt * 4) {
            if (Math.random() < R.dodge) { fState = 'dodging'; fTimer = 0.5; once(foe, 'dodge', { from: 0.2, to: 0.42, speed: 1.4 }); fx_ += 0.4; }
            else if (Math.random() < R.block) { fState = 'guard'; fTimer = 0.7; }
          }
          if (fTimer <= 0 && fState !== 'rest') { fState = 'rest'; fTimer = 0.3; }
          else if (fTimer <= 0 && gap < 1.4) { fState = 'windup'; fTimer = R.wind; fLeft = R.combo; flash(foe, 0xff2040, R.wind); ring.material.opacity = 0.9; }
          else if (fTimer <= 0) fTimer = 0.3;
        } else if (fState === 'windup') {
          ring.position.set(kx, 0.02, 0); ring.scale.setScalar(1 + fTimer * 1.5);
          if (fTimer <= 0) {
            ring.material.opacity = 0;
            fMove = Math.random() < 0.35 ? MOVES.kick : Math.random() < 0.5 ? MOVES.jab : MOVES.cross; fHitDone = false; fState = 'strike';
            fTimer = once(foe, fMove[0], { from: fMove[1], to: fMove[2], speed: fMove === MOVES.kick ? 1.5 : 1.4 }); foe._onceEnd = 'guard';
          }
        } else if (fState === 'strike') {
          const a = foe.actions[fMove[0]], el = a.time / a.getClip().duration;
          if (!fHitDone && el >= fMove[3]) {
            fHitDone = true;
            const reach = fMove === MOVES.kick ? 1.6 : 1.3;
            if (Math.abs(gap) < reach) {
              if (kState === 'dodge') { counter = 1.1; fState = 'stun'; fTimer = 1.0; api.hint(tx('Уклон! Бей!', 'Chetlandi! Ur!', 'Dodged! Hit back!'), 900); api.haptic('medium'); }
              else if (kState === 'block') { hp -= R.dmg * 0.2; api.hp(hp); counter = 0.8; fx.emit(kai.root.position.clone().setY(1.4), 12, 0x00e5ff, 3); api.haptic('light'); kx -= 0.15; }
              else {
                const d = R.dmg * (fMove === MOVES.kick ? 1.4 : 1); hp -= d; hitsTaken++; api.hp(hp); flash(kai, 0xff2040, 0.12); shake = 0.3; api.haptic('heavy'); kx -= 0.35;
                fx.emit(kai.root.position.clone().setY(1.45), 30, 0xff3d55, 4); stun = 0.25;
                if (hp <= 0) { alive = false; kai.ko = 0.0001; setTimeout(() => api.over(Math.round((R.hp - foeHP) * 5)), 1300); }
              }
            }
          }
          if (fTimer <= 0 && fState === 'strike') {
            if (--fLeft > 0) { fState = 'windup'; fTimer = R.wind * 0.45; flash(foe, 0xff2040, R.wind * 0.45); ring.material.opacity = 0.9; }
            else { fState = 'rest'; fTimer = R.rest[0] + Math.random() * (R.rest[1] - R.rest[0]); loop(foe, 'guard'); }
          }
        } else if (fState === 'stun') { loop(foe, 'idle', 0.1, 0.5); if (fTimer <= 0) { fState = 'rest'; fTimer = 0.6; } }
      }
      // keep them apart and inside the alley
      kx = Math.max(-3.6, Math.min(kx, fx_ - 0.75)); fx_ = Math.max(kx + 0.75, Math.min(3.6, fx_));
      kai.root.position.x += (kx - kai.root.position.x) * Math.min(1, dt * 10);
      foe.root.position.x += (fx_ - foe.root.position.x) * Math.min(1, dt * 10);
      // knock-outs: fall backwards
      for (const a of [kai, foe]) if (a.ko) { a.ko = Math.min(1, a.ko + dt * 2.2); a.model.rotation.x = -a.ko * 1.45; a.model.position.y = a.ko * 0.12; }
      updateActor(kai, dt); updateActor(foe, dt);
      // crowd sways, steam rises
      for (const c of scene.userData.crowd) { c.userData.ph += dt * (done ? 9 : 3); c.position.y = Math.abs(Math.sin(c.userData.ph)) * (done ? 0.25 : 0.06); }
      if (Math.random() < dt * 8) steam.emit(new THREE.Vector3(-3 + Math.random() * 0.4, 0.1, -2.6), 2, 0x8a7a9a, 0.8, 4);
      steamT -= dt; if (steamT <= 0) { steamT = 0.45; vol.puff(new THREE.Vector3(-3 + Math.random() * 0.3, 0.6, -2.6), 1.4, { dur: 2.6, tint: 0x8a7a9a, rise: 0.9, drift: new THREE.Vector3(0.2, 0, 0.1) }); }
      steam.update(dt); fx.update(dt); vol.update(dt, t_); debris.update(dt); t_ += dt; rain.userData.tick(t_); embers.userData.tick(t_); for (const b of shafts) b.userData.tick(t_);
      fire.intensity = 10 + Math.random() * 6;
      // HUD
      api.objective(`${nameRival}: ${Math.max(0, Math.ceil(foeHP / R.hp * 100))}%`, 1 - Math.max(0, foeHP) / R.hp);
      api.ability(rage, tx('ЯРОСТЬ', "G'AZAB", 'RAGE'), useRage);
      // camera: side-on, framing both fighters
      shake = Math.max(0, shake - dt);
      const mid = (kai.root.position.x + foe.root.position.x) / 2, narrow = innerWidth / innerHeight < 0.8;
      const s = () => (Math.random() - 0.5) * shake;
      cam.fov = narrow ? 50 : 40; cam.updateProjectionMatrix();
      cam.position.set(mid + s(), 1.75 + s(), narrow ? 6.2 : 5.2); cam.lookAt(mid, 1.05, 0);
    },
    dispose() { scene.traverse(o => { o.geometry?.dispose?.(); }); },
  };
}
