#!/usr/bin/env python3
"""Vendor the skills listed in sources.json into vendor/<slug>/<original path>.

Each repo is fetched with a shallow, blob-less, sparse checkout of only the listed paths,
at the commit pinned in sources.json ("ref"). Relative links in the copied markdown
(../other-skill/..., ../references/...) are followed so sibling skills and shared
reference folders a skill depends on come along too.

  scripts/vendor.py                 # re-vendor everything at the pinned commits
  scripts/vendor.py --update        # move every source to its default branch head and re-pin
  scripts/vendor.py --only gsap     # only slugs containing "gsap"
"""
import argparse, json, os, posixpath, re, shutil, subprocess, sys, tempfile
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MANIFEST = ROOT / "sources.json"
VENDOR = ROOT / "vendor"
LINK = re.compile(r"(?<![\w/])((?:\.\./)+[\w.\-/]+)")
SKIP_TOP = {".git", ".github"}
SKIP_FILES = ("*.mp4", "*.mov", "*.webm")  # demo videos: not needed by any skill


def git(cwd, *args, capture=False):
    r = subprocess.run(["git", *args], cwd=cwd, text=True,
                       stdout=subprocess.PIPE if capture else subprocess.DEVNULL,
                       stderr=subprocess.PIPE)
    if r.returncode:
        raise RuntimeError(f"git {' '.join(args)}: {r.stderr.strip()}")
    return r.stdout if capture else ""


def unit_for(target, tree, skill_dirs):
    """The smallest thing to vendor so `target` resolves: its skill folder, else itself."""
    parts = target.split("/")
    for i in range(len(parts), 0, -1):
        d = "/".join(parts[:i])
        if d in skill_dirs:
            return d
    if target in tree or any(p.startswith(target + "/") for p in tree):
        return target
    return None


def covered(path, units):
    return any(u == "." or path == u or path.startswith(u + "/") for u in units)


def vendor_one(src, update):
    slug, repo = src["slug"], src["repo"]
    units = [p for p, _ in src["paths"]]
    with tempfile.TemporaryDirectory(prefix=f"aat-{slug}-") as tmp:
        git(tmp, "init", "-q")
        git(tmp, "remote", "add", "origin", f"https://github.com/{repo}")
        ref = "HEAD" if update or len(src.get("ref", "")) < 40 else src["ref"]
        git(tmp, "fetch", "-q", "--depth", "1", "--filter=blob:none", "origin", ref)
        sha = git(tmp, "rev-parse", "FETCH_HEAD", capture=True).strip()
        tree = set(git(tmp, "ls-tree", "-r", "--name-only", "FETCH_HEAD", capture=True).split("\n")) - {""}
        skill_dirs = {posixpath.dirname(p) for p in tree if p.endswith("/SKILL.md")}
        git(tmp, "sparse-checkout", "init", "--no-cone")
        added = []
        while True:
            if "." in units:
                pats = ["/*"] + [f"!/{s}/" for s in SKIP_TOP]
            else:
                pats = ["/" + u + ("" if u in tree else "/") for u in units]
            git(tmp, "sparse-checkout", "set", "--no-cone", *pats)
            git(tmp, "checkout", "-q", "FETCH_HEAD")
            new = set()
            for u in units:
                base = Path(tmp) / u
                files = [base] if base.is_file() else base.rglob("*.md")
                for f in files:
                    if not f.is_file() or f.suffix != ".md":
                        continue
                    rel_dir = posixpath.dirname(f.relative_to(tmp).as_posix())
                    for m in LINK.findall(f.read_text(errors="replace")):
                        t = posixpath.normpath(posixpath.join(rel_dir, m.rstrip("/.")))
                        if t.startswith("..") or covered(t, units):
                            continue
                        u2 = unit_for(t, tree, skill_dirs)
                        if u2 and not covered(u2, units) and u2 not in src.get("exclude", []):
                            new.add(u2)
            if not new:
                break
            units += sorted(new)
            added += sorted(new)
        out = VENDOR / slug
        shutil.rmtree(out, ignore_errors=True)
        out.mkdir(parents=True)
        for u in units:
            s = Path(tmp) / u if u != "." else Path(tmp)
            d = out / u if u != "." else out
            if s.is_dir():
                shutil.copytree(s, d, dirs_exist_ok=True,
                                ignore=shutil.ignore_patterns(*SKIP_TOP, *SKIP_FILES))
            elif s.is_file():
                d.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(s, d)
        lic = src.get("license_file")
        lic_files = [lic] if lic else [p for p in tree if "/" not in p and re.match(r"(?i)licen[sc]e", p)]
        for lf in lic_files:
            git(tmp, "sparse-checkout", "add", "/" + lf)
            shutil.copy2(Path(tmp) / lf, out / ("LICENSE" if lic else lf))
    (out / "SOURCE.md").write_text(
        f"# {slug}\n\n- Source: https://github.com/{repo}\n- Commit: `{sha}`\n"
        f"- License: {src['license']} (see the LICENSE file in this folder)\n"
        f"- Vendored: {date.today().isoformat()} by scripts/vendor.py\n"
        + (f"- Pulled in as dependencies of the listed skills: {', '.join(added)}\n" if added else "")
        + f"\n{src.get('note', '')}\n")
    src["ref"] = sha
    src["deps"] = added
    return sha, added


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--update", action="store_true")
    ap.add_argument("--only")
    a = ap.parse_args()
    man = json.loads(MANIFEST.read_text())
    failed = []
    for src in man["vendored"]:
        if a.only and a.only not in src["slug"]:
            continue
        try:
            sha, added = vendor_one(src, a.update)
            print(f"ok   {src['slug']:28} {sha[:10]}" + (f"  +deps {added}" if added else ""), flush=True)
        except Exception as e:
            failed.append(src["slug"])
            print(f"FAIL {src['slug']:28} {e}", file=sys.stderr, flush=True)
    MANIFEST.write_text(json.dumps(man, indent=2, ensure_ascii=False) + "\n")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
