# Fight LoRAs for MiniMax H3: what each does, presets, example prompts

Installed 2026-10-22 on the GPU box in `models/loras/H3/`. All are community LoRAs from Hugging Face,
about 155 MB each. Their keys (`diffusion_model.blocks.*`) match the turbo LoRA, and they load on the Q4_K GGUF
with no "lora key not loaded" warnings.

Setup used in every example below:

```bash
C=~/.agents/bin/comfy.py; W=~/.agents/skills/minimax-h3-video/workflows
P=~/.agents/skills/minimax-h3-video/scripts/fight_preset.py   # wraps `comfy.py run` with a LoRA preset
python3 $P --list                                            # presets, triggers and weights
```

`fight_preset.py PRESET WORKFLOW [comfy.py run args...]` fills the three `Fight LoRA N` slots (pass 1)
and the three `Fight LoRA N (pass 2)` slots, setting unused slots to weight 0 (off). A `--set` added
after the preset still overrides it, for example `--set "Fight LoRA 1.strength_model=0.8"`.

## The LoRAs

| file (`H3/…`) | source repo | trigger | what it changes | author weights |
|---|---|---|---|---|
| `H3_Combat_V2` | JOKER141/MiniMax-H3-Combat-Base-V2 | none = cleanest anatomy; `prfight2` = more aggressive; `prfight2, prfin1` = heavy stunt hits and finishers | general fight base: continuous motion chains, hit reactions, cumulative damage, missed strikes carrying momentum. Also adds body motion to dialogue scenes | 0.65 (stack) |
| `H3_Fight_Flow_V1` | JOKER141/H3-Fight-Flow-Fight-Interaction-LoRA | choose one: `Unarmed combat interaction.` / `Melee weapon interaction.` / `Gun-fu interaction.` | how 2+ fighters interact: initiation, response, contact, consequence, initiative shift. Fewer "attack, reset, attack" loops; opponents can leave and enter the exchange | 0.65 / 0.25 |
| `H3_Motion_Repair_V2` | JOKER141/MiniMax-H3-General-Motion-Continuity-Repair | `bunny_crisp_motion` (optional) | fixes broken transitions, slow-motion drift and lost prompt-following in hard motion | alone 0.9; with combat 0.5–0.7 / 0.2–0.3 |
| `H3_Weapon_Combat_V1` | JOKER141/MiniMax-H3-Weapon-Combat-LoRA | `BUNNY` | weapon trajectories, big swings, parry/deflect/slide, weapon kept between moves, circling and repositioning. Swords, sabers, spears, axes, hammers, shields, energy blades, mounted combat | 0.9 / 0.65. **Use alone**: it conflicts with Combat and Repair |
| `H3_GunFu` | JOKER141/MiniMaxH3-GunFu-Gunfight-LORA | `BUNNY` | firefights through John Wick close-quarters gun-fu: shots, strikes, throws and struggles for the gun in one chain | ranged: 0.9 (+Repair 0.5) / 0.65 (+0.25); gun-fu: +Combat 0.5 +Repair 0.3 |
| `H3_Superhuman_Combat` | JOKER141/H3-superhuman-combat-lora | none | superhuman force: build-up, release, impact, displacement, destruction. Sonic-boom dashes, shockwaves, aerial battles, wrecked surroundings | Combat 0.65 + Repair 0.35 + Superhuman 0.65 |
| `H3_Wushu_Action_v5` | Jojocodex/minimax-h3-wushu-action-lora (`old/`, trained on fl2va) | `wushu_action,` **must open the prompt** | kung fu punches and kicks, stances, staff/sword/spear forms, hip-shoulder rotation | 0.5 (author also adds a spatial-physics LoRA at 0.3; not installed) |
| `H3_KungFu_4500` | same repo | `kungfu combat` | wuxia duels, street kung fu, battle scenes (trained on other footage) | not given; preset uses 0.8 / 0.3 (untested) |

The authors also say:
- Combat V2: if a shot has both fighting and dialogue, finish the attack before the line, or the motion drops
  back to slow base-model motion. Order the prompt ACTION, then DIALOGUE.
- GunFu: name each opponent and who attacks whom. Name the gun and how it fires, never just "intense
  gunfight". Give the shot its sounds (shots, casings, impacts, pain, breathing).
- Weapon Combat: weapons can still deform or slip out of the grip, and crowded multi-fighter choreography can
  still fall apart. Keep it to two fighters and 3–5 beats per 5 s. It was also trained on execution and
  dismemberment moves, so say "no gore" in CONSTRAINTS if you don't want that.
- Motion LoRAs at high weight distort limbs in close-ups. Lower them for tight shots.

## Prompt rules for fights (all presets)

1. **Trigger words on the first line**, before the REFERENCES block.
2. **Write the chain of force, not a list of moves:** attack, then block or miss, then impact, then visible
   reaction (stagger, slide, fall), then the next attack *from that new position*.
3. **Say who hits whom.** Use `Fighter A` / `the thug` / `<Subject 2>` labels, never "they".
4. **3–5 beats per 5 s.** More than that blurs into noise at 480p.
5. **A stable or tracking camera.** Handheld shake plus fast action at 480p turns to mush. Use one push-in or
   whip on the key hit.
6. **AUDIO is part of the fight:** impacts, grunts, breathing, cloth, metal, footsteps on the surface. Say
   "No music" or name the score.
7. **CONSTRAINTS:** headcount, no on-screen text, and gore if it matters.

## Presets with example renders

Each example is a complete command. Swap `--random-seed` for `--set Seed.noise_seed=N` to repeat a take.
`_2ref` = Ref Image 1 + Ref Image 2 (two fighters, or a fighter plus an environment).

### `brawl`: unarmed street fight (the workflow default; verified 2026-10-22, 371 s, 864x480)

Combat V2 0.65/0.4 + Fight Flow 0.65/0.25 + Motion Repair V2 0.5/0.25

```bash
cat > fight.txt <<'EOF'
prfight2, Unarmed combat interaction.
REFERENCES
<Picture 1> defines Fighter A - fully_preserved: same face, hair, outfit and colours.
SCENE
A rain-soaked concrete parking garage at night, sodium lights, puddles on the floor. Medium-wide shot, camera at chest height.
STORY AND SHOTS
The shot begins with Fighter A squared up against a masked thug in a black hoodie. The thug throws a right hook; Fighter A slips under it, drives a short elbow into his ribs and the thug staggers sideways into a pillar. He rebounds with a front kick; Fighter A catches the leg, sweeps the standing foot and the thug crashes onto his back, spraying water. The video ends with Fighter A stepping back into guard, breathing hard.
DIRECTION
Every strike lands with visible weight and a clear reaction; no move resets to a neutral pose. Camera follows the exchange, short push-in on the takedown.
AUDIO
Heavy breathing, cloth snaps, dull body impacts, a grunt on the elbow, a wet slam on the takedown, rain dripping and a distant engine hum. No music.
CONSTRAINTS
Two people only. No on-screen text. No weapons.
EOF
python3 $P brawl $W/r2v_gguf_turbo_fight.api.json --set "Ref Image 1.image=@./fighter.png" \
  --set Prompt.value="$(cat fight.txt)" --set Duration.value=5 --random-seed --out ./h3 --timeout 3600
```

Result: the reference's face and red coat held. Hook, slip, elbow, caught kick, sweep and takedown played in
order, the fight ended in guard, and the audio had impacts and breathing.

### `finisher`: brawl that ends in a knockout

Same stack as `brawl`, with `prfight2, prfin1` for heavier stunt impacts.

```text
prfight2, prfin1, Unarmed combat interaction.
REFERENCES
<Picture 1> defines Fighter A - fully_preserved. <Picture 2> defines the bouncer - fully_preserved.
SCENE
Narrow neon-lit back alley behind a nightclub, wet asphalt, steam from a vent. Full-body shot, camera tracking sideways.
STORY AND SHOTS
The bouncer charges and swings a wide haymaker; Fighter A ducks, the fist hits the brick wall and the bouncer howls. Fighter A drives two body shots, he folds forward, and she finishes with a spinning back elbow to the jaw. He spins half around and drops face-first onto the asphalt, sliding to a stop against trash bags. The video ends on Fighter A shaking out her hand.
AUDIO
Knuckles cracking on brick, two thick body thuds, a sharp crack on the elbow, the heavy slap of a body on wet ground, muffled club bass through the wall. No music.
CONSTRAINTS
Two people only. No blood. No on-screen text.
```

```bash
python3 $P finisher $W/r2v_gguf_turbo_fight_2ref.api.json --set "Ref Image 1.image=@./a.png" \
  --set "Ref Image 2.image=@./bouncer.png" --set Prompt.value="$(cat fight.txt)" --random-seed --out ./h3 --timeout 3600
```

### `swords`: Weapon Combat alone (sword, spear, axe, shield, energy blade)

Weapon Combat V1 0.9/0.65; the other slots are off.

```text
BUNNY,
REFERENCES
<Picture 1> defines the Knight - fully_preserved: armour, cape, longsword.
<Picture 2> defines the Ronin - fully_preserved: kimono, straw hat, katana.
SCENE
A ruined stone courtyard at dusk, fallen pillars, dust in low orange light. Wide shot, camera circling slowly.
STORY AND SHOTS
The Ronin opens with a fast diagonal cut; the Knight parries high, the blades slide and spark, and the Knight is pushed back two steps. The Knight answers with a heavy overhead swing; the Ronin sidesteps, the longsword bites into a pillar and chips stone. The Ronin circles to the Knight's open side and slashes; the Knight spins and blocks with the flat of the blade, and both fighters separate, swords raised. The video ends with them circling each other.
DIRECTION
Weapons stay in hand and keep their shape through every move; each block changes both fighters' positions.
AUDIO
Ringing steel on every clash, a scrape as the blades slide, chipped stone falling, boots on gravel, heavy breathing. No music.
CONSTRAINTS
Two fighters only. No blood, no gore. No on-screen text.
```

```bash
python3 $P swords $W/r2v_gguf_turbo_fight_2ref.api.json --set "Ref Image 1.image=@./knight.png" \
  --set "Ref Image 2.image=@./ronin.png" --set Prompt.value="$(cat fight.txt)" --random-seed --out ./h3 --timeout 3600
```

Use `melee` (Combat V2 + Fight Flow with `Melee weapon interaction.`) for weapon fights between more
people or fights that switch to fists. Weapon Combat alone is better at keeping blade lines and parries clean.

### `gunfight`: ranged firefight

GunFu 0.9/0.65 + Motion Repair V2 0.5/0.25

```text
BUNNY,
REFERENCES
<Picture 1> defines the Agent - fully_preserved: black suit, white shirt, short hair.
SCENE
An empty office floor at night, rows of desks, glass partitions, city lights through the windows. Medium shot from behind a desk, camera at hip height.
STORY AND SHOTS
The Agent crouches behind a desk with a compact pistol. Two gunmen in tactical vests advance down the aisle firing rifles; bullets shatter the glass partition above the Agent. She rises, fires three aimed shots and the first gunman drops behind a desk. The second gunman ducks, she slides along the floor to the next desk, empties the magazine, drops it and slaps in a fresh one. The video ends with her peeking over the desk, pistol up.
AUDIO
Sharp pistol cracks, rifle bursts, glass exploding, brass casings bouncing on the floor, the click of the magazine release and the slap of a new magazine, her controlled breathing. No music.
CONSTRAINTS
Three people. No on-screen text. No blood.
```

```bash
python3 $P gunfight $W/r2v_gguf_turbo_fight.api.json --set "Ref Image 1.image=@./agent.png" \
  --set Prompt.value="$(cat fight.txt)" --random-seed --out ./h3 --timeout 3600
```

### `gunfu`: John Wick close-quarters gun-fu

GunFu 0.9/0.65 + Combat V2 0.5/0 + Motion Repair V2 0.3/0.25

```text
BUNNY, Gun-fu interaction.
REFERENCES
<Picture 1> defines the Hitman - fully_preserved: dark three-piece suit, beard, pistol.
SCENE
A crowded hotel kitchen, steel counters, hanging pans, steam. Medium shot, camera following at shoulder height.
STORY AND SHOTS
Thug 1 lunges from the left and grabs the Hitman's gun arm; the Hitman twists the wrist, the pistol swings in and fires point-blank into Thug 1's vest, and Thug 1 falls back against a counter. Thug 2 swings a cleaver; the Hitman blocks the forearm with his free hand, hip-throws him over the counter and fires twice down at him. The video ends with the Hitman turning toward the door, pistol raised.
AUDIO
Close, deafening pistol shots, the cleaver clanging on steel, pans crashing, a body slamming onto the counter, grunts and fast breathing. No music.
CONSTRAINTS
Three people. No blood. No on-screen text.
```

```bash
python3 $P gunfu $W/r2v_gguf_turbo_fight.api.json --set "Ref Image 1.image=@./hitman.png" \
  --set Prompt.value="$(cat fight.txt)" --random-seed --out ./h3 --timeout 3600
```

### `superhuman`: anime/superhero power fight

Combat V2 0.65/0.4 + Superhuman 0.65/0.3 + Motion Repair V2 0.35/0.25

```text
prfight2,
REFERENCES
<Picture 1> defines Hero A - fully_preserved. <Picture 2> defines the Rival - fully_preserved.
SCENE
A rocky canyon under a stormy sky. Wide shot, camera low to the ground.
STORY AND SHOTS
Hero A crouches, the ground cracks under her feet, and she launches forward in a burst that throws up a ring of dust. Her punch meets the Rival's crossed forearms and a shockwave flattens the dust in a circle; the Rival is driven back, his feet ploughing two trenches in the rock. He kicks off a boulder, shattering it, and smashes down from above; Hero A blocks and the ground under her caves into a crater. The video ends with both pushing against each other in the crater, sparks of debris floating.
DIRECTION
Every burst of speed has a cost: the ground breaks, the air ripples, bodies are pushed back.
AUDIO
A sonic boom on the launch, a deep concussive thump on each impact, rock cracking and falling, wind howling. An epic orchestral hit under the final clash.
CONSTRAINTS
Two people. No on-screen text.
```

```bash
python3 $P superhuman $W/r2v_gguf_turbo_fight_2ref.api.json --set "Ref Image 1.image=@./hero.png" \
  --set "Ref Image 2.image=@./rival.png" --set Prompt.value="$(cat fight.txt)" --random-seed --out ./h3 --timeout 3600
```

### `wushu`: kung fu forms and sparring

Wushu Action v5 0.5/0.25. The trigger must be the very first word.

```text
wushu_action, a martial artist performing a rapid combination of punches and kicks with explosive force, powerful hip rotation and weight transfer, low bow stance, then a spinning kick with a balanced landing.
REFERENCES
<Picture 1> defines the Martial Artist - fully_preserved: face, hair, white training uniform.
SCENE
A temple courtyard at morning, stone floor, incense smoke. Full-body shot, stable camera.
STORY AND SHOTS
The martial artist opens in a horse stance, fires three straight punches, steps into a low bow stance with a palm strike, then turns into a spinning hook kick and lands in guard. The video ends on a slow exhale.
AUDIO
Sharp sleeve snaps on each punch, a stamp on the stance change, a whoosh on the kick, birds and a distant gong. No music.
CONSTRAINTS
One person. No on-screen text.
```

```bash
python3 $P wushu $W/r2v_gguf_turbo_fight.api.json --set "Ref Image 1.image=@./monk.png" \
  --set Prompt.value="$(cat fight.txt)" --random-seed --out ./h3 --timeout 3600
```

The author's suggested short prompts also work as the first line: `wushu_action, two martial artists in close
combat, blocking and countering, realistic impact and recoil, training studio, full-body shot`,
`wushu_action, a martial artist with a staff performing spinning and striking techniques, explosive power,
warehouse setting, dynamic angle`.

### `kungfu`: cinematic wuxia duels (second kung fu LoRA)

KungFu 4500 at 0.8/0.3. The weights are my guess; the model card doesn't give any.

```text
kungfu combat, ancient Chinese wuxia style, two warriors in traditional robes, flying kicks and sword clashes, bamboo forest, misty atmosphere, slow motion impact, cinematic composition.
REFERENCES
<Picture 1> defines the Swordswoman - fully_preserved. <Picture 2> defines the Masked Assassin - fully_preserved.
STORY AND SHOTS
The Assassin drops from the bamboo tops with a downward thrust; the Swordswoman deflects it and the blades screech. She springs off a bamboo trunk into a flying kick that throws him through the stalks. The video ends with leaves falling between them.
AUDIO
Bamboo creaking and snapping, ringing blades, robes whipping, wind in the leaves. A low guqin note at the end.
CONSTRAINTS
Two people. No on-screen text.
```

```bash
python3 $P kungfu $W/r2v_gguf_turbo_fight_2ref.api.json --set "Ref Image 1.image=@./swords.png" \
  --set "Ref Image 2.image=@./assassin.png" --set Prompt.value="$(cat fight.txt)" --random-seed --out ./h3 --timeout 3600
```

## Mixing your own stack

- Up to three LoRAs per pass. Pass 2 weights are about 40–60% of pass 1 (Fight Flow and Repair: 0.25).
- Don't stack Weapon Combat with Combat V2 or Motion Repair; the author found they conflict.
- Too stiff? Raise Motion Repair in pass 1 (up to 0.7). Too chaotic? Lower the combat LoRA in pass 1 and
  keep pass 2 low.
- `Extend Sigmas.steps` (default 3) adds sampling steps between sigma 0.65 and 0.28, where most of the motion
  forms. Lowering it makes renders cheaper but hasn't been tested.

## In the ComfyUI UI

Use the workflow **"MiniMax H3 - Ref2V Fight (Q4_K turbo)"**. Double-click **Processing**: the red group
holds the pass 1 row and the pass 2 row of LoRA loaders. Change `lora_name` and `strength_model` to match
a preset from the table above. The outer graph has a note that lists the same presets.
