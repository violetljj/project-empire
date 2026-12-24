"""Blender -b -t 2 --factory-startup -P heraldbow.py -- Form2 Stage Banner [--render]"""

import json
import sys
from math import exp
from pathlib import Path

import bpy

sys.dont_write_bytecode = True
here = Path(__file__).parent
sys.path[:0] = [str(here), str(here.parent / "form-guard")]
import extract
import fitting
import forge
import greaves
import heraldbow_arms as arms
import heraldbow_dress as dress
import inspect_guard
import ranger
import ranger_kit


def portrait(body, rig):
    # Angular temples and a weathered flush on the cheekbones. Leave the V2 cage intact.
    rig.pose.bones["head"].scale = (0.963, 0.988, 0.978)
    body.data.shape_keys.key_blocks["veteran"].value = 0.36
    glaze = body.data.color_attributes["Glaze"].data
    for vert in body.data.vertices:
        x, y, z = vert.co
        if z < 1.4 or y > -0.066:
            continue
        flush = exp(-(((abs(x) - 0.042) / 0.027) ** 2) - ((z - 1.511) / 0.018) ** 2)
        dot = exp(-(((x - 0.039) / 0.005) ** 2) - ((z - 1.499) / 0.005) ** 2)
        cell = glaze[vert.index]
        r, g, b, a = cell.color
        cell.color = (
            r * (0.93 + 0.066 * flush - 0.56 * dot),
            g * (0.87 - 0.154 * flush - 0.65 * dot),
            b * (0.83 - 0.12 * flush - 0.58 * dot),
            a,
        )
    for v in bpy.data.objects["Brow"].data.vertices:
        v.co.z += 0.005 * (abs(v.co.x) / 0.054 - 0.43) + 0.002 * (v.co.x / 0.053)


def dress_up(rig, h):
    m = dress.dyes()
    dress.bill(m)
    dress.curls(m)
    dress.tunic(m)
    dress.mantle(m)
    arms.standard(m)
    arms.bow(m, h)
    d = greaves.Dyes(True)
    d.blue = m["field"]
    d.linen = m["ink"]
    greaves.livery(d, True)
    for o in bpy.context.scene.objects:
        if "Parted tabard" in o.name or "Undercoat" in o.name:
            for v in o.data.vertices:
                x, _, z = v.co
                v.co.z -= max(0, (0.934 - z) / 0.194) ** 2 * 0.072 * (1 - abs(abs(x) - 0.113) / 0.124)
    greaves.belt(d, True)
    for s, side in [(-1, "r"), (1, "l")]:
        greaves.leg(d, rig, s, True)
        dress.gaiter(m, rig, side)
        ranger.sleeve(m, rig, side, s)
    ranger_kit.quiver(m)
    # Mirror the splay around the carrier to keep the drawing shoulder clear.
    rack = bpy.data.objects["Ranger | quiver • packed"]
    for vert in rack.data.vertices:
        vert.co.x = -vert.co.x + 0.107
        vert.co.y += 0.024
    rack.data.flip_normals()


def build(root, stage, out):
    stage.mkdir(parents=True, exist_ok=True)
    out.mkdir(parents=True, exist_ok=True)
    body, rig, h = fitting.prepare(root, "F")
    scene = bpy.context.scene
    cage = inspect_guard.fingerprint("F")
    for key in ["F.Tailoring", "F.Finish", "Chestnut | cap", "Chestnut | flow"]:
        o = bpy.data.objects[key]
        o.hide_set(True)
        o.hide_render = True
    portrait(body, rig)
    fitting.glove(body, rig, True)
    forge.package("Martin • courier", rig, lambda: dress_up(rig, h))
    forge.configure(scene, "HeraldBow")
    forge.view(scene, (-0.144, 0.023, 1.214), -9, 4, 2.62, 1200, 1660)
    bpy.context.view_layer.update()
    meshes = [o for o in scene.objects if o.type == "MESH" and not o.hide_render]
    deps = bpy.context.evaluated_depsgraph_get()
    report = {
        "cage": cage,
        "parts": len(meshes),
        "triangles": sum(len(o.evaluated_get(deps).data.loop_triangles) for o in meshes),
        "string": inspect_guard.check_string(meshes, deps),
    }
    print(report, flush=True)
    (stage / "high.json").write_text(json.dumps(report, indent=2))
    bpy.ops.wm.save_as_mainfile(filepath=str(out / "HeraldBow.blend"), compress=True)
    extract.extract(out, stage, "HeraldBow")
    assert inspect_guard.fingerprint("F") == cage


def render(out, quick=False):
    scene = bpy.context.scene
    scene.cycles.samples = 3 if quick else 13
    scene.cycles.device = "CPU"
    for label, focus, az, el, scale, w, h in [
        ("", (-0.144, 0.023, 1.214), -9, 4, 2.62, 1200, 1660),
        ("Face", (0.016, -0.06, 1.531), 21, 4, 0.76, 1030, 1030),
        ("Back", (-0.139, 0.064, 1.29), 156, 8, 2.86, 1440, 1610),
    ]:
        forge.view(scene, focus, az, el, scale, w, h)
        scene.render.resolution_percentage = 43 if quick else 100
        scene.render.filepath = str(out / ("HeraldBow" + label + ".png"))
        bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    root, stage, out = [Path(s).resolve() for s in sys.argv[sys.argv.index("--") + 1 :][:3]]
    if "--render" in sys.argv:
        bpy.ops.wm.open_mainfile(filepath=str(out / "HeraldBow.blend"))
        render(out)
    else:
        build(root, stage, out)
        if "--draft" in sys.argv:
            render(stage, True)
