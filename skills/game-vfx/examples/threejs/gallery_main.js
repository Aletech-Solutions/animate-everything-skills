// VFX gallery (three.js): triggers every game-vfx effect on a timeline so ONE tdbg shot gives a labelled contact sheet.
// Slot i is captured at tick (i+1)*60 (t = i+1 s). Each effect has its own station 16 m apart (no leftovers in the next tile).
//   node tdbg.mjs shot vfx-threejs --eval "__gallery.start('particles')" --steps 23 --dt 1 --every 1
// Sections: particles | meshes | screen. __gallery.perf holds draw calls per capture; __gallery.bench() times each slot.
import * as THREE from 'three';
import * as SkeletonUtils from 'three/addons/utils/SkeletonUtils.js';
import { createApp } from './engine/app.js';
import { Assets } from './engine/assets.js';
import { VFX } from './vfx/vfx.js';

const app = createApp({ background: 0x212633, environment: 0.4 });
const { scene, camera, renderer } = app;
const assets = new Assets(renderer);
const vfx = new VFX(app);
await vfx.ready;

scene.add(new THREE.HemisphereLight(0xbcc8e0, 0x3a3f4a, 0.9));
const sun = new THREE.DirectionalLight(0xffffff, 2.2);
sun.position.set(-6, 10, 6);
sun.castShadow = true;
sun.shadow.mapSize.set(1024, 1024);
Object.assign(sun.shadow.camera, { left: -8, right: 8, top: 8, bottom: -8, near: 1, far: 40 });
scene.add(sun, sun.target);

// grid ground (one long strip covering every station)
const gridTex = (() => {
  const c = document.createElement('canvas'); c.width = c.height = 64;
  const g = c.getContext('2d'); g.fillStyle = '#d9d9d9'; g.fillRect(0, 0, 64, 64); g.fillStyle = '#9a9a9e'; g.fillRect(0, 0, 64, 2); g.fillRect(0, 0, 2, 64);
  const t = new THREE.CanvasTexture(c); t.wrapS = t.wrapT = THREE.RepeatWrapping; t.repeat.set(600, 30); t.colorSpace = THREE.SRGBColorSpace;
  t.anisotropy = 8; return t;
})();
const ground = new THREE.Mesh(new THREE.PlaneGeometry(1200, 60), new THREE.MeshStandardMaterial({ color: 0x6b6d75, map: gridTex, roughness: 0.95 }));
ground.rotation.x = -Math.PI / 2; ground.position.x = 560; ground.receiveShadow = true; ground.name = 'Ground';
scene.add(ground);

const foxGltf = await assets.gltf('assets/fox.glb');
const mixers = [];
function fox(at, clip = 'Walk') {
  const f = SkeletonUtils.clone(foxGltf.scene);
  f.position.copy(at);
  f.traverse((o) => { if (o.isMesh) { o.castShadow = true; o.frustumCulled = false; } });
  scene.add(f);
  const mx = new THREE.AnimationMixer(f);
  const a = THREE.AnimationClip.findByName(foxGltf.animations, clip);
  if (a) mx.clipAction(a).play();
  mixers.push(mx);
  return f;
}
const std = (color, extra = {}) => new THREE.MeshStandardMaterial({ color, roughness: 0.7, ...extra });
function add(geo, mat, at) { const m = new THREE.Mesh(geo, mat); m.position.copy(at); m.castShadow = m.receiveShadow = true; scene.add(m); return m; }
const box = (at, s, color) => add(new THREE.BoxGeometry(...s), std(color), at);
const capsule = (at, color = 0xcc8050) => add(new THREE.CapsuleGeometry(0.3, 1.1, 6, 16), std(color), at.clone().add(new THREE.Vector3(0, 0.85, 0)));

// HUD
const hud = document.getElementById('hud');
hud.style.cssText += ';font-size:22px;font-family:system-ui,sans-serif;background:rgba(0,0,0,.55);left:56px;top:6px';
const V = (x, y, z) => new THREE.Vector3(x, y, z);

// ------------------------------------------------------------------ timeline
const SLOT = 60, GAP = 16;
let slots = [], frame = -1, section = null;
const ctx = {}, perf = [];
function slot(label, lead, start, extra = {}) {
  const pos = V(slots.length * GAP, 0, 0);
  slots.push({ label, lead, start, pos, cam: V(0, 1.7, 4.2), look: V(0, 1, 0), ...extra });
  return pos;
}

app.onUpdate((dt) => {
  for (const m of mixers) m.update(dt);
  if (frame < 0) return;
  frame++;
  slots.forEach((s, i) => {
    const cap = (i + 1) * SLOT;
    if (frame === Math.max(1, cap - s.lead)) s.start();
    if (frame === i * SLOT + 2) {
      camera.position.copy(s.pos).add(s.cam);
      camera.lookAt(s.pos.clone().add(s.look));
      hud.textContent = `${String(i + 1).padStart(2, '0')}  ${s.label}`;
    }
    if (s.after && frame === cap + (s.afterDelay ?? 2)) s.after();
  });
});
app.onRender(() => {
  if (frame < 0) return;
  const i = Math.floor(frame / SLOT) - 1;
  if (frame % SLOT === 0 && slots[i] && !perf[i]) {
    // filled after this render by the info() read below (renderer.info is reset per render)
    queueMicrotask(() => { const r = renderer.info.render; perf[i] = { label: slots[i].label, calls: r.calls, triangles: r.triangles, particles: vfx.p.alive, active: vfx.active.length }; });
  }
});

// ------------------------------------------------------------------ particles
function particles() {
  let p;
  p = slot('hit_spark', 4, () => vfx.spawn('hit_spark', slots[0].pos.clone().add(V(0, 1, 0))));
  box(p.clone().add(V(0, 1, -0.4)), [2, 2, 0.2], 0x80808c);
  p = slot('hit_flash (stylised hit)', 5, () => vfx.spawn('hit_flash', slots[1].pos.clone().add(V(0, 1, 0))));
  capsule(p.clone().add(V(0, 0, -0.5)));
  slot('dust_puff (footsteps/landing)', 14, () => {
    const q = slots[2].pos; vfx.spawn('dust_puff', q.clone().add(V(-0.8, 0.05, 0))); vfx.spawn('dust_puff', q.clone().add(V(0.8, 0.05, 0.3)), { scale: 1.6 });
  });
  slot('explosion (t=0.17s)', 10, () => vfx.spawn('explosion', slots[3].pos.clone().add(V(0, 0.5, 0))), { cam: V(0, 3, 10), look: V(0, 1.5, 0) });
  slot('explosion (t=0.9s)', 54, () => vfx.spawn('explosion', slots[4].pos.clone().add(V(0, 0.5, 0))), { cam: V(0, 3, 10), look: V(0, 1.8, 0) });
  p = slot('fire (loop)', 80, () => { ctx.fire = vfx.spawn('fire', slots[5].pos.clone().add(V(0, 0.15, 0))); }, { after: () => vfx.stop(ctx.fire) });
  for (let k = 0; k < 3; k++) { const l = add(new THREE.CylinderGeometry(0.08, 0.08, 1, 8), std(0x4d331f), p.clone().add(V(0, 0.1, 0))); l.rotation.set(Math.PI / 2, 0, k * Math.PI / 3); }
  p = slot('torch (loop)', 80, () => { ctx.torch = vfx.spawn('torch', slots[6].pos.clone().add(V(0, 1.6, 0))); }, { after: () => vfx.stop(ctx.torch) });
  add(new THREE.CylinderGeometry(0.05, 0.04, 1.5, 8), std(0x5a4026), p.clone().add(V(0, 0.75, 0)));
  slot('smoke_column (loop)', 50, () => { ctx.smoke = vfx.spawn('smoke_column', slots[7].pos.clone()); }, { cam: V(0, 3, 11), look: V(0, 3, 0), after: () => vfx.stop(ctx.smoke) });
  slot('magic_charge (loop)', 40, () => { ctx.charge = vfx.spawn('magic_charge', slots[8].pos.clone().add(V(0, 1.2, 0))); }, { after: () => vfx.stop(ctx.charge) });
  slot('magic_trail + trail(projectile)', 50, () => {
    const q = slots[9].pos;
    const orb = add(new THREE.SphereGeometry(0.1, 16, 8), new THREE.MeshBasicMaterial({ color: new THREE.Color(2.5, 2, 3.5) }), q.clone().add(V(-4, 1.2, 0)));
    ctx.orbFx = vfx.spawn('magic_trail', [0, 0, 0], { parent: orb });
    ctx.orbTrail = vfx.trail(orb, null, { width: 0.18, colorStart: [0.9, 0.8, 1, 0.9], colorEnd: [0.5, 0.2, 1, 0] });
    ctx.orb = { m: orb, t: 0, from: q.x - 4, to: q.x + 4 };
  });
  app.onUpdate((dt) => {          // move the orb (sine ease over 1.6 s), impact at the end
    const o = ctx.orb; if (!o || o.done) return;
    o.t += dt; const k = Math.min(1, o.t / 1.6);
    o.m.position.x = o.from + (o.to - o.from) * (0.5 - 0.5 * Math.cos(Math.PI * k));
    if (k >= 1) { o.done = true; vfx.spawn('magic_impact', o.m.position.clone()); vfx.stop(ctx.orbFx); ctx.orbTrail.emitting = false; o.m.visible = false; }
  });
  slot('magic_impact', 6, () => vfx.spawn('magic_impact', slots[10].pos.clone().add(V(0, 1.2, 0))));
  p = slot('heal_aura (loop, parent=char)', 60, () => { ctx.heal = vfx.spawn('heal_aura', [0, -0.85, 0], { parent: ctx.healC }); }, { after: () => vfx.stop(ctx.heal) });
  ctx.healC = capsule(p, 0x6699e6);
  p = slot('buff_aura (loop)', 60, () => { ctx.buff = vfx.spawn('buff_aura', slots[12].pos.clone()); }, { after: () => vfx.stop(ctx.buff) });
  capsule(p, 0xcc4d4d);
  p = slot('pickup_sparkle (loop)', 60, () => { ctx.spark = vfx.spawn('pickup_sparkle', slots[13].pos.clone().add(V(0, 0.8, 0))); }, { after: () => vfx.stop(ctx.spark) });
  const coin = add(new THREE.CylinderGeometry(0.25, 0.25, 0.06, 24), std(0xffcc33, { metalness: 0.8, roughness: 0.3 }), p.clone().add(V(0, 0.8, 0)));
  coin.rotation.set(Math.PI / 2, 0, 0.4);
  slot('collect_burst', 6, () => vfx.spawn('collect_burst', slots[14].pos.clone().add(V(0, 0.8, 0))));
  p = slot('level_up', 30, () => vfx.spawn('level_up', slots[15].pos.clone()), { cam: V(0, 2.5, 8), look: V(0, 1.5, 0) });
  capsule(p, 0x80b366);
  p = slot('muzzle_flash', 2, () => vfx.spawn('muzzle_flash', slots[16].pos.clone().add(V(0.55, 1.2, 0)),
    { quaternion: new THREE.Quaternion().setFromAxisAngle(V(0, 1, 0), -Math.PI / 2) }), { cam: V(0, 1.8, 4), look: V(0, 1.2, 0) });
  box(p.clone().add(V(0, 1.2, 0)), [1, 0.12, 0.12], 0x333338);
  p = slot('rain (camera-local loop)', 30, () => { ctx.rain = vfx.spawn('rain'); }, { after: () => vfx.stop(ctx.rain) });
  capsule(p);
  p = slot('snow (camera-local loop)', 30, () => { ctx.snow = vfx.spawn('snow'); }, { after: () => vfx.stop(ctx.snow) });
  capsule(p);
  p = slot('fireflies (ambient loop)', 30, () => { ctx.ff = vfx.spawn('fireflies', slots[19].pos.clone()); }, { after: () => vfx.stop(ctx.ff) });
  for (let k = 0; k < 5; k++) add(new THREE.SphereGeometry(0.5, 16, 12), std(0x335a33), p.clone().add(V(-2.5 + k * 1.2, 0.3, -1.5 + (k % 2))));
  p = slot('waterfall_splash (loop)', 40, () => { ctx.wf = vfx.spawn('waterfall_splash', slots[20].pos.clone().add(V(0, 0.3, 0))); }, { after: () => vfx.stop(ctx.wf) });
  box(p.clone().add(V(0, 2, -0.9)), [3, 4, 1], 0x59544d);
  const w = vfx.makeWater([6, 4]); w.position.copy(p).add(V(0, 0.25, 1.2)); scene.add(w);
  p = slot('trail (weapon swing, mid-swing)', 16, () => {
    ctx.swing = vfx.trail(ctx.tip, ctx.base, { length: 10, colorStart: [0.85, 0.95, 1, 0.85], colorEnd: [0.3, 0.6, 1, 0], energy: 1.6 });
    ctx.sw = { t: 0, from: ctx.pivot.rotation.y };
  }, { cam: V(0, 3, 4.5), look: V(0, 1, 0) });
  ctx.pivot = new THREE.Group(); ctx.pivot.position.copy(p).add(V(0, 1.1, 0)); ctx.pivot.rotation.y = 1.8; scene.add(ctx.pivot);
  const blade = new THREE.Mesh(new THREE.BoxGeometry(1.1, 0.04, 0.1), std(0xcfd4dc, { metalness: 0.9, roughness: 0.25 })); blade.position.x = 0.75; ctx.pivot.add(blade);
  ctx.tip = new THREE.Object3D(); ctx.tip.position.x = 1.3; ctx.base = new THREE.Object3D(); ctx.base.position.x = 0.3; ctx.pivot.add(ctx.tip, ctx.base);
  app.onUpdate((dt) => {
    const s = ctx.sw; if (!s || s.t > 0.45) return;
    s.t += dt; const k = Math.min(1, s.t / 0.45), e = k < 0.5 ? 2 * k * k : 1 - (-2 * k + 2) ** 2 / 2;
    ctx.pivot.rotation.y = s.from - 4.2 * e;
  });
  capsule(p);
  p = slot('decals (scorch + footprints)', 3, () => {
    const q = slots[22].pos;
    vfx.decal(ground, 'scorch', q.clone().add(V(-0.8, 0, 0)), V(0, 1, 0), 2.2, 8);
    for (let k = 0; k < 5; k++) vfx.decal(ground, 'footprint', q.clone().add(V(0.9 + (k % 2) * 0.35, 0, 1.6 - k * 0.7)), V(0, 1, 0), 0.45, 8, Math.PI);
    vfx.decal(ctx.wall, 'scorch', q.clone().add(V(0, 1, -0.9)), V(0, 0, 1), 0.8, 8);
  }, { cam: V(0, 4, 4.5), look: V(0, 0.3, 0) });
  ctx.wall = box(p.clone().add(V(0, 1, -1)), [3, 2, 0.2], 0x9a9a9e);
}

// ------------------------------------------------------------------ mesh shaders
function meshes() {
  const C = { cam: V(0, 1.6, 4.2), look: V(0, 0.8, 0) };
  let p;
  p = slot('hitFlash: skinned fox + static box', 2, () => { vfx.hitFlash(ctx.fFlash); vfx.hitFlash(ctx.bFlash); }, C);
  ctx.fFlash = fox(p.clone().add(V(-0.7, 0, 0))); ctx.bFlash = box(p.clone().add(V(0.9, 0.5, 0)), [0.8, 0.8, 0.8], 0x99663f);
  p = slot('hitFlash red (color param)', 2, () => { vfx.hitFlash(ctx.fRed, 0xff1a1a, 0.2); vfx.hitFlash(ctx.bRed, 0xff1a1a, 0.2); }, C);
  ctx.fRed = fox(p.clone().add(V(-0.7, 0, 0))); ctx.bRed = box(p.clone().add(V(0.9, 0.5, 0)), [0.8, 0.8, 0.8], 0x99663f);
  p = slot('dissolve (death, t=0.5)', 30, () => { vfx.dissolve(ctx.fDis, 1); vfx.dissolve(ctx.sDis, 1, { edgeColor: 0x4dccff }); }, C);
  ctx.fDis = fox(p.clone().add(V(-0.7, 0, 0))); ctx.sDis = add(new THREE.SphereGeometry(0.5, 32, 16), std(0xb3b3bf), p.clone().add(V(0.9, 0.6, 0)));
  p = slot('dissolve reverse (spawn, t=0.6)', 36, () => vfx.dissolve(ctx.fSp, 1, { reverse: true, edgeColor: 0x66ff99 }), C);
  ctx.fSp = fox(p.clone());
  p = slot('outline (selected/interactable)', 5, () => { vfx.outline(ctx.fOut, 0xffcc33, 0.025); vfx.outline(ctx.cOut, 0x4de6ff, 0.04); }, C);
  ctx.fOut = fox(p.clone().add(V(-0.7, 0, 0))); ctx.cOut = add(new THREE.CylinderGeometry(0.35, 0.4, 0.9, 32), std(0x734d2e), p.clone().add(V(0.9, 0.45, 0)));
  p = slot('rim / fresnel glow', 5, () => { vfx.rim(ctx.fRim, 0x4dccff, 2); vfx.rim(ctx.sRim, 0xff8033, 2); }, C);
  ctx.fRim = fox(p.clone().add(V(-0.7, 0, 0))); ctx.sRim = add(new THREE.SphereGeometry(0.5, 32, 16), std(0x4d4d59), p.clone().add(V(0.9, 0.6, 0)));
  p = slot('toon (right) vs standard (left)', 5, () => { vfx.toon(ctx.fToon, 3); vfx.toon(ctx.sToon, 3); vfx.toon(ctx.tToon, 2); }, { cam: V(0, 1.7, 5), look: V(0, 0.7, 0) });
  fox(p.clone().add(V(-1.7, 0, 0))); ctx.fToon = fox(p.clone().add(V(-0.5, 0, 0)));
  ctx.sToon = add(new THREE.SphereGeometry(0.45, 32, 16), std(0xe6664d), p.clone().add(V(0.7, 0.5, 0)));
  ctx.tToon = add(new THREE.TorusGeometry(0.31, 0.11, 16, 32), std(0x4d99e6), p.clone().add(V(1.7, 0.5, 0))); ctx.tToon.rotation.set(1, 0, 0.3);
  p = slot('water (waves, fresnel, crest foam)', 5, () => {}, { cam: V(0, 3.2, 5), look: V(0, 0, 0) });
  for (let k = 0; k < 4; k++) { const r = 0.35 + 0.1 * k; add(new THREE.SphereGeometry(r, 24, 12), std(0x66615c), p.clone().add(V(-2.2 + k * 1.5, 0.05, 0.4 - (k % 2) * 0.8))); }
  const w = vfx.makeWater([8, 6]); w.position.copy(p).add(V(0, 0.2, 0)); scene.add(w);
  p = slot('wind sway foliage (t)', 5, () => {}, { cam: V(0, 1.4, 3.5), look: V(0, 0.5, 0) });
  grass(p);
  slot('wind sway foliage (t+0.4s)', 5, () => {}, { cam: V(0, 1.4, 3.5), look: V(0, 0.5, 0) });
  slots[slots.length - 1].pos = p;
  p = slot('shield bubble + hit ripple', 8, () => vfx.shieldHit(ctx.shield, ctx.shield.position.clone().add(V(0.6, 0.4, 0.9))), { cam: V(0, 1.8, 4.5), look: V(0, 0.8, 0) });
  capsule(p);
  ctx.shield = vfx.makeShield(1.2); ctx.shield.position.copy(p).add(V(0, 0.6, 0)); scene.add(ctx.shield);
}

function grass(p) {
  const tex = new THREE.TextureLoader().load('src/vfx/textures/grass.png'); tex.colorSpace = THREE.SRGBColorSpace;
  const mat = new THREE.MeshStandardMaterial({ map: tex, alphaTest: 0.5, side: THREE.DoubleSide, roughness: 0.9 });
  const geo = new THREE.PlaneGeometry(0.8, 0.8).translate(0, 0.4, 0);     // pivot at the base: wind weight = y / height
  const im = new THREE.InstancedMesh(geo, mat, 60);
  const r = (() => { let s = 3; return () => (s = (s * 16807) % 2147483647) / 2147483647; })();
  const m4 = new THREE.Matrix4(), q = new THREE.Quaternion();
  for (let i = 0; i < 60; i++) {
    q.setFromAxisAngle(V(0, 1, 0), r() * Math.PI);
    m4.compose(V(p.x + r() * 4 - 2, 0, r() * 2.3 - 1.5), q, V(1, 1, 1));
    im.setMatrixAt(i, m4);
  }
  im.name = 'Grass';
  scene.add(im);
  vfx.applyWind(im, { strength: 0.18, height: 0.8, speed: 2.2 });
}

// ------------------------------------------------------------------ screen
function screen() {
  const p = V(0, 0, 0);
  fox(p.clone().add(V(-1.2, 0, 0)));
  box(p.clone().add(V(1.4, 0.5, -0.5)), [1, 1, 1], 0x4d80cc);
  box(p.clone().add(V(-2.6, 0.75, -1.5)), [1, 1.5, 1], 0xcc4d4d);
  box(p.clone().add(V(0, 1, -1)), [0.06, 2, 0.06], 0xffffff);
  vfx.spawn('fire', p.clone().add(V(0.2, 0.1, 0.8)), { scale: 0.7 });
  const cross = document.createElement('div');
  cross.style.cssText = 'position:fixed;left:50%;top:50%;width:2px;height:30px;margin:-15px 0 0 -1px;background:rgba(0,255,0,.8);z-index:4;pointer-events:none';
  document.body.appendChild(cross);
  for (const g of ['none', 'glow', 'warm', 'cold', 'noir', 'vibrant', 'dusk']) slot(`grade('${g}')`, 3, () => vfx.grade(g));
  slot('shake(0.8) (offset vs crosshair)', 8, () => { vfx.grade('glow'); vfx.shake(0.8); });
  slot('hitstop(500ms) during explosion', 20, () => {
    vfx.spawn('explosion', V(2.2, 0.5, -1.5), { shake: false });
    ctx.hs = 5;
  });
  app.onUpdate(() => { if (ctx.hs !== undefined && --ctx.hs === 0) vfx.hitstop(500); });
  slot('damageFlash (red vignette)', 3, () => vfx.damageFlash(0.9, 0.5));
  slot('chromaticPulse', 3, () => vfx.chromaticPulse(2, 0.4));
  slot('fade(0.6) to black', 40, () => vfx.fade(0.6, 0.5), { after: () => vfx.fadeIn(0.2) });
  for (const s of slots) { s.pos = p; s.cam = V(0, 2.2, 6); s.look = V(0, 1, 0); }
}

window.__gallery = {
  vfx, perf, get slots() { return slots.map((s) => s.label); },
  start(name = 'particles') {
    section = name; slots = []; frame = 0; perf.length = 0;
    ({ particles, meshes, screen })[name]();
    if (name !== 'screen') vfx.grade('glow');
    return { section, slots: slots.length, steps: slots.length };
  },
  /** GPU+CPU render time per slot: replays the timeline and times 20 renders (gl.finish) at each capture. */
  bench() {
    const gl = renderer.getContext(), out = [];
    for (let i = 0; i < slots.length; i++) {
      __game.step(1);
      const t0 = performance.now();
      for (let k = 0; k < 20; k++) { app.render(); gl.finish(); }
      renderer.info.autoReset = false; renderer.info.reset(); app.render();      // count every pass (composer = several renders)
      const r = { calls: renderer.info.render.calls, triangles: renderer.info.render.triangles }; renderer.info.autoReset = true;
      out.push({ label: slots[i].label, ms: +((performance.now() - t0) / 20).toFixed(2), calls: r.calls, tris: r.triangles, particles: vfx.p.alive });
    }
    return out;
  },
};
app.setState(() => ({ section, frame, slot: Math.floor(frame / SLOT), vfx: vfx.stats(), perfLast: perf[perf.length - 1] ?? null }));
Object.assign(window.__game, { vfx });
camera.position.set(0, 3, 8); camera.lookAt(0, 1, 0);
// ?section=particles -> play that timeline in real time; ?stress=1 -> every looping preset + an explosion every 0.5 s (perf)
if (app.params.get('section')) __gallery.start(app.params.get('section'));
if (app.params.get('stress')) {
  vfx.grade('glow');
  vfx.names().filter((n) => vfx.presets[n].loop).forEach((n, i) => vfx.spawn(n, [(i % 4) * 3 - 4.5, n.includes('aura') || n === 'fire' ? 0 : 1, -Math.floor(i / 4) * 3]));
  let acc = 0;
  app.onUpdate((dt) => { acc += dt; if (acc > 0.5) { acc = 0; vfx.spawn('explosion', [app.rng() * 8 - 4, 0.5, -3 - app.rng() * 4], { shake: false }); vfx.spawn('hit_spark', [app.rng() * 4 - 2, 1, 0]); } });
  camera.position.set(0, 5, 9); camera.lookAt(0, 1, -3);
}
app.ready();
app.start();
