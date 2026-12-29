// Drone Strike: Kai holds a rooftop arena at night. Tap a drone (or near it) to fire; waves grow.
import * as THREE from 'three';
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js';
import { envTex, makeSky, canvasTex, noise, windowsTex, shadowSun, Bursts } from './engine.js';
import { makeHero3D, updateHero3D } from './hero3d.js';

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
  const ws = hero.bones.RightHand.getWorldScale(new THREE.Vector3());   // the rig is scaled; undo it for the gun
  g.scale.set(1 / ws.x, 1 / ws.y, 1 / ws.z);
  hero.bones.RightHand.add(g);   // orientation is set every frame to point where Kai aims
  return g;
}

function makeDrone() {
  const g = new THREE.Group();
  const shell = new THREE.MeshPhysicalMaterial({ color: 0x1b1e26, metalness: 0.8, roughness: 0.28, clearcoat: 1 });
  const red = new THREE.MeshStandardMaterial({ color: 0x300004, emissive: 0xff1f3d, emissiveIntensity: 4 });
  const core = new THREE.Mesh(new THREE.SphereGeometry(0.5, 28, 20), shell); core.scale.y = 0.6; core.castShadow = true; g.add(core);
  const eye = new THREE.Mesh(new THREE.TorusGeometry(0.22, 0.05, 10, 28), red); eye.position.z = 0.42; g.add(eye);
  const pupil = new THREE.Mesh(new THREE.SphereGeometry(0.1, 14, 10), red); pupil.position.z = 0.44; g.add(pupil);
  const rotors = [];
  for (const [x, z] of [[-0.7, -0.5], [0.7, -0.5], [-0.7, 0.5], [0.7, 0.5]]) {
    const arm = new THREE.Mesh(new THREE.BoxGeometry(0.08, 0.06, 0.9), shell); arm.position.set(x / 2, 0.02, z / 2); arm.lookAt(x, 0.02, z); g.add(arm);
    const r = new THREE.Mesh(new THREE.CylinderGeometry(0.32, 0.32, 0.015, 24), new THREE.MeshStandardMaterial({ color: 0x8fa0b5, transparent: true, opacity: 0.35, metalness: 0.5, roughness: 0.3 }));
    r.position.set(x, 0.12, z); g.add(r); rotors.push(r);
    const led = new THREE.Mesh(new THREE.SphereGeometry(0.04, 8, 6), red); led.position.set(x, -0.04, z); g.add(led);
  }
  g.userData.rotors = rotors;
  return g;
}

export function create(api) {
  const L = api.LANG;
  const scene = new THREE.Scene();
  scene.environment = envTex; scene.environmentIntensity = 0.3;
  scene.fog = new THREE.FogExp2(0x0b1022, 0.018);
  scene.add(makeSky(0x04060e, 0x121a33, 0x050608, new THREE.Vector3(-0.5, 0.35, -1), 0x8ea4d8, 0.006));
  const cam = new THREE.PerspectiveCamera(55, innerWidth / innerHeight, 0.1, 2000);

  scene.add(new THREE.HemisphereLight(0x5f7dff, 0x120a0a, 0.45));
  const moon = shadowSun(0xb8c8ff, 1.6, new THREE.Vector3(-10, 18, 8), 14); scene.add(moon, moon.target);
  const warm = new THREE.PointLight(0xff7a2a, 30, 18); warm.position.set(4, 3, 2); scene.add(warm);

  // rooftop: concrete slab, grid lines, low walls, vents, cityscape below
  const roofTex = canvasTex(512, 512, (g, w, h) => {
    noise(g, w, h, '#3a3d45', 0.22, 30000, 2);
    g.strokeStyle = 'rgba(0,0,0,.35)'; g.lineWidth = 3;
    for (let i = 0; i <= w; i += 128) { g.beginPath(); g.moveTo(i, 0); g.lineTo(i, h); g.stroke(); g.beginPath(); g.moveTo(0, i); g.lineTo(w, i); g.stroke(); }
  }, [8, 8]);
  const roof = new THREE.Mesh(new THREE.PlaneGeometry(40, 40), new THREE.MeshStandardMaterial({ map: roofTex, roughness: 0.85 }));
  roof.rotation.x = -Math.PI / 2; roof.receiveShadow = true; scene.add(roof);
  const pad = new THREE.Mesh(new THREE.RingGeometry(1.6, 1.75, 64), new THREE.MeshBasicMaterial({ color: 0x00e5ff }));
  pad.rotation.x = -Math.PI / 2; pad.position.y = 0.01; scene.add(pad);
  const wallMat = new THREE.MeshStandardMaterial({ color: 0x4a4e58, roughness: 0.8 });
  for (const [x, z, w, d] of [[0, -20, 40, 0.6], [-20, 0, 0.6, 40], [20, 0, 0.6, 40]]) {
    const wl = new THREE.Mesh(new THREE.BoxGeometry(w, 1.1, d), wallMat); wl.position.set(x, 0.55, z); wl.castShadow = wl.receiveShadow = true; scene.add(wl);
  }
  const ventMat = new THREE.MeshStandardMaterial({ color: 0x8d939e, metalness: 0.85, roughness: 0.35 });
  for (const [x, z] of [[-7, -6], [6, -9], [-10, -14], [9, -3], [-4, -16]]) {
    const v = new THREE.Mesh(new RoundedBoxGeometry(2, 1.6, 2, 3, 0.1), ventMat); v.position.set(x, 0.8, z); v.castShadow = v.receiveShadow = true; scene.add(v);
    const fan = new THREE.Mesh(new THREE.CylinderGeometry(0.7, 0.7, 0.1, 24), new THREE.MeshStandardMaterial({ color: 0x23262d, metalness: 0.6 })); fan.position.set(x, 1.65, z); scene.add(fan);
  }
  // antenna with blinking light
  const ant = new THREE.Mesh(new THREE.CylinderGeometry(0.05, 0.08, 9, 8), ventMat); ant.position.set(12, 4.5, -14); scene.add(ant);
  const blink = new THREE.Mesh(new THREE.SphereGeometry(0.18, 10, 8), new THREE.MeshBasicMaterial({ color: 0xff2030 })); blink.position.set(12, 9.1, -14); scene.add(blink);
  // city around
  const wins = [windowsTex(0.45), windowsTex(0.3), windowsTex(0.55, false)];
  for (let i = 0; i < 70; i++) {
    const a = Math.random() * Math.PI * 2, r = 45 + Math.random() * 90, h = 20 + Math.random() * 70, w = 8 + Math.random() * 10;
    const tex = wins[i % 3].clone(); tex.needsUpdate = true; tex.repeat.set(w / 14, h / 22);
    const b = new THREE.Mesh(new THREE.BoxGeometry(w, h, w), new THREE.MeshStandardMaterial({ color: 0x1c2030, map: tex, emissive: 0xffffff, emissiveMap: tex, emissiveIntensity: 0.7, roughness: 0.6 }));
    b.position.set(Math.cos(a) * r, h / 2 - 30, Math.sin(a) * r - 20); scene.add(b);
  }

  const hero = makeHero3D(); hero.root.rotation.y = Math.PI; scene.add(hero.root);
  const gun = makeBlaster(hero);
  const fx = new Bursts(scene, 900);
  const flash = new THREE.PointLight(0x00e5ff, 0, 8); scene.add(flash);
  const boom = new THREE.PointLight(0xff8a3a, 0, 22); scene.add(boom);

  const drones = [], bolts = [];
  const boltGeo = new THREE.CapsuleGeometry(0.06, 0.9, 4, 8), boltMat = new THREE.MeshBasicMaterial({ color: 0x9ff6ff });
  const enemyBoltMat = new THREE.MeshBasicMaterial({ color: 0xff3d55 });
  let hp = 1, score = 0, wave = 0, toSpawn = 0, spawnT = 0, alive = true, aimYaw = Math.PI, waveT = 1.2, shake = 0;
  api.hp(1); api.extra(`<small>${{ ru: 'Волна', uz: "To'lqin", en: 'Wave' }[L]}</small><b id="wave">1</b>`);
  api.hint({ ru: 'Нажимай на дронов, чтобы стрелять', uz: 'Otish uchun dronlarga bosing', en: 'Tap the drones to shoot' }[L]);

  const ray = new THREE.Raycaster(), ndc = new THREE.Vector2(), tmp = new THREE.Vector3();
  const muzzle = () => gun.localToWorld(new THREE.Vector3(0, 0.01, 0.5));

  function spawnDrone() {
    const d = makeDrone(); d.scale.setScalar(1.35);
    const a = (Math.random() - 0.5) * 1.6, r = 20 + Math.random() * 5;
    d.position.set(Math.sin(a) * r, 2.5 + Math.random() * 4.5, -Math.cos(a) * r);
    scene.add(d);
    drones.push({ o: d, hp: wave > 3 && Math.random() < 0.3 ? 2 : 1, v: 2.4 + wave * 0.35 + Math.random(), wob: Math.random() * 6, shootT: 2 + Math.random() * 3 });
  }
  function nextWave() { wave++; toSpawn = 3 + wave * 2; const w = document.getElementById('wave'); if (w) w.textContent = wave; }

  function fireAt(target) {
    if (!alive) return;
    const from = muzzle();
    const dir = target.clone().sub(from).normalize();
    aimYaw = Math.atan2(dir.x, dir.z);
    const b = new THREE.Mesh(boltGeo, boltMat); b.position.copy(from); b.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), dir);
    scene.add(b); bolts.push({ o: b, dir, life: 1.2, enemy: false });
    hero.recoil = 1; flash.position.copy(from); flash.intensity = 25; api.haptic('light');
  }

  function explode(p) {
    fx.emit(p, 90, 0xff8a3a, 9, 1); fx.emit(p, 40, 0xfff0c0, 4, 1);
    boom.position.copy(p); boom.intensity = 160; shake = Math.max(shake, 0.15); api.haptic('medium');
  }

  nextWave();
  return {
    scene, cam, bloom: { strength: 0.7, radius: 0.5, threshold: 0.88 },
    onTap(px, py) {
      if (!alive) return;
      ndc.set((px / innerWidth) * 2 - 1, -(py / innerHeight) * 2 + 1);
      ray.setFromCamera(ndc, cam);
      // aim assist: nearest drone to the tap ray
      let best = null, bd = 2.2;
      for (const d of drones) { const dd = ray.ray.distanceToPoint(d.o.position); if (dd < bd) { bd = dd; best = d; } }
      fireAt(best ? best.o.position.clone() : ray.ray.at(30, tmp).clone());
    },
    update(dt) {
      const k = Math.min(1, dt * 10);
      let dy = aimYaw - hero.root.rotation.y; dy = Math.atan2(Math.sin(dy), Math.cos(dy));
      hero.root.rotation.y += dy * k;
      updateHero3D(hero, dt, alive ? 'aim' : 'idle');
      // blaster: in the hand, barrel along Kai's facing direction
      hero.root.updateWorldMatrix(true, true);
      const hq = hero.bones.RightHand.getWorldQuaternion(new THREE.Quaternion());
      const want = new THREE.Quaternion().setFromEuler(new THREE.Euler(0, hero.root.rotation.y, 0));
      gun.quaternion.copy(hq.invert().multiply(want));
      waveT -= dt;
      if (alive && toSpawn > 0 && waveT <= 0) { spawnT -= dt; if (spawnT <= 0) { spawnDrone(); toSpawn--; spawnT = Math.max(0.35, 1.1 - wave * 0.08); } }
      if (alive && toSpawn === 0 && drones.length === 0) { nextWave(); waveT = 1.5; api.hint(`${{ ru: 'Волна', uz: "To'lqin", en: 'Wave' }[L]} ${wave}`, 1400); }
      const heroPos = new THREE.Vector3(0, 1.4, 0);
      for (let i = drones.length - 1; i >= 0; i--) {
        const d = drones[i];
        d.wob += dt;
        const to = heroPos.clone().sub(d.o.position); const dist = to.length();
        if (dist > 7) d.o.position.addScaledVector(to.normalize(), d.v * dt);
        d.o.position.y += Math.sin(d.wob * 2.3) * dt * 0.6;
        d.o.position.x += Math.cos(d.wob * 1.7) * dt * 0.8;
        d.o.lookAt(0, 1.4, 0);
        d.o.userData.rotors.forEach((r, j) => r.rotation.y += dt * (40 + j));
        d.shootT -= dt;
        if (alive && d.shootT <= 0 && dist < 26) {   // drones shoot back
          d.shootT = 2.2 + Math.random() * 2.5 - Math.min(1.2, wave * 0.1);
          const from = d.o.position.clone(); const dir = heroPos.clone().add(new THREE.Vector3((Math.random() - 0.5) * 1.2, (Math.random() - 0.5) * 0.8, 0)).sub(from).normalize();
          const b = new THREE.Mesh(boltGeo, enemyBoltMat); b.position.copy(from); b.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), dir);
          scene.add(b); bolts.push({ o: b, dir, life: 4, enemy: true, sp: 14 + wave });
        }
      }
      for (let i = bolts.length - 1; i >= 0; i--) {
        const b = bolts[i]; b.life -= dt;
        b.o.position.addScaledVector(b.dir, (b.enemy ? b.sp : 60) * dt);
        let hit = false;
        if (!b.enemy) {
          for (let j = drones.length - 1; j >= 0; j--) {
            const d = drones[j];
            if (d.o.position.distanceTo(b.o.position) < 1.0) {
              hit = true; d.hp--; fx.emit(b.o.position, 14, 0x9ff6ff, 5);
              if (d.hp <= 0) { explode(d.o.position.clone()); scene.remove(d.o); drones.splice(j, 1); score += 100 + wave * 10; api.score(score); api.coin(1); }
              break;
            }
          }
        } else if (alive && b.o.position.distanceTo(heroPos) < 0.9) {
          hit = true; hp -= 0.12; api.hp(hp); shake = 0.3; fx.emit(b.o.position, 20, 0xff3d55, 4); api.haptic('heavy');
          if (hp <= 0) { alive = false; explode(heroPos.clone()); setTimeout(() => api.over(score), 1100); }
        }
        if (hit || b.life <= 0) { scene.remove(b.o); bolts.splice(i, 1); }
      }
      flash.intensity *= Math.pow(0.0005, dt); boom.intensity *= Math.pow(0.002, dt);
      blink.visible = Math.sin(performance.now() / 300) > 0;
      fx.update(dt);
      shake = Math.max(0, shake - dt);
      const narrow = innerWidth / innerHeight < 0.8;
      cam.fov = narrow ? 66 : 55; cam.updateProjectionMatrix();
      const s = () => (Math.random() - 0.5) * shake;
      cam.position.set(0.9 + s(), (narrow ? 3.0 : 2.6) + s(), narrow ? 6.2 : 5.2);
      cam.lookAt(0, 2.2, -10);
    },
    dispose() { scene.traverse(o => { o.geometry?.dispose?.(); }); },
  };
}
