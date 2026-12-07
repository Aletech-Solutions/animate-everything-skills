# Documentary — profile, nature, explainer, mockumentary

**Promise:** it is real, and someone is telling you why it matters. Documentary grammar is
**interview + B-roll + narration**; the audience trusts it because it looks *observed*, not staged.

## Profile card

| knob | value |
|---|---|
| aspect | 16:9 (9:16 for a social mini-doc) |
| generations | 4–5 × 8–12 s |
| cuts / generation | 2 in B-roll generations, 0–1 in interview generations; ASL 3–6 s |
| favoured cuts | **interview MCU** (off-centre, looking past the lens), **B-roll cutaway** under voiceover, insert of the subject's hands at work, establishing wide, the observational held shot |
| forbidden | dramatic Dutch angles, stylised grades, the subject looking straight into the lens (except mockumentary) |
| camera | locked on tripod for interviews; slow lateral track and slow push-in for B-roll; long lens observational for nature |
| light | interview: soft key from one side, gentle fill, a practical lamp in the background; B-roll: natural, available light |
| grade | `doc` |
| music | minimal — soft piano / ambient guitar / light pulse, 70–95 bpm, low |
| title | Nimbus Sans, clean white, small; plus a **lower-third name tag** over the first interview |
| dialogue rule | **inverted for B-roll**: the interviewee's voice continues as **voiceover** over B-roll — lips closed on screen, or the speaker not in frame |

## Structure — the interview spine

| gen | beat | cuts |
|---|---|---|
| G1 | cold B-roll of the world (establishing, inserts) with VO starting under it → interview MCU, the first line | 2 |
| G2 | interview MCU, the "why" line (0–1 cut, maybe a push-in) | 0–1 |
| G3 | B-roll: the subject at work, inserts of hands, the process — VO continues | 2 |
| G4 | the turn / the difficulty: interview CU (tighter than G2), a pause | 0–1 |
| G5 | B-roll payoff: the result, wide, observational → the subject alone, held → `black`, title | 1 |

## Directing techniques

- **Interview framing.** MCU, subject on one third, **looking off-camera** towards the
  interviewer on the open side, lead room in front of the face: `she sits on the right third,
  looking camera-left just past the lens at someone off-screen; open space on the left`. Background
  is her real place, slightly soft, with one practical lamp.
- **Two interview sizes.** MCU for information, CU for emotion. Go tighter when the subject gets
  personal.
- **Voiceover over B-roll.** In H3: `(S1) says in an off-screen voiceover: <d>...</d> while her
  lips remain completely closed` — or keep her out of the shot entirely. This turns one line into
  an illustrated line.
- **Observational B-roll.** Locked or slowly tracking, the subject not acknowledging the camera,
  real speed, real small actions. Long lens: `long lens, compressed background, the subject
  unaware of the camera`.
- **Nature doc:** long lens, the animal in its world, low angle at its eye level, patience —
  held singles of 6–8 s, a narrator `(N1)` (warm, curious, quiet — `NOT a parody of a nature
  narrator`).
- **Lower thirds in post**, never in the prompt: a second `drawtext` (name + role) over the
  first interview shot — set `TITLE`/`SUB` to the name and role with `TITLE_Y=0.78` on that generation.

## Mockumentary variant (The Office register)

Same interview grammar, played for comedy: the **talking-head confession straight into the lens**,
the cut to the **awkward look to camera** after something embarrassing, slow push-ins on the wrong
moment, documentary B-roll that catches what the subject denies. Cut like `comedy.md`, frame like
this file.

## Performance & voice

Voice core: natural, unpolished, thinking while speaking (`small hesitations, a restart in the
middle of the sentence`). Arc: GUARDED → ENGAGED → PERSONAL → REFLECTIVE. Anti-targets: `NOT an
actor, NOT scripted-sounding, NOT a news reader`.

## Sound

Interview: clean, close, a soft room tone. B-roll: rich natural sync sound (tools, wind, the
market) underneath the VO, ducked. Nature: the animal's real sounds, close.

## Music (ACE-Step)

```
tags: minimal documentary underscore, soft felt piano, ambient electric guitar swells, subtle pulse, warm, reflective, unobtrusive
lyrics: [instrumental]   bpm: 80   key: E major
```
`MUSIC_VOL=0.22`, `DUCK_RATIO=10` — the voice is the content.

## Finishing (`assemble.sh`)

```bash
W=1920; H=1080; GRADE=doc; LETTERBOX=0
TAILS=("" "" "" "" "black:2.0")
# lower third over the first interview line (gen 1, after its cut):
TITLE='MARIA COSTA'; SUB='Beekeeper, 31 years'
TITLE_FONT=/usr/share/fonts/opentype/urw-base35/NimbusSans-Bold.otf
SUB_FONT=/usr/share/fonts/opentype/urw-base35/NimbusSans-Regular.otf
TITLE_SIZE=52; SUB_SIZE=38; TITLE_COLOR=0xFFFFFF; BORDER=0; TITLE_Y=0.76
TITLE_GEN=0; TITLE_START=<cut + 0.5>; TITLE_END=<cut + 4.0>; TITLE_FADE=0.3
MUSIC_VOL=0.22; DUCK_RATIO=10
```
For a lower third on the left instead of centred, set `TITLE_X='w*0.08'`.

## Traps & constraints

- The subject stares into the lens → `she looks at the interviewer off-screen left, never into the
  lens` (unless mockumentary).
- B-roll gains extra people performing for camera → `observational: nobody looks at the camera`.
- VO generations move the lips → `while her lips remain completely closed` after every `<d>` block,
  or keep her face out of B-roll.
