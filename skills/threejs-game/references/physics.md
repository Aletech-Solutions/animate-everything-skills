# Physics with Rapier (no bundler)

`@dimforge/rapier3d-compat` 0.21.0 ships `dist/rapier.mjs`: one 4.3 MB ES module with the wasm inlined as base64,
so it loads from a static server with only an import-map entry. Verified: imports and `init()`s in node and in
headless Chromium; the worked example's 18-assert playtest runs on it.

```bash
node ~/.agents/skills/threejs-game/scripts/tjs.mjs add rapier mygame
# -> vendor/rapier/rapier.mjs, import map "@dimforge/rapier3d-compat": "./vendor/rapier/rapier.mjs", src/engine/physics.js
```

## physics.js API

```js
import { Physics, RAPIER } from './engine/physics.js';
const physics = await Physics.create({ gravity: [0, -9.81, 0] });   // awaits RAPIER.init()
```

| Method | What |
|---|---|
| `step(dt)` | `world.timestep = dt; world.step()` - call once per fixed tick, after moving bodies |
| `addBox(center, half, quat?)` | static cuboid collider (arrays or Vector3) |
| `addStaticFromGltf(root, {filter})` | oriented box per node with `userData.collider === 'box'` (glTF extras land in `userData`); uses the node's own geometry bounds x world scale/rotation, or the subtree AABB for groups. Returns `[{name, center, half}]` |
| `createCharacter({radius, height, position, offset, maxSlope, step})` | kinematic capsule + `KinematicCharacterController` (slide, autostep 0.25 m, snap to ground 0.3 m). Returns a controller object |
| `findFreeSpot(x, z, {radius, height, y, maxRadius})` | nearest spot where the capsule fits (spiral, 0.2 m steps) - spawn points |
| `raycast(origin, dir, maxDist, {exclude, solid})` | `{distance, point, normal, collider}` or null |
| `debugMesh()` | LineSegments of all colliders (`world.debugRender()`), add to the scene |
| `sync()` | step once with dt 0 if colliders were added since the last step (queries call it) |
| `world` | the raw `RAPIER.World` for anything else (dynamic bodies, joints, events) |

Character controller object:

```js
const body = physics.createCharacter({ radius: 0.28, height: 1.8, position: [x, 0, z] });  // position = feet
body.move(velocity /* Vector3 m/s, y ignored */, dt, { jump: 0 /* m/s up */, gravity: -9.81 });
body.position      // feet position after the move (copy it to the visual)
body.grounded      // from computedGrounded()
body.teleport(x, y, z)
body.collider      // pass as `exclude` to raycasts (camera spring arm)
```

Order per tick: `input.update()` -> decide velocity -> `body.move(vel, dt)` -> `physics.step(dt)` -> copy positions
to meshes -> animate -> camera.

## Colliders from scenario-kit scenes (glTF extras)

scenario-kit writes `extras: {"collider": "box", "prop": "barrel", "size_m": [...]}` on prop/wall/floor nodes.
`tjs inspect level.glb` lists them. TrellisTest gives 7 boxes (2 barrels, chair, floor, lantern, north + west
walls). The room is open on the south and east sides, so the template adds 4 invisible walls around the level's
bounding box; remove that block for levels with their own walls.

## Dynamic objects (crates you can push, balls)

```js
const rb = physics.world.createRigidBody(RAPIER.RigidBodyDesc.dynamic().setTranslation(0, 2, 0));
physics.world.createCollider(RAPIER.ColliderDesc.cuboid(0.25, 0.25, 0.25).setRestitution(0.3), rb);
// each tick after physics.step(dt):
const t = rb.translation(), r = rb.rotation();
mesh.position.set(t.x, t.y, t.z); mesh.quaternion.set(r.x, r.y, r.z, r.w);
```

## Pitfalls (verified)

- Forgetting `await RAPIER.init()` -> `TypeError: Cannot read properties of undefined (reading
  'rawintegrationparameters_new')` at `new World`.
- Queries see no colliders before the first `world.step()` (the template's spawn search found "free space" inside
  a barrel until `sync()` was added).
- Spawning the capsule overlapping a collider pushes it out sideways on the first steps; use `findFreeSpot`.
- Gaps narrower than the capsule diameter block the player (the barrel/chair gap in TrellisTest is 0.5 m < 0.56 m).
- Camera spring arm: a hard minimum distance pushes the camera into the wall (the playtest caught
  `camera z = -2.065` inside the north wall); clamp low (0.15 m) and hide the body when the camera is that close.
