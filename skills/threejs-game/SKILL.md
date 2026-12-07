---
name: threejs-game
description: "Build and run browser games with three.js from the command line, no bundler: scaffold a project with three.js 0.186.1 vendored behind an import map, a fixed-timestep loop, asset loader (glTF + Draco/Meshopt/KTX2), keyboard+gamepad action map, an animated-character module (crossfades, idle/walk/run/action state machine, foot-locked walk speed, root-motion removal) and optional Rapier physics (character controller, colliders from glTF extras), plus a window.__game debug API for headless testing. Use when the user asks to make a web game, a three.js game, a browser game, a WebGL game or 3D web demo, to put a glTF/GLB character or scene into a playable web page, to add physics/collisions or a third-person camera to a three.js scene, or to start a game that another agent can test headlessly. Pair with the threejs-debug skill to see, test and fix it."
---

# three.js games (build + run)

Everything is plain ES modules served as static files: no npm install in the project, no build step.
three.js **0.186.1** (r186) and **@dimforge/rapier3d-compat 0.21.0** are copied into `vendor/` and mapped with an
import map, so `import * as THREE from 'three'` and `import ... from 'three/addons/...'` just work.

```bash
TJS=~/.agents/skills/threejs-game/scripts/tjs.mjs      # node >= 18, stdlib only
DBG=~/.agents/skills/threejs-debug/scripts/tdbg.mjs    # headless checker (threejs-debug skill)
node $TJS --help
```

## 1. Start a game

```bash
node $TJS new mygame                      # basic template: capsule player, boxes, coins, follow camera
node $TJS new mygame --template third-person \
     --model path/to/Character_animated.glb --level path/to/Scene.glb   # character + level + Rapier
```

Expected output ends with `created basic game in /abs/path/mygame`. The first run downloads three.js once with
`npm pack` into `~/.cache/threejs-game/` (needs network once; later runs are offline). A non-empty dir is refused:
add `--force`. Flags go after the directory.

What you get:

```
mygame/
  index.html              import map + #loading bar + #hud + #errors overlay + inline error catcher
  src/main.js             YOUR GAME (edit this)
  src/config.js           (third-person) asset paths, overrides for the constants at the top of main.js
  src/engine/app.js       renderer/scene/camera, fixed 60 Hz update, resize, seeded rng, window.__game
  src/engine/input.js     keyboard + gamepad action map (Input, DEFAULT_ACTIONS)
  src/engine/assets.js    Assets: gltf()/texture()/json() with Draco, Meshopt, KTX2, progress bar, cache
  src/engine/character.js Character: animated glTF, play/crossfade, locomotion state machine
  src/engine/physics.js   (with --rapier or third-person) Physics: Rapier world, colliders, controller, raycast
  vendor/three/           three.module.js, three.core.js, three.webgpu.js, three.tsl.js, addons/ (all of them)
  vendor/rapier/          rapier.mjs (single file, wasm inlined)
  assets/                 your .glb / textures (third-person: player.glb, level.glb, player.clips.json)
```

## 2. Run it

```bash
node $TJS serve mygame --for 600          # prints  serving /abs/mygame at http://127.0.0.1:8080/
node $TJS serve mygame --port 0 --for 60  # any free port
```

ALWAYS pass `--for SECONDS` in an agent session so no server is left running (or kill it when done).
Never open `index.html` via `file://`: ES modules and GLB fetches are blocked by CORS there.
To look at the game yourself, do not open a browser: use the debug skill:

```bash
node $DBG check mygame        # errors, 404s, WebGL problems, blank-canvas detection, screenshot -> shots/check.png
node $DBG shot mygame --steps 20 --dt 0.1 --every 4 --hold KeyW   # frames + contact sheet shots/sheet.png
```

`check`/`shot` serve the directory themselves on a free port and stop it afterwards. Then Read the PNG.

## 3. Write the game (rules that keep it testable)

Open `src/main.js`. The skeleton is always:

```js
import * as THREE from 'three';
import { createApp } from './engine/app.js';
import { Input, DEFAULT_ACTIONS } from './engine/input.js';
import { Assets } from './engine/assets.js';

const app = createApp({ background: 0x8fb3d1 });      // app.renderer, app.scene, app.camera
const input = new Input(DEFAULT_ACTIONS);
const assets = new Assets(app.renderer);
const gltf = await assets.gltf('assets/thing.glb');   // top-level await is fine in modules
app.scene.add(gltf.scene);

app.onUpdate((dt) => {          // fixed 1/60 s ticks: ALL gameplay goes here
  input.update();               // first thing every tick
  const m = input.vector('moveX', 'moveY');            // {x, y}, length <= 1 (WASD/arrows/left stick)
  if (input.pressed('jump')) { /* edge-triggered */ }
});
app.onRender(() => { /* cosmetic only (HUD text) */ });
app.setState(() => ({ player: { pos: [x, y, z] }, score }));   // JSON for __game.state()
app.ready();                    // after loading: hides the loading bar, sets __game.ready = true
app.start();
```

Rules (the debug skill depends on them):

1. **Game logic only in `app.onUpdate`**, using its `dt`. Never use `performance.now()`, `Date.now()` or the
   render loop's delta for gameplay, and use `app.rng()` (seeded, `?seed=N`) instead of `Math.random()`.
   Then `__game.step(seconds)` replays exactly the same game every time.
2. **Call `app.ready()`** once assets are loaded. `__game.ready` stays false until then and the checker waits.
3. **Put everything a test may assert on in `app.setState`** (positions as arrays rounded to mm, state names,
   scores, counts). Expose handles for tests: `Object.assign(window.__game, { player, teleport(x, z) {...} })`.
4. Poll input in the update (`input.down/pressed/released/axis/vector`); do not move things inside key handlers.
5. Keep `renderer.outputColorSpace = SRGBColorSpace` (already set), mark color textures sRGB, dispose what
   you remove (`disposeTree(obj)` in app.js). Read `references/pitfalls.md` before writing three.js code from
   memory: several APIs changed after r150 (lights in physical units, `Clock` deprecated, `PCFSoftShadowMap` removed).

The `window.__game` API (from app.js): `ready`, `step(seconds)` (runs fixed ticks, renders once, returns state),
`state()`, `pause(on=true)`, `resume()`, `info()` (renderer.info summary), `renderer`, `scene`, `camera`,
`THREE`, `app`, `errors`. Details: `references/engine-api.md`.

Default actions (`DEFAULT_ACTIONS` in input.js, edit or extend per game): axes `moveX` (A/D, arrows, left stick),
`moveY` (W/S, arrows, left stick, up = +1), `lookX/lookY` (right stick); buttons `jump` (Space, pad A),
`run` (Shift, L3/RT), `action` (E, pad X), `alt` (Q, pad B), `pause` (P/Escape, Start). Codes are
`KeyboardEvent.code` (`KeyW`, `ShiftLeft`, `Space`, `ArrowUp`).

## 4. Characters and animation

```js
import { Character } from './engine/character.js';
const ch = await Character.load(assets, 'assets/player.glb', { metaUrl: 'assets/player.clips.json' /* or null */ });
app.scene.add(ch.root);
console.log(ch.clipNames);                 // exact clip names - case matters ('Walk' != 'walk')
app.onUpdate((dt) => {
  input.update();
  const dir = new THREE.Vector3(m.x, 0, -m.y);                 // world direction, length 0..1
  const vel = ch.locomote(dt, dir, input.down('run'));         // picks idle/walk/run, turns, returns m/s
  ch.root.position.addScaledVector(vel, dt);                   // or physics body.move(vel, dt)
  if (input.pressed('action')) ch.action('Wave');              // one-shot, locomotion resumes after
  ch.update(dt);                                               // mixer.update - nothing animates without it
});
```

- Works with Mixamo-style rigs (`Hips`, `LeftFoot`...) such as full-character / unimate output and the voxel
  rigs from rpg-character / animated-asset (`hips`, `footL`, `Prop_sword`...). Find the clip names first:
  `node $TJS inspect file.glb` (also lists bones, textures, extras, and warns when a clip's hips sit far from the rest pose).
- **Foot lock**: the walk/run cycle's ground speed comes from `clips.json` `speed_mps` when present, otherwise
  it is measured from the planted foot. The clip is played faster/slower (tempo clamped 0.6-2.5) so the feet
  cover the distance the body moves. `ch.speeds` shows the values (`FoxRanger Walk 0.574`, voxel `Orc Walk 0.185`).
- **No Idle clip?** An `Idle(pose)` is synthesized: the walk frozen on its feet-together frame.
  No Run clip: running reuses Walk at a higher tempo.
- **Root motion** in the hips track (characters drifting, or jumping when switching idle <-> walk) is removed by
  default (`inPlace: true`), keeping bob and sway. Voxel `Prop_*` weapons are hidden; `ch.setProp('sword')`.
- Several copies of one GLB: `Character.load(..., { clone: true })` (uses `SkeletonUtils.clone`; plain
  `.clone()` breaks skinned meshes). Options, internals and the state machine: `references/character.md`.

## 5. Physics (optional, Rapier)

```bash
node $TJS add rapier mygame       # vendors rapier.mjs, adds it to the import map, writes src/engine/physics.js
```

```js
import { Physics } from './engine/physics.js';
const physics = await Physics.create();                 // MUST await: loads the wasm (RAPIER.init())
const boxes = physics.addStaticFromGltf(level.scene);   // every node with extras collider: "box"
const spawn = physics.findFreeSpot(0, 0, { radius: 0.28, height: 1.8 });   // not inside a prop
const body = physics.createCharacter({ radius: 0.28, height: 1.8, position: spawn });
app.onUpdate((dt) => { body.move(vel, dt); physics.step(dt); ch.root.position.copy(body.position); });
const hit = physics.raycast(origin, dir, 10, { exclude: body.collider });     // {point, normal, distance} | null
```

`?debug=physics` in the third-person template draws the collider wireframes. More: `references/physics.md`.

## 6. The worked example (third-person)

`~/personal/game-skills-tests/threejs-fox/` was made with:

```bash
node $TJS new ~/personal/game-skills-tests/threejs-fox --template third-person --title "Fox in the Trellis room" \
  --model ~/personal/full-character-test/unimate-out/animated/FoxRanger_animated.glb \
  --level ~/personal/scenarios/TrellisTest/TrellisTest.glb
node $DBG play ~/personal/game-skills-tests/threejs-fox ~/personal/game-skills-tests/threejs-fox/playtest.json
# -> OK: 18 passed, 0 failed  (walk/idle blend, foot-lock tempo, walls, props, open-side bounds, run, Wave, camera vs wall)
```

FoxRanger walks around the room with collisions against every `collider: box` node, an orbit follow camera
(mouse drag or Z/X) that pulls in front of walls and hides the body when squeezed, Walk/Idle(pose) blending,
Shift to run, E to Wave. Change assets/constants in `src/config.js` (e.g. `action: 'Cheer'`, `spawn: [x, 0, z]`,
`walkSpeed`, `levelLightScale`). A voxel character works with the same template (clips.json is copied
automatically when it sits next to the GLB):
`node $TJS new orc --template third-person --model ~/personal/voxel-arena/assets/Orc/Orc_animated.glb --level <scene.glb>`.

## 7. Assets

```bash
node $TJS add asset mygame ~/some/Model.glb --name Hero   # -> assets/Hero.glb (+ Hero.clips.json if a clips.json sits next to it)
node $TJS inspect mygame/assets/Hero.glb                  # clips + durations, joints, textures + sizes, extras, lights
```

- Units are meters, +Y up, characters face +Z (glTF convention). If a model faces another way use
  `yawOffset` in `Character` options.
- Blender-exported `KHR_lights_punctual` point lights come in as candela and are usually far too bright
  in a game: scale them (`levelLightScale` in the third-person template; 0.012 for TrellisTest).
- Big GLBs (4096 textures) load fine but cost VRAM. Make them game-ready (verified on FoxRanger: 27.6 MB ->
  1.5 MB, still animates, playtest passes) - the result loads through `assets.gltf()` unchanged:
  `npx -y @gltf-transform/cli@4.5.1 optimize in.glb out.glb --compress meshopt --texture-compress webp --texture-size 2048`
  KTX2 / Draco recipes and the performance checklist: `references/performance.md` (or the game-export skill).

## 8. When something is wrong

Use the **threejs-debug** skill: `check` (errors, 404s, black screen), `shot` (look at frames), `eval`
(inspect state), `perf` (draw calls, triangles, textures, FPS), `play` (scripted playtest with asserts).
Errors -> causes -> fixes: `~/.agents/skills/threejs-debug/references/errors.md`.

## References

- `references/pitfalls.md` - three.js r150+ changes LLMs get wrong (color space, light units, removed APIs,
  addon paths, disposal, shadows, WebGPU status in r186). Read before writing three.js from memory.
- `references/performance.md` - draw calls, instancing, textures, culling, `renderer.info`, asset optimization.
- `references/engine-api.md` - every function in src/engine/*.js and the `__game` contract.
- `references/character.md` - Character options, locomotion state machine, foot lock, root motion, clips.json.
- `references/physics.md` - Rapier setup without a bundler, colliders from glTF extras, controller, raycasts.
