# Horror

**Promise:** what you cannot see yet is worse than what you can. Horror is a genre of
**withholding** — the frame, the cut and the sound all delay the information.

## Profile card

| knob | value |
|---|---|
| aspect | 16:9 + `LETTERBOX=1` (cinematic); 9:16 works with tall negative space above the head |
| generations | 3–5 × 8–12 s |
| cuts / generation | 0–2; ASL 4–6 s, **long holds**, then one hard cut |
| favoured cuts | **held single (0 cuts)**, pre-emptive cut-away to the empty doorway, POV (no body), reaction cut, **smash cut to black** |
| forbidden | jump cuts for pace (they read as comedy), bright establishing wides, music under the scare |
| camera | locked (dread), very slow push-in (approach), slow backward track (being followed) |
| light | low-key, one motivated hard source (a torch, a window, a TV), deep shadows that *hide something*; cold |
| grade | `horror` (or `vhs` for found footage) |
| music | drone / sub-bass bed, almost no melody; it **drops out** before the scare |
| title | Nimbus Roman or P052, small, off-white, centred, on black, **after the cold open** |
| dialogue rule | **bent**: lines are whispers in CU, but the CU leaves negative space on the side where the threat will be |

## Structure — the scare cycle

| gen | beat | cuts |
|---|---|---|
| G1 cold open | the normal, slightly wrong (held wide) → a sound off-screen → CU, she turns → `black:1.5` tail, title on black | 1 |
| G2 build | she investigates: backward track ahead of her → POV of the empty corridor (nothing there) | 1 |
| G3 false scare | tension → a cat / pipe / friend (the release) → she laughs, relieved, CU | 2 |
| G4 real scare | relief held too long (held single) → the shape in the negative space behind her, **she doesn't see it** → smash cut | 0–1 |
| G5 tag | aftermath or the reveal, one image, held → `black:2.0` | 0–1 |

## Directing techniques

- **Negative space is the monster.** Frame the subject on one third and leave the other two
  thirds *empty and dark* — a doorway, a hallway, a window. The audience scans it. Write it: `she
  is on the right third; the dark doorway fills the left two thirds, nothing in it`.
- **The held single.** `One continuous shot, no cuts, locked camera.` for 8–10 s with nothing
  happening is the scariest thing H3 can make. Give it one micro-event (a light flickers, a door
  shifts an inch) so the model does not fill the frame with an extra figure.
- **Pre-emptive cut-away.** Cut to the empty place *before* something arrives there; hold; the
  audience waits for it.
- **Withhold the face of the threat.** Silhouette, out of focus behind her, a hand at the frame
  edge, a shadow on the wall. `the shape is out of focus and in shadow; its face is never visible`.
- **The scare lands on a cut**, never inside a shot: a quiet held frame, then a hard cut to the
  close threat with the loud sound on the first frame of the new shot.
- **Smash to black.** `TAILS=(... "black:1.5")` ends a generation in silence — the scariest edit
  is the one that refuses to show you.
- **Low angles for the threat, high angles for the victim** — say `low angle, looking up at the
  shape` / `high angle, looking down on her, she looks small`.
- **Dutch angle** sparingly (`the frame tilted slightly`) for the moment reality breaks.

## Performance & voice

Voice core: breathy, restrained, the fear held *in*. Arc: UNEASE → DENIAL ("it's nothing") →
FEAR (breath catches) → SILENCE. Anti-targets: `NOT screaming, NOT theatrical, NOT a narrator`.
Screams are cheap — a held breath is scarier. Use `(N1)` for a cold, close, off-screen voice if the
threat speaks: `says in an off-screen voiceover`.

## Sound — the most important layer

- **Silence is a sound.** `the ambience thins to nothing; no birds, no wind` before the scare.
- One wrong sound per generation: a creak, a breath behind her, a voice in another room.
- Diegetic sources only: the fridge hum, the clock, the rain — and then they *stop*.
- The scare: a single sharp sound on the first frame of the cut (a door, a crash), not music.

## Music (ACE-Step)

```
tags: dark ambient horror drone, low sub bass, bowed metal, distant detuned piano notes, reversed textures, no drums, unsettling, sparse
lyrics: [instrumental]   bpm: 60   key: D minor
```
`MUSIC_VOL=0.22`, `DUCK_RATIO=6` (the drone stays faintly under whispers — dread never fully
leaves). For the drop-out, make the scare generation's own sound loud and the drone quiet.

## Finishing (`assemble.sh`)

```bash
W=1920; H=1080; GRADE=horror; LETTERBOX=1     # GRADE=vhs + LETTERBOX=0 for found footage
TAILS=("black:2.0" "" "" "black:1.0" "black:2.0")
TITLE='THE HOLLOW'; SUB=''
TITLE_FONT=/usr/share/fonts/opentype/urw-base35/P052-Roman.otf
TITLE_COLOR=0xE8E4DC; BORDER=0; TITLE_SIZE=72; TITLE_Y=0.46
TITLE_GEN=0; TITLE_START=<gen 1 length + 0.3>; TITLE_END=<gen 1 length + 1.9>; TITLE_FADE=0.4
MUSIC_VOL=0.22; DUCK_RATIO=6; MUSIC_FADE_OUT=2.0
```

## Found footage variant

No handheld shake is available, so fake the device instead of the operator: locked "security
camera" high angles, a phone propped on a shelf, a laptop webcam — `static camera placed on a shelf,
slightly too high, wide lens distortion`. `GRADE=vhs`. Diegetic sound only, no music bed
(`MUSIC=""`). Timestamps/REC overlays go in post with `drawtext`, never in the prompt.

## Traps & constraints

- Extra figures appear in dark wide shots — here that might be *the point*, so control it:
  `EXACTLY ONE person in shots 1 and 2; in shot 3 the second figure appears ONLY in the doorway,
  out of focus, in shadow`.
- H3 brightens dark scenes → `low-key light; most of the frame is in deep shadow; only her face and
  the doorway edge are lit`.
- Gore and monster close-ups render badly and are less scary → keep the threat partial.
- The scream defaults to theatrical → do not ask for one; ask for `a sharp intake of breath`.
