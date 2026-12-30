// 80s asset pack built in Blender (models/props.glb): wedge sports car, drone, boss drone "Harpy",
// cassette, jammer pylon, palm. clone(name) gives an independent copy; car paint can be recoloured.
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js';

const loader = new GLTFLoader().setMeshoptDecoder(MeshoptDecoder);
let roots = null;

export async function preloadProps() {
  if (roots) return roots;
  const g = await loader.loadAsync('models/props.glb');
  roots = {};
  for (const o of g.scene.children) roots[o.name.toLowerCase()] = o;
  // the drones were modelled off to the side in Blender: recentre them on their root
  for (const k of ['drone', 'boss']) {
    const r = roots[k]; if (!r) continue;
    const c = new THREE.Box3().setFromObject(r).getCenter(new THREE.Vector3());
    for (const ch of r.children) ch.position.x -= c.x - r.position.x;
  }
  g.scene.traverse(o => {
    if (!o.isMesh) return;
    o.castShadow = true; o.receiveShadow = true;
    const m = o.material;
    if (m && /glow|light|eye|core|neon/.test(m.name)) { m.toneMapped = true; }
  });
  return roots;
}

// name: car | drone | boss | cassette | jammer | palm
export function clone(name, { paint, glow, scale = 1 } = {}) {
  const src = roots[name];
  const inner = src.clone(true);           // keeps its own offset (e.g. a palm's pivot at its base)
  const o = new THREE.Group(); o.add(inner); o.scale.setScalar(scale);
  if (name === 'drone' || name === 'boss') inner.rotation.y = Math.PI;   // face +Z so lookAt() aims the eye/core
  if (paint !== undefined || glow !== undefined) {
    inner.traverse(m => {
      if (!m.isMesh) return;
      if (paint !== undefined && m.material.name === 'car_paint') { m.material = m.material.clone(); m.material.color.set(paint); }
      if (glow !== undefined && /neon_pink|cyan_glow/.test(m.material.name)) { m.material = m.material.clone(); m.material.color.set(glow); m.material.emissive.set(glow); }
    });
  }
  // the car faces -Z already (Blender +Y). Spinning parts, for the games to animate:
  o.userData.wheels = []; o.userData.rotors = [];
  inner.traverse(m => {
    if (/^wheel_/.test(m.name)) o.userData.wheels.push(m);
    if (/rotor/.test(m.name)) o.userData.rotors.push(m);
  });
  return o;
}
