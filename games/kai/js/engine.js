// Renderer, post-processing and shared visual helpers (sky, textures, particles).
import * as THREE from 'three';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';
import { EffectComposer } from 'three/addons/postprocessing/EffectComposer.js';
import { RenderPass } from 'three/addons/postprocessing/RenderPass.js';
import { UnrealBloomPass } from 'three/addons/postprocessing/UnrealBloomPass.js';
import { OutputPass } from 'three/addons/postprocessing/OutputPass.js';

export const canvas = document.getElementById('gl');
export const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, powerPreference: 'high-performance' });
const DPR = Math.min(window.devicePixelRatio || 1, 2);
renderer.setPixelRatio(DPR);
renderer.setSize(innerWidth, innerHeight);
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.05;
renderer.outputColorSpace = THREE.SRGBColorSpace;
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFSoftShadowMap;

const pmrem = new THREE.PMREMGenerator(renderer);
export const envTex = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;

let composer = null, bloom = null;
export function setScene(scene, camera, { strength = 0.75, radius = 0.55, threshold = 0.82 } = {}) {
  composer?.dispose?.();
  composer = new EffectComposer(renderer);
  composer.setPixelRatio(DPR);
  composer.setSize(innerWidth, innerHeight);
  composer.addPass(new RenderPass(scene, camera));
  bloom = new UnrealBloomPass(new THREE.Vector2(innerWidth / 2, innerHeight / 2), strength, radius, threshold);
  composer.addPass(bloom);
  composer.addPass(new OutputPass());
  return composer;
}
export function render() { composer && composer.render(); }
export function resize(camera) {
  renderer.setSize(innerWidth, innerHeight);
  composer?.setSize(innerWidth, innerHeight);
  if (camera) { camera.aspect = innerWidth / innerHeight; camera.updateProjectionMatrix(); }
}

// gradient sky dome with a soft sun
export function makeSky(top, mid, bottom, sunDir = new THREE.Vector3(0, 0.15, -1), sunColor = 0xffb070, sunSize = 0.035) {
  const mat = new THREE.ShaderMaterial({
    side: THREE.BackSide, depthWrite: false, fog: false,
    uniforms: { top: { value: new THREE.Color(top) }, mid: { value: new THREE.Color(mid) }, bottom: { value: new THREE.Color(bottom) },
      sunDir: { value: sunDir.clone().normalize() }, sunColor: { value: new THREE.Color(sunColor) }, sunSize: { value: sunSize } },
    vertexShader: `varying vec3 vP; void main(){ vP = normalize(position); gl_Position = projectionMatrix*modelViewMatrix*vec4(position,1.0);} `,
    fragmentShader: `uniform vec3 top,mid,bottom,sunColor,sunDir; uniform float sunSize; varying vec3 vP;
      void main(){ float h=vP.y; vec3 c = h>0.0 ? mix(mid, top, pow(clamp(h,0.,1.),0.55)) : mix(mid, bottom, pow(clamp(-h,0.,1.),0.4));
        float d = max(dot(normalize(vP), sunDir), 0.0);
        c += sunColor * (smoothstep(1.0-sunSize, 1.0, d)*1.6 + pow(d, 32.0)*0.35 + pow(d,5.0)*0.08);
        gl_FragColor = vec4(c,1.0); }`
  });
  const m = new THREE.Mesh(new THREE.SphereGeometry(900, 48, 24), mat);
  m.renderOrder = -1;
  return m;
}

// canvas-generated textures (no downloads)
export function canvasTex(w, h, draw, repeat = [1, 1]) {
  const c = document.createElement('canvas'); c.width = w; c.height = h;
  draw(c.getContext('2d'), w, h);
  const t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.SRGBColorSpace;
  t.wrapS = t.wrapT = THREE.RepeatWrapping; t.repeat.set(...repeat);
  t.anisotropy = renderer.capabilities.getMaxAnisotropy();
  return t;
}
export function noise(ctx, w, h, base, amount, n = 9000, size = 2) {
  ctx.fillStyle = base; ctx.fillRect(0, 0, w, h);
  for (let i = 0; i < n; i++) {
    const v = (Math.random() - 0.5) * amount;
    ctx.fillStyle = v > 0 ? `rgba(255,255,255,${v})` : `rgba(0,0,0,${-v})`;
    ctx.fillRect(Math.random() * w, Math.random() * h, size, size);
  }
}
export function windowsTex(lit = 0.45, warm = true) {
  return canvasTex(128, 256, (g, w, h) => {
    g.fillStyle = '#0b0d14'; g.fillRect(0, 0, w, h);
    for (let y = 8; y < h - 8; y += 22) for (let x = 8; x < w - 8; x += 20) {
      const on = Math.random() < lit;
      const hue = warm ? (Math.random() < 0.7 ? '255,196,120' : '170,220,255') : (Math.random() < 0.5 ? '0,229,255' : '255,80,160');
      g.fillStyle = on ? `rgba(${hue},${0.35 + Math.random() * 0.4})` : 'rgba(34,40,54,.7)';
      g.fillRect(x, y, 12, 14);
    }
  });
}

// GPU-cheap particle burst (additive points, CPU-updated)
export class Bursts {
  constructor(scene, max = 900) {
    this.max = max; this.n = 0;
    this.pos = new Float32Array(max * 3); this.vel = new Float32Array(max * 3); this.life = new Float32Array(max);
    this.col = new Float32Array(max * 3);
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.BufferAttribute(this.pos, 3));
    g.setAttribute('color', new THREE.BufferAttribute(this.col, 3));
    const sprite = canvasTex(64, 64, (c) => { const r = c.createRadialGradient(32, 32, 0, 32, 32, 32); r.addColorStop(0, 'rgba(255,255,255,1)'); r.addColorStop(0.35, 'rgba(255,255,255,.55)'); r.addColorStop(1, 'rgba(255,255,255,0)'); c.fillStyle = r; c.fillRect(0, 0, 64, 64); });
    this.pts = new THREE.Points(g, new THREE.PointsMaterial({ size: 0.35, map: sprite, vertexColors: true, transparent: true, depthWrite: false, blending: THREE.AdditiveBlending }));
    this.pts.frustumCulled = false;
    scene.add(this.pts);
    this.life.fill(0);
  }
  emit(p, count, color, speed = 6, up = 2) {
    const c = new THREE.Color(color);
    for (let i = 0; i < count; i++) {
      const j = (this.n++) % this.max;
      this.pos[j * 3] = p.x; this.pos[j * 3 + 1] = p.y; this.pos[j * 3 + 2] = p.z;
      const v = new THREE.Vector3(Math.random() - 0.5, Math.random() - 0.5 + up * 0.15, Math.random() - 0.5).normalize().multiplyScalar(speed * (0.3 + Math.random()));
      this.vel[j * 3] = v.x; this.vel[j * 3 + 1] = v.y; this.vel[j * 3 + 2] = v.z;
      this.life[j] = 0.5 + Math.random() * 0.6;
      const f = 0.6 + Math.random() * 0.4;
      this.col[j * 3] = c.r * f; this.col[j * 3 + 1] = c.g * f; this.col[j * 3 + 2] = c.b * f;
    }
  }
  update(dt) {
    for (let j = 0; j < this.max; j++) {
      if (this.life[j] <= 0) { this.pos[j * 3 + 1] = -999; continue; }
      this.life[j] -= dt;
      this.vel[j * 3 + 1] -= 9 * dt * 0.4;
      for (let a = 0; a < 3; a++) { this.pos[j * 3 + a] += this.vel[j * 3 + a] * dt; this.vel[j * 3 + a] *= 0.985; }
      const f = Math.max(0, this.life[j]) * 1.6;
      this.col[j * 3] *= 0.985; this.col[j * 3 + 1] *= 0.975; this.col[j * 3 + 2] *= 0.975;
      if (f < 0.05) this.life[j] = 0;
    }
    this.pts.geometry.attributes.position.needsUpdate = true;
    this.pts.geometry.attributes.color.needsUpdate = true;
  }
}

export function shadowSun(color, intensity, pos, size = 30, mapSize = 1536) {
  const l = new THREE.DirectionalLight(color, intensity);
  l.position.copy(pos); l.castShadow = true;
  l.shadow.mapSize.set(mapSize, mapSize);
  const c = l.shadow.camera; c.left = -size; c.right = size; c.top = size; c.bottom = -size; c.near = 1; c.far = 160;
  l.shadow.bias = -0.0004; l.shadow.normalBias = 0.03;
  return l;
}
