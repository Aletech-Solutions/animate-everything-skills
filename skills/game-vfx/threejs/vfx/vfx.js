// game-vfx for three.js r186 (WebGL2). Same preset names and API shape as the Godot `VFX` autoload.
//
//   import { VFX } from './vfx/vfx.js';
//   const vfx = new VFX(app);                       // app from engine/app.js (hooks update + render), or
//   const vfx = new VFX({ scene, camera, renderer }); // then call vfx.update(dt) yourself and vfx.render() instead of renderer.render
//   await vfx.ready;                                 // textures loaded (optional; effects just appear once loaded)
//   vfx.spawn('explosion', pos);                     // pooled one-shot
//   const fire = vfx.spawn('fire', pos); vfx.stop(fire);          // looping presets run until stopped
//   vfx.spawn('heal_aura', [0, 0, 0], { parent: player });       // follows an Object3D (position is local)
//   vfx.shake(0.4); vfx.hitstop(80); vfx.damageFlash(); await vfx.fadeOut(0.5); vfx.enableBloom();
//   vfx.hitFlash(enemy); vfx.dissolve(enemy, 1.2); vfx.outline(chest, 0xffcc33); vfx.rim(player, 0x44ccff);
//
// Particles: CPU simulation (fixed-step, deterministic with a seed), rendered as camera-facing / velocity-stretched /
// flat quads in ONE InstancedMesh per blend mode (2 draw calls for every particle on screen), texture atlas.
import * as THREE from 'three';
import { DecalGeometry } from 'three/addons/geometries/DecalGeometry.js';
import PRESETS from './presets.js';
import { MeshFX } from './vfx-mesh.js';
import { Trail } from './vfx-trail.js';
import { Post } from './vfx-post.js';

export { Trail };
const ATLAS = ['soft', 'spark', 'smoke', 'star', 'ring', 'flare', 'drop', 'flake'];
const MODE = { camera: 0, stretch: 1, flat: 2 };
const _v = new THREE.Vector3(), _v2 = new THREE.Vector3(), _q = new THREE.Quaternion();

function rng32(seed) {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6D2B79F5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}
const v3 = (a, d = [0, 0, 0]) => (Array.isArray(a) && a.length === 3 ? a : d);

const VERT = /* glsl */`
attribute vec3 iPos;
attribute vec3 iVel;
attribute vec4 iColor;
attribute vec4 iMisc;      // x rotation, y atlas cell, z mode (0 camera, 1 stretch, 2 flat), w size
varying vec2 vUv;
varying vec4 vColor;
void main() {
  vec2 c = position.xy;                        // quad corners -0.5..0.5
  float size = iMisc.w, rot = iMisc.x, mode = iMisc.z;
  if (mode < 0.5) {
    float cs = cos(rot), sn = sin(rot);
    vec4 mv = viewMatrix * vec4(iPos, 1.0);
    mv.xy += vec2(cs * c.x - sn * c.y, sn * c.x + cs * c.y) * size;
    gl_Position = projectionMatrix * mv;
  } else if (mode < 1.5) {
    vec4 mv = viewMatrix * vec4(iPos, 1.0);
    vec2 d = (viewMatrix * vec4(iVel, 0.0)).xy;
    float L = length(d);
    vec2 ax = L > 1e-5 ? d / L : vec2(0.0, 1.0);
    vec2 sd = vec2(-ax.y, ax.x);
    mv.xy += sd * c.x * size + ax * c.y * size * (1.0 + rot);   // for stretch quads iMisc.x holds the stretch factor
    gl_Position = projectionMatrix * mv;
  } else {
    float cs = cos(rot), sn = sin(rot);
    vec3 p = iPos + vec3(cs * c.x - sn * c.y, 0.0, sn * c.x + cs * c.y) * size;
    gl_Position = projectionMatrix * viewMatrix * vec4(p, 1.0);
  }
  float col = mod(iMisc.y, 4.0), row = floor(iMisc.y / 4.0);
  vUv = vec2((col + uv.x) * 0.25, 1.0 - (row + 1.0) * 0.5 + uv.y * 0.5);
  vColor = iColor;
}`;
const FRAG = /* glsl */`
uniform sampler2D map;
varying vec2 vUv;
varying vec4 vColor;
void main() {
  vec4 c = vColor * texture2D(map, vUv);
  if (c.a < 0.002) discard;
  gl_FragColor = c;
  #include <tonemapping_fragment>
  #include <colorspace_fragment>
}`;

/** One InstancedMesh of camera-facing quads for one blend mode. */
class QuadBatch {
  constructor(max, blending, map, renderOrder) {
    const g = new THREE.InstancedBufferGeometry();
    const quad = new THREE.PlaneGeometry(1, 1);
    g.index = quad.index; g.attributes.position = quad.attributes.position; g.attributes.uv = quad.attributes.uv;
    const mk = (n) => new THREE.InstancedBufferAttribute(new Float32Array(max * n), n).setUsage(THREE.DynamicDrawUsage);
    this.aPos = mk(3); this.aVel = mk(3); this.aColor = mk(4); this.aMisc = mk(4);
    g.setAttribute('iPos', this.aPos); g.setAttribute('iVel', this.aVel); g.setAttribute('iColor', this.aColor); g.setAttribute('iMisc', this.aMisc);
    g.instanceCount = 0;
    this.material = new THREE.ShaderMaterial({
      uniforms: { map: { value: map } }, vertexShader: VERT, fragmentShader: FRAG,
      transparent: true, depthWrite: false, blending, toneMapped: true, side: THREE.DoubleSide,   // stretched/flat quads flip winding
    });
    this.mesh = new THREE.Mesh(g, this.material);
    this.mesh.frustumCulled = false;
    this.mesh.renderOrder = renderOrder;
    this.mesh.name = blending === THREE.AdditiveBlending ? 'vfx_particles_add' : 'vfx_particles_alpha';
    this.max = max;
  }
}

export class VFX {
  /**
   * @param appOrCtx  engine app (createApp) or { scene, camera, renderer }
   * @param opts      maxParticles (8000), seed (1), lights (4 pooled PointLights), base (URL of this folder)
   */
  constructor(appOrCtx, { maxParticles = 8000, seed = 1, lights = 4, base = new URL('./', import.meta.url).href } = {}) {
    this.app = appOrCtx.renderer && appOrCtx.onUpdate ? appOrCtx : null;
    this.scene = appOrCtx.scene; this.camera = appOrCtx.camera; this.renderer = appOrCtx.renderer;
    this.presets = structuredClone(PRESETS); delete this.presets._doc;
    this.base = base;
    this.rng = rng32(seed);
    this.time = 0; this.realTime = 0;
    this.max = maxParticles;
    const loader = new THREE.TextureLoader();
    const tex = (name, srgb = true) => new Promise((res) => {
      const t = loader.load(base + 'textures/' + name, () => res(t), undefined, () => res(t));
      if (srgb) t.colorSpace = THREE.SRGBColorSpace;
    });
    this.atlas = null;
    this.textures = {};
    this.ready = Promise.all([tex('atlas.png'), tex('noise.png', false), tex('scorch.png'), tex('footprint.png')]).then(([a, n, s, f]) => {
      a.generateMipmaps = true;
      n.wrapS = n.wrapT = THREE.RepeatWrapping;
      Object.assign(this.textures, { atlas: a, noise: n, scorch: s, footprint: f });
      this.batches.add.material.uniforms.map.value = a;
      this.batches.alpha.material.uniforms.map.value = a;
      return this;
    });
    const placeholder = new THREE.DataTexture(new Uint8Array([255, 255, 255, 0]), 1, 1);
    placeholder.needsUpdate = true;
    this.batches = {
      alpha: new QuadBatch(maxParticles, THREE.NormalBlending, placeholder, 10),
      add: new QuadBatch(maxParticles, THREE.AdditiveBlending, placeholder, 11),
    };
    this.root = new THREE.Group(); this.root.name = 'VFX';
    this.root.add(this.batches.alpha.mesh, this.batches.add.mesh);
    this.scene.add(this.root);
    // particle state (structure of arrays)
    const F = (n = 1) => new Float32Array(maxParticles * n);
    this.p = { pos: F(3), vel: F(3), age: F(), life: F(), size: F(), rot: F(), spin: F(), scale: F(), layer: new Array(maxParticles), alive: 0 };
    this.active = [];            // live effect instances
    this.free = {};              // name -> pooled instance objects
    this.built = 0;
    this._layerCache = new Map();
    // lights: a fixed pool, always in the scene (adding/removing lights recompiles every material)
    this.lights = [];
    for (let i = 0; i < lights; i++) {
      const l = new THREE.PointLight(0xffffff, 0, 5, 2);
      l.userData.owner = null; l.name = 'vfx_light_' + i;
      this.root.add(l); this.lights.push(l);
    }
    // screen effects
    this.trauma = 0; this.shakeMax = 0.35; this.shakeDecay = 1.6; this._shakeT = 0;
    this._hitstop = 0; this.timeScale = 1; this._hitstopScale = 0.02;
    this._vig = 0; this._vigDecay = 2.5; this._fadeTween = null;
    this.mesh = new MeshFX(this);
    this.post = new Post(this);
    this.trails = new Set();
    this.decals = [];
    this.maxDecals = 48;
    this._overlay();
    if (this.app) this._attach(this.app);
  }

  // ===================================================================== particles API
  /** Spawn a preset at `at` (Vector3 or [x,y,z]; local to opts.parent if given). Returns a handle or null.
   *  opts: scale, color (tint, any THREE.Color input), dir (Vector3: effect +Y along it), quaternion, parent (Object3D),
   *  shake (default true), light (default true). */
  spawn(name, at = [0, 0, 0], opts = {}) {
    const p = this.presets[name];
    if (!p) { console.error(`vfx.spawn: unknown preset '${name}'. Known: ${this.names().join(', ')}`); return null; }
    const pool = this.free[name] || (this.free[name] = []);
    const inst = pool.pop() || { id: this.built++, name };
    inst.preset = p; inst.loop = !!p.loop; inst.stopping = false; inst.t = 0;
    inst.scale = opts.scale ?? 1;
    inst.tint = new THREE.Color(opts.color ?? 0xffffff);
    inst.local = new THREE.Vector3().fromArray(at.isVector3 ? at.toArray() : at);
    inst.parent = opts.parent || null;
    inst.quat = new THREE.Quaternion();
    if (opts.quaternion) inst.quat.copy(opts.quaternion);
    else if (opts.dir) inst.quat.setFromUnitVectors(new THREE.Vector3(0, 1, 0), _v.copy(opts.dir).normalize());
    inst.pos = new THREE.Vector3();
    this._place(inst);
    inst.layers = p.layers.map((L) => ({ L: this._layer(L, inst.scale, inst.tint), acc: 0, done: false, delay: L.delay ?? 0 }));
    inst.end = inst.loop ? Infinity : this._duration(p) + 0.1;
    inst.light = null;
    if (p.light && opts.light !== false) inst.light = this._takeLight(inst, p.light);
    this.active.push(inst);
    if (inst.loop && p.preprocess) {            // fill ambient loops before the first frame
      const steps = Math.round(p.preprocess * 30);
      for (let i = 0; i < steps; i++) { this._emit(inst, 1 / 30); this._simulate(1 / 30); }
    }
    if (p.shake && opts.shake !== false) this.shake(p.shake * Math.min(inst.scale, 1.5));
    return inst;
  }

  /** Stop a looping effect (live particles finish, then it returns to the pool). Safe with null / twice. */
  stop(h) {
    if (!h || h.stopping || !this.active.includes(h)) return;
    h.stopping = true;
    let longest = 0;
    for (const l of h.layers) longest = Math.max(longest, l.L.lifeMax);
    h.end = Math.min(h.end, h.t + longest + 0.1);
    h.stopT = h.t;
  }

  /** Stop everything now (level change). */
  clear() { for (const h of [...this.active]) this._recycle(h); this.active.length = 0; this.p.alive = 0; this._upload(); }

  registerPreset(name, data) { this.presets[name] = data; this._layerCache.clear(); }
  names() { return Object.keys(this.presets).sort(); }

  /** { active, pooled, built, particles, decals, trails, trauma, timeScale, byName } */
  stats() {
    const byName = {};
    for (const h of this.active) byName[h.name] = (byName[h.name] || 0) + 1;
    let pooled = 0; for (const k in this.free) pooled += this.free[k].length;
    return { active: this.active.length, pooled, built: this.built, particles: this.p.alive, decals: this.decals.length,
      trails: this.trails.size, trauma: +this.trauma.toFixed(3), timeScale: this.timeScale, byName };
  }

  // ===================================================================== trails / decals
  /** Ribbon between two sockets (weapon), or one socket + opts.width (projectile). Returns the Trail; trail.emitting = false
   *  lets it shrink away, vfx.removeTrail(t) disposes it. opts: length, subdivide, width, colorStart, colorEnd, energy, blend. */
  trail(socketA, socketB = null, opts = {}) {
    const t = new Trail(this, socketA, socketB, opts);
    this.trails.add(t); this.root.add(t.mesh);
    return t;
  }
  removeTrail(t) { t.dispose(); this.trails.delete(t); }

  /** Projected decal on `mesh` (DecalGeometry) at a world point with a surface normal. kind: 'scorch' | 'footprint' | a Texture.
   *  Fades out over the last second of `life`. Ring buffer of maxDecals. */
  decal(mesh, kind = 'scorch', at, normal = new THREE.Vector3(0, 1, 0), size = 1.5, life = 12, yaw = null) {
    const point = at.isVector3 ? at : new THREE.Vector3().fromArray(at);
    const n = normal.isVector3 ? normal.clone().normalize() : new THREE.Vector3().fromArray(normal).normalize();
    const helper = new THREE.Object3D();
    helper.position.copy(point); helper.lookAt(point.clone().add(n));
    helper.rotateZ(yaw ?? this.rng() * Math.PI * 2);
    const geo = new DecalGeometry(mesh, point, helper.rotation, new THREE.Vector3(size, size, size));
    const map = kind.isTexture ? kind : this.textures[kind];
    const mat = new THREE.MeshStandardMaterial({ map, transparent: true, depthWrite: false, polygonOffset: true,
      polygonOffsetFactor: -4, roughness: 1 });
    const m = new THREE.Mesh(geo, mat);
    m.name = 'vfx_decal'; m.renderOrder = 1;
    this.root.add(m);
    if (this.decals.length >= this.maxDecals) this._dropDecal(this.decals.shift());
    this.decals.push({ mesh: m, end: this.time + life });
    return m;
  }
  _dropDecal(d) { d.mesh.removeFromParent(); d.mesh.geometry.dispose(); d.mesh.material.dispose(); }

  // ===================================================================== mesh effects (see vfx-mesh.js)
  hitFlash(obj, color = 0xffffff, duration = 0.12) { return this.mesh.hitFlash(obj, color, duration); }
  outline(obj, color = 0xffcc33, width = 0.03) { return this.mesh.outline(obj, color, width); }
  clearOutline(obj) { this.mesh.clear(obj, 'outline'); }
  rim(obj, color = 0x4dccff, strength = 1.5, power = 2.5, pulseSpeed = 0) { return this.mesh.rim(obj, color, strength, power, pulseSpeed); }
  clearRim(obj) { this.mesh.clear(obj, 'rim'); }
  /** Returns a Promise resolved at the end. opts: edgeColor, edgeWidth, reverse (spawn-in), remove (removeFromParent), hide (default). */
  dissolve(obj, duration = 1, opts = {}) { return this.mesh.dissolve(obj, duration, opts); }
  toon(obj, steps = 3, opts = {}) { return this.mesh.toon(obj, steps, opts); }
  applyWind(obj, opts = {}) { return this.mesh.applyWind(obj, opts); }
  restoreMaterials(obj) { this.mesh.restore(obj); }
  makeWater(size = [10, 10], opts = {}) { return this.mesh.makeWater(size, opts); }
  makeShield(radius = 1.2, color = 0x4db3ff) { return this.mesh.makeShield(radius, color); }
  shieldHit(shield, worldPoint, duration = 0.6) { this.mesh.shieldHit(shield, worldPoint, duration); }

  // ===================================================================== screen effects
  /** Camera shake trauma 0..1 (0.15 light hit, 0.4 heavy, 0.7 explosion). Applied only while rendering, so it never
   *  fights a follow camera that sets camera.position every tick. */
  shake(amount = 0.3) { this.trauma = Math.min(1, this.trauma + amount); }
  /** Freeze the game for `ms` (game update runs at `scale` speed, default 0.02). Repeated calls extend. */
  hitstop(ms = 70, scale = 0.02) { this._hitstop = Math.max(this._hitstop, ms / 1000); this._hitstopScale = scale; this.timeScale = scale; }
  /** Red (or `color`) screen-edge flash fading out in `duration` s. */
  damageFlash(amount = 0.7, duration = 0.45, color = '#d90000') {
    this._vigColor(color); this._vig = Math.max(this._vig, amount); this._vigDecay = this._vig / Math.max(duration, 0.01);
  }
  /** Hold a vignette (low health). 0 = off. */
  setVignette(amount, color = '#d90000') { this._vigColor(color); this._vig = amount; this._vigDecay = 0; }
  /** Fade the screen to `alpha` in `duration` s (game time is not needed: real time). Returns a Promise. */
  fade(alpha = 1, duration = 0.5, color = '#000') {
    this._fadeEl.style.background = color;
    const from = +this._fadeEl.style.opacity || 0;
    return new Promise((res) => { this._fadeTween = { from, to: alpha, t: 0, d: Math.max(duration, 1e-3), res }; });
  }
  fadeOut(duration = 0.5, color = '#000') { return this.fade(1, duration, color); }
  fadeIn(duration = 0.5) { return this.fade(0, duration, this._fadeEl.style.background); }
  /** Bloom via EffectComposer + UnrealBloomPass (vendored addons). Particles with energy > 1 are what blooms. */
  enableBloom(opts = {}) { return this.post.enableBloom(opts); }
  disableBloom() { this.post.disableBloom(); }
  /** Tonemapping + colour grade preset: glow | warm | cold | noir | vibrant | dusk | none (same names as Godot). */
  grade(name = 'glow') { return this.post.grade(name); }
  /** Radial RGB split pulse (enables the composer). */
  chromaticPulse(amount = 1, duration = 0.35) { this.post.chromaticPulse(amount, duration); }

  // ===================================================================== frame hooks
  /** Advance effects by dt (game time). Called automatically when constructed with an app. */
  update(dt) {
    this.time += dt;
    for (let i = this.active.length - 1; i >= 0; i--) {
      const h = this.active[i];
      h.t += dt;
      this._place(h);
      if (!h.stopping) this._emit(h, dt);
      if (h.light) this._updateLight(h);
      if (h.t >= h.end) { this._recycle(h); this.active.splice(i, 1); }
    }
    this._simulate(dt);
    for (const t of this.trails) t.update(dt);
    for (let i = this.decals.length - 1; i >= 0; i--) {
      const d = this.decals[i], left = d.end - this.time;
      if (left <= 0) { this._dropDecal(d); this.decals.splice(i, 1); } else if (left < 1) d.mesh.material.opacity = left;
    }
    this.mesh.update(dt);
  }

  /** Real-time part (shake, hit-stop timer, vignette, fade). Called by the app hook with the unscaled tick dt. */
  updateReal(dt) {
    this.realTime += dt;
    if (this._hitstop > 0) { this._hitstop -= dt; if (this._hitstop <= 0) { this._hitstop = 0; this.timeScale = 1; } }
    if (this.trauma > 0) { this._shakeT += dt; this.trauma = Math.max(0, this.trauma - this.shakeDecay * dt); }
    if (this._vig > 0) { this._vig = Math.max(0, this._vig - this._vigDecay * dt); }
    this._vigEl.style.opacity = this._vig.toFixed(3);
    this._vigEl.style.display = this._vig > 0 ? 'block' : 'none';
    const f = this._fadeTween;
    if (f) {
      f.t += dt;
      const k = Math.min(1, f.t / f.d);
      this._fadeEl.style.opacity = (f.from + (f.to - f.from) * k).toFixed(3);
      this._fadeEl.style.display = +this._fadeEl.style.opacity > 0.001 ? 'block' : 'none';
      if (k >= 1) { this._fadeTween = null; f.res(); }
    }
    this.post.updateReal(dt);
  }

  /** Render with shake + post. Use instead of renderer.render(scene, camera) when not constructed with an app. */
  render() { this._withShake(() => this.post.render(() => this.renderer.render(this.scene, this.camera))); }

  // ===================================================================== internals
  _attach(app) {
    app.onUpdate((dt) => this.update(dt));
    const origUpdate = app.update.bind(app);
    app.update = (dt = app.fixedDt) => { this.updateReal(dt); origUpdate(dt * this.timeScale); };
    const origRender = app.render.bind(app);
    app.render = () => this._withShake(() => this.post.render(origRender));
  }

  _withShake(fn) {
    if (this.trauma <= 0) { this._upload(); fn(); return; }
    const cam = this.camera, k = this.trauma * this.trauma * this.shakeMax, t = this._shakeT;
    const ox = k * (Math.sin(t * 41.0) * 0.6 + Math.sin(t * 23.7 + 1.3) * 0.4);
    const oy = k * (Math.sin(t * 37.3 + 2.1) * 0.6 + Math.sin(t * 19.1 + 0.4) * 0.4);
    const saved = cam.position.clone();
    cam.updateMatrixWorld();
    _v.setFromMatrixColumn(cam.matrixWorld, 0).multiplyScalar(ox);
    _v2.setFromMatrixColumn(cam.matrixWorld, 1).multiplyScalar(oy);
    cam.position.add(_v).add(_v2);
    cam.updateMatrixWorld();
    this.shakeOffset = [ox, oy];
    this._upload();
    try { fn(); } finally { cam.position.copy(saved); cam.updateMatrixWorld(); }
  }

  _place(h) {
    if (h.preset.follow_camera) { h.pos.copy(this.camera.position); return; }
    if (h.parent) { h.parent.updateWorldMatrix(true, false); h.pos.copy(h.local).applyMatrix4(h.parent.matrixWorld); }
    else h.pos.copy(h.local);
  }

  _duration(p) {
    if (p.duration) return p.duration;
    let d = 0; for (const L of p.layers) d = Math.max(d, (L.delay ?? 0) + L.lifetime[1]);
    return d;
  }

  /** Pre-resolve a layer (colour LUT in linear space with energy + tint, scaled numbers). Cached per scale/tint. */
  _layer(L, s, tint) {
    const key = L; const sub = s + '|' + tint.getHexString();
    let m = this._layerCache.get(key); if (!m) { m = new Map(); this._layerCache.set(key, m); }
    if (m.has(sub)) return m.get(sub);
    const blend = L.blend === 'alpha' ? 'alpha' : 'add';
    const energy = blend === 'add' ? (L.energy ?? 1) : 1;
    const N = 32, lut = new Float32Array(N * 4), stops = L.colors.map(([t, hex]) => {
      const h = hex.replace('#', '');
      const c = new THREE.Color('#' + h.slice(0, 6));            // sRGB hex -> linear working space
      return [t, c.r * tint.r, c.g * tint.g, c.b * tint.b, h.length >= 8 ? parseInt(h.slice(6, 8), 16) / 255 : 1];
    });
    for (let i = 0; i < N; i++) {
      const t = i / (N - 1);
      let j = 0; while (j < stops.length - 2 && t > stops[j + 1][0]) j++;
      const a = stops[j], b = stops[Math.min(j + 1, stops.length - 1)];
      const k = b[0] > a[0] ? Math.min(1, Math.max(0, (t - a[0]) / (b[0] - a[0]))) : 0;
      for (let c = 0; c < 4; c++) lut[i * 4 + c] = (a[c + 1] + (b[c + 1] - a[c + 1]) * k) * (c < 3 ? energy : 1);
    }
    const sh = L.shape || { type: 'point' };
    const r = {
      src: L, blend, lut, cell: Math.max(0, ATLAS.indexOf(L.tex)), mode: MODE[L.billboard || 'camera'] ?? 0,
      lifeMin: L.lifetime[0], lifeMax: Math.max(L.lifetime[1], 0.01), count: L.count ?? 1, rate: L.rate ?? 0,
      shape: sh.type || 'point', radius: (sh.radius ?? 0.5) * s, surface: !!sh.surface, box: v3(sh.size, [1, 1, 1]).map((x) => x * s * 0.5),
      offset: v3(L.offset).map((x) => x * s), dir: new THREE.Vector3(...v3(L.dir, [0, 1, 0])).normalize(),
      spread: THREE.MathUtils.degToRad(L.spread ?? 0), speed: (L.speed || [0, 0]).map((x) => x * s),
      gravity: v3(L.gravity).map((x) => x * s), drag: (L.drag ?? 0) * s, radial: L.radial ? L.radial.map((x) => x * s) : null,
      size0: L.size[0] * s, size1: L.size[1] * s, sizeRand: L.size_rand ?? 0.25,
      spin: L.spin ? L.spin.map(THREE.MathUtils.degToRad) : null, stretch: L.stretch ?? 0, turbulence: L.turbulence ?? 0,
    };
    m.set(sub, r);
    return r;
  }

  _emit(h, dt) {
    for (const l of h.layers) {
      const L = l.L;
      if (h.loop) {
        if (h.t < l.delay) continue;
        l.acc += L.rate * dt;
        const n = Math.floor(l.acc); l.acc -= n;
        for (let i = 0; i < n; i++) this._spawnParticle(h, L);
      } else if (!l.done && h.t >= l.delay) {
        l.done = true;
        for (let i = 0; i < L.count; i++) this._spawnParticle(h, L);
      }
    }
  }

  _spawnParticle(h, L) {
    const P = this.p; if (P.alive >= this.max) return;
    const i = P.alive++, R = this.rng;
    // emission point (local), then orientation + position
    let x = 0, y = 0, z = 0;
    if (L.shape === 'sphere') {
      const u = R() * 2 - 1, th = R() * Math.PI * 2, s = Math.sqrt(1 - u * u), rr = L.surface ? L.radius : L.radius * Math.cbrt(R());
      x = s * Math.cos(th) * rr; y = u * rr; z = s * Math.sin(th) * rr;
    } else if (L.shape === 'box') {
      x = (R() * 2 - 1) * L.box[0]; y = (R() * 2 - 1) * L.box[1]; z = (R() * 2 - 1) * L.box[2];
    } else if (L.shape === 'ring') {
      const th = R() * Math.PI * 2, rr = L.radius * (0.85 + 0.15 * R());
      x = Math.cos(th) * rr; z = Math.sin(th) * rr;
    }
    _v.set(x + L.offset[0], y + L.offset[1], z + L.offset[2]).applyQuaternion(h.quat).add(h.pos);
    P.pos[i * 3] = _v.x; P.pos[i * 3 + 1] = _v.y; P.pos[i * 3 + 2] = _v.z;
    // direction inside a cone of half-angle `spread` around dir
    const cosT = 1 - R() * (1 - Math.cos(L.spread)), sinT = Math.sqrt(Math.max(0, 1 - cosT * cosT)), ph = R() * Math.PI * 2;
    _v2.set(sinT * Math.cos(ph), cosT, sinT * Math.sin(ph));
    _q.setFromUnitVectors(new THREE.Vector3(0, 1, 0), L.dir);
    _v2.applyQuaternion(_q).applyQuaternion(h.quat);
    const sp = L.speed[0] + (L.speed[1] - L.speed[0]) * R();
    P.vel[i * 3] = _v2.x * sp; P.vel[i * 3 + 1] = _v2.y * sp; P.vel[i * 3 + 2] = _v2.z * sp;
    P.age[i] = 0; P.life[i] = L.lifeMin + (L.lifeMax - L.lifeMin) * R();
    P.size[i] = 1 + (R() - 0.5) * L.sizeRand;
    P.rot[i] = L.spin ? R() * Math.PI * 2 : 0;
    P.spin[i] = L.spin ? L.spin[0] + (L.spin[1] - L.spin[0]) * R() : 0;
    P.scale[i] = R();                                     // per-particle random (radial speed pick)
    P.layer[i] = { L, cx: h.pos.x, cy: h.pos.y, cz: h.pos.z };
  }

  _simulate(dt) {
    const P = this.p, pos = P.pos, vel = P.vel;
    for (let i = 0; i < P.alive; i++) {
      P.age[i] += dt;
      if (P.age[i] >= P.life[i]) {                      // kill: move the last particle into this slot
        const j = --P.alive;
        if (i !== j) {
          for (let c = 0; c < 3; c++) { pos[i * 3 + c] = pos[j * 3 + c]; vel[i * 3 + c] = vel[j * 3 + c]; }
          P.age[i] = P.age[j]; P.life[i] = P.life[j]; P.size[i] = P.size[j]; P.rot[i] = P.rot[j]; P.spin[i] = P.spin[j];
          P.scale[i] = P.scale[j]; P.layer[i] = P.layer[j];
        }
        P.layer[j] = undefined;
        i--; continue;
      }
      const { L } = P.layer[i];
      let vx = vel[i * 3] + L.gravity[0] * dt, vy = vel[i * 3 + 1] + L.gravity[1] * dt, vz = vel[i * 3 + 2] + L.gravity[2] * dt;
      if (L.drag > 0) {
        const s = Math.hypot(vx, vy, vz);
        if (s > 0) { const k = Math.max(0, s - L.drag * dt) / s; vx *= k; vy *= k; vz *= k; }
      }
      if (L.turbulence > 0) {                           // redirect velocity along a smooth noise field (Godot-like)
        const t = this.time, px = pos[i * 3], py = pos[i * 3 + 1], pz = pos[i * 3 + 2];
        const nx = Math.sin(py * 1.7 + t * 1.3) + Math.sin(pz * 2.3 - t), ny = Math.sin(pz * 1.9 + t * 1.1) + Math.sin(px * 2.1 + t * 0.7);
        const nz = Math.sin(px * 1.5 - t * 1.2) + Math.sin(py * 2.7 + t * 0.9);
        const nl = Math.hypot(nx, ny, nz) || 1, s = Math.hypot(vx, vy, vz), w = Math.min(1, L.turbulence * 0.06 * dt * 60);
        vx += (nx / nl * s - vx) * w; vy += (ny / nl * s - vy) * w; vz += (nz / nl * s - vz) * w;
      }
      vel[i * 3] = vx; vel[i * 3 + 1] = vy; vel[i * 3 + 2] = vz;
      let mx = vx, my = vy, mz = vz;
      if (L.radial) {                                   // constant speed away from (+) / toward (-) the emit centre
        const c = P.layer[i];
        const dx = pos[i * 3] - c.cx, dy = pos[i * 3 + 1] - c.cy, dz = pos[i * 3 + 2] - c.cz, d = Math.hypot(dx, dy, dz);
        if (d > 1e-4) { const r = (L.radial[0] + (L.radial[1] - L.radial[0]) * P.scale[i]) / d; mx += dx * r; my += dy * r; mz += dz * r; }
      }
      pos[i * 3] += mx * dt; pos[i * 3 + 1] += my * dt; pos[i * 3 + 2] += mz * dt;
      P.rot[i] += P.spin[i] * dt;
    }
  }

  /** Write live particles into the two instanced batches (alpha ones sorted back to front). */
  _upload() {
    const P = this.p, B = this.batches, cam = this.camera;
    const counts = { add: 0, alpha: 0 };
    const alphaIdx = [];
    for (let i = 0; i < P.alive; i++) if (P.layer[i].L.blend === 'alpha') alphaIdx.push(i);
    if (alphaIdx.length > 1) {
      const cx = cam.position.x, cy = cam.position.y, cz = cam.position.z, pos = P.pos;
      const d = new Float32Array(P.alive);
      for (const i of alphaIdx) d[i] = (pos[i * 3] - cx) ** 2 + (pos[i * 3 + 1] - cy) ** 2 + (pos[i * 3 + 2] - cz) ** 2;
      alphaIdx.sort((a, b) => d[b] - d[a]);
    }
    const write = (i) => {
      const L = P.layer[i].L, b = B[L.blend], n = counts[L.blend]++;
      const t = Math.min(0.9999, P.age[i] / P.life[i]);
      const li = Math.floor(t * 31) * 4, lut = L.lut;
      const size = (L.size0 + (L.size1 - L.size0) * t) * P.size[i];
      const ap = b.aPos.array, av = b.aVel.array, ac = b.aColor.array, am = b.aMisc.array, n3 = n * 3, n4 = n * 4, i3 = i * 3;
      ap[n3] = P.pos[i3]; ap[n3 + 1] = P.pos[i3 + 1]; ap[n3 + 2] = P.pos[i3 + 2];
      av[n3] = P.vel[i3]; av[n3 + 1] = P.vel[i3 + 1]; av[n3 + 2] = P.vel[i3 + 2];
      ac[n4] = lut[li]; ac[n4 + 1] = lut[li + 1]; ac[n4 + 2] = lut[li + 2]; ac[n4 + 3] = lut[li + 3];
      am[n4] = L.mode === 1 ? L.stretch : P.rot[i]; am[n4 + 1] = L.cell; am[n4 + 2] = L.mode; am[n4 + 3] = size;
    };
    for (const i of alphaIdx) write(i);
    for (let i = 0; i < P.alive; i++) if (P.layer[i].L.blend === 'add') write(i);
    for (const k of ['add', 'alpha']) {
      const b = B[k];
      b.mesh.geometry.instanceCount = counts[k];
      b.mesh.visible = counts[k] > 0;
      for (const a of [b.aPos, b.aVel, b.aColor, b.aMisc]) {
        a.clearUpdateRanges(); a.addUpdateRange(0, counts[k] * a.itemSize); a.needsUpdate = true;
      }
    }
  }

  _recycle(h) {
    if (h.light) { h.light.intensity = 0; h.light.userData.owner = null; h.light = null; }
    h.parent = null; h.layers = null;
    (this.free[h.name] || (this.free[h.name] = [])).push(h);
  }

  _takeLight(h, def) {
    const l = this.lights.find((x) => !x.userData.owner) ||
      this.lights.reduce((a, b) => (a.userData.owner.t > b.userData.owner.t ? a : b));     // steal the oldest
    if (l.userData.owner) l.userData.owner.light = null;
    l.userData.owner = h;
    l.color.set(def.color || '#ffffff');
    l.distance = (def.range ?? 5) * h.scale;
    l.userData.def = def;
    l.userData.energy = (def.energy ?? 4) * 0.25;          // presets use Godot-like energy; ~candela here (decay 2)
    l.intensity = l.userData.energy;
    l.position.copy(h.pos).y += 0.3 * h.scale;
    return l;
  }

  _updateLight(h) {
    const l = h.light, def = l.userData.def, e = l.userData.energy;
    l.position.copy(h.pos).y += 0.3 * h.scale;
    if (h.loop && !h.stopping) {
      const fl = def.flicker ?? 0;
      l.intensity = e * (1 - fl * 0.5 + fl * 0.5 * Math.sin(this.time * 23) * Math.sin(this.time * 7.3 + 1));
    } else {
      const t0 = h.stopping ? h.stopT : 0, dur = h.stopping ? 0.3 : (def.time || 0.3);
      l.intensity = e * Math.max(0, 1 - (h.t - t0) / dur);
    }
  }

  _overlay() {
    const parent = this.renderer.domElement.parentElement || document.body;
    const mk = (css) => { const d = document.createElement('div'); d.style.cssText = 'position:fixed;inset:0;pointer-events:none;display:none;' + css; parent.appendChild(d); return d; };
    this._vigEl = mk('z-index:5;opacity:0;');
    this._fadeEl = mk('z-index:6;opacity:0;background:#000;');
    this._vigColor('#d90000');
  }
  _vigColor(c) {
    const col = new THREE.Color(c).getStyle();
    this._vigEl.style.background = `radial-gradient(ellipse at center, transparent 35%, ${col.replace('rgb(', 'rgba(').replace(')', ',0.55)')} 75%, ${col} 110%)`;
  }

  /** Free GPU resources and remove everything (call when leaving the game). */
  dispose() {
    this.clear();
    for (const t of [...this.trails]) this.removeTrail(t);
    for (const d of this.decals) this._dropDecal(d);
    this.decals.length = 0;
    for (const b of Object.values(this.batches)) { b.mesh.geometry.dispose(); b.material.dispose(); }
    this.root.removeFromParent();
    this.post.dispose();
    this._vigEl.remove(); this._fadeEl.remove();
  }
}
