#!/usr/bin/env python3
"""Make the UI workflow "MiniMax H3 - Ref2V Fight (Q4_K turbo)" from the user's
"MiniMax H3 - Ref2V (Q4_K turbo)".

Inside the "Processing" subgraph it inserts the fight LoRA stack (pass 1 and
pass 2 chains after the turbo LoRA) and the two-pass sampler that
make_fight_workflows.py builds for the API graphs. The outer graph gets 480p /
5 s defaults, a fight prompt and a note. The original workflow is not touched.

    python3 make_fight_ui_workflow.py SRC.json OBJECT_INFO.json OUT.json
"""
import json
import sys

from make_fight_workflows import PROMPT, STACK

src, oi_path, out = sys.argv[1:4]
wf = json.load(open(src))
oi = json.load(open(oi_path))
sg = wf["definitions"]["subgraphs"][0]
assert sg["name"] == "Processing"

ids = {"node": wf["last_node_id"], "link": wf["last_link_id"]}


def next_id(kind):
    ids[kind] += 1
    return ids[kind]


WIDGET_TYPES = {"INT", "FLOAT", "STRING", "BOOLEAN", "COMBO"}


def add_node(graph, cls, pos, widgets, title=None, size=(300, 82)):
    spec = oi[cls]
    inputs, wnames = [], []
    for group in ("required", "optional"):
        for name, info in spec["input"].get(group, {}).items():
            t = info[0]
            if isinstance(t, list) or t in WIDGET_TYPES:
                tname = "COMBO" if isinstance(t, list) else t
                inputs.append({"localized_name": name, "name": name, "type": tname,
                               "widget": {"name": name}, "link": None})
                wnames.append(name)
            else:
                inputs.append({"localized_name": name, "name": name, "type": t, "link": None})
    outputs = [{"localized_name": n, "name": n, "type": t, "links": []}
               for n, t in zip(spec["output_name"], spec["output"])]
    node = {"id": next_id("node"), "type": cls, "pos": list(pos), "size": list(size),
            "flags": {}, "order": 0, "mode": 0, "inputs": inputs, "outputs": outputs,
            "properties": {"Node name for S&R": cls, "cnr_id": "comfy-core"},
            "widgets_values": [widgets[n] for n in wnames]}
    if title:
        node["title"] = title
    graph["nodes"].append(node)
    return node


def nodes(graph):
    return {n["id"]: n for n in graph["nodes"]}


def unlink(graph, link_id):
    graph["links"] = [l for l in graph["links"] if l["id"] != link_id]
    for n in graph["nodes"]:
        for o in n.get("outputs", []):
            if o.get("links") and link_id in o["links"]:
                o["links"].remove(link_id)
        for i in n.get("inputs", []):
            if i.get("link") == link_id:
                i["link"] = None


def link(graph, a, a_slot, b, b_input):
    na, nb = nodes(graph)[a], nodes(graph)[b]
    slot = next(k for k, i in enumerate(nb["inputs"]) if i["name"] == b_input)
    old = nb["inputs"][slot]["link"]
    if old is not None:
        unlink(graph, old)
    lid = next_id("link")
    t = na["outputs"][a_slot]["type"]
    graph["links"].append({"id": lid, "origin_id": a, "origin_slot": a_slot,
                           "target_id": b, "target_slot": slot, "type": t})
    na["outputs"][a_slot]["links"].append(lid)
    nb["inputs"][slot]["link"] = lid


def find(graph, cls):
    return next(n["id"] for n in graph["nodes"] if n["type"] == cls)


turbo = find(sg, "LoraLoaderModelOnly")
sched = find(sg, "BasicScheduler")
guider = find(sg, "BasicGuider")
sampler = find(sg, "SamplerCustomAdvanced")
ksel = find(sg, "KSamplerSelect")
h3 = find(sg, "MiniMaxH3ReferenceToVideo")
vdec = find(sg, "VAEDecode")
adec = find(sg, "VAEDecodeAudio")

x0, y0 = nodes(sg)[sampler]["pos"]
x0, y0 = x0 - 600, y0 + 400

# Fight LoRA chains: pass 1 (top row), pass 2 (bottom row).
prev1 = prev2 = turbo
for k, (title, name, w1, w2) in enumerate(STACK):
    a = add_node(sg, "LoraLoaderModelOnly", (x0 + 340 * k, y0),
                 {"lora_name": name, "strength_model": w1}, title=title)
    b = add_node(sg, "LoraLoaderModelOnly", (x0 + 340 * k, y0 + 140),
                 {"lora_name": name, "strength_model": w2}, title=f"{title} (pass 2)")
    link(sg, prev1, 0, a["id"], "model")
    link(sg, prev2, 0, b["id"], "model")
    prev1, prev2 = a["id"], b["id"]

link(sg, prev1, 0, sched, "model")
link(sg, prev1, 0, guider, "model")

ext = add_node(sg, "ExtendIntermediateSigmas", (x0, y0 + 300),
               {"steps": 3, "start_at_sigma": 0.65, "end_at_sigma": 0.28, "spacing": "sine"},
               title="Extend Sigmas", size=(300, 130))
split = add_node(sg, "SplitSigmasDenoise", (x0 + 340, y0 + 300), {"denoise": 0.25},
                 title="Pass Split")
nonoise = add_node(sg, "DisableNoise", (x0 + 680, y0 + 300), {}, title="No Noise")
g2 = add_node(sg, "BasicGuider", (x0 + 680, y0 + 400), {}, title="Guider (pass 2)")
s2 = add_node(sg, "SamplerCustomAdvanced", (x0 + 1020, y0 + 300), {},
              title="Sample (pass 2)", size=(300, 130))

link(sg, sched, 0, ext["id"], "sigmas")
link(sg, ext["id"], 0, split["id"], "sigmas")
link(sg, split["id"], 0, sampler, "sigmas")
link(sg, nonoise["id"], 0, s2["id"], "noise")
link(sg, prev2, 0, g2["id"], "model")
link(sg, h3, 0, g2["id"], "conditioning")
link(sg, g2["id"], 0, s2["id"], "guider")
link(sg, ksel, 0, s2["id"], "sampler")
link(sg, split["id"], 1, s2["id"], "sigmas")
link(sg, sampler, 0, s2["id"], "latent_image")
link(sg, s2["id"], 0, vdec, "samples")
link(sg, s2["id"], 0, adec, "samples")

sg.setdefault("groups", []).append({
    "id": 2, "title": "FIGHT LoRAs + two-pass (edit LoRA names / weights here)",
    "bounding": [x0 - 20, y0 - 60, 1380, 560], "color": "#8A3A3A", "font_size": 24, "flags": {}})

# Outer graph: 480p, 5 s, fight prompt, a note.
outer = nodes(wf)
for n in wf["nodes"]:
    if n["type"] == "ResolutionSelector":
        n["widgets_values"][1] = 0.9
    if n["type"] == "PrimitiveFloat" and "Duration" in (n.get("title") or ""):
        n["widgets_values"][0] = 5
    if n["type"] == "PrimitiveStringMultiline":
        n["widgets_values"][0] = PROMPT

sub = next(n for n in wf["nodes"] if n["type"] == sg["id"])
note_text = """# Fight scenes (H3 combat LoRAs)

The LoRAs are inside **Processing** (double-click it): red group, pass 1 row + pass 2 row.
Weight 0 turns a slot off. Files are in `models/loras/H3/`.

**Default stack:** Combat Base V2 0.65/0.4 + Fight Flow 0.65/0.25 + Motion Repair V2 0.5/0.25

**Presets (slot 1 / slot 2 / slot 3, pass 1 -> pass 2):**
- Unarmed brawl: Combat V2 0.65/0.4, Fight Flow 0.65/0.25, Motion Repair 0.5/0.25 - start prompt with `prfight2, Unarmed combat interaction.`
- Swords / spears: Weapon Combat V1 0.9/0.65, rest 0 (author: use it alone) - trigger `BUNNY`
- Gun-fu: GunFu 0.9/0.65, Combat V2 0.5/0, Motion Repair 0.3/0.25 - trigger `BUNNY`, add `Gun-fu interaction.`
- Superhuman: Combat V2 0.65/0.4, Superhuman 0.65/0.3, Motion Repair 0.35/0.25 - `prfight2`
- Wuxia / kung fu: Wushu r2v v7 0.8/0.3 + Spatial Physics 0.3/0.15 - prompt starts `wushu_action,`
- Camera move: Camera Motion 0.9/0.3 - prompt starts `camera motion,`

Heavy finishers: `prfight2, prfin1`. Write the full chain: attack -> block/miss -> impact -> reaction -> next move.
Two-pass sampling adds ~3 steps; 0.9 MP (720p) is the default; 5-8 s."""
wf["nodes"].append({
    "id": next_id("node"), "type": "MarkdownNote",
    "pos": [sub["pos"][0], sub["pos"][1] - 520], "size": [560, 480], "flags": {}, "order": 0,
    "mode": 0, "inputs": [], "outputs": [], "properties": {}, "widgets_values": [note_text],
    "color": "#432", "bgcolor": "#653"})

wf["last_node_id"], wf["last_link_id"] = ids["node"], ids["link"]
sg["state"]["lastNodeId"], sg["state"]["lastLinkId"] = ids["node"], ids["link"]
wf["id"] = str(__import__("uuid").uuid4())
json.dump(wf, open(out, "w"), indent=1)
print("wrote", out, "nodes", ids["node"], "links", ids["link"])
