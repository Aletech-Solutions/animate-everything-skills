#!/bin/sh
# Install one vendored skill directly: scripts/link.sh vendor/greensock-gsap/skills/gsap-core
set -e
dir=$(readlink -f "$1"); name=$(basename "$dir")
[ -f "$dir/SKILL.md" ] || { echo "no SKILL.md in $dir" >&2; exit 1; }
[ -e "$HOME/.agents/skills/$name" ] && { echo "$name already exists in ~/.agents/skills" >&2; exit 1; }
ln -s "$dir" "$HOME/.agents/skills/$name" && echo "linked $name; run sync-skills"
