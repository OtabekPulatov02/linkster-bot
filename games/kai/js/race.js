// Chapter 1 "Night Chase": Kai drives his red wedge coupe down Neon Bay's palm-lined boulevard.
// Missions: chase (tag the courier), gates (security gates against the clock), escape (shake the syndicate).
// Swipe / arrows: lanes · swipe up: nitro · swipe down: brake.
import * as THREE from 'three';
import { envTex, makeSky, canvasTex, noise, windowsTex, shadowSun, Bursts } from './engine.js';
import { makeHero3D, updateHero3D } from './hero3d.js';
import { clone } from './props.js';
import { skyEnv, pbrify, syncMaps, building, lightShaft, SmokeVolumes, weather, Debris, instanced, crispShadows, Q } from './fx.js';

const LANES = [-3.4, 0, 3.4];
const PAINTS = [0x2d6cdf, 0xe8e8ee, 0x2fa36b, 0xf2c230, 0x8a2be2, 0x9aa3b3, 0x00b3b3];

function billboard(text, c1, c2) {
  const tex = canvasTex(512, 192, (g, w, h) => {
    g.fillStyle = '#07060c'; g.fillRect(0, 0, w, h);
    g.strokeStyle = c1; g.lineWidth = 8; g.strokeRect(10, 10, w - 20, h - 20);
    g.font = '900 92px Arial Black, Arial'; g.textAlign = 'center'; g.textBaseline = 'middle';
    g.shadowColor = c2; g.shadowBlur = 24; g.fillStyle = c2; g.fillText(text, w / 2, h / 2 + 4);
  });
  return new THREE.Mesh(new THREE.PlaneGeometry(9, 3.4), new THREE.MeshBasicMaterial({ map: tex, toneMapped: false }));
}

export function create(api, M) {
  const { L3 } = api, L = api.LANG;
  const tx = (ru, uz, en) => ({ ru, uz, en })[L];
  const scene = new THREE.Scene();
  scene.fog = new THREE.Fog(0x2a1238, 40, 260);
  const sky = makeSky(0x090b2a, 0xd0406e, 0x1a0c24, new THREE.Vector3(0, 0.06, -1), 0xffa04a, 0.03); scene.add(sky);
  scene.environment = skyEnv(sky); scene.environmentIntensity = 0.8;     // reflections carry the sunset, not a grey room
  const cam = new THREE.PerspectiveCamera(62, innerWidth / innerHeight, 0.1, 2000);
  scene.add(new THREE.HemisphereLight(0xff9ac8, 0x1a1238, 0.9));
  const sun = crispShadows(shadowSun(0xffb08a, 2.0, new THREE.Vector3(-14, 20, -30), 18), 16); scene.add(sun, sun.target);

  // retro sun disc with stripes on the horizon
  const sunTex = canvasTex(512, 512, (g, w, h) => {
    const gr = g.createLinearGradient(0, 0, 0, h); gr.addColorStop(0, '#ffe066'); gr.addColorStop(0.55, '#ff6a3d'); gr.addColorStop(1, '#ff2d8a');
    g.fillStyle = gr; g.beginPath(); g.arc(w / 2, h / 2, w / 2 - 4, 0, Math.PI * 2); g.fill();
    g.globalCompositeOperation = 'destination-out';
    for (let i = 0; i < 8; i++) { const y = h * 0.55 + i * i * 4 + i * 14; g.fillRect(0, y, w, 4 + i * 2); }
  });
  const retro = new THREE.Mesh(new THREE.CircleGeometry(70, 64), new THREE.MeshBasicMaterial({ map: sunTex, transparent: true, fog: false, toneMapped: false }));
  retro.position.set(0, 38, -700); scene.add(retro);

  // road: asphalt with lane marks, wet sheen; scrolled via texture offset
  const roadTex = canvasTex(512, 1024, (g, w, h) => {
    noise(g, w, h, '#1f2027', 0.16, 26000, 2);
    g.fillStyle = 'rgba(255,255,255,.85)';
    for (const x of [w * 0.33, w * 0.67]) for (let y = 0; y < h; y += 128) g.fillRect(x - 5, y, 10, 64);
    g.fillStyle = '#ff2d8a'; g.fillRect(12, 0, 8, h); g.fillStyle = '#00e5ff'; g.fillRect(w - 20, 0, 8, h);
  }, [1, 30]);
  const road = new THREE.Mesh(new THREE.PlaneGeometry(11.5, 600), pbrify(new THREE.MeshPhysicalMaterial({ map: roadTex, roughness: 0.42, metalness: 0.1, clearcoat: 0.5, clearcoatRoughness: 0.3 }), 'asphalt', [3, 60]));
  road.rotation.x = -Math.PI / 2; road.position.z = -260; road.receiveShadow = true; scene.add(road);
  const sideTex = canvasTex(256, 256, (g, w, h) => { noise(g, w, h, '#2a2230', 0.2, 6000, 2); g.fillStyle = 'rgba(255,255,255,.06)'; for (let y = 0; y < h; y += 32) g.fillRect(0, y, w, 2); }, [20, 120]);
  const sides = new THREE.Mesh(new THREE.PlaneGeometry(220, 600), new THREE.MeshStandardMaterial({ map: sideTex, roughness: 0.9 }));
  sides.rotation.x = -Math.PI / 2; sides.position.set(0, -0.02, -260); sides.receiveShadow = true; scene.add(sides);
  const curbMat = new THREE.MeshStandardMaterial({ color: 0x15131c, emissive: 0xff2d8a, emissiveIntensity: 0.25, roughness: 0.4 });
  for (const s of [-1, 1]) { const b = new THREE.Mesh(new THREE.BoxGeometry(0.5, 0.25, 600), curbMat); b.position.set(s * 6.0, 0.12, -260); b.receiveShadow = true; scene.add(b); }

  // recycled scenery: palms, neon street lamps, billboards, buildings
  const props = [];
  // palms: GPU-instanced (one draw call per palm part), two strips leap-frogging down the road
  const palmT = [];
  for (let i = 0; i < 22; i++) for (const sd of [-1, 1]) palmT.push({ p: new THREE.Vector3(sd * (8 + Math.random() * 1.2), 0, -i * 22 - (sd > 0 ? 11 : 0)), r: Math.random() * 6.28, s: 0.9 + Math.random() * 0.35 });
  const palmSrc = clone('palm');
  for (const k of [0, 1]) { const st = instanced(palmSrc, palmT, { castShadow: true }); st.position.z = -k * 484; scene.add(st); props.push({ o: st, span: 968, strip: true }); }
  const shafts = [];
  const lampMat = new THREE.MeshStandardMaterial({ color: 0x23212c, roughness: 0.4, metalness: 0.8 });
  for (let i = 0; i < 12; i++) for (const s of [-1, 1]) {
    const lamp = new THREE.Group();
    const pole = new THREE.Mesh(new THREE.CylinderGeometry(0.08, 0.12, 7, 10), lampMat); pole.position.y = 3.5; lamp.add(pole);
    const tube = new THREE.Mesh(new THREE.BoxGeometry(1.8, 0.09, 0.09), new THREE.MeshBasicMaterial({ color: s < 0 ? 0xff2d8a : 0x00e5ff, toneMapped: false }));
    tube.position.set(-s * 0.9, 7, 0); lamp.add(tube);
    const shaft = lightShaft(s < 0 ? 0xff6ab0 : 0x7ff0ff, { length: 7, radius: 2.6, strength: 0.28 }); shaft.position.set(-s * 0.9, 7, 0); lamp.add(shaft); shafts.push(shaft);
    lamp.position.set(s * 6.6, 0, -i * 40 - 20); scene.add(lamp); props.push({ o: lamp, span: 480 });
  }
  const SIGNS = [['NEON BAY', '#00e5ff', '#ff2d8a'], ['1986', '#ff2d8a', '#ffd166'], ['VHS • HI-FI', '#ffd166', '#00e5ff'], ['ARCADE', '#8a5bff', '#ff8a2a'], ['MOTEL', '#ff2d8a', '#00e5ff']];
  for (let i = 0; i < 8; i++) {
    const [t1, c1, c2] = SIGNS[i % SIGNS.length]; const b = billboard(t1, c1, c2); const s = i % 2 ? 1 : -1;
    b.position.set(s * 15, 9 + Math.random() * 4, -i * 60 - 30); b.rotation.y = -s * 0.5; scene.add(b); props.push({ o: b, span: 480 });
  }
  const winTexs = [windowsTex(0.5), windowsTex(0.35, false), windowsTex(0.6, false)];
  const NEON = [0xff2d8a, 0x00e5ff, 0x8a5bff, 0xffd166];
  const beacons = [];
  for (let i = 0; i < Math.round(24 * Math.max(Q, 0.6)); i++) for (const sd of [-1, 1]) {
    const h = 16 + Math.random() * 46, w = 10 + Math.random() * 8;
    const tex = winTexs[i % 3].clone(); tex.needsUpdate = true;
    const b = building({ w, d: w, h, win: tex, neon: NEON[(i + (sd > 0 ? 1 : 0)) % 4], seed: Math.random() });   // procedurally assembled tower
    b.position.set(sd * (26 + Math.random() * 18), 0, -i * 20 - Math.random() * 8); scene.add(b); props.push({ o: b, span: 480 }); beacons.push(b.userData.beacon);
  }

  // player car with Kai at the wheel
  const car = clone('car', { paint: 0xe0201a }); scene.add(car);
  const hero = makeHero3D(); hero.root.scale.setScalar(0.68); hero.root.position.set(-0.36, -0.12, 0.25); hero.root.rotation.y = Math.PI; car.add(hero.root);
  const headL = new THREE.SpotLight(0xfff1dd, 140, 70, 0.45, 0.5, 1.4); headL.position.set(0, 0.8, -2.2); headL.target.position.set(0, 0, -25); car.add(headL, headL.target);
  const under = new THREE.PointLight(0xff2d8a, 6, 5); under.position.set(0, 0.2, 0); car.add(under);
  const fx = new Bursts(scene, 600);
  const smoke = new SmokeVolumes(scene, 8), debris = new Debris(scene, 140);
  const rain = weather('rain', { count: 7000, box: [44, 26, 70], center: new THREE.Vector3(0, 10, -22), wind: [-1.5, 0] }); scene.add(rain);

  // state
  const type = M.type;
  let lane = 1, x = 0, speed = 30, cruise = 36, dist = 0, t = 0, hp = 1, hits = 0, alive = true, done = false;
  let nitro = 0, charges = 2, chargeT = 0, brake = 0, shake = 0, spawnT = 0.5;
  let timeLeft = M.time || 60;
  const traffic = [];
  // mission actors
  let target = null, gap = 70, tag = 0, targetLane = 1, targetX = 0, laneT = 2;
  const gates = []; let gatesDone = 0, gateT = 2, nextGateZ = -150;
  const chasers = [];

  if (type === 'chase') {
    target = clone('car', { paint: 0x101014, glow: 0x9a1bff }); scene.add(target);
    const tl = new THREE.PointLight(0x9a1bff, 6, 6); tl.position.y = 0.3; target.add(tl);
    const mark = new THREE.Mesh(new THREE.ConeGeometry(0.4, 0.8, 4), new THREE.MeshBasicMaterial({ color: 0xffd166, toneMapped: false }));
    mark.rotation.x = Math.PI; mark.position.y = 2.2; target.add(mark); target.userData.mark = mark;
  }
  if (type === 'escape') {
    for (let i = 0; i < 3; i++) {
      const c = clone('car', { paint: 0x0b0b10, glow: 0xff1030 }); scene.add(c);
      const bar = new THREE.Mesh(new THREE.BoxGeometry(1.0, 0.08, 0.2), new THREE.MeshBasicMaterial({ color: 0xff1030, toneMapped: false }));
      bar.position.set(0, 1.2, 0.3); c.add(bar);
      chasers.push({ o: c, z: 9 + i * 4, lane: i, x: LANES[i], v: 0, cool: 0, bar });
    }
  }
  const gateMat = new THREE.MeshBasicMaterial({ color: 0x00e5ff, toneMapped: false });
  function spawnGate() {
    const l = Math.floor(Math.random() * 3), g = new THREE.Group();
    for (const s of [-1, 1]) { const p = new THREE.Mesh(new THREE.BoxGeometry(0.22, 3.2, 0.22), gateMat); p.position.set(s * 1.55, 1.6, 0); g.add(p); }
    const top = new THREE.Mesh(new THREE.BoxGeometry(3.3, 0.22, 0.22), gateMat); top.position.y = 3.2; g.add(top);
    const fl = new THREE.Mesh(new THREE.PlaneGeometry(3.1, 3), new THREE.MeshBasicMaterial({ color: 0x00e5ff, transparent: true, opacity: 0.12, side: THREE.DoubleSide, toneMapped: false }));
    fl.position.y = 1.6; g.add(fl);
    g.position.set(LANES[l], 0, -230); scene.add(g); gates.push({ o: g, lane: l });
  }

  function spawnCar() {
    const l = Math.floor(Math.random() * 3);
    if (traffic.some(c => c.lane === l && c.o.position.z < -160)) return;
    const c = clone('car', { paint: PAINTS[Math.floor(Math.random() * PAINTS.length)], glow: [0x00e5ff, 0xff2d8a, 0xffd166][Math.floor(Math.random() * 3)] });
    c.position.set(LANES[l], 0, -235); scene.add(c);
    traffic.push({ o: c, lane: l, v: 16 + Math.random() * 8, spin: 0, vx: 0 });
  }
  for (let i = 0; i < 4; i++) { spawnCar(); const c = traffic[traffic.length - 1]; if (c) c.o.position.z = -70 - i * 45; }

  const goal = {
    chase: () => tx('Маячок', 'Mayoq', 'Tag'), gates: () => tx('Ворота', 'Darvozalar', 'Gates'), escape: () => tx('Продержись', 'Chidab tur', 'Hold out'),
  }[type];
  api.hint(tx('← → полосы · ↑ нитро · ↓ тормоз', '← → qatorlar · ↑ nitro · ↓ tormoz', '← → lanes · ↑ nitro · ↓ brake'), 4500);
  api.extra(`<small>${tx('Время', 'Vaqt', 'Time')}</small><b id="rt">0</b>`);
  api.hp(1);

  const move = (d) => { if (!alive || done) return; const n = Math.max(0, Math.min(2, lane + d)); if (n !== lane) { lane = n; api.haptic('light'); } };
  const useNitro = () => { if (!alive || done || charges < 1 || nitro > 0) return; charges--; nitro = 2.6; api.haptic('medium'); };

  function crash(o) {
    hits++; hp -= 0.34; api.hp(hp); shake = 0.5; speed *= 0.55; api.haptic('heavy');
    fx.emit(new THREE.Vector3(x, 0.8, -2), 80, 0xffa040, 9, 2);
    smoke.puff(new THREE.Vector3(x, 1.2, -2.5), 3.2, { hot: 1, dur: 2.2, drift: new THREE.Vector3(0, 0, speed * 0.8) });
    if (o && Math.random() < 0.5) { debris.shatter(o.o, { pieces: 12, force: 8, dir: new THREE.Vector3(o.o.position.x > x ? 1 : -1, 0.3, -0.5) }); o.dead = true; }
    if (o) { o.spin = (Math.random() < 0.5 ? -1 : 1) * 4; o.vx = (o.o.position.x > x ? 1 : -1) * 6; o.v += 10; o.hit = true; }
    if (hp <= 0.01) { alive = false; fx.emit(new THREE.Vector3(x, 1, -1), 160, 0xff5a1a, 12, 3); smoke.puff(new THREE.Vector3(x, 1.4, -1), 5, { hot: 1, dur: 3 }); debris.shatter(car, { pieces: 18, force: 6, dir: new THREE.Vector3(0, 0.5, -1), hide: false }); setTimeout(() => api.over(dist / 5), 1100); }
  }
  function finish(stars) { if (done) return; done = true; api.win(stars, Math.floor(dist / 5) + stars * 100); }
  const spinWheels = (o, d) => { for (const w of o.userData.wheels) w.rotation.x -= d / 0.36; };

  return {
    scene, cam, bloom: { strength: 0.75, radius: 0.5, threshold: 0.86 },
    onSwipe(d) { if (d === 'left') move(-1); if (d === 'right') move(1); if (d === 'up') useNitro(); if (d === 'down') brake = 1.2; },
    onTap(px) { move(px < innerWidth / 2 ? -1 : 1); },
    update(dt) {
      t += dt;
      // speed: cruise, nitro, brake
      chargeT += dt; if (chargeT > 11 && charges < 3) { charges++; chargeT = 0; }
      nitro = Math.max(0, nitro - dt); brake = Math.max(0, brake - dt);
      const want = !alive || done ? 0 : brake > 0 ? cruise * 0.55 : nitro > 0 ? cruise * 1.55 : cruise;
      speed += (want - speed) * Math.min(1, dt * (nitro > 0 ? 2.2 : 1.1));
      if (alive && !done) { cruise = Math.min(44, cruise + dt * 0.08); dist += speed * dt; api.score(dist / 5); }
      api.ability(nitro > 0 ? 1 : charges / 3, `N×${charges}`, useNitro);
      const mv = speed * dt;
      roadTex.offset.y += mv / 20; sideTex.offset.y += mv / 5; syncMaps(road.material);
      const tx_ = LANES[lane], dx = tx_ - x; x += dx * Math.min(1, dt * 8);
      car.position.x = x; car.rotation.z = dx * 0.04; car.rotation.y = -dx * 0.05; car.position.y = Math.sin(dist * 0.7) * 0.01;
      spinWheels(car, mv);
      if (nitro > 0) fx.emit(new THREE.Vector3(x + (Math.random() - 0.5) * 0.8, 0.45, 2.3), 3, Math.random() < 0.5 ? 0x00e5ff : 0xff2d8a, 3, 0);
      for (const p of props) { p.o.position.z += mv; if (p.o.position.z > (p.strip ? 484 + 25 : 25)) p.o.position.z -= p.span; }

      // traffic
      spawnT -= dt; if (alive && !done && spawnT <= 0) { spawnCar(); spawnT = type === 'gates' ? 1.5 : 1.15; }
      for (let i = traffic.length - 1; i >= 0; i--) {
        const c = traffic[i];
        c.o.position.z += mv - c.v * dt; c.o.position.x += c.vx * dt; c.vx *= 0.96; c.o.rotation.y += c.spin * dt; c.spin *= 0.97;
        spinWheels(c.o, c.v * dt);
        if (alive && !done && !c.hit && !c.dead && Math.abs(c.o.position.x - x) < 1.7 && Math.abs(c.o.position.z) < 4.2) crash(c);
        if (target && Math.abs(c.o.position.x - target.position.x) < 1.8 && Math.abs(c.o.position.z - target.position.z) < 9 && c.o.position.z > target.position.z) c.o.position.z += 0;
        if (c.dead && !c.o.visible && c.o.position.z > -5) c.o.position.z = 99;
        if (c.o.position.z > 30 || Math.abs(c.o.position.x) > 30) { scene.remove(c.o); traffic.splice(i, 1); }
      }

      // ---- missions
      if (type === 'chase' && target) {
        const tv = 34 + Math.sin(t * 0.5) * 3 + Math.min(8, t * 0.05) - (gap < 14 ? 2 : 0);
        gap += (tv - speed) * dt; gap = Math.max(6, gap);
        laneT -= dt;
        const blocked = (l) => traffic.some(c => c.lane === l && c.o.position.z < -gap + 2 && c.o.position.z > -gap - 30);
        if (laneT <= 0 || blocked(targetLane)) { const free = [0, 1, 2].filter(l => !blocked(l)); if (free.length) targetLane = free[Math.floor(Math.random() * free.length)]; laneT = 2 + Math.random() * 2; }
        targetX += (LANES[targetLane] - targetX) * Math.min(1, dt * 3);
        target.position.set(targetX, 0, -gap); spinWheels(target, tv * dt);
        target.userData.mark.rotation.y += dt * 3; target.userData.mark.position.y = 2.2 + Math.sin(t * 4) * 0.15;
        if (alive && !done && gap < 14) { tag += dt; if (Math.floor(tag * 4) % 2) api.haptic('light'); }
        api.objective(`${goal()}: ${tag.toFixed(1)}/6 ${tx('с', 's', 's')} · ${tx('до цели', 'nishongacha', 'distance')} ${Math.round(gap)} ${tx('м', 'm', 'm')}`, tag / 6);
        timeLeft -= alive && !done ? dt : 0;
        if (alive && !done && tag >= 6) finish(t < 45 ? 3 : t < 60 ? 2 : 1);
        if (alive && !done && (gap > 150 || timeLeft <= 0)) { alive = false; api.hint(tx('Курьер ушёл', 'Kuryer qochdi', 'The courier got away'), 2500); setTimeout(() => api.over(dist / 5), 900); }
      }
      if (type === 'gates') {
        gateT -= dt; if (alive && !done && gateT <= 0 && gates.length < 2) { spawnGate(); gateT = 3.2; }
        for (let i = gates.length - 1; i >= 0; i--) {
          const g = gates[i]; g.o.position.z += mv;
          if (!g.passed && g.o.position.z > 0) {
            g.passed = true;
            if (Math.abs(LANES[g.lane] - x) < 1.6) { gatesDone++; timeLeft += 4; fx.emit(new THREE.Vector3(LANES[g.lane], 1.6, 0), 60, 0x00e5ff, 7, 1); api.haptic('medium'); }
            else { timeLeft -= 3; api.hint(tx('Ворота пропущены: −3 с', "Darvoza o'tkazildi: −3 s", 'Missed a gate: −3 s'), 1500); g.o.children.forEach(c => { c.material = c.material.clone(); c.material.color.set(0xff2040); }); }
          }
          if (g.o.position.z > 25) { scene.remove(g.o); gates.splice(i, 1); }
        }
        timeLeft -= alive && !done ? dt : 0;
        api.objective(`${goal()}: ${gatesDone}/${M.gates}`, gatesDone / M.gates);
        if (alive && !done && gatesDone >= M.gates) finish(hits === 0 ? (timeLeft >= 10 ? 3 : 2) : 1);
        if (alive && !done && timeLeft <= 0) { alive = false; api.hint(tx('Ворота закрылись', 'Darvozalar yopildi', 'The gates closed'), 2500); setTimeout(() => api.over(dist / 5), 900); }
      }
      if (type === 'escape') {
        timeLeft -= alive && !done ? dt : 0;
        for (const c of chasers) {
          // they close in unless Kai uses nitro; then try to line up and ram
          const cv = speed + (c.z > 6 ? 3.5 : 1.2) - (nitro > 0 ? 14 : 0);
          c.z -= (cv - speed) * dt; c.z = Math.min(40, Math.max(3.5, c.z));
          c.cool -= dt;
          if (c.cool <= 0) { const i = chasers.indexOf(c), rammer = Math.floor(t / 4) % 3; c.lane = i === rammer ? lane : Math.max(0, Math.min(2, lane + (i - rammer > 0 ? 1 : -1))); c.cool = 1.2 + Math.random(); }
          c.x += (LANES[c.lane] - c.x) * Math.min(1, dt * 2.5);
          c.o.position.set(c.x, 0, c.z); spinWheels(c.o, cv * dt);
          c.bar.material.color.setHex(Math.sin(t * 14 + c.z) > 0 ? 0xff1030 : 0x2060ff);
          if (alive && !done && c.z < 4.6 && Math.abs(c.x - x) < 1.6) { crash(null); c.z = 10 + Math.random() * 5; }
          for (const tr of traffic) if (!tr.dead && Math.abs(tr.o.position.z - c.z) < 4 && Math.abs(tr.o.position.x - c.x) < 1.6) { c.z += 25; fx.emit(c.o.position.clone().setY(1), 50, 0xffa040, 7, 2); debris.shatter(tr.o, { pieces: 12, force: 9, dir: new THREE.Vector3(0, 0.4, -1) }); tr.dead = true; smoke.puff(tr.o.position.clone().setY(1.2), 3, { hot: 1, drift: new THREE.Vector3(0, 0, speed * 0.6) }); }
        }
        api.objective(`${goal()}: ${Math.max(0, Math.ceil(timeLeft))} ${tx('с', 's', 's')}`, 1 - timeLeft / M.time);
        if (alive && !done && timeLeft <= 0) finish(hits === 0 ? 3 : hp > 0.5 ? 2 : 1);
      }
      const rt = document.getElementById('rt'); if (rt) rt.textContent = Math.max(0, Math.ceil(type === 'chase' ? timeLeft : type === 'gates' ? timeLeft : timeLeft));

      fx.update(dt); smoke.update(dt, t); debris.update(dt, speed);
      rain.userData.tick(t); for (const sh of shafts) sh.userData.tick(t);
      for (const b of beacons) b.visible = Math.sin(t * 3 + b.id) > -0.3;
      updateHero3D(hero, dt, 'drive');
      shake = Math.max(0, shake - dt);
      const narrow = innerWidth / innerHeight < 0.8;
      cam.fov = (narrow ? 70 : 60) + (speed - 32) * 0.35; cam.updateProjectionMatrix();
      const sh = () => (Math.random() - 0.5) * shake;
      cam.position.set(x * 0.75 + sh(), (narrow ? 3.3 : 2.9) + (type === 'escape' ? 1.2 : 0) + sh(), (narrow ? 8.4 : 7.4) + (type === 'escape' ? 6 : 0));
      cam.lookAt(x * 0.85, 1.0, -12);
      sun.position.set(x - 14, 20, -30); sun.target.position.set(x, 0, -8);
    },
    dispose() { scene.traverse(o => { o.geometry?.dispose?.(); }); },
  };
}
