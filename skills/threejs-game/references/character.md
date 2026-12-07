# Character module (src/engine/character.js)

```js
import { Character } from './engine/character.js';
const ch = await Character.load(assets, 'assets/player.glb', {
  metaUrl: 'assets/player.clips.json',   // rpg-character / animated-asset sidecar, or null
  walkSpeed: 1.4, runSpeed: 3.5,          // m/s the game asks for (before foot lock)
  maxTempo: 2.5, minTempo: 0.6,           // allowed playback-speed range of the cycles
  turnRate: 12,                           // how fast the body turns to the move direction
  fade: 0.25,                             // default crossfade seconds
  inPlace: true,                          // strip root motion from the hips track
  yawOffset: 0,                           // radians, if the model does not face +Z
  height: null,                           // rescale to this height in m (speeds scale too)
  clone: false,                           // true for 2+ copies of one GLB (SkeletonUtils.clone)
  clipMap: { idle: 'Idle', walk: 'Walk', run: 'Run' },   // rename if your clips are called differently
});
scene.add(ch.root);
```

## Per tick

```js
const vel = ch.locomote(dt, dirWorld, runHeld);   // Vector3 m/s (reused object); zero while idle or in an action
body.move(vel, dt) /* physics */  or  ch.root.position.addScaledVector(vel, dt);
ch.update(dt);                                    // AnimationMixer.update
```

`dirWorld`: `THREE.Vector3` on the ground plane, length = stick strength 0..1. Camera-relative movement:

```js
const fwd = new THREE.Vector3(-Math.sin(camYaw), 0, -Math.cos(camYaw)), right = new THREE.Vector3(-fwd.z, 0, fwd.x);
const dir = fwd.multiplyScalar(m.y).addScaledVector(right, m.x);
```

## API

| Member | What |
|---|---|
| `clipNames` | all clip names (plus `Idle(pose)` if synthesized) |
| `play(name, {fade, loop, timeScale, restart})` | crossfade to a clip; returns the AnimationAction or `null` + one console warning listing the real names |
| `action(name, {fade, timeScale})` | one-shot; `state = 'action'` until it ends; returns a Promise; locomote() returns zero meanwhile |
| `cancelAction()` | back to locomotion now |
| `locomote(dt, dir, run)` | the state machine below |
| `update(dt)` | advance the mixer |
| `clipSpeed(name)` | ground m/s at timeScale 1 (clips.json `speed_mps`, else measured) |
| `speeds` | measured/declared speed per locomotion clip (scaled with `height`) |
| `setProp(name|null)` | show one `Prop_<name>` child (voxel weapons); clips.json `prop` is applied automatically per clip |
| `snapshot()` | `{pos, yaw, state, clip, speed, timeScale}` for `__game.state()` |
| `root`, `model`, `mixer`, `actions`, `clips`, `bones` (`hips`, `footL`, `footR`), `height`, `meta` | handles |
| `dispose()` | stop actions, uncache, remove |

## State machine

```
            stick > 0.1                 run held
  idle  ------------------>  walk  ------------------>  run
   ^  <------------------    |  ^  <------------------   |
   |      stick < 0.1        |  |      run released      |
   |                         v  |                        v
   +-------- clip ends ----- action (any one-shot via ch.action(name)) <- from any state
```

- idle plays `Idle` (or `Idle(pose)`), walk plays `Walk`, run plays `Run` (or Walk faster if there is no Run).
- Every change is a crossfade (`fade`, default 0.25 s); re-entering the same state does not restart the clip.

## Foot lock (why feet do not skate)

A walk cycle covers a fixed ground distance per second at timeScale 1 (`speed_mps`). If the game moves the body
at `want` m/s, the cycle plays at `tempo = clamp(want / speed_mps, minTempo, maxTempo)` and the body moves at
`speed_mps * tempo` - exactly what the planted foot covers. Consequences:

- Short-legged characters move slower than `walkSpeed` when `maxTempo` caps them (voxel Orc: Walk 0.185 m/s ->
  0.46 m/s at 2.5x). Raise `maxTempo` or accept it; never move faster than the feet unless you like skating.
- Without clips.json the speed is measured: the clip is sampled 48 times, and the median horizontal speed of the
  lower (planted) foot relative to the hips is taken. Checked: Orc measured 0.21 vs 0.185 declared; FoxRanger
  Walk 0.574 m/s. AI-generated cycles with uneven stance speed still slide a little (FoxRanger: planted foot
  median 0.56 m/s, mean drift 0.18 m/s at 1.3 m/s body speed) - that is the clip, not the formula.
- Measure it yourself: `tdbg eval <game> "__game.player.speeds"`.

## Root motion and "the character jumps when switching idle/walk"

Cause: a clip whose hips (root) track sits away from the rest pose or travels forward (root motion). When the
mixer crossfades from a clip centred on the rest pose to it, the whole body teleports.

1. Diagnose: `node tjs.mjs inspect char.glb` prints, per clip, `root "Hips" in "Walk": mean offset from rest
   X, start->end travel Y` and a WARNING when the offset is > 0.15. Example (raw UniMate export):
   `mean offset from rest 2.410, start->end travel 5.029 <- WARNING`. A clean file shows ~0.01-0.06.
2. Runtime fix (default `inPlace: true`): for the hips position track, keep the vertical component (bob), remove
   the clip's mean horizontal offset and its linear drift, and put it back on the rest position. Verified on that
   raw clip: hips travelled 4.4 m across the clip before, stayed within +-0.23 m (natural sway) after; measured
   walk speed unchanged (it is relative to the hips). "Up" is computed in the hips' parent space, so Z-up
   Blender armatures work.
3. Better fix: re-export the clips centred on the rest pose (in-place loop), as full-character / unimate now do.

## Missing clips

- No `Idle`: `Idle(pose)` = Walk frozen at the frame where the feet are closest (looks like standing).
- No `Run`: run = Walk at higher tempo (`run` state still reported).
- Wrong name: `play()` returns null and warns once: `[character] no clip "walk". Available: Walk, Wave, Idle(pose)`.

## Voxel characters (rpg-character / animated-asset)

`assets/<Name>/<Name>_animated.glb` + `clips.json` (`speed_mps`, `prop`, `hit_frame`, `loop`). `tjs new ...
--model .../Orc_animated.glb` and `tjs add asset` copy the sibling clips.json automatically. `Prop_*` children
(sword, axe, staff...) start hidden. `hit_frame / fps` = the moment an attack should deal damage:
`const t = meta.Slash.hit_frame / meta.Slash.fps; if (ch.currentName === 'Slash' && ch.current.time >= t) ...`.
