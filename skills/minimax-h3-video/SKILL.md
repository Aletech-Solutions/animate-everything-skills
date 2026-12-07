---
name: minimax-h3-video
description: Local MiniMax H3 (Hailuo 3 open weights) video WITH native audio on the user's ComfyUI GPU box (192.168.0.15:8188, 16 GB) - reference-to-video (r2v / Ref2VA, up to 9 reference images, GGUF Q4_K + 4-step turbo LoRA by default), image-to-video (fl2va int8), and FastH3 (FastVideo 8-step distilled) text-to-video / image-to-video. Use whenever the user says MiniMax H3, Hailuo, H3, ref2va, r2v, "reference to video", fl2va, FastH3, fasth3, "minimax video", Soul Cleaners shots, or asks to "animate these characters", "make a video with sound from my reference images", "turn this image into a video with audio" on their own machine. Also fight and action scenes with the installed combat LoRAs (fight scene, brawl, sword fight, gunfight, kung fu, combat LoRA). Default 0.9 MP (1280x720) for every render including drafts (user preference since 2026-10-22); no paid cloud/API nodes. Also character swap into an existing clip, keyframes, ControlNet (pose/canny/depth), latent upscale, 360 orbit, camera-motion LoRA and long multi-segment videos. For a 1080p upscale of the result use the seedvr2-upscale skill.
---

# MiniMax H3 video + audio (local, 16 GB)

All workflows: `~/.agents/skills/minimax-h3-video/workflows/*.api.json`, run with
`python3 ~/.agents/bin/comfy.py run <file> --set ...`.
Output is one MP4 (H.264 + AAC audio, 24 fps) saved as `video/MiniMax_H3_*.mp4`.

## 1. Which workflow

| workflow | mode | model | steps | pick when |
|---|---|---|---|---|
| `r2v_gguf_turbo` | reference(s) -> video+audio | **ref2va GGUF Q4_K** (`minimax_h3_ref2va_pruned-Q4_K.gguf`) + turbo LoRA | 8 | **DEFAULT** for character/scene shots from reference images (user's main H3 use, all 2026-10-09 renders) |
| `r2v_gguf_turbo_2ref` | 2 references -> video+audio | same Q4_K + turbo LoRA | 8 | character + environment (or two characters); titles `Ref Image 1` / `Ref Image 2` |
| `r2v_gguf_turbo_video` | 1 image + 1 video -> video+audio | same Q4_K + turbo LoRA | 8 | character + a motion/camera reference clip (`Ref Image 1`, `Ref Video 1`) |
| `r2v_gguf_turbo_2ref_video` | 2 images + 1 video | same | 8 | character + environment plate + camera move (what h3-reference-scenes produces) |
| `r2v_gguf_turbo_video_only` | 1 video -> video+audio | same | 8 | restyle / re-shoot a clip's motion with text only |
| `r2v_gguf_turbo_fight` / `_fight_2ref` | 1-2 refs -> fight scene | same Q4_K + turbo LoRA + 3-slot fight LoRA stack, two-pass | 8+3 | fights, brawls, sword/gun action - see "Fight scenes" |
| `r2v_gguf_turbo_upscale` / `_upscale_2ref` | refs -> video, fast hi-res | Q4_K + turbo; 4 steps at 0.25 MP -> H3 latent upscaler -> 3 steps at 0.9 MP | 4+3 | same shot as `r2v_gguf_turbo` for less time - see "Add-ons" |
| `r2v_gguf_turbo_keyframes1` / `_keyframes2` | refs + pinned stills -> video | Q4_K + turbo + `MiniMaxH3AddGuide` | 8 | soft nudge toward stills at chosen seconds (`Keyframe N`, `Keyframe N Time`); does NOT hit an exact frame (tested), use `i2v_fl2va_int8` for that |
| `r2v_gguf_turbo_swap` | character image + source clip -> same clip, new character | Q4_K + turbo + Character Swap v1.5 LoRA | 8 | put a character into an existing performance (`Ref Image 1`, `Ref Video 1`) |
| `r2v_gguf_turbo_control_pose` / `_canny` / `_raw` | refs + control video -> video | **ref2va int8** (despite the name) + turbo + Fun ControlNet Union 2.0 (int8) on a 0.4 MP draft -> latent upscaler -> 0.9 MP | 4+3 | copy a clip's poses / edges, or follow a Blender depth video (`_raw`) |
| `r2v_long_segments` | 2 refs + `---` separated prompt -> 10-30 s | Q4_K + turbo via MiniMaxH3-Easy Context Segments | 8 per segment | long videos with motion continuity between segments |
| `fl2v_orbit360` | one image -> frozen-time 360 orbit | fl2va int8 + 360 Orbit LoRA, first = last frame | 28 | bullet-time orbit around a still; loops seamlessly |
| `r2v_int8_turbo` / `r2v_int8_turbo_2ref` | same | ref2va int8 + turbo LoRA | 8 | only if the user asks for int8 |
| `i2v_fl2va_int8` | first frame -> video+audio | fl2va int8, no LoRA | 20 | animate one still exactly from its first frame |
| `fasth3_t2v` | text -> video+audio | FastH3 8-step int8 + VSA sparse attn | 8 | fastest; no references needed |
| `fasth3_i2v` | first frame -> video+audio | FastH3 8-step int8 + VSA | 8 | fast image animation; `Size.megapixels` scales the input frame |

## 2. Known-good state (verified 2026-10-12)

Shared files: text encoder `text_encoders/qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors` (CLIPLoader type `minimax`),
`vae/minimax_h3_video_vae_fp16.safetensors`, `vae/minimax_h3_audio_vae_fp32.safetensors`.
Core nodes: `MiniMaxH3ReferenceToVideo`, `MiniMaxH3ImageToVideo` (also used for t2v with no frames),
`SamplerCustomAdvanced` + `BasicGuider` (cfg 1) + `KSamplerSelect res_multistep` + `BasicScheduler simple`,
`VAEDecode` + `VAEDecodeAudio` -> `CreateVideo` -> `SaveVideo`. FastH3 adds `MiniMaxH3SigmaShift` (video 10 / audio 3),
`ModelAttentionBackend` (comfy kitchen attention) and `BlockSparseAttention` (method `vsa`, keep 10%).

Verified run 2026-10-12 (int8 variant; Q4_K is what the user ran on 2026-10-09): `r2v_int8_turbo_2ref`, 2 refs (character + environment), 5 s, 0.4 MP 16:9, 8 steps
-> **7 min** (421 s incl. model load), 864x480, 124 frames, H.264 + AAC with audible ambience (mean -33 dB).
Identity of Image 1 and the Image 2 environment both held; camera push-in followed the prompt.

Historical truth (user's /history, 2026-10-09, r2v GGUF Q4_K + turbo LoRA, 8 steps, **0.9 MP** 1280x720, 5-10 refs):
5 s = 17 min, 7 s = 26 min, 9 s = 31-36 min, 10 s = 34 min. That is why the user's workflow titles shout
"always 480p" / "keep 0.4 MP at 480p": at 0.4 MP (832x480 for 16:9) a clip costs roughly half or less, and the
33B model leaves no headroom on 16 GB (it offloads to system RAM; VRAM tracks the model, resolution buys speed).
**Since 2026-10-22 the user wants 0.9 MP for everything, drafts included** ("the results are better"). All
workflows here default to 0.9 MP; budget ~15-40 min per clip. Only drop to 0.4 MP when the user asks for speed.

## 3. How to run

```bash
C=~/.agents/bin/comfy.py; W=~/.agents/skills/minimax-h3-video/workflows

# Reference to video (GGUF Q4_K + turbo LoRA), 5 s, 480p 16:9 -- the default
python3 $C run $W/r2v_gguf_turbo.api.json --set "Ref Image 1.image=@./hero.png" \
  --set Prompt.value="$(cat prompt.txt)" --set Duration.value=5 --random-seed --out ./h3 --timeout 3600

# Image to video (first frame)
python3 $C run $W/i2v_fl2va_int8.api.json --set "First Frame.image=@./start.png" --set Prompt.value="..." --out ./h3

# FastH3 text / image to video
python3 $C run $W/fasth3_t2v.api.json --set Prompt.value="..." --set Size.aspect_ratio="9:16 (Portrait Widescreen)" --random-seed --out ./h3
python3 $C run $W/fasth3_i2v.api.json --set "First Frame.image=@./start.png" --set Prompt.value="..." --random-seed --out ./h3
```

Two references (character + scene) — ready-made workflow:

```bash
python3 $C run $W/r2v_gguf_turbo_2ref.api.json --set "Ref Image 1.image=@./cat.png" --set "Ref Image 2.image=@./scene.png" \
  --set Prompt.value="$(cat prompt.txt)" --set Duration.value=5 --random-seed --out ./h3 --timeout 3600
```

More reference images (r2v): the node takes autogrow inputs `ref_images.ref_image_0..8` (max 9 images; also
`ref_videos.ref_video_N`, `ref_video_audios.*`, `ref_audios.*`). `--set` cannot add nodes, so copy the JSON and add e.g.
`"41": {"class_type":"LoadImage","inputs":{"image":"b.png"},"_meta":{"title":"Ref Image 2"}}` plus
`"ref_images.ref_image_1": ["41", 0]` in node 12's inputs; then `--set "Ref Image 2.image=@./b.png"`.
Image N in the prompt = `ref_image_{N-1}`.

### Reference videos (`ref_videos.ref_video_0..2`)

Never wire `LoadVideo -> GetVideoComponents` straight into the H3 node. Its frames are taken as 24 fps whatever the
source is, so 10/12/30/60 fps and VFR screen recordings play at the wrong speed. Phone-size frames also become a
768-short-edge canvas, and empty or too-short windows fail. Always go through the custom node
**`H3PrepareRefVideo`** ("MiniMax H3 Prepare Reference Video", pack `custom_nodes/ComfyUI-H3-RefVideo` on the GPU
box; source of truth `~/.agents/skills/minimax-h3-video/custom_node/ComfyUI-H3-RefVideo/__init__.py`, scp it over
and reboot ComfyUI after edits):

- It decodes with PyAV and resamples to 24 fps **by timestamp** (up or down, VFR safe). It handles rotation and drops alpha.
- Length is 2-15 s, snapped to the 17k+5 grid (5 s -> 124 frames when the clip has them), capped by `max_frames`
  (wire it to `Frames (17k+5 @24fps)` output 1 so the reference never exceeds the generation).
- It scales down to `megapixels` in multiples of 32. Keep reference clips at 0.4 even when the output is 0.9: a reference only guides, and its tokens ride through every step. A start past the end falls back to the last window instead of failing.
- `include_audio` is **off** by default. When it's on, the clip's soundtrack goes to `ref_video_audios.ref_video_audio_N` and
  the prompt gets an extra `<Audio N>`. A file without audio returns None, which the H3 node accepts.
- The `info` output and the server log line `[H3PrepareRefVideo] ...` show source fps, window and frames used.
- Tested on: 12 fps 320², 10 fps 30 s WhatsApp clip, 25 fps GIF export, VFR 60 fps screen recording (really 30),
  24 fps H3 output with audio.

```bash
python3 $C run $W/r2v_gguf_turbo_video.api.json --set "Ref Image 1.image=@./hero.png" \
  --set "Ref Video 1.file=@./camera_move.mp4" --set "Ref Video 1 Prep.start_seconds=0" \
  --set "Ref Video 1 Prep.max_seconds=5" --set Prompt.value="$(cat prompt.txt)" --set Duration.value=5 \
  --random-seed --out ./h3 --timeout 3600
```

Prompt the video with its own tag and role (`<Picture N>` / `<Video N>` / `<Audio N>` are the node's labels):
`<Video 1> (camera movement): partially_preserved - follow its camera path and speed; take nothing of its look.`
For a character's motion: `<Subject 1> ... appearance from <Picture 1> and walking motion from <Video 1>`.
Every reference frame rides through every sampling step: a 5 s ref video costs about as much as the output itself.

In the ComfyUI UI: workflow **"MiniMax H3 - Ref2V + Video (Q4_K turbo)"**. This is the user's Ref2V (Q4_K turbo) graph plus a
green `Ref Video 1` -> `Ref Video 1 Prep` pair wired into the subgraph's `ref_video_0` and new `ref_video_audio_0`
inputs, with a note. Bypass the two green nodes when not using a video. The original workflow is untouched.

### Fight scenes (combat LoRAs, installed 2026-10-22)

**Read `references/fight-loras.md`** before writing a fight. It has what each LoRA does, the triggers, the
authors' weights and a full example prompt + command per preset.

8 community LoRAs live in `models/loras/H3/` on the box: `H3_Combat_V2`, `H3_Fight_Flow_V1`,
`H3_Motion_Repair_V2`, `H3_Weapon_Combat_V1`, `H3_GunFu`, `H3_Superhuman_Combat`, `H3_Wushu_Action_v5` and
`H3_KungFu_4500`. The fight workflows `r2v_gguf_turbo_fight` / `_fight_2ref` add three LoRA slots after the
turbo LoRA (`Fight LoRA 1..3`, plus `Fight LoRA N (pass 2)`; weight 0 = off). They also add JOKER141's
two-pass sampling: `Extend Sigmas` (+3 steps, sigma 0.65 to 0.28) -> `Pass Split` (0.25) -> pass 1 on the
high sigmas, then `Sample (pass 2)` finishes the last 25% with no new noise and lower LoRA weights.

Pick a preset with `scripts/fight_preset.py`, a wrapper around `comfy.py run` (`--list` shows them all):

| preset | for | first line of the prompt | LoRAs (pass 1 / pass 2) |
|---|---|---|---|
| `brawl` (default) | street fight, MMA, boxing | `prfight2, Unarmed combat interaction.` | Combat V2 .65/.4 + Fight Flow .65/.25 + Repair .5/.25 |
| `finisher` | brawl with knockouts and stunt hits | `prfight2, prfin1, Unarmed combat interaction.` | same as brawl |
| `melee` | blades/staffs with grappling, 2+ fighters | `prfight2, Melee weapon interaction.` | same as brawl |
| `swords` | clean sword/spear/axe/shield duels | `BUNNY,` | Weapon Combat .9/.65 alone |
| `gunfight` | ranged firefight | `BUNNY,` | GunFu .9/.65 + Repair .5/.25 |
| `gunfu` | John Wick close-quarters | `BUNNY, Gun-fu interaction.` | GunFu .9/.65 + Combat V2 .5/0 + Repair .3/.25 |
| `superhuman` | anime/superhero, shockwaves, destruction | `prfight2,` | Combat V2 .65/.4 + Superhuman .65/.3 + Repair .35/.25 |
| `wushu` | kung fu forms and sparring | `wushu_action, ...` (very first word) | Wushu v5 .5/.25 |
| `kungfu` | wuxia duels (weights untested) | `kungfu combat, ...` | KungFu 4500 .8/.3 |

```bash
P=~/.agents/skills/minimax-h3-video/scripts/fight_preset.py
python3 $P brawl $W/r2v_gguf_turbo_fight.api.json --set "Ref Image 1.image=@./fighter.png" \
  --set Prompt.value="$(cat fight.txt)" --set Duration.value=5 --random-seed --out ./h3 --timeout 3600
python3 $P swords $W/r2v_gguf_turbo_fight_2ref.api.json --set "Ref Image 1.image=@./knight.png" \
  --set "Ref Image 2.image=@./ronin.png" --set Prompt.value="$(cat fight.txt)" --random-seed --out ./h3 --timeout 3600
```

Verified: `brawl`, 1 ref, 5 s, 0.4 MP -> 371 s, 864x480 with audio. The hook, slip, caught kick and takedown
played in order and the reference's identity held (`~/personal/h3-tests/fight/out/MiniMax_H3_00334_.mp4`).
The other presets haven't been rendered yet.
Prompting: triggers first, then write the chain of force (attack -> block/miss -> impact -> reaction -> next
move from the new position), say who hits whom, keep 3-5 beats per 5 s, and give the fight its sounds.
Weapon Combat must be used alone (its author found it conflicts with Combat and Repair). It was also trained
on executions and dismemberment, so put "no gore" in CONSTRAINTS if you don't want that.
UI: **"MiniMax H3 - Ref2V Fight (Q4_K turbo)"**. The LoRAs are inside the Processing subgraph (red group),
and a note lists the presets. Rebuild the workflows with `scripts/make_fight_workflows.py` and
`scripts/make_fight_ui_workflow.py <ui_src.json> <object_info.json> <out.json>`.

### Add-ons (installed and tested 2026-10-22, all local)

Test renders: `~/personal/h3-tests/addons/tN_*/`. All at 0.9 MP (1280x736), 5 s, 1 ref, seed 11, RTX 5060 Ti 16 GB.

| add-on | time | result |
|---|---|---|
| plain `r2v_gguf_turbo` (baseline) | 12:38 | reference quality |
| **`r2v_gguf_turbo_upscale`** | **6:30** | same shot, same identity and detail as the baseline at half the time. Draft is 4 steps at 0.25 MP, then `MiniMaxH3EasyLatentUpscaler3D` (`latent_upscale_models/minimax_h3_latent_upscaler_3d_conv_v1_fp16`), then 3 steps at 0.9 MP with sigmas `0.9035, 0.6316, 0.3158, 0`. **Use it for drafts** |
| `r2v_gguf_turbo_swap` | 22:37 | anime Aiko swapped into a live-action garage fight: the source motion, camera, other actor and takedown were all kept |
| `r2v_gguf_turbo_keyframes1` | 12:49 / 13:29 | **does not pin the frame.** Asked to end on a kneeling pose, both runs (guide only, then guide + the image as `<Picture 2>`) ended on Aiko standing, about the same distance from the target. `MiniMaxH3AddGuide` is a soft hint on ref2va + turbo: use it to nudge a composition, not to hit an exact frame. **To end exactly on an image use `i2v_fl2va_int8` with a last frame** (as `fl2v_orbit360` does) |
| `fasth3_t2v` + `embedding:minimaxh3_bullet_time` | 10:24 | strong bullet-time glass shatter; embeddings work in any prompt |
| `r2v_gguf_turbo_control_pose` (live-action garage fight -> anime Ren on a neon street) | 14:17 | **works**: the guard, kick and takedown follow the source poses beat for beat while setting, characters and style come from the prompt and ref |
| `r2v_gguf_turbo_control_raw` + Blender depth (`h3-reference-scenes --depth`) | 12:16 | **works**: buildings, water tank, AC units, bench and the camera push-in all land exactly where the depth video puts them, and the character stands where the mannequin stood. Getting there took three fixes: (1) ControlNet at 0.9 MP doesn't fit, so control drives a 0.4 MP draft and the latent upscaler finishes at 0.9; (2) Q4_K (11 GB) loads fully and leaves no room for the 4.3 GB ControlNet, so the control workflows use **ref2va int8** (partially loaded, like the official template); (3) the ControlNet stays in VRAM after the draft, so `Unload Draft Models` (KJ `VRAM_Debug`, unload_all_models) runs before the 0.9 MP pass |
| `fl2v_orbit360` (last frame of the sword fight, square crop) | 24:18 | clean frozen-time 360 orbit around the clash, 800x800, 73 frames; slow because it's 28 full steps without turbo |
| `r2v_long_segments` (Ren vs Vex, 3 x 5 s) | 52:26 | 15 s, 362 frames, audio throughout. No visible pop at the segment joins (the biggest frame jumps were the energy-blast flashes inside segments); identities held across all 3 segments |
| KJ `MiniMaxLowVRAMAttention` (4 head chunks) + `MiniMaxChunkFeedForward` (4) | 12:59 | no gain over the 12:38 baseline (the model is offloaded either way); not used |
| `fasth3_t2v` 10 s, 0.9 MP, 9:16 | OOM | its sparse attention asks for one 3.6 GB block; 5 s works (10:24), so keep FastH3 at <= 7 s at 0.9 MP, or use `r2v_gguf_turbo` / `r2v_long_segments` for longer |
| sage attention | fails | `MiniMaxH3MemoryEfficientSageAttentionPatch` needs SageAttention 2 built for sm_120; the box has 1.0.6. Not used |

Details:
- **Swap:** prompt "Replace only `<who>` in `<Video 1>` with the character in `<Picture 1>` ... follow the
  performance exactly ... preserve camera, background, other people. Keep the original sound from `<Audio 1>`."
  The source clip's audio is passed as `<Audio 1>`. For clips longer than 15 s use the **higgsfield-swapper** skill.
- **Keyframes:** `Keyframe N` (image) + `Keyframe N Time` (seconds). The image is both a timeline guide
  (`MiniMaxH3AddGuide`) and `<Picture N+1>`. It's only a soft hint here (see the table); for an exact start
  and/or end frame use fl2va.
- **ControlNet** (`model_patches/minimax_h3_fun_controlnet_union_2.0_pruned_int8_convrot`): `Control Video` is
  resampled to 24 fps and fitted to the draft size. `_pose` = RT-DETR + SDPose skeletons, `_canny` = edges,
  `_raw` = feed the video as is (depth from `h3-reference-scenes --depth`, or any pre-made pose/edge video).
  Strength is `Apply ControlNet.strength` (1.0).
- **Embeddings** (`embeddings/minimaxh3_*`): write `embedding:minimaxh3_bullet_time` etc. at the start of the
  prompt; `ls` the folder on the box for the 10 names.
- **Long:** `r2v_long_segments` = MiniMaxH3-Easy Context Segments; split the prompt into segments with `---`,
  `Segment Seconds` sets each length, motion context 22 frames.
- **Orbit:** `fl2v_orbit360` with the 360 Orbit LoRA, first frame = last frame, 0.59 MP, 3 s, 28 steps; keep
  the LoRA's prompt verbatim and only change the subject.
- Rebuild all of these with `scripts/make_extra_workflows.py`.

## 4. Parameters (target by title)

| target | default | notes |
|---|---|---|
| `Prompt.value` | sample | see prompting below |
| `Duration.value` | 5 | seconds; `Frames (17k+5 @24fps)` snaps to the node grid (length step 17, min 5): 5 s -> 124 frames. Trained range 5-15 s; <2 s rarely resolves (0.9 s is used only for smoke tests) |
| `Size.megapixels` | 0.9 | 0.9 = 1280x720, the user's default for drafts and finals. 0.4 (864x480) only when the user asks for speed (~2x faster). r2v/t2v: `Size.aspect_ratio` (16:9, 9:16, 1:1, 4:3 ...). i2v: Size = ImageScaleToTotalPixels of the first frame (aspect follows the image) |
| `Seed.noise_seed` | 42 | or `--random-seed` |
| `Scheduler.steps` | 8 / 20 | r2v + turbo LoRA: 8 (user standard; LoRA is "4-step", 4 works but 8 is what was validated). fl2va without LoRA: 20. FastH3: 8 (distilled, do not raise) |
| `LoRA.strength_model` | 1.0 | turbo LoRA; set 0 + steps 20 for full-quality ref2va |
| `Sampler.sampler_name` | res_multistep | as in every user run |
| `Model.unet_name` / `Model.model_name` | | int8: `minimax_h3_ref2va_pruned_int8_convrot.safetensors`; GGUF (default): `minimax_h3_ref2va_pruned-Q4_K.gguf`. Do NOT use `Minimax-H3-Singularity-Q4_K_M.gguf` (user's choice: plain Q4_K) |
| `Shift.shift_video` | 10 | FastH3 only |

## 5. Prompting (from the user's runs and ~/personal/scene-studio guides)

- Structure: `REFERENCES -> SPEAKERS -> SCENE -> STORY AND SHOTS -> DIRECTION -> AUDIO -> CONSTRAINTS`.
  Full rules (voice block, reference roles, canonical example) are in the **h3-prompt-writing** skill,
  `references/blocks-en.md`. Give every image a role:
  "Image 1 defines Character A - fully_preserved: ...", "Image 3 = environment only, do not copy its people".
- Audio is generated from the prompt: describe dialogue/SFX/ambience separately; say "No music" if unwanted.
- At 480p: frame tighter (medium close-ups for identity), slow camera moves, fewer subjects, "No on-screen text".
- Sequence actions: "the shot begins..., then..., the video ends...". Chain shots by feeding the last frame of the
  previous clip as a reference (r2v) or First Frame (i2v).
- Deep guides: `~/personal/scene-studio/patterns/reference/minimax-h3-ref2va-prompt-guide.md` and
  `anime-scene-production-guide-minimax-h3.md`.

## 6. Gotchas

- **Server launch is `python main.py --listen --enable-manager`, nothing else** (the user's choice, 2026-10-25).
  ComfyUI runs on the box inside GNU screen `13064.pts-0...` (cwd /mnt/data_drive/ComfyUI, conda env comfy).
  Do NOT add `--reserve-vram`, `--disable-cuda-malloc` or `--disable-pinned-memory`: `--reserve-vram` keeps VRAM
  unused on a 16 GB card, and ComfyUI 0.42+ (comfy-aimdo dynamic VRAM) handles OOM itself ("Got an OOM, unloading
  all loaded models") instead of crashing the server. Never restart the server or change its flags without asking
  the user. If a job OOMs, make the job smaller (resolution, frames, ref-video length, fewer refs) and retry.
- **Deterministic error in about 2 s = env/code bug, not flags.** Read the exception text before you touch the server.
  Example (2026-10-25): after a ComfyUI update, `comfy/anonymous_file.py` calls `os.memfd_create`, which this conda
  Python 3.10 lacks, so every KSampler failed with `AttributeError: module 'os' has no attribute 'memfd_create'`. It
  is fixed by `sitecustomize.py` in `envs/comfy/lib/python3.10/site-packages` (a ctypes backfill). If that error
  comes back, check that the file still exists. It has nothing to do with `expandable_segments`.
- To read a crash: `screen -S <id> -X hardcopy -h /tmp/s.txt`, then `grep -a -n "what()\|Fatal" /tmp/s.txt`.
- Reference videos cost as much as the output: a 5 s ref roughly doubles the token count. Use 2-4 s clips for camera or
  motion reference, or lower `Ref Video 1 Prep.megapixels` (0.25 is plenty for a camera path).

- Always pass `--timeout 3600` (or more for 0.9 MP / >5 s): comfy.py's default wait is shorter than a render.
  If the client gives up, the job keeps running; fetch it later with `comfy.py outputs <prompt_id>` or `history:last`.
- Run long renders in the background (they are minutes to half an hour) and check the MP4 when done.
- 0.4 MP at 16:9 with `multiple: 32` gives 864x480, not 832x480.
- `@./file.png` uploads the local file; a bare name must already exist in ComfyUI's `input/`.
- Server URL comes from `$COMFY_URL` / `--url` (`http://192.168.0.15:8188`). Don't use the comfy MCP's
  `generate_image`/`run_template`: they target 127.0.0.1 and fail on this setup.
- One job at a time on 16 GB: H3 (33B, offloaded to RAM) won't share the GPU with Qwen-Image etc. Run
  `comfy.py free` after switching model families if the next job OOMs or crawls.
- To check a result without playing it: `ffmpeg -i out.mp4 -vf "select='eq(n\\,10)+eq(n\\,60)+eq(n\\,115)',tile=3x1" -frames:v 1 strip.png`
  for frames, `-af volumedetect -f null -` for audio level.
