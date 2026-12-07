#!/usr/bin/env bash
# Director render template — one H3 Ref2VA generation per pass, sequential.
# A generation is ONE render that may contain several cuts (K cuts -> K+1 shots),
# so prompt files p1..pN describe whole generations, not single shots.
#
# References per generation — ONE background reference only:
#   establishing generation (first time the location is seen):
#     Image 1 = character sheet, Image 2 = prop sheet, Image 3 = environment sheet
#   every chained generation (carries the last frame of the previous one):
#     Image 1 = character sheet, Image 2 = prop sheet, Image 3 = continuity frame
#     The environment sheet is NOT loaded as an image there: the continuity frame already IS the
#     background. The environment lives in the prompt as a concept at reference strength, written
#     from what the last frame actually shows. Loading both makes the location jump between
#     generations. Full rule: references/continuity-last-frame.md.
#   Two-hander (Image 2 = second character) that still needs a prop sheet: set PROP below and
#   chained generations use the 4-ref workflow (Image 3 = prop, Image 4 = continuity frame).
#   The environment sheet never goes into a chained generation, in any slot.
#
# Duration grid: the node snaps to 17k+5 frames at 24 fps (5, 5.7, 6.4, 7.1, 7.8,
# 8.5, 9.2, 9.9, 10.6, 11.3, 12 s ...), min 5, trained range 5-15. Beat budget:
# 1-2 s silent, 2.5-4 s per spoken line. 1 cut -> 5-6 s, 2 cuts -> 7-9, 3 cuts -> 10-12.
#
# Usage: edit the block below, then run. ~17-20 min per 0.9 MP generation; run in background.
set -u
C=~/.agents/bin/comfy.py
B="$(pwd)"                                   # project dir (refs/, prompts/, shots/)
W_ENV=~/.agents/skills/director/workflows/r2v_gguf_turbo_3ref.api.json
W_CHAIN=~/.agents/skills/director/workflows/r2v_gguf_turbo_3ref_continuity.api.json
W_CHAIN4=~/.agents/skills/director/workflows/r2v_gguf_turbo_4ref_continuity.api.json
CH=$B/refs/char_host.png
BD=$B/refs/board_deck.png
SC=$B/refs/scene_field.jpg
GENS=(10 9 12 6 6)                           # one duration per generation, seconds
CUTS=(2 2 3 1 1)                             # cuts per generation (must match the prompt header)
CUTTIMES=("4.5 8.0" "3.0 6.5" "4.0 7.0 10.5" "" "3.5")   # cut timestamps per generation, seconds
MP=0.4                                       # 0.4 = previz; 0.9 = locked final
# Aspect from the genre profile / platform: "9:16 (Portrait Widescreen)" for Shorts/TikTok,
# "16:9 (Widescreen)" for cinematic genres (letterbox in assemble.sh). Other ratios exist
# (1:1, 4:3 ...) — copy the exact option string from the node before using one.
ASPECT="9:16 (Portrait Widescreen)"
# Image 2 is the prop sheet by default; for a two-character genre (romance, drama, thriller OTS)
# point BD at the second character's sheet and move the prop into the prompt.
# Chaining, per generation: 0 = no chain (establishing generation, or a deliberately new place /
# a genre switch: environment sheet, no continuity frame); j = chain from the LAST frame of
# generation j. Default is the previous generation; cross-cutting two lines of action (thriller,
# action, western standoff) chains each generation from the last one in ITS OWN line, e.g. A B A B:
# CHAIN_FROM=(0 0 1 2 3).
CHAIN_FROM=(0 1 2 3 4)
# Environment sheet per generation, used only where CHAIN_FROM is 0 (one per location/line of action).
ENVS=("$SC" "$SC" "$SC" "$SC" "$SC")

# Optional: a separate prop sheet for chained generations when Image 2 is a SECOND CHARACTER
# (two-hander genres). Set it and chained generations use the 4-ref workflow:
# Image 1 = character A, Image 2 = character B, Image 3 = prop sheet, Image 4 = continuity frame.
PROP=""
# Where to grab the continuity frame, seconds before the end of the source generation (per
# generation, default 0 = the true last frame). Use 0.3-1.0 when the last frame is weak: motion
# blur, a blink, a hand over the face, a fade, a half-finished gesture.
CHAIN_AT=(0 0 0 0 0)

mkdir -p "$B/shots" "$B/refs/continuity"
OUTDIR=$([ "$MP" = 0.4 ] && echo "$B/previz" || echo "$B/shots")
mkdir -p "$OUTDIR" "$OUTDIR/joins"

# Mean Y/U/V of one image, "Y U V" (signalstats, 8-bit scale).
yuv_mean() {
  ffmpeg -hide_banner -loglevel error -i "$1" -vf "signalstats,metadata=print:file=-" -f null - \
    | LC_ALL=C awk -F= '/YAVG/{y=$2} /UAVG/{u=$2} /VAVG/{v=$2} END{printf "%.1f %.1f %.1f", y, u, v}'
}

# Extract the continuity frame: CHAIN_AT seconds before the end, or the true last frame.
grab_frame() {   # src out offset
  local src=$1 out=$2 off=$3 n
  rm -f "$out"
  if [ "$off" != 0 ]; then
    ffmpeg -y -hide_banner -loglevel error -sseof "-$off" -i "$src" -frames:v 1 "$out"
  else
    n=$(ffprobe -v error -count_frames -select_streams v:0 -show_entries stream=nb_read_frames -of csv=p=0 "$src")
    if [[ "$n" =~ ^[0-9]+$ ]] && [ "$n" -gt 0 ]; then
      ffmpeg -y -hide_banner -loglevel error -i "$src" \
        -vf "select='gte(n,$((n-1)))'" -fps_mode passthrough -frames:v 1 "$out"
    fi
    [ -s "$out" ] || ffmpeg -y -hide_banner -loglevel error -sseof -0.1 -i "$src" -frames:v 1 "$out"
  fi
  [ -s "$out" ]
}

for i in $(seq 1 ${#GENS[@]}); do
  d=${GENS[$((i-1))]}
  k=${CUTS[$((i-1))]}
  from=${CHAIN_FROM[$((i-1))]:-0}
  env=${ENVS[$((i-1))]:-$SC}
  off=${CHAIN_AT[$((i-1))]:-0}
  prev=""
  if [ "$from" -gt 0 ]; then
    src="$OUTDIR/gen$from.mp4"
    # Never chain from a missing or stale source: if gen$from failed this run, or is older than a
    # file it was itself chained from, everything downstream would inherit the wrong world.
    # Re-render the source first (and every generation that chains from it, see the end summary).
    if [ ! -f "$src" ]; then
      echo "[gen $i] SKIP: chains from gen$from but $src does not exist — render gen$from first"
      continue
    fi
    prev=$B/refs/continuity/frame_before_gen$i.png
    if ! grab_frame "$src" "$prev" "$off"; then
      echo "[gen $i] SKIP: could not extract the continuity frame from $src"
      continue
    fi
  fi
  if [ -n "$prev" ] && [ -n "$PROP" ]; then
    wf=$W_CHAIN4
    args=(--set "Ref Image 1.image=@$CH" --set "Ref Image 2.image=@$BD" \
          --set "Ref Image 3.image=@$PROP" --set "Ref Image 4 (continuity).image=@$prev")
  elif [ -n "$prev" ]; then
    wf=$W_CHAIN
    args=(--set "Ref Image 1.image=@$CH" --set "Ref Image 2.image=@$BD" \
          --set "Ref Image 3 (continuity).image=@$prev")
  else
    wf=$W_ENV
    args=(--set "Ref Image 1.image=@$CH" --set "Ref Image 2.image=@$BD" --set "Ref Image 3.image=@$env")
  fi
  echo "[gen $i] start $(date +%H:%M:%S) duration=${d}s cuts=$k mp=$MP refs=$(basename "$wf") bg=$( [ -n "$prev" ] && echo "continuity frame (gen$from, -${off}s)" || echo "environment sheet" )"
  p="$(cat $B/prompts/_head.txt; echo; cat $B/prompts/p$i.txt)"
  # Keep the previous take of this generation instead of overwriting it; a failed render then
  # leaves NO gen$i.mp4, so nothing downstream chains from a stale file.
  [ -f "$OUTDIR/gen$i.mp4" ] && mv "$OUTDIR/gen$i.mp4" "$OUTDIR/gen$i.take_$(date +%H%M%S).mp4"
  json=$(python3 $C run "$wf" "${args[@]}" \
    --set "Prompt.value=$p" \
    --set "Duration.value=$d" \
    --set "Size.megapixels=$MP" \
    --set "Size.aspect_ratio=$ASPECT" \
    --random-seed --out "$OUTDIR" --timeout 3600)
  rc=$?
  # Take the file THIS run produced from comfy.py's JSON summary — never "the newest mp4 in the
  # folder", which after a failure is the previous generation.
  f=$(printf '%s' "$json" | python3 -c 'import json,sys
try: print(next(o for o in json.load(sys.stdin)["outputs"] if o.endswith(".mp4")))
except Exception: pass' 2>/dev/null)
  if [ $rc -ne 0 ] || [ -z "$f" ] || [ ! -f "$f" ]; then
    echo "[gen $i] FAILED (exit $rc) — no gen$i.mp4 written; generations chaining from it will be skipped"
    printf '%s\n' "$json" | tail -5
    continue
  fi
  mv "$f" "$OUTDIR/gen$i.mp4"
  echo "[gen $i] -> $OUTDIR/gen$i.mp4"
  # Join check: the first frame of this generation against the frame it was chained from.
  # Writes a side-by-side image to READ, plus a measured grade drift (mean Y/U/V delta).
  if [ -n "$prev" ]; then
    first=$OUTDIR/joins/gen${i}_first.png
    ffmpeg -y -hide_banner -loglevel error -i "$OUTDIR/gen$i.mp4" -frames:v 1 "$first"
    ffmpeg -y -hide_banner -loglevel error -i "$prev" -i "$first" \
      -filter_complex "[0:v]scale=-2:480[a];[1:v]scale=-2:480[b];[a][b]hstack" \
      "$OUTDIR/joins/join_gen${from}_gen${i}.png"
    read -r y1 u1 v1 <<<"$(yuv_mean "$prev")"
    read -r y2 u2 v2 <<<"$(yuv_mean "$first")"
    LC_ALL=C awk -v y1="$y1" -v u1="$u1" -v v1="$v1" -v y2="$y2" -v u2="$u2" -v v2="$v2" -v i="$i" -v f="$from" 'function a(x){return x<0?-x:x}
      BEGIN{dy=a(y2-y1); dc=a(u2-u1)+a(v2-v1);
        printf "[gen %s] join gen%s->gen%s: dLuma=%.1f dChroma=%.1f %s\n", i, f, i, dy, dc,
          (dy>15||dc>8) ? "<- LIKELY GRADE/LOCATION JUMP, read the join image" : "(ok — still read the join image)"}'
    echo "  read: $OUTDIR/joins/join_gen${from}_gen${i}.png"
  fi
  # Cut check: read one still just AFTER each planned cut timestamp (cuts land within
  # ~0.12 s, so sample +0.15 s). K stills must show K different framings — the planned
  # framing, not the previous shot's.
  echo "[gen $i] stills to read (cut count must equal $k):"
  for t in ${CUTTIMES[$((i-1))]}; do
    s=$(LC_ALL=C awk "BEGIN{printf \"%.2f\", $t+0.15}")
    ffmpeg -y -hide_banner -loglevel error -ss "$s" -i "$OUTDIR/gen$i.mp4" \
      -frames:v 1 "$OUTDIR/gen${i}_cut_${t}.png" && echo "  cut after ${t}s -> $OUTDIR/gen${i}_cut_${t}.png"
  done
done

# Re-render cascade: a generation's descendants were chained from its OLD last frame. If you
# re-render gen j alone later, re-render every generation listed after it here too.
echo "chain graph (re-rendering a generation invalidates everything after its arrow):"
for i in $(seq 1 ${#GENS[@]}); do
  from=${CHAIN_FROM[$((i-1))]:-0}
  [ "$from" -gt 0 ] && echo "  gen$from -> gen$i"
done
echo "ALL DONE $(date +%H:%M:%S)"
