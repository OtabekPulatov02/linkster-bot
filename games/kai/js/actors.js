// Animated characters on the shared game-engine skeleton: Kai and the syndicate (Bull, Wasp, Razor).
// Every character plays Kai's Moveset clips; the pelvis translation is scaled to each body's height.
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js';
import * as SkeletonUtils from 'three/addons/utils/SkeletonUtils.js';
import { heroClips, heroScene } from './hero3d.js';

const loader = new GLTFLoader().setMeshoptDecoder(MeshoptDecoder);
const cache = {};
export const ENEMIES = { bull: 'bruiser', wasp: 'wasp', razor: 'razor' };
const SCALE = { bull: 0.93, wasp: 1.14, razor: 0.98 };   // bodies were generated at 2.11 / 1.52 / 1.87 m

export async function preloadEnemies(names = Object.keys(ENEMIES)) {
  await Promise.all(names.map(async (n) => {
    if (cache[n]) return;
    const g = await loader.loadAsync(`models/enemy_${ENEMIES[n]}.glb`);
    g.scene.traverse(o => { if (o.isMesh) { o.castShadow = true; o.receiveShadow = true; o.frustumCulled = false;
      const m = o.material; if (m) { if (/eyebrow|eyelash|short0/.test(m.name)) { m.alphaTest = 0.3; m.transparent = false; } else { m.transparent = false; m.alphaTest = 0; } } } });
    cache[n] = g.scene;
  }));
}

const pelvisY = (scene) => { let y = 1; scene.traverse(o => { if (o.isBone && o.name === 'pelvis') { const v = new THREE.Vector3(); o.getWorldPosition(v); y = v.y || 1; } }); return y; };

// clips retargeted by pelvis height ratio (only position tracks need it)
function clipsFor(scene) {
  const k = pelvisY(scene) / pelvisY(heroScene());
  const out = {};
  for (const [name, c] of Object.entries(heroClips())) {
    if (Math.abs(k - 1) < 0.01) { out[name] = c; continue; }
    const cc = c.clone();
    for (const t of cc.tracks) if (t.name.endsWith('.position')) for (let i = 0; i < t.values.length; i++) t.values[i] *= k;
    out[name] = cc;
  }
  return out;
}

// who: 'kai' | 'bull' | 'wasp' | 'razor'
export function makeActor(who) {
  const src = who === 'kai' ? heroScene() : cache[who];
  const model = SkeletonUtils.clone(src);
  if (who !== 'kai') model.scale.setScalar(SCALE[who]);
  model.traverse(o => { if (o.isMesh && o.material) o.material = o.material.clone(); });   // own materials, so hit flashes stay per actor
  const root = new THREE.Group(); root.add(model);
  const mixer = new THREE.AnimationMixer(model);
  const clips = who === 'kai' ? heroClips() : clipsFor(src);
  const actions = {};
  for (const [k, c] of Object.entries(clips)) actions[k] = mixer.clipAction(c);
  const bones = {}; model.traverse(o => { if (o.isBone) bones[o.name] = o; });
  const a = { who, root, model, mixer, actions, bones, cur: null, loopName: 'idle', busy: 0, tint: null };
  mixer.addEventListener('finished', (e) => { if (e.action === a.cur && a.busy <= 0) loop(a, a.loopName); });
  loop(a, 'idle');
  return a;
}
export function loop(a, name, fade = 0.2, speed = 1) {
  a.loopName = name;
  const n = a.actions[name] || a.actions.idle;
  if (a.cur === n) { n.timeScale = speed; return; }
  n.reset(); n.setLoop(THREE.LoopRepeat, Infinity); n.clampWhenFinished = false; n.timeScale = speed; n.setEffectiveWeight(1).play();
  if (a.cur) a.cur.crossFadeTo(n, fade, false);
  a.cur = n;
}
// one-shot move; returns its duration in seconds (after timeScale)
export function once(a, name, { fade = 0.08, speed = 1, from = 0, to = 1, hold = false } = {}) {
  const n = a.actions[name]; if (!n) return 0;
  const dur = n.getClip().duration;
  n.reset(); n.setLoop(THREE.LoopOnce, 1); n.clampWhenFinished = true; n.timeScale = speed; n.time = from * dur; n.setEffectiveWeight(1).play();
  if (a.cur && a.cur !== n) a.cur.crossFadeTo(n, fade, false);
  a.cur = n;
  const len = (to - from) * dur / speed;
  a.busy = len;
  a._onceEnd = hold ? null : a.loopName;
  return len;
}
export function updateActor(a, dt) {
  if (a.busy > 0) { a.busy -= dt; if (a.busy <= 0 && a._onceEnd) loop(a, a._onceEnd, 0.15); }
  a.mixer.update(dt);
}
// flash a red/white tint on hit
export function flash(a, color = 0xff2040, t = 0.15) {
  a.model.traverse(o => { if (o.isMesh && o.material?.emissive) { o.material.emissive.set(color); o.material.emissiveIntensity = 0.35; } });
  clearTimeout(a._ft); a._ft = setTimeout(() => a.model.traverse(o => { if (o.isMesh && o.material?.emissive) o.material.emissiveIntensity = 0; }), t * 1000);
}
