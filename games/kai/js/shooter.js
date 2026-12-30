// Chapter 2 "Rooftop Siege": Kai holds a hotel rooftop while Mira cracks the grid key.
// Missions: defend (antenna survives N waves), jammers (shields drop on a cycle), boss (the Harpy war drone).
// Tap: fire at the nearest drone · swipe left/right: side-step · swipe up / button: EMP when charged.
import * as THREE from 'three';
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js';
import { envTex, makeSky, canvasTex, noise, windowsTex, shadowSun, Bursts } from './engine.js';
import { makeHero3D, updateHero3D } from './hero3d.js';
import { clone } from './props.js';
import { skyEnv, pbrify, building, terrain, lightShaft, SmokeVolumes, weather, Debris, instanced, crispShadows, Q } from './fx.js';

function makeBlaster(hero) {
  const g = new THREE.Group();
  const body = new THREE.MeshPhysicalMaterial({ color: 0x20232c, metalness: 0.7, roughness: 0.3, clearcoat: 0.6 });
  const glow = new THREE.MeshStandardMaterial({ color: 0x002830, emissive: 0x00e5ff, emissiveIntensity: 3 });
  const add = (geo, m, x, y, z) => { const o = new THREE.Mesh(geo, m); o.position.set(x, y, z); o.castShadow = true; g.add(o); return o; };
  add(new RoundedBoxGeometry(0.09, 0.12, 0.42, 3, 0.03), body, 0, 0, 0.12);
  add(new RoundedBoxGeometry(0.07, 0.14, 0.08, 3, 0.02), body, 0, -0.1, 0.0);
  add(new THREE.CylinderGeometry(0.03, 0.03, 0.18, 12), body, 0, 0.01, 0.4).rotation.x = Math.PI / 2;
  add(new RoundedBoxGeometry(0.1, 0.025, 0.3, 2, 0.01), glow, 0, 0.065, 0.12);
  hero.root.updateWorldMatrix(true, true);
  const ws = hero.bones.RightHand.getWorldScale(new THREE.Vector3());
  g.scale.set(1 / ws.x, 1 / ws.y, 1 / ws.z);
  hero.bones.RightHand.add(g);
  return g;
}

function makeAntenna() {
  const g = new THREE.Group();
  const metal = new THREE.MeshStandardMaterial({ color: 0x9aa1ad, metalness: 0.9, roughness: 0.3 });
  const dark = new THREE.MeshStandardMaterial({ color: 0x1a1c22, metalness: 0.5, roughness: 0.5 });
  for (let k = 0; k < 3; k++) { const a = k * 2.094; const l = new THREE.Mesh(new THREE.CylinderGeometry(0.04, 0.05, 2.2, 8), metal); l.position.set(Math.cos(a) * 0.35, 1.0, Math.sin(a) * 0.35); l.rotation.set(Math.sin(a) * 0.3, 0, -Math.cos(a) * 0.3); g.add(l); }
  const dish = new THREE.Mesh(new THREE.SphereGeometry(1.1, 32, 16, 0, Math.PI * 2, 0, 0.9), new THREE.MeshStandardMaterial({ color: 0xe8e8ee, metalness: 0.4, roughness: 0.35, side: THREE.DoubleSide }));
  dish.position.y = 2.3; dish.rotation.x = -2.2; dish.castShadow = true; g.add(dish);
  const feed = new THREE.Mesh(new THREE.CylinderGeometry(0.03, 0.03, 1.0, 8), metal); feed.position.set(0, 2.55, -0.45); feed.rotation.x = -0.6; g.add(feed);
  const led = new THREE.Mesh(new THREE.SphereGeometry(0.09, 10, 8), new THREE.MeshBasicMaterial({ color: 0x00e5ff, toneMapped: false })); led.position.set(0, 2.95, -0.8); g.add(led);
  const box = new THREE.Mesh(new RoundedBoxGeometry(0.9, 0.5, 0.6, 3, 0.05), dark); box.position.set(0.9, 0.25, 0.3); g.add(box);
  const scr = new THREE.Mesh(new THREE.PlaneGeometry(0.7, 0.32), new THREE.MeshBasicMaterial({ color: 0x00ff9a, toneMapped: false })); scr.position.set(0.9, 0.3, 0.61); g.add(scr);
  g.userData.led = led; g.userData.scr = scr;
  return g;
}

export function create(api, M) {
  const L = api.LANG, tx = (ru, uz, en) => ({ ru, uz, en })[L];
  const type = M.type;
  const scene = new THREE.Scene();
  scene.fog = new THREE.FogExp2(0x160c2a, 0.012);
  const sky = makeSky(0x05040f, 0x2a1240, 0x070510, new THREE.Vector3(-0.5, 0.3, -1), 0xff5aa8, 0.01); scene.add(sky);
  scene.environment = skyEnv(sky); scene.environmentIntensity = 0.6;
  const cam = new THREE.PerspectiveCamera(55, innerWidth / innerHeight, 0.1, 2000);
  scene.add(new THREE.HemisphereLight(0x7a6dff, 0x1a0a14, 0.5));
  const moon = crispShadows(shadowSun(0xc8b8ff, 1.6, new THREE.Vector3(-10, 18, 8), 16), 16, 2048); scene.add(moon, moon.target);
  const pink = new THREE.PointLight(0xff2d8a, 40, 22); pink.position.set(-8, 4, -6); scene.add(pink);
  const cyan = new THREE.PointLight(0x00e5ff, 35, 22); cyan.position.set(8, 3, -4); scene.add(cyan);

  // hotel rooftop: concrete, helipad, low walls, vents, giant neon "HOTEL" sign, palms in planters
  const roofTex = canvasTex(512, 512, (g, w, h) => {
    noise(g, w, h, '#34323c', 0.22, 30000, 2);
    g.strokeStyle = 'rgba(0,0,0,.35)'; g.lineWidth = 3;
    for (let i = 0; i <= w; i += 128) { g.beginPath(); g.moveTo(i, 0); g.lineTo(i, h); g.stroke(); g.beginPath(); g.moveTo(0, i); g.lineTo(w, i); g.stroke(); }
  }, [8, 8]);
  const roof = new THREE.Mesh(new THREE.PlaneGeometry(44, 44), pbrify(new THREE.MeshStandardMaterial({ map: roofTex, roughness: 0.8 }), 'concrete', [8, 8]));
  roof.rotation.x = -Math.PI / 2; roof.receiveShadow = true; scene.add(roof);
  const heli = new THREE.Mesh(new THREE.RingGeometry(3.4, 3.6, 64), new THREE.MeshBasicMaterial({ color: 0xffd166, toneMapped: false }));
  heli.rotation.x = -Math.PI / 2; heli.position.set(0, 0.01, 0.5); scene.add(heli);
  const pad = new THREE.Mesh(new THREE.RingGeometry(1.6, 1.75, 64), new THREE.MeshBasicMaterial({ color: 0x00e5ff, toneMapped: false }));
  pad.rotation.x = -Math.PI / 2; pad.position.y = 0.012; scene.add(pad);
  const wallMat = new THREE.MeshStandardMaterial({ color: 0x3c3a46, roughness: 0.8 });
  for (const [x, z, w, d] of [[0, -22, 44, 0.6], [-22, 0, 0.6, 44], [22, 0, 0.6, 44]]) {
    const wl = new THREE.Mesh(new THREE.BoxGeometry(w, 1.1, d), wallMat); wl.position.set(x, 0.55, z); wl.castShadow = wl.receiveShadow = true; scene.add(wl);
    const strip = new THREE.Mesh(new THREE.BoxGeometry(w, 0.06, d + 0.02), new THREE.MeshBasicMaterial({ color: 0xff2d8a, toneMapped: false })); strip.position.set(x, 1.12, z); scene.add(strip);
  }
  const ventMat = new THREE.MeshStandardMaterial({ color: 0x8d939e, metalness: 0.85, roughness: 0.35 });
  for (const [x, z] of [[-9, -7], [8, -10], [-12, -15], [11, -4], [-4, -18]]) {
    const v = new THREE.Mesh(new RoundedBoxGeometry(2, 1.6, 2, 3, 0.1), ventMat); v.position.set(x, 0.8, z); v.castShadow = v.receiveShadow = true; scene.add(v);
  }
  for (const [x, z] of [[-6, 4], [6, 4], [-15, -3], [15, -12]]) {
    const pl = new THREE.Mesh(new RoundedBoxGeometry(1.4, 0.8, 1.4, 3, 0.08), wallMat); pl.position.set(x, 0.4, z); scene.add(pl);
    const p = clone('palm'); p.scale.setScalar(0.55); p.position.set(x, 0.8, z); scene.add(p);
  }
  const signTex = canvasTex(1024, 256, (g, w, h) => {
    g.clearRect(0, 0, w, h); g.font = '900 190px Arial Black, Arial'; g.textAlign = 'center'; g.textBaseline = 'middle';
    g.shadowColor = '#ff2d8a'; g.shadowBlur = 40; g.fillStyle = '#ff7ac0'; g.fillText('HOTEL', w / 2, h / 2 + 10);
  });
  const sign = new THREE.Mesh(new THREE.PlaneGeometry(18, 4.5), new THREE.MeshBasicMaterial({ map: signTex, transparent: true, toneMapped: false }));
  sign.position.set(-4, 5.5, -22.4); scene.add(sign);
  const wins = [windowsTex(0.45, false), windowsTex(0.3), windowsTex(0.55, false)];
  // near ring: procedurally assembled towers; far ring: thousands of instanced blocks (one draw call)
  for (let i = 0; i < Math.round(26 * Math.max(Q, 0.6)); i++) {
    const a = Math.random() * Math.PI * 2, r = 50 + Math.random() * 60, h = 20 + Math.random() * 70, w = 8 + Math.random() * 10;
    const tex = wins[i % 3].clone(); tex.needsUpdate = true;
    const b = building({ w, d: w, h, win: tex, neon: [0xff2d8a, 0x00e5ff, 0x8a5bff][i % 3] });
    b.position.set(Math.cos(a) * r, -30, Math.sin(a) * r - 20); scene.add(b);
  }
  { const T = []; for (let i = 0; i < Math.round(2400 * Q); i++) { const a = Math.random() * Math.PI * 2, r = 120 + Math.random() * 330, h = 10 + Math.random() * 60;
      T.push({ p: new THREE.Vector3(Math.cos(a) * r, -30, Math.sin(a) * r - 20), r: Math.random() * 3, s: 1, h }); }
    const geo = new THREE.BoxGeometry(1, 1, 1); geo.translate(0, 0.5, 0);
    const tex = windowsTex(0.5, false); tex.repeat.set(1, 3);
    const city = instanced({ geometry: geo, material: new THREE.MeshStandardMaterial({ color: 0x1a1628, map: tex, emissiveMap: tex, emissive: 0xffffff, emissiveIntensity: 0.6, roughness: 0.6 }) }, T, { tint: 0xffffff });
    const im = city.children[0], M4 = new THREE.Matrix4();
    T.forEach((tr, i) => { M4.compose(tr.p, new THREE.Quaternion().setFromEuler(new THREE.Euler(0, tr.r, 0)), new THREE.Vector3(6 + (i % 7), tr.h, 6 + (i % 5))); im.setMatrixAt(i, M4); });
    im.instanceMatrix.needsUpdate = true; im.computeBoundingSphere(); scene.add(city); }
  // displaced hills behind the bay with a slope mask
  const ter = terrain({ size: 1400, seg: 120, height: 150, seed: 5.2, rock: 0x24203a, grass: 0x1a1430, snow: 0xd8d0ff, snowLine: 0.6, glow: 0x00e5ff, y: -32,
    clear: (x, z) => Math.min(1, Math.max(0, (Math.hypot(x, z + 20) - 420) / 160)) });
  scene.add(ter);
  // searchlights sweeping the sky from the street: volumetric beams
  const searches = [];
  for (const [x, z, c] of [[-60, -90, 0xbfe8ff], [70, -110, 0xffc8f0], [-110, -30, 0xbfe8ff]]) {
    const b = lightShaft(c, { length: 160, radius: 9, strength: 0.12 }); b.position.set(x, -30, z); scene.add(b); searches.push(b);
  }
  const roofLamp = lightShaft(0xffe8c8, { length: 6, radius: 3, strength: 0.25 }); roofLamp.position.set(-4, 6.2, -20.5); scene.add(roofLamp);
  const hero = makeHero3D(); hero.root.rotation.y = Math.PI; scene.add(hero.root);
  const gun = makeBlaster(hero);
  const fx = new Bursts(scene, 1100);
  const smoke = new SmokeVolumes(scene, 10), debris = new Debris(scene, 180);
  const rain = weather('rain', { count: 6000, box: [50, 30, 50], center: new THREE.Vector3(0, 12, -8), wind: [-2.5, 0.5] }); scene.add(rain);
  const flash = new THREE.PointLight(0x00e5ff, 0, 8); scene.add(flash);
  const boom = new THREE.PointLight(0xff8a3a, 0, 24); scene.add(boom);

  // mission actors
  let antenna = null, antHP = 1;
  if (type === 'defend') { antenna = makeAntenna(); antenna.position.set(-2.8, 0, -5.5); antenna.rotation.y = 0.4; scene.add(antenna); }
  const jammers = [];
  if (type === 'jammers') {
    for (const [x, z, y] of [[-8, -16, 2], [0, -20, 4], [8, -15, 1.5]]) {
      const base = new THREE.Mesh(new RoundedBoxGeometry(4, y, 4, 3, 0.1), wallMat); base.position.set(x, y / 2, z); base.castShadow = base.receiveShadow = true; scene.add(base);
      const j = clone('jammer'); j.position.set(x, y, z); j.scale.setScalar(1.3); scene.add(j);
      const shield = new THREE.Mesh(new THREE.SphereGeometry(3, 32, 16), new THREE.MeshBasicMaterial({ color: 0x00e5ff, transparent: true, opacity: 0.16, depthWrite: false, toneMapped: false }));
      shield.position.set(x, y + 2, z); scene.add(shield);
      const mats = [];
      j.traverse(m => { if (m.isMesh && /cyan_glow|drone_eye/.test(m.material.name)) { m.material = m.material.clone(); mats.push(m.material); } });
      jammers.push({ o: j, mats, shield, hp: 8, max: 8, x, z, y, phase: Math.random() * 6, open: false, alive: true, center: new THREE.Vector3(x, y + 2.2, z) });
    }
  }
  let boss = null;
  if (type === 'boss') {
    boss = { o: clone('boss'), hp: 90, max: 90, t: 0, volley: 3, stun: 0, laser: 0, laserX: 0, minions: 8, phase: 1 };
    boss.o.scale.setScalar(1.4); boss.o.position.set(0, 7, -18); scene.add(boss.o);
    boss.light = new THREE.PointLight(0xff6a1a, 30, 12); boss.o.add(boss.light);
    boss.beam = new THREE.Mesh(new THREE.CylinderGeometry(0.08, 0.08, 1, 8), new THREE.MeshBasicMaterial({ color: 0xff2040, transparent: true, opacity: 0.0, toneMapped: false }));
    scene.add(boss.beam);
  }

  const drones = [], bolts = [];
  const boltGeo = new THREE.CapsuleGeometry(0.06, 0.9, 4, 8), boltMat = new THREE.MeshBasicMaterial({ color: 0x9ff6ff, toneMapped: false });
  const enemyBoltMat = new THREE.MeshBasicMaterial({ color: 0xff3d6e, toneMapped: false });
  const POS = [-2.4, 0, 2.4];
  let hp = 1, score = 0, wave = 0, toSpawn = 0, spawnT = 0, alive = true, done = false, aimYaw = Math.PI, waveT = 1.2, shake = 0, t = 0;
  let heat = 0, overheat = 0, emp = 0.35, pos = 1, px = 0, hits = 0;
  api.hp(1);
  api.hint(tx('Нажимай на врагов · свайп ← → шаг в сторону · ↑ ЭМИ', "Dushmanga bos · ← → svayp chetga qadam · ↑ EMI", 'Tap enemies · swipe ← → to side-step · ↑ EMP'), 5000);

  const ray = new THREE.Raycaster(), ndc = new THREE.Vector2(), tmp = new THREE.Vector3();
  const muzzle = () => gun.localToWorld(new THREE.Vector3(0, 0.01, 0.5));
  const heroPos = () => new THREE.Vector3(px, 1.4, 0);

  function spawnDrone(focus) {
    const d = clone('drone'); d.scale.setScalar(1.25);
    const a = (Math.random() - 0.5) * 1.8, r = 22 + Math.random() * 5;
    d.position.set(Math.sin(a) * r, 2.5 + Math.random() * 4.5, -Math.cos(a) * r);
    scene.add(d);
    drones.push({ o: d, hp: wave > 3 && Math.random() < 0.3 ? 2 : 1, v: 2.6 + wave * 0.3 + Math.random(), wob: Math.random() * 6, shootT: 2 + Math.random() * 3,
      focus: focus || (antenna && Math.random() < 0.55 ? 'ant' : 'kai'), stun: 0 });
  }
  function nextWave() { wave++; toSpawn = 3 + wave * 2; }
  function fireAt(target) {
    if (!alive || done || overheat > 0) return;
    const from = muzzle(), dir = target.clone().sub(from).normalize();
    aimYaw = Math.atan2(dir.x, dir.z);
    const b = new THREE.Mesh(boltGeo, boltMat); b.position.copy(from); b.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), dir);
    scene.add(b); bolts.push({ o: b, dir, life: 1.4, enemy: false });
    hero.recoil = 1; flash.position.copy(from); flash.intensity = 25; api.haptic('light');
    heat += 0.11; if (heat >= 1) { overheat = 1.4; api.hint(tx('Перегрев!', 'Qizib ketdi!', 'Overheated!'), 1200); api.haptic('err'); }
  }
  function enemyShot(from, aimAt, sp) {
    const dir = aimAt.clone().sub(from).normalize();
    const b = new THREE.Mesh(boltGeo, enemyBoltMat); b.position.copy(from); b.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), dir);
    scene.add(b); bolts.push({ o: b, dir, life: 4, enemy: true, sp });
  }
  function explode(p, big = 1) {
    fx.emit(p, 90 * big, 0xff8a3a, 9 * big, 1); fx.emit(p, 40 * big, 0xfff0c0, 4, 1);
    boom.position.copy(p); boom.intensity = 160 * big; shake = Math.max(shake, 0.15 * big); api.haptic('medium');
    smoke.puff(p, 2.2 * big + 1, { hot: 1, dur: 2 + big, rise: 1.4 });   // raymarched fireball → smoke
  }
  function killDrone(j) { const d = drones[j]; explode(d.o.position.clone()); debris.shatter(d.o, { pieces: 10, force: 6, dir: new THREE.Vector3(0, 0.5, 0), floor: 0, hide: false }); scene.remove(d.o); drones.splice(j, 1); score += 100 + wave * 10; api.score(score); api.coin(1); emp = Math.min(1, emp + 0.12); }
  function useEMP() {
    if (emp < 1 || !alive || done) return;
    emp = 0; api.haptic('heavy'); shake = 0.4;
    fx.emit(heroPos(), 260, 0x00e5ff, 22, 0.5);
    for (let i = bolts.length - 1; i >= 0; i--) if (bolts[i].enemy) { scene.remove(bolts[i].o); bolts.splice(i, 1); }
    for (let j = drones.length - 1; j >= 0; j--) { drones[j].hp -= 2; drones[j].stun = 2.5; if (drones[j].hp <= 0) killDrone(j); }
    if (boss) { boss.stun = 2.5; boss.hp -= 6; boss.laser = 0; }
    for (const jm of jammers) if (jm.alive) jm.forceOpen = 4;
  }
  function hurtKai(a) {
    hp -= a; hits++; api.hp(hp); shake = 0.3; api.haptic('heavy');
    if (hp <= 0 && alive) { alive = false; explode(heroPos(), 1.2); setTimeout(() => api.over(score), 1100); }
  }
  function finish(stars) { if (done) return; done = true; for (const d of drones) explode(d.o.position.clone(), 0.6); api.win(stars, score + stars * 150); }

  if (type !== 'boss') nextWave(); else { wave = 3; }
  return {
    scene, cam, bloom: { strength: 0.8, radius: 0.5, threshold: 0.85 },
    onSwipe(d) { if (d === 'left' && pos > 0) { pos--; api.haptic('light'); } if (d === 'right' && pos < 2) { pos++; api.haptic('light'); } if (d === 'up') useEMP(); },
    onTap(sx, sy) {
      if (!alive || done) return;
      ndc.set((sx / innerWidth) * 2 - 1, -(sy / innerHeight) * 2 + 1);
      ray.setFromCamera(ndc, cam);
      let best = null, bd = 2.6;
      const cands = drones.map(d => d.o.position).concat(jammers.filter(j => j.alive).map(j => j.center)).concat(boss ? [boss.o.position] : []);
      for (const p of cands) { const dd = ray.ray.distanceToPoint(p); if (dd < bd * (p === boss?.o.position ? 2 : 1)) { bd = dd; best = p; } }
      fireAt(best ? best.clone() : ray.ray.at(30, tmp).clone());
    },
    update(dt) {
      t += dt;
      // Kai: side-step between three spots, turn toward the aim
      px += (POS[pos] - px) * Math.min(1, dt * 9); hero.root.position.x = px;
      let dy = aimYaw - hero.root.rotation.y; dy = Math.atan2(Math.sin(dy), Math.cos(dy)); hero.root.rotation.y += dy * Math.min(1, dt * 10);
      updateHero3D(hero, dt, alive ? 'aim' : 'idle');
      hero.root.updateWorldMatrix(true, true);
      const hq = hero.bones.RightHand.getWorldQuaternion(new THREE.Quaternion());
      gun.quaternion.copy(hq.invert().multiply(new THREE.Quaternion().setFromEuler(new THREE.Euler(0, hero.root.rotation.y, 0))));
      // heat, EMP
      overheat = Math.max(0, overheat - dt); heat = Math.max(0, heat - dt * (overheat > 0 ? 0.75 : 0.5));
      api.bar2(heat, overheat > 0 ? 'HOT' : '');
      api.ability(emp, tx('ЭМИ', 'EMI', 'EMP'), useEMP);

      // spawning
      waveT -= dt;
      if (type === 'defend' && alive && !done) {
        if (toSpawn > 0 && waveT <= 0) { spawnT -= dt; if (spawnT <= 0) { spawnDrone(); toSpawn--; spawnT = Math.max(0.4, 1.1 - wave * 0.1); } }
        if (toSpawn === 0 && drones.length === 0) {
          if (wave >= M.waves) finish(antHP > 0.85 ? 3 : antHP > 0.5 ? 2 : 1);
          else { nextWave(); waveT = 2; api.hint(`${tx('Волна', "To'lqin", 'Wave')} ${wave}/${M.waves}`, 1400); }
        }
        api.objective(`${tx('Волна', "To'lqin", 'Wave')} ${wave}/${M.waves} · ${tx('антенна', 'antenna', 'antenna')} ${Math.round(antHP * 100)}%`, (wave - 1 + (1 - (toSpawn + drones.length) / (3 + wave * 2))) / M.waves);
        antenna.userData.led.visible = Math.sin(t * 6) > 0;
        antenna.userData.scr.material.color.setHSL(0.4 - (1 - antHP) * 0.4, 1, 0.5);
      }
      if (type === 'jammers' && alive && !done) {
        spawnT -= dt; if (spawnT <= 0 && drones.length < 5) { spawnDrone('kai'); spawnT = 3.2; }
        let left = 0;
        for (const j of jammers) {
          if (!j.alive) continue; left++;
          j.phase += dt; j.forceOpen = Math.max(0, (j.forceOpen || 0) - dt);
          j.open = j.forceOpen > 0 || (j.phase % 6) > 3.6;
          j.shield.visible = !j.open;
          for (const m of j.mats) { m.color.set(j.open ? 0xff2040 : 0x00e5ff); m.emissive.set(j.open ? 0xff2040 : 0x00e5ff); }
          j.o.rotation.y += dt * (j.open ? 0.3 : 1.5);
          j.shootT = (j.shootT ?? 2) - dt;
          if (j.shootT <= 0) { j.shootT = 2.6; enemyShot(j.center.clone(), heroPos().add(new THREE.Vector3((Math.random() - 0.5), 0, 0)), 16); }
        }
        api.objective(`${tx('Глушилки', 'Glushitellar', 'Jammers')}: ${M.jammers - left}/${M.jammers}`, (M.jammers - left) / M.jammers);
        if (left === 0) finish(hp > 0.5 ? (t < 70 ? 3 : 2) : 1);
      }
      if (type === 'boss' && alive && !done) {
        const b = boss; b.t += dt; b.stun = Math.max(0, b.stun - dt);
        if (b.hp < b.max * 0.5 && b.phase === 1) { b.phase = 2; api.hint(tx('«Гарпия» в ярости!', "«Garpiya» g'azabda!", 'The Harpy is enraged!'), 1800); }
        if (b.stun <= 0) {
          b.o.position.x = Math.sin(b.t * (b.phase === 2 ? 0.7 : 0.45)) * 5.5;
          b.o.position.y = 7 + Math.sin(b.t * 1.3) * 1.2;
          b.volleyT = (b.volleyT ?? 2.5) - dt;
          if (b.volleyT <= 0) {
            b.volleyT = b.phase === 2 ? 1.7 : 2.6;
            const from = b.o.position.clone().add(new THREE.Vector3(0, -0.6, 1.5));
            for (let k = -1; k <= 1; k++) enemyShot(from.clone(), heroPos().add(new THREE.Vector3(k * 1.2, 0, 0)), 15 + b.phase * 3);
          }
          b.laserT = (b.laserT ?? 6) - dt;
          if (b.laserT <= 0 && b.laser <= 0) { b.laser = 1.6; b.laserX = POS[pos]; b.laserT = b.phase === 2 ? 4.5 : 7; }
          b.minionT = (b.minionT ?? 9) - dt;
          if (b.phase === 2 && b.minionT <= 0) { b.minionT = 9; spawnDrone('kai'); spawnDrone('kai'); }
        }
        // laser: 1 s of aiming (thin, flickering), then 0.6 s of firing where it was aimed
        if (b.laser > 0) {
          b.laser -= dt;
          const from = b.o.position.clone(), to = new THREE.Vector3(b.laserX, 0.5, 0.5);
          const mid = from.clone().add(to).multiplyScalar(0.5), len = from.distanceTo(to);
          b.beam.position.copy(mid); b.beam.scale.set(b.laser > 0.6 ? 0.4 : 3, len, b.laser > 0.6 ? 0.4 : 3);
          b.beam.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), to.clone().sub(from).normalize());
          b.beam.material.opacity = b.laser > 0.6 ? 0.35 + Math.sin(t * 40) * 0.2 : 0.9;
          if (b.laser <= 0.6 && !b.laserHit && Math.abs(px - b.laserX) < 1.1) { b.laserHit = true; hurtKai(0.22); fx.emit(heroPos(), 40, 0xff2040, 6); }
          if (b.laser <= 0) { b.beam.material.opacity = 0; b.laserHit = false; }
        }
        b.o.lookAt(px, 1.4, 0);
        b.o.userData.rotors.forEach((r, j) => r.rotation.y += dt * (30 + j));
        b.light.intensity = 20 + Math.sin(t * 6) * 10;
        api.objective(`${tx('«Гарпия»', '«Garpiya»', 'Harpy')}: ${Math.max(0, Math.round(b.hp / b.max * 100))}%`, 1 - b.hp / b.max);
        if (b.hp <= 0) { explode(b.o.position.clone(), 3); scene.remove(b.o); b.beam.visible = false; finish(hp > 0.75 ? 3 : hp > 0.4 ? 2 : 1); }
      }

      // drones
      for (let i = drones.length - 1; i >= 0; i--) {
        const d = drones[i]; d.wob += dt; d.stun = Math.max(0, d.stun - dt);
        const goalP = d.focus === 'ant' && antenna ? antenna.position.clone().setY(2.4) : heroPos();
        const to = goalP.clone().sub(d.o.position), dist = to.length();
        if (d.stun <= 0) {
          if (dist > (d.focus === 'ant' ? 4 : 7)) d.o.position.addScaledVector(to.normalize(), d.v * dt);
          d.o.position.y += Math.sin(d.wob * 2.3) * dt * 0.6; d.o.position.x += Math.cos(d.wob * 1.7) * dt * 0.8;
        } else d.o.position.y -= dt * 0.5;
        d.o.lookAt(goalP);
        d.o.userData.rotors.forEach((r, j) => r.rotation.y += dt * (d.stun > 0 ? 5 : 40 + j));
        d.shootT -= dt;
        if (alive && !done && d.stun <= 0 && d.shootT <= 0 && dist < 28) {
          d.shootT = 2.2 + Math.random() * 2.5 - Math.min(1.2, wave * 0.1);
          enemyShot(d.o.position.clone(), goalP.clone().add(new THREE.Vector3((Math.random() - 0.5) * 1.2, (Math.random() - 0.5) * 0.8, 0)), 14 + wave);
        }
      }
      // bolts
      for (let i = bolts.length - 1; i >= 0; i--) {
        const b = bolts[i]; b.life -= dt;
        b.o.position.addScaledVector(b.dir, (b.enemy ? b.sp : 64) * dt);
        let hit = false;
        if (!b.enemy) {
          for (let j = drones.length - 1; j >= 0; j--) {
            if (drones[j].o.position.distanceTo(b.o.position) < 1.1) { hit = true; drones[j].hp--; fx.emit(b.o.position, 14, 0x9ff6ff, 5); if (drones[j].hp <= 0) killDrone(j); break; }
          }
          if (!hit) for (const j of jammers) if (j.alive && j.center.distanceTo(b.o.position) < 3) {
            hit = true;
            if (j.open) { j.hp--; fx.emit(b.o.position, 20, 0xff6a3a, 6); api.haptic('light'); if (j.hp <= 0) { j.alive = false; explode(j.center.clone(), 2); debris.shatter(j.o, { pieces: 18, force: 9, floor: 0, hide: false }); scene.remove(j.o, j.shield); score += 500; api.score(score); api.coin(5); } }
            else fx.emit(b.o.position, 10, 0x00e5ff, 3);
          }
          if (!hit && boss && boss.hp > 0 && boss.o.position.distanceTo(b.o.position) < 3) {
            hit = true; const core = boss.o.localToWorld(new THREE.Vector3(0, 0, 1.6)).distanceTo(b.o.position) < 1.6;
            boss.hp -= core ? 2 : 1; fx.emit(b.o.position, core ? 30 : 12, core ? 0xff8a2a : 0x9ff6ff, 6); score += core ? 30 : 10; api.score(score); emp = Math.min(1, emp + 0.03);
          }
        } else {
          if (alive && b.o.position.distanceTo(heroPos()) < 0.95) { hit = true; hurtKai(0.1); fx.emit(b.o.position, 20, 0xff3d55, 4); }
          else if (antenna && b.o.position.distanceTo(antenna.position.clone().setY(1.8)) < 1.6) {
            hit = true; antHP = Math.max(0, antHP - 0.05); fx.emit(b.o.position, 20, 0xffd166, 4);
            if (antHP <= 0 && alive && !done) { alive = false; explode(antenna.position.clone().setY(2), 2); scene.remove(antenna); api.hint(tx('Антенна уничтожена', "Antenna yo'q qilindi", 'The antenna is destroyed'), 2500); setTimeout(() => api.over(score), 1200); }
          }
        }
        if (hit || b.life <= 0) { scene.remove(b.o); bolts.splice(i, 1); }
      }
      flash.intensity *= Math.pow(0.0005, dt); boom.intensity *= Math.pow(0.002, dt);
      fx.update(dt); smoke.update(dt, t); debris.update(dt); rain.userData.tick(t); roofLamp.userData.tick(t);
      searches.forEach((b, i) => { b.rotation.set(Math.PI + Math.sin(t * 0.3 + i * 2) * 0.35, 0, Math.cos(t * 0.23 + i) * 0.3); b.userData.tick(t); });
      shake = Math.max(0, shake - dt);
      const narrow = innerWidth / innerHeight < 0.8;
      cam.fov = narrow ? 66 : 55; cam.updateProjectionMatrix();
      const s = () => (Math.random() - 0.5) * shake;
      cam.position.set(px * 0.6 + 0.9 + s(), (narrow ? 3.6 : 3.0) + s(), narrow ? 7.6 : 6.2);
      cam.lookAt(px * 0.5, 3.2, -12);
    },
    dispose() { scene.traverse(o => { o.geometry?.dispose?.(); }); },
  };
}
