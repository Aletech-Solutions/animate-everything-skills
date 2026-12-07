// game-vfx ribbon trail (weapon swing / projectile) - same behaviour as Godot vfx_trail.gd.
// Two sockets: ribbon between them (sword: tip + base Object3Ds parented to the hand bone/weapon).
// One socket: camera-facing ribbon of `width` behind it (projectile, dash). One draw call; smoothed with Catmull-Rom.
// Created by vfx.trail(a, b, opts); set trail.emitting = false to let it shrink away; vfx.removeTrail(t) to dispose.
import * as THREE from 'three';

const _a = new THREE.Vector3(), _b = new THREE.Vector3(), _c = new THREE.Vector3();

export class Trail {
  constructor(vfx, socketA, socketB = null, {
    length = 16, subdivide = 3, width = 0.25, colorStart = [1, 1, 1, 0.9], colorEnd = [0.45, 0.75, 1, 0],
    energy = 2, blend = 'add', minStep = 0.004,
  } = {}) {
    Object.assign(this, { vfx, socketA, socketB, length, subdivide, width, energy, blend, minStep, emitting: true });
    this.colorStart = this._rgba(colorStart); this.colorEnd = this._rgba(colorEnd);
    this.a = []; this.b = [];
    const maxPts = (length - 1) * subdivide + 1;
    this.geo = new THREE.BufferGeometry();
    this.pos = new Float32Array(maxPts * 2 * 3);
    this.col = new Float32Array(maxPts * 2 * 4);
    this.geo.setAttribute('position', new THREE.BufferAttribute(this.pos, 3).setUsage(THREE.DynamicDrawUsage));
    this.geo.setAttribute('color', new THREE.BufferAttribute(this.col, 4).setUsage(THREE.DynamicDrawUsage));
    const idx = [];
    for (let i = 0; i < maxPts - 1; i++) { const k = i * 2; idx.push(k, k + 1, k + 2, k + 1, k + 3, k + 2); }
    this.geo.setIndex(idx);
    this.geo.setDrawRange(0, 0);
    this.material = new THREE.MeshBasicMaterial({ vertexColors: true, transparent: true, depthWrite: false, side: THREE.DoubleSide,
      blending: blend === 'add' ? THREE.AdditiveBlending : THREE.NormalBlending, toneMapped: true });
    this.mesh = new THREE.Mesh(this.geo, this.material);
    this.mesh.frustumCulled = false;
    this.mesh.renderOrder = 12;
    this.mesh.name = 'vfx_trail';
  }

  _rgba(c) {
    if (Array.isArray(c)) { const k = new THREE.Color().setRGB(c[0], c[1], c[2], THREE.SRGBColorSpace); return [k.r, k.g, k.b, c[3] ?? 1]; }
    const k = new THREE.Color(c); return [k.r, k.g, k.b, 1];
  }

  sampleCount() { return this.a.length; }
  clear() { this.a.length = 0; this.b.length = 0; this.geo.setDrawRange(0, 0); }

  update() {
    const A = this.socketA;
    if (this.emitting && A && A.parent) {
      A.getWorldPosition(_a);
      if (this.socketB) this.socketB.getWorldPosition(_b);
      else {
        const cam = this.vfx.camera;
        const prev = this.a.length ? _c.copy(this.a[0]).add(this.b[0]).multiplyScalar(0.5) : _c.copy(_a).add(new THREE.Vector3(0, 0, 0.01));
        const vel = _a.clone().sub(prev);
        const side = vel.cross(cam.position.clone().sub(_a)).normalize().multiplyScalar(this.width * 0.5);
        if (side.lengthSq() < 1e-10) side.set(this.width * 0.5, 0, 0);
        _b.copy(_a).sub(side); _a.add(side);
      }
      if (!this.a.length || _a.distanceTo(this.a[0]) > this.minStep || _b.distanceTo(this.b[0]) > this.minStep) {
        this.a.unshift(_a.clone()); this.b.unshift(_b.clone());
      }
      while (this.a.length > this.length) { this.a.pop(); this.b.pop(); }
    } else if (this.a.length) { this.a.pop(); this.b.pop(); }
    this._rebuild();
  }

  _cr(p0, p1, p2, p3, t, out) {
    const t2 = t * t, t3 = t2 * t;
    for (const k of ['x', 'y', 'z']) {
      out[k] = 0.5 * (2 * p1[k] + (-p0[k] + p2[k]) * t + (2 * p0[k] - 5 * p1[k] + 4 * p2[k] - p3[k]) * t2 + (-p0[k] + 3 * p1[k] - 3 * p2[k] + p3[k]) * t3);
    }
    return out;
  }

  _rebuild() {
    const n = this.a.length;
    if (n < 2) { this.geo.setDrawRange(0, 0); return; }
    const pts = [], sub = Math.max(1, this.subdivide);
    for (let i = 0; i < n - 1; i++) {
      const i0 = Math.max(i - 1, 0), i3 = Math.min(i + 2, n - 1);
      for (let k = 0; k < sub; k++) {
        const t = k / sub;
        pts.push([this._cr(this.a[i0], this.a[i], this.a[i + 1], this.a[i3], t, new THREE.Vector3()),
          this._cr(this.b[i0], this.b[i], this.b[i + 1], this.b[i3], t, new THREE.Vector3())]);
      }
    }
    pts.push([this.a[n - 1], this.b[n - 1]]);
    const m = pts.length, inner = this.socketB ? 0.35 : 1.0, e = this.blend === 'add' ? this.energy : 1;
    for (let i = 0; i < m; i++) {
      const t = i / (m - 1), cs = this.colorStart, ce = this.colorEnd;
      const r = (cs[0] + (ce[0] - cs[0]) * t) * e, g = (cs[1] + (ce[1] - cs[1]) * t) * e, b = (cs[2] + (ce[2] - cs[2]) * t) * e;
      const al = cs[3] + (ce[3] - cs[3]) * t;
      pts[i][0].toArray(this.pos, i * 6); pts[i][1].toArray(this.pos, i * 6 + 3);
      this.col.set([r, g, b, al, r, g, b, al * inner], i * 8);
    }
    this.geo.attributes.position.needsUpdate = true;
    this.geo.attributes.color.needsUpdate = true;
    this.geo.setDrawRange(0, (m - 1) * 6);
  }

  dispose() { this.mesh.removeFromParent(); this.geo.dispose(); this.material.dispose(); }
}
