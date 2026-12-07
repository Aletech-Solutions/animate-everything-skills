# Romance — meet-cute, longing, rom-com, reunion

**Promise:** two people, and the distance between them shrinking. Romance is directed in
**distance**: physical distance in the frame, and the distance the camera keeps from them.

## Profile card

| knob | value |
|---|---|
| aspect | 16:9 (9:16 for a single-POV "texting" short) |
| generations | 3–4 × 8–11 s |
| cuts / generation | 1–2; ASL 4–5 s |
| favoured cuts | **matched singles** (shot-reverse-shot, eyelines locked), the glance and the glance-back, insert (hands almost touching), the **two-shot reserved** for the union |
| forbidden | both in a tight two-shot before the payoff, hard high-contrast light, cuts on the moment of contact |
| camera | slow push-in (falling), slow lateral drift (dreaming), locked for the glance |
| light | golden hour, backlight, soft flare, warm practicals at night (fairy lights, a café window) |
| grade | `romance` |
| music | warm acoustic guitar / piano / strings, 70–95 bpm, major key with a minor turn |
| title | Z003 (script) or P052 Bold, warm cream, centred low, soft fade |
| dialogue rule | **kept** — CU for lines, but **the glance carries more than the line**: a silent look shot is as important as a speaking shot |

## Structure — apart, noticed, almost, together

| gen | beat | cuts |
|---|---|---|
| G1 apart | two separate singles, each on the outer third, looking away from each other | 1 |
| G2 noticed | she looks; cut; he looks back — eyelines matched across the axis → a small line | 2 |
| G3 almost | the near-miss: insert of hands almost touching → CU, the hesitation → one pulls back | 2 |
| G4 together | the **first two-shot** of the episode, the gap closing in frame → hold | 0–1 |

## Directing techniques

- **Withhold the two-shot.** Keep them in separate frames until the moment they are emotionally
  together. When the two-shot finally arrives, the audience feels it.
- **Frame position tells the story.** Apart: each on the *outer* third facing out. Drawn together:
  each on the *inner* third facing in. In a two-shot, the gap between them is the subject — say how
  wide it is (`a hand's width of space between them`).
- **Eyeline match.** She looks screen-right in her single, he looks screen-left in his — at the
  same height. `her eyeline camera-right, slightly above the lens` / `his eyeline camera-left`.
- **Backlight halo.** `golden sun behind her, a warm halo on her hair, soft lens flare` — the
  genre's signature light.
- **Foreground framing.** Shoot one through something (a window, leaves, the other's shoulder
  soft in the foreground) — the observer's feeling.
- **The look-back.** The oldest move: one walks away, stops, looks back. A held single, the walk,
  the turn.
- **Rom-com variant:** cut like comedy (`comedy.md`) in G1–G2, then switch to romance grammar for
  G3–G4 — the genre turns when they do.

## Performance & voice

Voice core: warm, a little shy, a smile in the voice. Arc: GUARDED → CURIOUS → NERVOUS (a laugh
breaking through) → OPEN. Anti-targets: `NOT a greeting-card read, NOT breathy and seductive, NOT
a narrator`.

## Sound

Soft ambience (a café murmur, waves, wind in grass), both voices close. The world gets quieter as
they get closer: `the café murmur fades under them`.

## Music (ACE-Step)

```
tags: warm romantic acoustic, fingerpicked guitar, soft piano, light strings, tender, hopeful, golden hour, indie film score
lyrics: [instrumental]   bpm: 84   key: G major
```
`MUSIC_VOL=0.30`, `DUCK_RATIO=8`. For the union beat, swell: write G4 with no dialogue so the
music plays unducked.

## Finishing (`assemble.sh`)

```bash
W=1920; H=1080; GRADE=romance; LETTERBOX=0
TAILS=("" "" "" "freeze:0.6")
TITLE_FONT=/usr/share/fonts/opentype/urw-base35/Z003-MediumItalic.otf   # or P052-Bold.otf
TITLE_COLOR=0xFFF4E0; BORDER_COLOR=0x3A2A1F; BORDER=3; TITLE_SIZE=96; TITLE_Y=0.70
TITLE_FADE=0.9
MUSIC_VOL=0.30; DUCK_RATIO=8
```

## Traps & constraints

- Two characters → two character sheets: Image 1 = her, Image 2 = him; the prop moves to a later
  slot or into the prompt. Name both in every generation.
- Faces merge or swap in a two-shot → keep the two-shot medium, not close, and state who is on
  which side: `HER on the left, HIM on the right`.
- A kiss is risky (faces melt) → cut **before** contact (foreheads touching, the moment before)
  — which is better romance anyway.
