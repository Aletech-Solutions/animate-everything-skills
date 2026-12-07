// assets.js - one place that loads glTF (incl. Draco, Meshopt, KTX2-compressed files), textures and JSON,
// caches them, and drives the #loading overlay. Paths are relative to index.html.
//   const assets = new Assets(app.renderer);
//   const gltf = await assets.gltf('assets/level.glb');        // gltf.scene, gltf.animations
//   const tex = await assets.texture('assets/albedo.png', { srgb: true, repeat: 4 });
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { DRACOLoader } from 'three/addons/loaders/DRACOLoader.js';
import { KTX2Loader } from 'three/addons/loaders/KTX2Loader.js';
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js';

const LIBS = new URL('../../vendor/three/addons/libs/', import.meta.url).href;   // works from any page depth

export class Assets {
  constructor(renderer, { overlay = document.getElementById('loading') } = {}) {
    this.cache = new Map();
    this.overlay = overlay;
    this.manager = new THREE.LoadingManager();
    this.manager.onProgress = (url, loaded, total) => this.progress(loaded, total, url);
    this.manager.onError = (url) => console.error(`[assets] failed to load ${url}`);

    this.draco = new DRACOLoader(this.manager).setDecoderPath(LIBS + 'draco/gltf/');
    this.ktx2 = new KTX2Loader(this.manager).setTranscoderPath(LIBS + 'basis/').detectSupport(renderer);
    this.gltfLoader = new GLTFLoader(this.manager)
      .setDRACOLoader(this.draco)
      .setKTX2Loader(this.ktx2)
      .setMeshoptDecoder(MeshoptDecoder);
    this.texLoader = new THREE.TextureLoader(this.manager);
    this.bytes = { loaded: 0, total: 0 };
  }

  progress(loaded, total, url = '') {
    if (!this.overlay) return;
    const pct = total ? Math.round((loaded / total) * 100) : 0;
    const bar = this.overlay.querySelector('.bar > div');
    const txt = this.overlay.querySelector('.txt');
    if (bar) bar.style.width = pct + '%';
    if (txt) txt.textContent = `Loading ${pct}%  ${url.split('/').pop()}`;
  }

  _once(key, make) {
    if (!this.cache.has(key)) this.cache.set(key, make().catch((e) => { this.cache.delete(key); throw e; }));
    return this.cache.get(key);
  }

  /** Load a .glb/.gltf once. Cached: two calls return the SAME gltf - clone skinned scenes with SkeletonUtils.clone. */
  gltf(url, onBytes) {
    return this._once('gltf:' + url, () => this.gltfLoader.loadAsync(url, (e) => {
      if (e.lengthComputable && onBytes) onBytes(e.loaded, e.total);
    }));
  }

  /** Color maps need srgb: true (albedo / baseColor / emissive); data maps (normal, roughness, AO) must not. */
  texture(url, { srgb = true, repeat = null, flipY = true, anisotropy = 8 } = {}) {
    return this._once(`tex:${url}:${srgb}:${repeat}`, async () => {
      const t = url.endsWith('.ktx2') ? await this.ktx2.loadAsync(url) : await this.texLoader.loadAsync(url);
      t.colorSpace = srgb ? THREE.SRGBColorSpace : THREE.NoColorSpace;
      if (!url.endsWith('.ktx2')) t.flipY = flipY;
      t.anisotropy = anisotropy;
      if (repeat) { t.wrapS = t.wrapT = THREE.RepeatWrapping; t.repeat.set(...[].concat(repeat, repeat).slice(0, 2)); }
      return t;
    });
  }

  json(url) {
    return this._once('json:' + url, async () => {
      const r = await fetch(url);
      if (!r.ok) throw new Error(`[assets] ${url}: HTTP ${r.status}`);
      return r.json();
    });
  }

  /** Same as json() but resolves to null instead of throwing when the file is missing (still logs a 404). */
  async optionalJson(url) { try { return await this.json(url); } catch { return null; } }
}
