# three.js pitfalls for LLMs (checked against the vendored r186 / 0.186.1)

Most three.js code in training data is r100-r150. These are the differences that break or silently degrade
games today. Facts marked (verified) were checked on this machine with the vendored build
(`node` import of `three@0.186.1`, or a headless page run through `tdbg.mjs check`).

## Removed / renamed (code from old tutorials fails)

| Old code | Now | Notes |
|---|---|---|
| `new THREE.Geometry()`, `geometry.vertices`, `faces` | `BufferGeometry` + `setAttribute('position', new BufferAttribute(Float32Array, 3))` | `THREE.Geometry` is `undefined` (verified) |
| `examples/js/...`, `THREE.GLTFLoader` global | `import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js'` | needs the `three/addons/` import-map entry (the scaffold has it) |
| `'three/examples/jsm/...'` in a no-build page | `'three/addons/...'` | `three/examples/jsm/` is not in the import map -> `TypeError: Failed to resolve module specifier` (verified) |
| `renderer.outputEncoding = sRGBEncoding`, `texture.encoding` | `renderer.outputColorSpace = THREE.SRGBColorSpace`, `texture.colorSpace = THREE.SRGBColorSpace` | `THREE.sRGBEncoding` is `undefined` (verified) |
| `renderer.physicallyCorrectLights = true`, `renderer.useLegacyLights` | nothing: physical light units are the only mode | both are gone from the source (verified) |
| `BufferGeometryUtils.mergeBufferGeometries` | `mergeGeometries` | old name `undefined` (verified) |
| `new THREE.Clock()` | `new THREE.Timer()`; call `timer.update(timestamp)` each frame, then `getDelta()` | Clock logs `THREE.Clock: This module has been deprecated. Please use THREE.Timer instead.` (verified) |
| `renderer.shadowMap.type = THREE.PCFSoftShadowMap` | `THREE.PCFShadowMap` (or `VSMShadowMap`) | logs `PCFSoftShadowMap has been removed. Using PCFShadowMap instead.` (verified) |
| `requestAnimationFrame(loop)` with WebXR / WebGPU | `renderer.setAnimationLoop(fn)` | works everywhere, required for XR; the scaffold uses it |

## Color management (the "washed out" / "too dark" bugs)

- `renderer.outputColorSpace` defaults to `SRGBColorSpace` and `ColorManagement.enabled` is `true`; the working
  space is `srgb-linear` (verified). Do not "fix" this by setting linear output.
- Hex colors in materials (`color: 0xff8800`) are treated as sRGB and converted for you.
- **Textures you load yourself default to `colorSpace = ''` (NoColorSpace)** (verified). Color maps (albedo,
  baseColor, emissive, UI sprites) need `tex.colorSpace = THREE.SRGBColorSpace` or they look washed out/too
  bright; data maps (normal, roughness, metalness, AO, height) must stay `NoColorSpace`.
  `assets.texture(url, { srgb: true|false })` handles this. GLTFLoader sets it correctly for glTF materials.
- Tone mapping: the scaffold uses `ACESFilmicToneMapping`. With `NoToneMapping` bright lights clip to white.
  Tone mapping only applies when rendering to the screen (not to render targets).

## Lights (physical units since r155)

- `PointLight`/`SpotLight` `decay` defaults to **2** (inverse square) and `intensity` is in **candela** (verified:
  `decay: 2`, `intensity: 1`). Intensity 1 at 5 m is almost nothing: game lights are typically 10-200 cd for a
  room lamp, or set `decay = 0` for an old-style unattenuated light. Old tutorials use `intensity: 1, distance: 100`
  and get black scenes.
- `DirectionalLight` intensity ~ lux-like scale: 1-3 is daylight-ish with ACES. `HemisphereLight` / `AmbientLight`
  0.3-1.5 as fill.
- glTF `KHR_lights_punctual` lights from Blender arrive in candela/lux exactly as exported, often thousands
  (TrellisTest: 2174 cd and 6522 cd) -> overexposed. Scale after load: `if (o.isLight) o.intensity *= 0.012`.
- **No light at all = black PBR materials** (`MeshStandardMaterial`/`MeshPhysicalMaterial`). `MeshBasicMaterial`
  ignores lights.
- **Metals render nearly black without an environment map.** Set `scene.environment` (the scaffold does it with
  `RoomEnvironment` via `PMREMGenerator`, intensity `scene.environmentIntensity = 0.5`). Verified: gold coins
  were dark brown before, gold after.

## Shadows

```js
renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFShadowMap;
sun.castShadow = true; sun.shadow.mapSize.set(2048, 2048);
Object.assign(sun.shadow.camera, { left: -15, right: 15, top: 15, bottom: -15, near: 1, far: 40 });  // tight box!
sun.shadow.bias = -0.0005; sun.shadow.normalBias = 0.02;   // acne vs peter-panning trade-off
mesh.castShadow = true; ground.receiveShadow = true;        // both flags, per mesh
scene.add(sun, sun.target);                                 // move sun AND sun.target with the player
```

- A directional shadow only covers its orthographic `shadow.camera` box; too large = blurry, too small = shadows
  cut off. Follow the player with light + target.
- Each shadow-casting light renders the scene again. Keep one.
- Skinned meshes need `frustumCulled = false` (bounds are the bind pose) or limbs pop out (Character does it).

## Renderer basics

- `renderer.setPixelRatio(Math.min(devicePixelRatio, 2))` - 3x phones cost 2.25x the pixels of 2x for nothing.
- Resize: update `camera.aspect`, call `camera.updateProjectionMatrix()`, then `renderer.setSize(w, h)`.
  Forgetting `updateProjectionMatrix()` after changing fov/near/far/aspect = stretched or unchanged view.
- `near`/`far`: keep `far/near` small (0.1 / 500 for room-to-level scale). A tiny `near` (0.001) wastes depth
  precision and makes nearby surfaces flicker (z-fighting); coplanar surfaces flicker at any setting - offset
  decals a few mm or use `polygonOffset`.
- Transparent objects sort per object, not per triangle; use `depthWrite: false` for particles/glass and
  `alphaTest` for cut-out foliage instead of `transparent: true`.
- `renderer.compile(scene, camera)` after loading avoids shader-compile hitches on first view.

## Assets

- Units are meters; glTF is +Y up, characters face +Z. A model 100x too big/small usually came from cm/mm.
- `Box3().setFromObject(obj, true)` (precise) gives skinned/posed bounds; use it to ground and scale.
- Never `gltf.scene.clone()` an animated character: the clone's SkinnedMesh still uses the ORIGINAL bones (verified:
  same bone objects) and stays glued to the original. Use `SkeletonUtils.clone` (`three/addons/utils/SkeletonUtils.js`).
- Clip names are case sensitive: `AnimationClip.findByName(anims, 'walk')` returns `null` when the clip is
  `Walk` and `mixer.clipAction(null).play()` throws `Cannot read properties of null (reading 'play')` (verified).
- `mixer.update(dt)` every tick or nothing animates (verified: action.time stays 0 without it).
- Draco / Meshopt / KTX2 need decoders configured on the GLTFLoader (`setDRACOLoader`, `setMeshoptDecoder`,
  `setKTX2Loader(... .detectSupport(renderer))`). engine/assets.js does it with the vendored
  `addons/libs/draco/gltf/` and `addons/libs/basis/` (verified loading all three formats).

## Memory

- `scene.remove(mesh)` does not free GPU memory. Dispose geometry, materials and their textures
  (`disposeTree(obj)` in app.js). Verified: 50 add/remove cycles without dispose took `renderer.info.memory.geometries`
  from 10 to 60; the same cycles with dispose kept it at 60.
- Cache loaded GLBs (Assets does) and clone instead of reloading.

## Rapier (physics)

- `await RAPIER.init()` before creating anything. Without it: `TypeError: Cannot read properties of undefined
  (reading 'rawintegrationparameters_new')` (verified). `Physics.create()` does it.
- Scene queries (raycast, `intersectionWithShape`, character controller) only see colliders after a
  `world.step()` (the broad phase updates there). `physics.js` syncs automatically before queries.

## WebGL vs WebGPU in r186

- `WebGLRenderer` (`import * as THREE from 'three'`) is the default and what the scaffold uses.
- `WebGPURenderer` lives in `three/webgpu` (`three.webgpu.js`, node materials like `MeshStandardNodeMaterial`,
  TSL shaders from `three/tsl`). It falls back to a WebGL2 backend when WebGPU is unavailable. Verified headless
  here: `navigator.gpu` exists but no adapter -> `THREE.WebGPURenderer: WebGPU is not available, running under
  WebGL2 backend.` and the scene still renders. It needs `await renderer.init()` before the first render.
- Do not mix: objects/materials from `three` and from `three/webgpu` are separate builds; pick one entry point.
  `ShaderMaterial`/`onBeforeCompile` GLSL hacks do not work on WebGPURenderer (use TSL there).
- Choose WebGL for games that must run everywhere today; use `three/webgpu` only if you need compute/TSL.

## Misc

- `THREE.setConsoleFunction(fn)` exists in r186 (all three warnings go through it) - handy to collect warnings.
- Top-level `await` works in module scripts; the scaffold relies on it.
- `structuredClone(DEFAULT_ACTIONS)` before modifying the shared action map.

## Gameplay pause vs `app.paused`
`app.paused` freezes the whole loop: it is the debug/step freeze behind `__game.pause()` / `__game.step()`. Using it as the
in-game pause makes the game impossible to unpause, because the update that reads the pause key never runs again. The templates keep a separate
`gamePaused` flag inside `onUpdate`: input is polled, the frame still renders, and gameplay returns early. It is exposed as
`state().gamePaused`. Proof: `threejs-debug/examples/pause-playtest.json` (pause, no movement, unpause, movement).
