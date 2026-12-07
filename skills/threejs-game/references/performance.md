# Performance checklist (three.js r186)

Measure first, then fix the biggest number:

```bash
node ~/.agents/skills/threejs-debug/scripts/tdbg.mjs perf mygame --seconds 5
```

Example (the worked example, real GPU, 960x540):

```
fps       60 over 4s   frame ms p50 16.7 / p95 16.7 / p99 16.8 / max 16.8   long(>33ms) 0
renderer  calls 20  triangles 161732  geometries 10  textures 16  programs 11  pixelRatio 1  canvas 960x540
scene     meshes 10 (visible 10, skinned 1, instanced 0/0)  materials 8  textures 11 (113.2 Mpix)  lights 4 (shadow 1)
hint      textures larger than 2048^2: 4096x4096 Image_0, ... - resize or KTX2-compress (gltfpack -tc).
hint      113.2 Mpix of textures (~602 MB VRAM uncompressed).
```

The same page on SwiftShader (CPU WebGL, `--gl swiftshader`) gave 8.4 fps with 867 ms spikes: headless FPS on
SwiftShader is only good for before/after comparisons. `renderer.info` numbers (calls, triangles, textures)
are exact on any backend.

In code: `renderer.info.render.calls / .triangles` (per frame, reset every render), `renderer.info.memory.geometries /
.textures` (alive on the GPU), `renderer.info.programs.length` (compiled shaders). `__game.info()` returns them.

## Budgets (desktop browser, 60 fps; halve for mobile)

| Thing | OK | Too much -> fix |
|---|---|---|
| draw calls | < 200 | merge static meshes, InstancedMesh, fewer materials |
| triangles / frame | < 1-2 M | decimate, LOD, cull |
| texture memory | < 256 MB | 1024-2048 px, KTX2, share materials |
| shadow casters | 1 directional | bake, fake blob shadows |
| pixel ratio | <= 2 | `setPixelRatio(Math.min(devicePixelRatio, 2))` |
| lights | 1 sun + hemisphere + env + few points | each light raises shader cost on every lit material |

## Draw calls

- One mesh x one material = one draw call (plus one more per shadow-casting light that sees it).
- Many copies of the same thing (trees, rocks, coins, bullets): `new THREE.InstancedMesh(geo, mat, count)` and
  `setMatrixAt(i, m)` + `instanceMatrix.needsUpdate = true`. 1000 trees = 1 call.
- Different geometries, same material, never move: merge them:
  `import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js'` (bake world matrices with
  `geo.applyMatrix4(mesh.matrixWorld)` first). `BatchedMesh` for many different geometries with one material.
- Share materials: 50 props with 50 identical-looking materials = 50 shader-uniform switches.

## Textures

- VRAM per texture ~ w x h x 4 x 1.33 (mips). A 4096^2 PNG = ~85 MB on the GPU no matter how small the file.
- Resize to what the screen shows (characters 1024-2048, props 512-1024).
- KTX2 (Basis) stays compressed on the GPU (4-8x less VRAM) - needs KTX2Loader (assets.js has it).
- `texture.anisotropy = 8` for floors seen at grazing angles (cheap on desktop).

### Optimize GLBs (all commands verified here)

```bash
# meshopt geometry + WebP textures resized to 2048: FoxRanger 27.6 MB -> 1.5 MB, animations intact, playtest passed
npx -y @gltf-transform/cli@4.5.1 optimize in.glb out.glb --compress meshopt --texture-compress webp --texture-size 2048
# Draco geometry only (barrel 258 KB -> 8.5 KB)
npx -y @gltf-transform/cli@4.5.1 draco in.glb out.glb
# meshopt with gltfpack (npm wasm build; NOTE it has no BasisU, so -tc fails here)
npx -y gltfpack@1.3.0 -i in.glb -o out.glb -cc
# KTX2 textures (Basis ETC1S, mipmaps) - see the header of scripts/ktx2ify.mjs for the one-time npm install
node ~/.agents/skills/threejs-game/scripts/ktx2ify.mjs in.glb out.glb
node ~/.agents/skills/threejs-game/scripts/tjs.mjs inspect out.glb   # shows the extensions it now needs
```

All three formats (Draco, Meshopt, KTX2) were loaded through `engine/assets.js` in headless Chromium with no
errors. The first `npx` run downloads the CLI (~40 s). The game-export skill does this per target platform
(LODs, budgets, verification).

## CPU side

- Allocate nothing per frame in hot loops: reuse `Vector3`s (`const _v = new THREE.Vector3()` at module level).
- `object.matrixAutoUpdate = false` + `updateMatrix()` once for static props in huge scenes.
- Raycasting against high-poly meshes is slow: raycast against simple proxies or use Rapier queries.
- Skinned meshes are the most expensive objects per vertex; keep crowds low-poly or use fewer bones.
- `renderer.compile(scene, camera)` after load (and `compileAsync`) avoids first-frame shader hitches.

## Culling and LOD

- Frustum culling is on by default per object (`frustumCulled`), using the bounding sphere. One giant merged
  level mesh can't be culled: split big levels into chunks.
- Skinned meshes need `frustumCulled = false` (bind-pose bounds) - so they always cost; keep them few.
- `THREE.LOD`: `lod.addLevel(highMesh, 0); lod.addLevel(lowMesh, 20)`; LOD files from gltf-transform
  `simplify` or gltfpack `-si 0.5`.
- Fog + a short `camera.far` lets you skip distant objects entirely.

## Memory leaks

- Watch `renderer.info.memory.geometries/textures` over time (tdbg `eval` or `perf`); they must not grow while
  playing the same level. Dispose on removal (`disposeTree` in app.js).
- JS heap: `tdbg perf` prints `heap ... MB used`; compare after N spawn/despawn cycles.
