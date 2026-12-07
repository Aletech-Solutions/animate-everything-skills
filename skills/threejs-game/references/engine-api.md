# Engine API (src/engine/*.js in every scaffolded game)

All files are plain ES modules you may edit. Import paths below are relative to `src/main.js`.

## app.js

```js
import { createApp, disposeTree, mulberry32 } from './engine/app.js';
const app = createApp({
  parent: document.body, fixedDt: 1 / 60, maxSubSteps: 5, antialias: true, shadows: true,
  background: 0x8fb3d1, fov: 60, near: 0.1, far: 500, maxPixelRatio: 2,
  environment: 0.5,          // RoomEnvironment IBL intensity (scene.environment); 0 = none
});
```

| Member | What |
|---|---|
| `app.renderer`, `app.scene`, `app.camera` | WebGLRenderer (sRGB output, ACES, PCF shadows), Scene, PerspectiveCamera |
| `app.onUpdate(fn)` | `fn(dt, app)` every fixed tick. All gameplay here |
| `app.onRender(fn)` | `fn(app)` before each drawn frame (HUD, cosmetics) |
| `app.setState(fn)` | `fn()` -> JSON merged into `__game.state()` |
| `app.ready()` | hide `#loading`, set `__game.ready = true` |
| `app.start()` | start `renderer.setAnimationLoop` (fixed-step accumulator, max 5 substeps, dt clamp 0.25 s) |
| `app.update(dt)`, `app.render()` | one tick / one frame by hand |
| `app.time`, `app.frame` | simulated seconds / ticks so far |
| `app.paused` | true = the loop neither updates nor renders (`__game.step` still works). `?paused` starts paused |
| `app.rng()` | seeded RNG in [0,1), seed from `?seed=N` (default 1) |
| `app.params` | `URLSearchParams` of the page URL (`?debug=physics` etc.) |
| `disposeTree(obj)` | dispose geometries/materials/textures under obj and remove it |

### window.__game (the contract the threejs-debug skill uses)

| Member | What |
|---|---|
| `ready` | boolean; tools wait for it (default timeout 60 s) |
| `step(seconds)` | run `round(seconds/fixedDt)` ticks (min 1), render once, return `state()` |
| `state()` | `{ time, frame, paused, ready, ...yourState }` (must be JSON-serializable) |
| `pause(on = true)`, `resume()`, `paused` | stop/start the real-time loop |
| `info()` | renders once and returns `{calls, triangles, points, lines, geometries, textures, programs, pixelRatio, size}` |
| `renderer`, `scene`, `camera`, `app`, `THREE` | direct handles for `tdbg eval` |
| `errors` | messages caught by the inline error catcher in index.html |

Add your own handles: `Object.assign(window.__game, { player, teleport(x, z) { ... } })`.
Determinism: same seed + same inputs + `step()` = same states, because the update only reads `dt`, input and `app.rng`.

## input.js

```js
import { Input, DEFAULT_ACTIONS } from './engine/input.js';
const map = structuredClone(DEFAULT_ACTIONS);
map.buttons.fire = { keys: ['KeyF', 'Enter'], pad: [5] };          // add actions
map.axes.camYaw = { neg: ['KeyZ'], pos: ['KeyX'], padAxis: 2 };
const input = new Input(map, { deadZone: 0.18 });
```

| Method | Returns |
|---|---|
| `update()` | call first in every tick (polls gamepad, computes edges) |
| `down(name)` | button held this tick |
| `pressed(name)` / `released(name)` | true only on the tick it went down / up (taps shorter than a tick still count) |
| `axis(name)` | -1..1 (keys, d-pad buttons, or gamepad axis beyond the dead zone; `invert` flips) |
| `vector('moveX','moveY')` | `{x, y}` clamped to length 1 (W/up = +y) |
| `setVirtual(code, down)` | hold a key from code (tests, touch buttons) |
| `snapshot()` | `{ held: [...codes], pad: id|null }` |

Keys use `KeyboardEvent.code`; game keys get `preventDefault` (no page scrolling); window blur releases all keys.

## assets.js

```js
import { Assets } from './engine/assets.js';
const assets = new Assets(app.renderer);                   // progress -> #loading .bar / .txt
const gltf = await assets.gltf('assets/level.glb');        // Draco + Meshopt + KTX2 ready; cached per URL
const tex = await assets.texture('assets/grass.png', { srgb: true, repeat: 8, anisotropy: 8 });   // .ktx2 too
const data = await assets.json('assets/level.json');       // throws on HTTP errors
const maybe = await assets.optionalJson('assets/x.json');  // null if missing (the 404 still shows in tdbg check)
```

Cached gltf = the same object each call: clone (`SkeletonUtils.clone` for skinned) instead of adding twice.
Decoder files come from `vendor/three/addons/libs/{draco/gltf,basis}/` and the meshopt decoder module.

## character.js / physics.js

See `character.md` and `physics.md`.
