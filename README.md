# animate-everything-skills

Every animation agent skill worth having, in one folder, behind one router skill (`animate-all-things`).

- **`skills/animate-all-things/`**: the router. It picks the right skill for the task (local first, then
  vendored) and tells the agent to read and follow it.
- **`skills/<name>/`**: my own skills (13 of them, under the Aletech-Solutions handle), published here and
  installed globally in `~/.agents/skills`.
- **`vendor/<source>/`**: third-party skills copied with their original paths, license and pinned commit
  (`SOURCE.md` in each folder). Only MIT and Apache-2.0 sources are vendored.
- **`CATALOG.md`**: every skill, grouped by medium. Generated.
- **`sources.json`**: the manifest of vendored sources, link-only sources (no license, copyleft, or a paid
  service) and the local skills the router knows about. The ones I own carry a `path` into `skills/`.
- **`SCAN.md` / `REVIEW.md`**: automated risk scan of the vendored code, and the hand review of its findings.

## Coverage

3D animation and rigging (Blender, Maya, 3ds Max), game engines (Godot, Unity, Unreal, Roblox), web and UI
motion (GSAP, Motion, anime.js, React Spring, scroll, page transitions, three.js / R3F), Lottie and Rive,
motion graphics and video as code (HyperFrames, huashu-motion, Remotion, kinetic type, loops), Manim,
2D sprites, GIFs, AI video and the principles of animation.

## Install

```sh
ln -s ~/personal/animate-all-things/skills/animate-all-things ~/.agents/skills/animate-all-things
sync-skills
```

To also install one vendored skill directly: `scripts/link.sh <path-to-skill-folder>`.

My own skills are already installed globally as real folders in `~/.agents/skills`; the copies under
`skills/` here are the published ones, kept identical by hand.

## Update

```sh
scripts/vendor.py --update     # fetch each source's branch head, re-pin in sources.json
scripts/scan.py                # review any new finding, note it in REVIEW.md
scripts/build_catalog.py       # regenerate CATALOG.md and the router
```

Add a source by adding an entry to `sources.json` (`paths` are `[path-in-repo, category]`) and running
`scripts/vendor.py --only <slug>`. Relative links in a skill's markdown are followed, so sibling skills and
shared reference folders come along. List unwanted ones in `exclude`.

## License

The router, scripts, docs and my own skills under `skills/`: MIT (`LICENSE`). Everything under `vendor/`
keeps its own license, in its folder. The two ONNX face models in `skills/higgsfield-swapper/models/` are
MIT / Apache-2.0 from OpenCV Zoo (see `models/README.md` there).
