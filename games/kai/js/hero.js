// KAI — the one hero of every world. Built from primitives with PBR materials, rigged with pivots so each
// game can pose and animate him (idle, run, jump, drive, aim, punch).
import * as THREE from 'three';
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js';

const M = {
  skin: () => new THREE.MeshStandardMaterial({ color: 0xc58b68, roughness: 0.58 }),
  jacket: () => new THREE.MeshPhysicalMaterial({ color: 0xff6a1a, roughness: 0.42, clearcoat: 0.5, clearcoatRoughness: 0.45, sheen: 0.4, sheenColor: 0xffb27a }),
  jacketDark: () => new THREE.MeshStandardMaterial({ color: 0x23262f, roughness: 0.55 }),
  pants: () => new THREE.MeshStandardMaterial({ color: 0x2a3142, roughness: 0.82 }),
  shoe: () => new THREE.MeshPhysicalMaterial({ color: 0xd9dce3, roughness: 0.5, clearcoat: 0.2 }),
  sole: () => new THREE.MeshStandardMaterial({ color: 0xff6a1a, roughness: 0.6 }),
  hair: () => new THREE.MeshStandardMaterial({ color: 0x15161b, roughness: 0.7 }),
  glove: () => new THREE.MeshStandardMaterial({ color: 0x1c1f27, roughness: 0.6 }),
  visor: () => new THREE.MeshPhysicalMaterial({ color: 0x0a2a33, emissive: 0x00d4ff, emissiveIntensity: 1.2, roughness: 0.08, metalness: 0.2, clearcoat: 1 }),
  metal: () => new THREE.MeshStandardMaterial({ color: 0xb8c0cc, roughness: 0.28, metalness: 0.9 }),
  eye: () => new THREE.MeshStandardMaterial({ color: 0x0b0c10, roughness: 0.2 }),
};

function mesh(geo, mat, x = 0, y = 0, z = 0) {
  const m = new THREE.Mesh(geo, mat);
  m.position.set(x, y, z);
  m.castShadow = true; m.receiveShadow = true;
  return m;
}
const cap = (r, l) => new THREE.CapsuleGeometry(r, l, 6, 14);
const rbox = (w, h, d, r = 0.04) => new RoundedBoxGeometry(w, h, d, 4, r);

export function makeHero() {
  const mat = Object.fromEntries(Object.entries(M).map(([k, f]) => [k, f()]));
  const root = new THREE.Group();
  const body = new THREE.Group();      // everything above the hips moves with the bob
  root.add(body);

  // hips + belt
  const hips = new THREE.Group(); hips.position.y = 0.98; body.add(hips);
  hips.add(mesh(rbox(0.42, 0.2, 0.26, 0.08), mat.pants, 0, 0, 0));
  hips.add(mesh(rbox(0.44, 0.05, 0.28, 0.02), mat.jacketDark, 0, 0.09, 0));
  hips.add(mesh(rbox(0.07, 0.05, 0.03, 0.01), mat.metal, 0, 0.09, 0.145));

  // torso (pivot at waist)
  const torso = new THREE.Group(); torso.position.y = 0.1; hips.add(torso);
  torso.add(mesh(rbox(0.5, 0.56, 0.3, 0.13), mat.jacket, 0, 0.3, 0));
  torso.add(mesh(rbox(0.16, 0.5, 0.02, 0.01), mat.jacketDark, 0, 0.3, 0.15));      // zip strip
  torso.add(mesh(rbox(0.46, 0.1, 0.32, 0.05), mat.jacketDark, 0, 0.05, 0));        // hem
  const collar = mesh(new THREE.TorusGeometry(0.12, 0.045, 10, 24), mat.jacketDark, 0, 0.6, 0);
  collar.rotation.x = Math.PI / 2; torso.add(collar);
  // backpack
  torso.add(mesh(rbox(0.36, 0.42, 0.16, 0.07), mat.jacketDark, 0, 0.32, -0.22));
  torso.add(mesh(rbox(0.22, 0.025, 0.02, 0.008), mat.visor, 0, 0.46, -0.305));          // glowing strip

  // head (pivot at neck)
  const head = new THREE.Group(); head.position.y = 0.64; torso.add(head);
  head.add(mesh(new THREE.CylinderGeometry(0.06, 0.07, 0.1, 14), mat.skin, 0, 0.03, 0));
  const skull = mesh(new THREE.SphereGeometry(0.165, 32, 24), mat.skin, 0, 0.2, 0.01);
  skull.scale.set(0.95, 1.08, 1); head.add(skull);
  head.add(mesh(new THREE.SphereGeometry(0.025, 12, 10), mat.skin, -0.16, 0.19, 0.0));  // ears
  head.add(mesh(new THREE.SphereGeometry(0.025, 12, 10), mat.skin, 0.16, 0.19, 0.0));
  for (const s of [-1, 1]) head.add(mesh(new THREE.SphereGeometry(0.018, 10, 8), mat.eye, s * 0.058, 0.205, 0.152));
  head.add(mesh(rbox(0.05, 0.012, 0.01, 0.004), mat.eye, 0, 0.13, 0.158));              // mouth line
  // hair: cap + swept spikes
  const hairCap = mesh(new THREE.SphereGeometry(0.172, 28, 16, 0, Math.PI * 2, 0, Math.PI * 0.55), mat.hair, 0, 0.215, -0.005);
  hairCap.scale.set(1, 1.1, 1.04); head.add(hairCap);
  for (let i = 0; i < 7; i++) {
    const sp = mesh(new THREE.ConeGeometry(0.05, 0.16, 8), mat.hair, -0.12 + i * 0.04, 0.33 - Math.abs(i - 3) * 0.008, 0.02 - Math.abs(i - 3) * 0.012);
    sp.rotation.set(-1.1, 0, (i - 3) * 0.12); head.add(sp);
  }
  // goggles on the forehead: the signature glow
  const band = mesh(new THREE.TorusGeometry(0.172, 0.014, 8, 40), mat.jacketDark, 0, 0.27, 0);
  band.rotation.x = Math.PI / 2 - 0.25; head.add(band);
  for (const s of [-1, 1]) {
    const g = mesh(rbox(0.1, 0.06, 0.04, 0.02), mat.visor, s * 0.06, 0.29, 0.14);
    g.rotation.x = -0.3; head.add(g);
  }

  // arms: shoulder -> elbow -> hand
  const arm = (s) => {
    const sh = new THREE.Group(); sh.position.set(s * 0.31, 0.52, 0); torso.add(sh);
    sh.add(mesh(new THREE.SphereGeometry(0.09, 16, 12), mat.jacket, 0, 0, 0));
    sh.add(mesh(cap(0.072, 0.2), mat.jacket, 0, -0.16, 0));
    const el = new THREE.Group(); el.position.y = -0.32; sh.add(el);
    el.add(mesh(cap(0.062, 0.2), mat.jacket, 0, -0.14, 0));
    el.add(mesh(new THREE.CylinderGeometry(0.068, 0.068, 0.05, 14), mat.jacketDark, 0, -0.27, 0));
    const hand = mesh(rbox(0.09, 0.1, 0.07, 0.035), mat.glove, 0, -0.34, 0.01);
    el.add(hand);
    return { sh, el, hand };
  };
  const L = arm(-1), R = arm(1);

  // legs: hip -> knee -> foot
  const leg = (s) => {
    const hp = new THREE.Group(); hp.position.set(s * 0.11, -0.04, 0); hips.add(hp);
    hp.add(mesh(cap(0.088, 0.28), mat.pants, 0, -0.2, 0));
    const kn = new THREE.Group(); kn.position.y = -0.42; hp.add(kn);
    kn.add(mesh(cap(0.075, 0.28), mat.pants, 0, -0.19, 0));
    const ft = new THREE.Group(); ft.position.y = -0.42; kn.add(ft);
    ft.add(mesh(rbox(0.13, 0.1, 0.27, 0.045), mat.shoe, 0, 0.0, 0.05));
    ft.add(mesh(rbox(0.135, 0.035, 0.28, 0.015), mat.sole, 0, -0.06, 0.05));
    return { hp, kn, ft };
  };
  const LL = leg(-1), RL = leg(1);

  root.traverse(o => { if (o.isMesh) o.castShadow = true; });
  return { root, body, hips, torso, head, L, R, LL, RL, mat, pose: 'idle', t: 0, recoil: 0 };
}

const lerp = (a, b, k) => a + (b - a) * k;
function setRot(o, x, y, z, k) { o.rotation.x = lerp(o.rotation.x, x, k); o.rotation.y = lerp(o.rotation.y, y, k); o.rotation.z = lerp(o.rotation.z, z, k); }

// pose: 'idle' | 'run' | 'jump' | 'drive' | 'aim' | 'wave'
export function animateHero(h, dt, pose = h.pose, speed = 1) {
  h.t += dt * speed;
  const t = h.t, k = Math.min(1, dt * 12);
  h.recoil = Math.max(0, h.recoil - dt * 6);
  let bob = 0;
  if (pose === 'run') {
    const w = t * 11, s = Math.sin(w), c = Math.cos(w);
    setRot(h.LL.hp, s * 0.85, 0, 0, k); setRot(h.RL.hp, -s * 0.85, 0, 0, k);
    setRot(h.LL.kn, Math.max(0, -c) * 1.3 + 0.15, 0, 0, k); setRot(h.RL.kn, Math.max(0, c) * 1.3 + 0.15, 0, 0, k);
    setRot(h.LL.ft, -0.2, 0, 0, k); setRot(h.RL.ft, -0.2, 0, 0, k);
    setRot(h.L.sh, -s * 0.9, 0, 0.12, k); setRot(h.R.sh, s * 0.9, 0, -0.12, k);
    setRot(h.L.el, -1.2, 0, 0, k); setRot(h.R.el, -1.2, 0, 0, k);
    setRot(h.torso, 0.18, s * 0.12, 0, k); setRot(h.head, -0.12, -s * 0.08, 0, k);
    bob = Math.abs(Math.cos(w)) * 0.07;
  } else if (pose === 'jump') {
    setRot(h.LL.hp, -1.0, 0, 0, k); setRot(h.RL.hp, 0.4, 0, 0, k);
    setRot(h.LL.kn, 1.5, 0, 0, k); setRot(h.RL.kn, 0.6, 0, 0, k);
    setRot(h.L.sh, -2.4, 0, 0.3, k); setRot(h.R.sh, -2.2, 0, -0.3, k);
    setRot(h.L.el, -0.4, 0, 0, k); setRot(h.R.el, -0.4, 0, 0, k);
    setRot(h.torso, 0.1, 0, 0, k); setRot(h.head, 0, 0, 0, k);
  } else if (pose === 'drive') {
    setRot(h.LL.hp, -1.45, 0, -0.08, k); setRot(h.RL.hp, -1.45, 0, 0.08, k);
    setRot(h.LL.kn, 1.35, 0, 0, k); setRot(h.RL.kn, 1.35, 0, 0, k);
    setRot(h.L.sh, -1.05, 0, 0.18, k); setRot(h.R.sh, -1.05, 0, -0.18, k);
    setRot(h.L.el, -0.55, 0, 0, k); setRot(h.R.el, -0.55, 0, 0, k);
    setRot(h.torso, -0.12, 0, 0, k); setRot(h.head, 0.05, Math.sin(t * 0.7) * 0.15, 0, k);
  } else if (pose === 'aim') {
    const r = h.recoil;
    setRot(h.LL.hp, 0.25, 0, -0.06, k); setRot(h.RL.hp, -0.3, 0, 0.06, k);
    setRot(h.LL.kn, 0.25, 0, 0, k); setRot(h.RL.kn, 0.35, 0, 0, k);
    setRot(h.R.sh, -1.5 + r * 0.5, 0.1, -0.05, 0.5); setRot(h.R.el, -0.08 - r * 0.6, 0, 0, 0.5);
    setRot(h.L.sh, -1.25, 0.6, 0.1, k); setRot(h.L.el, -0.6, 0, 0, k);
    setRot(h.torso, 0.05 - r * 0.1, -0.15, 0, k); setRot(h.head, 0, 0.12, 0, k);
    bob = Math.sin(t * 2) * 0.008;
  } else if (pose === 'wave') {
    setRot(h.LL.hp, 0, 0, -0.04, k); setRot(h.RL.hp, 0, 0, 0.04, k);
    setRot(h.LL.kn, 0.05, 0, 0, k); setRot(h.RL.kn, 0.05, 0, 0, k);
    setRot(h.R.sh, -2.6, 0, -0.35 + Math.sin(t * 7) * 0.25, k); setRot(h.R.el, -0.5, 0, 0, k);
    setRot(h.L.sh, 0.05, 0, 0.12, k); setRot(h.L.el, -0.25, 0, 0, k);
    setRot(h.torso, 0, 0, 0.03, k); setRot(h.head, -0.08, -0.1, 0.06, k);
    bob = Math.sin(t * 2.2) * 0.01;
  } else { // idle: breathing, weight shift, look around
    const b = Math.sin(t * 2.1);
    setRot(h.LL.hp, 0, 0, -0.05, k); setRot(h.RL.hp, 0.02, 0, 0.05, k);
    setRot(h.LL.kn, 0.04, 0, 0, k); setRot(h.RL.kn, 0.08, 0, 0, k);
    setRot(h.LL.ft, 0, 0, 0, k); setRot(h.RL.ft, 0, 0, 0, k);
    setRot(h.L.sh, 0.06 + b * 0.03, 0, 0.13, k); setRot(h.R.sh, 0.06 - b * 0.03, 0, -0.13, k);
    setRot(h.L.el, -0.25, 0, 0, k); setRot(h.R.el, -0.25, 0, 0, k);
    setRot(h.torso, b * 0.02, Math.sin(t * 0.5) * 0.05, 0, k); setRot(h.head, -0.04, Math.sin(t * 0.37) * 0.35, 0, k);
    bob = b * 0.008;
  }
  h.body.position.y = lerp(h.body.position.y, bob, k);
}
