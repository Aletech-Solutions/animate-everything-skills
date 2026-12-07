// game-vfx mesh effects for three.js r186: hit flash, outline, rim (overlay meshes that share the geometry and, for
// SkinnedMesh, the skeleton: the original material is never touched), dissolve + wind (onBeforeCompile on a per-mesh
// clone of the material, so PBR lighting stays), toon (MeshToonMaterial), water and shield (ShaderMaterial).
import * as THREE from 'three';

const OVERLAY_VERT = /* glsl */`
#include <common>
#include <skinning_pars_vertex>
uniform float uPush;
varying vec3 vN;
varying vec3 vV;
void main() {
  #include <beginnormal_vertex>
  #include <skinbase_vertex>
  #include <skinnormal_vertex>
  #include <begin_vertex>
  transformed += normalize(objectNormal) * uPush / max(length(modelMatrix[0].xyz), 1e-4);
  #include <skinning_vertex>
  vec4 mv = modelViewMatrix * vec4(transformed, 1.0);
  vN = normalize(normalMatrix * objectNormal);
  vV = normalize(-mv.xyz);
  gl_Position = projectionMatrix * mv;
}`;
const FRAG_FLASH = /* glsl */`
uniform vec3 uColor; uniform float uAmount;
void main() {
  gl_FragColor = vec4(uColor, uAmount);
  #include <colorspace_fragment>
}`;
const FRAG_OUTLINE = /* glsl */`
uniform vec3 uColor;
void main() {
  gl_FragColor = vec4(uColor, 1.0);
  #include <colorspace_fragment>
}`;
const FRAG_RIM = /* glsl */`
uniform vec3 uColor; uniform float uPower, uStrength, uPulse, uTime; varying vec3 vN; varying vec3 vV;
void main() {
  float f = pow(1.0 - clamp(dot(normalize(vN), normalize(vV)), 0.0, 1.0), uPower);
  float p = uPulse > 0.0 ? 0.65 + 0.35 * sin(uTime * uPulse) : 1.0;
  gl_FragColor = vec4(uColor * uStrength * p * f, 1.0);
  #include <tonemapping_fragment>
  #include <colorspace_fragment>
}`;

function meshesOf(obj) {
  const out = [];
  obj.traverse((o) => { if ((o.isMesh || o.isSkinnedMesh) && !o.userData.vfxOverlay && o.material) out.push(o); });
  return out;
}

export class MeshFX {
  constructor(vfx) { this.vfx = vfx; this.time = 0; this.tweens = []; this.timeUniforms = new Set(); }

  update(dt) {
    this.time += dt;
    for (const u of this.timeUniforms) u.value = this.time;
    for (let i = this.tweens.length - 1; i >= 0; i--) {
      const tw = this.tweens[i];
      tw.t += dt;
      const k = Math.min(1, Math.max(0, (tw.t - (tw.delay || 0)) / tw.d));
      tw.fn(tw.from + (tw.to - tw.from) * k);
      if (tw.t >= (tw.delay || 0) + tw.d) { this.tweens.splice(i, 1); tw.done?.(); }
    }
  }
  _tween(from, to, d, fn, delay = 0) { return new Promise((done) => { this.tweens.push({ from, to, d: Math.max(d, 1e-4), fn, t: 0, delay, done }); fn(from); }); }

  // ---------------------------------------------------------------- overlays (flash / outline / rim)
  _overlayMat(kind, uniforms) {
    const u = { uPush: { value: 0 }, ...uniforms };
    const m = new THREE.ShaderMaterial({ uniforms: u, vertexShader: OVERLAY_VERT,
      fragmentShader: kind === 'flash' ? FRAG_FLASH : kind === 'outline' ? FRAG_OUTLINE : FRAG_RIM });
    if (kind === 'flash') Object.assign(m, { transparent: true, depthWrite: false, depthFunc: THREE.LessEqualDepth,
      polygonOffset: true, polygonOffsetFactor: -1, polygonOffsetUnits: -1 });
    if (kind === 'outline') Object.assign(m, { side: THREE.BackSide });
    if (kind === 'rim') Object.assign(m, { transparent: true, depthWrite: false, blending: THREE.AdditiveBlending,
      polygonOffset: true, polygonOffsetFactor: -1, polygonOffsetUnits: -1 });
    return m;
  }

  _setOverlay(obj, kind, material) {
    for (const mesh of meshesOf(obj)) {
      const key = 'vfx_' + kind;
      const old = mesh.userData[key];
      if (old) { old.removeFromParent(); mesh.userData[key] = null; }
      if (!material) continue;
      const o = mesh.isSkinnedMesh ? new THREE.SkinnedMesh(mesh.geometry, material) : new THREE.Mesh(mesh.geometry, material);
      if (mesh.isSkinnedMesh) { o.bind(mesh.skeleton, mesh.bindMatrix); o.bindMode = mesh.bindMode; }
      o.userData.vfxOverlay = kind;
      o.frustumCulled = false;
      o.renderOrder = kind === 'outline' ? -1 : 5;
      o.castShadow = false; o.receiveShadow = false;
      o.raycast = () => {};
      mesh.add(o);                       // same matrixWorld as the mesh
      mesh.userData[key] = o;
    }
    if (!material) obj.userData['vfx_mat_' + kind] = null; else obj.userData['vfx_mat_' + kind] = material;
  }
  clear(obj, kind) {
    const m = obj.userData['vfx_mat_' + kind];
    this._setOverlay(obj, kind, null);
    m?.dispose();
  }

  hitFlash(obj, color = 0xffffff, duration = 0.12) {
    const mat = this._overlayMat('flash', { uColor: { value: new THREE.Color(color) }, uAmount: { value: 1 } });
    this.clear(obj, 'flash');
    this._setOverlay(obj, 'flash', mat);
    return this._tween(1, 0, duration, (v) => { mat.uniforms.uAmount.value = v; }, duration * 0.35).then(() => {
      if (obj.userData.vfx_mat_flash === mat) this.clear(obj, 'flash');
    });
  }
  outline(obj, color = 0xffcc33, width = 0.03) {
    this.clear(obj, 'outline');
    if (width <= 0) return null;
    const mat = this._overlayMat('outline', { uColor: { value: new THREE.Color(color) } });
    mat.uniforms.uPush.value = width;
    this._setOverlay(obj, 'outline', mat);
    return mat;
  }
  rim(obj, color = 0x4dccff, strength = 1.5, power = 2.5, pulseSpeed = 0) {
    this.clear(obj, 'rim');
    const u = { uColor: { value: new THREE.Color(color) }, uPower: { value: power }, uStrength: { value: strength },
      uPulse: { value: pulseSpeed }, uTime: { value: 0 } };
    this.timeUniforms.add(u.uTime);
    const mat = this._overlayMat('rim', u);
    this._setOverlay(obj, 'rim', mat);
    return mat;
  }

  // ---------------------------------------------------------------- material swaps (dissolve / toon / wind)
  _own(mesh) {                // per-mesh material clone; original kept for restore()
    if (!mesh.userData.vfxOrig) {
      mesh.userData.vfxOrig = mesh.material;
      mesh.material = Array.isArray(mesh.material) ? mesh.material.map((m) => m.clone()) : mesh.material.clone();
    }
    return Array.isArray(mesh.material) ? mesh.material : [mesh.material];
  }
  restore(obj) {
    for (const mesh of meshesOf(obj)) {
      if (!mesh.userData.vfxOrig) continue;
      for (const m of (Array.isArray(mesh.material) ? mesh.material : [mesh.material])) m.dispose();
      mesh.material = mesh.userData.vfxOrig;
      delete mesh.userData.vfxOrig;
    }
  }

  dissolve(obj, duration = 1, { edgeColor = 0xff7319, edgeWidth = 0.08, edgeEnergy = 4, noiseScale = 0.8, reverse = false, remove = false, hide = true } = {}) {
    const U = { uProgress: { value: reverse ? 1 : 0 }, uEdgeColor: { value: new THREE.Color(edgeColor) }, uEdgeWidth: { value: edgeWidth },
      uEdgeEnergy: { value: edgeEnergy }, uNoise: { value: this.vfx.textures.noise }, uNoiseScale: { value: noiseScale } };
    for (const mesh of meshesOf(obj)) {
      for (const m of this._own(mesh)) {
        m.onBeforeCompile = (sh) => {
          Object.assign(sh.uniforms, U);
          sh.vertexShader = 'varying vec3 vDisPos;\n' + sh.vertexShader.replace('#include <project_vertex>',
            '#include <project_vertex>\n  vDisPos = (modelMatrix * vec4(transformed, 1.0)).xyz - modelMatrix[3].xyz;');
          sh.fragmentShader = 'uniform float uProgress, uEdgeWidth, uEdgeEnergy, uNoiseScale; uniform vec3 uEdgeColor; uniform sampler2D uNoise; varying vec3 vDisPos;\n' +
            sh.fragmentShader.replace('#include <clipping_planes_fragment>', `#include <clipping_planes_fragment>
  float dn = 0.5 * (texture2D(uNoise, vDisPos.xy * uNoiseScale).r + texture2D(uNoise, vDisPos.zy * uNoiseScale + vec2(0.37, 0.71)).r);
  dn = clamp((dn - 0.5) * 1.8 + 0.5, 0.0, 1.0);
  float dthr = mix(-uEdgeWidth, 1.001, uProgress);
  if (dn < dthr) discard;
  float dedge = uProgress > 0.0 ? 1.0 - smoothstep(0.0, uEdgeWidth, dn - dthr) : 0.0;`)
              .replace('#include <emissivemap_fragment>', '#include <emissivemap_fragment>\n  totalEmissiveRadiance += uEdgeColor * uEdgeEnergy * dedge;');
        };
        m.customProgramCacheKey = () => 'vfx-dissolve';
        m.needsUpdate = true;
      }
    }
    obj.visible = true;
    return this._tween(reverse ? 1 : 0, reverse ? 0 : 1, duration, (v) => { U.uProgress.value = v; }).then(() => {
      if (reverse) this.restore(obj);
      else if (remove) obj.removeFromParent();
      else if (hide) { obj.visible = false; this.restore(obj); }
    });
  }

  toon(obj, steps = 3, { shadowFloor = 0.25 } = {}) {
    const n = Math.max(2, steps + 1), data = new Uint8Array(n);
    for (let i = 0; i < n; i++) data[i] = Math.round((shadowFloor + (1 - shadowFloor) * (i / (n - 1))) * 255);
    const grad = new THREE.DataTexture(data, n, 1, THREE.RedFormat);
    grad.minFilter = grad.magFilter = THREE.NearestFilter; grad.needsUpdate = true;
    for (const mesh of meshesOf(obj)) {
      if (!mesh.userData.vfxOrig) mesh.userData.vfxOrig = mesh.material;
      const src = Array.isArray(mesh.userData.vfxOrig) ? mesh.userData.vfxOrig : [mesh.userData.vfxOrig];
      const out = src.map((m) => new THREE.MeshToonMaterial({ color: m.color ?? 0xffffff, map: m.map ?? null, gradientMap: grad,
        transparent: m.transparent, alphaTest: m.alphaTest, side: m.side, vertexColors: m.vertexColors }));
      mesh.material = Array.isArray(mesh.userData.vfxOrig) ? out : out[0];
    }
  }

  applyWind(obj, { strength = 0.12, height = 1, speed = 1.8, dir = [1, 0.35] } = {}) {
    const U = { uWindTime: { value: 0 }, uWind: { value: new THREE.Vector4(dir[0], dir[1], strength, speed) }, uWindH: { value: height } };
    this.timeUniforms.add(U.uWindTime);
    for (const mesh of meshesOf(obj)) {
      for (const m of this._own(mesh)) {
        m.onBeforeCompile = (sh) => {
          Object.assign(sh.uniforms, U);
          sh.vertexShader = 'uniform float uWindTime, uWindH; uniform vec4 uWind;\n' + sh.vertexShader.replace('#include <begin_vertex>', `#include <begin_vertex>
  {
    mat4 wm = modelMatrix;
    #ifdef USE_INSTANCING
      wm = modelMatrix * instanceMatrix;
    #endif
    vec3 wp = (wm * vec4(transformed, 1.0)).xyz;
    float w = clamp(position.y / uWindH, 0.0, 1.0); w *= w;
    float s = sin(uWindTime * uWind.w + wp.x * 0.7 + wp.z * 0.5) + 0.35 * sin(uWindTime * uWind.w * 2.7 + wp.x * 2.1 + wp.z * 1.3);
    vec3 off = vec3(uWind.x, 0.0, uWind.y) * s * uWind.z * w;
    transformed += inverse(mat3(wm)) * off;
  }`);
        };
        m.customProgramCacheKey = () => 'vfx-wind';
        m.needsUpdate = true;
      }
    }
  }

  // ---------------------------------------------------------------- water / shield
  /** Stylised water plane (scrolling noise normals, small waves, fresnel, crest foam). No depth-based shore foam
   *  (that needs a depth pre-pass; the Godot version has it). opts: shallow, deep, sunDir, opacity. */
  makeWater(size = [10, 10], { shallow = '#40bfc7', deep = '#082e59', foam = '#ffffff', sunDir = [0.4, 0.8, 0.3], opacity = 0.85, segments = 48 } = {}) {
    const geo = new THREE.PlaneGeometry(size[0], size[1], segments, segments).rotateX(-Math.PI / 2);
    const U = { uTime: { value: 0 }, uNoise: { value: this.vfx.textures.noise }, uShallow: { value: new THREE.Color(shallow) },
      uDeep: { value: new THREE.Color(deep) }, uFoam: { value: new THREE.Color(foam) }, uSun: { value: new THREE.Vector3(...sunDir).normalize() },
      uOpacity: { value: opacity } };
    this.timeUniforms.add(U.uTime);
    const mat = new THREE.ShaderMaterial({ uniforms: U, transparent: true, depthWrite: false,
      vertexShader: /* glsl */`
        uniform float uTime; varying vec3 vW;
        void main() {
          vec4 w = modelMatrix * vec4(position, 1.0);
          w.y += (sin(w.x * 1.3 + uTime * 1.5) + cos(w.z * 1.1 + uTime * 1.2)) * 0.05;
          vW = w.xyz; gl_Position = projectionMatrix * viewMatrix * w;
        }`,
      fragmentShader: /* glsl */`
        uniform float uTime, uOpacity; uniform sampler2D uNoise; uniform vec3 uShallow, uDeep, uFoam, uSun; varying vec3 vW;
        float h(vec2 p) { return texture2D(uNoise, p * 0.18 + uTime * vec2(0.035, 0.02)).r + texture2D(uNoise, p * 0.306 - uTime * vec2(0.045, 0.026)).r; }
        void main() {
          float e = 0.08, h0 = h(vW.xz);
          vec3 n = normalize(vec3(-(h(vW.xz + vec2(e, 0.0)) - h0) * 3.0, 1.0, -(h(vW.xz + vec2(0.0, e)) - h0) * 3.0));
          vec3 v = normalize(cameraPosition - vW);
          float fres = pow(1.0 - max(dot(n, v), 0.0), 3.0);
          vec3 col = mix(uShallow, uDeep, 0.35 + 0.4 * fres);
          float spec = pow(max(dot(reflect(-uSun, n), v), 0.0), 80.0) * 1.5;
          float foam = smoothstep(1.42, 1.6, h0);
          col = mix(col, uFoam, foam) + spec;
          gl_FragColor = vec4(col, mix(uOpacity, 1.0, max(foam, fres * 0.5)));
          #include <tonemapping_fragment>
          #include <colorspace_fragment>
        }`,
    });
    const m = new THREE.Mesh(geo, mat); m.name = 'Water'; m.renderOrder = 2;
    return m;
  }

  makeShield(radius = 1.2, color = 0x4db3ff) {
    const U = { uTime: { value: 0 }, uNoise: { value: this.vfx.textures.noise }, uColor: { value: new THREE.Color(color) },
      uHit: { value: new THREE.Vector3(0, -1000, 0) }, uHitAge: { value: 1 }, uHitR: { value: radius * 1.6 } };
    this.timeUniforms.add(U.uTime);
    const mat = new THREE.ShaderMaterial({ uniforms: U, transparent: true, depthWrite: false, side: THREE.DoubleSide, blending: THREE.AdditiveBlending,
      vertexShader: /* glsl */`
        varying vec3 vW, vN, vL; varying vec3 vV;
        void main() { vec4 w = modelMatrix * vec4(position, 1.0); vW = w.xyz; vL = normalize(position);
          vN = normalize(mat3(modelMatrix) * normal); vV = normalize(cameraPosition - w.xyz); gl_Position = projectionMatrix * viewMatrix * w; }`,
      fragmentShader: /* glsl */`
        uniform float uTime, uHitAge, uHitR; uniform sampler2D uNoise; uniform vec3 uColor, uHit; varying vec3 vW, vN, vL, vV;
        void main() {
          float f = pow(1.0 - abs(dot(normalize(vN), normalize(vV))), 2.5);
          float n = texture2D(uNoise, vec2(atan(vL.z, vL.x) / 6.28318 * 4.0, vL.y * 2.0 - uTime * 0.12)).r;
          float bands = smoothstep(0.55, 0.7, n) * 0.5;
          float d = distance(vW, uHit);
          float ring = (1.0 - smoothstep(0.0, 0.3, abs(d - uHitAge * uHitR))) * (1.0 - uHitAge);
          float a = clamp(0.06 + f + bands * (0.3 + f) + ring * 1.5, 0.0, 1.0);
          gl_FragColor = vec4(uColor * 1.6 * a, 1.0);
          #include <tonemapping_fragment>
          #include <colorspace_fragment>
        }`,
    });
    const m = new THREE.Mesh(new THREE.SphereGeometry(radius, 48, 24), mat); m.name = 'Shield'; m.renderOrder = 6;
    return m;
  }
  shieldHit(shield, point, duration = 0.6) {
    const u = shield.material.uniforms;
    u.uHit.value.copy(point.isVector3 ? point : new THREE.Vector3().fromArray(point));
    this._tween(0, 1, duration, (v) => { u.uHitAge.value = v; });
  }
}
