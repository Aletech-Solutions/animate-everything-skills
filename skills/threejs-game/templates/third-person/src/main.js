// main.js - third-person template: an animated glTF character walking around a glTF level with Rapier collisions,
// a follow camera that does not clip through walls, walk/idle(/run) blending and a one-shot action on E.
// Paths come from src/config.js (written by `tjs.mjs new --template third-person --model ... --level ...`).
import * as THREE from 'three';
import { createApp } from './engine/app.js';
import { Input, DEFAULT_ACTIONS } from './engine/input.js';
import { Assets } from './engine/assets.js';
import { Character } from './engine/character.js';
import { Physics } from './engine/physics.js';
import { CONFIG } from './config.js';

const C = {
  walkSpeed: 1.3, runSpeed: 3.0,                 // m/s the game asks for; the walk cycle tempo follows (foot lock)
  radius: 0.28,                                  // capsule radius (m)
  action: 'Wave',                                // one-shot clip on E / gamepad X
  camDist: 3.2, camPitch: 0.42, camHeight: 1.3,  // follow camera
  levelLightScale: 0.012,                        // Blender-exported point lights (candela) are far too bright here
  ...CONFIG,
};

const app = createApp({ background: 0x1c2027, environment: 0.35, near: 0.05, far: 100 });
const { scene, camera, params } = app;
const assets = new Assets(app.renderer);
const ACTIONS = structuredClone(DEFAULT_ACTIONS);
ACTIONS.axes.camYaw = { neg: ['KeyZ'], pos: ['KeyX'], padAxis: 2 };
const input = new Input(ACTIONS);

// ---------------------------------------------------------------- lights
scene.add(new THREE.HemisphereLight(0xe8eeff, 0x3a3228, 0.6));
const sun = new THREE.DirectionalLight(0xfff0dd, 1.2);
sun.position.set(4, 8, 5);
sun.castShadow = true;
sun.shadow.mapSize.set(2048, 2048);
Object.assign(sun.shadow.camera, { left: -6, right: 6, top: 6, bottom: -6, near: 0.5, far: 25 });
sun.shadow.bias = -0.0004;
sun.shadow.normalBias = 0.03;
scene.add(sun, sun.target);

// ---------------------------------------------------------------- load everything (progress bar in #loading)
const [levelGltf, player, physics] = await Promise.all([
  assets.gltf(C.level),
  Character.load(assets, C.model, { metaUrl: C.modelMeta, walkSpeed: C.walkSpeed, runSpeed: C.runSpeed, yawOffset: C.yawOffset || 0 }),
  Physics.create(),
]);

const level = levelGltf.scene;
level.traverse((o) => {
  if (o.isMesh) { o.castShadow = true; o.receiveShadow = true; }
  if (o.isLight) { o.intensity *= C.levelLightScale; o.castShadow = false; }
});
scene.add(level);

// static colliders: every node with glTF extras collider: "box" (scenario-kit output), plus walls around the bounds
const colliders = physics.addStaticFromGltf(level);
const bounds = new THREE.Box3().setFromObject(level);
const invisibleWalls = new Set();                 // keep the player in, but let the camera see past them
{
  const c = bounds.getCenter(new THREE.Vector3()), s = bounds.getSize(new THREE.Vector3()), t = 0.1, h = 2;
  invisibleWalls.add(physics.addBox([c.x, h / 2, bounds.min.z - t], [s.x / 2 + t, h / 2, t]));
  invisibleWalls.add(physics.addBox([c.x, h / 2, bounds.max.z + t], [s.x / 2 + t, h / 2, t]));
  invisibleWalls.add(physics.addBox([bounds.min.x - t, h / 2, c.z], [t, h / 2, s.z / 2 + t]));
  invisibleWalls.add(physics.addBox([bounds.max.x + t, h / 2, c.z], [t, h / 2, s.z / 2 + t]));
}
if (params.get('debug') === 'physics') scene.add(physics.debugMesh());

// spawn: a node named "spawn" in the level, else CONFIG.spawn, else the level centre
const spawnNode = level.getObjectByName('spawn') || level.getObjectByName('Spawn');
const centre = bounds.getCenter(new THREE.Vector3());
const want = spawnNode ? spawnNode.getWorldPosition(new THREE.Vector3()).toArray() : C.spawn || [centre.x, 0, centre.z];
const spawn = physics.findFreeSpot(want[0], want[2], { radius: C.radius, height: player.height, y: want[1] }) || want;
scene.add(player.root);
const body = physics.createCharacter({ radius: C.radius, height: player.height, position: spawn });
player.root.position.copy(body.position);
player.yaw = player.root.rotation.y = C.spawnYaw ?? 0;   // glTF characters face +Z; the camera starts at +Z

// ---------------------------------------------------------------- camera (orbit follow + wall avoidance)
let camYaw = C.camYaw ?? 0, dragging = false, waves = 0;
const camTarget = new THREE.Vector3(), camWant = new THREE.Vector3();
app.renderer.domElement.addEventListener('pointerdown', (e) => { dragging = true; e.target.setPointerCapture(e.pointerId); });
app.renderer.domElement.addEventListener('pointerup', () => { dragging = false; });
app.renderer.domElement.addEventListener('pointermove', (e) => { if (dragging) camYaw -= e.movementX * 0.006; });

function updateCamera(dt, snap = false) {
  camYaw -= input.axis('camYaw') * dt * 2.2;
  camTarget.copy(player.root.position).y += C.camHeight;
  const dir = new THREE.Vector3(Math.sin(camYaw) * Math.cos(C.camPitch), Math.sin(C.camPitch), Math.cos(camYaw) * Math.cos(C.camPitch));
  let dist = C.camDist;
  const hit = physics.raycast(camTarget, dir, C.camDist, { exclude: body.collider, predicate: (c) => !invisibleWalls.has(c) });
  if (hit) dist = Math.max(0.15, hit.distance - 0.2);            // pull in front of the wall instead of clipping
  player.root.visible = dist > 0.8;                                // camera squeezed into the head: hide the body
  camWant.copy(camTarget).addScaledVector(dir, dist);
  if (snap) camera.position.copy(camWant); else camera.position.lerp(camWant, Math.min(1, dt * 10));
  camera.lookAt(camTarget);
}
updateCamera(0, true);

// ---------------------------------------------------------------- fixed update
const fwd = new THREE.Vector3(), right = new THREE.Vector3(), move = new THREE.Vector3();
// Gameplay pause lives here, not in app.paused: app.paused freezes the whole loop (it is the debug/step freeze
// used by __game.pause()/step()), so the unpause key would never be read again.
let gamePaused = false;
app.onUpdate((dt) => {
  input.update();
  if (input.pressed('pause')) gamePaused = !gamePaused;
  if (gamePaused) return;
  if (input.pressed('action') && player.state !== 'action' && player.clips[C.action]) { waves++; player.action(C.action); }

  const m = input.vector('moveX', 'moveY');
  fwd.set(-Math.sin(camYaw), 0, -Math.cos(camYaw));               // camera forward on the ground
  right.set(-fwd.z, 0, fwd.x);
  move.copy(fwd).multiplyScalar(m.y).addScaledVector(right, m.x);

  const vel = player.locomote(dt, move, input.down('run'));
  body.move(vel, dt);
  physics.step(dt);
  player.root.position.copy(body.position);
  player.update(dt);
  updateCamera(dt);
  sun.target.position.copy(player.root.position);
  sun.position.copy(player.root.position).add(new THREE.Vector3(4, 8, 5));
});

const hud = document.getElementById('hud');
app.onRender(() => {
  const s = player.snapshot();
  hud.textContent = `${s.state.padEnd(6)} ${s.clip}  ${s.speed.toFixed(2)} m/s  x${s.timeScale.toFixed(2)}\n` +
    `WASD move · Shift run · E ${C.action} · drag / Z X camera`;
});

// ---------------------------------------------------------------- debug API extras
app.setState(() => ({
  gamePaused,
  player: { ...player.snapshot(), grounded: body.grounded }, spawn,
  camera: camera.position.toArray().map((v) => +v.toFixed(3)),
  camYaw: +camYaw.toFixed(3), waves, playerVisible: player.root.visible,
  bounds: [bounds.min.toArray(), bounds.max.toArray()].map((a) => a.map((v) => +v.toFixed(2))),
}));
Object.assign(window.__game, {
  player, physics, body, level, colliders, input,
  clipSpeeds: player.speeds,
  teleport(x, z, yaw = player.yaw) { body.teleport(x, 0, z); player.root.position.copy(body.position); player.yaw = player.root.rotation.y = yaw; updateCamera(0, true); return app.state(); },
  setCamYaw(y) { camYaw = y; updateCamera(0, true); },
});

app.renderer.compile(scene, camera);   // compile shaders now instead of hitching on the first frames
app.ready();
app.start();
