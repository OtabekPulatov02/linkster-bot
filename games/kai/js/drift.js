// Chapter 6 "The Serpentine": a mountain pass above Neon Bay at night.
// Hold left/right (or the arrows) to steer. In a bend, steer INTO it at speed to drift: points, smoke and
// nitro charge. Swipe up: nitro. The rails hurt.
import * as THREE from 'three';
import { envTex, makeSky, canvasTex, noise, shadowSun, Bursts } from './engine.js';
import { makeHero3D, updateHero3D } from './hero3d.js';
import { clone } from './props.js';
import { skyEnv, pbrify, terrain, forest, instanced, pineGeometry, lightShaft, SmokeVolumes, weather, Debris, crispShadows, Q } from './fx.js';

function buildTrack(len) {
  // serpentine: alternating bends of varying radius, gently descending
  const pts = []; let x = 0, z = 0, y = 0, a = 0;
  pts.push(new THREE.Vector3(0, 0, 40));
  let side = 1;
  while (-z < len) {
    const straight = 40 + Math.random() * 60;
    x += Math.sin(a) * straight; z -= Math.cos(a) * straight; y -= straight * 0.02; pts.push(new THREE.Vector3(x, y, z));
    const turn = side * (0.9 + Math.random() * 1.1), r = 26 + Math.random() * 30, steps = 4;
    for (let i = 0; i < steps; i++) { a += turn / steps; const l = Math.abs(turn) * r / steps; x += Math.sin(a) * l; z -= Math.cos(a) * l; y -= l * 0.02; pts.push(new THREE.Vector3(x, y, z)); }
    // keep the road heading roughly "forward" (-z)
    if (Math.abs(a) > 0.9) side = -Math.sign(a); else side = -side;
  }
  return new THREE.CatmullRomCurve3(pts, false, 'centripetal');
}

export function create(api, M) {
  const L = api.LANG, tx = (ru, uz, en) => ({ ru, uz, en })[L];
  const type = M.type;
  const LEN = M.dist || 2200;
  const scene = new THREE.Scene();
  scene.fog = new THREE.Fog(0x0a0a1e, 60, 420);
  const sky = makeSky(0x03040e, 0x1a1238, 0x05040a, new THREE.Vector3(0.5, 0.35, -1), 0xd8e0ff, 0.012); scene.add(sky);
  scene.environment = skyEnv(sky); scene.environmentIntensity = 0.55;   // moonlit sky as the light source
  const cam = new THREE.PerspectiveCamera(62, innerWidth / innerHeight, 0.1, 3000);
  scene.add(new THREE.HemisphereLight(0x7a8aff, 0x10080a, 0.55));
  const moon = crispShadows(shadowSun(0xb8c4ff, 1.2, new THREE.Vector3(30, 40, 10), 24, 1024), 18); scene.add(moon, moon.target);

  const curve = buildTrack(LEN + 300);
  const total = curve.getLength();
  const N = Math.ceil(total / 2), HALF = 4.6;
  const frames = [];
  for (let i = 0; i <= N; i++) {
    const u = i / N, p = curve.getPointAt(u), tng = curve.getTangentAt(u);
    const nrm = new THREE.Vector3(-tng.z, 0, tng.x).normalize();   // to the right of travel
    frames.push({ p, t: tng, n: nrm });
  }
  // curvature (signed: + = bend to the right)
  for (let i = 0; i <= N; i++) {
    const a = frames[Math.max(0, i - 3)].t, b = frames[Math.min(N, i + 3)].t;
    const cross = a.x * b.z - a.z * b.x; frames[i].k = cross / 12;
  }
  // road ribbon, rails, cliff wall, pines
  const roadTex = canvasTex(256, 512, (g, w, h) => {
    noise(g, w, h, '#25252c', 0.18, 12000, 2);
    g.fillStyle = 'rgba(255,255,255,.9)'; for (let y = 0; y < h; y += 128) g.fillRect(w / 2 - 4, y, 8, 64);
    g.fillStyle = '#ffd166'; g.fillRect(8, 0, 6, h); g.fillRect(w - 14, 0, 6, h);
  });
  roadTex.repeat.set(1, 1);
  const pos = [], uv = [], idx = [], railPos = [], railIdx = [], wallPos = [], wallIdx = [];
  frames.forEach((f, i) => {
    const l = f.p.clone().addScaledVector(f.n, -HALF), r = f.p.clone().addScaledVector(f.n, HALF);
    pos.push(l.x, l.y, l.z, r.x, r.y, r.z); uv.push(0, i * 2 / 10, 1, i * 2 / 10);
    if (i < N) idx.push(i * 2, i * 2 + 1, i * 2 + 2, i * 2 + 1, i * 2 + 3, i * 2 + 2);
    // rails on the outside of each bend, rock wall on the inside
    const out = f.k >= 0 ? -1 : 1;
    const ra = f.p.clone().addScaledVector(f.n, out * (HALF + 0.3)), rb = ra.clone().setY(ra.y + 0.7);
    railPos.push(ra.x, ra.y + 0.25, ra.z, rb.x, rb.y, rb.z);
    // where a bend changes direction the rail/wall switch sides: don't stitch across the road (that made giant black planes)
    const same = i < N && (frames[i + 1].k >= 0 ? -1 : 1) === out;
    if (same) railIdx.push(i * 2, i * 2 + 1, i * 2 + 2, i * 2 + 1, i * 2 + 3, i * 2 + 2);
    const wa = f.p.clone().addScaledVector(f.n, -out * (HALF + 1.5)), wb = f.p.clone().addScaledVector(f.n, -out * (HALF + 6)).setY(f.p.y + 9 + Math.sin(i * 0.37) * 2);
    wallPos.push(wa.x, wa.y - 0.2, wa.z, wb.x, wb.y, wb.z);
    if (same) wallIdx.push(i * 2, i * 2 + 1, i * 2 + 2, i * 2 + 1, i * 2 + 3, i * 2 + 2);
  });
  const mk = (p, ix, mat, u) => { const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(p, 3)); if (u) g.setAttribute('uv', new THREE.Float32BufferAttribute(u, 2)); g.setIndex(ix); g.computeVertexNormals(); const m = new THREE.Mesh(g, mat); m.receiveShadow = true; scene.add(m); return m; };
  roadTex.wrapT = THREE.RepeatWrapping;
  mk(pos, idx, pbrify(new THREE.MeshStandardMaterial({ map: roadTex, roughness: 0.6, metalness: 0.05, side: THREE.DoubleSide }), 'asphalt', [1, 1]), uv);
  mk(railPos, railIdx, new THREE.MeshStandardMaterial({ color: 0xc8cdd8, metalness: 0.9, roughness: 0.3, side: THREE.DoubleSide, emissive: 0x101020 }));
  const rockTex = canvasTex(256, 256, (g, w, h) => noise(g, w, h, '#2a2630', 0.35, 9000, 3), [1, 1]);
  const wallUV = []; for (let i = 0; i <= N; i++) wallUV.push(i * 0.25, 0, i * 0.25, 1);
  mk(wallPos, wallIdx, pbrify(new THREE.MeshStandardMaterial({ map: rockTex, roughness: 0.95, side: THREE.DoubleSide }), 'rock', [1, 1]), wallUV);
  // reflectors on the rails, pines, city lights far below
  const refl = new THREE.MeshBasicMaterial({ color: 0xff4040, toneMapped: false });
  const roadPines = [];
  for (let i = 0; i < N; i += 6) {
    const f = frames[i], out = f.k >= 0 ? -1 : 1;
    const r = new THREE.Mesh(new THREE.BoxGeometry(0.12, 0.12, 0.05), refl); r.position.copy(f.p).addScaledVector(f.n, out * (HALF + 0.3)).setY(f.p.y + 0.6); scene.add(r);
    if (i % 4 === 0) for (const s of [1, 2, 3]) roadPines.push({ p: f.p.clone().addScaledVector(f.n, out * (HALF + 3 + s * 4 + Math.random() * 3)).setY(f.p.y - 1 - s * 2.2), r: Math.random() * 6.28, s: 1.8 + Math.random() * 1.6 });
  }
  // GPU instancing: every roadside pine is one instance of a single procedural tree
  const pineMat = new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.9, flatShading: true });
  scene.add(instanced({ geometry: pineGeometry(), material: pineMat }, roadPines));
  // displaced mountains around the pass; the slope mask puts snow only on ledges, never on cliffs
  const midZ = -(LEN + 300) / 2, TS = Math.max(1800, LEN + 900);
  // distance-to-road field (chamfer distance transform on a 12 m grid): mountains only rise far from the road
  const G = 12, GN = Math.ceil(TS / G) + 2, DF = new Float32Array(GN * GN).fill(1e9);
  const gi = (x, z) => [Math.floor((x + TS / 2) / G), Math.floor((z - midZ + TS / 2) / G)];
  for (const f of frames) { const [i, j] = gi(f.p.x, f.p.z); if (i >= 0 && j >= 0 && i < GN && j < GN) DF[j * GN + i] = 0; }
  const D1 = G, D2 = G * 1.4142;
  for (let j = 0; j < GN; j++) for (let i = 0; i < GN; i++) { let v = DF[j * GN + i];
    if (i > 0) v = Math.min(v, DF[j * GN + i - 1] + D1); if (j > 0) { v = Math.min(v, DF[(j - 1) * GN + i] + D1); if (i > 0) v = Math.min(v, DF[(j - 1) * GN + i - 1] + D2); if (i < GN - 1) v = Math.min(v, DF[(j - 1) * GN + i + 1] + D2); }
    DF[j * GN + i] = v; }
  for (let j = GN - 1; j >= 0; j--) for (let i = GN - 1; i >= 0; i--) { let v = DF[j * GN + i];
    if (i < GN - 1) v = Math.min(v, DF[j * GN + i + 1] + D1); if (j < GN - 1) { v = Math.min(v, DF[(j + 1) * GN + i] + D1); if (i < GN - 1) v = Math.min(v, DF[(j + 1) * GN + i + 1] + D2); if (i > 0) v = Math.min(v, DF[(j + 1) * GN + i - 1] + D2); }
    DF[j * GN + i] = v; }
  const distRoad = (x, z) => { const [i, j] = gi(x, z); if (i < 0 || j < 0 || i >= GN || j >= GN) return 1e9; return DF[j * GN + i]; };
  const ter = terrain({ size: TS, seg: 190, height: 260, seed: 9.1, rock: 0x4a4658, grass: 0x1c3226, snow: 0xe6ecff, snowLine: 0.42, y: -140,
    clear: (x, z) => { const d = distRoad(x, z + midZ); const k = Math.min(1, Math.max(0, (d - 130) / 220)); return k * k * (3 - 2 * k); } });
  ter.position.z = midZ; scene.add(ter);
  const woods = forest(ter, { count: 6000, area: TS * 0.9, minH: -120, maxH: 40, minSlope: 0.8, snowy: true, keep: (x, z) => distRoad(x, z + midZ) > 14 });
  woods.position.z = midZ; scene.add(woods);
  const cityG = new THREE.BufferGeometry(), cityP = [];
  for (let i = 0; i < 2500; i++) cityP.push((Math.random() - 0.5) * 1600, -120 - Math.random() * 20, -LEN / 2 + (Math.random() - 0.5) * 1600);
  cityG.setAttribute('position', new THREE.Float32BufferAttribute(cityP, 3));
  scene.add(new THREE.Points(cityG, new THREE.PointsMaterial({ color: 0xffc070, size: 1.6, sizeAttenuation: true, fog: false })));
  // finish arch
  const finU = Math.min(0.99, LEN / total), fin = frames[Math.floor(finU * N)];
  const arch = new THREE.Group();
  for (const s of [-1, 1]) { const p = new THREE.Mesh(new THREE.BoxGeometry(0.4, 6, 0.4), new THREE.MeshBasicMaterial({ color: 0xff2d8a, toneMapped: false })); p.position.set(s * (HALF + 0.5), 3, 0); arch.add(p); }
  const bar = new THREE.Mesh(new THREE.BoxGeometry(HALF * 2 + 1.4, 0.5, 0.4), new THREE.MeshBasicMaterial({ color: 0x00e5ff, toneMapped: false })); bar.position.y = 6; arch.add(bar);
  arch.position.copy(fin.p); arch.lookAt(fin.p.clone().add(fin.t)); scene.add(arch);

  // cars
  const car = clone('car', { paint: 0xe0201a }); scene.add(car);
  const hero = makeHero3D(); hero.root.scale.setScalar(0.68); hero.root.position.set(-0.36, -0.12, 0.25); hero.root.rotation.y = Math.PI; car.add(hero.root);
  const headL = new THREE.SpotLight(0xfff1dd, 160, 80, 0.5, 0.5, 1.3); headL.position.set(0, 0.8, -2.2); headL.target.position.set(0, 0, -25); car.add(headL, headL.target);
  let rival = null;
  if (type === 'duel') { rival = { o: clone('car', { paint: 0x15151a, glow: 0x9a1bff }), s: 14, d: 1.5, v: 0 }; scene.add(rival.o); }
  const smoke = new Bursts(scene, 400), fx = new Bursts(scene, 300);
  const vol = new SmokeVolumes(scene, 6), debris = new Debris(scene, 120);   // raymarched tyre smoke, breakable rails
  const snow = weather('snow', { count: 6000, box: [70, 34, 70], wind: [1.2, 0.4] }); scene.add(snow);
  let puffT = 0;

  // state
  let s = 6, d = -1.2, ld = 0, v = 8, steer = 0, keyL = false, keyR = false, holdL = false, holdR = false;
  let nitro = 0, charge = 0.3, score = 0, combo = 1, driftT = 0, hits = 0, hp = 1, t = 0, alive = true, done = false, shake = 0, yawSlip = 0;
  let timeLeft = M.time || 0;
  const frameAt = (sv) => { const i = Math.max(0, Math.min(N, Math.round(sv / total * N))); return frames[i]; };
  api.hp(1);
  api.hint(tx('Держи ← / → чтобы рулить · в повороте руль внутрь = занос · ↑ нитро', "← / → ushlab rul bur · burilishda ichkariga = zanos · ↑ nitro", 'Hold ← / → to steer · steer into a bend to drift · ↑ nitro'), 5500);
  api.extra(`<small>${tx('Занос', 'Zanos', 'Drift')}</small><b id="dpt">0</b>`);

  function hitRail() {
    hits++; hp -= 0.25; api.hp(hp); v *= 0.55; shake = 0.5; ld = -Math.sign(d) * 4; combo = 1; driftT = 0; api.haptic('heavy');
    fx.emit(car.position.clone().setY(car.position.y + 0.7), 60, 0xffc070, 8, 2);
    { // a section of guard rail breaks off
      const f = frameAt(s), out = Math.sign(d) || 1, seg = new THREE.Mesh(new THREE.BoxGeometry(0.2, 0.7, 4), new THREE.MeshStandardMaterial({ color: 0xc8cdd8, metalness: 0.9, roughness: 0.3 }));
      seg.position.copy(f.p).addScaledVector(f.n, out * (HALF + 0.3)).setY(f.p.y + 0.5); seg.lookAt(seg.position.clone().add(f.t)); scene.add(seg);
      debris.shatter(seg, { pieces: 10, force: 7, dir: f.n.clone().multiplyScalar(out).add(f.t.clone().multiplyScalar(-0.5)), floor: f.p.y - 30 });
      vol.puff(seg.position.clone(), 2.6, { hot: 0.7, dur: 1.6 }); setTimeout(() => scene.remove(seg), 50);
    }
    if (hp <= 0.01 || (type === 'descent' && hits >= 4)) { alive = false; api.hint(tx('Машина разбита', 'Mashina buzildi', 'The car is wrecked'), 2500); setTimeout(() => api.over(score), 1100); }
  }
  function finish(stars) { if (done) return; done = true; api.win(stars, Math.round(score)); }
  const useNitro = () => { if (charge >= 1 && alive && !done) { charge = 0; nitro = 3; api.haptic('medium'); } };

  return {
    scene, cam, bloom: { strength: 0.7, radius: 0.5, threshold: 0.86 },
    onDown(x) { if (x < innerWidth / 2) holdL = true; else holdR = true; },
    onUp() { holdL = holdR = false; },
    onKey(k, down) { if (k === 'left') keyL = down; if (k === 'right') keyR = down; },
    onSwipe(dir) { if (dir === 'up') useNitro(); },
    update(dt) {
      t += dt;
      steer = (holdL || keyL ? -1 : 0) + (holdR || keyR ? 1 : 0);
      const f = frameAt(s);
      const vmax = (nitro > 0 ? 52 : 38) * (alive && !done ? 1 : 0);
      nitro = Math.max(0, nitro - dt);
      v += (vmax - v) * Math.min(1, dt * (nitro > 0 ? 1.4 : 0.6));
      // lateral: the bend pushes the car outward, steering pulls it in; steering into a bend at speed = drift
      const intoNow = Math.sign(steer) === Math.sign(f.k) && v > 22;
      const push = v * v * f.k * 0.2 * (intoNow ? 0.55 : 1);
      ld += (-push + steer * 9) * dt; ld *= Math.pow(0.12, dt); d += ld * dt;
      const into = f.k !== 0 && Math.sign(steer) === Math.sign(f.k) && Math.abs(f.k) > 0.008 && v > 22;
      yawSlip += ((into ? Math.sign(f.k) * Math.min(0.55, Math.abs(f.k) * 18) : steer * 0.08) - yawSlip) * Math.min(1, dt * 5);
      if (into && alive && !done) {
        driftT += dt; combo = Math.min(5, 1 + Math.floor(driftT / 1.5));
        const pts = v * Math.abs(yawSlip) * dt * 12 * combo; score += pts; charge = Math.min(1, charge + dt * 0.18);
        const back = car.position.clone().addScaledVector(f.t, 1.8);
        smoke.emit(back.clone().addScaledVector(f.n, -0.8).setY(back.y + 0.2), 2, 0xb8b8c8, 1.5, 3);
        smoke.emit(back.clone().addScaledVector(f.n, 0.8).setY(back.y + 0.2), 2, 0xb8b8c8, 1.5, 3);
        puffT -= dt; if (puffT <= 0) { puffT = 0.3; vol.puff(back.clone().setY(back.y + 1.0 + combo * 0.15), 2.0 + combo * 0.3, { dur: 1.8, tint: 0xc8c4d4, rise: 0.8, drift: f.t.clone().multiplyScalar(-v * 0.15) }); }
      } else if (driftT > 0) { driftT = Math.max(0, driftT - dt * 2); if (driftT === 0) combo = 1; }
      if (Math.abs(d) > HALF - 0.9 && alive && !done) { hitRail(); d = Math.sign(d) * (HALF - 1.3); }
      if (alive && !done) s += v * dt;
      // place car
      const fp = frameAt(s), pos = fp.p.clone().addScaledVector(fp.n, d);
      car.position.copy(pos);
      const yaw = Math.atan2(-fp.t.x, -fp.t.z);
      car.rotation.set(0, yaw - yawSlip, -ld * 0.02);
      for (const w of car.userData.wheels) w.rotation.x -= v * dt / 0.36;
      updateHero3D(hero, dt, 'drive');
      if (nitro > 0) fx.emit(car.position.clone().addScaledVector(fp.t, 2.3).setY(car.position.y + 0.45), 3, 0x00e5ff, 3, 0);
      // rival on the racing line: slower in tight bends, faster on straights
      if (rival) {
        const rf = frameAt(rival.s);
        const want = (alive && !done ? 41 : 0) - Math.min(16, Math.abs(rf.k) * 420);
        rival.v += (want - rival.v) * Math.min(1, dt * 0.9); rival.s += rival.v * dt;
        rival.d += ((rf.k > 0 ? 1.5 : -1.5) - rival.d) * dt * 1.2;
        rival.o.position.copy(rf.p.clone().addScaledVector(rf.n, rival.d));
        rival.o.rotation.set(0, Math.atan2(-rf.t.x, -rf.t.z), 0);
        for (const w of rival.o.userData.wheels) w.rotation.x -= rival.v * dt / 0.36;
        if (Math.abs(rival.s - s) < 4 && Math.abs(rival.d - d) < 1.8 && alive && !done) { ld += Math.sign(d - rival.d) * 6; shake = 0.25; api.haptic('medium'); }
      }
      // objectives
      const left = Math.max(0, LEN - s);
      const dpt = document.getElementById('dpt'); if (dpt) dpt.textContent = `${Math.round(score)}${combo > 1 ? ' ×' + combo : ''}`;
      api.ability(charge, 'NITRO', useNitro);
      if (type === 'points') {
        api.objective(`${tx('Очки заноса', 'Zanos ochkolari', 'Drift points')}: ${Math.round(score)}/${M.need} · ${Math.ceil(left)} ${tx('м', 'm', 'm')}`, score / M.need);
        if (alive && !done && s >= LEN) { if (score >= M.need) finish(score >= M.need * 2 ? 3 : score >= M.need * 1.4 ? 2 : 1); else { alive = false; api.hint(tx('Мало очков заноса', 'Zanos ochkolari kam', 'Not enough drift points'), 2500); setTimeout(() => api.over(score), 900); } }
      } else if (type === 'duel') {
        const lead = s - rival.s;
        api.objective(`${lead >= 0 ? tx('Впереди', 'Oldinda', 'Ahead') : tx('Позади', 'Orqada', 'Behind')} ${Math.abs(Math.round(lead))} ${tx('м', 'm', 'm')} · ${Math.ceil(left)} ${tx('м', 'm', 'm')}`, Math.min(s, LEN) / LEN);
        if (alive && !done && rival.s >= LEN) { alive = false; api.hint(tx('Бритва финишировал первым', 'Ustara birinchi keldi', 'Razor finished first'), 2500); setTimeout(() => api.over(score), 900); }
        if (alive && !done && s >= LEN) finish(lead > 60 ? 3 : hits === 0 ? 2 : 1);
      } else {
        timeLeft -= alive && !done ? dt : 0;
        api.objective(`${tx('Спуск', 'Tushish', 'Descent')}: ${Math.ceil(left)} ${tx('м', 'm', 'm')} · ${Math.max(0, Math.ceil(timeLeft))} ${tx('с', 's', 's')}`, Math.min(s, LEN) / LEN);
        if (alive && !done && s >= LEN) finish(hits === 0 ? 3 : hits <= 2 ? 2 : 1);
        if (alive && !done && timeLeft <= 0) { alive = false; api.hint(tx('Время вышло', 'Vaqt tugadi', 'Out of time'), 2500); setTimeout(() => api.over(score), 900); }
      }
      api.score(score);
      smoke.update(dt); fx.update(dt); vol.update(dt, t); debris.update(dt); snow.userData.tick(t, car.position);
      // chase camera behind the car along the road
      shake = Math.max(0, shake - dt);
      const back = frameAt(s - 9), narrow = innerWidth / innerHeight < 0.8;
      const cpos = back.p.clone().addScaledVector(back.n, d * 0.6).setY(back.p.y + (narrow ? 3.8 : 3.2));
      cam.position.lerp(cpos, Math.min(1, dt * 6)); cam.position.x += (Math.random() - 0.5) * shake; cam.position.y += (Math.random() - 0.5) * shake;
      const look = frameAt(s + 12).p.clone().setY(car.position.y + 0.8); cam.lookAt(look);
      cam.fov = (narrow ? 72 : 62) + (v - 30) * 0.3; cam.updateProjectionMatrix();
      moon.position.copy(car.position).add(new THREE.Vector3(30, 40, 10)); moon.target.position.copy(car.position);
    },
    dispose() { scene.traverse(o => { o.geometry?.dispose?.(); }); },
  };
}
