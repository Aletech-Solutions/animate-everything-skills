# three.js VFX API (src/vfx/vfx.js)

```js
  constructor(max, blending, map, renderOrder) {
  /**
  constructor(appOrCtx, { maxParticles = 8000, seed = 1, lights = 4, base = new URL('./', import.meta.url).href } = {}) {
  /** Spawn a preset at `at` (Vector3 or [x,y,z]; local to opts.parent if given). Returns a handle or null.
  spawn(name, at = [0, 0, 0], opts = {}) {
  /** Stop a looping effect (live particles finish, then it returns to the pool). Safe with null / twice. */
  stop(h) {
  /** Stop everything now (level change). */
  clear() { for (const h of [...this.active]) this._recycle(h); this.active.length = 0; this.p.alive = 0; this._upload(); }
  registerPreset(name, data) { this.presets[name] = data; this._layerCache.clear(); }
  names() { return Object.keys(this.presets).sort(); }
  /** { active, pooled, built, particles, decals, trails, trauma, timeScale, byName } */
  stats() {
  /** Ribbon between two sockets (weapon), or one socket + opts.width (projectile). Returns the Trail; trail.emitting = false
  trail(socketA, socketB = null, opts = {}) {
  removeTrail(t) { t.dispose(); this.trails.delete(t); }
  /** Projected decal on `mesh` (DecalGeometry) at a world point with a surface normal. kind: 'scorch' | 'footprint' | a Texture.
  decal(mesh, kind = 'scorch', at, normal = new THREE.Vector3(0, 1, 0), size = 1.5, life = 12, yaw = null) {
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
  /** Camera shake trauma 0..1 (0.15 light hit, 0.4 heavy, 0.7 explosion). Applied only while rendering, so it never
  shake(amount = 0.3) { this.trauma = Math.min(1, this.trauma + amount); }
  /** Freeze the game for `ms` (game update runs at `scale` speed, default 0.02). Repeated calls extend. */
  hitstop(ms = 70, scale = 0.02) { this._hitstop = Math.max(this._hitstop, ms / 1000); this._hitstopScale = scale; this.timeScale = scale; }
  /** Red (or `color`) screen-edge flash fading out in `duration` s. */
  damageFlash(amount = 0.7, duration = 0.45, color = '#d90000') {
  /** Hold a vignette (low health). 0 = off. */
  setVignette(amount, color = '#d90000') { this._vigColor(color); this._vig = amount; this._vigDecay = 0; }
  /** Fade the screen to `alpha` in `duration` s (game time is not needed: real time). Returns a Promise. */
  fade(alpha = 1, duration = 0.5, color = '#000') {
  fadeOut(duration = 0.5, color = '#000') { return this.fade(1, duration, color); }
  fadeIn(duration = 0.5) { return this.fade(0, duration, this._fadeEl.style.background); }
  /** Bloom via EffectComposer + UnrealBloomPass (vendored addons). Particles with energy > 1 are what blooms. */
  enableBloom(opts = {}) { return this.post.enableBloom(opts); }
  disableBloom() { this.post.disableBloom(); }
  /** Tonemapping + colour grade preset: glow | warm | cold | noir | vibrant | dusk | none (same names as Godot). */
  grade(name = 'glow') { return this.post.grade(name); }
  /** Radial RGB split pulse (enables the composer). */
  chromaticPulse(amount = 1, duration = 0.35) { this.post.chromaticPulse(amount, duration); }
  /** Advance effects by dt (game time). Called automatically when constructed with an app. */
  update(dt) {
  /** Real-time part (shake, hit-stop timer, vignette, fade). Called by the app hook with the unscaled tick dt. */
  updateReal(dt) {
  /** Render with shake + post. Use instead of renderer.render(scene, camera) when not constructed with an app. */
  render() { this._withShake(() => this.post.render(() => this.renderer.render(this.scene, this.camera))); }
  /** Pre-resolve a layer (colour LUT in linear space with energy + tint, scaled numbers). Cached per scale/tint. */
  /** Write live particles into the two instanced batches (alpha ones sorted back to front). */
  /** Free GPU resources and remove everything (call when leaving the game). */
  dispose() {
```

Fields: presets, time, timeScale, trauma, shakeMax, shakeDecay, maxDecals, lights (pool of 4 PointLights), p.alive (live particles), batches.add/alpha (the 2 InstancedMeshes), textures {atlas, noise, scorch, footprint}.
Trail (vfx-trail.js): emitting, sampleCount(), clear(), dispose(). Post (vfx-post.js): GRADES, enableBloom({strength, radius, threshold}), grade(name), chromaticPulse().
