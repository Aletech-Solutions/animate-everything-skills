// game-vfx post-processing: bloom (UnrealBloomPass), colour grading, chromatic pulse. The EffectComposer is created
// lazily, only when one of these is turned on; without it rendering is a plain renderer.render (no extra cost).
// Grade presets have the same names as the Godot version: glow warm cold noir vibrant dusk none.
import * as THREE from 'three';
import { EffectComposer } from 'three/addons/postprocessing/EffectComposer.js';
import { RenderPass } from 'three/addons/postprocessing/RenderPass.js';
import { UnrealBloomPass } from 'three/addons/postprocessing/UnrealBloomPass.js';
import { OutputPass } from 'three/addons/postprocessing/OutputPass.js';
import { ShaderPass } from 'three/addons/postprocessing/ShaderPass.js';

export const GRADES = {
  glow: { bloom: 0.5, tonemap: 'agx', exposure: 1.0, brightness: 1.0, contrast: 1.05, saturation: 1.05 },
  warm: { bloom: 0.5, tonemap: 'agx', exposure: 1.05, brightness: 1.0, contrast: 1.08, saturation: 1.1, tint: [1.0, 0.92, 0.8] },
  cold: { bloom: 0.45, tonemap: 'agx', exposure: 1.0, brightness: 0.98, contrast: 1.1, saturation: 0.85, tint: [0.82, 0.92, 1.0] },
  noir: { bloom: 0.35, tonemap: 'cineon', exposure: 1.0, brightness: 1.0, contrast: 1.3, saturation: 0.0 },
  vibrant: { bloom: 0.7, tonemap: 'aces', exposure: 1.0, brightness: 1.0, contrast: 1.12, saturation: 1.35 },
  dusk: { bloom: 0.7, tonemap: 'agx', exposure: 0.9, brightness: 0.95, contrast: 1.1, saturation: 1.1, tint: [1.0, 0.8, 0.85] },
  none: { bloom: 0, tonemap: 'aces', exposure: 1.0, brightness: 1.0, contrast: 1.0, saturation: 1.0 },
};
const TONE = { linear: THREE.LinearToneMapping, aces: THREE.ACESFilmicToneMapping, agx: THREE.AgXToneMapping,
  cineon: THREE.CineonToneMapping, neutral: THREE.NeutralToneMapping, none: THREE.NoToneMapping };

// display-space grade + chromatic split, runs after OutputPass (tonemapped sRGB)
const GradeShader = {
  uniforms: { tDiffuse: { value: null }, brightness: { value: 1 }, contrast: { value: 1 }, saturation: { value: 1 },
    tint: { value: new THREE.Vector3(1, 1, 1) }, chroma: { value: 0 } },
  vertexShader: 'varying vec2 vUv; void main(){ vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }',
  fragmentShader: /* glsl */`
    uniform sampler2D tDiffuse; uniform float brightness, contrast, saturation, chroma; uniform vec3 tint; varying vec2 vUv;
    void main() {
      vec2 d = (vUv - 0.5) * chroma * 0.03;
      vec3 c = vec3(texture2D(tDiffuse, vUv + d).r, texture2D(tDiffuse, vUv).g, texture2D(tDiffuse, vUv - d).b);
      c *= brightness;
      c = (c - 0.5) * contrast + 0.5;
      float l = dot(c, vec3(0.2126, 0.7152, 0.0722));
      c = mix(vec3(l), c, saturation) * tint;
      gl_FragColor = vec4(clamp(c, 0.0, 1.0), 1.0);
    }`,
};

export class Post {
  constructor(vfx) { this.vfx = vfx; this.composer = null; this.chroma = 0; this.chromaDecay = 3; this.gradeName = null; this.forceComposer = false; }

  _ensure() {
    if (this.composer) return;
    const { renderer, scene, camera } = this.vfx;
    const size = renderer.getSize(new THREE.Vector2());
    this.composer = new EffectComposer(renderer);            // HalfFloat targets: HDR values > 1 survive for the bloom
    this.composer.setPixelRatio(renderer.getPixelRatio());
    this.composer.setSize(size.x, size.y);
    this.renderPass = new RenderPass(scene, camera);
    this.bloom = new UnrealBloomPass(new THREE.Vector2(size.x, size.y), 0.8, 0.4, 1.0);
    this.bloom.enabled = false;
    this.output = new OutputPass();
    this.gradePass = new ShaderPass(GradeShader);
    this.gradePass.enabled = false;
    this.composer.addPass(this.renderPass);
    this.composer.addPass(this.bloom);
    this.composer.addPass(this.output);
    this.composer.addPass(this.gradePass);
    this._onResize = () => {
      const s = renderer.getSize(new THREE.Vector2());
      this.composer.setPixelRatio(renderer.getPixelRatio());
      this.composer.setSize(s.x, s.y);
    };
    window.addEventListener('resize', this._onResize);
  }

  /** strength (0.5), radius (0.3), threshold (1.0: only HDR > 1 blooms, i.e. particles with energy > 1). */
  enableBloom({ strength = 0.5, radius = 0.3, threshold = 1.0 } = {}) {
    this._ensure();
    Object.assign(this.bloom, { enabled: true, strength, radius, threshold });
    return this.bloom;
  }
  disableBloom() { if (this.bloom) this.bloom.enabled = false; }

  grade(name = 'glow') {
    const g = GRADES[name] || GRADES.glow;
    const r = this.vfx.renderer;
    r.toneMapping = TONE[g.tonemap] ?? THREE.ACESFilmicToneMapping;
    r.toneMappingExposure = g.exposure;
    const needsPass = g.bloom > 0 || g.contrast !== 1 || g.saturation !== 1 || g.brightness !== 1 || g.tint;
    if (needsPass) this._ensure();
    if (this.composer) {
      if (g.bloom > 0) this.enableBloom({ strength: g.bloom, radius: this.bloom.radius || 0.3, threshold: this.bloom.threshold || 1.0 }); else this.disableBloom();
      const u = this.gradePass.uniforms;
      u.brightness.value = g.brightness; u.contrast.value = g.contrast; u.saturation.value = g.saturation;
      u.tint.value.set(...(g.tint || [1, 1, 1]));
      this.gradePass.enabled = true;
      this.output.toneMapping = r.toneMapping;            // OutputPass reads renderer settings each frame; keep in sync
    }
    this.gradeName = name;
    return g;
  }

  chromaticPulse(amount = 1, duration = 0.35) {
    this._ensure();
    this.gradePass.enabled = true;
    this.chroma = Math.max(this.chroma, amount);
    this.chromaDecay = this.chroma / Math.max(duration, 0.01);
  }

  updateReal(dt) {
    if (!this.composer) return;
    if (this.chroma > 0) this.chroma = Math.max(0, this.chroma - this.chromaDecay * dt);
    this.gradePass.uniforms.chroma.value = this.chroma;
  }

  /** Render through the composer when it is active; `plain` is the normal render function. */
  render(plain) {
    if (!this.composer || (!this.bloom.enabled && !this.gradePass.enabled)) { plain(); return; }
    const r = this.vfx.renderer, raw = r.render;
    // app.render() runs the game's onRender hooks then calls renderer.render(scene, camera): swap that one call
    // for the composer (RenderPass inside calls the real renderer.render).
    let used = false;
    r.render = (s, c) => {
      r.render = raw;
      if (used) { raw.call(r, s, c); return; }
      used = true;
      this.renderPass.scene = s; this.renderPass.camera = c;
      this.composer.render();
    };
    try { plain(); } finally { r.render = raw; }
  }

  dispose() {
    if (!this.composer) return;
    window.removeEventListener('resize', this._onResize);
    this.composer.dispose?.();
    this.bloom.dispose?.();
    this.composer = null;
  }
}
