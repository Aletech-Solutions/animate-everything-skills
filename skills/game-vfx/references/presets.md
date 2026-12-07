# Presets: format and how to make a new effect

Source of truth: `presets.json` (skill root). After editing run `python3 scripts/build_presets.py`, then re-run
`add_vfx.py <proj>` (or pass `--presets mine.json` to merge your own file over the shipped one).

## Shipped presets
one-shot: hit_spark, hit_flash, dust_puff, explosion, magic_impact, collect_burst, level_up, muzzle_flash
loop (stop with VFX.stop / vfx.stop): fire, torch, smoke_column, magic_charge, magic_trail, heal_aura, buff_aura,
pickup_sparkle, rain, snow (follow_camera), fireflies, waterfall_splash

## Keys
Preset: layers[], loop, duration (s, one-shot recycle time; default = max delay + lifetime), preprocess (s, loops only),
follow_camera, shake (trauma 0..1 added on spawn), light {color, energy (Godot-like), range, time (fade s; 0 = constant), flicker}.
Layer: see SKILL.md. Semantics are Godot ParticleProcessMaterial's (drag = linear damping, spread = cone half-angle,
radial = radial_velocity, turbulence redirects velocity), and the three.js simulator copies them.

## Recipe for a new effect
1. Copy the closest preset (impact -> hit_spark, burst -> collect_burst, aura -> heal_aura, ambient -> fireflies).
2. One idea per layer: core flash (flare, count 1, 0.1-0.2 s), body (smoke/soft), detail (spark stretch), ground (ring flat).
3. Additive + energy 2-4 for light/fire/magic; alpha + energy 1 for smoke/dust (dark colours need alpha blend).
4. Colours end with alpha 00 so particles fade instead of popping.
5. Register at runtime to try it: `VFX.register_preset("my_fx", {...})`, then shoot it early (peaks at 0.1-0.3 s).
