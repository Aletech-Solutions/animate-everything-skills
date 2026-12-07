# Block Format: Production Prompts for Local H3 Renders

This is the plain-English, block-structured prompt the user writes for local Ref2VA / I2VA /
T2VA renders (the `minimax-h3-video` skill, scene-studio). It does not use the official
rewrite fields from `base-en.txt` / `ref-en.txt`. Each block is a capitalised header on its own
line, followed by prose. H3 reads the prompt as a **specification of change over time**, not as
a scene description, so every block either pins something down or names a failure to avoid.

## Block order

```
REFERENCES   -> what each attached image/audio IS and how strictly to keep it
SPEAKERS     -> who makes vocal sound: stable IDs, voice, language, emotional arc, on/off screen
SCENE        -> where, light, entity count, style + emotional register
STORY        -> (0 cuts)  or  STORY AND SHOTS (N seconds, K cuts): the timed beats + dialogue
DIRECTION    -> camera behaviour per shot, what carries the emotion, tempo, NO slow motion
AUDIO        -> dialogue / physical SFX / ambience / music, bound to shots and events
CONSTRAINTS  -> hard rules: identity matches, counts, forbidden things, dialogue lock, cuts
```

Drop a block only when it has nothing to say. SPEAKERS stays even in a silent clip, as
"No one speaks in this clip. No dialogue, no vocal sounds." Budget: the whole prompt should be
about 7,000 characters or less. Trim adjectives before you cut rules.

---

## REFERENCES

One paragraph per attached asset, numbered in the same order as the workflow inputs
(`Image N` = `ref_image_{N-1}`). Every reference gets a **name in CAPITALS**, a **retention
level**, and the **features to keep**. Then say what may still change.

Template:
```
Image N defines the <NAME> — <retention>: <what exactly is kept, listed concretely>.
<What is allowed to differ, e.g. "The camera angle may differ from this image.">
```

Retention levels:

| level | use for | phrasing |
|---|---|---|
| `fully_preserved` | characters, key locations, props that must match | "exactly as shown — its facade, windows, entrance..., with its lighting and time of day" |
| `partially_preserved` | keep identity, change state | "her face and hair are kept; she now wears the torn coat" |
| `reference` | style, mood, staging, voiceprint | "use ONLY the colour palette and line style" |
| environment only | a location image that has people in it | "Image 3 = environment only, the people of Image 3 never appear in any form" |
| voice only | a character whose image is attached but who must stay off screen | "VOICE IDENTITY REFERENCE ONLY: exists ONLY as the voice and never appears visually in any form" (a loaded reference wants to be used, so say it again in CONSTRAINTS) |

Rules:
- Name the parts you need kept. "The building exactly as shown" is weaker than "its facade,
  windows, entrance, and surroundings".
- Keep or release lighting and time of day on purpose. If they are kept, the reference image's
  look carries into the shot.
- Release the camera explicitly ("The camera angle may differ from this image."). Otherwise H3
  tends to reproduce the reference framing.
- Later blocks use the same names ("the TAIKA FARM from Image 1"). Never introduce a new alias.

Audio references (voice lock, the strongest one available):
```
Audio 1 defines KANRO's voice — reference: use ONLY the vocal identity from this sample —
timbre, pitch range, vocal character. Do NOT copy the sample's words, delivery, or pacing.
The words spoken in the sample must not appear in the video.
```
Use `reference` to extract the voiceprint. `fully_copy` would paste the soundtrack in. The
word-exclusion line matters when a script line resembles the sample. The best sample is a clean,
calm 2–15 s line with no room noise.

---

## SPEAKERS (the voice block)

One entry per vocal source, each with a **stable ID**:
- `(S1)`, `(S2)` ... are on-screen speakers. `(N1)` is a narrator or off-screen voice.
  `(S1,S2)` is a group speaking together.
- An ID never changes inside a clip, and it should stay the same across a series.
- Characters who never vocalise get no ID. Say they are silent ("Fisker does not speak — only a
  small yelp").

Each entry contains, in this order:
1. **ID + role + name**: `(N1) is the NARRATOR — MESTRE KANRO`.
2. **Presence**: "heard only as a voice" / "on screen, in the close-ups".
3. **Voice core**: either a MiniMax system voice ID (`voice: Portuguese_HumorousElder (system
   voice ID)`, format `<Language>_<Preset>`) **or** a fixed descriptive core ("young male voice, a
   bit worn, slightly nasal"). Copy that core **verbatim in every clip**, because consistency
   lives in exact wording. Don't switch from a descriptive core to a preset partway through a
   series, or the voice will audibly change. (Soul Cleaners trialled presets and reverted for
   this reason.)
4. **Why it matters to them** (motivation for the performance): "He KNEW the Taika family —
   this is personal."
5. **Emotional arc, one numbered step per line of dialogue**. Name the emotion in CAPITALS,
   then give physical vocal cues tied to *specific words*: "it catches on 'o Fujiro', breaks a
   little on 'a filha', 'foram assassinados' comes out low and bitter, through a tight throat".
   Usable cues include breath, catch, break, crack, whisper, tight throat, frown in the voice,
   hesitation, slow, clipped, and stretched vowels.
6. **Anti-targets**: what the voice must NOT sound like ("NOT a documentary narrator, NOT
   neutral, NOT a news reader") followed by a one-line positive image ("a tired old man saying
   something that hurts"). Without this, narration drifts to a flat announcer read.
7. **Language + screen rule**: "He speaks in Portuguese and NEVER appears on screen."

For a silent clip, write `No one speaks in this clip. No dialogue, no vocal sounds.` Then name
any vocal sounds that are allowed (breath, a laugh).

---

## SCENE

Give the locations and the time and light, then the **entity count** ("NO people anywhere on
screen", "EXACTLY TWO people"). Add the style authority and the register:
"Cinematic anime rendering consistent with the references, register: grief turning into dread."
For a montage, say so and say what drives it ("shown as a briefing montage while Kanro's voice
explains them").

---

## STORY (0 cuts) / STORY AND SHOTS (N seconds, K cuts)

- The header carries the duration and the cut count: `STORY AND SHOTS (9 seconds, two cuts)`.
  K cuts make K+1 shots.
- The first shot is `Opening shot (00:00.000):`. Later shots are
  `[Shot 2] At 00:04.500, cut to ...`. Timestamps use `00:SS.mmm`, strictly increasing and
  before the end of the clip.
- Each shot gives the subject by its REFERENCES name and image number, the framing, **one**
  camera behaviour, what moves (wind, grass, light), then the line:
  delivery cue, `(ID):` and a newline, followed by `<d>[Language] verbatim words</d>`.
- Delivery goes **outside** `<d>`. Inside it are only the language tag and the exact words.
  Never translate or correct them. Write pauses into the text ("Foi lá que o Fujiro... e a
  filha..."). Stretched vowels slow the voice down.
- Aim for about 10 words per line and one line per shot. Put cuts *between* lines, never in the
  middle of one. Put a breath or beat before a line ("A breath out — then the voice, uneasy, (N1):").
- End on a hold: "Hold the dark doorway as the clip ends."
- On-screen speaker: add "her lips close" after each line. Narrator: no mouth on screen at all.

---

## DIRECTION

Restate the shot plan in one sentence per shot, giving the image, the camera, and the emotion
under it. Then name **what carries the feeling** ("The images never dramatize; the emotion lives
in the narration"). Use one camera behaviour per shot. From most to least reliable: locked, slow
push-in, lateral track at walking pace, backward track, slow drift. Never use orbits or handheld
shake. Say which elements move at real speed, and end with `NO slow motion.`

---

## AUDIO

Separate the four layers: **dialogue / physical SFX / ambience / music**. List them shot by shot
and bind each to a visible event ("the tiny electric tick of the window light dying"). Subtraction
is useful too: "and no insects", "oddly muted", "thinning toward silence". For narration, cover:
- continuity across cuts ("continuous across the cuts")
- the mix ("close and dry in the mix")
- the audible performance details you asked for in SPEAKERS, repeated here so they surface
  ("the catch in his throat on 'o Fujiro'... the whisper at the end all audible")

Close with explicit decisions: `No music. No other dialogue.`

---

## CONSTRAINTS

Hard rules, each naming a failure mode:
- Identity: "The farm matches Image 1 and the building matches Image 2 exactly."
- Counts and attractors: "NO people, NO figures, NO silhouettes anywhere — not in the windows,
  the doorway, the fields, or the shadows." Dark doorways, windows, voids and crowds in the
  background are where H3 invents extra figures.
- Bounded strangeness: "Nothing supernatural is shown directly: the only strange events are..."
- Off-screen speaker: "The narrator never appears; no mouth on screen."
- **Dialogue lock**: "Only (N1) speaks, exactly these words, in Portuguese, verbatim, with the
  written pauses, using the Portuguese_HumorousElder voice, continuous across the cuts."
- **Performance lock**: "The narration is emotional — if it sounds flat, neutral, or like a
  documentary or news narrator, it is WRONG."
- Text: "No readable text anywhere, including signs on the building."
- Edit: "Exactly two cuts." / "One continuous shot, no cuts, locked camera."
- Close: "NO slow motion. No subtitles, no morphing, anime style throughout."

---

## Canonical example (9 s, two references, voice-only narrator, two cuts)

Approved by the user as a good prompt. Use it as the model for montage and narration clips.

```
REFERENCES
Image 1 defines the TAIKA FARM — fully_preserved: the farm exactly as
shown — its farmhouse, fields, fences, trees, and surroundings, with
its lighting and time of day. The camera angle may differ from this
image.

Image 2 defines the STRANGE BUILDING — fully_preserved: the building
exactly as shown — its facade, windows, entrance, and surroundings,
with its lighting and time of day. The camera angle may differ from
this image.

SPEAKERS
(N1) is the NARRATOR — MESTRE KANRO, heard only as a voice: voice:
Portuguese_HumorousElder (system voice ID). He KNEW the Taika family —
this is personal. Emotional arc across the three lines:
1. GRIEF held back: on the farm, his voice is heavy and tight, it
catches on "o Fujiro", breaks a little on "a filha", and "foram
assassinados" comes out low and bitter, through a tight throat.
2. UNEASE: on the building, a frown in the voice, the hesitation of
an old professional who does not like what he cannot explain.
3. DREAD: the last line almost whispered, slow, the voice of a man
who has seen many bad things and is afraid of this one.
NOT a documentary narrator, NOT neutral, NOT a news reader — a tired
old man saying something that hurts. He speaks in Portuguese and
NEVER appears on screen.

SCENE
Two locations, shown as a briefing montage while Kanro's voice
explains them: the Taika farm, then the strange building. NO people
anywhere on screen. Cinematic anime rendering consistent with the
references, register: grief turning into dread.

STORY AND SHOTS (9 seconds, two cuts)

Opening shot (00:00.000): the TAIKA FARM from Image 1 — a wide shot,
the camera drifting in very slowly toward the farmhouse. Everything
is still and empty: the tall grass moving in a light wind, the
farmhouse windows dark, no animals, no people. Over the image, the
narration, heavy and held back, (N1):
<d>[Portuguese] A primeira foto é da Fazenda dos Taika... Foi lá que
o Fujiro... e a filha... foram assassinados.</d>

[Shot 2] At 00:04.500, cut to the STRANGE BUILDING from Image 2 — a
wide shot from street level looking up at the facade, the camera
locked. The building stands quiet and ordinary at first glance; its
windows dark and blank. A breath out — then the voice, uneasy, (N1):
<d>[Portuguese] Já a segunda... eu não sei dizer. Cinco pessoas já
desapareceram lá.</d>

[Shot 3] At 00:07.500, cut to a closer shot of the building's
ENTRANCE: the doorway dark and empty, the shadow inside too deep for
the daylight around it. One light in a window above flickers once
and goes out. Over the image, almost a whisper, (N1):
<d>[Portuguese] Tem algo muito bizarro acontecendo.</d>
Hold the dark doorway as the clip ends.

DIRECTION
Three shots, two cuts — a briefing montage where the voice carries
the feeling and the images stay quiet. Shot 1 is the farm with a very
slow push-in, still and empty, under a voice holding back grief.
Shot 2 is the building locked and ordinary, under a voice that does
not like what it cannot explain. Shot 3 is the one hint that
something is wrong — the too-dark doorway and the dying window light
— under a near-whisper. The images never dramatize; the emotion lives
in the narration. The slow push-in is the only camera move, slow
camera only — wind, grass, and light move at real speed. NO slow
motion.

AUDIO
Shot 1: wind through tall grass, the creak of a fence, distant birds
— and no insects. Shot 2: faint distant city ambience around the
building, oddly muted. Shot 3: the ambience thinning toward silence,
the tiny electric tick of the window light dying. Kanro's narration
over all three shots, continuous across the cuts, close and dry in
the mix — the catch in his throat on "o Fujiro", the small break on
"a filha", his breath out before the second line, the whisper at the
end all audible. No music. No other dialogue.

CONSTRAINTS
The farm matches Image 1 and the building matches Image 2 exactly.
NO people, NO figures, NO silhouettes anywhere — not in the windows,
the doorway, the fields, or the shadows; no animals. Nothing
supernatural is shown directly: the only strange events are the
too-dark doorway and the window light going out. The narrator never
appears; no mouth on screen. Only (N1) speaks, exactly these words,
in Portuguese, verbatim, with the written pauses, using the
Portuguese_HumorousElder voice, continuous across the cuts. The
narration is emotional — if it sounds flat, neutral, or like a
documentary or news narrator, it is WRONG. No readable text anywhere,
including signs on the building. Exactly two cuts. NO slow motion. No
subtitles, no morphing, anime style throughout.
```

Why it works:
- Each reference is named once, kept "exactly", and its camera is released. Every later block
  reuses the same names.
- The voice block has a preset voice ID, a motivation, a three-step arc mapped one-to-one onto
  the three lines, cues pinned to specific words, and anti-targets.
- Each shot has one camera behaviour. The cuts fall between lines, and a breath sits before
  line 2.
- The performance cues are repeated in AUDIO, which makes them audible, and again in
  CONSTRAINTS ("if it sounds flat... it is WRONG"), which makes the failure explicit.
- Strangeness is limited to two named events, and every place where an extra figure could
  appear (windows, doorway, fields, shadows) is closed off.

## Checklist before rendering

- [ ] The block order is REFERENCES -> SPEAKERS -> SCENE -> STORY -> DIRECTION -> AUDIO -> CONSTRAINTS.
- [ ] Every image has a NAME, a retention level, a concrete keep-list, and a camera-release line.
- [ ] Every vocal source has an ID, a verbatim voice core or preset, the language, and an on/off screen rule.
- [ ] The emotional arc has one step per line, with cues tied to actual words in the line.
- [ ] Shot count is cuts + 1, timestamps increase and fall before the end, and no cut lands mid-line.
- [ ] `<d>` holds only `[Language]` plus the verbatim words. Delivery sits outside.
- [ ] The four audio layers are stated, with music an explicit decision.
- [ ] CONSTRAINTS repeats identity, counts and attractors, the dialogue lock, the performance lock, text, cuts, and NO slow motion.
- [ ] The whole prompt is about 7,000 characters or less.
