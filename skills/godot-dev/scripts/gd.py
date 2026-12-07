#!/usr/bin/env python3
"""gd.py - drive Godot 4 from the command line: scaffold, check, import, run, screenshot,
eval, test, input replay, export and API docs. Python 3 stdlib only (ffmpeg optional for
contact sheets / mp4).

    python3 gd.py new  mygame --template 3d
    python3 gd.py check mygame
    python3 gd.py run  mygame --frames 120
    python3 gd.py shot mygame --frames 120 --every 10        # renders PNGs + contact sheet
    python3 gd.py eval mygame "print(find('Player').position)" --frames 30
    python3 gd.py test mygame
    python3 gd.py export mygame --target linux
    python3 gd.py docs CharacterBody3D.move_and_slide

Exit codes: 0 ok, 1 errors / failed checks, 2 usage or setup problem, 3 timeout or crash.
Godot binary: $GODOT, else `godot`/`godot4` on PATH, else ~/.local/bin/godot.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
TOOL = HERE / "gdtool"
RUNNER = TOOL / "runner.gd"
GDTEST = TOOL / "gdtest.gd"
CACHE = Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache")) / "gdtool"
ANSI = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")


# ------------------------------------------------------------------ helpers
def die(msg: str, code: int = 2):
    print(f"gd.py: error: {msg}", file=sys.stderr)
    sys.exit(code)


def godot_bin() -> str:
    cand = [os.environ.get("GODOT"), shutil.which("godot"), shutil.which("godot4"),
            str(Path.home() / ".local/bin/godot")]
    for c in cand:
        if c and Path(c).exists():
            return c
    die("Godot binary not found. Install Godot 4 and put it on PATH, or set GODOT=/path/to/godot")


_VER = None


def godot_version() -> str:
    """'4.7.2.stable' style string (the export template folder name)."""
    global _VER
    if _VER is None:
        out = subprocess.run([godot_bin(), "--version"], capture_output=True, text=True).stdout.strip()
        parts = out.split(".")
        # 4.7.2.stable.official.hash -> 4.7.2.stable ; 4.3.stable.official -> 4.3.stable
        keep = []
        for p in parts:
            keep.append(p)
            if not p.isdigit():
                break
        _VER = ".".join(keep) or out
    return _VER


def project_dir(p: str) -> Path:
    d = Path(p).expanduser().resolve()
    if d.is_file() and d.name == "project.godot":
        d = d.parent
    if not (d / "project.godot").exists():
        die(f"{d} has no project.godot (create one with: gd.py new {p})")
    return d


def work_dir(proj: Path) -> Path:
    w = proj / ".gdtool"          # dot-folders are ignored by Godot's importer and exports
    w.mkdir(exist_ok=True)
    gi = w / ".gitignore"
    if not gi.exists():
        gi.write_text("*\n")
    return w


def res_path(proj: Path, p: str | None) -> str:
    """Accept res://..., a path relative to the project, or an absolute path inside it."""
    if not p:
        return ""
    if p.startswith("res://") or p.startswith("uid://"):
        return p
    a = Path(p).expanduser()
    if not a.is_absolute():
        a = (proj / a)
    a = a.resolve()
    try:
        return "res://" + a.relative_to(proj).as_posix()
    except ValueError:
        die(f"{p} is outside the project {proj}")


def proj_files(proj: Path, exts: tuple[str, ...]):
    for root, dirs, files in os.walk(proj):
        dirs[:] = sorted(d for d in dirs if not d.startswith(".") and not (Path(root, d) / ".gdignore").exists())
        for f in sorted(files):
            if f.endswith(exts):
                yield Path(root, f)


def run_godot(args: list[str], proj: Path | None, timeout: float, show_cmd=True, env_extra=None, hang_trace=False):
    """Run Godot, capture stdout+stderr. With hang_trace=True Godot runs with the local stdout debugger
    (-d --ignore-error-breaks); on timeout we send SIGINT (= debugger break) and ask for the GDScript
    backtrace (bt) and member variables (mv) before killing it, so hangs point at file:line."""
    import threading
    cmd = [godot_bin()] + (["-d", "--ignore-error-breaks"] if hang_trace else []) + args
    if show_cmd:
        print("$ " + " ".join(_q(a) for a in cmd), flush=True)
    env = dict(os.environ)
    env.setdefault("LC_ALL", "C.UTF-8")
    env.setdefault("LANG", "C.UTF-8")
    if env_extra:
        env.update(env_extra)
    t0 = time.time()
    p = subprocess.Popen(cmd, cwd=str(proj) if proj else None, stdout=subprocess.PIPE,
                         stderr=subprocess.STDOUT, stdin=subprocess.PIPE if hang_trace else subprocess.DEVNULL,
                         text=True, errors="replace", start_new_session=True, env=env)
    import collections
    chunks: list[str] = []
    tail: collections.deque = collections.deque(maxlen=3000)
    state = {"interrupting": False, "breaks": 0, "dropped": 0, "killed_loop": False}
    max_lines = 40000

    def _read():
        for line in iter(p.stdout.readline, ""):
            if len(chunks) < max_lines:
                chunks.append(line)
            else:
                if len(tail) == tail.maxlen:
                    state["dropped"] += 1
                tail.append(line)
            # A script break (e.g. stack overflow) waits for debugger input forever:
            # answer it with a backtrace and continue, so the run does not hang. If it keeps breaking
            # (stack overflow re-breaks on every continue), stop the game.
            if hang_trace and "Debugger Break, Reason:" in line and not state["interrupting"]:
                state["breaks"] += 1
                try:
                    if state["breaks"] <= 2:
                        chunks.append("GDTOOL_BREAK (gd.py answered with bt + continue)\n")
                        p.stdin.write("bt\nmv\nc\n")
                        p.stdin.flush()
                    elif not state["killed_loop"]:
                        state["killed_loop"] = True
                        chunks.append("GDTOOL_BREAK_LOOP (breaks again after continue: stopping the game)\n")
                        os.killpg(p.pid, signal.SIGKILL)
                except (OSError, ValueError, ProcessLookupError):
                    pass

    reader = threading.Thread(target=_read, daemon=True)
    reader.start()
    timed_out = False
    try:
        p.wait(timeout=timeout)
    except subprocess.TimeoutExpired:
        timed_out = True
        if hang_trace:
            try:
                state["interrupting"] = True
                chunks.append("GDTOOL_HANG_TRACE_BEGIN\n")
                os.kill(p.pid, signal.SIGINT)
                time.sleep(1.0)
                p.stdin.write("bt\nmv\n")
                p.stdin.flush()
                time.sleep(1.5)
            except (OSError, BrokenPipeError):
                pass
        try:
            os.killpg(p.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        p.wait()
    reader.join(timeout=5)
    if hang_trace and p.stdin:
        try:
            p.stdin.close()
        except OSError:
            pass
    text = "".join(chunks)
    if tail:
        text += f"GDTOOL_TRUNCATED {state['dropped']} lines dropped (output flood)\n" + "".join(tail)
    return p.returncode, ANSI.sub("", text), timed_out, time.time() - t0


def _q(a: str) -> str:
    return a if re.fullmatch(r"[\w@%+=:,./-]+", a) else "'" + a.replace("'", "'\\''") + "'"


# ------------------------------------------------------------------ log parsing
HEAD = re.compile(r"^(USER SCRIPT ERROR|SCRIPT ERROR|USER ERROR|ERROR|USER WARNING|SCRIPT WARNING|WARNING): (.*)$")
AT = re.compile(r"^\s+at: (.*?) \((.+):(\d+)\)\s*$")
BT = re.compile(r"^\s+\[\d+\] (.*?) \((.+):(\d+)\)\s*$")
NOISE = (
    re.compile(r"^Godot Engine v\d"), re.compile(r"^(Vulkan|OpenGL|D3D12|Metal) .* - (Forward|Mobile|Compat)"),
    re.compile(r"^Movie Maker mode"), re.compile(r"^-{20,}$"), re.compile(r"^Done recording movie"),
    re.compile(r"^\d+ frames at \d+ FPS"), re.compile(r"^(CPU|GPU) render time"), re.compile(r"^Encoding time"),
    re.compile(r"^\s*GDScript backtrace"), re.compile(r"^\s+\[\d+\] "), re.compile(r"^\s*$"),
    re.compile(r"^\[\s*\d+% \]"), re.compile(r"^\[ DONE \]"),
    re.compile(r"^While attempting to print an error"), re.compile(r'^Enter "help" for assistance'),
    re.compile(r"^(debug> ?)+"), re.compile(r"^\*Frame \d+ - "),
)


def parse_log(text: str):
    """Return (issues, prints, markers). issue = dict(kind, loc, msg)."""
    lines = text.splitlines()
    issues, prints, markers = [], [], []
    seen = set()
    i = 0
    while i < len(lines):
        ln = lines[i]
        m = HEAD.match(ln)
        if m:
            kind, msg = m.group(1), m.group(2).strip()
            loc_script = loc_any = None
            j = i + 1
            while j < len(lines) and (lines[j].startswith(" ") or lines[j].startswith("\t")):
                a = AT.match(lines[j]) or BT.match(lines[j])
                if a:
                    f, n = a.group(2), a.group(3)
                    loc = f"{f}:{n}"
                    if loc_any is None:
                        loc_any = loc
                    if loc_script is None and (f.startswith("res://") or f.endswith(".gd") or f.startswith("/")) and "gdtool/" not in f:
                        loc_script = loc
                j += 1
            loc = loc_script or loc_any or "?"
            if not loc_script:  # engine-side error: prefer a res:// path mentioned in the message
                mm = re.search(r"(res://[^\s:'\"]+)(?::(\d+))?", msg)
                if mm:
                    loc = mm.group(1).rstrip(".,)") + (f":{mm.group(2)}" if mm.group(2) else "")
            k = (kind, loc, msg)
            if k not in seen:
                seen.add(k)
                issues.append({"kind": kind, "loc": loc, "msg": msg})
            i = j
            continue
        if ln.startswith("Debugger Break, Reason:"):
            reason = ln.split("Reason:", 1)[1].strip().strip("'")
            loc = "?"
            for nxt in lines[i + 1:i + 8]:
                fm = re.search(r"\*Frame 0 - (.+):(\d+) in function '([^']*)'", nxt)
                if fm:
                    loc = f"{fm.group(1)}:{fm.group(2)}"
                    break
            k = ("BREAK", loc, reason)
            if k not in seen:
                seen.add(k)
                issues.append({"kind": "BREAK", "loc": loc, "msg": reason + " (script stopped here)"})
            i += 1
            continue
        if ln.startswith("GDTOOL_HANG_TRACE_BEGIN"):
            break
        if "Program crashed with signal" in ln or ln.startswith("handle_crash:"):
            issues.append({"kind": "CRASH", "loc": "?", "msg": ln.strip()})
        elif ln.startswith("GDTOOL_"):
            markers.append(ln)
        elif not any(r.search(ln) for r in NOISE):
            prints.append(ln)
        i += 1
    return issues, prints, markers


EVAL_OFFSET = 5  # lines of EVAL_HEADER before the user's first line
EVAL_LOC = re.compile(r"res://\.gdtool/eval_\d+\.gd:(\d+)")


def dedupe_load_errors(issues):
    """Drop generic 'Failed to load script X' lines when X's real parse error is already listed,
    rename eval snippet locations to <eval>:N, and tag runner messages."""
    files_with_errors = {x["loc"].rsplit(":", 1)[0] for x in issues if x["kind"].startswith("SCRIPT")}
    out = []
    for x in issues:
        m = re.match(r'Failed to load (?:script|resource) "?([^"]+)"?', x["msg"])
        if m and m.group(1) in files_with_errors:
            continue
        x = dict(x)
        if "at exit" in x["msg"] and ("still in use" in x["msg"] or "leaked" in x["msg"]):
            x["kind"] = "WARNING"   # exit-time leak report: worth knowing, not a failure
        x["loc"] = EVAL_LOC.sub(lambda mm: f"<eval>:{int(mm.group(1)) - EVAL_OFFSET}", x["loc"])
        x["msg"] = EVAL_LOC.sub("<eval>", x["msg"])
        if "gdtool/errlog.gd" in x["loc"]:
            continue
        if x["msg"].startswith("runner.gd:"):
            x["loc"] = "gd.py"
        out.append(x)
    return out


def is_error(kind: str) -> bool:
    return "ERROR" in kind or kind in ("CRASH", "BREAK")


def report(text: str, *, max_prints=150, quiet_prints=False, show_markers=False, ignore=()):
    issues, prints, markers = parse_log(text)
    issues = [x for x in issues if not any(pat in x["msg"] for pat in ignore)]
    issues = dedupe_load_errors(issues)
    if prints and not quiet_prints:
        print(f"--- output ({len(prints)} lines) ---")
        for ln in prints[:max_prints]:
            print(ln)
        if len(prints) > max_prints:
            print(f"... {len(prints) - max_prints} more lines (use --max-lines N or --log to see all)")
    if show_markers:
        for m in markers:
            print(m)
    errs = [x for x in issues if is_error(x["kind"])]
    warns = [x for x in issues if not is_error(x["kind"])]
    if issues:
        print(f"--- {len(errs)} error(s), {len(warns)} warning(s) ---")
        for x in errs + warns:
            print(f"{x['loc']}: {x['kind']}: {x['msg']}")
    return errs, warns, prints, markers


# ------------------------------------------------------------------ import
def stamp_path(proj: Path) -> Path:
    return proj / ".godot" / ".gdtool_import_stamp"


def needs_import(proj: Path) -> bool:
    st = stamp_path(proj)
    if not st.exists():
        return True
    t = st.stat().st_mtime
    # scenes/resources/plain scripts load directly; only assets, project.godot and scripts that
    # declare class_name (global class cache) need the editor importer.
    for f in proj_files(proj, (".gd", ".glb", ".gltf", ".png", ".jpg", ".jpeg", ".webp", ".svg", ".wav", ".ogg",
                                ".mp3", ".obj", ".fbx", ".blend", ".ttf", ".otf", ".godot", ".gdshader")):
        if f.stat().st_mtime > t:
            if f.suffix == ".gd" and "class_name" not in f.read_text(errors="replace"):
                continue
            return True
    return False


def do_import(proj: Path, timeout: float, force=False, verbose=False) -> int:
    if not force and not needs_import(proj):
        return 0
    print("[import] running the editor importer headless (first run or files changed)...", flush=True)
    rc, out, to, dt = run_godot(["--headless", "--path", str(proj), "--import"], proj, timeout, show_cmd=verbose)
    errs, warns, _, _ = report(out, quiet_prints=True)
    if to:
        print(f"[import] TIMEOUT after {timeout}s", file=sys.stderr)
        return 3
    (proj / ".godot").mkdir(exist_ok=True)
    stamp_path(proj).touch()
    print(f"[import] done in {dt:.1f}s ({len(errs)} errors)")
    return 1 if errs else 0


def cmd_import(a):
    proj = project_dir(a.dir)
    rc = do_import(proj, a.timeout, force=True, verbose=True)
    imported = list((proj / ".godot" / "imported").glob("*")) if (proj / ".godot" / "imported").exists() else []
    print(f"{len(imported)} files in .godot/imported")
    return rc


# ------------------------------------------------------------------ new
KEY = {"A": 65, "D": 68, "W": 87, "S": 83, "E": 69, "J": 74, "SPACE": 32, "LEFT": 4194319, "RIGHT": 4194321,
       "UP": 4194320, "DOWN": 4194322, "ESCAPE": 4194305, "SHIFT": 4194325, "ENTER": 4194309}


def _ev_key(code):
    return f'Object(InputEventKey,"physical_keycode":{code})'


def _ev_joy_axis(axis, val):
    return f'Object(InputEventJoypadMotion,"axis":{axis},"axis_value":{val:.1f})'


def _ev_joy_btn(b):
    return f'Object(InputEventJoypadButton,"button_index":{b})'


def _ev_mouse(b):
    return f'Object(InputEventMouseButton,"button_index":{b})'


INPUTS = {
    "move_left": [_ev_key(KEY["A"]), _ev_key(KEY["LEFT"]), _ev_joy_axis(0, -1)],
    "move_right": [_ev_key(KEY["D"]), _ev_key(KEY["RIGHT"]), _ev_joy_axis(0, 1)],
    "move_forward": [_ev_key(KEY["W"]), _ev_key(KEY["UP"]), _ev_joy_axis(1, -1)],
    "move_back": [_ev_key(KEY["S"]), _ev_key(KEY["DOWN"]), _ev_joy_axis(1, 1)],
    "jump": [_ev_key(KEY["SPACE"]), _ev_joy_btn(0)],
    "attack": [_ev_mouse(1), _ev_key(KEY["J"]), _ev_joy_btn(2)],
    "interact": [_ev_key(KEY["E"]), _ev_joy_btn(3)],
    "sprint": [_ev_key(KEY["SHIFT"]), _ev_joy_btn(4)],
    "pause": [_ev_key(KEY["ESCAPE"]), _ev_joy_btn(6)],
}

RENDERERS = {"forward_plus": "Forward Plus", "mobile": "Mobile", "compatibility": "GL Compatibility"}


def project_godot(name: str, renderer: str, template: str) -> str:
    rm = {"compatibility": "gl_compatibility"}.get(renderer, renderer)
    major_minor = ".".join(godot_version().split(".")[:2])
    inp = []
    for act, evs in INPUTS.items():
        inp.append(f'{act}={{\n"deadzone": 0.2,\n"events": [' + ", ".join(evs) + "]\n}")
    stretch = 'window/stretch/mode="canvas_items"\n' if template == "2d" else ""
    phys3d = '\n[physics]\n\n3d/physics_engine="Jolt Physics"\ncommon/physics_ticks_per_second=60\n' if template == "3d" else \
        "\n[physics]\n\ncommon/physics_ticks_per_second=60\n"
    return f"""; Engine configuration file (generated by gd.py new).
config_version=5

[application]

config/name="{name}"
run/main_scene="res://scenes/main.tscn"
config/features=PackedStringArray("{major_minor}", "{RENDERERS[renderer]}")

[display]

window/size/viewport_width=1280
window/size/viewport_height=720
{stretch}
[input]

{chr(10).join(inp)}
{phys3d}
[rendering]

renderer/rendering_method="{rm}"
renderer/rendering_method.mobile="{'gl_compatibility' if rm == 'gl_compatibility' else 'mobile'}"
textures/canvas_textures/default_texture_filter={0 if template == '2d' else 1}
"""


MAIN_3D = """[gd_scene load_steps=10 format=3]

[ext_resource type="PackedScene" path="res://scenes/player.tscn" id="1_player"]

[sub_resource type="ProceduralSkyMaterial" id="sky_mat"]

[sub_resource type="Sky" id="sky"]
sky_material = SubResource("sky_mat")

[sub_resource type="Environment" id="env"]
background_mode = 2
sky = SubResource("sky")
tonemap_mode = 2
ambient_light_source = 3

[sub_resource type="BoxShape3D" id="floor_shape"]
size = Vector3(40, 1, 40)

[sub_resource type="StandardMaterial3D" id="floor_mat"]
albedo_color = Color(0.35, 0.55, 0.3, 1)

[sub_resource type="BoxMesh" id="floor_mesh"]
material = SubResource("floor_mat")
size = Vector3(40, 1, 40)

[sub_resource type="BoxMesh" id="crate_mesh"]

[sub_resource type="BoxShape3D" id="crate_shape"]

[node name="Main" type="Node3D"]

[node name="WorldEnvironment" type="WorldEnvironment" parent="."]
environment = SubResource("env")

[node name="Sun" type="DirectionalLight3D" parent="."]
transform = Transform3D(0.866, -0.354, 0.354, 0, 0.707, 0.707, -0.5, -0.612, 0.612, 0, 10, 0)
shadow_enabled = true

[node name="Floor" type="StaticBody3D" parent="."]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, -0.5, 0)

[node name="CollisionShape3D" type="CollisionShape3D" parent="Floor"]
shape = SubResource("floor_shape")

[node name="MeshInstance3D" type="MeshInstance3D" parent="Floor"]
mesh = SubResource("floor_mesh")

[node name="Crate" type="StaticBody3D" parent="."]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 2, 0.5, -3)

[node name="CollisionShape3D" type="CollisionShape3D" parent="Crate"]
shape = SubResource("crate_shape")

[node name="MeshInstance3D" type="MeshInstance3D" parent="Crate"]
mesh = SubResource("crate_mesh")

[node name="Player" parent="." instance=ExtResource("1_player")]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0.1, 0)
"""

PLAYER_3D_TSCN = """[gd_scene load_steps=4 format=3]

[ext_resource type="Script" path="res://scripts/player.gd" id="1_script"]

[sub_resource type="CapsuleShape3D" id="shape"]

[sub_resource type="CapsuleMesh" id="mesh"]

[node name="Player" type="CharacterBody3D"]
script = ExtResource("1_script")

[node name="CollisionShape3D" type="CollisionShape3D" parent="."]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 1, 0)
shape = SubResource("shape")

[node name="Visual" type="MeshInstance3D" parent="."]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 1, 0)
mesh = SubResource("mesh")

[node name="CameraPivot" type="Node3D" parent="."]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 1.5, 0)
top_level = true

[node name="Camera3D" type="Camera3D" parent="CameraPivot"]
transform = Transform3D(1, 0, 0, 0, 0.906, 0.423, 0, -0.423, 0.906, 0, 2.5, 5)
current = true
"""

PLAYER_3D_GD = """extends CharacterBody3D
## Third-person character: WASD/arrows/left stick to move (camera-relative), Space to jump.

@export var speed := 5.0
@export var jump_velocity := 4.5
@export var turn_speed := 10.0

var gravity: float = ProjectSettings.get_setting("physics/3d/default_gravity")

@onready var visual: Node3D = $Visual
@onready var camera_pivot: Node3D = $CameraPivot


func _physics_process(delta: float) -> void:
	if not is_on_floor():
		velocity.y -= gravity * delta
	if Input.is_action_just_pressed("jump") and is_on_floor():
		velocity.y = jump_velocity

	var input := Input.get_vector("move_left", "move_right", "move_forward", "move_back")
	var dir := (camera_pivot.global_basis * Vector3(input.x, 0, input.y))
	dir.y = 0
	dir = dir.normalized()
	if dir != Vector3.ZERO:
		velocity.x = dir.x * speed
		velocity.z = dir.z * speed
		var target := atan2(dir.x, dir.z)
		visual.rotation.y = lerp_angle(visual.rotation.y, target, turn_speed * delta)
	else:
		velocity.x = move_toward(velocity.x, 0, speed)
		velocity.z = move_toward(velocity.z, 0, speed)
	move_and_slide()


func _process(_delta: float) -> void:
	camera_pivot.global_position = global_position + Vector3(0, 1.5, 0)
"""

MAIN_2D = """[gd_scene load_steps=5 format=3]

[ext_resource type="PackedScene" path="res://scenes/player.tscn" id="1_player"]

[sub_resource type="RectangleShape2D" id="floor_shape"]
size = Vector2(2000, 40)

[node name="Main" type="Node2D"]

[node name="Background" type="ColorRect" parent="."]
offset_left = -2000.0
offset_top = -2000.0
offset_right = 2000.0
offset_bottom = 2000.0
color = Color(0.15, 0.17, 0.25, 1)

[node name="Floor" type="StaticBody2D" parent="."]
position = Vector2(0, 300)

[node name="CollisionShape2D" type="CollisionShape2D" parent="Floor"]
shape = SubResource("floor_shape")

[node name="Visual" type="ColorRect" parent="Floor"]
offset_left = -1000.0
offset_top = -20.0
offset_right = 1000.0
offset_bottom = 20.0
color = Color(0.3, 0.6, 0.3, 1)

[node name="Player" parent="." instance=ExtResource("1_player")]
position = Vector2(0, 200)
"""

PLAYER_2D_TSCN = """[gd_scene load_steps=3 format=3]

[ext_resource type="Script" path="res://scripts/player.gd" id="1_script"]

[sub_resource type="RectangleShape2D" id="shape"]
size = Vector2(32, 48)

[node name="Player" type="CharacterBody2D"]
script = ExtResource("1_script")

[node name="CollisionShape2D" type="CollisionShape2D" parent="."]
shape = SubResource("shape")

[node name="Visual" type="ColorRect" parent="."]
offset_left = -16.0
offset_top = -24.0
offset_right = 16.0
offset_bottom = 24.0
color = Color(0.95, 0.75, 0.2, 1)

[node name="Camera2D" type="Camera2D" parent="."]
"""

PLAYER_2D_GD = """extends CharacterBody2D
## Side-scroller: A/D or arrows to move, Space to jump.

@export var speed := 260.0
@export var jump_velocity := -480.0

var gravity: float = ProjectSettings.get_setting("physics/2d/default_gravity")


func _physics_process(delta: float) -> void:
	if not is_on_floor():
		velocity.y += gravity * delta
	if Input.is_action_just_pressed("jump") and is_on_floor():
		velocity.y = jump_velocity
	var dir := Input.get_axis("move_left", "move_right")
	if dir != 0.0:
		velocity.x = dir * speed
	else:
		velocity.x = move_toward(velocity.x, 0, speed)
	move_and_slide()
"""

MAIN_EMPTY = """[gd_scene load_steps=2 format=3]

[ext_resource type="Script" path="res://scripts/main.gd" id="1_script"]

[node name="Main" type="Node"]
script = ExtResource("1_script")
"""

MAIN_EMPTY_GD = """extends Node


func _ready() -> void:
	print("Hello from ", name)
"""

TEST_3D = """extends "res://tests/gdtest.gd"
## Run with: python3 gd.py test <project>


func test_main_scene_loads() -> void:
	await load_scene("res://scenes/main.tscn")
	assert_has_node("Player")
	assert_has_node("Floor")


func test_player_moves_forward() -> void:
	await load_scene("res://scenes/main.tscn")
	var player := find("Player") as Node3D
	await wait_physics(30)                      # let it land on the floor
	var start := player.global_position
	await hold("move_forward", 60)              # 1 second at 60 ticks/s
	var moved := start.distance_to(player.global_position)
	assert_gt(moved, 1.0, "player should move > 1 m in 1 s")
	assert_lt(player.global_position.z, start.z, "move_forward goes towards -Z")
"""

TEST_2D = """extends "res://tests/gdtest.gd"
## Run with: python3 gd.py test <project>


func test_player_moves_right() -> void:
	await load_scene("res://scenes/main.tscn")
	var player := find("Player") as Node2D
	await wait_physics(30)
	var start := player.global_position
	await hold("move_right", 60)
	assert_gt(player.global_position.x - start.x, 100.0, "player should move right")
"""

TEST_EMPTY = """extends "res://tests/gdtest.gd"


func test_main_scene_loads() -> void:
	var s := await load_scene("res://scenes/main.tscn")
	assert_not_null(s)
"""


def cmd_new(a):
    d = Path(a.dir).expanduser().resolve()
    if (d / "project.godot").exists() and not a.force:
        die(f"{d}/project.godot already exists (use --force to overwrite the template files)")
    name = a.name or d.name
    for sub in ("scenes", "scripts", "assets", "tests"):
        (d / sub).mkdir(parents=True, exist_ok=True)
    (d / "project.godot").write_text(project_godot(name, a.renderer, a.template))
    files = {}
    if a.template == "3d":
        files = {"scenes/main.tscn": MAIN_3D, "scenes/player.tscn": PLAYER_3D_TSCN,
                 "scripts/player.gd": PLAYER_3D_GD, "tests/test_player.gd": TEST_3D}
    elif a.template == "2d":
        files = {"scenes/main.tscn": MAIN_2D, "scenes/player.tscn": PLAYER_2D_TSCN,
                 "scripts/player.gd": PLAYER_2D_GD, "tests/test_player.gd": TEST_2D}
    else:
        files = {"scenes/main.tscn": MAIN_EMPTY, "scripts/main.gd": MAIN_EMPTY_GD, "tests/test_smoke.gd": TEST_EMPTY}
    for rel, txt in files.items():
        (d / rel).write_text(txt)
    shutil.copy(GDTEST, d / "tests" / "gdtest.gd")
    (d / ".gitignore").write_text(".godot/\n.gdtool/\nbuild/\n*.tmp\n")
    (d / "assets" / ".gitkeep").touch()
    print(f"created {a.template} project '{name}' at {d} (renderer {a.renderer})")
    for rel in ["project.godot"] + list(files) + ["tests/gdtest.gd"]:
        print("  " + rel)
    rc = 0
    if not a.no_import:
        rc = do_import(d, a.timeout, force=True)
    print(f"next: python3 {Path(__file__)} check {d}  &&  ... shot {d}")
    return rc


# ------------------------------------------------------------------ runner based commands
def write_cfg(proj: Path, cfg: dict) -> Path:
    w = work_dir(proj)
    p = w / f"cfg_{os.getpid()}.json"
    p.write_text(json.dumps(cfg))
    return p


EVAL_HEADER = 'extends "{gdtest}"\n# generated by gd.py eval; helpers: find(), dump_tree(), perf(), wait_frames(), hold(), assert_*()\n\n\nfunc run() -> void:\n'


def make_eval_script(proj: Path, code: str, expect: list[str] | None = None) -> Path:
    body = []
    if code:
        code = code.replace("\\n", "\n") if "\n" not in code else code
        lines = code.splitlines()
        # dedent common leading whitespace
        import textwrap
        for ln in textwrap.dedent("\n".join(lines)).splitlines():
            body.append("\t" + ln)
    for ex in expect or []:
        body.append(f"\tassert_true(bool({ex}), {json.dumps('expect: ' + ex)})")
        body.append(f"\tprint({json.dumps('EXPECT ' + ex + ' -> ')}, bool({ex}))")
    if not body:
        body.append("\tpass")
    p = work_dir(proj) / f"eval_{os.getpid()}.gd"
    p.write_text(EVAL_HEADER.format(gdtest=GDTEST.as_posix()) + "\n".join(body) + "\n")
    return p


def parse_inputs(proj: Path, spec: str | None) -> list[dict]:
    """Input script: a file (or inline text with ';' separators). One event per line:
         <tick> press|release|hold|tap <action> [ticks|strength]
       e.g.  0 hold move_forward 60      30 tap jump      90 press move_left 0.5      120 release move_left
       JSON list of {tick, action, pressed, strength} is accepted too."""
    if not spec:
        return []
    p = Path(spec).expanduser()
    text = p.read_text() if p.exists() else spec.replace(";", "\n")
    if text.strip().startswith("["):
        return json.loads(text)
    evs = []
    for n, raw in enumerate(text.splitlines(), 1):
        ln = raw.split("#", 1)[0].strip()
        if not ln:
            continue
        parts = ln.split()
        try:
            tick, verb, action = int(parts[0]), parts[1].lower(), parts[2]
            extra = parts[3] if len(parts) > 3 else None
        except (IndexError, ValueError):
            die(f"inputs line {n}: '{raw}' -> expected '<tick> press|release|hold|tap <action> [arg]'")
        if verb == "press":
            evs.append({"tick": tick, "action": action, "pressed": True, "strength": float(extra or 1.0)})
        elif verb == "release":
            evs.append({"tick": tick, "action": action, "pressed": False})
        elif verb == "hold":
            dur = int(extra or 30)
            evs += [{"tick": tick, "action": action, "pressed": True, "strength": 1.0},
                    {"tick": tick + dur, "action": action, "pressed": False}]
        elif verb == "tap":
            evs += [{"tick": tick, "action": action, "pressed": True, "strength": 1.0},
                    {"tick": tick + 2, "action": action, "pressed": False}]
        else:
            die(f"inputs line {n}: unknown verb '{verb}' (press|release|hold|tap)")
    return evs


def check_actions(proj: Path, evs: list[dict]):
    txt = (proj / "project.godot").read_text()
    sect = txt.split("[input]", 1)[1] if "[input]" in txt else ""
    sect = re.split(r"^\[", sect, flags=re.M)[0] if sect else ""
    known = set(re.findall(r"^([\w.]+)=\{", sect, flags=re.M))
    for e in evs:
        if e["action"] not in known and not e["action"].startswith("ui_"):
            print(f"warning: action '{e['action']}' is not in project.godot [input] (known: {', '.join(sorted(known)) or 'none'})")


def scene_session(a, proj: Path, *, render: bool, cfg_extra: dict, movie: Path | None = None):
    if not a.no_import:
        rc = do_import(proj, a.timeout)
        if rc == 3:
            return 3, ""
    cfg = {"mode": "scene", "scene": res_path(proj, a.scene), "frames": a.frames}
    evs = parse_inputs(proj, getattr(a, "inputs", None))
    if evs:
        check_actions(proj, evs)
        cfg["inputs"] = evs
    code = getattr(a, "code", None)
    expect = getattr(a, "expect", None)
    if code or expect:
        cfg["eval_script"] = str(make_eval_script(proj, code or "", expect))
        # the eval may wait as many frames as --timeout allows at 60 fps (never fewer than the runner's 36000): a long
        # game test asked for 900 s was cut at 600 s of frames
        cfg["eval_timeout"] = max(36000, int(getattr(a, "timeout", 120) or 120) * 60)
    if getattr(a, "tree", False):
        cfg["tree"] = True
        cfg["depth"] = a.depth
    if getattr(a, "perf", False):
        cfg["perf"] = True
    for flag in ("debug_collisions", "debug_navigation", "debug_paths"):
        if getattr(a, flag, False):
            cfg[flag] = True
    cfg.update(cfg_extra)
    cfgp = write_cfg(proj, cfg)
    args = ["--path", str(proj), "--no-header"]
    if not render:
        args.append("--headless")
    else:
        args += ["--position", a.position] if getattr(a, "position", None) else []
    if movie:
        args += ["--write-movie", str(movie)]
    if a.fixed_fps > 0:
        args += ["--fixed-fps", str(a.fixed_fps)]
    if getattr(a, "renderer", None):
        args += ["--rendering-method", {"compatibility": "gl_compatibility"}.get(a.renderer, a.renderer)]
    for flag in ("debug_collisions", "debug_navigation", "debug_paths"):
        if getattr(a, flag, False):
            args.append("--" + flag.replace("_", "-"))
    if getattr(a, "godot_verbose", False):
        args.append("--verbose")
    if getattr(a, "log", None):
        args += ["--log-file", str(Path(a.log).expanduser().resolve())]
    args += list(getattr(a, "godot_arg", None) or [])
    args += ["--script", str(RUNNER), "--", str(cfgp)]
    override = None
    if render and getattr(a, "size", None):
        override = _write_override(proj, a.size)
    try:
        rc, out, to, dt = run_godot(args, proj, a.timeout, hang_trace=not getattr(a, "no_hang_trace", False))
    finally:
        if override:
            _restore_override(proj, override)
        if not a.keep_tmp:
            for f in (cfgp, Path(cfg.get("eval_script", "/nonexistent"))):
                try:
                    f.unlink()
                except OSError:
                    pass
    if a.raw:
        print(out)
    errs, warns, prints, markers = report(out, max_prints=a.max_lines, ignore=IGNORE_ALWAYS)
    for m in markers:
        if m.startswith("GDTOOL_DONE") or m.startswith("GDTOOL_INPUT") and a.verbose:
            print(m)
    print(f"--- {dt:.1f}s wall, exit {rc}{', TIMEOUT' if to else ''} ---")
    if to:
        print(f"TIMEOUT after {a.timeout}s: the game never finished. Likely an infinite loop in "
              "_process/_physics_process/_ready, a while loop waiting on something that never happens, "
              "or an await that never resumes. Last lines of output:")
        before, _, trace = out.partition("GDTOOL_HANG_TRACE_BEGIN")
        for ln in before.strip().splitlines()[-15:]:
            print("   " + ln)
        frames = [ln.strip() for ln in trace.splitlines() if "Frame " in ln or re.match(r"^(debug> )*\w+: ", ln)]
        if frames:
            print("HANG TRACE (where the script was stuck when we interrupted it):")
            seen = []
            for ln in frames:
                ln = re.sub(r"^(debug> )+", "", ln)
                if ln not in seen:
                    seen.append(ln)
                    print("   " + ln)
        return 3, out
    if any(m.startswith("GDTOOL_BREAK_LOOP") for m in markers):
        print("STOPPED: the script hit a debugger break again right after continuing (typically stack overflow "
              "= infinite recursion, e.g. a signal handler that re-emits its own signal, or a setter/getter "
              "calling itself). gd.py killed it. The BREAK line above has the file:line.")
        return 3, out
    if any(x["kind"] == "CRASH" for x in errs) or (rc is not None and rc < 0):
        print("CRASH: Godot died (see C++ backtrace above with --raw). Common causes: freeing a node "
              "while it is used, recursion/stack overflow, GPU driver issues with --rendering-method.")
        return 3, out
    done = any(m.startswith("GDTOOL_DONE") for m in markers)
    if not done:
        print("note: runner did not reach the end (the game called get_tree().quit() itself, or crashed).")
    fail = rc != 0 or bool(errs)
    if getattr(a, "allow_errors", False) and rc == 0:
        fail = False
    return (1 if fail else 0), out


IGNORE_ALWAYS = ()


def _write_override(proj: Path, size: str):
    m = re.fullmatch(r"(\d+)x(\d+)", size)
    if not m:
        die("--size must look like 640x360")
    ov = proj / "override.cfg"
    backup = None
    if ov.exists():
        backup = ov.read_text()
    w, h = m.groups()
    txt = (backup or "") + f"\n[display]\nwindow/size/viewport_width={w}\nwindow/size/viewport_height={h}\n" \
        f"window/size/window_width_override=0\nwindow/size/window_height_override=0\n"
    ov.write_text(txt)
    return {"backup": backup}


def _restore_override(proj: Path, state):
    ov = proj / "override.cfg"
    if state["backup"] is None:
        ov.unlink(missing_ok=True)
    else:
        ov.write_text(state["backup"])


def cmd_run(a):
    proj = project_dir(a.dir)
    rc, _ = scene_session(a, proj, render=False, cfg_extra={})
    return rc


def cmd_eval(a):
    proj = project_dir(a.dir)
    if a.code == "-":
        a.code = sys.stdin.read()
    elif a.code and a.code.endswith(".gd") and "\n" not in a.code and Path(a.code).expanduser().is_file():
        a.code = Path(a.code).expanduser().read_text()
    rc, _ = scene_session(a, proj, render=False, cfg_extra={})
    return rc


def cmd_tree(a):
    proj = project_dir(a.dir)
    a.tree = True
    rc, _ = scene_session(a, proj, render=False, cfg_extra={})
    return rc


def _have_display() -> bool:
    return bool(os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY"))


def cmd_shot(a):
    proj = project_dir(a.dir)
    env_note = ""
    if not _have_display():
        if shutil.which("xvfb-run") and not os.environ.get("GDTOOL_IN_XVFB"):
            print("no DISPLAY: re-running inside xvfb-run")
            os.environ["GDTOOL_IN_XVFB"] = "1"
            cmd = ["xvfb-run", "-a", "-s", "-screen 0 1920x1080x24", sys.executable, __file__] + sys.argv[1:]
            return subprocess.call(cmd)
        die("rendering needs a display: set DISPLAY (e.g. DISPLAY=:0) or install xvfb (xvfb-run). "
            "--headless cannot render (the movie writer crashes with the dummy renderer).")
    out_dir = Path(a.out).expanduser().resolve() if a.out else work_dir(proj) / "shots" / time.strftime("%Y%m%d-%H%M%S")
    if out_dir.exists():
        for f in out_dir.glob("frame*.png"):
            f.unlink()
    out_dir.mkdir(parents=True, exist_ok=True)
    rc, out = scene_session(a, proj, render=True, cfg_extra={}, movie=out_dir / "frame.png")
    frames = sorted(out_dir.glob("frame*.png"))
    for wav in out_dir.glob("*.wav"):
        wav.unlink()
    if not frames:
        print("no frames were written. Check the errors above; rendering needs a working GPU driver "
              "(try --renderer compatibility).")
        return rc or 1
    if a.every:
        every = a.every
        pick = frames[::every]
        if frames[-1] not in pick:
            pick.append(frames[-1])
    else:
        n = min(a.tiles, len(frames))
        idx = sorted({round(i * (len(frames) - 1) / max(1, n - 1)) for i in range(n)})
        pick = [frames[i] for i in idx]
        every = max(1, (len(frames) - 1) // max(1, n - 1))
    sheet = out_dir / "contact_sheet.png"
    ok = contact_sheet(pick, sheet, a.cols, a.thumb)
    print(f"frames: {len(frames)} PNGs in {out_dir}  (frame N = N/{a.fixed_fps or 60} s)")
    print(f"last frame: {frames[-1]}")
    if ok:
        print(f"contact sheet: {sheet}  ({len(pick)} tiles, every {every} frames)  <- open this image to see the game")
    if a.video:
        vid = Path(a.video).expanduser().resolve()
        if shutil.which("ffmpeg"):
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(a.fixed_fps or 60), "-i",
                            str(out_dir / "frame%08d.png"), "-pix_fmt", "yuv420p", "-vf",
                            "scale=trunc(iw/2)*2:trunc(ih/2)*2", str(vid)], check=False)
            print(f"video: {vid}")
        else:
            print("video skipped: ffmpeg not installed")
    if not a.keep_frames:
        keep = set(pick) | {frames[-1]}
        removed = 0
        for f in frames:
            if f not in keep:
                f.unlink()
                removed += 1
        if removed:
            print(f"(deleted {removed} unpicked frames; use --keep-frames to keep all)")
    return rc


def contact_sheet(pngs: list[Path], out: Path, cols: int, thumb: int) -> bool:
    if shutil.which("ffmpeg"):
        tmp = Path(tempfile.mkdtemp(prefix="gdsheet_"))
        try:
            for i, f in enumerate(pngs):
                label = f.stem.replace("frame", "").lstrip("0") or "0"
                vf = f"scale={thumb}:-2,drawtext=text='f{label}':x=6:y=6:fontsize=18:fontcolor=white:box=1:boxcolor=black@0.6:boxborderw=4"
                r = subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(f), "-vf", vf,
                                    str(tmp / f"t{i:04d}.png")], capture_output=True, text=True)
                if r.returncode != 0:  # drawtext unavailable (no fontconfig) -> plain scale
                    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(f), "-vf",
                                    f"scale={thumb}:-2", str(tmp / f"t{i:04d}.png")], check=True)
            rows = (len(pngs) + cols - 1) // cols
            c = min(cols, len(pngs))
            r = subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(tmp / "t%04d.png"), "-vf",
                                f"tile={c}x{rows}:padding=4:margin=4:color=0x202020", "-frames:v", "1",
                                "-update", "1", str(out)], capture_output=True, text=True)
            if r.returncode == 0:
                return True
            print("ffmpeg tile failed: " + r.stderr.strip()[:300])
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
    # fallback: let Godot build it (Image API), no labels
    script = Path(tempfile.mkdtemp(prefix="gdsheet_")) / "sheet.gd"
    script.write_text("""extends SceneTree
func _initialize():
	var a := OS.get_cmdline_user_args()
	var out: String = a[0]; var cols := int(a[1]); var tw := int(a[2])
	var imgs := []
	for p in a.slice(3):
		var im := Image.load_from_file(p)
		im.resize(tw, int(im.get_height() * float(tw) / im.get_width()))
		im.convert(Image.FORMAT_RGB8)
		imgs.append(im)
	var th: int = imgs[0].get_height()
	var rows := int(ceil(imgs.size() / float(cols)))
	var sheet := Image.create(cols * (tw + 4) + 4, rows * (th + 4) + 4, false, Image.FORMAT_RGB8)
	sheet.fill(Color(0.12, 0.12, 0.12))
	for i in imgs.size():
		sheet.blit_rect(imgs[i], Rect2i(0, 0, tw, th), Vector2i(4 + (i % cols) * (tw + 4), 4 + (i / cols) * (th + 4)))
	sheet.save_png(out)
	quit()
""")
    rc, out_txt, to, _ = run_godot(["--headless", "--no-header", "--script", str(script), "--", str(out), str(cols),
                                    str(thumb)] + [str(p) for p in pngs], None, 120, show_cmd=False)
    shutil.rmtree(script.parent, ignore_errors=True)
    return out.exists()


# ------------------------------------------------------------------ check
def cmd_check(a):
    proj = project_dir(a.dir)
    rc_imp = 0
    if not a.no_import:
        rc_imp = do_import(proj, a.timeout)
    exts = (".gd",) if a.scripts_only else (".gd", ".tscn", ".tres", ".scn", ".res")
    files = [res_path(proj, str(f)) for f in proj_files(proj, exts)]
    if a.exclude:
        files = [f for f in files if not any(x in f for x in a.exclude)]
    if not files:
        print("nothing to check")
        return 0
    cfg = {"mode": "check", "files": files, "instantiate": not a.no_instantiate}
    cfgp = write_cfg(proj, cfg)
    rc, out, to, dt = run_godot(["--headless", "--no-header", "--path", str(proj), "--script", str(RUNNER), "--",
                                 str(cfgp)], proj, a.timeout, show_cmd=a.verbose, hang_trace=a.warnings)
    cfgp.unlink(missing_ok=True)
    if a.raw:
        print(out)
    issues, prints, markers = parse_log(out)
    bad = [m.split(" ", 2)[2] for m in markers if m.startswith("GDTOOL_CHECK FAIL")]
    okn = sum(1 for m in markers if m.startswith("GDTOOL_CHECK ok"))
    real = [x for x in dedupe_load_errors(issues) if is_error(x["kind"])]
    if a.warnings:
        for x in dedupe_load_errors(issues):
            if not is_error(x["kind"]) and "gdtool/" not in x["loc"]:
                print(f"{x['loc']}: {x['kind']}: {x['msg']}")
    for x in real:
        print(f"{x['loc']}: {x['kind']}: {x['msg']}")
    if prints and a.verbose:
        print("--- output from _init()/tool scripts ---")
        print("\n".join(prints[:50]))
    if to:
        print(f"TIMEOUT after {a.timeout}s while loading (a tool script or _init() loops forever?)")
        return 3
    print(f"checked {okn + len(bad)} files: {okn} ok, {len(bad)} with errors ({dt:.1f}s)")
    for b in bad:
        print(f"  FAIL {b}")
    return 1 if (bad or real or rc_imp == 1) else 0


# ------------------------------------------------------------------ test
def cmd_test(a):
    proj = project_dir(a.dir)
    tdir = proj / a.tests_dir
    tdir.mkdir(exist_ok=True)
    base = tdir / "gdtest.gd"
    if not base.exists() or a.update_base:
        shutil.copy(GDTEST, base)
        print(f"installed {base.relative_to(proj)} (test base class)")
    tests = [res_path(proj, str(f)) for f in sorted(tdir.rglob("test_*.gd"))]
    if a.files:
        tests = [res_path(proj, f) for f in a.files]
    if not tests:
        print(f"no tests found: create {a.tests_dir}/test_<name>.gd with  extends \"res://{a.tests_dir}/gdtest.gd\"  "
              "and func test_<case>() -> void: ...")
        return 1
    if not a.no_import:
        if do_import(proj, a.timeout) == 3:
            return 3
    cfg = {"mode": "test", "tests": tests, "filter": a.filter or "", "test_timeout": a.test_timeout}
    cfgp = write_cfg(proj, cfg)
    args = ["--path", str(proj), "--no-header", "--headless", "--fixed-fps", str(a.fixed_fps),
            "--script", str(RUNNER), "--", str(cfgp)]
    rc, out, to, dt = run_godot(args, proj, a.timeout, show_cmd=a.verbose)
    cfgp.unlink(missing_ok=True)
    if a.raw:
        print(out)
    errs, warns, prints, markers = report(out, max_prints=a.max_lines, quiet_prints=not a.verbose)
    summary = ""
    for m in markers:
        if m.startswith("GDTOOL_TEST "):
            print(m.replace("GDTOOL_TEST ", ""))
        elif m.startswith("GDTOOL_TESTS"):
            summary = m.replace("GDTOOL_TESTS ", "")
    if to:
        print(f"TIMEOUT after {a.timeout}s (a test hangs; run one with --filter NAME)")
        return 3
    print(f"=== {summary or 'no summary (runner crashed?)'} ({dt:.1f}s) ===")
    return 0 if rc == 0 and summary and "failed=0" in summary else 1


# ------------------------------------------------------------------ export
PLATFORMS = {
    "linux": ("Linux", "Linux", "{name}.x86_64", "linux_release.x86_64"),
    "windows": ("Windows Desktop", "Windows Desktop", "{name}.exe", "windows_release_x86_64.exe"),
    "web": ("Web", "Web", "index.html", "web_nothreads_release.zip"),
    "mac": ("macOS", "macOS", "{name}.zip", "macos.zip"),
    "android": ("Android", "Android", "{name}.apk", "android_release.apk"),
}

PRESET_OPTIONS = {
    "linux": {"binary_format/embed_pck": "false", "binary_format/architecture": '"x86_64"'},
    "windows": {"binary_format/embed_pck": "false", "binary_format/architecture": '"x86_64"',
                "application/modify_resources": "false"},
    "web": {"variant/extensions_support": "false", "variant/thread_support": "false",
            "html/export_icon": "true", "progressive_web_app/enabled": "false"},
    "mac": {}, "android": {},
}


def read_presets(path: Path):
    """Return list of (header, body_lines) sections preserving text."""
    if not path.exists():
        return []
    secs, cur = [], None
    for ln in path.read_text().splitlines():
        if ln.startswith("[") and ln.endswith("]"):
            cur = [ln, []]
            secs.append(cur)
        elif cur is not None:
            cur[1].append(ln)
    return secs


def cmd_export(a):
    proj = project_dir(a.dir)
    pname, platform, fname, template = PLATFORMS[a.target]
    ver = godot_version()
    tdir = Path.home() / ".local/share/godot/export_templates" / ver
    if a.target in ("linux", "windows", "web") and not (tdir / template).exists():
        die(f"export template missing: {tdir / template}\n  Download Godot_v{ver.replace('.stable', '')}-stable_export_templates.tpz "
            f"from https://godotengine.org/download/archive/ , unzip it, and move the 'templates/' folder contents to {tdir}/")
    name = re.sub(r"[^\w.-]+", "_", _project_name(proj)) or "game"
    out = Path(a.out).expanduser().resolve() if a.out else proj / "build" / a.target / fname.format(name=name)
    out.parent.mkdir(parents=True, exist_ok=True)
    # keep Godot's importer out of build folders (web exports contain .png files)
    try:
        top = proj / out.relative_to(proj).parts[0]
        if top.is_dir() and top != proj:
            (top / ".gdignore").touch()
    except ValueError:
        pass
    presets_path = proj / "export_presets.cfg"
    secs = read_presets(presets_path)
    idx = None
    for s in secs:
        m = re.fullmatch(r"\[preset\.(\d+)\]", s[0])
        if m and any(l.strip() == f'name="{a.preset or pname}"' for l in s[1]):
            idx = int(m.group(1))
    if idx is None:
        n = max([int(m.group(1)) for s in secs if (m := re.fullmatch(r"\[preset\.(\d+)\]", s[0]))] + [-1]) + 1
        rel_out = os.path.relpath(out, proj)
        opts = "\n".join(f"{k}={v}" for k, v in PRESET_OPTIONS[a.target].items())
        block = f"""
[preset.{n}]

name="{a.preset or pname}"
platform="{platform}"
runnable=true
dedicated_server=false
custom_features=""
export_filter="all_resources"
include_filter=""
exclude_filter="tests/*, .gdtool/*, build/*"
export_path="{rel_out}"
encryption_include_filters=""
encryption_exclude_filters=""
encrypt_pck=false
encrypt_directory=false

[preset.{n}.options]

{opts}
"""
        with open(presets_path, "a") as fh:
            fh.write(block)
        print(f"added preset '{a.preset or pname}' to export_presets.cfg")
    if not a.no_import:
        if do_import(proj, a.timeout) == 3:
            return 3
    mode = "--export-debug" if a.debug else "--export-release"
    rc, outtxt, to, dt = run_godot(["--headless", "--path", str(proj), mode, a.preset or pname, str(out)], proj, a.timeout)
    errs, warns, prints, markers = report(outtxt, quiet_prints=not a.verbose)
    files = sorted(out.parent.glob("*"))
    print(f"--- export {a.target} in {dt:.1f}s, exit {rc} ---")
    for f in files:
        if f.is_file():
            print(f"  {f}  {f.stat().st_size / 1048576:.2f} MB")
    if rc != 0 or not out.exists():
        print("EXPORT FAILED. Typical causes: missing export templates, preset name mismatch, "
              "or script errors (run gd.py check first). Use --verbose for the full log.")
        return 1
    if a.target == "linux":
        print(f"run it: {out} --headless --quit-after 60   (or without --headless to see it)")
    if a.target == "web":
        print(f"serve it: python3 -m http.server 8000 -d {out.parent}   then open http://localhost:8000/ "
              "(no-threads build, so no COOP/COEP headers needed)")
    return 0


def _project_name(proj: Path) -> str:
    m = re.search(r'^config/name="([^"]*)"', (proj / "project.godot").read_text(), flags=re.M)
    return m.group(1) if m else proj.name


# ------------------------------------------------------------------ docs
def api_json() -> dict:
    ver = godot_version()
    p = CACHE / ver / "extension_api.json"
    if not p.exists():
        p.parent.mkdir(parents=True, exist_ok=True)
        print(f"[docs] dumping the {ver} API reference once to {p} ...", file=sys.stderr)
        subprocess.run([godot_bin(), "--headless", "--dump-extension-api-with-docs"], cwd=str(p.parent),
                       capture_output=True, timeout=180)
        if not p.exists():
            die("could not dump extension_api.json (needs an editor build of Godot)")
    return json.loads(p.read_text())


def bb(s: str) -> str:
    if not s:
        return ""
    s = re.sub(r"\[codeblocks\](.*?)\[/codeblocks\]",
               lambda m: (re.search(r"\[gdscript\](.*?)\[/gdscript\]", m.group(1), re.S) or m).group(1), s, flags=re.S)
    s = re.sub(r"\[/?codeblock[^\]]*\]", "\n", s)
    s = re.sub(r"\[(method|member|signal|constant|enum|annotation|theme_item) ([^\]]+)\]",
               lambda m: m.group(2) + ("()" if m.group(1) == "method" else ""), s)
    s = re.sub(r"\[param ([^\]]+)\]", r"\1", s)
    s = re.sub(r"\[/?(code|b|i|kbd|u|br)\]", "`", s).replace("``", "")
    s = re.sub(r"\[url=([^\]]+)\]([^\[]*)\[/url\]", r"\2 (\1)", s)
    s = re.sub(r"\[([A-Za-z@][A-Za-z0-9_]*)\]", r"\1", s)
    return s.strip()


def _sig(m: dict) -> str:
    args = []
    for x in m.get("arguments", []):
        t = f"{x['name']}: {x['type']}"
        if "default_value" in x:
            t += f" = {x['default_value']}"
        args.append(t)
    if m.get("is_vararg"):
        args.append("...")
    ret = (m.get("return_value") or {}).get("type") or m.get("return_type") or "void"
    q = []
    if m.get("is_static"):
        q.append("static")
    if m.get("is_virtual"):
        q.append("virtual")
    if m.get("is_const"):
        q.append("const")
    return f"{m['name']}({', '.join(args)}) -> {ret}" + (f"  [{' '.join(q)}]" if q else "")


def cmd_docs(a):
    api = api_json()
    classes = {c["name"]: c for c in api["classes"]}
    builtins = {c["name"]: c for c in api["builtin_classes"]}
    utils = {u["name"]: u for u in api["utility_functions"]}
    singletons = {s["name"]: s["type"] for s in api.get("singletons", [])}
    q = a.query
    if a.search:
        term = q.lower()
        hits = []
        for c in list(classes.values()) + list(builtins.values()):
            if term in c["name"].lower():
                hits.append(f"class   {c['name']}")
            for kind in ("methods", "properties", "signals", "constants", "members"):
                for m in c.get(kind, []) or []:
                    if term in m["name"].lower():
                        hits.append(f"{kind[:-1]:8s}{c['name']}.{m['name']}")
        for u in utils:
            if term in u.lower():
                hits.append(f"global  @GlobalScope.{u}")
        for h in hits[:a.limit]:
            print(h)
        if len(hits) > a.limit:
            print(f"... {len(hits) - a.limit} more (--limit N)")
        return 0 if hits else 1
    cls, _, member = q.partition(".")
    if cls in ("@GlobalScope", "GlobalScope", "global") or (not member and cls in utils):
        name = member or cls
        if name in utils:
            u = utils[name]
            print(f"@GlobalScope.{_sig(u)}\n\n{bb(u.get('description', ''))}")
            return 0
        print("global functions: " + ", ".join(sorted(utils)))
        return 0
    if cls in singletons and cls not in classes:
        cls = singletons[cls]
    c = classes.get(cls) or builtins.get(cls)
    if c is None:
        close = [n for n in list(classes) + list(builtins) if n.lower() == cls.lower() or cls.lower() in n.lower()][:15]
        legacy = {"KinematicBody": "CharacterBody3D", "KinematicBody2D": "CharacterBody2D", "Spatial": "Node3D",
                  "AnimationTreePlayer": "AnimationTree", "Position3D": "Marker3D", "Position2D": "Marker2D",
                  "Tween (node)": "create_tween()", "PoolStringArray": "PackedStringArray", "YSort": "Node2D.y_sort_enabled",
                  "VisibilityNotifier": "VisibleOnScreenNotifier3D", "ARVROrigin": "XROrigin3D", "Navigation": "NavigationServer3D",
                  "RayCast": "RayCast3D", "Area": "Area3D", "RigidBody": "RigidBody3D", "StaticBody": "StaticBody3D",
                  "MeshInstance": "MeshInstance3D", "Camera": "Camera3D", "Light": "Light3D", "Particles": "GPUParticles3D",
                  "CollisionShape": "CollisionShape3D", "ImageTexture.create_from_image": "ImageTexture.create_from_image (static)"}
        if cls in legacy:
            print(f"'{cls}' is Godot 3 API. In Godot 4 use: {legacy[cls]}")
        else:
            print(f"no class '{cls}'." + (f" Did you mean: {', '.join(close)}" if close else ""))
        return 1
    # inheritance chain
    chain, cur = [], c
    while cur is not None:
        chain.append(cur)
        cur = classes.get(cur.get("inherits", ""))
    if member:
        for cc in chain:
            for kind in ("methods", "properties", "signals", "constants", "members", "constructors", "operators"):
                for m in cc.get(kind, []) or []:
                    if m.get("name") == member:
                        where = f"{cc['name']}.{member}" + (f"  (inherited by {c['name']})" if cc is not c else "")
                        if kind == "methods":
                            print(f"method  {where}\n  {_sig(m)}")
                        elif kind == "properties":
                            acc = f"  setter={m.get('setter', '')} getter={m.get('getter', '')}"
                            print(f"property  {where}: {m.get('type')}\n {acc}")
                        elif kind == "signals":
                            args = ", ".join(f"{x['name']}: {x['type']}" for x in m.get("arguments", []))
                            print(f"signal  {where}({args})")
                        else:
                            print(f"{kind[:-1]}  {where} = {m.get('value', m.get('type', ''))}")
                        print("\n" + (bb(m.get("description", "")) or "(no description in this build)"))
                        return 0
            for e in cc.get("enums", []) or []:
                if e["name"] == member:
                    print(f"enum {cc['name']}.{member}: " + ", ".join(f"{v['name']}={v['value']}" for v in e["values"]))
                    return 0
        print(f"'{member}' not found on {cls} or its parents ({' > '.join(x['name'] for x in chain)}). "
              f"Try: gd.py docs --search {member}")
        return 1
    print(f"{c['name']}" + (" < " + " < ".join(x["name"] for x in chain[1:]) if len(chain) > 1 else ""))
    if c.get("brief_description"):
        print(bb(c["brief_description"]))
    if a.full and c.get("description"):
        print("\n" + bb(c["description"]))
    props = c.get("properties") or c.get("members") or []
    if props:
        print("\nproperties:")
        for p in props:
            print(f"  {p['name']}: {p.get('type')}")
    if c.get("constructors"):
        print("\nconstructors:")
        for k in c["constructors"]:
            print(f"  {c['name']}(" + ", ".join(f"{x['name']}: {x['type']}" for x in k.get("arguments", [])) + ")")
    accessors = {p.get(k) for p in props for k in ("setter", "getter")} - {None, ""}
    ms = [m for m in c.get("methods", []) or [] if (a.virtual or not m.get("is_virtual"))
          and (a.full or m["name"] not in accessors)]
    if ms:
        print("\nmethods:" + ("" if a.full else "  (property setters/getters hidden; --full shows them)"))
        for m in ms:
            print("  " + _sig(m))
    if c.get("signals"):
        print("\nsignals:")
        for s in c["signals"]:
            print(f"  {s['name']}(" + ", ".join(f"{x['name']}: {x['type']}" for x in s.get("arguments", [])) + ")")
    if c.get("enums"):
        print("\nenums:")
        for e in c["enums"]:
            vals = ", ".join(v["name"] for v in e["values"][:12]) + (" ..." if len(e["values"]) > 12 else "")
            print(f"  {e['name']}: {vals}")
    if c.get("constants") and a.full:
        print("\nconstants:")
        for k in c["constants"]:
            print(f"  {k['name']} = {k.get('value')}")
    if len(chain) > 1:
        print(f"\n(+ inherited members from {', '.join(x['name'] for x in chain[1:])}; "
              f"`gd.py docs {chain[1]['name']}` to list them, `gd.py docs {c['name']}.<member>` for details)")
    return 0


# ------------------------------------------------------------------ doctor
def cmd_doctor(a):
    ok = True
    g = godot_bin()
    ver = godot_version()
    print(f"godot: {g}  version {ver}")
    print(f"display: {os.environ.get('DISPLAY') or os.environ.get('WAYLAND_DISPLAY') or 'NONE (shot needs xvfb-run)'}")
    print(f"xvfb-run: {shutil.which('xvfb-run') or 'not installed'}")
    print(f"ffmpeg: {shutil.which('ffmpeg') or 'not installed (contact sheet falls back to Godot, no labels; no --video)'}")
    tdir = Path.home() / ".local/share/godot/export_templates" / ver
    if tdir.exists():
        print(f"export templates: {tdir}: " + ", ".join(sorted(p.name for p in tdir.iterdir())))
    else:
        print(f"export templates: MISSING ({tdir})")
        ok = False
    try:
        mem = {l.split(":")[0]: int(l.split()[1]) for l in open("/proc/meminfo") if ":" in l}
        print(f"memory available: {mem.get('MemAvailable', 0) / 1048576:.1f} GB (Godot run ~0.3-0.8 GB)")
    except OSError:
        pass
    return 0 if ok else 1


# ------------------------------------------------------------------ cli
def main(argv=None):
    ap = argparse.ArgumentParser(prog="gd.py", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    def common(p, timeout=120):
        p.add_argument("--timeout", type=float, default=timeout, help=f"kill Godot after N seconds (default {timeout})")
        p.add_argument("--verbose", action="store_true", help="show the godot command and more output")
        p.add_argument("--raw", action="store_true", help="also print the raw Godot output")

    def session(p, frames=60):
        p.add_argument("dir", help="project folder (contains project.godot)")
        p.add_argument("--scene", help="scene to run (res://..., or a path); default = main scene")
        p.add_argument("--frames", type=int, default=frames, help=f"frames to run before eval/quit (default {frames})")
        p.add_argument("--fixed-fps", type=int, default=60, help="deterministic frame delta (default 60; 0 = real time)")
        p.add_argument("--inputs", help="input replay: file or inline '0 hold move_forward 60; 70 tap jump'")
        p.add_argument("--expect", action="append", help="GDScript bool expression checked at the end, e.g. "
                       "\"find('Player').position.z < -1\" (repeatable; exit 1 if false)")
        p.add_argument("--tree", action="store_true", help="dump the scene tree at the end")
        p.add_argument("--depth", type=int, default=12, help="max depth for --tree / tree")
        p.add_argument("--perf", action="store_true", help="print Performance monitors at the end")
        p.add_argument("--debug-collisions", action="store_true", help="draw collision shapes (visible in shot)")
        p.add_argument("--debug-navigation", action="store_true")
        p.add_argument("--debug-paths", action="store_true")
        p.add_argument("--godot-verbose", action="store_true", help="pass --verbose to Godot (very chatty engine log)")
        p.add_argument("--log", help="also write Godot's log to this file")
        p.add_argument("--godot-arg", action="append", help="extra raw argument for godot (repeatable)")
        p.add_argument("--max-lines", type=int, default=150, help="max print() lines shown (default 150)")
        p.add_argument("--allow-errors", action="store_true", help="exit 0 even if errors were logged")
        p.add_argument("--no-import", action="store_true", help="skip the automatic import step")
        p.add_argument("--keep-tmp", action="store_true", help="keep generated config/eval scripts in .gdtool/")
        p.add_argument("--no-hang-trace", action="store_true", help="do not run with the local debugger (-d)")
        common(p)

    p = sub.add_parser("new", help="scaffold a project")
    p.add_argument("dir")
    p.add_argument("--template", choices=["3d", "2d", "empty"], default="3d")
    p.add_argument("--name")
    p.add_argument("--renderer", choices=["forward_plus", "mobile", "compatibility"], default="forward_plus",
                   help="forward_plus (desktop, best), mobile, compatibility (OpenGL; web + old GPUs)")
    p.add_argument("--force", action="store_true")
    p.add_argument("--no-import", action="store_true")
    p.add_argument("--timeout", type=float, default=180)
    p.set_defaults(fn=cmd_new)

    p = sub.add_parser("check", help="load every script/scene and report errors as file:line")
    p.add_argument("dir")
    p.add_argument("--scripts-only", action="store_true")
    p.add_argument("--no-instantiate", action="store_true", help="load scenes but do not instantiate them")
    p.add_argument("--warnings", action="store_true", help="also report GDScript warnings (unused vars, "
                   "narrowing conversions, shadowing...) - runs with the debugger enabled")
    p.add_argument("--exclude", action="append", help="skip res paths containing this text (repeatable)")
    p.add_argument("--no-import", action="store_true")
    common(p, 180)
    p.set_defaults(fn=cmd_check)

    p = sub.add_parser("import", help="run the (re)import step headless (after adding/changing assets)")
    p.add_argument("dir")
    common(p, 600)
    p.set_defaults(fn=cmd_import)

    p = sub.add_parser("run", help="run headless for N frames; summarize prints/errors")
    session(p, 120)
    p.set_defaults(fn=cmd_run)

    p = sub.add_parser("eval", help="run GDScript statements against the running scene after N frames")
    p.add_argument("dir")
    p.add_argument("code", help="GDScript statements (use \\n or real newlines), '-' for stdin, or a .gd file. "
                   "Available: scene, tree, find(), find_all(), dump_tree(), perf(), wait_frames(), hold(), assert_*()")
    sess = argparse.ArgumentParser(add_help=False)
    session(sess, 1)
    for act in sess._actions:
        if act.dest not in ("help", "dir"):
            p._add_action(act)
    p.set_defaults(fn=cmd_eval)

    p = sub.add_parser("tree", help="dump the scene tree (types, positions, scripts, animation names)")
    session(p, 1)
    p.set_defaults(fn=cmd_tree)

    p = sub.add_parser("shot", help="render real frames (needs a display) + contact sheet PNG")
    session(p, 120)
    p.add_argument("--every", type=int, default=0, help="tile every K-th frame (default: --tiles evenly spaced)")
    p.add_argument("--tiles", type=int, default=12, help="number of evenly spaced tiles incl. first+last (default 12)")
    p.add_argument("--size", default="640x360", help="render size WxH (default 640x360)")
    p.add_argument("--cols", type=int, default=4)
    p.add_argument("--thumb", type=int, default=320, help="tile width in px")
    p.add_argument("--out", help="output folder (default <proj>/.gdtool/shots/<time>)")
    p.add_argument("--video", help="also encode an mp4 (ffmpeg)")
    p.add_argument("--keep-frames", action="store_true", help="keep every PNG, not only the picked ones")
    p.add_argument("--renderer", choices=["forward_plus", "mobile", "compatibility"])
    p.add_argument("--position", default="20000,20000", help="window position; default off-screen so it does not pop up")
    p.set_defaults(fn=cmd_shot)

    p = sub.add_parser("test", help="run tests/test_*.gd headless (exit 1 on failure)")
    p.add_argument("dir")
    p.add_argument("files", nargs="*", help="specific test files (default: all tests/test_*.gd)")
    p.add_argument("--filter", help="only tests whose name or file contains this")
    p.add_argument("--tests-dir", default="tests")
    p.add_argument("--fixed-fps", type=int, default=60)
    p.add_argument("--test-timeout", type=int, default=3600, help="max frames per test (default 3600 = 60 s game time)")
    p.add_argument("--update-base", action="store_true", help="overwrite tests/gdtest.gd with the latest version")
    p.add_argument("--max-lines", type=int, default=150)
    p.add_argument("--no-import", action="store_true")
    common(p, 300)
    p.set_defaults(fn=cmd_test)

    p = sub.add_parser("export", help="create/merge an export preset and export headless")
    p.add_argument("dir")
    p.add_argument("--target", choices=list(PLATFORMS), required=True)
    p.add_argument("--out", help="output file (default build/<target>/<name>.<ext>)")
    p.add_argument("--preset", help="preset name to use/create (default: platform name)")
    p.add_argument("--debug", action="store_true", help="debug export (console, asserts)")
    p.add_argument("--no-import", action="store_true")
    common(p, 600)
    p.set_defaults(fn=cmd_export)

    p = sub.add_parser("docs", help="look up the real engine API of this Godot version")
    p.add_argument("query", help="Class, Class.member, a global function (lerp), or a term with --search")
    p.add_argument("--search", action="store_true", help="search class/member names")
    p.add_argument("--full", action="store_true", help="include the long class description and constants")
    p.add_argument("--virtual", action="store_true", help="include virtual methods")
    p.add_argument("--limit", type=int, default=60)
    p.set_defaults(fn=cmd_docs)

    p = sub.add_parser("doctor", help="check godot, display, ffmpeg, export templates, memory")
    p.set_defaults(fn=cmd_doctor)

    a = ap.parse_args(argv)
    for k in ("keep_tmp", "no_import", "raw", "verbose", "max_lines"):
        if not hasattr(a, k):
            setattr(a, k, False if k != "max_lines" else 150)
    return a.fn(a) or 0


if __name__ == "__main__":
    sys.exit(main())
