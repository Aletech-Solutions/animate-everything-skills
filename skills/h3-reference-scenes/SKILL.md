---
name: h3-reference-scenes
description: >-
  Build reference scenes in headless Blender for MiniMax H3 (Ref2VA) - block out a set from primitives or import a
  scenario-kit / full-character GLB, place characters (mannequin stand-ins or rigged GLBs), frame named stills
  (wide, blocking, over-the-shoulder via a behind-character helper) at the exact H3 canvas size, render a 24 fps
  camera-move video already snapped to the H3 17k+5 frame grid, a top-down blocking plan, optionally repaint plates
  into finished anime backgrounds with Qwen-Image 2.1 edit, then write an H3 ref2va graph with every image and the
  camera-move video wired in plus the REFERENCES block. Use when the user wants a reference scene, environment plate,
  layout, blocking, camera move or camera path for H3, "make the set in Blender", "control the camera in H3",
  storyboard or previs for an H3 shot, consistent locations across H3 shots, or Blender refs for Soul Cleaners.
---

# H3 reference scenes (Blender -> MiniMax H3)

H3 Ref2VA keeps what it is shown. A Blender scene gives it three things that prompts alone can't:
**the same location in every shot** (environment plates), **composition** (where people stand), and
**the camera path** (a camera-move video passed as `<Video 1>`). Clay renders take seconds; a Qwen-Image
edit turns a plate into a finished background in about 80 s.

Tool: `S=~/.agents/skills/h3-reference-scenes/scripts; python3 $S/h3scene.py <cmd> shot.json`.
Blender 5.2 (`blender` on PATH, runs on this laptop), ffmpeg, ComfyUI at 192.168.0.15:8188 (stylize + H3 only).
Put each scene in `~/personal/h3-scenes/<Name>/shot.json` (Soul Cleaners: keep them with the episode's assets).
Outputs go to `<dir>/out/`. Worked example: `~/.agents/skills/h3-reference-scenes/examples/rooftop/` (shot.json + prompt.txt).

## Workflow

```bash
python3 $S/h3scene.py build   shot.json --draft     # ~4 s: half-size plates, move, plan. Iterate here
python3 $S/h3scene.py sheet   shot.json             # out/sheet.png: plates (+styled), 3 move frames, plan. LOOK AT IT
python3 $S/h3scene.py build   shot.json             # full H3 size (0.4 MP: 832x480 for 16:9)
python3 $S/h3scene.py stylize shot.json --plates env_wide [--style-ref frame.png]   # ~80 s per plate, out/styled/
python3 $S/h3scene.py h3      shot.json [--prompt prompt.txt] [--run]               # out/h3_run.api.json + h3_run.sh
```

`h3` prints the REFERENCES lines (also `out/h3_references.txt`): write the prompt with the h3-prompt-writing
skill, starting from those lines, save it as `prompt.txt`, then `--run` (or `out/h3_run.sh`). A 5 s render with
2 images + a 5 s camera video takes ~12 min. Run it in the background and check the MP4.

## shot.json

```json
{
  "aspect": "16:9", "megapixels": 0.4,
  "look": "clay",                      // clay | toon | textured | render (EEVEE, keeps GLB materials)
  "time": "golden",                    // dawn morning noon afternoon golden dusk night overcast interior
  "set_desc": "the rooftop of an old Tokyo apartment building at golden hour",
  "set": {
    "ground": {"size": [14, 10], "color": "#9c968a"},
    "import": [{"path": "~/personal/scenarios/Pub/Pub.glb", "scale": 1, "offset": [0,0,0], "rot": 0}],
    "objects": [
      {"name": "water_tank", "kind": "cylinder", "size": [1.8,1.8,2.2], "at": [4.8,3.2], "z": 0.9,
       "color": "#8b7f70", "desc": "a weathered rooftop water tank on a steel frame"},
      {"name": "ac_unit", "kind": "box", "size": [1,0.7,0.8], "at": [2.2,4.2], "repeat": 2, "step": [1.3,0], "desc": "air-conditioner units"}
    ]
  },
  "characters": [
    {"name": "A", "height": 1.62, "at": [0.2,4.1], "face": "B", "color": "#d9573b"},
    {"name": "B", "height": 1.78, "at": [1.6,2.9], "face": "A", "pose": "sit",
     "glb": "~/personal/chars/kanro/kanro.glb", "action": "idle",
     "keys": [{"t": 0, "at": [1.6,2.9]}, {"t": 1, "at": [0.9,3.3], "face": "A"}]}
  ],
  "stills": [
    {"name": "env_wide", "pos": [-2.5,-4.2,1.6], "look": [1.5,4.5,1.6], "lens": 24, "empty": true},
    {"name": "blocking", "pos": [-1.6,-1.4,1.5], "look": [0.9,3.5,1.3], "lens": 32},
    {"name": "ots_B", "pos": {"behind": "B", "toward": "A", "dist": 1.3, "side": 0.35}, "look": {"char": "A", "z": 1.45}, "lens": 40}
  ],
  "move": {"seconds": 5, "ease": "smooth", "hide": ["B"], "keys": [
    {"t": 0, "pos": [-3,-3.5,1.6], "look": [0.9,3.5,1.3], "lens": 28},
    {"t": 1, "pos": [-0.6,0.6,1.45], "look": [0.9,3.5,1.35], "lens": 35}]},
  "h3": {"seconds": 5, "prompt_file": "prompt.txt",
         "character_refs": [{"image": "sheets/hero.png", "who": "the young woman in the long red coat"}],
         "plates": [{"name": "env_wide", "role": "environment"}], "use_move": true},
  "style_ref": "frames/ep2_bg.png"
}
```

- Units are metres. x east, y north, z up. Objects sit on the ground (`z` lifts them). `rot` is in degrees.
  `kind` can be `box`, `cylinder`, `sphere`, `cone` or `plane`. Write a `desc` for every object: stylize uses it to turn
  each shape into the real thing. Without it, Qwen keeps grey boxes as boxes. This was tested; the stylized plate
  then had a real water tank, AC units, bench and towers, all where the blocks were.
- Characters without `glb` are mannequins. The black visor marks their front. `face` takes a character name, `[x,y]`
  or degrees. `glb` imports any rigged GLB (full-character, rpg-character, UniMate output), scales it to `height`,
  and loops the NLA clip whose name contains `action`.
- Camera points (`pos`, `look`) take `[x,y,z]`, a character name (chest height), `{"char": n, "z": h}`, or
  `{"behind": n, "toward": m, "dist", "side", "z"}` for over-the-shoulder and reverse shots (side > 0 = right shoulder).
- `empty: true` (or `hide: ["A"]`) renders a still without the mannequins. Use that for **environment plates**:
  mannequins in an environment ref get copied into the video.
- **Every mannequin in `move.mp4` becomes a person in the H3 video.** The video's blocking beats the prompt's "only one
  person": tested 2026-10-22, and two mannequins gave two women although the prompt said one. Use `"move": {"hide": ["B"]}` or
  `"empty": true` for anyone not in the shot. `h3` prints how many mannequins the move shows.
- **Depth video for ControlNet:** `h3scene.py build shot.json --depth` (or `"move": {"depth": true}`) also renders
  the camera move as an inverse-depth pass (near = white) to `out/move_depth.mp4`, normalised per clip with
  temporal smoothing. Optional `move.depth_near` / `move.depth_far` (metres) fix the range. Feed it to
  minimax-h3-video's `r2v_gguf_turbo_control_raw` as `Control Video`: H3 then follows the set's geometry and the
  camera path exactly, while the prompt and refs set the look. Mannequins show up in the depth too.
- `move.keys[].t` is 0..1 across the clip, or seconds when > 1. Frames are snapped to 17k+5
  (5 s -> 124 frames = 5.17 s), so H3's prep node never trims the move. Characters can have `keys` too (walk-ons).

## Which references to give H3 (verified roles)

| ref | from | prompt role |
|---|---|---|
| character sheet(s) | the user's art / full-character render | `<Subject N> ... from <Picture N> - fully_preserved` |
| environment plate (styled, no people) | `stylize` of an `empty` still | `<Subject N> is the environment from <Picture N> - fully_preserved` |
| blocking still (optional) | still with mannequins | `<Picture N> is a composition reference for the opening of [Shot 1] ... mannequins are placeholders` |
| camera move | `out/move.mp4` | `<Video 1> (camera movement): partially_preserved - follow its camera path and speed; take nothing of its look` |

- Image order in the generated graph: character refs first, then plates. `<Picture N>` follows that order (max 9).
- Don't send the clay plate itself as an environment ref. H3 would render grey blocks. Stylize it first, or use
  `look: render` with a textured scenario-kit set.
- One location in several shots: build once, add stills or moves per shot, and reuse the same styled env plate in
  every shot. That's what keeps it consistent.
- `stylize --style-ref` takes a frame of the show as Image 2 (style only) so the plate matches the series.
- `look: toon` (flat shading + outlines) reads closer to anime than clay if a plate goes in unstyled as a composition ref.

## Verified end to end (2026-10-22)

`examples/rooftop`: clay build (4 s) -> stylize `env_wide` (80 s) -> `h3` with a character frame + styled plate +
`move.mp4` -> 864x480, 124 frames, audio, 12.4 min. The rooftop (tank, AC units, bench, towers) matched the plate
exactly, and the camera did the Blender push-in. `~/personal/h3-scenes/PubTest` covers importing a scenario-kit GLB set,
a rigged full-character GLB walking on keys, and the `toon` and `render` looks.

## Gotchas

- The ComfyUI box runs `python main.py --listen --enable-manager` only. Don't add flags or restart it without asking the
  user. If a ref-video job OOMs, shorten the ref clip or lower the resolution (see minimax-h3-video, Gotchas).
- `look: toon` and `textured` show image textures and material colours. Vertex-coloured props (older voxel scenario-kit
  sets) come out white in them, so use `look: render` (EEVEE) for those sets.
- Rigged GLBs: meshes that aren't skinned or parented to the armature (stray helper spheres) are dropped with a note.
- `--only stills|move|plan` re-renders one stage and keeps the others in `render_info.json`.

- `build` uses Workbench for clay, toon and textured (seconds). `render` uses EEVEE (~1-2 s/frame, so 124 frames ≈ 3 min).
- The camera move is a layout render. Always tell H3 to take only the motion from it, or grey shapes leak into the video.
- The plan (`out/plan.png`) has labels and markers (cameras = black cones, move keys = red dots). It is for you and the
  user. Never pass it to H3.
- Stylize at `Prompt.resolution=1024` gives 1344x768 for 16:9. The H3 node scales refs down to the generation size.
- Low RAM laptop: one Blender at a time. ComfyUI runs one job at a time: Qwen-Image and H3 swap models (expect the
  first H3 job after a stylize to reload, ~1 min).
- The H3 side (video prep node, workflows) is documented in the minimax-h3-video skill.
