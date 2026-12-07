---
name: director
description: >-
  Direct a short multi-shot generated episode end to end, in any genre — horror, comedy,
  thriller, action, drama, romance, sci-fi, fantasy, documentary, noir, anime, music video,
  commercial, kids, western, a vlog/maker series, or a blend — with genre-specific directing
  techniques (cut grammar, framing, camera, light, performance, sound, music, grade, title card).
  Covers the genre profile, character/prop/environment sheets, a cut plan, multi-cut block
  prompts where several cuts render in one generation, sequential renders with last-frame
  continuity, an ACE-Step score, and the assembly (grade, letterbox, title, tails, music ducked
  under dialogue). Use when the user asks for a series episode, a multi-shot short, a short film or
  trailer in a genre, a multi-cut generation, a cut plan or shot list, framing and composition
  choices, a character-driven generated video with a recurring host, a title card, background
  music, or continuity between shots, and wants the whole pipeline run rather than a single clip.
compatibility: >-
  Uses the minimax-h3-video, h3-prompt-writing, krea2 and ace-step skills plus ffmpeg on the
  user's ComfyUI box (192.168.0.15:8188). Scripts are plain bash.
---

# Director

End-to-end pipeline for a short episode with a **recurring character**, directed in a **genre**.
A **generation** is one render; a generation holds **one or more cuts** (K cuts → K+1 shots), so an
episode is 3–5 generations, not N files. An episode is a *series of cuts that must look like the
same world* — inside a generation the look is shared for free, between generations it has to be
chained. And it is a series of cuts that must *feel like one genre* — the genre profile decides
how every one of them is cut, framed, lit, voiced and scored.

The pipeline was proven on `solarpunk-s01e01` (a vlog/maker episode) and `tamago-anime`; the
genre playbooks carry that pipeline into every other genre.

## Pipeline

| stage | what to do | tool |
|---|---|---|
| 0. Genre | pick the genre profile (or blend two, or build one for an unlisted genre); it sets the defaults for every stage below | `references/genres/README.md` → **only** the requested genre file(s) |
| 1. Spec | `DESIGN.md`: `## Genre profile` (the twelve knobs), character, prop, scenario, **cut plan** (generation → duration → cuts → one line per shot), title treatment | write |
| 2. Directing pass | choose the cut type and the composition per shot, from the genre's favoured cuts and framing | `references/cuts-and-composition.md` + the genre file |
| 3. Design sheets | character sheet(s), prop sheet, environment sheet(s) → `refs/`, in the chosen **style** | `krea2` style-reference LoRA |
| 4. Prompts | shared `_head.txt` (REFERENCES + SPEAKERS) + `p1..pN.txt` per **generation** (SCENE/STORY AND SHOTS/DIRECTION/AUDIO/CONSTRAINTS), with the genre's light, performance, sound and traps | `h3-prompt-writing` |
| 5. Render | sequential Ref2VA passes, one generation per pass, 0.4 MP previz → 0.9 MP final, the genre's aspect, 24 fps, native audio | `scripts/render.sh` |
| 6. Music | one score for the episode from the genre's tags/bpm/key and section structure (or the song first, for a music video) | `ace-step` |
| 7. Assembly | concat generations + the genre's grade, letterbox, tails, title card + music ducked under dialogue | `scripts/assemble.sh` + `scripts/grades.sh` |
| 8. Verify | durations, peak level, **one still per cut**, cut count, the genre checks | ffprobe / read image |

## Stage 0 — the genre decides

Before writing a single shot, ask (or infer from the request): **genre(s)**, **tone** (straight,
parody, cosy, bleak), **platform/aspect**, **length**, **style** (anime, photoreal, claymation…).
Then read `references/genres/README.md` and **only** the matching playbook(s):

`vlog-maker` · `comedy` · `horror` · `thriller` · `action` · `drama` · `romance` · `sci-fi` ·
`fantasy` · `documentary` · `noir` · `anime` · `music-video` · `commercial` · `kids` · `western`

Each playbook gives: the promise, a profile card (aspect, generations, cuts per generation and
average shot length, favoured and forbidden cuts, camera, light, grade, music, title, dialogue
rule), the beat structure as a cut-plan table, the genre's directing techniques with prompt
wording, the voice core and emotional arc, sound, the ACE-Step tags, the exact `assemble.sh`
values, and the H3 traps with the `CONSTRAINTS` lines that close them.

- **Blend** (horror-comedy, sci-fi romance, action anime): the primary genre owns structure, cut
  grammar and the dialogue rule; the secondary owns light, grade, music, title and sound palette.
- **Unlisted genre** (heist, cooking show, true crime, sports, period piece…): build a profile by
  answering the twelve knobs in `references/genres/README.md` from what that genre's films do,
  and write it into `DESIGN.md` before planning shots.
- **Genre ≠ style.** Style lives in the sheets and one `CONSTRAINTS` line; genre lives in
  everything else. Anime horror is horror grammar drawn as anime.

Write the profile into `DESIGN.md` and state it to the user in two or three lines (genre, the
promise, the signature techniques you'll use) before rendering — it is the cheapest point to
correct the direction.

## Universal rules — any genre

These are how H3 and the pipeline work; genres do not override them.

**Multiple cuts in a single generation.** Plan each generation as 1–3 cuts (the genre sets how
many): `STORY AND SHOTS (10 seconds, three cuts)`, timestamps `00:SS.mmm`, strictly increasing, all
before the end of the clip, `Exactly three cuts.` in `CONSTRAINTS`. Cuts land within ~0.12 s of the
timestamp, and every cut in the same generation shares the same take — the same identity, light,
colour grade and prop state that the continuity reference is trying to fake between generations.
Budget 1–2 s for a silent beat and 2.5–4 s per spoken line (1 cut → 5–6 s, 2 cuts → 7–9 s, 3 cuts →
10–12 s, cap 15 s) — plus the genre's holds (drama and comedy reactions hold 1.5–2 s after a line,
horror held singles run 8–10 s). Never let a line cross a cut, and previz at 0.4 MP because a bad
cut costs the whole generation. Full rule: `references/multi-cut-generation.md`.

**Direct the cut, do not just name it.** A cut is a statement: wide says where we are, insert says
read this, reaction says what the line did, held single says the tension is the refusal to cut.
Pick one cut type per shot from the table in `references/cuts-and-composition.md` — limited to the
genre's favoured cuts, never its forbidden ones — and give each shot its composition: where the
face sits, the layers, the eyeline and the axis, the prop by size and place, the light by source
and where it lands. One camera behaviour per shot, from the reliable ladder (locked, slow push-in,
lateral track, backward track, slow drift); the genre decides which rungs mean what. Cuts beat
moves, and orbits and handheld shake are not available — genres that want them get the
equivalent from cuts, a turntable (the object rotates), or a fixed "device" camera.

**Identity lock.** The same character sheet is Image 1 in *every* generation; Image 2 is the prop
sheet (or the second character for two-hander genres — romance, drama, a thriller OTS). Never
regenerate a per-shot character image — that is how the host stops looking like the host.

**Environment as Image 3.** Say it is environment only: *"Image 3 is the environment only, the
people of Image 3 never appear."* Wide shots are where extra figures appear — close the
attractors in `CONSTRAINTS` for every wide cut (horror deliberately controls *where* a figure
may appear instead). The environment sheet is an image reference **only in the establishing
generation** of each location; in every chained generation it is a concept in the prompt, written
from what the last frame actually shows.

**Voice core verbatim.** Write the voice description once in `_head.txt` (from the genre's voice
template, emotional arc and anti-targets) and reuse it unchanged in every generation. Speaker ID
(S1) must be on screen; a narrator or inner monologue is `(N1)` / `says in an off-screen
voiceover ... while his lips remain completely closed`. One speaker per shot, one sentence per
shot, `continuous across the cuts` in the dialogue lock.

**Continuity — the last frame of a previous generation is a reference too.** Extract the final
frame with ffmpeg and feed it as the background reference of the next generation in the same
line of action (`CHAIN_FROM` in `render.sh`: previous generation by default, the matching one for
cross-cutting, 0 for a new location or a genre switch). It carries the light, grade, background
and *state of the prop*.
- **One background reference only.** A generation that carries the continuity frame must not carry
  the environment sheet as an image — two competing pictures of the background make the location
  jump. Full rule and prompt wording: `references/continuity-last-frame.md`.
- Check a still from **every cut** of the source generation before chaining (a bad frame
  propagates; `CHAIN_AT` grabs an earlier frame), then read the join image `render.sh` writes
  (`joins/join_genA_genB.png`) and its measured grade drift.
- **Keep a continuity sheet** in `DESIGN.md` (wardrobe, marks, which hand holds what, prop state,
  light side, screen direction), filled from the stills, and write each chained generation's
  `SCENE` from the previous row — H3 keeps what the prompt names, not everything the frame shows.
- **A join is a cut:** open the chained generation on a different shot size or ≥30° angle (or
  declare a match continuation), keep the 180° line, and end every generation on a clean beat to
  chain from — face visible, no blur, hands clear.
- Chains drift: keep them short (~4 hops), re-anchor from an earlier clean generation, and
  re-render every descendant when a generation is re-rendered (`render.sh` prints the chain graph).
- `workflows/r2v_gguf_turbo_3ref_continuity.api.json` (character + prop + continuity) for chained
  generations; the 4-ref version for a two-hander that also needs a prop sheet (`PROP=` in
  `render.sh`): Image 3 = prop, Image 4 = continuity — never the environment sheet.

**No generated text.** `CONSTRAINTS: No on-screen text.` in every prompt, in every genre — screens,
signs, labels, timers, lower thirds, logos and end cards are abstract in the render and drawn in
post with `drawtext`.

**No slow motion inside a shot.** `NO slow motion.` closes `DIRECTION` (fast impacts are where H3
inserts it uninvited). A genre that wants a slow beat (action hero moment) renders it at real speed
as its own generation and slows it in post (`setpts`/`atempo`) — tempo changes live at cuts.

**Audio assembly traps** (baked into `assemble.sh`, cut the last word of the sign-off on ep. 1):
1. resample **every** audio stream to 48 kHz before `concat` — H3 dialogue is 32 kHz, music 48 kHz.
2. `sidechaincompress` order is `[music][dialogue]` — reversed, it ducks the voice.
3. `amix=duration=longest` and `-t` capped to the *video* length measured from the video stream
   (the `17k+5` frame grid makes each file a few frames longer than asked, and the container
   duration includes the AAC padding).
Also `LC_ALL=C` before `awk` printf — a comma-decimal locale turns `28.68` into `28,68`.

The cuts are baked into each generation file: assembly concatenates generations in timeline order
and never trims or re-cuts. The duck rides *through* a generation's cuts as one dialogue stream.

**Resolution.** Previz the cut plan at 0.4 MP — at 480p judge the *structure*: does each cut land,
is the framing right, does the line fit, **does the timing play** (comedy reactions, horror holds,
music-video beats). Re-run only the generations that passed at 0.9 MP. Lanczos to 1080 on the long
side is fine for delivery; for real detail run SeedVR2 on the generations *before* assembly.

## Genre-driven defaults — the playbook overrides these

These were the vlog/maker house rules. They are still the defaults when no genre is given, but
each genre file states whether it **keeps, bends or inverts** them.

**Cut to the face when someone is talking** (default). Every dialogue shot gets a close cut to the
speaker's face — MCU when the prop or hands matter, CU for a personal beat, tight CU for the hook
and sign-off. Write the cut explicitly with its timestamp and lock it in `DIRECTION`. Full rule:
`references/cut-to-face.md`. Genre variants: comedy plays the punchline in medium and cuts to the
silent **reaction**; drama **holds the face after** the line; horror leaves **negative space** for
the threat beside the face; documentary turns lines into **voiceover over B-roll**; romance gives
the **silent glance** equal weight; music video has **no dialogue** at all; western rations words
and lets silence play.

**Aspect.** 9:16 by default; `ASPECT` in `render.sh` and `W`/`H` in `assemble.sh` follow the
genre/platform (`"16:9 (Widescreen)"` for cinematic genres, with `LETTERBOX=1` for 2.39:1). In a
letterboxed genre keep heads and action inside the middle three quarters of the frame height.

**Title card.** drawtext on one generation, with a fade in/hold/fade out. Default: generation 1
over its opening shot, ending before its first cut. The genre sets the font, colour, size,
position, fade speed and *when*: horror/drama/noir/fantasy put it **on a black tail** after the
cold open or at the end; comedy and commercial put it on a **freeze-frame** tail; documentary uses
it as a **lower third** (`TITLE_X='w*0.08'`). Keep `TITLE_END` before the next cut, keep text free of
apostrophes, and keep plain commas inside `alpha='...'` — escaping them breaks the filter.

**Tails.** `TAILS` in `assemble.sh` adds `freeze:SEC` (comedy button, sign-off, commercial end
card, music-video beat padding) or `black:SEC` (horror smash-to-black, drama end beat, title on
black) to any generation. Tails are silent; the measured total includes them.

**Grade.** `GRADE` picks a tested ffmpeg chain from `scripts/grades.sh` (`warm`, `bright`,
`horror`, `vhs`, `tealorange`, `action`, `drama`, `romance`, `noir`, `scifi`, `fantasy`, `doc`,
`western`, `anime`, `commercial`, `kids`, `mv`). It runs on the whole episode after concat, which
also hides small grade drift between generations. It pushes the look the prompt already lit; it
cannot invent it.

**Music.** One ACE-Step score for the episode, from the genre's tags, bpm and key; use section
tags (`[intro][build][drop][outro]`) so the energy follows the episode's structure. Default
vlog bed: `[instrumental]`, 80–90 bpm lo-fi, `MUSIC_VOL=0.34`, 1.2 s fade in, 1.4 s fade out,
`highpass=f=45`, `sidechaincompress=threshold=0.05:ratio=9:attack=20:release=320`. Genres change
the volume, duck ratio and fades (horror keeps a drone under whispers, drama lets the score enter
late, music video turns ducking off and makes the song the master track with `DUCK=0`,
`DLG_VOL=0`–`0.25`).

## Files

- `references/genres/README.md` — genre index, the twelve-knob profile, blending, unlisted genres,
  genre vs style, aspect/platform.
- `references/genres/<genre>.md` — sixteen self-contained playbooks (see Stage 0).
- `references/cuts-and-composition.md` — the directing language: cut types and what each says,
  composition rules, the camera ladder, the cut-plan table that becomes `STORY`.
- `references/multi-cut-generation.md` — the multi-cut rule in full: grouping beats, duration
  budget, grid snap, cost, prompt wording, previz, assembly and verify consequences.
- `references/cut-to-face.md` — the default talking close-up rule.
- `references/continuity-last-frame.md` — the chaining rule in full, with prompt wording.
- `references/prompt_head_example.txt`, `references/prompt_shot_example.txt` — worked vlog examples
  (the shot example is a three-cut generation).
- `scripts/render.sh` — sequential render, one generation per pass: per-generation durations, cut
  counts and cut stills, `ASPECT`, `CHAIN_FROM` (chain source per generation, cross-cutting),
  `CHAIN_AT` (grab the continuity frame before the end), `PROP` (4-ref two-hander chaining) and
  `ENVS` (environment sheet per generation); skips chains from failed sources, writes join images
  with measured grade drift, prints the chain graph for re-render cascades.
- `scripts/assemble.sh` — concat + `GRADE`/`LETTERBOX`/`TAILS`/title/music/duck from the genre
  block; prints the duration + peak-level verification.
- `scripts/grades.sh` — the grade presets (sourced by `assemble.sh`); add a line for a new look.
- `workflows/r2v_gguf_turbo_3ref.api.json` — character / prop / environment (establishing).
- `workflows/r2v_gguf_turbo_3ref_continuity.api.json` — character / prop / continuity frame, **no
  environment node**: the default for every chained generation.
- `workflows/r2v_gguf_turbo_4ref_continuity.api.json` — four slots for a chained two-hander:
  character A / character B / prop / continuity frame; never the environment sheet.

## Done-check before delivering

1. `ffprobe` video duration == audio duration (to the millisecond).
2. Peak level between −6 and −1 dB (`astats`) — no clipping, no mud.
3. **Cut count matches the plan.** Read a still just after every cut timestamp in every generation:
   K cuts in the prompt must be K cuts in the file, each framing the planned one.
4. One still per cut: character still matches Image 1, prop (or second character) matches Image 2.
5. **The join holds.** Read every `joins/join_genA_genB.png`: same place, same light, same grade
   (check the printed drift), same state (wardrobe, marks, hand props, prop build), same screen
   direction — and the framing changed, so the join is a cut, not a jump cut.
6. **The dialogue rule of the genre holds** — read the still at the start of each line: a close cut
   to the speaker (default), the reaction held (comedy/drama), lips closed under voiceover
   (documentary/noir/narrated fantasy), no one speaking (music video).
7. **The genre reads.** Look at the stills in order and name the genre without the music: the
   cut sizes follow the profile (ASL, favoured cuts, none of the forbidden ones), the light is the
   genre's light, the composition does the genre's job (negative space in horror, geography in
   action, the withheld two-shot in romance, scale in sci-fi/western). If it reads as a vlog with
   a costume on, re-plan before rendering at 0.9 MP.
8. Composition per cut: face on the genre's spot (a third-line crossing by default; dead centre in
   comedy deadpan, kids direct address and institutional sci-fi), eyeline on one side of the axis,
   prop legible, one foreground layer at most, no unplanned figures.
9. The voice is the same across every cut, the final line of dialogue is intact, and the music
   does what the genre asks (drops out before a scare, enters late in drama, hits on the beat in
   a music video).
10. Present the master file, with the genre profile in one line.
