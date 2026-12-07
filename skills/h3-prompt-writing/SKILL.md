---
name: h3-prompt-writing
description: >-
  Write MiniMax H3 video generation prompts for T2VA, I2VA, FL2VA, L2VA, and Ref2VA.
  Use when writing a prompt for a local H3 render in the block format
  (REFERENCES, SPEAKERS/voice, SCENE, STORY AND SHOTS, DIRECTION, AUDIO, CONSTRAINTS),
  defining reference roles (fully_preserved, reference, voice only), speaker IDs,
  system voice IDs and emotional arcs, or when rewriting multimodal requests into the
  official H3 fields (integrated_multimodal_description, overall_soundscape,
  non_diegetic_music, subject_definitions, retention_analysis). Also fight and action
  prompts for the combat LoRAs (triggers, presets, chain-of-force choreography).
compatibility: >-
  Portable to any agent that can read local files. No external API calls,
  MiniMax Hub tools, or proprietary runtime required. The agents/openai.yaml file only
  adds optional ChatGPT/Codex UI metadata.
---

# H3 Prompt Writing

## Which format

| format | when | guide |
|---|---|---|
| **Block format** (default for the user's renders) | Prompts typed straight into the `minimax-h3-video` workflows / scene-studio | `references/blocks-en.md` |
| Base rewrite fields | Official T2VA / I2VA / FL2VA / L2VA rewrite output | `references/base-en.txt` |
| Full-reference rewrite | Official Ref2VA six-section rewrite output | `references/ref-en.txt` |

If the user just wants "a prompt for H3" for a local render, use the **block format**.

## Block format (summary — read `references/blocks-en.md` for full rules + the canonical example)

```
REFERENCES   Image N defines the <NAME> — fully_preserved: <concrete keep-list>. The camera angle may differ.
SPEAKERS     (S1)/(N1) stable IDs; voice core or system voice ID (e.g. Portuguese_HumorousElder);
             motivation; numbered emotional arc, one step per line, cues tied to specific words;
             NOT-targets ("NOT a news reader"); language; on/off screen.
SCENE        locations, light, entity count ("NO people"), style + register.
STORY AND SHOTS (N seconds, K cuts)
             Opening shot (00:00.000): ...  [Shot 2] At 00:04.500, cut to ...
             delivery cue, (N1):  <d>[Portuguese] verbatim words...</d>
DIRECTION    one camera behaviour per shot, what carries the emotion, NO slow motion.
AUDIO        dialogue / SFX / ambience / music per shot, bound to events; "No music."
CONSTRAINTS  identity matches, counts + attractors, dialogue lock, performance lock, no text, cut count.
```

Key rules:
- Reference names are given once in CAPITALS and reused unchanged in every later block.
- The voice is defined in SPEAKERS, repeated as audible details in AUDIO, and locked in
  CONSTRAINTS ("if it sounds flat... it is WRONG").
- Inside `<d>` put only `[Language]` and the user's exact words. Write pauses into the text.
  Delivery goes outside the block.
- K cuts make K+1 shots. Never cut in the middle of a line. Keep the prompt to about 7,000
  characters or less.

## Official rewrite formats

1. Identify the input mode: T2VA, I2VA, FL2VA, L2VA, or full-reference Ref2VA.
2. For the base text/keyframe modes, read `references/base-en.txt`. Use `integrated_multimodal_description`, `overall_soundscape`, and `non_diegetic_music` in that order.
3. For full-reference mode, read `references/ref-en.txt`. Use `subject_definitions`, `summary`, `retention_analysis`, `detailed_description`, `overall_soundscape`, and `non_diegetic_music` in that order.
4. Keep the exact field names, section order, labels, and timing notation from the selected guide.

Base modes: T2VA builds the timeline from text. I2VA develops forward from the first frame. FL2VA describes the continuous path between the first and last frames. L2VA converges on the supplied last frame.

## Fight scenes (combat LoRAs)

When the shot is a fight and the render uses the fight workflows, the prompt has to carry the LoRA triggers.
The full per-LoRA guide with one complete example per preset is in
`~/.agents/skills/minimax-h3-video/references/fight-loras.md`. The rules:

- **The trigger line comes first**, above REFERENCES. Match it to the preset:

| preset | first line |
|---|---|
| brawl | `prfight2, Unarmed combat interaction.` |
| finisher | `prfight2, prfin1, Unarmed combat interaction.` |
| melee | `prfight2, Melee weapon interaction.` |
| swords (Weapon Combat) | `BUNNY,` |
| gunfight | `BUNNY,` |
| gunfu | `BUNNY, Gun-fu interaction.` |
| superhuman | `prfight2,` |
| wushu | `wushu_action, <one-line action summary>` (must be the very first word) |
| kungfu | `kungfu combat, <one-line action summary>` |

- **STORY AND SHOTS = the chain of force:** attack, then block or miss, then impact, then visible reaction,
  then the next move from the new position. Never write a list of moves that reset to a neutral pose.
- **Name the attacker and the target for every beat** (`Fighter A`, `the thug`, `<Subject 2>`). With guns,
  name the weapon and how it fires.
- **3–5 beats per 5 s.** Put the attack before any dialogue in the same shot.
- **DIRECTION:** "every strike lands with visible weight and a clear reaction". Use a stable or tracking
  camera with one push-in on the key hit.
- **AUDIO:** impacts, grunts, breathing, cloth or metal, the surface underfoot, and "No music" or a named score.
- **CONSTRAINTS:** headcount, no on-screen text, and "no blood / no gore" when wanted. The weapon LoRA knows
  executions and dismemberment.

Short example (brawl):

```text
prfight2, Unarmed combat interaction.
REFERENCES
<Picture 1> defines Fighter A - fully_preserved: same face, hair, outfit and colours.
SCENE
A rain-soaked parking garage at night, sodium lights, puddles. Medium-wide shot, camera at chest height.
STORY AND SHOTS
The masked thug throws a right hook; Fighter A slips under it and drives an elbow into his ribs, and he staggers into a pillar. He rebounds with a front kick; she catches the leg and sweeps him onto his back in a spray of water. The video ends with her back in guard, breathing hard.
DIRECTION
Every strike lands with visible weight and a clear reaction; nothing resets to a neutral pose.
AUDIO
Heavy breathing, cloth snaps, dull body impacts, a wet slam on the takedown, dripping rain. No music.
CONSTRAINTS
Two people only. No on-screen text. No weapons.
```

## Output Rules (all formats)

- Write the prompt in English. Keep dialogue, lyrics, and visible scene text in their original language.
- Describe each shot by composition, subjects, environment, actions, camera, sound, and the exact point where referenced content appears.
- Match the total duration to the requested video length (4–15 s; 5–9 s is typical locally).
- Prefer concrete visual and audio details over abstract words like "cinematic" or "beautiful".
- Keep labels and IDs consistent across every section.
