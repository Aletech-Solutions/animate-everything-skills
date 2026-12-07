#!/bin/bash
# UniMate text-to-animation on the GPU box, driven over SSH.
#
#   unimate.sh prep    <rig.glb|gltf|fbx> [--name N] [--face R L] [--rest-rotation x90] [--rule] [--auto] [--out DIR]
#   unimate.sh build   <name> [--annotation edited.json] [--out DIR]
#   unimate.sh animate <name> [<name> ...] --prompt "An object ..." [--prompt ...] [--reps N] [--cfg S] [--seed N] [--chain [--overlap F]] [--out DIR]
#     --chain: the prompts become consecutive segments of ONE long motion per asset (motion_expand)
#     --chains F.json: several named chains in one model load, {"walk": ["An object ...", ...], ...}
#   unimate.sh stop
#   unimate.sh status
#   unimate.sh list
#
# Lifecycle: prep/build/animate start their own processes on the box and
# always end with `stop`, which kills any UniMate leftovers so RAM and VRAM
# are free again. Nothing stays resident between calls.
#
# Env: UNIMATE_HOST (default oem@192.168.0.15), UNIMATE_SSH_OPTS (extra ssh/scp
# options), UNIMATE_LLM_URL (default http://192.168.0.4:8080/v1).
set -eo pipefail

HOST=${UNIMATE_HOST:-oem@192.168.0.15}
LLM_URL=${UNIMATE_LLM_URL:-http://192.168.0.4:8080/v1}
EXP=outputs/unimate_uniml3d_f60_v3
# shellcheck disable=SC2206
SSH_OPTS=(-o ConnectTimeout=10 ${UNIMATE_SSH_OPTS:-})

die() { echo "unimate: $*" >&2; exit 1; }
rsh() { ssh "${SSH_OPTS[@]}" "$HOST" "$@"; }
# Run a command inside the unimate env, from the repo root
renv() {
    rsh "source ~/miniconda3/etc/profile.d/conda.sh && conda activate unimate && cd ~/UniMate && $1" 2>&1 \
        | grep -vE 'RequestsDependencyWarning|^  warnings.warn\(|Not freed memory blocks|libextern_draco'
}
pull() { scp -q "${SSH_OPTS[@]}" "$HOST:UniMate/$1" "$2"; }
push() { scp -q "${SSH_OPTS[@]}" "$1" "$HOST:UniMate/$2"; }

check_host() {
    rsh true 2>/dev/null || die "cannot ssh to $HOST without a password. Run once: ssh-copy-id $HOST"
}

stop() {
    # bracketed patterns so pkill does not match this remote shell's own command line
    rsh 'pkill -f "unimate[.]inference[.]sample|data_process[.]rig_preprocess|mesh_animation/animate_[m]otion"; sleep 1
         pgrep -af "unimate[.]inference|data_process[.]rig_preprocess|animate_[m]otion" || echo "unimate: no processes left"
         free -h | sed -n 2p | awk "{print \"RAM used \" \$3 \" / \" \$2}"
         nvidia-smi --query-gpu=memory.used,memory.total --format=csv,noheader | sed "s/^/VRAM used /"'
}

safe_name() { basename "$1" | sed -E 's/\.[^.]+$//; s/[-[:space:]\[\]*?]/_/g'; }

llm_args() {
    if curl -s -m 5 "$LLM_URL/models" >/dev/null 2>&1; then
        local model
        model=$(curl -s -m 5 "$LLM_URL/models" | python3 -c 'import json,sys;print(json.load(sys.stdin)["data"][0]["id"])')
        echo "--annotate llm --backend openai --base_url $LLM_URL --model $model --api_key local"
    else
        echo "unimate: LLM at $LLM_URL unreachable, using offline rule labels" >&2
        echo "--annotate rule"
    fi
}

cmd=${1:-}; shift || true
case "$cmd" in
prep)
    [ -n "${1:-}" ] && [ -f "$1" ] || die "prep needs an existing rig file"
    rig=$1; shift
    name=$(safe_name "$rig"); out=""; auto=0; rule=0; extra=()
    while [ $# -gt 0 ]; do
        case "$1" in
            --name) name=$2; shift 2 ;;
            --face) extra+=(--face_r "$2" --face_l "$3"); shift 3 ;;
            --rest-rotation) extra+=(--rest_rotation "$2"); shift 2 ;;
            --rule) rule=1; shift ;;
            --auto) auto=1; shift ;;
            --out) out=$2; shift 2 ;;
            *) die "unknown prep option $1" ;;
        esac
    done
    out=${out:-./unimate-out/$name}; mkdir -p "$out"
    check_host; trap stop EXIT
    ext=${rig##*.}
    rsh "mkdir -p ~/UniMate/inputs"
    push "$rig" "inputs/$name.$ext"
    if [ "$rule" = 1 ]; then ann="--annotate rule"; else ann=$(llm_args); fi
    # --face sets the pair by hand, so the LLM only labels names
    [ ${#extra[@]} -gt 0 ] && [[ " ${extra[*]} " == *" --face_r "* ]] && ann=${ann/--annotate llm/--annotate_names llm}
    review="--review"; [ "$auto" = 1 ] && review="--no_review"
    renv "python -m data_process.rig_preprocess run --input inputs/$name.$ext --output_dir outputs/rig/$name --name $name --overwrite $review $ann ${extra[*]}" | tail -6
    if [ "$auto" = 1 ]; then
        pull "outputs/rig/$name/preview.png" "$out/preview.png" && echo "preview: $out/preview.png"
    else
        pull "outputs/rig/$name/annotation.json" "$out/annotation.json"
        pull "outputs/rig/$name/annotation_preview.png" "$out/annotation_preview.png"
        pull "outputs/rig/$name/REVIEW.md" "$out/REVIEW.md"
        echo "review: $out/annotation_preview.png  $out/annotation.json  $out/REVIEW.md"
        echo "then: unimate.sh build $name [--annotation $out/annotation.json]"
    fi
    pull "outputs/rig/$name/summary.json" "$out/summary.json"
    ;;
build)
    name=${1:?build needs an asset name}; shift
    out=""; ann=""
    while [ $# -gt 0 ]; do
        case "$1" in
            --annotation) ann=$2; shift 2 ;;
            --out) out=$2; shift 2 ;;
            *) die "unknown build option $1" ;;
        esac
    done
    out=${out:-./unimate-out/$name}; mkdir -p "$out"
    check_host; trap stop EXIT
    [ -n "$ann" ] && push "$ann" "outputs/rig/$name/annotation.json"
    input=$(rsh "python3 -c 'import json;print(json.load(open(\"UniMate/outputs/rig/$name/summary.json\"))[\"inputs\"][0])'") \
        || die "no prep output for '$name'; run prep first"
    renv "python -m data_process.rig_preprocess run --input $input --output_dir outputs/rig/$name --name $name --annotation outputs/rig/$name/annotation.json" | tail -4
    pull "outputs/rig/$name/preview.png" "$out/preview.png"
    pull "outputs/rig/$name/summary.json" "$out/summary.json"
    python3 - "$out/summary.json" <<'EOF'
import json, sys
s = json.load(open(sys.argv[1]))
lim = s.get("model_joint_limit") or {}
print(f"built {s['name']}: {s.get('n_joints')} joints, fits model: {lim.get('fits')}, glb: {bool(s.get('canonical_glb'))}")
for n in s.get("notes", []):
    print("note:", n)
EOF
    echo "preview: $out/preview.png"
    ;;
animate)
    names=(); prompts=(); reps=1; cfg=""; seed=""; out=""; chain=0; overlap=10; chains=""
    while [ $# -gt 0 ]; do
        case "$1" in
            --prompt) prompts+=("$2"); shift 2 ;;
            --reps) reps=$2; shift 2 ;;
            --cfg) cfg=$2; shift 2 ;;
            --seed) seed=$2; shift 2 ;;
            --chain) chain=1; shift ;;
            --chains) chains=$2; chain=1; shift 2 ;;
            --overlap) overlap=$2; shift 2 ;;
            --out) out=$2; shift 2 ;;
            --*) die "unknown animate option $1" ;;
            *) names+=("$1"); shift ;;
        esac
    done
    [ ${#names[@]} -gt 0 ] || die "animate needs at least one asset name"
    [ ${#prompts[@]} -gt 0 ] || [ -n "$chains" ] || die "animate needs at least one --prompt (or --chains)"
    [ -z "$chains" ] || [ ${#prompts[@]} -eq 0 ] || die "use --prompt or --chains, not both"
    run="$(date +%Y%m%d-%H%M%S)"
    out=${out:-./unimate-out/animations/$run}; mkdir -p "$out"
    check_host; trap stop EXIT
    assets=""; for n in "${names[@]}"; do
        rsh "test -f ~/UniMate/outputs/rig/$n/cond.npy" || die "asset '$n' is not built (run prep/build)"
        assets+=" outputs/rig/$n"
    done
    qprompts=""; for p in "${prompts[@]}"; do qprompts+=" $(printf '%q' "$p")"; done
    if [ -n "$chains" ]; then
        # every chain on every asset, as a sample.py test-case list
        python3 - "$chains" "$run" "${names[@]}" > "$out/chains_cases.json" <<'PY' || die "bad --chains file"
import json, sys
chains = json.load(open(sys.argv[1]))
cases = [{"asset": f"outputs/rig/{n}", "id": cid, "prompt": ps}
         for n in sys.argv[3:] for cid, ps in chains.items()]
print(json.dumps(cases, indent=1))
PY
        rsh "mkdir -p ~/UniMate/outputs/samples/$run"
        push "$out/chains_cases.json" "outputs/samples/$run/chains_cases.json"
    fi
    opts="--num_repetitions $reps"
    [ -n "$cfg" ] && opts+=" --cfg_scale $cfg"
    [ -n "$seed" ] && opts+=" --seed $seed"
    samples="outputs/samples/$run"
    if [ "$chain" = 1 ]; then
        # motion_expand needs cfg > 1 and writes to a motion_expand/ subdir
        [ -n "$cfg" ] || opts+=" --cfg_scale 3"
        opts+=" --motion_expand --expand_overlap $overlap"
    fi
    # one process for every asset x prompt: the model loads once
    if [ -n "$chains" ]; then cases="--test_cases_json $samples/chains_cases.json"
    else cases="--asset$assets --prompt$qprompts"; fi
    renv "python -m unimate.inference.sample --exp_dir $EXP $cases $opts --output_dir $samples" \
        | grep -E 'Saved motion|s/motion|Error|error' || true
    [ "$chain" = 1 ] && samples="$samples/motion_expand"
    renv "SKIP_INVALID=1 bash scripts/run_animate_motion.sh $samples" | grep -E 'DONE|ERROR|BATCH' || true
    rsh "cd ~/UniMate/$samples && tar cf - animated animations captions.json manifest.json 2>/dev/null" | tar xf - -C "$out"
    echo "outputs in $out:"
    find "$out" -type f \( -name '*.glb' -o -name '*.fbx' -o -name '*.mp4' \) | sort
    ;;
stop)   check_host; stop ;;
status) check_host; rsh 'pgrep -af "unimate[.]inference|data_process[.]rig_preprocess|animate_[m]otion"; free -h | sed -n 2p; nvidia-smi --query-gpu=memory.used,memory.total --format=csv,noheader; df -h ~ | tail -1' ;;
list)   check_host; rsh 'cd ~/UniMate/outputs/rig 2>/dev/null && for d in */; do test -f "$d/cond.npy" && echo "${d%/} (built)" || echo "${d%/} (needs build)"; done' ;;
*) sed -n '2,19p' "$0" | sed 's/^# \{0,1\}//'; exit 1 ;;
esac
