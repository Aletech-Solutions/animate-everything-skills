#!/usr/bin/env bash
# Director assembly template — concat GENERATIONS + genre finishing (grade, letterbox, tails,
# title card) + music bed ducked under the dialogue. Each generation file already contains its
# cuts, so nothing here re-cuts or trims anything; the duck rides through a generation's cuts
# as one dialogue stream.
# Three rules that broke the first attempt and are now baked in (do not remove them):
#   1. resample EVERY audio stream to 48 kHz before concat — mixed rates (32 kHz
#      dialogue vs 48 kHz music) make sidechaincompress drop the tail, so the last
#      word of the sign-off got cut.
#   2. sidechain order is [music][dialogue]: music is the sidechain input, the
#      voice is the detector. Reversed, it ducks the voice.
#   3. amix duration=longest + -t capped to the video length, so the audio stream
#      ends at the same frame as the video.
#
# The GENRE block takes its values from references/genres/<genre>.md ("Finishing" section).
# Usage: edit the blocks below, then run. Prints ffprobe durations and peak level at the end.
set -u
source ~/.agents/skills/director/scripts/grades.sh
B="$(pwd)"
GENS=(gen1 gen2 gen3 gen4 gen5)              # in timeline order (one file per generation)
SHOTS=$B/shots                               # $B/previz to assemble a previz cut
OUT=$B/out/master.mp4
W=1080; H=1920                                 # 1080x1920 for 9:16, 1920x1080 for 16:9

# ---- GENRE block ---------------------------------------------------------------------------
GRADE=warm                                     # a key of GRADES in grades.sh (none = untouched)
LETTERBOX=0                                    # 1 = 2.39:1 bars (16:9 only; never on 9:16)
# Per-generation tail, same length as GENS: "" | freeze:SEC (hold the last frame — comedy
# freeze-frame, sign-off) | black:SEC (smash to black — horror sting, drama end beat,
# title on black). The tail's audio is silence, so put the sting in the music or the last line.
TAILS=("" "" "" "" "")
# Title card. Empty TITLE = no card. TITLE_GEN is the 0-based generation that carries it;
# START/END are seconds in that generation's own time (its tail included, so a title can sit
# on a black tail). END must come before that generation's next cut.
TITLE='THE SOLAR DAY #1'
SUB='DIY hoverboard'
TITLE_GEN=0
TITLE_START=0.35
TITLE_END=4.5
TITLE_FADE=0.6                                 # fade in and fade out length, seconds
TITLE_FONT=/usr/share/fonts/truetype/quicksand/Quicksand-Bold.ttf
SUB_FONT=/usr/share/fonts/truetype/quicksand/Quicksand-Medium.ttf
TITLE_SIZE=86; SUB_SIZE=54
TITLE_COLOR=0xF7C948; SUB_COLOR=0xFFFBF2; BORDER_COLOR=0x2B2A26; BORDER=7
TITLE_Y=0.135                                  # fraction of frame height; sub sits 0.07 below
TITLE_X='(w-text_w)/2'                         # centred; 'w*0.08' for a left-aligned lower third
# Music. MUSIC="" = no bed (dialogue + native sound only).
M_FILE=$(ls -t "$B"/music/*.mp3 2>/dev/null | head -1)
MUSIC=${M_FILE:-}
MUSIC_VOL=0.34
MUSIC_FADE_IN=1.2
MUSIC_FADE_OUT=1.4
DUCK=1                                         # 0 = no sidechain (music video: the song leads)
DUCK_THRESHOLD=0.05; DUCK_RATIO=9; DUCK_ATTACK=20; DUCK_RELEASE=320
DLG_VOL=1.0                                    # native H3 audio level (0.3 for a music video)
# --------------------------------------------------------------------------------------------

mkdir -p "$B/out"
n=${#GENS[@]}

tail_sec() { case "$1" in freeze:*|black:*) echo "${1#*:}";; *) echo 0;; esac; }

# TOTAL from the MEASURED durations, not the planned ones: the 17k+5 frame grid makes
# each generation a few frames longer than asked. Tails are added on top.
TOTAL=0
for i in "${!GENS[@]}"; do
  # video stream duration, not the container's: the container rounds up to the audio's AAC
  # padding, and the master must end on the last video frame
  d=$(ffprobe -v error -select_streams v:0 -show_entries stream=duration -of csv=p=0 "$SHOTS/${GENS[$i]}.mp4")
  TOTAL=$(LC_ALL=C awk "BEGIN{printf \"%.6f\", $TOTAL+$d+$(tail_sec "${TAILS[$i]:-}")}")
done
echo "total measured duration (tails included): $TOTAL"

# Title alpha: fade in from TITLE_START, hold, fade out ending exactly at TITLE_END.
# LC_ALL=C: a comma-decimal locale turns 4.5 into 4,5 and breaks the expression.
read -r TI TH TE TF <<<"$(LC_ALL=C awk "BEGIN{printf \"%.2f %.2f %.2f %.2f\", \
  $TITLE_START+$TITLE_FADE, $TITLE_END-$TITLE_FADE, $TITLE_END, $TITLE_FADE}")"
ALPHA="if(lt(t,$TITLE_START),0,if(lt(t,$TI),(t-$TITLE_START)/$TF,if(lt(t,$TH),1,max(0,($TE-t)/$TF))))"
SUB_Y=$(LC_ALL=C awk "BEGIN{printf \"%.3f\", $TITLE_Y+0.07}")

F=""
for i in "${!GENS[@]}"; do
  t=${TAILS[$i]:-}; s=$(tail_sec "$t")
  v="[$i:v]scale=$W:$H:flags=lanczos,setsar=1"
  a="[$i:a]aresample=48000,volume=$DLG_VOL"
  case "$t" in
    freeze:*) v+=",tpad=stop_mode=clone:stop_duration=$s"; a+=",apad=pad_dur=$s";;
    black:*)  v+=",tpad=stop_mode=add:stop_duration=$s:color=black"; a+=",apad=pad_dur=$s";;
  esac
  if [ -n "$TITLE" ] && [ "$i" -eq "$TITLE_GEN" ]; then
    # Plain commas inside alpha='...' — escaping them breaks the filter. No apostrophes in text.
    v+=",drawtext=fontfile=$TITLE_FONT:text='$TITLE':fontsize=$TITLE_SIZE:fontcolor=$TITLE_COLOR:borderw=$BORDER:bordercolor=$BORDER_COLOR:shadowcolor=0x000000AA:shadowx=3:shadowy=4:x=$TITLE_X:y=h*$TITLE_Y:alpha='$ALPHA'"
    [ -n "$SUB" ] && v+=",drawtext=fontfile=$SUB_FONT:text='$SUB':fontsize=$SUB_SIZE:fontcolor=$SUB_COLOR:borderw=$((BORDER*2/3)):bordercolor=$BORDER_COLOR:shadowcolor=0x000000AA:shadowx=2:shadowy=3:x=$TITLE_X:y=h*$SUB_Y:alpha='$ALPHA'"
  fi
  F+="$v[v$i];$a[a$i];"
done
F+="$(printf '[v%d]' $(seq 0 $((n-1))))concat=n=$n:v=1:a=0[vc];"
POST="${GRADES[$GRADE]}"
[ "$LETTERBOX" = 1 ] && POST+=",drawbox=x=0:y=0:w=iw:h=ih*0.128:color=black:t=fill,drawbox=x=0:y=ih*0.872:w=iw:h=ih*0.128:color=black:t=fill"
F+="[vc]$POST[v];"
F+="$(printf '[a%d]' $(seq 0 $((n-1))))concat=n=$n:v=0:a=1[dlg];"

if [ -n "$MUSIC" ]; then
  FO=$(LC_ALL=C awk "BEGIN{printf \"%.2f\", $TOTAL-$MUSIC_FADE_OUT}")
  F+="[$n:a]atrim=0:$TOTAL,aresample=48000,highpass=f=45,alimiter=limit=0.9,volume=$MUSIC_VOL,afade=t=in:st=0:d=$MUSIC_FADE_IN,afade=t=out:st=$FO:d=$MUSIC_FADE_OUT[mus];"
  if [ "$DUCK" = 1 ]; then
    F+="[dlg]asplit=2[d1][d2];"
    F+="[mus][d1]sidechaincompress=threshold=$DUCK_THRESHOLD:ratio=$DUCK_RATIO:attack=$DUCK_ATTACK:release=$DUCK_RELEASE:makeup=1.0[duck];"
    F+="[duck][d2]amix=inputs=2:duration=longest:normalize=0:dropout_transition=0,alimiter=limit=0.85[a]"
  else
    F+="[mus][dlg]amix=inputs=2:duration=longest:normalize=0:dropout_transition=0,alimiter=limit=0.85[a]"
  fi
else
  F+="[dlg]alimiter=limit=0.85[a]"
fi

printf '%s\n' "$F" > "$B/filter.txt"

IN=()
for g in "${GENS[@]}"; do IN+=(-i "$SHOTS/$g.mp4"); done
[ -n "$MUSIC" ] && IN+=(-i "$MUSIC")

ffmpeg -y -hide_banner -loglevel error "${IN[@]}" \
  -filter_complex_script "$B/filter.txt" -map "[v]" -map "[a]" -t "$TOTAL" \
  -c:v libx264 -preset medium -crf 18 -c:a aac -b:a 192k -movflags +faststart "$OUT"

echo "--- verify: audio duration must equal video duration ---"
ffprobe -v error -show_entries stream=codec_type,duration -of default=noprint_wrappers=1 "$OUT"
ffmpeg -hide_banner -f lavfi -i "amovie=$OUT" -af astats -f null - 2>&1 | grep "Peak level dB" | tail -1
