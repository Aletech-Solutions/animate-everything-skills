# Music video — performance, narrative, mood/visualiser

**Promise:** the cut is the beat. The song is the timeline; every cut, move and change of light
lands on its grid. Here the music is not a bed under the dialogue — **the music is the master
track** and H3's native audio becomes ambience or nothing.

## Profile card

| knob | value |
|---|---|
| aspect | 9:16 for Reels/TikTok, 16:9 for YouTube |
| generations | 5–8 × 5–9 s (more, shorter generations — the song length decides) |
| cuts / generation | 2–3, **on the beat**; ASL = 1 or 2 bars |
| favoured cuts | **cut on the beat**, match cut on shape/colour, jump cut on the snare, performance CU, abstract insert, a held wide on the drop |
| forbidden | dialogue, cuts that ignore the grid, lip-sync to the ACE song (H3 can't sync to an external track) |
| camera | every rung, one per shot: slow push-in in the verse, lateral track in the pre-chorus, locked wide on the drop |
| light | stylised and motivated by the song: coloured practicals, strobes (fake with cuts), a colour per section |
| grade | `mv` (or per section — split the assembly) |
| music | the song itself (ACE-Step, **with vocals** if the user wants a song) |
| title | artist — title, small, lower-left, first 3 s; or none |
| dialogue rule | **inverted: nobody speaks.** `No one speaks in this clip. No dialogue, no vocal sounds.` Singing on screen only if the user accepts the mouth won't match the track |

## Make the song first, then cut the picture to it

1. Generate the song with `ace-step` (tags + lyrics + bpm + key). Fix the bpm — e.g. 120.
2. **Beat math:** beat = 60/bpm s (120 bpm → 0.5 s), bar = 4 beats (2.0 s). Map song sections to
   time: `[intro] 0–8 s, [verse] 8–24 s, [chorus] 24–40 s...` — listen or measure the energy with
   `ffmpeg -i song.mp3 -af "astats=metadata=1:reset=1,ametadata=print:key=lavfi.astats.Overall.RMS_level" -f null -`.
3. **Plan generations on section boundaries**, cuts inside generations on bars: a cut at
   `00:02.000`, `00:04.000` for 1-bar shots at 120 bpm.
4. **Keep the joins on the beat.** Each generation file is a few frames longer than asked (17k+5
   grid). After previz, measure each generation and pad it with a short `freeze:` tail (≤ 0.25 s)
   so the next one starts on a beat: `pad = ceil(len/beat)*beat − len`. At ~85 bpm one 17-frame
   grid step is almost exactly one beat, which makes the arithmetic easy.

## Structure — follow the song

| section | picture |
|---|---|
| intro | mood: abstract inserts, the world, the artist from behind; slow, 2-bar shots |
| verse | the story or the performance in CU; 1–2-bar shots; slow push-ins |
| pre-chorus | the build: shorter shots, lateral tracks, light intensifies |
| chorus / drop | the big image: wide, colour change, 1-bar cuts or a held wide that refuses to cut |
| bridge | the twist / the quiet: one long held shot, different light |
| outro | return to the intro image, transformed (match cut) → `black` |

## Directing techniques

- **Colour per section.** Verse amber, chorus magenta, bridge cold blue — named light sources in
  each generation's SCENE so the change lands on the section cut.
- **Performance without lip-sync.** Mouth closed, body in the music: `she moves her head to the
  rhythm, eyes closed, mouth closed, no singing`. Or the artist turned away, silhouetted, dancing.
- **If the user wants on-screen singing**, let H3 sing a short a-cappella line natively in that
  generation (`(S1) sings: <d>...</d>`) and drop the ACE track under it for that bar — never try
  to sync H3 lips to the ACE vocal.
- **Strobe by cuts.** Fake strobes with 1-beat jump cuts between a lit and an unlit frame (two cuts
  0.5 s apart), not a flicker inside a shot.
- **Match cuts on shape.** A round lamp → the moon → a vinyl record, same position in frame.
- **Repetition.** Music videos repeat shots: the chorus image returns every chorus, a little
  different each time (more light, more people, more speed). Chain or re-use the same environment.

## Sound

`DLG_VOL=0.0` (pure music) or `DLG_VOL=0.25` for diegetic texture under the song. No ducking.

## Music (ACE-Step)

```
tags: <the user's genre>, e.g. dreamy synth pop, female vocals, airy, lush pads, punchy drums, 80s inspired
lyrics: [intro]\n[verse]\n...\n[chorus]\n...      (or [instrumental])
bpm: 120   key: A minor   duration: the episode length
```

## Finishing (`assemble.sh`)

```bash
GRADE=mv; LETTERBOX=0
TAILS=(per generation: "freeze:0.12" etc. — the beat pads)
TITLE='ARTIST — SONG'; SUB=''
TITLE_FONT=/usr/share/fonts/opentype/urw-base35/NimbusSans-Bold.otf
TITLE_SIZE=40; TITLE_COLOR=0xFFFFFF; BORDER=0; TITLE_Y=0.88
MUSIC_VOL=0.95; MUSIC_FADE_IN=0.1; DUCK=0; DLG_VOL=0.0
```
The song is placed from t=0; if the picture should start on bar 2, trim the song first
(`ffmpeg -ss <offset> -i song.mp3 ...`).

## Traps & constraints

- H3 adds singing or humming → `No one speaks or sings in this clip. No vocal sounds.`
- H3 adds its own music → `No music in the clip; only <ambience>.` (the song is added in post).
- Generation lengths drift off the grid → measure and pad, every time.
