---
name: higgsfield-swapper
description: >-
  Higgsfield-style viral character swaps, fully local on MiniMax H3: put any character (anime, cartoon,
  game, mascot, your own design) into a real video clip of up to 45 s, following the original performance,
  camera and background, and keep the original audio. The --irl mode first turns the character into a
  photoreal live-action person, for the "characters in real life" trend. Use when the user says
  higgsfield, higgsfield swap, character swap, swap a character into this video, replace the person in
  this clip, "X in real life", live-action version of a character, put my character in this dance/TikTok
  clip, or wants a long swap (longer than one 5-15 s H3 clip). Runs on the ComfyUI GPU box
  (192.168.0.15:8188), no paid APIs.
---

# Higgsfield Swapper (local MiniMax H3 character swap, long clips)

One command: a source clip plus a character image gives the same clip with the character swapped in.

```bash
S=~/.agents/skills/higgsfield-swapper/scripts/swap_long.py
python3 $S dance.mp4 ren.png --irl --who "the dancer in the white hoodie" --out ./swaps/ren_irl
python3 $S fight.mp4 aiko.png --who "the woman in the red coat" --seconds 20 --out ./swaps/aiko
python3 $S clip.mp4 char.png --dry-run --out ./x      # only write the workflow JSON
```

Output: `OUT/MiniMax_H3_swap_long_*.mp4` (H3's own audio) and `*_srcaudio.mp4` (the source soundtrack
muxed back on; this is the one to post). With `--irl`, the live-action reference is saved in `OUT/irl/`.

## Many shots in an edited video (trailers, films, music videos)

`swap_long.py` needs ONE continuous shot: a hard cut inside a window makes H3 keep the old face. For an
edited video, don't eyeball the shot list (on 2026-11-26 an eyeballed pass found 11 of ~27 shots, because
ffmpeg scene detection misses dark cuts). Use face recognition:

```bash
K="uv run -q --with opencv-python --with numpy python ~/.agents/skills/higgsfield-swapper/scripts"
$K/facekit.py grab trailer.webm --at 46.0 --out old1.png          # 2-4 clear frames of the person to replace
$K/facekit.py find trailer.webm --ref old1.png --ref old2.png --out shots.tsv --sheet shots.jpg
#   -> every shot (exact scdet cuts) where that face appears + a sheet with the matched face boxed. LOOK at it:
#      dark shots give false hits on look-alikes (Peggy scored 0.4 vs Evans; Thor ~0.31), keep best >= ~0.5
#      or the ones where the box is on the right person. Add id + --who text as columns 1 and 4.
$K/swap_shots.py run trailer.webm shots_all.tsv --char me.png --old old1.png --out swaps [--recheck]
#   -> per shot: cut, pad <2.5 s shots fwd+rev+fwd (short clips keep the old face), swap, trim back,
#      SCORE the face (SFace vs new/old) and reroll seeds 42,7,1234 until the old face is gone.
$K/swap_shots.py assemble trailer.webm shots_all.tsv --out swaps --video result.mp4
#   -> overlays each swaps/ID/final.mp4 over its full span, restores letterbox bars, keeps the source audio.
$K/facekit.py score swaps/*/final.mp4 --ref me.png --other old1.png   # OK / WEAK / FAIL per clip
```

Lessons from the trailer run (2026-11-26):
- Feed the FULL 16:9 frame (letterbox included); H3 outputs 1280x736 and a 2.39:1 crop gets cropped again.
- `--who` is taken literally: "long brown hair" gave the user long hair, "not the woman" made H3 ADD a woman to a
  solo shot. Solo shots: "the man in the close-up (he is alone in the shot, do not add anyone)".
- A face/upper-body reference beats a full-body one for close-ups (face too small otherwise).
- Fades from black: start the shot where the face is visible, the black part stays black anyway.
- Each shot = ~15-19 min at 0.9 MP regardless of length (fixed overhead), so 27 shots = ~8 h.
- In bash loops, give ffmpeg `-nostdin` (it ate the shot list once).

## How it works

1. **`--irl` (optional):** Qwen-Image 2.1 edit makes a photoreal live-action version of the character:
   same hair, eyes, outfit and colours, real skin and fabric, full body on grey. H3 is then asked for
   "photorealistic live-action footage". Look at `OUT/irl/*.png` first: if the costume or face drifted,
   fix the image (or pass your own photoreal image without `--irl`) before spending GPU time.
2. **Segments:** the source is cut into ~5 s windows with the core `Video Slice` node. That's 124 frames for
   the first window and 119 for each later one; the last window shrinks to fit. There are at most 9 windows
   (45 s), because Context Segments accepts at most 9 reference videos.
3. **Each window** becomes one MiniMaxH3-Easy Context Segment, with the prompt "Replace only `--who` in
   `<Video k>` with the character in `<Picture 1>` ... follow the performance exactly ... preserve camera,
   background and other people".
4. **Model:** ref2va Q4_K GGUF, the ref2v turbo LoRA (1.0) and the **Character Swap v1.5 LoRA**
   (`H3/H3_Character_Swap_v1.5.safetensors`, akatz-ai, strength 1.0). Sampling is 8 steps of
   res_multistep, `simple` schedule.
5. **Continuity:** Motion Context (`latent_guide`, 22 frames). Each segment starts from the previous
   segment's latent motion, so the joins don't pop. The Easy pack resamples every window to 24 fps.
6. **Audio:** H3 generates audio per segment; the script muxes the source audio back on top
   (`--no-source-audio` keeps H3's audio).

## Verified (2026-10-22)

`--irl` with anime Ren swapped into a 7.3 s 9:16 photoreal street-dance clip, in 2 segments at 0.9 MP (736x1280):
the Qwen live-action image took 2 min, the H3 swap took 33 min. The arm waves, footwork and spin follow
the source beat for beat. The sidewalk, shop fronts and passers-by are unchanged. Outfit, hair and sneakers
come from the live-action reference. The segment join (frame 124) is the clip's largest frame change but
only 2.5x a normal frame change, so it reads as motion, not a cut.
Output: `~/personal/h3-tests/addons/t13_swap_long/MiniMax_H3_swap_long_00001__srcaudio.mp4`.

The first run hit out of memory. Three fixes, all now in the script:
- The source goes to H3 as a ~0.4 MP copy (`OUT/source_ref.mp4`). Every reference frame rides through
  every step, so a full-720p source doesn't fit.
- `ref_image_size` is `match`, not the pack's default `1k`.
- `comfy.py free` runs before H3, so a Qwen model left over from `--irl` doesn't share the GPU.

## Options

| flag | default | notes |
|---|---|---|
| `--who` | "the main person" | **Always set it** when there are several people: describe clothes and position ("the man on the left in the black suit") |
| `--irl` | off | photoreal live-action character (the viral "in real life" look) |
| `--start` / `--seconds` | 0 / whole clip | the window of the source to use (max 45 s) |
| `--segment` | 5 | seconds per segment (2-15). Longer segments mean fewer joins but heavier jobs; 5 is safest on 16 GB at 0.9 MP |
| `--mp` | 0.9 | 0.9 = 720P (the user's default). 0.4 = 480P for quick tests |
| `--seed` | 42 | change it to reroll |

Aspect is taken from the source (9:16 TikTok/Reels clips stay 9:16).

## Cost and tips

- About 15-25 min per 5 s segment at 0.9 MP, so a 30 s clip (6 segments) takes about 1.5-2.5 h. Run it
  in the background, and test a 5 s piece first (`--seconds 5`).
- The best sources have one clearly visible person, a steady camera, no hard cuts and no heavy occlusion.
  Hard cuts inside a window confuse the swap; trim them out or start a new run at the cut.
- Use a full-body character image on a plain background. For `--irl`, an image with a clear face gives a
  better live-action version.
- Identity, expressions and occlusions can still drift: the swap LoRA is experimental (its author says so).
  Reroll the seed, or tighten `--who`.
- For one short clip with more control (keyframes, extra references), use `minimax-h3-video`'s
  `r2v_gguf_turbo_swap.api.json` instead.

## Files

- `scripts/swap_long.py`: the pipeline. It builds the API graph in code from `minimax-h3-video`'s
  `r2v_gguf_turbo.api.json` loaders and writes it to `OUT/swap_long.api.json` before running.
- Needs on the box: `H3/H3_Character_Swap_v1.5.safetensors`, `minimax_h3_ref2va_pruned-Q4_K.gguf`, the
  ref2v turbo LoRA, and the ComfyUI-MiniMaxH3-Easy pack (all installed 2026-10-22). Qwen-Image 2.1 is
  needed for `--irl`.
