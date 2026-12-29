// Neon Run: Kai sprints along an elevated neon causeway. Swipe left/right to change lanes, up to jump
// over barriers, down to slide under gates; collect energy orbs.
import * as THREE from 'three';
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js';
import { envTex, makeSky, canvasTex, noise, windowsTex, shadowSun, Bursts } from './engine.js';
import { makeHero, animateHero } from './hero.js';

const LANES = [-2, 0, 2];
const SEG = 24;

export function create(api) {
  const L = api.LANG;
  const scene = new THREE.Scene();
  scene.environment = envTex; scene.environmentIntensity = 0.45;
  scene.fog = new THREE.Fog(0x160c30, 25, 160);
  scene.add(makeSky(0x070720, 0x4a1858, 0x12081c, new THREE.Vector3(0, 0.08, -1), 0xc8508e, 0.015));
  const cam = new THREE.PerspectiveCamera(64, innerWidth / innerHeight, 0.1, 2000);
  scene.add(new THREE.HemisphereLight(0xc08aff, 0x1a0a2a, 0.8));
  const key = shadowSun(0xffd0f0, 2.0, new THREE.Vector3(6, 16, 10), 14); scene.add(key, key.target);

  // track segments: glossy deck with glowing edges, supported by pillars
  const deckTex = canvasTex(256, 512, (g, w, h) => {
    noise(g, w, h, '#1b1d2a', 0.14, 9000, 2);
    g.fillStyle = 'rgba(0,229,255,.18)'; for (const x of [w / 3, (2 * w) / 3]) g.fillRect(x - 2, 0, 4, h);
    g.strokeStyle = 'rgba(255,255,255,.05)'; g.lineWidth = 2; for (let y = 0; y < h; y += 64) { g.beginPath(); g.moveTo(0, y); g.lineTo(w, y); g.stroke(); }
  });
  const deckMat = new THREE.MeshPhysicalMaterial({ map: deckTex, roughness: 0.45, metalness: 0.35, clearcoat: 0.4, clearcoatRoughness: 0.35 });
  const edgeA = new THREE.MeshBasicMaterial({ color: 0x00e5ff }), edgeB = new THREE.MeshBasicMaterial({ color: 0xff3dbb });
  const pillarMat = new THREE.MeshStandardMaterial({ color: 0x1b1d26, roughness: 0.6, metalness: 0.5 });
  const segs = [];
  for (let i = 0; i < 9; i++) {
    const s = new THREE.Group();
    const deck = new THREE.Mesh(new RoundedBoxGeometry(7, 0.5, SEG, 3, 0.1), deckMat); deck.position.y = -0.25; deck.receiveShadow = true; s.add(deck);
    for (const x of [-3.5, 3.5]) { const e = new THREE.Mesh(new THREE.BoxGeometry(0.12, 0.12, SEG), x < 0 ? edgeA : edgeB); e.position.set(x, 0.02, 0); s.add(e); }
    const p = new THREE.Mesh(new THREE.CylinderGeometry(0.9, 1.2, 40, 16), pillarMat); p.position.set(0, -20.5, 0); s.add(p);
    s.position.z = -i * SEG; scene.add(s); segs.push(s);
  }
  // skyline and floating neon rings
  const props = [];
  const wins = [windowsTex(0.4, false), windowsTex(0.5), windowsTex(0.3, false)];
  for (let i = 0; i < 40; i++) {
    const side = i % 2 ? 1 : -1, h = 30 + Math.random() * 80, w = 10 + Math.random() * 12;
    const tex = wins[i % 3].clone(); tex.needsUpdate = true; tex.repeat.set(w / 14, h / 22);
    const b = new THREE.Mesh(new THREE.BoxGeometry(w, h, w), new THREE.MeshStandardMaterial({ color: 0x151827, map: tex, emissive: 0xffffff, emissiveMap: tex, emissiveIntensity: 0.75, roughness: 0.5 }));
    b.position.set(side * (26 + Math.random() * 40), h / 2 - 40, -i * 10); scene.add(b); props.push({ o: b, span: 400 });
  }
  for (let i = 0; i < 6; i++) {
    const r = new THREE.Mesh(new THREE.TorusGeometry(7, 0.12, 10, 80), i % 2 ? edgeA : edgeB);
    r.position.set(0, 3, -i * 60 - 30); scene.add(r); props.push({ o: r, span: 360 });
  }

  const hero = makeHero(); hero.root.rotation.y = Math.PI; scene.add(hero.root);
  const trail = new THREE.PointLight(0x00e5ff, 1.2, 4); scene.add(trail);
  const fx = new Bursts(scene, 500);

  // obstacles: low barrier (jump), high gate (slide), block (switch lane); orbs
  const barMat = new THREE.MeshPhysicalMaterial({ color: 0xff3dbb, emissive: 0x6a0040, emissiveIntensity: 1, roughness: 0.3, clearcoat: 1 });
  const blockMat = new THREE.MeshPhysicalMaterial({ color: 0x2a2f45, metalness: 0.6, roughness: 0.35, clearcoat: 0.6 });
  const stripe = new THREE.MeshBasicMaterial({ color: 0xffd34d });
  const orbMat = new THREE.MeshStandardMaterial({ color: 0x9ff6ff, emissive: 0x00e5ff, emissiveIntensity: 2.5, roughness: 0.2 });
  const orbGeo = new THREE.IcosahedronGeometry(0.28, 1);
  const obs = [], orbs = [];
  function makeObstacle(type, lane) {
    const g = new THREE.Group();
    if (type === 'low') {
      const b = new THREE.Mesh(new RoundedBoxGeometry(1.8, 0.55, 0.35, 3, 0.08), barMat); b.position.y = 0.4; b.castShadow = true; g.add(b);
      for (const x of [-0.75, 0.75]) { const l = new THREE.Mesh(new THREE.BoxGeometry(0.1, 0.4, 0.1), blockMat); l.position.set(x, 0.12, 0); g.add(l); }
    } else if (type === 'high') {
      const top = new THREE.Mesh(new RoundedBoxGeometry(1.9, 0.35, 0.35, 3, 0.08), barMat); top.position.y = 1.35; top.castShadow = true; g.add(top);
      for (const x of [-0.9, 0.9]) { const l = new THREE.Mesh(new THREE.BoxGeometry(0.14, 1.5, 0.14), blockMat); l.position.set(x, 0.75, 0); l.castShadow = true; g.add(l); }
    } else {
      const b = new THREE.Mesh(new RoundedBoxGeometry(1.8, 2.4, 1.8, 3, 0.12), blockMat); b.position.y = 1.2; b.castShadow = true; b.receiveShadow = true; g.add(b);
      const s = new THREE.Mesh(new THREE.BoxGeometry(1.82, 0.14, 1.82), stripe); s.position.y = 1.9; g.add(s);
    }
    g.position.set(LANES[lane], 0, -150); scene.add(g);
    obs.push({ o: g, type, lane });
  }

  let lane = 1, x = 0, y = 0, vy = 0, slide = 0, speed = 15, dist = 0, alive = true, spawnZ = 40, got = 0, shake = 0;
  api.hint({ ru: '← → полосы · ↑ прыжок · ↓ подкат', uz: '← → qatorlar · ↑ sakrash · ↓ sirpanish', en: '← → lanes · ↑ jump · ↓ slide' }[L], 4500);
  api.extra(`<small>${{ ru: 'Орбы', uz: 'Orblar', en: 'Orbs' }[L]}</small><b id="orbs">0</b>`);

  const act = (d) => {
    if (!alive) return;
    if (d === 'left' && lane > 0) { lane--; api.haptic('light'); }
    if (d === 'right' && lane < 2) { lane++; api.haptic('light'); }
    if (d === 'up' && y <= 0.001) { vy = 9.5; slide = 0; api.haptic('light'); }
    if (d === 'down') { if (y > 0.01) vy = -14; slide = 0.7; api.haptic('light'); }
  };

  return {
    scene, cam, bloom: { strength: 0.6, radius: 0.5, threshold: 0.9 },
    onSwipe: act,
    onTap(px) { act(px < innerWidth / 3 ? 'left' : px > (innerWidth * 2) / 3 ? 'right' : 'up'); },
    update(dt) {
      if (alive) { speed = Math.min(34, speed + dt * 0.35); dist += speed * dt; api.score(dist + got * 25); }
      const mv = alive ? speed * dt : 0;
      // physics
      vy -= 26 * dt; y = Math.max(0, y + vy * dt); if (y === 0) vy = 0;
      slide = Math.max(0, slide - dt);
      x += (LANES[lane] - x) * Math.min(1, dt * 12);
      hero.root.position.set(x, y, 0);
      hero.root.scale.y = slide > 0 && y === 0 ? 0.62 : 1;
      hero.root.rotation.z = (LANES[lane] - x) * -0.12;
      animateHero(hero, dt, !alive ? 'idle' : y > 0.05 ? 'jump' : 'run', speed / 15);
      trail.position.set(x, 0.6 + y, 0.8);
      // world scroll
      for (const s of segs) { s.position.z += mv; if (s.position.z > SEG * 1.5) s.position.z -= SEG * segs.length; }
      for (const p of props) { p.o.position.z += mv; if (p.o.position.z > 30) p.o.position.z -= p.span; }
      // spawn pattern rows
      spawnZ -= mv;
      if (alive && spawnZ <= 0) {
        spawnZ = Math.max(11, 22 - dist / 250);
        const free = Math.floor(Math.random() * 3);
        for (let l = 0; l < 3; l++) {
          if (l === free) {
            if (Math.random() < 0.7) for (let k = 0; k < 4; k++) { const o = new THREE.Mesh(orbGeo, orbMat); o.position.set(LANES[l], 1, -150 - k * 2.6); scene.add(o); orbs.push(o); }
          } else if (Math.random() < 0.75) makeObstacle(['low', 'high', 'block'][Math.floor(Math.random() * 3)], l);
        }
      }
      for (let i = obs.length - 1; i >= 0; i--) {
        const o = obs[i]; o.o.position.z += mv;
        const z = o.o.position.z;
        if (alive && Math.abs(z) < 0.7 && Math.abs(o.o.position.x - x) < 1.1) {
          const cleared = (o.type === 'low' && y > 0.7) || (o.type === 'high' && slide > 0 && y < 0.3);
          if (!cleared) {
            alive = false; shake = 0.5; api.haptic('heavy');
            fx.emit(new THREE.Vector3(x, 1, 0), 120, 0xff3dbb, 9, 2);
            setTimeout(() => api.over(dist + got * 25), 1000);
          }
        }
        if (z > 15) { scene.remove(o.o); obs.splice(i, 1); }
      }
      for (let i = orbs.length - 1; i >= 0; i--) {
        const o = orbs[i]; o.position.z += mv; o.rotation.y += dt * 3; o.position.y = 1 + Math.sin(performance.now() / 300 + i) * 0.15;
        if (alive && Math.abs(o.position.z) < 0.9 && Math.abs(o.position.x - x) < 0.9 && Math.abs(o.position.y - (y + 1)) < 1.2) {
          fx.emit(o.position, 16, 0x00e5ff, 4); scene.remove(o); orbs.splice(i, 1); got++; api.coin(1);
          const e = document.getElementById('orbs'); if (e) e.textContent = got;
          continue;
        }
        if (o.position.z > 10) { scene.remove(o); orbs.splice(i, 1); }
      }
      fx.update(dt);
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
