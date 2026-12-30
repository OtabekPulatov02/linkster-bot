// "11 tricks" render kit shared by every KAI game (all procedural, no downloads):
//  1 procedural modelling   2 displacement terrain   3 GPU instancing   4 PBR maps
//  5 shadow maps that follow the action   6 image-based lighting from the level's own sky
//  7 slope mask (snow / moss only where it can lie)   8 volumetric light shafts
//  9 raymarched smoke   10 GPU particles (rain, snow, dust, embers)   11 procedural destruction
import * as THREE from 'three';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import { renderer, canvasTex } from './engine.js';

// quality: phones with few cores / tiny GPUs get fewer instances and particles
const cores = navigator.hardwareConcurrency || 4;
export const Q = /[?&]lowfx/.test(location.search) ? 0.35 : cores <= 4 ? 0.55 : 1;

// ---------- noise (value noise + fBm, deterministic) ----------
function hash(x, y) { const s = Math.sin(x * 127.1 + y * 311.7) * 43758.5453; return s - Math.floor(s); }
function vnoise(x, y) {
  const xi = Math.floor(x), yi = Math.floor(y), xf = x - xi, yf = y - yi;
  const u = xf * xf * (3 - 2 * xf), v = yf * yf * (3 - 2 * yf);
  const a = hash(xi, yi), b = hash(xi + 1, yi), c = hash(xi, yi + 1), d = hash(xi + 1, yi + 1);
  return a + (b - a) * u + (c - a) * v + (a - b - c + d) * u * v;
}
export function fbm(x, y, oct = 5) { let s = 0, a = 0.5, f = 1; for (let i = 0; i < oct; i++) { s += a * vnoise(x * f, y * f); f *= 2.03; a *= 0.5; } return s; }
function ridged(x, y, oct = 5) { let s = 0, a = 0.55, f = 1; for (let i = 0; i < oct; i++) { s += a * (1 - Math.abs(vnoise(x * f, y * f) * 2 - 1)) ** 2; f *= 2.1; a *= 0.5; } return s; }

const GLSL_NOISE = /* glsl */`
float h3(vec3 p){ p = fract(p*0.3183099 + .1); p *= 17.0; return fract(p.x*p.y*p.z*(p.x+p.y+p.z)); }
float n3(vec3 x){ vec3 i = floor(x), f = fract(x); f = f*f*(3.0-2.0*f);
  return mix(mix(mix(h3(i+vec3(0,0,0)),h3(i+vec3(1,0,0)),f.x), mix(h3(i+vec3(0,1,0)),h3(i+vec3(1,1,0)),f.x),f.y),
             mix(mix(h3(i+vec3(0,0,1)),h3(i+vec3(1,0,1)),f.x), mix(h3(i+vec3(0,1,1)),h3(i+vec3(1,1,1)),f.x),f.y), f.z); }
float fbm3(vec3 p){ float s=0.0, a=0.5; for(int i=0;i<4;i++){ s+=a*n3(p); p*=2.02; a*=0.5; } return s; }`;

// ---------- 4. PBR maps (normal + roughness generated on a canvas) ----------
function heightField(w, h, scale, rough) {
  const hf = new Float32Array(w * h);
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) hf[y * w + x] = fbm(x / w * scale, y / h * scale, 5) + (Math.random() - 0.5) * rough;
  return hf;
}
function normalFrom(hf, w, h, strength) {
  const c = document.createElement('canvas'); c.width = w; c.height = h;
  const g = c.getContext('2d'), img = g.createImageData(w, h);
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
    const l = hf[y * w + (x - 1 + w) % w], r = hf[y * w + (x + 1) % w], u = hf[((y - 1 + h) % h) * w + x], d = hf[((y + 1) % h) * w + x];
    let nx = (l - r) * strength, ny = (u - d) * strength, nz = 1; const k = 1 / Math.hypot(nx, ny, nz);
    const i = (y * w + x) * 4; img.data[i] = (nx * k * 0.5 + 0.5) * 255; img.data[i + 1] = (ny * k * 0.5 + 0.5) * 255; img.data[i + 2] = (nz * k * 0.5 + 0.5) * 255; img.data[i + 3] = 255;
  }
  g.putImageData(img, 0, 0);
  const t = new THREE.CanvasTexture(c); t.wrapS = t.wrapT = THREE.RepeatWrapping; t.anisotropy = renderer.capabilities.getMaxAnisotropy();
  return t;
}
const PBR_CACHE = {};
// kind: asphalt (wet, with puddles) | concrete | metal | rock
export function pbr(kind, repeat = [1, 1]) {
  if (!PBR_CACHE[kind]) {
    const N = 256;
    const spec = { asphalt: [22, 0.5, 5], concrete: [8, 0.25, 3], metal: [3, 0.05, 1.2], rock: [5, 0.3, 7] }[kind] || [8, 0.2, 3];
    const hf = heightField(N, N, spec[0], spec[1]);
    const normal = normalFrom(hf, N, N, spec[2]);
    const rough = canvasTex(N, N, (g, w, h) => {
      const img = g.createImageData(w, h);
      for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
        let r = kind === 'metal' ? 0.35 + hf[y * w + x] * 0.3 : 0.75 + (hf[y * w + x] - 0.5) * 0.4;
        if (kind === 'asphalt') { const p = fbm(x / w * 6 + 7, y / h * 6 + 3, 4); if (p > 0.64) r = 0.22; }   // puddles: mirror-wet
        const v = Math.max(0, Math.min(1, r)) * 255, i = (y * w + x) * 4; img.data[i] = img.data[i + 1] = img.data[i + 2] = v; img.data[i + 3] = 255;
      }
      g.putImageData(img, 0, 0);
    });
    rough.colorSpace = THREE.NoColorSpace;
    PBR_CACHE[kind] = { normal, rough };
  }
  const { normal, rough } = PBR_CACHE[kind];
  const n = normal.clone(), r = rough.clone(); n.needsUpdate = r.needsUpdate = true; n.repeat.set(...repeat); r.repeat.set(...repeat);
  return { normalMap: n, roughnessMap: r, normalScale: new THREE.Vector2(0.8, 0.8) };
}
// upgrade an existing material in place (keeps its colour map), returns it
export function pbrify(mat, kind, repeat) {
  Object.assign(mat, pbr(kind, repeat || [mat.map?.repeat.x || 1, mat.map?.repeat.y || 1]));
  if (kind === 'asphalt') { mat.roughness = 1; mat.metalness = 0.05; }
  mat.needsUpdate = true; return mat;
}
// keep the PBR maps scrolling with a scrolled colour map (roads)
export function syncMaps(mat) { for (const k of ['normalMap', 'roughnessMap']) if (mat[k] && mat.map) mat[k].offset.copy(mat.map.offset); }

// ---------- 6. image-based lighting from the level's own sky ----------
const pmrem = new THREE.PMREMGenerator(renderer);
export function skyEnv(sky, extras = []) {
  const s = new THREE.Scene(); const c = sky.clone(); s.add(c);
  for (const e of extras) s.add(e.clone());           // e.g. a neon strip or a moon so reflections carry it
  const rt = pmrem.fromScene(s, 0.02, 1, 1000);
  return rt.texture;
}

// ---------- 5. shadows that follow the player (tight frustum = crisp shadows) ----------
export function followShadow(light, focus, offset) {
  const off = offset || light.position.clone().sub(light.target.position);
  const snap = 0.5;
  return (p = focus) => {
    const x = Math.round(p.x / snap) * snap, z = Math.round(p.z / snap) * snap;   // snapping stops shadow shimmer
    light.target.position.set(x, 0, z); light.position.set(x + off.x, off.y, z + off.z);
    light.target.updateMatrixWorld();
  };
}
export function crispShadows(light, size, map = 2048) {
  light.shadow.mapSize.set(map * Q > 1024 ? map : 1024, map * Q > 1024 ? map : 1024);
  const c = light.shadow.camera; c.left = -size; c.right = size; c.top = size; c.bottom = -size; c.updateProjectionMatrix();
  light.shadow.radius = 3; light.shadow.blurSamples = 12;
  return light;
}

// ---------- 2 + 7. displaced terrain with a slope / height mask ----------
// ring of mountains around the play area; `clear` keeps a corridor flat (the road)
export function terrain({ size = 900, seg = 160, height = 120, seed = 1, clear = (x, z) => 1, ridge = true,
  rock = 0x3a3448, grass = 0x1e3a2c, snow = 0xe8ecff, snowLine = 0.55, glow = null, y = 0 } = {}) {
  const g = new THREE.PlaneGeometry(size, size, Math.round(seg * (Q < 1 ? 0.7 : 1)), Math.round(seg * (Q < 1 ? 0.7 : 1)));
  g.rotateX(-Math.PI / 2);
  const p = g.attributes.position;
  for (let i = 0; i < p.count; i++) {
    const x = p.getX(i), z = p.getZ(i);
    const n = ridge ? ridged(x / 260 + seed, z / 260 - seed) : fbm(x / 220 + seed, z / 220 - seed);
    p.setY(i, Math.max(0, n * height * clear(x, z) - 4));
  }
  g.computeVertexNormals();
  const mat = new THREE.MeshStandardMaterial({ color: 0xffffff, roughness: 0.92, metalness: 0, ...pbr('rock', [40, 40]) });
  mat.onBeforeCompile = (sh) => {
    sh.uniforms.cRock = { value: new THREE.Color(rock) }; sh.uniforms.cGrass = { value: new THREE.Color(grass) };
    sh.uniforms.cSnow = { value: new THREE.Color(snow) }; sh.uniforms.snowLine = { value: snowLine * height }; sh.uniforms.baseY = { value: y };
    sh.uniforms.hMax = { value: height }; sh.uniforms.cGlow = { value: new THREE.Color(glow ?? 0x000000) }; sh.uniforms.useGlow = { value: glow != null ? 1 : 0 };
    sh.vertexShader = sh.vertexShader.replace('#include <common>', '#include <common>\nvarying vec3 vWP; varying vec3 vWN;')
      .replace('#include <worldpos_vertex>', '#include <worldpos_vertex>\nvWP = (modelMatrix*vec4(transformed,1.0)).xyz; vWN = normalize(mat3(modelMatrix)*objectNormal);');
    sh.fragmentShader = sh.fragmentShader.replace('#include <common>', `#include <common>
      varying vec3 vWP; varying vec3 vWN; uniform vec3 cRock,cGrass,cSnow,cGlow; uniform float snowLine,hMax,useGlow,baseY; ${GLSL_NOISE}`)
      .replace('#include <color_fragment>', `#include <color_fragment>
      float slope = clamp(vWN.y, 0.0, 1.0);                         // 1 = flat, 0 = cliff
      float wob = fbm3(vWP*0.05)*0.25; float hh = vWP.y - baseY;
      vec3 base = mix(cRock, cGrass, smoothstep(0.72, 0.9, slope + wob*0.4) * (1.0 - smoothstep(snowLine*0.7, snowLine, hh)));
      // snow only lies where it physically can: high enough AND not too steep
      float snowM = smoothstep(snowLine - 10.0, snowLine + 6.0, hh + wob*30.0) * smoothstep(0.55, 0.78, slope);
      diffuseColor.rgb = mix(base, cSnow, snowM);`)
      .replace('#include <roughnessmap_fragment>', '#include <roughnessmap_fragment>\nroughnessFactor = mix(roughnessFactor, 0.55, clamp((vWP.y-baseY)/hMax,0.,1.)*0.3);')
      .replace('#include <emissivemap_fragment>', `#include <emissivemap_fragment>
      if (useGlow > 0.5) { float gl = smoothstep(2.0, 0.0, vWP.y - baseY) * (0.6 + 0.4*sin(vWP.x*0.3)); totalEmissiveRadiance += cGlow * gl * 0.6;
        float grid = max(step(0.96, fract(vWP.x/8.0)), step(0.96, fract(vWP.z/8.0))) * smoothstep(14.0, 0.0, vWP.y - baseY);
        totalEmissiveRadiance += cGlow * grid * 0.9; }`);
  };
  const m = new THREE.Mesh(g, mat); m.receiveShadow = true; m.position.y = y;
  m.userData.heightAt = (x, z) => {   // CPU height sample for placing instances
    const n = ridge ? ridged(x / 260 + seed, z / 260 - seed) : fbm(x / 220 + seed, z / 220 - seed);
    return Math.max(0, n * height * clear(x, z) - 4) + y;
  };
  m.userData.slopeAt = (x, z) => { const e = 1.5, h = m.userData.heightAt; const dx = h(x + e, z) - h(x - e, z), dz = h(x, z + e) - h(x, z - e); return 1 / Math.hypot(dx / (2 * e), 1, dz / (2 * e)); };
  return m;
}

// ---------- 3. GPU instancing ----------
// one draw call per sub-mesh for thousands of copies. `src` = Object3D (e.g. clone('palm')) or {geometry, material}
export function instanced(src, transforms, { castShadow = false, tint = null } = {}) {
  const parts = [];
  src.updateMatrixWorld?.(true);
  if (src.isObject3D) src.traverse(o => { if (o.isMesh) parts.push({ g: o.geometry, m: o.material, local: o.matrixWorld.clone() }); });
  else parts.push({ g: src.geometry, m: src.material, local: new THREE.Matrix4() });
  const group = new THREE.Group();
  const M = new THREE.Matrix4(), T = new THREE.Matrix4(), col = new THREE.Color();
  for (const p of parts) {
    const im = new THREE.InstancedMesh(p.g, p.m, transforms.length);
    transforms.forEach((t, i) => {
      T.compose(t.p, new THREE.Quaternion().setFromEuler(new THREE.Euler(0, t.r || 0, 0)), new THREE.Vector3().setScalar(t.s || 1));
      im.setMatrixAt(i, M.multiplyMatrices(T, p.local));
      if (tint) im.setColorAt(i, col.set(tint).offsetHSL(0, 0, (Math.random() - 0.5) * 0.16));
    });
    im.castShadow = castShadow; im.receiveShadow = true; im.computeBoundingSphere();
    group.add(im);
  }
  group.userData.count = transforms.length;
  return group;
}
// procedural pine (low poly, merged) for forests
export function pineGeometry() {
  const parts = [];
  const trunk = new THREE.CylinderGeometry(0.12, 0.18, 1.6, 6); trunk.translate(0, 0.8, 0); parts.push(trunk);
  for (let i = 0; i < 4; i++) { const c = new THREE.ConeGeometry(1.25 - i * 0.24, 1.7, 7); c.translate(0, 1.6 + i * 0.9, 0); parts.push(c); }
  const g = mergeGeometries(parts.map(p => p.toNonIndexed()));
  // vertex colour: trunk brown, needles green
  const pos = g.attributes.position, colr = new Float32Array(pos.count * 3);
  for (let i = 0; i < pos.count; i++) { const y = pos.getY(i); const c = y < 1.5 ? [0.28, 0.18, 0.12] : [0.12, 0.3 + y * 0.01, 0.2]; colr.set(c, i * 3); }
  g.setAttribute('color', new THREE.BufferAttribute(colr, 3));
  return g;
}
export function forest(ter, { count = 4000, area = 800, minSlope = 0.82, maxH = 70, minH = 2, keep = () => true, snowy = false } = {}) {
  const n = Math.round(count * Q), tr = [];
  for (let i = 0, tries = 0; tr.length < n && tries < n * 8; tries++) {
    const x = (Math.random() - 0.5) * area, z = (Math.random() - 0.5) * area;
    if (!keep(x, z)) continue;
    const h = ter.userData.heightAt(x, z); if (h < minH || h > maxH) continue;
    if (ter.userData.slopeAt(x, z) < minSlope) continue;   // trees don't grow on cliffs either
    tr.push({ p: new THREE.Vector3(x, h - 0.2, z), r: Math.random() * 6.28, s: 1.6 + Math.random() * 2.4 });
  }
  const mat = new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.85, flatShading: true });
  if (snowy) mat.onBeforeCompile = (sh) => {
    sh.vertexShader = sh.vertexShader.replace('#include <common>', '#include <common>\nvarying float vUp;').replace('#include <beginnormal_vertex>', '#include <beginnormal_vertex>\nvUp = normalize(mat3(modelMatrix)*objectNormal).y;');
    sh.fragmentShader = sh.fragmentShader.replace('#include <common>', '#include <common>\nvarying float vUp;').replace('#include <color_fragment>', '#include <color_fragment>\ndiffuseColor.rgb = mix(diffuseColor.rgb, vec3(0.9,0.93,1.0), smoothstep(0.35,0.7,vUp));');
  };
  return instanced({ geometry: pineGeometry(), material: mat }, tr);
}

// ---------- 1. procedural modelling ----------
// skyscraper built from parts: podium, setback tiers, window bands, roof kit, neon edge
export function building({ w = 12, d = 12, h = 50, win, neon = 0xff2d8a, seed = Math.random() } = {}) {
  const parts = [], neonParts = [];
  let y = 0, cw = w, cd = d;
  const tiers = 1 + Math.floor(seed * 3);
  for (let t = 0; t <= tiers; t++) {
    const th = (t === 0 ? 0.12 : (1 - 0.12) / tiers) * h;
    const b = new THREE.BoxGeometry(cw, th, cd); b.translate(0, y + th / 2, 0); parts.push(b);
    const e = new THREE.BoxGeometry(cw + 0.3, 0.25, cd + 0.3); e.translate(0, y + th, 0); neonParts.push(e);   // neon cornice
    y += th; cw *= 0.78; cd *= 0.78;
  }
  // roof kit: antenna, AC boxes, water tank
  const ant = new THREE.CylinderGeometry(0.08, 0.12, h * 0.18, 5); ant.translate(cw * 0.2, y + h * 0.09, 0); parts.push(ant);
  for (let i = 0; i < 3; i++) { const a = new THREE.BoxGeometry(1.2, 0.8, 1.2); a.translate((i - 1) * 1.8, y + 0.4, cd * 0.2); parts.push(a); }
  const tank = new THREE.CylinderGeometry(1, 1, 1.6, 10); tank.translate(-cw * 0.25, y + 0.8, -cd * 0.2); parts.push(tank);
  const body = new THREE.Mesh(mergeGeometries(parts), new THREE.MeshStandardMaterial({ color: 0x221a30, roughness: 0.5, metalness: 0.45,
    map: win, emissiveMap: win, emissive: 0xffffff, emissiveIntensity: win ? 0.8 : 0, ...pbr('concrete', [2, 4]) }));
  if (win) { win.repeat.set(w / 14, h / 22); }
  body.castShadow = false; body.receiveShadow = true;
  const edge = new THREE.Mesh(mergeGeometries(neonParts), new THREE.MeshBasicMaterial({ color: neon, toneMapped: false }));
  const beacon = new THREE.Mesh(new THREE.SphereGeometry(0.35, 8, 6), new THREE.MeshBasicMaterial({ color: 0xff2030, toneMapped: false }));
  beacon.position.set(cw * 0.2, y + h * 0.18, 0);
  const g = new THREE.Group(); g.add(body, edge, beacon); g.userData.beacon = beacon;
  return g;
}

// ---------- 8. volumetric light shafts ----------
const shaftMat = (color, strength) => new THREE.ShaderMaterial({
  transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, side: THREE.DoubleSide, fog: false,
  uniforms: { color: { value: new THREE.Color(color) }, strength: { value: strength }, time: { value: 0 } },
  vertexShader: `varying vec3 vP; varying vec3 vN; varying vec3 vV; varying float vY;
    void main(){ vY = uv.y; vec4 wp = modelMatrix*vec4(position,1.0); vP = wp.xyz; vN = normalize(mat3(modelMatrix)*normal);
      vV = normalize(cameraPosition - wp.xyz); gl_Position = projectionMatrix*viewMatrix*wp; }`,
  fragmentShader: `uniform vec3 color; uniform float strength, time; varying vec3 vP; varying vec3 vN; varying vec3 vV; varying float vY; ${GLSL_NOISE}
    void main(){ float rim = pow(abs(dot(normalize(vN), vV)), 1.6);       // soft edges, bright core
      float fall = pow(vY, 1.4);                                          // fades away from the lamp
      float dust = 0.65 + 0.7*fbm3(vP*0.6 + vec3(0.0, -time*0.4, time*0.2));
      gl_FragColor = vec4(color * rim * fall * dust * strength, 1.0); }`
});
export function lightShaft(color = 0xfff0d0, { length = 7, radius = 2.4, strength = 0.35 } = {}) {
  const g = new THREE.CylinderGeometry(0.15, radius, length, 24, 1, true); g.translate(0, -length / 2, 0);
  const m = new THREE.Mesh(g, shaftMat(color, strength)); m.renderOrder = 5; m.frustumCulled = false;
  m.userData.tick = (t) => { m.material.uniforms.time.value = t; };
  return m;
}

// ---------- 9. raymarched smoke (a box whose fragment shader marches through a noise volume) ----------
const smokeMat = () => new THREE.ShaderMaterial({
  transparent: true, depthWrite: false, side: THREE.BackSide,
  uniforms: { time: { value: 0 }, life: { value: 1 }, tint: { value: new THREE.Color(0xb8b0c8) }, hot: { value: 0 }, seed: { value: 0 } },
  vertexShader: `varying vec3 vO; varying vec3 vRo; void main(){ vO = position; vRo = (inverse(modelMatrix)*vec4(cameraPosition,1.0)).xyz;
    gl_Position = projectionMatrix*modelViewMatrix*vec4(position,1.0); }`,
  fragmentShader: `uniform float time, life, hot, seed; uniform vec3 tint; varying vec3 vO; varying vec3 vRo; ${GLSL_NOISE}
    float dens(vec3 p){ float r = length(p); float d = fbm3(p*3.0 + vec3(seed, -time*0.6, seed*0.5))*0.95 - r*2.3 + 0.6*life; return clamp(d*2.2, 0.0, 1.0); }
    void main(){
      vec3 rd = normalize(vO - vRo);
      // entry/exit of the unit box
      vec3 t0 = (-0.5 - vRo)/rd, t1 = (0.5 - vRo)/rd; vec3 tmn = min(t0,t1), tmx = max(t0,t1);
      float a = max(max(tmn.x,tmn.y),max(tmn.z,0.0)), b = min(min(tmx.x,tmx.y),tmx.z);
      if (b <= a) discard;
      const int STEPS = 22; float dt = (b-a)/float(STEPS); vec3 p = vRo + rd*a;
      float T = 1.0; vec3 col = vec3(0.0);
      for (int i=0;i<STEPS;i++){ float d = dens(p)*0.55*life;
        if (d > 0.002){ float light = clamp(dens(p + vec3(0.0,0.12,0.0)) , 0.0, 1.0);   // cheap self-shadow toward the sky
          vec3 c = mix(tint*(1.0 - light*0.55), vec3(1.0,0.55,0.2)*2.4, hot*smoothstep(0.35,0.9,d)*life);
          col += T*d*c; T *= 1.0 - d; if (T < 0.03) break; }
        p += rd*dt; }
      gl_FragColor = vec4(col, 1.0 - T); }`
});
export class SmokeVolumes {
  constructor(scene, max = 8) {
    this.pool = []; this.max = Math.max(3, Math.round(max * Q));
    const geo = new THREE.BoxGeometry(1, 1, 1);
    for (let i = 0; i < this.max; i++) { const m = new THREE.Mesh(geo, smokeMat()); m.visible = false; m.renderOrder = 6; scene.add(m); this.pool.push({ m, t: 0, dur: 1, v: new THREE.Vector3(), grow: 1 }); }
    this.i = 0;
  }
  // hot: 0 = grey smoke, 1 = fireball turning into smoke
  puff(pos, size = 3, { dur = 2.2, hot = 0, tint = 0xb8b0c8, rise = 1.2, drift = new THREE.Vector3() } = {}) {
    const s = this.pool[this.i++ % this.max];
    s.m.position.copy(pos); s.m.scale.setScalar(size * 0.6); s.grow = size; s.t = 0; s.dur = dur; s.m.visible = true;
    s.v.copy(drift).setY(rise); const u = s.m.material.uniforms; u.hot.value = hot; u.tint.value.set(tint); u.seed.value = Math.random() * 50;
  }
  update(dt, time) {
    for (const s of this.pool) if (s.m.visible) {
      s.t += dt; const k = s.t / s.dur; if (k >= 1) { s.m.visible = false; continue; }
      s.m.position.addScaledVector(s.v, dt); s.m.scale.setScalar(s.grow * (0.6 + 0.7 * Math.sqrt(k)));
      const u = s.m.material.uniforms; u.time.value = time; u.life.value = 1 - k * k; u.hot.value *= Math.pow(0.35, dt);
    }
  }
}

// ---------- 10. GPU particles: positions computed in the vertex shader from time (no CPU per frame) ----------
// kind: rain | snow | dust | embers
export function weather(kind, { count = 6000, box = [60, 30, 80], center = new THREE.Vector3(), color, wind = [0, 0] } = {}) {
  const n = Math.round(count * Q);
  const g = new THREE.BufferGeometry(), seed = new Float32Array(n * 4);
  for (let i = 0; i < n; i++) seed.set([Math.random(), Math.random(), Math.random(), Math.random()], i * 4);
  g.setAttribute('position', new THREE.BufferAttribute(new Float32Array(n * 3), 3));
  g.setAttribute('seed', new THREE.BufferAttribute(seed, 4));
  const P = { rain: [24, 0.5, 0xa8c8ff, 0.3, 1.0], snow: [1.6, 0.55, 0xffffff, 0.8, 0.4], dust: [0.15, 0.22, 0xffe0b0, 0.45, 0.25], embers: [-1.4, 0.35, 0xff8a3a, 1.0, 0.6] }[kind];
  const mat = new THREE.ShaderMaterial({
    transparent: true, depthWrite: false, blending: kind === 'snow' ? THREE.NormalBlending : THREE.AdditiveBlending, fog: true,
    uniforms: { time: { value: 0 }, box: { value: new THREE.Vector3(...box) }, center: { value: center.clone() }, fall: { value: P[0] }, sizeK: { value: P[1] },
      color: { value: new THREE.Color(color ?? P[2]) }, alpha: { value: P[3] }, sway: { value: P[4] }, wind: { value: new THREE.Vector2(...wind) },
      ...THREE.UniformsLib.fog },
    vertexShader: `attribute vec4 seed; uniform float time, fall, sizeK, sway; uniform vec3 box, center; uniform vec2 wind; varying float vA; varying float vStreak;
      #include <fog_pars_vertex>
      void main(){ vec3 p = (seed.xyz - 0.5) * box;
        float sp = fall * (0.7 + seed.w*0.6);
        p.y = mod(p.y - time*sp + box.y*0.5, box.y) - box.y*0.5;          // wrap: endless fall in the box
        p.x += sin(time*sway*2.0 + seed.w*20.0)*sway + wind.x*time; p.z += cos(time*sway*1.7 + seed.x*20.0)*sway*0.6 + wind.y*time;
        p.x = mod(p.x + box.x*0.5, box.x) - box.x*0.5; p.z = mod(p.z + box.z*0.5, box.z) - box.z*0.5;
        vec4 mvPosition = modelViewMatrix * vec4(p + center, 1.0);
        gl_PointSize = min(sizeK * (0.6 + seed.w) * 300.0 / -mvPosition.z, fall > 10.0 ? 22.0 : 9.0);
        vA = smoothstep(box.y*0.5, box.y*0.3, abs(p.y)); vStreak = fall > 10.0 ? 1.0 : 0.0;
        gl_Position = projectionMatrix * mvPosition;
        #include <fog_vertex>
      }`,
    fragmentShader: `uniform vec3 color; uniform float alpha; varying float vA; varying float vStreak;
      #include <fog_pars_fragment>
      void main(){ vec2 c = gl_PointCoord - 0.5;
        float d = vStreak > 0.5 ? smoothstep(0.08, 0.0, abs(c.x)) * smoothstep(0.5, 0.1, abs(c.y)) : smoothstep(0.5, 0.1, length(c));
        gl_FragColor = vec4(color, d * alpha * vA);
        #include <fog_fragment>
      }`
  });
  const pts = new THREE.Points(g, mat); pts.frustumCulled = false; pts.renderOrder = 7;
  pts.userData.tick = (t, follow) => { mat.uniforms.time.value = t; if (follow) mat.uniforms.center.value.copy(follow); };
  return pts;
}

// ---------- 11. procedural destruction ----------
// break an object into chunks cut from its bounding box; chunks keep its material, fly, bounce and fade
export class Debris {
  constructor(scene, max = 160) { this.scene = scene; this.list = []; this.max = Math.round(max * Math.max(Q, 0.5)); }
  shatter(obj, { pieces = 14, force = 7, dir = new THREE.Vector3(0, 0, 1), floor = 0, life = 2.6, hide = true } = {}) {
    obj.updateMatrixWorld(true);
    const box = new THREE.Box3().setFromObject(obj); if (box.isEmpty()) return;
    const size = box.getSize(new THREE.Vector3()), c = box.getCenter(new THREE.Vector3());
    const mats = []; obj.traverse(o => { if (o.isMesh) mats.push(o.material); });
    const n = Math.round(pieces * Math.max(Q, 0.6));
    // recursive random cuts of the box (a cheap Voronoi look-alike)
    let cells = [{ min: box.min.clone(), max: box.max.clone() }];
    while (cells.length < n) {
      cells.sort((a, b) => (b.max.x - b.min.x) * (b.max.y - b.min.y) * (b.max.z - b.min.z) - (a.max.x - a.min.x) * (a.max.y - a.min.y) * (a.max.z - a.min.z));
      const cell = cells.shift(), s = new THREE.Vector3().subVectors(cell.max, cell.min);
      const ax = s.x >= s.y && s.x >= s.z ? 'x' : s.y >= s.z ? 'y' : 'z', k = 0.3 + Math.random() * 0.4;
      const cut = cell.min[ax] + s[ax] * k;
      const a = { min: cell.min.clone(), max: cell.max.clone() }, b = { min: cell.min.clone(), max: cell.max.clone() };
      a.max[ax] = cut; b.min[ax] = cut; cells.push(a, b);
    }
    for (const cell of cells) {
      const s = new THREE.Vector3().subVectors(cell.max, cell.min).multiplyScalar(0.92), p = new THREE.Vector3().addVectors(cell.min, cell.max).multiplyScalar(0.5);
      const geo = new THREE.DodecahedronGeometry(0.5, 0); geo.scale(s.x * 1.2, s.y * 1.2, s.z * 1.2);   // chunky, irregular shard
      const m = new THREE.Mesh(geo, mats[Math.floor(Math.random() * mats.length)] || new THREE.MeshStandardMaterial({ color: 0x888888 }));
      m.position.copy(p); m.castShadow = true; this.scene.add(m);
      const out = p.clone().sub(c).normalize();
      const v = out.multiplyScalar(force * (0.5 + Math.random())).addScaledVector(dir, force * 0.6).add(new THREE.Vector3(0, force * 0.5 * Math.random(), 0));
      this.list.push({ m, v, w: new THREE.Vector3(Math.random() - 0.5, Math.random() - 0.5, Math.random() - 0.5).multiplyScalar(12), t: 0, life, floor, r: Math.min(s.x, s.y, s.z) * 0.4 });
    }
    while (this.list.length > this.max) { const d = this.list.shift(); this.scene.remove(d.m); d.m.geometry.dispose(); }
    if (hide) obj.visible = false;
  }
  update(dt, scroll = 0) {
    for (let i = this.list.length - 1; i >= 0; i--) {
      const d = this.list[i]; d.t += dt;
      d.v.y -= 18 * dt; d.m.position.addScaledVector(d.v, dt); d.m.position.z += scroll * dt;
      d.m.rotation.x += d.w.x * dt; d.m.rotation.y += d.w.y * dt; d.m.rotation.z += d.w.z * dt;
      if (d.m.position.y < d.floor + d.r) { d.m.position.y = d.floor + d.r; d.v.y *= -0.35; d.v.x *= 0.7; d.v.z *= 0.7; d.w.multiplyScalar(0.6); }
      const k = d.t / d.life;
      if (k > 0.75) d.m.scale.setScalar(Math.max(0.01, (1 - k) / 0.25));
      if (k >= 1) { this.scene.remove(d.m); d.m.geometry.dispose(); this.list.splice(i, 1); }
    }
  }
}
