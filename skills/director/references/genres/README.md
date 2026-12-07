# Genre playbooks — direct the episode in its genre

The pipeline (sheets → cut plan → multi-cut prompts → render → music → assembly) never changes.
**The genre changes every decision inside it**: how many cuts a generation holds, which cut types
it is allowed, where the face sits, what the light does, how the voice performs, what the music
is, what the grade and the title look like, and which of the house rules it bends. A horror
episode directed with vlog defaults is a vlog with a monster in it.

So the first directing act is to **pick the genre profile**, then write `DESIGN.md` from it.

## Index

| genre | file | the promise in one line | aspect default |
|---|---|---|---|
| Vlog / maker / explainer (house default) | `vlog-maker.md` | a person you like shows you something they made | 9:16 |
| Comedy / sketch / sitcom | `comedy.md` | setup, timing, the reaction that sells the joke | 9:16 or 16:9 |
| Horror | `horror.md` | what you cannot see yet is worse than what you can | 16:9 (9:16 ok) |
| Thriller / suspense / heist | `thriller.md` | the audience knows the clock is running | 16:9 |
| Action / fight / chase | `action.md` | clear geography, impact, momentum across cuts | 16:9 |
| Drama | `drama.md` | the pause after the line is the scene | 16:9 |
| Romance | `romance.md` | two people, the distance between them shrinking | 16:9 or 9:16 |
| Sci-fi | `sci-fi.md` | scale and wonder, the human small against the system | 16:9 |
| Fantasy / epic / fairy tale | `fantasy.md` | a world with rules, revealed in layers | 16:9 |
| Documentary / nature / mockumentary | `documentary.md` | it is real, and someone is telling you why it matters | 16:9 or 9:16 |
| Noir / mystery / detective | `noir.md` | the shadow knows more than the detective | 16:9 |
| Anime / shonen / slice of life | `anime.md` | stillness, then the frame explodes | 16:9 or 9:16 |
| Music video | `music-video.md` | the cut is the beat | 9:16 or 16:9 |
| Commercial / product spot | `commercial.md` | one product, one feeling, one line, a logo-free end card | 9:16 or 16:9 |
| Kids / cartoon | `kids.md` | big, clear, warm, and every gag is readable | 16:9 or 9:16 |
| Western | `western.md` | the land is a character; the standoff is a held breath | 16:9 |

Read **only** the file for the genre(s) requested — each is self-contained.

## What a genre profile sets

Every playbook is written against the same twelve knobs. When the user asks for a genre that is
not listed (heist-comedy, cosmic horror, cooking show, sports highlight, true crime, period
piece…), build a profile by answering these twelve, in this order, from what that genre's films
actually do. Then write it into `DESIGN.md` under `## Genre profile`.

1. **Promise** — the one feeling the audience came for. Every cut must serve it.
2. **Structure** — the beat shape across 3–5 generations (hook → build → turn → payoff, or the
   genre's own shape: scare cycle, set-piece escalation, reveal ladder).
3. **Cut grammar** — cuts per generation, average shot length (ASL), the cut types it *favours*
   and the ones it *forbids* (from `references/cuts-and-composition.md`).
4. **Framing** — where the face sits, how tight, how much negative space, lens feel (wide-angle
   distortion vs long-lens compression — say "long lens, compressed background" or "wide lens,
   close to the subject" in the prompt).
5. **Camera** — which rungs of the reliability ladder (locked / push-in / lateral track / backward
   track / drift) and what each one means in this genre.
6. **Light & colour** — the motivated source, its quality (hard/soft), contrast ratio, palette in
   the prompt; the matching `GRADE` preset from `scripts/grades.sh` for assembly.
7. **Performance & voice** — the voice core template, the emotional arc, the anti-targets.
8. **Dialogue rule** — how the house *cut-to-face* rule applies: keep, bend, or invert.
9. **Sound** — the `AUDIO` block's ambience, the key sound effects, the use of silence.
10. **Music** — the ACE-Step tags, bpm, key, structure, and the duck settings.
11. **Finishing** — `assemble.sh` values: `GRADE`, `LETTERBOX`, `TAILS`, the title card (font,
    colour, size, position, which generation, when), `W`/`H`.
12. **Traps** — what H3 gets wrong in this genre and the `CONSTRAINTS` lines that close it.

## Blending genres

Most requests are blends ("horror-comedy", "sci-fi romance", "action anime"). Do not average
them — assign layers:

- The **primary** genre owns **structure, cut grammar and the dialogue rule** — it decides how
  the episode is cut.
- The **secondary** genre owns **texture**: light, grade, music, title, sound palette.
- Where they collide, the primary wins inside a generation and the secondary wins at the joins.
  A horror-comedy cuts like comedy (setup → beat → reaction) but every *other* generation is lit
  and scored like horror, and the scare lands on the cut where the punchline would.
- A deliberate **genre switch** mid-episode (the cosy vlog that turns into horror) is a
  new-location break (`CHAIN_FROM` = 0 for that generation in `render.sh`, with its own
  environment sheet in `ENVS`): do not chain the continuity frame across the switch, change the
  grade in post by splitting the assembly (two `GRADE` passes), and make the switch on a cut —
  never inside a shot.

## Genre vs style — keep them apart

**Genre** is how the story is told (cuts, timing, performance, sound). **Style** is how the frame
is drawn (anime, photoreal, claymation, watercolour, 3D cartoon, live-action film stock). They
are independent: anime horror, photoreal comedy, claymation noir. Style lives in the character
and environment sheets (krea2 style LoRA) and in one `CONSTRAINTS` line (`anime style
throughout`); genre lives in everything else. Never let a genre playbook change the style line,
and never let the style decide the cut grammar.

## Aspect and platform

- **9:16** (Shorts/TikTok/Reels): stack the frame vertically — ground, subject, sky; faces fill
  more of the frame; letterbox is never used; hook in the first 1.5 s.
- **16:9**: genres that live on landscape and geography (western, action, epic, sci-fi) use it;
  `LETTERBOX=1` turns it into a 2.39:1 "film" frame in post — compose with the top and bottom
  12.8% expendable (`keep heads and key action inside the middle three quarters of the frame
  height` in `DIRECTION`).
- If the user names a platform, the platform decides the aspect; the genre adapts.
