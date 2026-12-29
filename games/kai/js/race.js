// Night Racing: Kai drives an open-top coupe down an endless city highway at dusk. Swipe / arrows switch
// lanes; traffic gets denser and faster; collect glowing coins.
import * as THREE from 'three';
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js';
import { envTex, makeSky, canvasTex, noise, windowsTex, shadowSun, Bursts } from './engine.js';
import { makeHero3D, updateHero3D } from './hero3d.js';

const LANES = [-3.4, 0, 3.4];
const rb = (w, h, d, r) => new RoundedBoxGeometry(w, h, d, 5, r);

function makeCar(color, withHero) {
  const g = new THREE.Group();
  const paint = new THREE.MeshPhysicalMaterial({ color, metalness: 0.55, roughness: 0.3, clearcoat: 1, clearcoatRoughness: 0.06 });
  const black = new THREE.MeshStandardMaterial({ color: 0x0d0f14, roughness: 0.5, metalness: 0.3 });
  const chrome = new THREE.MeshStandardMaterial({ color: 0xd9dee6, roughness: 0.15, metalness: 1 });
  const glass = new THREE.MeshPhysicalMaterial({ color: 0x0b1118, roughness: 0.05, metalness: 0.1, clearcoat: 1, transparent: true, opacity: 0.55 });
  const add = (m, x, y, z) => { m.position.set(x, y, z); m.castShadow = true; m.receiveShadow = true; g.add(m); return m; };
  add(new THREE.Mesh(rb(2.0, 0.5, 4.3, 0.22), paint), 0, 0.55, 0);                 // body
  add(new THREE.Mesh(rb(1.9, 0.22, 1.5, 0.1), paint), 0, 0.86, -1.25);             // hood bulge
  add(new THREE.Mesh(rb(1.92, 0.24, 1.0, 0.1), paint), 0, 0.86, 1.55);             // rear deck
  add(new THREE.Mesh(rb(2.04, 0.16, 4.2, 0.07), black), 0, 0.33, 0);               // skirt
  add(new THREE.Mesh(rb(1.6, 0.42, 0.06, 0.03), glass), 0, 1.08, -0.5).rotation.x = -0.5;   // windscreen
  if (withHero) {
    add(new THREE.Mesh(rb(1.5, 0.12, 1.4, 0.05), black), 0, 0.82, 0.45);            // cockpit floor
    add(new THREE.Mesh(rb(0.55, 0.55, 0.14, 0.06), black), -0.4, 1.05, 0.95).rotation.x = -0.15; // seats
    add(new THREE.Mesh(rb(0.55, 0.55, 0.14, 0.06), black), 0.4, 1.05, 0.95).rotation.x = -0.15;
    const wheel = add(new THREE.Mesh(new THREE.TorusGeometry(0.17, 0.03, 8, 24), black), -0.4, 1.05, 0.05);
    wheel.rotation.x = -0.9;
  } else {
    add(new THREE.Mesh(rb(1.65, 0.5, 1.9, 0.18), paint), 0, 1.0, 0.3);             // closed roof for traffic
    add(new THREE.Mesh(rb(1.67, 0.32, 1.7, 0.08), glass), 0, 1.02, 0.3);
  }
  // lights
  const head = new THREE.MeshStandardMaterial({ color: 0xffffff, emissive: 0xfff4dd, emissiveIntensity: 3 });
  const tail = new THREE.MeshStandardMaterial({ color: 0x330000, emissive: 0xff1a2a, emissiveIntensity: 2 });
  for (const s of [-1, 1]) {
    add(new THREE.Mesh(rb(0.42, 0.1, 0.06, 0.03), head), s * 0.66, 0.64, -2.15);
    add(new THREE.Mesh(rb(0.5, 0.09, 0.06, 0.03), tail), s * 0.6, 0.66, 2.15);
  }
  add(new THREE.Mesh(rb(0.9, 0.06, 0.06, 0.02), chrome), 0, 0.42, 2.17);
  // wheels with rims
  const tire = new THREE.MeshStandardMaterial({ color: 0x111111, roughness: 0.85 });
  const wheels = [];
  for (const [x, z] of [[-0.95, -1.35], [0.95, -1.35], [-0.95, 1.35], [0.95, 1.35]]) {
    const w = new THREE.Group(); w.position.set(x, 0.38, z); g.add(w);
    const t = new THREE.Mesh(new THREE.CylinderGeometry(0.38, 0.38, 0.3, 28), tire); t.rotation.z = Math.PI / 2; t.castShadow = true; w.add(t);
    const r = new THREE.Mesh(new THREE.CylinderGeometry(0.25, 0.25, 0.31, 12), chrome); r.rotation.z = Math.PI / 2; w.add(r);
    wheels.push(w);
  }
  g.userData.wheels = wheels;
  return g;
}

export function create(api) {
  const { T } = api;
  const scene = new THREE.Scene();
  scene.environment = envTex; scene.environmentIntensity = 0.5;
  const fogC = new THREE.Color(0x3a2032);
  scene.fog = new THREE.Fog(fogC, 30, 220);
  scene.add(makeSky(0x0d1533, 0xb8583a, 0x22142a, new THREE.Vector3(0, 0.05, -1), 0xd88a50, 0.012));
  const cam = new THREE.PerspectiveCamera(62, innerWidth / innerHeight, 0.1, 2000);

  scene.add(new THREE.HemisphereLight(0xffb48a, 0x22183a, 0.9));
  const sun = shadowSun(0xffc49a, 2.2, new THREE.Vector3(-14, 20, -30), 18); scene.add(sun, sun.target);

  // road with asphalt texture and lane marks, scrolled by texture offset
  const roadTex = canvasTex(512, 1024, (g, w, h) => {
    noise(g, w, h, '#24252b', 0.16, 26000, 2);
    g.fillStyle = 'rgba(255,255,255,.9)';
    for (const x of [w * 0.33, w * 0.67]) for (let y = 0; y < h; y += 128) g.fillRect(x - 5, y, 10, 64);
    g.fillStyle = '#f5c242'; g.fillRect(14, 0, 9, h); g.fillRect(w - 23, 0, 9, h);
  }, [1, 30]);
  const road = new THREE.Mesh(new THREE.PlaneGeometry(11.5, 600), new THREE.MeshStandardMaterial({ map: roadTex, roughness: 0.78, metalness: 0.05 }));
  road.rotation.x = -Math.PI / 2; road.position.z = -260; road.receiveShadow = true; scene.add(road);
  const sideTex = canvasTex(256, 256, (g, w, h) => noise(g, w, h, '#1a1d22', 0.2, 6000, 2), [20, 120]);
  const sides = new THREE.Mesh(new THREE.PlaneGeometry(220, 600), new THREE.MeshStandardMaterial({ map: sideTex, roughness: 0.95 }));
  sides.rotation.x = -Math.PI / 2; sides.position.set(0, -0.02, -260); sides.receiveShadow = true; scene.add(sides);
  // barriers
  const barrierMat = new THREE.MeshStandardMaterial({ color: 0xb9bfca, roughness: 0.35, metalness: 0.8 });
  for (const s of [-1, 1]) { const b = new THREE.Mesh(new THREE.BoxGeometry(0.25, 0.6, 600), barrierMat); b.position.set(s * 6.1, 0.3, -260); b.castShadow = true; scene.add(b); }

  // recycled scenery: street lamps, buildings
  const props = [];
  const lampMat = new THREE.MeshStandardMaterial({ color: 0x2b2f38, roughness: 0.4, metalness: 0.8 });
  const bulbMat = new THREE.MeshStandardMaterial({ color: 0xffffff, emissive: 0xffc58a, emissiveIntensity: 2.5 });
  for (let i = 0; i < 16; i++) {
    for (const s of [-1, 1]) {
      const lamp = new THREE.Group();
      const pole = new THREE.Mesh(new THREE.CylinderGeometry(0.08, 0.12, 7, 10), lampMat); pole.position.y = 3.5; pole.castShadow = true; lamp.add(pole);
      const arm = new THREE.Mesh(new THREE.BoxGeometry(1.6, 0.1, 0.12), lampMat); arm.position.set(-s * 0.8, 7, 0); lamp.add(arm);
      const bulb = new THREE.Mesh(new THREE.BoxGeometry(0.7, 0.08, 0.3), bulbMat); bulb.position.set(-s * 1.4, 6.92, 0); lamp.add(bulb);
      lamp.position.set(s * 6.8, 0, -i * 30); scene.add(lamp); props.push({ o: lamp, span: 480 });
    }
  }
  const winTexs = [windowsTex(0.5), windowsTex(0.35), windowsTex(0.6, false)];
  for (let i = 0; i < 26; i++) {
    for (const s of [-1, 1]) {
      const h = 14 + Math.random() * 48, w = 8 + Math.random() * 8, d = 8 + Math.random() * 10;
      const tex = winTexs[i % 3].clone(); tex.needsUpdate = true; tex.repeat.set(w / 14, h / 22);
      const mat = new THREE.MeshStandardMaterial({ color: 0x2c3040, roughness: 0.55, metalness: 0.35, emissive: 0xffffff, emissiveMap: tex, emissiveIntensity: 0.8, map: tex });
      const b = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), mat);
      b.position.set(s * (18 + Math.random() * 14), h / 2, -i * 19 - Math.random() * 8); scene.add(b); props.push({ o: b, span: 494 });
      if (Math.random() < 0.4) {  // rooftop beacon
        const r = new THREE.Mesh(new THREE.SphereGeometry(0.4, 10, 8), new THREE.MeshBasicMaterial({ color: 0xff2a3a }));
        r.position.y = h / 2 + 0.6; b.add(r);
      }
    }
  }

  // player
  const car = makeCar(0xff5a14, true); scene.add(car);
  const hero = makeHero3D(); hero.root.scale.setScalar(0.9); hero.root.position.set(-0.4, -0.02, 0.95); hero.root.rotation.y = Math.PI; car.add(hero.root);
  const headL = new THREE.SpotLight(0xfff1dd, 120, 60, 0.45, 0.5, 1.4); headL.position.set(0, 1, -2); headL.target.position.set(0, 0, -25);
  car.add(headL, headL.target);
  const glow = new THREE.PointLight(0xff3a2a, 1.2, 4); glow.position.set(0, 0.3, 2.6); car.add(glow);

  // traffic + coins
  const traffic = [], colors = [0x2d6cdf, 0xe8e8ee, 0x1b1d22, 0xc4182c, 0x2fa36b, 0x9aa3b3, 0xf2c230];
  const coinGeo = new THREE.TorusGeometry(0.45, 0.13, 12, 28), coinMat = new THREE.MeshStandardMaterial({ color: 0xffd34d, emissive: 0xffa800, emissiveIntensity: 1.6, metalness: 1, roughness: 0.25 });
  const coins = [];
  const fx = new Bursts(scene, 400);

  let lane = 1, x = 0, speed = 32, dist = 0, alive = true, spawnT = 0, coinT = 1.5, shake = 0, got = 0;
  api.hint(T === undefined ? '' : ({ ru: '← Свайп или стрелки — смена полосы →', uz: "← Svayp yoki strelkalar — qatorni almashtirish →", en: '← Swipe or arrows to change lanes →' })[api.LANG]);
  api.extra(`<small>km/h</small><b id="kmh">0</b>`);

  function spawnCar() {
    const l = Math.floor(Math.random() * 3);
    if (traffic.some(t => t.lane === l && t.o.position.z < -150)) return;
    const c = makeCar(colors[Math.floor(Math.random() * colors.length)], false);
    c.position.set(LANES[l], 0, -230); scene.add(c);
    traffic.push({ o: c, lane: l, v: 14 + Math.random() * 10 });
  }
  function spawnCoins() {
    const l = Math.floor(Math.random() * 3);
    for (let i = 0; i < 5; i++) { const m = new THREE.Mesh(coinGeo, coinMat); m.position.set(LANES[l], 1.1, -200 - i * 5); scene.add(m); coins.push(m); }
  }
  for (let i = 0; i < 4; i++) { spawnCar(); traffic[traffic.length - 1] && (traffic[traffic.length - 1].o.position.z = -60 - i * 45); }

  const move = (d) => { if (!alive) return; const n = Math.max(0, Math.min(2, lane + d)); if (n !== lane) { lane = n; api.haptic('light'); } };
  let steerHold = 0;

  return {
    scene, cam, bloom: { strength: 0.55, radius: 0.45, threshold: 0.92 },
    onSwipe(d) { if (d === 'left') move(-1); if (d === 'right') move(1); },
    onTap(px) { move(px < innerWidth / 2 ? -1 : 1); },
    update(dt, ended) {
      if (alive) {
        speed = Math.min(80, speed + dt * 0.9);
        dist += speed * dt;
        api.score(dist / 5);
        const k = document.getElementById('kmh'); if (k) k.textContent = Math.round(speed * 3.2);
      } else speed = Math.max(0, speed - dt * 40);
      const move = speed * dt;
      roadTex.offset.y += move / 20; sideTex.offset.y += move / 5;
      // player position + body roll
      const tx = LANES[lane]; const dx = tx - x; x += dx * Math.min(1, dt * 8);
      car.position.x = x; car.rotation.z = -dx * 0.05; car.rotation.y = -dx * 0.04;
      car.position.y = Math.sin(dist * 0.6) * 0.012;
      for (const w of car.userData.wheels) w.children.forEach(c => { c.rotation.x -= move / 0.38; });
      // scenery recycle
      for (const p of props) { p.o.position.z += move; if (p.o.position.z > 20) p.o.position.z -= p.span; }
      // traffic
      spawnT -= dt; if (alive && spawnT <= 0) { spawnCar(); spawnT = Math.max(0.45, 1.4 - dist / 4000); }
      coinT -= dt; if (alive && coinT <= 0) { spawnCoins(); coinT = 3 + Math.random() * 2; }
      for (let i = traffic.length - 1; i >= 0; i--) {
        const t = traffic[i];
        t.o.position.z += move - t.v * dt;
        for (const w of t.o.userData.wheels) w.children.forEach(c => { c.rotation.x -= t.v * dt / 0.38; });
        if (alive && Math.abs(t.o.position.x - x) < 1.7 && Math.abs(t.o.position.z) < 4.1) {
          alive = false; shake = 0.6; fx.emit(new THREE.Vector3(x, 1, -1.5), 140, 0xffa040, 10, 3); api.haptic('heavy');
          setTimeout(() => api.over(dist / 5 + got * 10), 900);
        }
        if (t.o.position.z > 25) { scene.remove(t.o); traffic.splice(i, 1); }
      }
      for (let i = coins.length - 1; i >= 0; i--) {
        const c = coins[i]; c.position.z += move; c.rotation.y += dt * 4;
        if (alive && Math.abs(c.position.x - x) < 1.4 && Math.abs(c.position.z) < 2) {
          fx.emit(c.position, 18, 0xffd34d, 4); scene.remove(c); coins.splice(i, 1); got++; api.coin(1); api.haptic('light'); continue;
        }
        if (c.position.z > 15) { scene.remove(c); coins.splice(i, 1); }
      }
      fx.update(dt);
      updateHero3D(hero, dt, 'drive');
      // chase camera
      shake = Math.max(0, shake - dt);
      const narrow = innerWidth / innerHeight < 0.8;
      cam.fov = (narrow ? 70 : 60) + (speed - 32) * 0.12; cam.updateProjectionMatrix();
      cam.position.set(x * 0.75 + (Math.random() - 0.5) * shake, narrow ? 3.4 : 3.0, narrow ? 8.6 : 7.5);
      cam.lookAt(x * 0.85, 1.1, -10);
      sun.position.set(x - 14, 20, -30); sun.target.position.set(x, 0, -8);
    },
    dispose() { scene.traverse(o => { o.geometry?.dispose?.(); }); },
  };
}
