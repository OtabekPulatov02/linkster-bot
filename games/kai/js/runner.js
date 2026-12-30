// Chapter 3 "Causeway Escape": Kai sprints along a neon causeway above a synthwave grid.
// Missions: collect (evidence tapes), hunter (dodge the drone's marked lasers), tower (reach Viper's TV tower).
// Swipe ← → lanes · ↑ jump · ↓ slide.  Three hits and the run is over.
import * as THREE from 'three';
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js';
import { envTex, makeSky, canvasTex, noise, windowsTex, shadowSun, Bursts } from './engine.js';
import { makeHero3D, updateHero3D } from './hero3d.js';
import { clone } from './props.js';
import { skyEnv, pbrify, building, terrain, forest, lightShaft, SmokeVolumes, weather, Debris, crispShadows, Q } from './fx.js';

const LANES = [-2, 0, 2];
const SEG = 24;

function makeTower() {
  // lattice TV tower with a glowing pod and a rotating beacon
  const g = new THREE.Group();
  const steel = new THREE.MeshStandardMaterial({ color: 0x3a3550, metalness: 0.8, roughness: 0.35, emissive: 0x200a30 });
  const neon = new THREE.MeshBasicMaterial({ color: 0xff2d8a, toneMapped: false });
  const H = 90;
  for (let k = 0; k < 4; k++) {
    const a = k * Math.PI / 2 + Math.PI / 4;
    const leg = new THREE.Mesh(new THREE.CylinderGeometry(0.5, 1.2, H, 8), steel);
    leg.position.set(Math.cos(a) * 5, H / 2, Math.sin(a) * 5); leg.rotation.set(Math.sin(a) * 0.06, 0, -Math.cos(a) * 0.06); g.add(leg);
  }
  for (let y = 6; y < H - 8; y += 7) {
    const w = 10 - (y / H) * 7;
    const ring = new THREE.Mesh(new THREE.TorusGeometry(w * 0.72, 0.18, 6, 4), y % 14 ? steel : neon);
    ring.rotation.x = Math.PI / 2; ring.rotation.z = Math.PI / 4; ring.position.y = y; g.add(ring);
  }
  const pod = new THREE.Mesh(new THREE.SphereGeometry(6, 32, 16), new THREE.MeshPhysicalMaterial({ color: 0x15122a, metalness: 0.7, roughness: 0.2, clearcoat: 1, emissive: 0x3a0a4a }));
  pod.scale.y = 0.55; pod.position.y = H - 10; g.add(pod);
  const band = new THREE.Mesh(new THREE.TorusGeometry(6.05, 0.25, 8, 64), new THREE.MeshBasicMaterial({ color: 0x00e5ff, toneMapped: false }));
  band.rotation.x = Math.PI / 2; band.position.y = H - 10; g.add(band);
  const mast = new THREE.Mesh(new THREE.CylinderGeometry(0.25, 0.5, 26, 8), steel); mast.position.y = H + 4; g.add(mast);
  const beacon = new THREE.Mesh(new THREE.SphereGeometry(1, 16, 12), new THREE.MeshBasicMaterial({ color: 0xff2040, toneMapped: false })); beacon.position.y = H + 17; g.add(beacon);
  g.userData.beacon = beacon; g.userData.band = band;
  return g;
}

export function create(api, M) {
  const L = api.LANG, tx = (ru, uz, en) => ({ ru, uz, en })[L];
  const type = M.type;
  const scene = new THREE.Scene();
  scene.fog = new THREE.Fog(0x1a0830, 30, 200);
  const sky = makeSky(0x070720, 0x6a1858, 0x12081c, new THREE.Vector3(0, 0.05, -1), 0xff6a5a, 0.03); scene.add(sky);
  scene.environment = skyEnv(sky); scene.environmentIntensity = 0.7;
  const cam = new THREE.PerspectiveCamera(64, innerWidth / innerHeight, 0.1, 2000);
  scene.add(new THREE.HemisphereLight(0xc08aff, 0x1a0a2a, 0.8));
  const key = crispShadows(shadowSun(0xffd0f0, 2.0, new THREE.Vector3(6, 16, 10), 14), 12); scene.add(key, key.target);

  // synthwave grid far below, scrolling
  const gridTex = canvasTex(512, 512, (g, w, h) => {
    g.fillStyle = '#0a0418'; g.fillRect(0, 0, w, h);
    g.strokeStyle = '#ff2d8a'; g.lineWidth = 5; g.shadowColor = '#ff2d8a'; g.shadowBlur = 12;
    for (let i = 0; i <= w; i += 64) { g.beginPath(); g.moveTo(i, 0); g.lineTo(i, h); g.stroke(); g.beginPath(); g.moveTo(0, i); g.lineTo(w, i); g.stroke(); }
  }, [40, 40]);
  const grid = new THREE.Mesh(new THREE.PlaneGeometry(1200, 1200), new THREE.MeshBasicMaterial({ map: gridTex, toneMapped: false, fog: true }));
  grid.rotation.x = -Math.PI / 2; grid.position.set(0, -38, -400); scene.add(grid);
  // retro sun
  const sunTex = canvasTex(512, 512, (g, w, h) => {
    const gr = g.createLinearGradient(0, 0, 0, h); gr.addColorStop(0, '#ffe066'); gr.addColorStop(0.55, '#ff6a3d'); gr.addColorStop(1, '#ff2d8a');
    g.fillStyle = gr; g.beginPath(); g.arc(w / 2, h / 2, w / 2 - 4, 0, Math.PI * 2); g.fill();
    g.globalCompositeOperation = 'destination-out'; for (let i = 0; i < 8; i++) g.fillRect(0, h * 0.55 + i * i * 4 + i * 14, w, 4 + i * 2);
  });
  const sunD = new THREE.Mesh(new THREE.CircleGeometry(80, 64), new THREE.MeshBasicMaterial({ map: sunTex, transparent: true, fog: false, toneMapped: false }));
  sunD.position.set(0, 20, -720); scene.add(sunD);
  // displaced synthwave mountains with a slope mask (snow only on flat high ground) and a neon grid at their feet
  const ter = terrain({ size: 1300, seg: 150, height: 120, seed: 3.7, rock: 0x2a1c40, grass: 0x3a1450, snow: 0xf0e6ff, snowLine: 0.5, glow: 0xff2d8a,
    clear: (x, z) => Math.min(1, Math.max(0, (Math.abs(x) - 70) / 120)) * Math.min(1, Math.max(0, (-z + 520) / 200) + 0.15), y: -40 });
  ter.position.z = -520; ter.material.fog = false; scene.add(ter);
  const pines = forest(ter, { count: 3000, area: 1200, minH: -30, maxH: 30, minSlope: 0.86, snowy: true, keep: (x) => Math.abs(x) > 90 });
  pines.position.z = -520; pines.traverse(o => { if (o.material) o.material.fog = false; }); scene.add(pines);

  // causeway segments
  const deckTex = canvasTex(256, 512, (g, w, h) => {
    noise(g, w, h, '#10111a', 0.14, 9000, 2);
    g.fillStyle = 'rgba(0,229,255,.2)'; for (const x of [w / 3, (2 * w) / 3]) g.fillRect(x - 2, 0, 4, h);
    g.strokeStyle = 'rgba(255,255,255,.05)'; g.lineWidth = 2; for (let y = 0; y < h; y += 64) { g.beginPath(); g.moveTo(0, y); g.lineTo(w, y); g.stroke(); }
  });
  const deckMat = pbrify(new THREE.MeshPhysicalMaterial({ map: deckTex, roughness: 0.5, metalness: 0.3, clearcoat: 0.4, clearcoatRoughness: 0.35 }), 'metal', [1, 3]);
  const edgeA = new THREE.MeshBasicMaterial({ color: 0x00e5ff, toneMapped: false }), edgeB = new THREE.MeshBasicMaterial({ color: 0xff2d8a, toneMapped: false });
  const pillarMat = new THREE.MeshStandardMaterial({ color: 0x1b1d26, roughness: 0.6, metalness: 0.5 });
  const segs = [];
  for (let i = 0; i < 9; i++) {
    const s = new THREE.Group();
    const deck = new THREE.Mesh(new RoundedBoxGeometry(7, 0.5, SEG, 3, 0.1), deckMat); deck.position.y = -0.25; deck.receiveShadow = true; s.add(deck);
    for (const x of [-3.5, 3.5]) { const e = new THREE.Mesh(new THREE.BoxGeometry(0.12, 0.12, SEG), x < 0 ? edgeA : edgeB); e.position.set(x, 0.02, 0); s.add(e); }
    const rail = new THREE.Mesh(new THREE.BoxGeometry(0.06, 0.06, SEG), edgeB); rail.position.set(-3.5, 0.9, 0); s.add(rail);
    const rail2 = rail.clone(); rail2.material = edgeA; rail2.position.x = 3.5; s.add(rail2);
    for (const z of [-SEG / 2 + 1, 0]) for (const x of [-3.5, 3.5]) { const post = new THREE.Mesh(new THREE.BoxGeometry(0.08, 0.9, 0.08), pillarMat); post.position.set(x, 0.45, z); s.add(post); }
    const p = new THREE.Mesh(new THREE.CylinderGeometry(0.9, 1.2, 40, 16), pillarMat); p.position.set(0, -20.5, 0); s.add(p);
    s.position.z = -i * SEG; scene.add(s); segs.push(s);
  }
  const props = [];
  const wins = [windowsTex(0.4, false), windowsTex(0.5), windowsTex(0.3, false)];
  for (let i = 0; i < Math.round(40 * Math.max(Q, 0.6)); i++) {
    const side = i % 2 ? 1 : -1, h = 30 + Math.random() * 80, w = 10 + Math.random() * 12;
    const tex = wins[i % 3].clone(); tex.needsUpdate = true;
    const b = building({ w, d: w, h, win: tex, neon: [0xff2d8a, 0x00e5ff, 0x8a5bff][i % 3] });   // procedural tower
    b.position.set(side * (28 + Math.random() * 40), -40, -i * 10); scene.add(b); props.push({ o: b, span: 400 });
  }
  for (let i = 0; i < 6; i++) {
    const r = new THREE.Mesh(new THREE.TorusGeometry(7, 0.12, 10, 80), i % 2 ? edgeA : edgeB);
    r.position.set(0, 3, -i * 60 - 30); scene.add(r); props.push({ o: r, span: 360 });
  }

  const hero = makeHero3D(); hero.root.rotation.y = Math.PI; scene.add(hero.root);
  const trail = new THREE.PointLight(0x00e5ff, 1.5, 4); scene.add(trail);
  const fx = new Bursts(scene, 700);
  const smoke = new SmokeVolumes(scene, 6), debris = new Debris(scene, 120);
  const rain = weather('rain', { count: 5000, box: [30, 22, 60], center: new THREE.Vector3(0, 8, -18), wind: [-2, 0] }); scene.add(rain);

  // obstacles
  const barMat = new THREE.MeshPhysicalMaterial({ color: 0xff2d8a, emissive: 0x6a0040, emissiveIntensity: 1, roughness: 0.3, clearcoat: 1 });
  const blockMat = new THREE.MeshPhysicalMaterial({ color: 0x2a2f45, metalness: 0.6, roughness: 0.35, clearcoat: 0.6 });
  const stripe = new THREE.MeshBasicMaterial({ color: 0xffd34d, toneMapped: false });
  const obs = [], tapes = [];
  function makeObstacle(kind, lane, z) {
    const g = new THREE.Group();
    if (kind === 'low') {
      const b = new THREE.Mesh(new RoundedBoxGeometry(1.8, 0.55, 0.35, 3, 0.08), barMat); b.position.y = 0.4; b.castShadow = true; g.add(b);
      for (const x of [-0.75, 0.75]) { const l = new THREE.Mesh(new THREE.BoxGeometry(0.1, 0.4, 0.1), blockMat); l.position.set(x, 0.12, 0); g.add(l); }
    } else if (kind === 'high') {
      const top = new THREE.Mesh(new RoundedBoxGeometry(1.9, 0.35, 0.35, 3, 0.08), barMat); top.position.y = 1.35; top.castShadow = true; g.add(top);
      for (const x of [-0.9, 0.9]) { const l = new THREE.Mesh(new THREE.BoxGeometry(0.14, 1.5, 0.14), blockMat); l.position.set(x, 0.75, 0); l.castShadow = true; g.add(l); }
    } else {
      // parked syndicate van / crate block: switch lanes
      const b = new THREE.Mesh(new RoundedBoxGeometry(1.8, 2.2, 3.2, 3, 0.15), blockMat); b.position.y = 1.1; b.castShadow = true; b.receiveShadow = true; g.add(b);
      const s = new THREE.Mesh(new THREE.BoxGeometry(1.82, 0.14, 3.22), stripe); s.position.y = 1.6; g.add(s);
    }
    g.position.set(LANES[lane], 0, z); scene.add(g);
    obs.push({ o: g, kind, lane });
  }
  function makeTape(lane, z, high) {
    const c = clone('cassette', { scale: 1.6 }); c.position.set(LANES[lane], high ? 2.3 : 1.0, z);
    const halo = new THREE.Mesh(new THREE.RingGeometry(0.45, 0.52, 32), new THREE.MeshBasicMaterial({ color: 0xffd166, transparent: true, opacity: 0.8, side: THREE.DoubleSide, toneMapped: false }));
    c.add(halo); scene.add(c); tapes.push(c);
  }

  // hunter drone and its marked lasers
  let hunter = null; const lasers = [];
  if (type === 'hunter' || type === 'tower') {
    hunter = clone('drone', { scale: 1.7 }); hunter.position.set(0, 6, -12); scene.add(hunter);
    hunter.add(new THREE.PointLight(0xff2040, 8, 8));
    // searchlight: a volumetric beam the drone sweeps over Kai
    var beam = lightShaft(0xff4a6a, { length: 9, radius: 1.8, strength: 0.4 }); scene.add(beam);
  }
  let tower = null;
  if (type === 'tower') { tower = makeTower(); tower.position.set(0, -40, -(M.dist + 40)); scene.add(tower); }

  let lane = 1, x = 0, y = 0, vy = 0, slide = 0, speed = 15, dist = 0, alive = true, done = false, spawnZ = 40, got = 0, shake = 0, hits = 0, inv = 0, t = 0, laserT = 4;
  const goalD = M.dist || 1500;
  api.hint(tx('← → полосы · ↑ прыжок · ↓ подкат', '← → qatorlar · ↑ sakrash · ↓ sirpanish', '← → lanes · ↑ jump · ↓ slide'), 4500);
  api.extra(`<small>${tx('Метры', 'Metr', 'Meters')}</small><b id="rm">0</b>`);
  api.hp(1);

  const act = (d) => {
    if (!alive || done) return;
    if (d === 'left' && lane > 0) { lane--; api.haptic('light'); }
    if (d === 'right' && lane < 2) { lane++; api.haptic('light'); }
    if (d === 'up' && y <= 0.001) { vy = 9.5; slide = 0; api.haptic('light'); }
    if (d === 'down') { if (y > 0.01) vy = -14; slide = 0.7; api.haptic('light'); }
  };
  function hurt() {
    if (inv > 0 || !alive || done) return;
    hits++; inv = 1.4; shake = 0.45; speed *= 0.7; api.haptic('heavy'); api.hp(1 - hits / 3);
    fx.emit(new THREE.Vector3(x, 1, 0), 90, 0xff2d8a, 8, 2);
    if (hits >= 3) { alive = false; api.hint(tx('Кая поймали', 'Kay ushlandi', 'Kai got caught'), 2500); setTimeout(() => api.over(dist + got * 25), 1100); }
  }
  function finish(stars) { if (done) return; done = true; api.win(stars, Math.floor(dist + got * 25 + stars * 150)); }

  return {
    scene, cam, bloom: { strength: 0.7, radius: 0.5, threshold: 0.86 },
    onSwipe: act,
    onTap(px) { act(px < innerWidth / 3 ? 'left' : px > (innerWidth * 2) / 3 ? 'right' : 'up'); },
    update(dt) {
      t += dt; inv = Math.max(0, inv - dt);
      const top = type === 'tower' ? 30 : 28;
      if (alive && !done) { speed = Math.min(top, speed + dt * 0.45); dist += speed * dt; api.score(dist + got * 25); }
      else speed = Math.max(0, speed - dt * 20);
      const mv = speed * dt;
      vy -= 26 * dt; y = Math.max(0, y + vy * dt); if (y === 0) vy = 0;
      slide = Math.max(0, slide - dt);
      x += (LANES[lane] - x) * Math.min(1, dt * 12);
      hero.root.position.set(x, y, 0); hero.root.rotation.z = (LANES[lane] - x) * -0.12;
      hero.root.visible = inv <= 0 || Math.floor(t * 14) % 2 === 0;
      updateHero3D(hero, dt, done ? 'win' : !alive ? 'idle' : y > 0.05 ? 'jump' : slide > 0 ? 'slide' : 'run', speed / 15);
      trail.position.set(x, 0.6 + y, 0.8);
      for (const s of segs) { s.position.z += mv; if (s.position.z > SEG * 1.5) s.position.z -= SEG * segs.length; }
      for (const p of props) { p.o.position.z += mv; if (p.o.position.z > 30) p.o.position.z -= p.span; }
      gridTex.offset.y += mv / 30;

      // spawn rows (denser in the tower run); tapes on free lanes in the collect mission
      spawnZ -= mv;
      if (alive && !done && spawnZ <= 0 && dist < goalD - 60) {
        spawnZ = Math.max(type === 'tower' ? 9 : 11, 22 - dist / 250);
        const free = Math.floor(Math.random() * 3);
        for (let l = 0; l < 3; l++) {
          if (l === free) { if (type === 'collect' || Math.random() < 0.35) { const high = Math.random() < 0.3; makeTape(l, -150, high); } }
          else if (Math.random() < (type === 'tower' ? 0.85 : 0.7)) makeObstacle(['low', 'high', 'block'][Math.floor(Math.random() * 3)], l, -150);
        }
      }
      for (let i = obs.length - 1; i >= 0; i--) {
        const o = obs[i]; o.o.position.z += mv; const z = o.o.position.z;
        const depth = o.kind === 'block' ? 1.9 : 0.7;
        if (alive && !done && Math.abs(z) < depth && Math.abs(o.o.position.x - x) < 1.1) {
          const cleared = (o.kind === 'low' && y > 0.7) || (o.kind === 'high' && slide > 0 && y < 0.3);
          if (!cleared && !o.hit) { o.hit = true; hurt(); debris.shatter(o.o, { pieces: o.kind === 'block' ? 16 : 9, force: 6, dir: new THREE.Vector3(0, 0.6, -1) });
            smoke.puff(new THREE.Vector3(o.o.position.x, 1, 0), 2.4, { hot: 0.6, dur: 1.6, drift: new THREE.Vector3(0, 0, speed * 0.8) }); }
        }
        if (z > 15) { scene.remove(o.o); obs.splice(i, 1); }
      }
      for (let i = tapes.length - 1; i >= 0; i--) {
        const c = tapes[i]; c.position.z += mv; c.rotation.y += dt * 2.5;
        if (alive && !done && Math.abs(c.position.z) < 0.9 && Math.abs(c.position.x - x) < 0.9 && Math.abs(c.position.y - (y + 1)) < 1.0) {
          fx.emit(c.position, 30, 0xffd166, 5); scene.remove(c); tapes.splice(i, 1); got++; api.coin(1); api.haptic('light'); continue;
        }
        if (c.position.z > 10) { scene.remove(c); tapes.splice(i, 1); }
      }
      // hunter: hovers behind, marks a lane, then fires down it
      if (hunter) {
        hunter.position.x += (x * 0.8 - hunter.position.x) * dt * 2; hunter.position.y = 5.5 + Math.sin(t * 2) * 0.5;
        hunter.position.z = -12 + Math.sin(t * 0.7) * 1.5; hunter.lookAt(x, 1, 0);
        hunter.userData.rotors.forEach((r, j) => r.rotation.y += dt * (40 + j));
        laserT -= dt;
        if (alive && !done && laserT <= 0 && dist < goalD - 40) {
          laserT = type === 'tower' ? 2.4 : 3.2;
          const ln = Math.random() < 0.6 ? lane : Math.floor(Math.random() * 3);
          const mark = new THREE.Mesh(new THREE.PlaneGeometry(1.7, 40), new THREE.MeshBasicMaterial({ color: 0xff2040, transparent: true, opacity: 0.35, toneMapped: false }));
          mark.rotation.x = -Math.PI / 2; mark.position.set(LANES[ln], 0.03, -14); scene.add(mark);
          lasers.push({ mark, lane: ln, t: 1.1, fired: false });
        }
        for (let i = lasers.length - 1; i >= 0; i--) {
          const l = lasers[i]; l.t -= dt;
          l.mark.material.opacity = l.t > 0 ? 0.25 + Math.sin(t * 30) * 0.15 : 0.9;
          if (l.t <= 0 && !l.fired) {
            l.fired = true; l.mark.scale.x = 0.5; l.mark.material.color.set(0xff6a8a);
            fx.emit(new THREE.Vector3(LANES[l.lane], 0.5, -2), 50, 0xff2040, 7, 2); api.haptic('medium');
            if (Math.abs(x - LANES[l.lane]) < 1.0) hurt();
            smoke.puff(new THREE.Vector3(LANES[l.lane], 0.6, -3), 2, { hot: 1, dur: 1.4, drift: new THREE.Vector3(0, 0, speed * 0.8) });
          }
          if (l.t < -0.35) { scene.remove(l.mark); lasers.splice(i, 1); }
        }
      }
      if (hunter && beam) {   // beam hangs from the drone and tilts toward Kai
        beam.position.copy(hunter.position); beam.lookAt(x, 0, 0); beam.rotateX(-Math.PI / 2); beam.scale.y = hunter.position.distanceTo(new THREE.Vector3(x, 0, 0)) / 9;
        beam.userData.tick(t);
      }
      if (tower) { tower.position.z += mv; tower.userData.beacon.visible = Math.sin(t * 5) > 0; tower.userData.band.rotation.z += dt; }

      // objectives
      const rm = document.getElementById('rm'); if (rm) rm.textContent = Math.floor(dist);
      if (type === 'collect') {
        api.objective(`${tx('Кассеты', 'Kassetalar', 'Tapes')}: ${got}/${M.need} · ${Math.max(0, Math.ceil(goalD - dist))} ${tx('м', 'm', 'm')}`, got / M.need);
        if (alive && !done && dist >= goalD) {
          if (got >= M.need) finish(got >= 14 ? (hits === 0 ? 3 : 2) : 1);
          else { alive = false; api.hint(tx('Мало кассет', 'Kassetalar kam', 'Not enough tapes'), 2500); setTimeout(() => api.over(dist + got * 25), 900); }
        }
      } else {
        api.objective(`${type === 'tower' ? tx('До башни', 'Minoragacha', 'To the tower') : tx('Оторвись', 'Qutul', 'Break away')}: ${Math.max(0, Math.ceil(goalD - dist))} ${tx('м', 'm', 'm')}`, dist / goalD);
        if (alive && !done && dist >= goalD) finish(hits === 0 ? 3 : hits <= 1 ? 2 : 1);
      }

      fx.update(dt); smoke.update(dt, t); debris.update(dt, speed); rain.userData.tick(t);
      shake = Math.max(0, shake - dt);
      const narrow = innerWidth / innerHeight < 0.8;
      cam.fov = (narrow ? 70 : 62) + (speed - 15) * 0.25; cam.updateProjectionMatrix();
      cam.position.set(x * 0.6 + (Math.random() - 0.5) * shake, 3.1 + y * 0.35, narrow ? 7.2 : 6.4);
      cam.lookAt(x * 0.7, 1.2, -8);
      key.position.set(x + 6, 16, 10); key.target.position.set(x, 0, -2);
    },
    dispose() { scene.traverse(o => { o.geometry?.dispose?.(); }); },
  };
}
