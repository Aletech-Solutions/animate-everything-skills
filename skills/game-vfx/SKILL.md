---
name: game-vfx
description: "Tested, drop-in visual effects for Godot 4.7 and three.js r186 with the same API and preset names in both engines: 20 pooled particle presets (hit spark, explosion with fireball/smoke/debris/shockwave, fire, torch, smoke, magic charge/trail/impact, heal/buff aura, pickup sparkle, level-up, muzzle flash, rain, snow, fireflies, splash), sword and projectile trails, mesh shaders (hit flash, dissolve, outline, rim glow, toon, water, foliage wind, shield), screen effects (shake, hit-stop, damage vignette, chromatic pulse, fade, bloom/glow, colour grading) and decals. One command installs it (Godot VFX autoload or three.js module); every effect was verified on rendered contact sheets. Use when the user says add particles, explosion, hit or impact effect, dissolve/outline/toon/water shader, screen shake, hit stop, bloom, glow, decals, rain/snow, sword trail, or make the game feel juicy, in a Godot or three.js game."
---

# game-vfx: juice that actually renders (Godot 4.7 + three.js r186)

Do not improvise particle systems or shaders: install this and call it. Same preset names and the same API shape in
both engines; every effect below was rendered and looked at (contact sheets listed at the end) and loads with 0 errors.

```bash
K=~/.agents/skills/game-vfx
python3 $K/scripts/add_vfx.py <project>              # detects Godot (project.godot) or three.js (index.html)
python3 $K/scripts/add_vfx.py <project> --with-test  # + the pool/leak test (Godot tests/, three.js vfx-playtest.json)
```

- **Godot**: copies `vfx/` (vfx.gd, vfx_trail.gd, vfx_presets.gd, shaders/, textures/) to `res://vfx/` and registers
  the autoload `VFX="*res://vfx/vfx.gd"`. Then `python3 ~/.agents/skills/godot-dev/scripts/gd.py check <project>` (0 errors).
- **three.js** (a `tjs.mjs new` project): copies `src/vfx/` (vfx.js, vfx-mesh.js, vfx-trail.js, vfx-post.js,
  presets.js, textures/). Uses the vendored `three/addons/` (UnrealBloomPass, DecalGeometry) that the scaffold ships.

## Use it

Godot (any script, the autoload is global):
```gdscript
VFX.spawn("explosion", global_position)                    # pooled one-shot, recycles itself
var fire := VFX.spawn("fire", pos)          # looping preset: keeps going until...
VFX.stop(fire)                              # ...stopped (particles finish, then back to the pool)
VFX.spawn("heal_aura", Vector3.ZERO, {"parent": player})   # follows a node; position is local to it
VFX.spawn("hit_spark", hit_point, {"dir": hit_normal, "scale": 1.5, "color": Color.CYAN})
VFX.hit_flash(enemy)                        # white flash, skinned or static, materials untouched
await VFX.dissolve(enemy, 1.0)              # death; {"reverse": true} = spawn-in, {"free": true} = queue_free after
VFX.outline(chest, Color.GOLD, 0.03)        # VFX.clear_outline(chest)
VFX.shake(0.4); VFX.hitstop(80); VFX.damage_flash(); await VFX.fade_out(0.5); await VFX.fade_in(0.5)
VFX.setup_environment("glow")               # WorldEnvironment glow + tonemap + grade preset
var t := VFX.trail($Sword/Tip, $Sword/Base) # ribbon; t.emitting = false to let it shrink away
VFX.decal("scorch", point, normal, 2.0)
```

three.js (`src/main.js` of a threejs-game project):
```js
import { VFX } from './vfx/vfx.js';
const vfx = new VFX(app);          // hooks app.onUpdate (fixed step) + app.render (shake, bloom); pass {scene,camera,renderer} without app
await vfx.ready;                   // textures loaded
vfx.spawn('explosion', pos);                         // pos: Vector3 or [x, y, z]
const fire = vfx.spawn('fire', [0, 0, 0]); vfx.stop(fire);
vfx.spawn('heal_aura', [0, 0, 0], { parent: player });
vfx.spawn('hit_spark', p, { dir: normal, scale: 1.5, color: 0x66ffff });
vfx.hitFlash(enemy); await vfx.dissolve(enemy, 1); vfx.outline(chest, 0xffcc33, 0.03);
vfx.shake(0.4); vfx.hitstop(80); vfx.damageFlash(); await vfx.fadeOut(0.5);
vfx.enableBloom(); vfx.grade('warm');
const t = vfx.trail(tipObj, baseObj);  vfx.decal(groundMesh, 'scorch', point, normal, 2);
Object.assign(window.__game, { vfx });   // lets tests assert vfx.stats()
```
Without `app`: call `vfx.update(dt)` in your fixed update and `vfx.render()` instead of `renderer.render(scene, camera)`.

Names: Godot snake_case (`hit_flash`, `damage_flash`, `chromatic_pulse`, `apply_wind`), three.js camelCase
(`hitFlash`, `damageFlash`, `chromaticPulse`, `applyWind`). Preset names are identical strings.
Full API with every parameter: `references/api-godot.md`, `references/api-threejs.md`.

## Index: effect -> Godot -> three.js -> verified

Godot files are under `godot/vfx/` (installed to `res://vfx/`), three.js under `threejs/vfx/` (installed to `src/vfx/`).
"F+ / Mob / Compat" = rendered in Godot Forward+ / Mobile / Compatibility; "3js" = rendered by tdbg (WebGL2, GPU).

| effect | how to call | Godot | three.js | verified |
|---|---|---|---|---|
| hit spark / impact | `spawn("hit_spark")` (shake 0.15) | vfx.gd + presets | vfx.js + presets.js | F+ Compat 3js |
| stylised hit flash (blood-free) | `spawn("hit_flash")` | " | " | F+ Compat 3js |
| dust puff (footstep, landing) | `spawn("dust_puff", {"scale": 1.6})` for landings | " | " | F+ Compat 3js |
| explosion (flash, fireball, smoke, debris, sparks, shockwave ring, light, shake 0.7) | `spawn("explosion")` | " | " | F+ Mob Compat 3js |
| fire / torch (loop, flickering light) | `spawn("fire")`, `spawn("torch")` + `stop()` | " | " | F+ Mob Compat 3js |
| smoke column (loop) | `spawn("smoke_column")` | " | " | F+ Compat 3js |
| magic charge (loop, converging) | `spawn("magic_charge")` | " | " | F+ Mob Compat 3js |
| magic projectile trail / impact | `spawn("magic_trail", {parent: orb})`, `spawn("magic_impact")` | " | " | F+ Compat 3js |
| heal / buff aura (loop) | `spawn("heal_aura", {parent: char})`, `buff_aura` | " | " | F+ Compat 3js |
| pickup sparkle (loop) / collect burst | `pickup_sparkle`, `collect_burst` | " | " | F+ Compat 3js |
| level-up pillar | `spawn("level_up")` | " | " | F+ Compat 3js |
| muzzle flash (points along local -Z) | `spawn("muzzle_flash", {basis/quaternion})` or parent = muzzle | " | " | F+ Compat 3js |
| rain / snow (camera-local, pre-filled) | `spawn("rain")`, `spawn("snow")` | " | " | F+ Mob Compat 3js |
| fireflies / ambient motes | `spawn("fireflies")` | " | " | F+ Compat 3js |
| waterfall splash (optional) | `spawn("waterfall_splash")` | " | " | F+ Compat 3js |
| weapon swing trail (2 sockets) | `trail(tip, base)` | vfx_trail.gd | vfx-trail.js | F+ Compat 3js |
| projectile trail (1 socket + width) | `trail(node, null, {width})` | vfx_trail.gd | vfx-trail.js | F+ Compat 3js |
| hit flash shader (skinned + static) | `hit_flash(node, color, dur)` | shaders/hit_flash.gdshader (overlay) | vfx-mesh.js overlay | F+ Compat 3js |
| dissolve (death / spawn, edge glow) | `dissolve(node, dur, {reverse})` | shaders/dissolve.gdshader | vfx-mesh.js onBeforeCompile (PBR kept) | F+ Compat 3js |
| outline (inverted hull) | `outline(node, color, width_m)` | shaders/outline.gdshader | vfx-mesh.js overlay | F+ Compat 3js |
| rim / fresnel glow | `rim(node, color, strength)` | shaders/rim.gdshader | vfx-mesh.js overlay | F+ Compat 3js |
| toon / cel bands | `toon(node, steps)` | shaders/toon.gdshader | MeshToonMaterial + gradient | F+ Compat 3js |
| water surface | `make_water(size)` / `makeWater(size)` | shaders/water.gdshader (depth tint + shore foam) | ShaderMaterial (crest foam, no depth foam) | F+ Compat 3js |
| foliage wind sway | `apply_wind(node)` / `applyWind(obj)` (MultiMesh/InstancedMesh ok) | shaders/foliage_wind.gdshader | onBeforeCompile | F+ Compat 3js (pixel diff t vs t+0.4 s) |
| shield bubble + hit ripple | `make_shield(r)`, `shield_hit(s, point)` | shaders/shield.gdshader (+ ground intersection) | ShaderMaterial | F+ Compat 3js |
| screen shake (trauma) | `shake(0..1)` | Camera3D h/v_offset | camera offset only during render | F+ Compat 3js |
| hit-stop | `hitstop(ms)` | Engine.time_scale | scales app.update dt | F+ Compat 3js + tests |
| damage vignette / red flash | `damage_flash()`, `set_vignette(a)` | shaders/vignette.gdshader | DOM overlay | F+ Compat 3js |
| chromatic pulse | `chromatic_pulse()` | shaders/chromatic.gdshader | composer grade pass | F+ Compat 3js |
| fade to black | `await fade_out()/fade_in()` | ColorRect | DOM overlay (Promise) | F+ Compat 3js |
| bloom / glow + tonemap + grading | `setup_environment(p)` / `enableBloom()`, `grade(p)` | Environment | EffectComposer + UnrealBloomPass + OutputPass | F+ Mob 3js (Compat: off, see caveats) |
| grade presets glow warm cold noir vibrant dusk none | same names | vfx.gd GRADES | vfx-post.js GRADES | F+ Compat 3js |
| decals: scorch, footprints, any texture | `decal("scorch", p, n, size)` / `decal(mesh, 'scorch', p, n, size)` | Decal node pool | DecalGeometry pool | F+ 3js (Compat: not drawn) |

## Presets (shared, data-driven)

`presets.json` is the single source; `scripts/build_presets.py` regenerates `godot/vfx/vfx_presets.gd` (a `const`
Dictionary, because Godot export drops plain .json files) and `threejs/vfx/presets.js`. Add your own without editing
the skill: `add_vfx.py <proj> --presets mine.json` (merged over the shipped ones), or at runtime
`VFX.register_preset("name", {...})` / `vfx.registerPreset('name', {...})`.

A preset = `layers` (one emitter each) + optional `loop`, `duration`, `preprocess` (s, pre-fills ambient loops),
`follow_camera`, `shake`, `light {color, energy, range, time, flicker}`. Layer keys: `tex` (soft spark smoke star ring
flare drop flake), `blend` (add | alpha), `count` (one-shot) or `rate` (loop), `lifetime [min,max]`, `delay`,
`shape {type: point|sphere|box|ring, radius, size, surface}`, `offset`, `dir`, `spread` (deg), `speed`, `gravity`,
`drag` (linear m/s^2), `radial` (+out / -in), `size [start,end]`, `size_rand`, `spin [deg/s]`, `colors [[t,"#rrggbbaa"]]`,
`billboard` (camera | stretch | flat), `stretch`, `energy` (>1 = HDR, blooms), `turbulence`. Details and recipes for
new effects: `references/presets.md`. **Do not put `turbulence` on things that must keep falling/rising** (snow, rain,
smoke columns): Godot turbulence redirects velocity, the particles wander off (measured: snow vanished).

## Verify what you added (always)

```bash
G=~/.agents/skills/godot-dev/scripts/gd.py; DBG=~/.agents/skills/threejs-debug/scripts/tdbg.mjs
python3 $G check <proj>; python3 $G test <proj>              # with --with-test: 8 tests, pool back to baseline
python3 $G shot <proj> --frames 120                           # LOOK at the sheet: effects must be visible
node $DBG check <proj>; node $DBG play <proj> <proj>/vfx-playtest.json   # 23 asserts (needs __game.vfx + mesh 'Ground')
node $DBG shot <proj> --eval "__game.vfx.spawn('explosion',[0,1,0])" --steps 4 --dt 0.05 --every 1
```
One-shot effects peak in the first 0.1-0.3 s: capture early (`--every 3` / `--dt 0.05`), not after 2 s.

## Galleries (worked examples, every effect on one timeline)

| | project | command | contact sheets |
|---|---|---|---|
| Godot | `~/personal/game-skills-tests/vfx-godot/` (`scripts/gallery.gd`, scenes `gallery_{particles,meshes,screen}.tscn`) | `gd.py shot . --scene res://scenes/gallery_particles.tscn --frames 1442 --every 60` (meshes 722, screen 782) | `.gdtool/shots/{particles,meshes,screen}/contact_sheet.png`, Compatibility: `*_compat/`, Mobile: `tune_mobile/` |
| three.js | `~/personal/game-skills-tests/vfx-threejs/` (`src/main.js`, `playtest.json`) | `tdbg shot . --eval "__gallery.start('particles')" --steps 23 --dt 1 --every 1` (meshes 11, screen 12) | `shots/{particles,meshes,screen}/sheet.png` |

Slot i is captured exactly at t = i+1 s; every effect has its own station so tiles never overlap. Copies of the gallery
scripts and both tests live in `examples/` and `godot/tests/`. Godot tests: 8/8 pass (126-check pool round trip);
three.js playtest: 23/23 pass.

## Performance (AMD 680M iGPU, 640x360 Godot / 960x540 three.js)

- **three.js particles: 1 draw call per blend mode for ALL particles** (InstancedMesh, atlas). Typical effect 20-100
  particles, 0.3-1.1 ms render incl. scene; snow 2550 particles 1.7 ms. Bloom: +15 draw calls, ~+0.8 ms. CPU sim
  is ~0.1 ms per 1000 particles. Cap: `new VFX(app, { maxParticles: 8000 })`.
- **Godot**: one GPUParticles3D per layer (an explosion = 6 draw calls while alive), GPU time 0.9-3 ms per gallery tile
  incl. scene; glow ~+0.9 ms. Pooled: a second identical spawn costs no allocation.
- Mesh effects: hit flash / outline / rim = +1 draw of the mesh each (overlay); dissolve/toon/wind = 0 extra draws.
- Lights: explosion/fire/magic presets flash an OmniLight/PointLight. three.js keeps a fixed pool of 4 PointLights
  always in the scene (adding lights recompiles every material); Godot Mobile/Compatibility limit lights per mesh (8).
- Full tables per effect: `references/perf-and-caveats.md`.

## Renderer caveats (measured, details in references/perf-and-caveats.md)

- **Godot Compatibility (web export)**: GPUParticles3D works (all presets rendered); Decal nodes are NOT drawn;
  enabling Environment glow brightens every dark pixel (bg 26 -> 133/255 even at intensity 0.0001), so
  `setup_environment` turns glow off there (`VFX.compat_glow = true` forces it); HDR is clamped (energy > 1 just
  saturates). Water/shield depth effects work. `VFX.use_cpu_particles = true` (or project setting
  `vfx/use_cpu_particles`) switches to CPUParticles3D (stretched sparks lose camera facing).
- **Godot Mobile**: glow needs `glow_hdr_threshold 0.9` (set automatically); everything else as Forward+.
- **three.js**: WebGL2 only (uses `inverse()` in GLSL); no soft-particle depth fade and no depth-based water foam /
  shield intersection (would need a depth pre-pass); DOM overlays (vignette/fade) are captured by tdbg screenshots
  but not by `canvas.toDataURL`. WebGPURenderer is not supported (ShaderMaterial/onBeforeCompile GLSL).
- **Mobile GPUs**: keep `maxParticles` <= 3000, avoid `snow` (2500 particles) and bloom on low-end; additive overdraw of
  big flares is the main cost.

## Gotchas this skill already handles (don't reintroduce)

- Godot particle ramp colours need `vertex_color_is_srgb = true` or dark smoke renders light beige.
- Alpha smoke vs additive fire of the same effect: additive gets `render_priority = 1` (Godot) / renderOrder 11 (three.js)
  so fire draws over smoke, else the fireball turns black in Compatibility.
- Stretched / flat quads flip winding: three.js particle material is DoubleSide (they were culled = invisible sparks).
- Follow-camera loops are placed at the camera BEFORE restart so `preprocess` fills around the player.
- `get_meta(key, null)` errors when the key is missing in 4.7: use `has_meta` first. Typed vars of freed nodes error:
  check `is_instance_valid()` before assigning (effects parented to a node that gets freed are dropped cleanly).
- Shake only offsets the camera during render (three.js) / via h_offset/v_offset (Godot), so follow cameras keep working.
- `#include` chunks in a GLSL string must start on their own line (one-line shaders fail to compile).
- `decal()` is synchronous in three.js (static import), so it shows up in the same `__game.step`.

## Files

- `presets.json`, `scripts/build_presets.py`, `scripts/add_vfx.py`, `scripts/make_textures.py` (regenerates `textures/`)
- `godot/vfx/` vfx.gd (autoload), vfx_trail.gd, vfx_presets.gd, `shaders/*.gdshader`; `godot/tests/test_vfx_pool.gd`
- `threejs/vfx/` vfx.js, vfx-mesh.js, vfx-trail.js, vfx-post.js, presets.js
- `textures/` 8 particle sprites + atlas.png (three.js), noise, scorch, footprint, grass (demo foliage card)
- `examples/godot/gallery.gd`, `examples/threejs/gallery_main.js`, `examples/threejs/vfx-playtest.json`
- `references/api-godot.md`, `references/api-threejs.md`, `references/presets.md`, `references/perf-and-caveats.md`
