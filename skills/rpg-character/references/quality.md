# Animation quality: what was wrong, what fixed it, how it is measured (2026-10-21)

The retarget guards (`dir 0.000 deg`) prove the maths copied the source. They cannot see an arm inside the chest,
a boot standing on its edge or a foot skating. `tools/biped/anim_qa.py` measures those on the baked rig, and
`run_character.py` runs it after every build (`qa.json`, the `qa` stage in `report.json`, one line in the output).

Test set: the Orc (stocky, long arms), a Dwarf (chibi: thick arms fused to the body, hands at thigh height, a beard
as wide as the torso) and an Elf (lanky: 1-2 voxel arms fused to the tunic, boots touching at the bottom).
Before: the Dwarf and the Elf could not be rigged at all, and the Orc scored the "before" column.

| metric (worst clip, Orc) | before | after |
|---|---|---|
| arm voxels inside the torso, Idle / Walk | 8.5 % / 9.1 % | 0.2 % / 0.2 % |
| mesh edge stretch (ribbons at joints) | 6-9x every clip | 3-5x, 5.7x worst |
| feet below the floor | 4-17 cm every clip | 0 (2 cm swing-toe allowance) |
| feet above the floor (grounded clips) | 3-11 cm after the first floor fix | 0 |
| boot tilt standing in Idle | 17 deg | 0-2 deg |
| clips | 33 | 53, with ground speed per locomotion clip |

## The fixes, one line each, with the reason

Body plan (`bipedrig.py`):
- **Shoulder pivot** half the arm's width below its top, a quarter of the width in from its inner edge (a blocky
  rig's shoulder). It was 0.3 x arm length down: the 5-6 voxel shoulder cap above it rolled into the chest on every
  swing. The whole arm chain shares that x so the bones stay parallel to the voxel column.
- **Hip pivot at the crotch** (top of the leg columns), pelvis block on the hips. Upstream gave a 35 % pelvis block
  to the legs, split at the midline (to match tiny-voxel's hand-made rules): the two welded halves tore into an
  8x ribbon whenever the legs moved apart. Do not restore it.
- **Touching feet / boots** (`split_feet`, `carve_feet_gap`): legs are found from the lowest two-blob layer within
  the bottom 30 %, merged layers below are split at the gap and a 1-voxel gap is carved so the feet do not tear.
  The yaw sweep (`facing_report`) uses the same rule.
- **Hands on the legs**: a leg's cross-section is about constant, so a "leg" blob widening by > 2 voxels means the
  hands have merged into it; the legs stop there.
- **Fused arms** (`analyze_robust` retry, `trunk_from_legs`): the trunk is the legs' outer span, refined to the seam
  where a column's front/back edge jumps by >= 2 voxels (an arm is its own cylinder). Arm columns stop where their
  cross-section collapses to a sliver (the side of a wide head), and a neck is only searched for within 8 % of the
  height above the shoulders (a beard as wide as the torso pushed it to the top of the head).
- **Thin arms**: the arm gap is carved out of the trunk, not the arm (carving a 2-voxel arm deleted it).
- **Leg mode**: crotch-to-ankle under 6 voxels (or 15 % of the height) -> `stiff`, else `bend`.

Skinning (`biped_build.py`, `--joints blend|rigid`): welded joints (hip, knee, ankle, spine, neck, elbow, wrist)
blend parent -> child with a smoothstep over +-1 voxel inside the child's footprint. Rigid weights put a whole bend
on one row of faces. Shoulders stay unwelded (the arm gap). Close-up renders show blended elbows read as smooth
bends; joint caps (rigid segments) were not needed.

Retarget (`retarget_lib.py`):
- **Virtual feet**: a voxel boot is foot + toes in one block, so it follows the source's ankle -> toe-tip vector
  (roll from the foot bone). Copying KayKit's foot bone tilted every boot 17 deg in Idle and flipped it 80-130 deg
  at toe-off (the source's toes stay flat while its foot bone pitches).
- **Stiff legs** (short legs): a 2-voxel shin cannot carry a knee -- the source's 45 deg idle bend swung its corners
  through the boot to the floor. The upper leg follows the source's horizontal ankle offset (scaled to the leg
  length; the rigid length sets the height), the shin is unmapped, the hip joints are levelled (no pelvis roll),
  and the boot lies flat while the source foot is planted (its ankle within 5 cm of rest height), following the leg
  as it lifts.
- **Floor**: per frame, with real linear-blend skinning of the mesh (not bone tips, not dominant-bone vertices --
  blended shins put the lowest point elsewhere). `feet` mode locks the STANCE foot (the source's lower ankle) to the
  floor and lets the swing foot clip by at most 2 cm; `body` locks the lowest vertex of the whole mesh (death, sit);
  `clamp` only lifts (jumps, runs, dodges). Preset key `ground` overrides.
- **Arm clearance** (`--arm-clearance 1`): the smallest rotation of the upper arm about the shoulder -- out (abduct,
  0-45 deg) and/or forward (flex, 0-30 deg), cheapest first -- at which no arm / forearm / hand voxel lies inside a
  torso or head voxel (exact voxel occupancy). Forearm and hand keep their copied world rotations and move with the
  elbow. Known limit: two-handed swings whose forearm crosses a very wide chest (Slice2H) still show ~5 % at the peak.
- **Ground speed**: for `locomotion` clips the planted foot's backward speed (median over same-stance frames) is
  written to `clips.json` as `speed_mps` + `travel` (unit xy). Measured walks: Dwarf 0.15, Orc 0.30, Elf 0.74 m/s.

## Using speed_mps in a game

KayKit locomotion is in place. Moving the character at any other speed than `speed_mps` skates the feet. Either move
at `speed_mps`, or scale playback: `tempo = clamp(want / speed_mps, 1, 2.5)`, play the clip at `tempo` and move at
`speed_mps * tempo` (what `~/personal/voxel-arena/game.js` does; `?skate=1` there restores fixed speeds).

## QA metrics (`anim_qa.py`)

| field | meaning | flag above |
|---|---|---|
| `pen_arm` | % of arm voxels (minus the shoulder cap) whose centre is inside a trunk / head voxel | 6 |
| `pen_hand_leg`, `pen_legs` | hands / forearms inside legs; one leg inside the other | -, 5 |
| `stretch` | max deformed / rest edge length of the welded mesh | 6 |
| `sink_cm`, `float_cm` | lowest vertex below the floor; grounded clips: lower foot above it | 2.5, 1.5 |
| `slide_cms` | p90 planted-sole speed in non-locomotion grounded clips (attacks step and pivot: Spin is legitimately high) | - |
| `speed_mps`, `travel_dir` | locomotion ground speed, from the mesh (cross-checks `clips.json`) | - |

Debug: `RT_VERIFY=1` makes the bake check its analytic pose against Blender's evaluated pose every frame.
Read `previews/<Name>_bones.png` (voxel -> bone map, front + side, pivots circled) for any body-plan doubt, and the
`clip_sheet_*.png` close-ups (`render_clips.py`) for the look.

## Not changed / limits

- KayKit's `Idle` holds the arms wide (built for big-shouldered characters); `IdleRelaxed` (`Unarmed_Idle`) is calmer.
  `--relax-arms` still exists; with clearance on it barely changes chunky characters (the torso stops the pull).
- Staves follow the melee slot convention (+y), faithful to KayKit, so the spellcast wind-up holds the staff
  sideways. Crossbows use the ranged slot frame (+x forward), measured; see `tools/biped/props/README.md`.
- `Lie_*` clips are out of the default preset: stiff chibi legs fold into a pile lying down.

## Follow-up (2026-10-21, from play-testing)

- **Arms down while moving**: preset key `arms_down` (0..1; Walk / Run / WalkBack / Strafe use 0.6) pulls a hanging
  arm's sideways spread toward the body on upper arm, forearm and hand, keeping the forward/back swing. Clearance
  still stops it at the torso.
- **Stride gain** (`--stride auto|x`; auto = 1.6 for stiff legs, 1.0 otherwise): short chibi legs covered a
  proportionally tiny stride (Orc run 0.49 m/s). Sweep on the Orc: 1.3 -> run 0.63, 1.5 -> 0.73, 1.6 -> 0.78,
  1.8 -> 0.56 (the swing hits the leg-length clamp). voxel-arena also lets a run outpace its feet by 25 %
  (`RUN_SKATE`): Orc walk 1.2 m/s, run 2.4 m/s in game.
- **Chibi heads** (Goblin, 2026-10-21): a head wider than the shoulders overhangs the arm tops, so every swing tucks
  the shoulder under it. Invisible from a game camera, but counting the head made clearance splay the arms in 97 %
  of frames. Arm clearance and `pen_arm` now use hips / spine / chest only; `pen_arm_head` reports the head apart.
- `arms_down` acts on the upper arm only (pulling the forearm too put a thin goblin's hands through its chest).
- "no feet found" is not an error for `stiff` legs (the boot is part of the rigid leg).
