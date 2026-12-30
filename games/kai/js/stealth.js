// Chapter 5 "The Warehouse": sneak through a syndicate warehouse at the docks.
// Drag anywhere to move (short drag = sneak, long drag = run, which guards hear). Tap the floor to throw
// a pebble there and pull nearby guards away. Stay out of the flashlight cones.
import * as THREE from 'three';
import { skyEnv, pbrify, lightShaft, SmokeVolumes, weather, Debris, crispShadows } from './fx.js';
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js';
import { envTex, makeSky, canvasTex, noise, shadowSun, Bursts } from './engine.js';
import { makeActor, loop, once, updateActor } from './actors.js';

// map: '#' container, 'c' crate stack, 'G' guard start, 'T' terminal, 'K' keycard, 'V' vault, 'E' exit/truck, 'S' start
const MAPS = {
  infiltrate: [
    '##################',
    '#T....c.....c...c#',
    '#..##....##......#',
    '#..##.G..##..cc..#',
    '#.......c........#',
    '#.c..##.....##...#',
    '#....##..G..##.c.#',
    '#..c.......c.....#',
    '#.....cc.....G...#',
    '#..##.....##.....#',
    '#..##..c..##..c..#',
    '#........S.......#',
    '##################'],
  keycards: [
    '##################',
    '#V...c.....K..c..#',
    '#..##...##...##..#',
    '#K.##.G.##...##..#',
    '#.....c.....G....#',
    '#.c..##..cc..##..#',
    '#....##..G...##.K#',
    '#..c.....c.......#',
    '#....G.cc.....c..#',
    '#..##.....##.....#',
    '#..##..c..##.G...#',
    '#........S.......#',
    '##################'],
  escape: [
    '##################',
    '#E.....c.....c...#',
    '#..##....##..G...#',
    '#..##.G..##......#',
    '#....c.....c..G..#',
    '#.c..##..G..##...#',
    '#....##.....##.c.#',
    '#..c...G...c.....#',
    '#.....cc.....G...#',
    '#..##.....##.....#',
    '#..##..c..##..c..#',
    '#........S.......#',
    '##################'],
};
const CELL = 2.2;

export function create(api, M) {
  const L = api.LANG, tx = (ru, uz, en) => ({ ru, uz, en })[L];
  const type = M.type, map = MAPS[type], alarm = type === 'escape';
  const W = map[0].length, H = map.length, ox = -W * CELL / 2 + CELL / 2, oz = -H * CELL / 2 + CELL / 2;
  const cellPos = (i, j) => new THREE.Vector3(ox + i * CELL, 0, oz + j * CELL);
  const scene = new THREE.Scene();
  { const lampPanel = new THREE.Mesh(new THREE.PlaneGeometry(40, 3), new THREE.MeshBasicMaterial({ color: new THREE.Color(alarm ? 0xff2030 : 0xffb070).multiplyScalar(3), side: THREE.DoubleSide }));
    lampPanel.position.set(0, 30, 0); lampPanel.rotation.x = Math.PI / 2;
    scene.environment = skyEnv(makeSky(0x06070c, 0x0c0d14, 0x040405), [lampPanel]); scene.environmentIntensity = 0.45; }
  scene.background = new THREE.Color(0x05060a);
  scene.fog = new THREE.Fog(0x05060a, 18, 40);
  const cam = new THREE.PerspectiveCamera(48, innerWidth / innerHeight, 0.1, 200);
  scene.add(new THREE.HemisphereLight(0x5a6aa0, 0x0a0806, 0.35));
  const moon = crispShadows(shadowSun(0x8aa0ff, 0.6, new THREE.Vector3(-8, 20, 6), 22, 1536), 14, 2048); scene.add(moon, moon.target);

  const floorTex = canvasTex(512, 512, (g, w, h) => {
    noise(g, w, h, '#2a2b30', 0.25, 30000, 2);
    g.strokeStyle = 'rgba(255,209,102,.35)'; g.lineWidth = 6; g.setLineDash([30, 20]); g.strokeRect(40, 40, w - 80, h - 80);
  }, [W / 3, H / 3]);
  const outer = new THREE.Mesh(new THREE.PlaneGeometry(200, 200), new THREE.MeshStandardMaterial({ color: 0x0b0c10, roughness: 1 }));
  outer.rotation.x = -Math.PI / 2; outer.position.y = -0.02; scene.add(outer);
  const floor = new THREE.Mesh(new THREE.PlaneGeometry(W * CELL, H * CELL), pbrify(new THREE.MeshStandardMaterial({ map: floorTex, roughness: 0.85 }), 'concrete', [W / 3, H / 3]));
  floor.rotation.x = -Math.PI / 2; floor.receiveShadow = true; scene.add(floor);

  const boxes = [], topCrates = [], shafts = [];   // AABBs in XZ for collision and line of sight
  const colors = [0x8a2a2a, 0x2a5a8a, 0x2a7a4a, 0xa06a1a, 0x5a2a7a];
  const ribTex = canvasTex(256, 128, (g, w, h) => { g.fillStyle = '#888'; g.fillRect(0, 0, w, h); g.fillStyle = 'rgba(0,0,0,.35)'; for (let x = 0; x < w; x += 16) g.fillRect(x, 0, 6, h); });
  const crateTex = canvasTex(256, 256, (g, w, h) => { noise(g, w, h, '#7a5a34', 0.3, 5000, 3); g.strokeStyle = '#3a2a14'; g.lineWidth = 14; g.strokeRect(8, 8, w - 16, h - 16); g.beginPath(); g.moveTo(8, 8); g.lineTo(w - 8, h - 8); g.stroke(); });
  const crateMat = new THREE.MeshStandardMaterial({ map: crateTex, roughness: 0.8 });
  const wallMat = new THREE.MeshStandardMaterial({ color: 0x1a1c22, roughness: 0.9 });
  let start = null, term = null, exitP = null, vault = null; const cards = [], guardStarts = [];
  map.forEach((row, j) => [...row].forEach((ch, i) => {
    const p = cellPos(i, j);
    const edge = i === 0 || j === 0 || i === W - 1 || j === H - 1;
    if (ch === '#') {
      if (edge) { const hgt = j === H - 1 ? 0.5 : 4; const w = new THREE.Mesh(new THREE.BoxGeometry(CELL, hgt, CELL), wallMat); w.position.set(p.x, hgt / 2, p.z); w.receiveShadow = true; scene.add(w); }
      else {
        const m = pbrify(new THREE.MeshStandardMaterial({ color: colors[(i * 7 + j * 3) % colors.length], map: ribTex, roughness: 0.55, metalness: 0.5 }), 'metal', [1, 1]);
        const c = new THREE.Mesh(new RoundedBoxGeometry(CELL * 0.98, 2.6, CELL * 0.98, 2, 0.05), m); c.position.set(p.x, 1.3, p.z); c.castShadow = c.receiveShadow = true; scene.add(c);
      }
      boxes.push({ x0: p.x - CELL / 2, x1: p.x + CELL / 2, z0: p.z - CELL / 2, z1: p.z + CELL / 2 });
    } else if (ch === 'c') {
      const n = 1 + ((i + j) % 2);
      for (let k = 0; k < n; k++) { const c = new THREE.Mesh(new THREE.BoxGeometry(1.2, 1.2, 1.2), crateMat); c.position.set(p.x + (k ? 0.1 : 0), 0.6 + k * 1.2, p.z); c.rotation.y = k * 0.3; c.castShadow = c.receiveShadow = true; scene.add(c); if (k === n - 1 && n > 1) topCrates.push(c); }
      boxes.push({ x0: p.x - 0.7, x1: p.x + 0.7, z0: p.z - 0.7, z1: p.z + 0.7 });
    }
    if (ch === 'S') start = p; if (ch === 'T') term = p; if (ch === 'E') exitP = p; if (ch === 'V') vault = p; if (ch === 'K') cards.push(p); if (ch === 'G') guardStarts.push(p);
  }));
  // hanging lamps
  for (let k = 0; k < 6; k++) {
    const p = new THREE.Vector3(ox + (2 + (k % 3) * 6) * CELL, 6, oz + (3 + Math.floor(k / 3) * 6) * CELL);
    const l = new THREE.PointLight(alarm ? 0xff2030 : 0xffb070, alarm ? 14 : 18, 12); l.position.copy(p); scene.add(l);
    const shade = new THREE.Mesh(new THREE.ConeGeometry(0.4, 0.3, 16, 1, true), new THREE.MeshStandardMaterial({ color: 0x222, side: THREE.DoubleSide })); shade.position.copy(p); scene.add(shade);
    const bulb = new THREE.Mesh(new THREE.SphereGeometry(0.12, 10, 8), new THREE.MeshBasicMaterial({ color: alarm ? 0xff2030 : 0xffd9a0, toneMapped: false })); bulb.position.copy(p).y -= 0.1; scene.add(bulb);
    (scene.userData.lamps ||= []).push(l);
    const sh = lightShaft(alarm ? 0xff4050 : 0xffd2a0, { length: 6, radius: 2.4, strength: 0.07 }); sh.position.copy(p).y -= 0.15; scene.add(sh); shafts.push(sh);
  }
  const goalMat = new THREE.MeshBasicMaterial({ color: 0x00e5ff, transparent: true, opacity: 0.5, toneMapped: false });
  function beacon(p, color) {
    const g = new THREE.Group();
    const r = new THREE.Mesh(new THREE.RingGeometry(0.7, 0.85, 40), goalMat.clone()); r.material.color.set(color); r.rotation.x = -Math.PI / 2; r.position.y = 0.03; g.add(r);
    const col = new THREE.Mesh(new THREE.CylinderGeometry(0.75, 0.75, 6, 24, 1, true), new THREE.MeshBasicMaterial({ color, transparent: true, opacity: 0.08, side: THREE.DoubleSide, depthWrite: false, toneMapped: false })); col.position.y = 3; g.add(col);
    g.position.copy(p); scene.add(g); return g;
  }
  const bTerm = term && beacon(term, 0x00e5ff);
  if (term) { const pc = new THREE.Mesh(new RoundedBoxGeometry(1, 1.2, 0.6, 2, 0.05), new THREE.MeshStandardMaterial({ color: 0x15171d })); pc.position.set(term.x, 0.6, term.z - 0.6); scene.add(pc);
    const scr = new THREE.Mesh(new THREE.PlaneGeometry(0.8, 0.5), new THREE.MeshBasicMaterial({ color: 0x00ff9a, toneMapped: false })); scr.position.set(term.x, 0.95, term.z - 0.29); scene.add(scr); }
  const bExit = beacon(exitP || start, 0x7cff6a); bExit.visible = !!exitP;
  const bVault = vault && beacon(vault, 0xffd166); if (bVault) bVault.visible = false;
  const cardObjs = cards.map(p => { const c = new THREE.Mesh(new RoundedBoxGeometry(0.45, 0.04, 0.3, 2, 0.01), new THREE.MeshBasicMaterial({ color: 0xffd166, toneMapped: false })); c.position.set(p.x, 0.9, p.z); scene.add(c); return c; });
  if (exitP) { const truck = new THREE.Mesh(new RoundedBoxGeometry(2.0, 2.2, 3.6, 3, 0.15), new THREE.MeshStandardMaterial({ color: 0xd8d8de, roughness: 0.5, metalness: 0.4 })); truck.position.set(exitP.x + 0.2, 1.1, exitP.z - 1.6); truck.castShadow = true; scene.add(truck); }

  // actors
  const kai = makeActor('kai'); kai.root.position.copy(start); kai.root.rotation.y = Math.PI; scene.add(kai.root); loop(kai, 'crouch');
  const guards = guardStarts.map((p, n) => {
    const a = makeActor(n % 2 ? 'wasp' : 'bull'); a.root.position.copy(p); scene.add(a.root); loop(a, 'walk', 0.2, 0.8);
    // patrol: walk back and forth along the longer free axis
    const pts = [p.clone()]; const dirs = [[1, 0], [-1, 0], [0, 1], [0, -1]];
    let best = null, bl = 0;
    for (const [di, dj] of dirs) { let k = 1; while (k < 6) { const q = p.clone().add(new THREE.Vector3(di * k * CELL, 0, dj * k * CELL)); if (blocked(q.x, q.z, 0.6)) break; k++; } if (k - 1 > bl) { bl = k - 1; best = [di, dj]; } }
    if (best) pts.push(p.clone().add(new THREE.Vector3(best[0] * bl * CELL, 0, best[1] * bl * CELL)));
    const cone = new THREE.Mesh(new THREE.ConeGeometry(1, 1, 32, 1, true), new THREE.MeshBasicMaterial({ color: 0xffe9a0, transparent: true, opacity: 0.13, side: THREE.DoubleSide, depthWrite: false, toneMapped: false }));
    scene.add(cone);
    const spot = new THREE.SpotLight(0xfff0c0, 40, 10, 0.55, 0.5, 1.2); scene.add(spot, spot.target);
    const mark = new THREE.Mesh(new THREE.PlaneGeometry(0.5, 0.5), new THREE.MeshBasicMaterial({ map: canvasTex(64, 64, (g) => { g.clearRect(0, 0, 64, 64); g.font = '900 56px Arial'; g.textAlign = 'center'; g.fillStyle = '#ff3040'; g.fillText('!', 32, 52); }), transparent: true, toneMapped: false, depthTest: false }));
    mark.visible = false; scene.add(mark);
    return { a, pts, k: 1, yaw: 0, cone, spot, mark, sus: 0, state: 'patrol', wait: 0, look: null, speed: (alarm ? 1.9 : 1.15) * (n % 2 ? 1.15 : 1) };
  });
  const range = alarm ? 8.5 : 7, half = alarm ? 0.62 : 0.52;

  function blocked(x, z, r = 0.35) { return boxes.some(b => x > b.x0 - r && x < b.x1 + r && z > b.z0 - r && z < b.z1 + r); }
  function los(a, b) {   // segment vs boxes, sampled
    const steps = Math.ceil(a.distanceTo(b) / 0.3);
    for (let s = 1; s < steps; s++) { const t = s / steps; if (blocked(a.x + (b.x - a.x) * t, a.z + (b.z - a.z) * t, 0)) return false; }
    return true;
  }

  // input: drag joystick, tap to throw
  let joy = null, moveV = new THREE.Vector2(), pebbles = alarm ? 2 : 3;
  const pebbleObjs = [], fx = new Bursts(scene, 300);
  const vol = new SmokeVolumes(scene, 4), debris = new Debris(scene, 80);
  const dust = weather('dust', { count: 1800, box: [W * CELL, 6, H * CELL], center: new THREE.Vector3(0, 3, 0) }); scene.add(dust);
  let tt = 0;
  const ray = new THREE.Raycaster(), ndc = new THREE.Vector2(), plane = new THREE.Plane(new THREE.Vector3(0, 1, 0), 0), hitP = new THREE.Vector3();
  let t = 0, alive = true, done = false, caught = false, hold = 0, got = 0, maxSus = 0, timeLeft = alarm ? 75 : 0, spotted = 0;
  api.hint(tx('Тяни по экрану — идти · далеко — бег (шумно) · тап по полу — бросить камешек', "Ekranni torting — yurish · uzoq — yugurish (shovqin) · polga tap — tosh otish", 'Drag to move · long drag runs (noisy) · tap the floor to throw a pebble'), 6000);
  api.hp(1);

  function throwAt(x, y) {
    if (pebbles <= 0 || !alive || done) return;
    ndc.set((x / innerWidth) * 2 - 1, -(y / innerHeight) * 2 + 1); ray.setFromCamera(ndc, cam);
    if (!ray.ray.intersectPlane(plane, hitP)) return;
    if (hitP.distanceTo(kai.root.position) > 12) return;
    pebbles--; api.haptic('light');
    const target = hitP.clone();
    const peb = new THREE.Mesh(new THREE.SphereGeometry(0.08, 8, 6), new THREE.MeshStandardMaterial({ color: 0xcccccc })); peb.position.copy(kai.root.position).setY(1.4);
    scene.add(peb); pebbleObjs.push({ o: peb, from: peb.position.clone(), to: target, t: 0 });
  }
  function noiseAt(p, radius) {
    for (const g of guards) if (g.state !== 'alert' && g.a.root.position.distanceTo(p) < radius) { g.state = 'investigate'; g.look = p.clone(); g.wait = 2.5; g.mark.visible = true; g.mark.material.color?.set?.(0xffd166); }
  }
  function finish(stars) { if (done) return; done = true; loop(kai, 'idle'); once(kai, 'peace_sign', { speed: 1 }); setTimeout(() => api.win(stars, Math.round(1000 - maxSus * 500 + got * 100)), 900); }
  function fail(msg) { if (!alive) return; alive = false; caught = true; api.haptic('err'); api.hint(msg, 2500); once(kai, 'block', { from: 0.1, to: 0.45, hold: true }); setTimeout(() => api.over(got * 100), 1400); }

  return {
    scene, cam, bloom: { strength: 0.75, radius: 0.5, threshold: 0.84 },
    onDown(x, y) { joy = { x, y, t: performance.now() }; },
    onMove(x, y, dx, dy) { if (joy) moveV.set(dx, dy); },
    onUp() { joy = null; moveV.set(0, 0); },
    onTap(x, y) { throwAt(x, y); },
    onKey(k, down) { const v = { left: [-60, 0], right: [60, 0], up: [0, -60], down: [0, 60] }[k]; if (v) moveV.set(down ? v[0] : 0, down ? v[1] : 0); },
    onSwipe() {},
    update(dt) {
      t += dt;
      // ---- Kai: sneak / run
      const mag = moveV.length(), running = mag > 85;
      let mode = 'crouch';
      if (alive && !done && mag > 12) {
        const dir = new THREE.Vector3(moveV.x, 0, moveV.y).normalize();
        const sp = running ? 4.2 : 1.9;
        const p = kai.root.position, nx = p.x + dir.x * sp * dt, nz = p.z + dir.z * sp * dt;
        if (!blocked(nx, p.z)) p.x = nx; if (!blocked(p.x, nz)) p.z = nz;
        const yaw = Math.atan2(dir.x, dir.z); let dyaw = yaw - kai.root.rotation.y; dyaw = Math.atan2(Math.sin(dyaw), Math.cos(dyaw)); kai.root.rotation.y += dyaw * Math.min(1, dt * 12);
        mode = running ? 'run' : 'crouch_walk';
        if (running && Math.random() < dt * 6) noiseAt(p, 5.5);
      }
      if (!done && alive) loop(kai, mode, 0.2, mode === 'crouch_walk' ? 1.3 : 1);
      const kp = kai.root.position.clone(), kh = kp.clone().setY(mode === 'run' ? 1.4 : 0.9);

      // ---- guards
      maxSus = 0;
      for (const g of guards) {
        const p = g.a.root.position;
        let target = null, sp = g.speed;
        if (g.state === 'patrol') target = g.pts[g.k];
        else if (g.state === 'investigate') { target = g.look; sp = g.speed * 0.9; }
        else if (g.state === 'alert') { target = kp; sp = g.speed * 1.7; }
        let moving = false;
        if (target) {
          const d = target.clone().sub(p); d.y = 0; const dist = d.length();
          if (dist > 0.3) {
            d.normalize(); const nx = p.x + d.x * sp * dt, nz = p.z + d.z * sp * dt;
            if (!blocked(nx, p.z, 0.4)) p.x = nx; if (!blocked(p.x, nz, 0.4)) p.z = nz;
            const yaw = Math.atan2(d.x, d.z); let dyaw = yaw - g.yaw; dyaw = Math.atan2(Math.sin(dyaw), Math.cos(dyaw)); g.yaw += dyaw * Math.min(1, dt * 5); moving = true;
          } else if (g.state === 'patrol') { g.wait -= dt; if (g.wait <= 0) { g.k = (g.k + 1) % g.pts.length; g.wait = 1.2; } }
          else if (g.state === 'investigate') { g.wait -= dt; g.yaw += Math.sin(t * 2) * dt * 1.5; if (g.wait <= 0) { g.state = 'patrol'; g.mark.visible = false; } }
        }
        g.a.root.rotation.y = g.yaw;
        loop(g.a, moving ? (g.state === 'alert' ? 'run' : 'walk') : 'idle', 0.25, moving ? 0.9 : 1);
        // vision
        const fwd = new THREE.Vector3(Math.sin(g.yaw), 0, Math.cos(g.yaw));
        const to = kp.clone().sub(p); to.y = 0; const dist = to.length();
        const ang = dist > 0.01 ? Math.acos(Math.max(-1, Math.min(1, to.normalize().dot(fwd)))) : 0;
        const eye = p.clone().setY(1.6);
        const seen = alive && !done && dist < range && ang < half && los(eye, kh);
        if (seen) g.sus += dt * (1.4 + (range - dist) / range * 2.2) * (mode === 'run' ? 1.8 : mode === 'crouch' ? 0.7 : 1);
        else g.sus = Math.max(0, g.sus - dt * 0.5);
        if (dist < 1.1 && alive && !done) g.sus = 1;
        if (g.sus > 0.35 && g.state === 'patrol') { g.state = 'investigate'; g.look = kp.clone(); g.wait = 2; g.mark.visible = true; }
        if (g.sus >= 1 && alive && !done) { g.state = 'alert'; spotted++; fail(tx('Тебя заметили!', "Seni ko'rib qolishdi!", 'You were spotted!')); }
        maxSus = Math.max(maxSus, g.sus);
        // flashlight cone + spot
        g.cone.scale.set(Math.tan(half) * range, range, Math.tan(half) * range);
        g.cone.position.copy(p).add(fwd.clone().multiplyScalar(range / 2)).setY(0.9);
        g.cone.quaternion.setFromUnitVectors(new THREE.Vector3(0, -1, 0), fwd.clone().setY(-0.05).normalize());
        g.cone.material.color.setHSL(0.14 - Math.min(1, g.sus) * 0.14, 1, 0.65); g.cone.material.opacity = 0.06 + g.sus * 0.18;
        g.spot.position.copy(p).setY(1.6); g.spot.target.position.copy(p).add(fwd.clone().multiplyScalar(5));
        g.mark.position.copy(p).setY(2.5); g.mark.quaternion.copy(cam.quaternion);
        updateActor(g.a, dt);
      }
      api.bar2(maxSus, maxSus > 0.35 ? '?' : '');
      // pebbles
      for (let i = pebbleObjs.length - 1; i >= 0; i--) {
        const pb = pebbleObjs[i]; pb.t += dt * 1.6;
        const q = pb.from.clone().lerp(pb.to, Math.min(1, pb.t)); q.y += Math.sin(Math.min(1, pb.t) * Math.PI) * 2; pb.o.position.copy(q);
        if (pb.t >= 1) {
          fx.emit(pb.to.clone().setY(0.1), 14, 0xcfd6e0, 2, 1);
          // a pebble that lands on a crate stack knocks the top crate down: it smashes, louder than a pebble
          const hit = topCrates.find(c => c.visible && Math.hypot(c.position.x - pb.to.x, c.position.z - pb.to.z) < 1.3);
          if (hit) { debris.shatter(hit, { pieces: 10, force: 4, dir: new THREE.Vector3(0, 0.2, 0) }); vol.puff(hit.position.clone().setY(0.8), 2, { dur: 2, tint: 0x8a7a68, rise: 0.4 }); noiseAt(pb.to, 13); api.haptic('medium'); }
          else noiseAt(pb.to, 9);
          scene.remove(pb.o); pebbleObjs.splice(i, 1);
        }
      }
      api.ability(pebbles / 3, `🪨×${pebbles}`, null);

      // ---- objectives
      if (alive && !done) {
        if (type === 'infiltrate') {
          if (hold < 4) {
            const near = kp.distanceTo(term) < 1.3; hold = near ? hold + dt : Math.max(0, hold - dt * 0.5);
            api.objective(hold > 0 ? `${tx('Скачиваю данные', "Ma'lumot yuklanmoqda", 'Downloading')}: ${Math.floor(hold / 4 * 100)}%` : tx('Доберись до терминала в глубине склада', 'Ombor ichidagi terminalga yet', 'Reach the terminal at the back'), hold / 4);
            if (hold >= 4) { api.hint(tx('Данные у нас. Назад к выходу!', "Ma'lumot bizda. Chiqishga qayt!", 'Got the data. Back to the exit!'), 2200); bExit.position.copy(start); bExit.visible = true; bTerm.visible = false; api.haptic('medium'); }
          } else {
            api.objective(tx('Вернись к выходу', 'Chiqishga qayt', 'Get back to the exit'), 1);
            if (kp.distanceTo(start) < 1.2) finish(spotted === 0 && maxSus < 0.3 ? 3 : spotted === 0 ? 2 : 1);
          }
        } else if (type === 'keycards') {
          cardObjs.forEach((c, i) => { if (!c.visible) return; c.rotation.y += dt * 2; c.position.y = 0.9 + Math.sin(t * 3 + i) * 0.1; if (kp.distanceTo(c.position.clone().setY(0)) < 0.9) { c.visible = false; got++; api.haptic('medium'); fx.emit(c.position, 30, 0xffd166, 3); } });
          if (got >= 3 && bVault && !bVault.visible) { bVault.visible = true; api.hint(tx('Все ключ-карты! К сейфу.', 'Hamma kartalar! Seyfga.', 'All keycards! To the vault.'), 2200); }
          api.objective(got < 3 ? `${tx('Ключ-карты', 'Kalit-kartalar', 'Keycards')}: ${got}/3` : tx('Открой сейф', 'Seyfni och', 'Open the vault'), got / 3);
          if (got >= 3 && kp.distanceTo(vault) < 1.3) finish(spotted === 0 && maxSus < 0.3 ? 3 : 2);
        } else if (type === 'escape') {
          timeLeft -= dt;
          api.objective(`${tx('Беги к грузовику', 'Yuk mashinasiga yugur', 'Run to the truck')}: ${Math.max(0, Math.ceil(timeLeft))} ${tx('с', 's', 's')}`, 1 - timeLeft / 75);
          if (kp.distanceTo(exitP) < 1.6) finish(timeLeft > 30 ? 3 : timeLeft > 12 ? 2 : 1);
          if (timeLeft <= 0) fail(tx('Время вышло', 'Vaqt tugadi', 'Out of time'));
          for (const l of scene.userData.lamps) l.intensity = 8 + Math.max(0, Math.sin(t * 6)) * 14;
        }
      }
      updateActor(kai, dt);
      fx.update(dt); tt += dt; vol.update(dt, tt); debris.update(dt); dust.userData.tick(tt); for (const sh of shafts) sh.userData.tick(tt);
      // camera: tilted top-down following Kai
      const narrow = innerWidth / innerHeight < 0.8;
      cam.fov = narrow ? 58 : 48; cam.updateProjectionMatrix();
      const fz = Math.max(oz + 2, Math.min(-oz - 3, kp.z));   // keep the warehouse in frame near its edges
      const want = new THREE.Vector3(kp.x, narrow ? 15 : 13, fz + (narrow ? 6.5 : 6));
      cam.position.lerp(want, Math.min(1, dt * 4)); cam.lookAt(kp.x, 0.5, fz - 1.5);
      moon.position.set(kp.x - 8, 20, kp.z + 6); moon.target.position.copy(kp);
    },
    dispose() { scene.traverse(o => { o.geometry?.dispose?.(); }); },
  };
}
