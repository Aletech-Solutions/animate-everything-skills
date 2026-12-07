# Anime — shonen action, slice of life, iyashikei, magical

**Promise:** stillness, then the frame explodes. Anime grammar comes from limited animation:
**held frames, sharp cuts, impact frames, and lingering pillow shots** of the world. (Anime is
also a *style* — this file is about the **grammar**; the style line `anime style throughout` stays
in `CONSTRAINTS` regardless.)

## Profile card

| knob | value |
|---|---|
| aspect | 16:9 for episodes, 9:16 for shorts |
| generations | 4–5 × 7–11 s |
| cuts / generation | 2–3; ASL 2.5–4 s — but held "still" shots of 3–4 s between bursts |
| favoured cuts | **pillow shot** (sky, power lines, a cicada, a cup of tea — no people), **eye CU** (ECU, eyes only), cut on action, **speed-line impact cut**, reaction take, the over-the-shoulder hero stance |
| forbidden | realistic slow drifting coverage, long dialogue in wide shots |
| camera | locked (the default of limited animation); fast push-in on the hero's decision; lateral track for running |
| light | clean cel lighting, strong rim light, dramatic sunset or blue-hour skies, lens flares |
| grade | `anime` |
| music | shonen: J-rock / orchestral hybrid 140–170 bpm; slice of life: acoustic, glockenspiel, 90–110 bpm |
| title | Nimbus Sans Bold or URW Gothic Demi, big, white with coloured border, slams in |
| dialogue rule | **kept**, plus the **eye ECU** before the decisive line — eyes only, chin-to-brow, the classic anime close |

## Structure (shonen) — calm, provocation, power-up, clash

| gen | beat | cuts |
|---|---|---|
| G1 | pillow shot (sky, the town) → the hero in the ordinary moment | 1 |
| G2 | the rival appears: low angle, wind in the coat → hero's eye ECU → the line | 2 |
| G3 | power-up: locked MCU, aura and wind rising, hair lifting → cut on action, the charge | 2 |
| G4 | clash: impact cut (the frame flashes white) → wide, both mid-air → reaction | 3 |
| G5 | aftermath: pillow shot of the sky → hero CU, a small smile → freeze | 1 |

## Structure (slice of life / iyashikei)

Pillow shot → small daily action (tea, bike, cat) → a small line between friends → pillow shot
again. 1–2 cuts per generation, ASL 4–5 s, no conflict bigger than a missed bus. The pillow shots
*are* the point.

## Directing techniques

- **Pillow shots.** Between scenes, 2–3 s of the world with no people: `the summer sky with
  cumulus clouds and power lines, cicadas, no people`. They reset the rhythm and carry the mood.
- **Eye ECU.** `extreme close-up of his eyes only, from the bridge of the nose to the brow; his
  pupils narrow` — before every decisive line or action.
- **Impact frames.** The hit on a cut, with `a single white flash frame at the impact, speed lines
  radiating`. A sharp sound on that frame.
- **The hero stance.** Low angle, from behind or three-quarters, coat/hair moving in the wind,
  the opponent small in the distance: the shonen poster frame.
- **Held frame + one moving element.** Limited animation holds the body and moves the hair, the
  cloth, the leaves. Write: `he stands still; only his hair and coat move in the wind`.
- **Reaction takes.** A comic beat gets a sharp cut to an exaggerated face (chibi style only if
  the style allows); the serious beat gets a sweat-drop-free, still face.
- **Sakura / leaves / sparks** as transitional particles across a cut.

## Performance & voice

Shonen hero voice core: young, bright, determined, rising to a shout on the decisive line only.
Arc: CASUAL → PROVOKED → BURNING RESOLVE → RELIEVED. Anti-targets: `NOT a dubbed-cartoon parody,
NOT flat`. Use `[Japanese]` lines for authenticity if the user wants (subtitles burned in post).

## Sound

Pillow shots: cicadas, wind chimes, a distant train crossing bell. Action: wind roar for the
power-up, a big whoosh on cut on action, a heavy impact on the flash frame.

## Music (ACE-Step)

```
shonen: anime opening style j-rock instrumental, fast distorted guitars, driving drums, orchestral hits, energetic, heroic
  bpm: 160   key: E minor
slice of life: gentle anime slice of life bgm, acoustic guitar, glockenspiel, soft piano, light shaker, warm, peaceful afternoon
  bpm: 100   key: D major
lyrics: [instrumental]
```

## Finishing (`assemble.sh`)

```bash
GRADE=anime; LETTERBOX=0
TAILS=("" "" "" "" "freeze:1.0")
TITLE_FONT=/usr/share/fonts/opentype/urw-base35/NimbusSans-Bold.otf
TITLE_COLOR=0xFFFFFF; BORDER_COLOR=0xE63946; BORDER=8; TITLE_SIZE=110; TITLE_Y=0.40
TITLE_FADE=0.12        # slam in, slam out
MUSIC_VOL=0.38; DUCK_RATIO=7
```

## Traps & constraints

- Style drift to 3D/realistic in fast motion → `2D anime style throughout, cel shading, no 3D
  render look` in CONSTRAINTS of every generation.
- The ECU crops wrong → specify `eyes only, from the bridge of the nose to the brow, both eyes in
  frame`.
- Pillow shots gain people → `no people, no figures anywhere in this shot`.
