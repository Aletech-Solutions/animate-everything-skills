# Performance and renderer caveats (measured 2026-10-21, AMD Radeon 680M iGPU)

## Godot 4.7.2 Forward+ (640x360, gallery tile incl. ground/props; PERF lines printed by gallery.gd)
draw calls 12-27 and GPU 0.9-3.4 ms per particle tile (explosion 16 draws / 1.0 ms, fire 26 / 1.6 ms, snow 14 / 1.4 ms,
fireflies 27 / 1.6 ms). Each emitter layer = 1 draw call while alive. Glow adds ~0.9 ms.
Mesh tiles: hit flash +1 draw per mesh, outline +1, rim +1; dissolve/toon/wind 0 extra draws.

## three.js r186 (960x540, __gallery.bench(): 20 renders + gl.finish, bloom on)
All particles = 1 draw call per blend mode. Per tile 0.3-1.1 ms; snow 2553 particles 1.7 ms; rain 600 particles 0.6 ms.
Bloom (UnrealBloomPass) adds ~15 draw calls / ~0.8 ms. Real-time idle gallery: 60 fps, p99 16.8 ms.
Not measured: a real-time stress run with many simultaneous effects.

## Godot renderers
| | Forward+ | Mobile | Compatibility (web) |
|---|---|---|---|
| GPUParticles3D presets | yes | yes | yes (all 20 rendered) |
| HDR energy / glow | yes | glow threshold 0.9 (auto) | LDR; glow disabled by default (brightens darks) |
| Decal nodes | yes | yes | not drawn |
| water/shield depth texture | yes | yes | yes (#if CURRENT_RENDERER branch) |
| overlay shaders (flash/outline/rim) | yes | yes | yes (rim weaker without HDR) |
CPUParticles3D fallback: `VFX.use_cpu_particles = true` before the first spawn (convert_from_particles; stretched
sparks only align Y to velocity). Not needed for 4.7 Compatibility in our tests.

## three.js
WebGL2 required. No soft particles, no depth-based water foam / shield intersection. DOM overlays for vignette and
fade. Not compatible with WebGPURenderer (GLSL ShaderMaterial / onBeforeCompile).
