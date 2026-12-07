// app.js - renderer, scene, camera, fixed-timestep loop, resize, seeded RNG and the window.__game debug API.
// The debug API is what the threejs-debug skill drives headlessly (step / state / pause / input).
import * as THREE from 'three';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';

export function mulberry32(seed) {             // tiny deterministic RNG: use app.rng() instead of Math.random()
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6D2B79F5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

/**
 * createApp(options) -> app
 *   app.renderer / app.scene / app.camera   the usual three.js trio
 *   app.onUpdate(fn)   fn(dt, app) runs every fixed tick (dt = app.fixedDt, default 1/60 s) - put ALL game logic here
 *   app.onRender(fn)   fn(app) runs once per drawn frame, before renderer.render (cosmetic-only work)
 *   app.setState(fn)   fn() -> JSON-serializable object returned by __game.state()
 *   app.ready()        call when loading is done: hides the loading overlay, sets __game.ready = true
 *   app.start()        starts the requestAnimationFrame loop
 * options: environment = 0.5 (RoomEnvironment IBL intensity, 0 = off), shadows, background, fov/near/far, fixedDt
 */
export function createApp({
  parent = document.body, fixedDt = 1 / 60, maxSubSteps = 5, antialias = true, shadows = true,
  background = 0x8fb3d1, fov = 60, near = 0.1, far = 500, maxPixelRatio = 2, environment = 0.5,
} = {}) {
  const params = new URLSearchParams(location.search);
  const renderer = new THREE.WebGLRenderer({ antialias, powerPreference: 'high-performance' });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, maxPixelRatio));   // >2 costs a lot of fill rate for nothing
  renderer.setSize(window.innerWidth, window.innerHeight);
  renderer.outputColorSpace = THREE.SRGBColorSpace;      // default since r152, set explicitly so nobody "fixes" it
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1;
  renderer.shadowMap.enabled = shadows;
  renderer.shadowMap.type = THREE.PCFShadowMap;           // PCFSoftShadowMap was removed in r18x (warns, falls back)
  parent.appendChild(renderer.domElement);

  const scene = new THREE.Scene();
  scene.background = new THREE.Color(background);
  if (environment) {          // image-based light: without it metallic PBR materials render almost black
    const pmrem = new THREE.PMREMGenerator(renderer);
    scene.environment = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;
    scene.environmentIntensity = environment;
    pmrem.dispose();
  }
  const camera = new THREE.PerspectiveCamera(fov, window.innerWidth / window.innerHeight, near, far);
  camera.position.set(0, 4, 8);
  camera.lookAt(0, 0, 0);

  function resize() {
    camera.aspect = window.innerWidth / window.innerHeight;
    camera.updateProjectionMatrix();
    renderer.setSize(window.innerWidth, window.innerHeight);
  }
  window.addEventListener('resize', resize);

  const updates = [], renders = [];
  let stateFn = () => ({});
  let acc = 0, running = false;
  const timer = new THREE.Timer();                       // THREE.Clock is deprecated in r18x
  timer.connect(document);                               // pauses delta while the tab is hidden

  const app = {
    renderer, scene, camera, fixedDt, params,
    time: 0, frame: 0, paused: params.has('paused'), isReady: false,
    rng: mulberry32(Number(params.get('seed') ?? 1)),
    onUpdate(fn) { updates.push(fn); return app; },
    onRender(fn) { renders.push(fn); return app; },
    setState(fn) { stateFn = fn; return app; },
    update(dt = fixedDt) { for (const fn of updates) fn(dt, app); app.time += dt; app.frame++; },
    render() { for (const fn of renders) fn(app); renderer.render(scene, camera); },
    state() {
      return { time: +app.time.toFixed(4), frame: app.frame, paused: app.paused, ready: app.isReady, ...stateFn() };
    },
    ready() {
      app.isReady = true;
      document.getElementById('loading')?.classList.add('done');
      if (window.__game) window.__game.ready = true;
    },
    start() {
      if (running) return app;
      running = true;
      renderer.setAnimationLoop((ts) => {
        timer.update(ts);
        const dt = Math.min(timer.getDelta(), 0.25);
        if (app.paused) return;                          // paused: __game.step() drives updates and renders
        acc += dt;
        let n = 0;
        while (acc >= fixedDt && n < maxSubSteps) { app.update(fixedDt); acc -= fixedDt; n++; }
        if (n === maxSubSteps) acc = 0;                  // too slow: drop time instead of spiralling
        app.render();
      });
      return app;
    },
  };

  // ------------------------------------------------------------------ debug API (window.__game)
  const errors = window.__errors || [];                  // filled by the inline catcher in index.html
  window.__game = {
    ready: false,
    app, renderer, scene, camera, THREE,
    errors,
    /** Advance the simulation by `seconds` in fixed ticks, render once, return state(). Deterministic. */
    step(seconds = fixedDt) {
      const n = Math.max(1, Math.round(seconds / fixedDt));
      for (let i = 0; i < n; i++) app.update(fixedDt);
      app.render();
      return app.state();
    },
    state: () => app.state(),
    pause(on = true) { app.paused = !!on; acc = 0; return app.paused; },
    resume() { app.paused = false; acc = 0; return app.paused; },
    get paused() { return app.paused; },
    info() {                                             // renderer.info after a fresh render
      app.render();
      const i = renderer.info;
      return { calls: i.render.calls, triangles: i.render.triangles, points: i.render.points, lines: i.render.lines,
        geometries: i.memory.geometries, textures: i.memory.textures, programs: i.programs?.length ?? 0,
        pixelRatio: renderer.getPixelRatio(), size: [renderer.domElement.width, renderer.domElement.height] };
    },
  };
  return app;
}

/** Dispose everything under `root` (geometries, materials, textures). Call when removing a level or a character. */
export function disposeTree(root) {
  root.traverse((o) => {
    o.geometry?.dispose();
    const mats = Array.isArray(o.material) ? o.material : o.material ? [o.material] : [];
    for (const m of mats) {
      for (const v of Object.values(m)) if (v && v.isTexture) v.dispose();
      m.dispose();
    }
  });
  root.removeFromParent();
}
