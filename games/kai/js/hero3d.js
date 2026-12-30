// KAI: a muscular 80s action hero built in Blender (MPFB body + CC0 MakeHuman clothes/hair), game-engine skeleton,
// 19 baked clips (idle, walk, run, sprint, jumps, crouch, punch, kick, guard, dodge, dances...) from Moveset.
// Game-only poses (wave, drive, aim, jump, slide) are bone offsets layered on top of a base clip.
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js';
import * as SkeletonUtils from 'three/addons/utils/SkeletonUtils.js';

const loader = new GLTFLoader().setMeshoptDecoder(MeshoptDecoder);
let base = null;   // { scene, clips } loaded once, cloned per game

export async function preloadHero() {
  if (base) return base;
  const h = await loader.loadAsync('models/kai.glb');
  const clips = {};
  for (const c of h.animations) clips[c.name.toLowerCase().replace(/_normal$/, '')] = c;
  h.scene.traverse(o => { if (o.isMesh) { o.castShadow = true; o.receiveShadow = true; o.frustumCulled = false;
    if (o.material) { o.material.envMapIntensity = 1.0;
      if (/short02/.test(o.material.name)) o.material.color.setRGB(0.32, 0.22, 0.15);   // darker hair, as in Blender
    } } });
  base = { scene: h.scene, clips };
  return base;
}

// game-only poses: offsets per bone, as rotations about the MODEL's axes (X = the hero's left-right axis,
// so +X swings a limb forward for both sides). Applied parent-first, on top of the base clip.
// (X and Z are negated vs. the old Mixamo hero because this model faces +Z without a 180-degree turn.)
const P = (list) => list.map(([b, [x, y, z]]) => [b, [-x, y, -z]]);
const POSES = {
  drive: P([['Spine', [-0.12, 0, 0]], ['LeftUpLeg', [1.5, 0, 0]], ['RightUpLeg', [1.5, 0, 0]], ['LeftLeg', [-1.45, 0, 0]], ['RightLeg', [-1.45, 0, 0]],
    ['LeftArm', [0.9, 0, 0]], ['RightArm', [0.9, 0, 0]], ['LeftForeArm', [0.5, 0, 0]], ['RightForeArm', [0.5, 0, 0]]]),
  aim: P([['Spine1', [0, 0.35, 0]], ['RightArm', [1.45, 0, 0]], ['RightForeArm', [0.1, 0, 0]], ['LeftArm', [1.2, -0.5, 0]], ['LeftForeArm', [0.6, 0, 0]]]),
  wave: P([['RightArm', [0.2, 0, 2.5]], ['RightForeArm', [0, 0, 0.5]], ['Spine1', [0, 0, -0.06]], ['Head', [-0.1, 0, 0.08]]]),
  slide: P([['Spine', [-0.55, 0, 0]], ['LeftUpLeg', [1.45, 0, 0]], ['RightUpLeg', [0.5, 0, 0]], ['RightLeg', [-1.7, 0, 0]], ['LeftLeg', [-0.15, 0, 0]]]),
};
// old (Mixamo) bone names -> this skeleton, so games can keep using hero.bones.RightHand etc.
const ALIAS = { Hips: 'pelvis', Spine: 'spine_01', Spine1: 'spine_02', Spine2: 'spine_03', Neck: 'neck_01', Head: 'head',
  LeftArm: 'upperarm_l', RightArm: 'upperarm_r', LeftForeArm: 'lowerarm_l', RightForeArm: 'lowerarm_r', LeftHand: 'hand_l', RightHand: 'hand_r',
  LeftUpLeg: 'thigh_l', RightUpLeg: 'thigh_r', LeftLeg: 'calf_l', RightLeg: 'calf_r', LeftFoot: 'foot_l', RightFoot: 'foot_r' };
const BASE_FOR = { idle: 'idle', run: 'run', walk: 'walk', sprint: 'sprint', jump: 'fall_loop', drive: 'idle', aim: 'idle', slide: 'run', wave: 'idle',
  punch: 'punch', kick: 'kick', dodge: 'dodge', win: 'fist_pump', dance: 'dance_robot', flex: 'flex_muscles', crouch: 'crouch',
  block: 'block', sneak: 'crouch_walk', land: 'land_hard', disco: 'dance_disco', chest: 'chest_pound', peace: 'peace_sign', back: 'walk_back' };

export const heroClips = () => base.clips;
export const heroScene = () => base.scene;

export function makeHero3D() {
  if (!base) throw new Error('preloadHero() first');
  const model = SkeletonUtils.clone(base.scene);
  // the model already faces +Z, as the games expect
  const root = new THREE.Group(); root.add(model);
  const mixer = new THREE.AnimationMixer(model);
  const actions = {};
  for (const [k, c] of Object.entries(base.clips)) actions[k] = mixer.clipAction(c);
  const bones = {};
  model.traverse(o => { if (o.isBone) bones[o.name] = o; });
  for (const [a, n] of Object.entries(ALIAS)) if (bones[n]) bones[a] = bones[n];
  const h = { root, model, mixer, actions, bones, pose: null, cur: null, weight: {}, recoil: 0, t: 0 };
  setPose(h, 'idle', 0);
  return h;
}

export function setPose(h, pose, fade = 0.25) {
  if (h.pose === pose) return;
  h.pose = pose;
  const next = h.actions[BASE_FOR[pose] || 'idle'] || h.actions.idle;
  if (h.cur !== next) {
    next.reset().setEffectiveWeight(1).play();
    if (h.cur && fade > 0) h.cur.crossFadeTo(next, fade, false); else if (h.cur) h.cur.stop();
    h.cur = next;
  }
}

const e = new THREE.Euler(), q = new THREE.Quaternion(), dq = new THREE.Quaternion(), qp = new THREE.Quaternion(), qm = new THREE.Quaternion();
export function updateHero3D(h, dt, pose, speed = 1) {
  if (pose) setPose(h, pose);
  h.t += dt;
  h.cur.timeScale = h.pose === 'run' || h.pose === 'slide' ? speed : 1;
  h.mixer.update(dt);
  // ease game-pose offsets in and out
  h.recoil = Math.max(0, h.recoil - dt * 6);
  for (const [name, list] of Object.entries(POSES)) {
    const target = h.pose === name ? 1 : 0;
    h.weight[name] = (h.weight[name] ?? 0) + (target - (h.weight[name] ?? 0)) * Math.min(1, dt * 10);
    const k = h.weight[name]; if (k < 0.001) continue;
    h.model.updateWorldMatrix(true, false);
    h.model.getWorldQuaternion(qm).invert();
    for (const [bn, [x, y, z]] of list) {
      const b = h.bones[bn]; if (!b) continue;
      const extra = name === 'aim' && bn === 'RightArm' ? h.recoil * 0.3 : 0;
      const wav = name === 'wave' && bn === 'RightForeArm' ? Math.sin(h.t * 8) * 0.45 : 0;
      b.parent.updateWorldMatrix(true, false);
      b.parent.getWorldQuaternion(qp).premultiply(qm);           // parent orientation in model space
      e.set((x + extra) * k, y * k, (z + wav) * k); dq.setFromEuler(e);  // wanted turn, model space
      q.copy(qp).invert().multiply(dq).multiply(qp);             // same turn, parent space
      b.quaternion.premultiply(q);
    }
  }
}
