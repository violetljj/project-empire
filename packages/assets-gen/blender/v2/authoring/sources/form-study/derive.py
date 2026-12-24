"""Make a new editable fitting without modifying either master."""

import argparse
import sys
import json
from pathlib import Path
import bpy

p = argparse.ArgumentParser(description=__doc__)
p.add_argument("sex", choices=["M", "F"])
p.add_argument("output", type=Path)
p.add_argument("--shape", choices=["power", "lean", "stout", "veteran"], default="power")
p.add_argument("--mix", type=float, default=0.0)
p.add_argument("--height", type=float)
p.add_argument("--masters", type=Path, default=Path.cwd())
args = sys.argv[sys.argv.index("--") + 1 :]
if len(args) == 2 and args[0] == "--recipe":
    source = Path(args[1]).resolve()
    opts = json.loads(source.read_text(encoding="utf-8-sig"))
    if opts.get("version") != 1:
        p.error("Unsupported recipe version")
    target = source.with_suffix(".blend")
    n = 1
    while target.exists():
        target = source.with_name(source.stem + "-" + str(n) + ".blend")
        n += 1
    args = [
        opts["sex"],
        str(target),
        "--shape",
        opts["shape"],
        "--height",
        str(opts["height"]),
        "--mix",
        str(opts["mix"]),
        "--masters",
        str(Path(__file__).resolve().parent),
    ]
a = p.parse_args(args)
if not 0 <= a.mix <= 1 or a.height is not None and not 148 <= a.height <= 207:
    p.error("mix: 0..1, height: 148..207 cm")
dest = a.output.resolve()
if dest.suffix.lower() != ".blend" or dest.exists():
    p.error("Choose a new .blend filename")
bpy.ops.wm.open_mainfile(filepath=str((a.masters / (a.sex + ".blend")).resolve()))
body = bpy.data.objects[a.sex + ".Body"]
rig = bpy.data.objects[a.sex + ".Rig"]
keys = body.data.shape_keys.key_blocks
for k in keys[1:]:
    k.value = a.mix if k.name == a.shape else 0.0
body.active_shape_key_index = keys.find(a.shape)
if a.height is not None:
    rig["Height_cm"] = a.height
    rig.update_tag()
bpy.context.scene.frame_set(1)
dest.parent.mkdir(parents=True, exist_ok=True)
bpy.ops.wm.save_as_mainfile(filepath=str(dest), compress=True)
bpy.ops.wm.open_mainfile(filepath=str(dest))
garment = bpy.data.objects[a.sex + ".Tailoring"].evaluated_get(bpy.context.evaluated_depsgraph_get())
assert abs(garment.data.shape_keys.key_blocks[a.shape].value - a.mix) < 1e-5
if a.height is not None:
    assert abs(garment.matrix_world.to_scale().x * (178 if a.sex == "M" else 167) - a.height) < 0.001
print("Verified", dest, a.shape, a.mix)
