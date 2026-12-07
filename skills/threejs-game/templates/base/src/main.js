// main.js - starter game: move a capsule with WASD / arrows / gamepad, push against boxes, collect the coins.
// Everything that changes game state happens in app.onUpdate (fixed 60 Hz), so __game.step() replays it exactly.
import * as THREE from 'three';
import { createApp } from './engine/app.js';
import { Input, DEFAULT_ACTIONS } from './engine/input.js';
import { Assets } from './engine/assets.js';

const app = createApp({ background: 0x8fb3d1 });
const { scene, camera } = app;
const input = new Input(DEFAULT_ACTIONS);
const assets = new Assets(app.renderer);   // use assets.gltf('assets/x.glb') to load models (see SKILL.md)

// ---------------------------------------------------------------- lights (no light = black PBR materials)
scene.add(new THREE.HemisphereLight(0xdfefff, 0x4a5a3a, 0.8));
const sun = new THREE.DirectionalLight(0xfff4e0, 2.5);
sun.position.set(6, 12, 4);
sun.castShadow = true;
sun.shadow.mapSize.set(2048, 2048);
Object.assign(sun.shadow.camera, { left: -15, right: 15, top: 15, bottom: -15, near: 1, far: 40 });
sun.shadow.bias = -0.0005;
sun.shadow.normalBias = 0.02;
scene.add(sun, sun.target);

// ---------------------------------------------------------------- world
const ARENA = 12;
const ground = new THREE.Mesh(new THREE.PlaneGeometry(ARENA * 2, ARENA * 2), new THREE.MeshStandardMaterial({ color: 0x6f8f55 }));
ground.rotation.x = -Math.PI / 2;
ground.receiveShadow = true;
scene.add(ground);

const boxes = [];                     // axis-aligned obstacles: { mesh, half }
const boxMat = new THREE.MeshStandardMaterial({ color: 0xb08860 });
for (let i = 0; i < 8; i++) {
  const s = 0.8 + app.rng() * 1.2;
  const m = new THREE.Mesh(new THREE.BoxGeometry(s, s, s), boxMat);
  m.position.set((app.rng() - 0.5) * ARENA * 1.6, s / 2, (app.rng() - 0.5) * ARENA * 1.6);
  if (m.position.length() < 3) m.position.x += 4;
  m.castShadow = m.receiveShadow = true;
  scene.add(m);
  boxes.push({ mesh: m, half: s / 2 });
}

const coins = [];
const coinGeo = new THREE.CylinderGeometry(0.3, 0.3, 0.08, 24).rotateX(Math.PI / 2);
const coinMat = new THREE.MeshStandardMaterial({ color: 0xffcc33, metalness: 0.8, roughness: 0.3 });
for (let i = 0; i < 6; i++) {
  const c = new THREE.Mesh(coinGeo, coinMat);
  c.position.set((app.rng() - 0.5) * ARENA * 1.5, 0.6, (app.rng() - 0.5) * ARENA * 1.5);
  c.castShadow = true;
  scene.add(c);
  coins.push(c);
}

// ---------------------------------------------------------------- player
const RADIUS = 0.35, SPEED = 4, RUN = 7;
const player = new THREE.Mesh(new THREE.CapsuleGeometry(RADIUS, 0.9, 6, 16), new THREE.MeshStandardMaterial({ color: 0x3399ff }));
player.position.set(0, 0.8, 0);
player.castShadow = true;
scene.add(player);
const nose = new THREE.Mesh(new THREE.BoxGeometry(0.15, 0.15, 0.3), new THREE.MeshStandardMaterial({ color: 0x113355 }));
nose.position.set(0, 0.3, RADIUS);
player.add(nose);

let score = 0, yaw = 0;
const camOffset = new THREE.Vector3(0, 7, 9);
const hud = document.getElementById('hud');

function collide(p) {                 // push the player's circle out of every box (XZ only)
  for (const b of boxes) {
    const cx = THREE.MathUtils.clamp(p.x, b.mesh.position.x - b.half, b.mesh.position.x + b.half);
    const cz = THREE.MathUtils.clamp(p.z, b.mesh.position.z - b.half, b.mesh.position.z + b.half);
    const dx = p.x - cx, dz = p.z - cz, d = Math.hypot(dx, dz);
    if (d < RADIUS && d > 1e-6) { p.x = cx + (dx / d) * RADIUS; p.z = cz + (dz / d) * RADIUS; }
  }
  p.x = THREE.MathUtils.clamp(p.x, -ARENA + RADIUS, ARENA - RADIUS);
  p.z = THREE.MathUtils.clamp(p.z, -ARENA + RADIUS, ARENA - RADIUS);
}

// ---------------------------------------------------------------- fixed update (all gameplay)
// Gameplay pause lives here, not in app.paused: app.paused freezes the whole loop (it is the debug/step freeze
// used by __game.pause()/step()), so the unpause key would never be read again.
let gamePaused = false;
app.onUpdate((dt) => {
  input.update();
  if (input.pressed('pause')) gamePaused = !gamePaused;
  if (gamePaused) return;
  const m = input.vector('moveX', 'moveY');           // camera looks down -Z, so +moveY (W) = -Z
  const speed = input.down('run') ? RUN : SPEED;
  if (m.x || m.y) {
    player.position.x += m.x * speed * dt;
    player.position.z -= m.y * speed * dt;
    yaw = Math.atan2(m.x, -m.y);
    player.rotation.y = yaw;
  }
  collide(player.position);
  for (let i = coins.length - 1; i >= 0; i--) {
    const c = coins[i];
    c.rotation.y += dt * 3;
    if (c.position.distanceTo(player.position) < 0.8) { scene.remove(c); coins.splice(i, 1); score++; }
  }
  camera.position.copy(player.position).add(camOffset);
  camera.lookAt(player.position);
  sun.position.copy(player.position).add(new THREE.Vector3(6, 12, 4));
  sun.target.position.copy(player.position);
});

app.onRender(() => {
  hud.textContent = `coins ${score} / ${score + coins.length}\nWASD/arrows move · Shift run`;
});

// ---------------------------------------------------------------- debug state (read by __game.state())
app.setState(() => ({
  gamePaused,
  player: { pos: player.position.toArray().map((v) => +v.toFixed(3)), yaw: +yaw.toFixed(3) },
  score, coinsLeft: coins.length,
  coins: coins.map((c) => c.position.toArray().map((v) => +v.toFixed(2))),
  input: input.snapshot(),
}));

Object.assign(window.__game, { player, coins, input });   // handles for tests: __game.player.position.set(...)

app.ready();      // nothing async to load here; call this after your awaits otherwise
app.start();
