"""Fit the new costumes on the posed V2 stock. No runtime mesh enters the atelier."""

import json
import sys
from pathlib import Path

sys.dont_write_bytecode = True
here = Path(__file__).resolve().parent
sys.path[:0] = [str(here)] + [
    str(here.parent / ("form-" + s))
    for s in ("guard", "oath", "jade", "court", "crown", "banner", "khan", "civic")
]
import bpy
from mathutils import Vector as V
from codex_sun import roll
from inlay import Dyes
from fitting import attach
from extract import extract
from forge import view
from faces import crown, portrait
from weave import torso, apron
from bracers import war_arm, leg
from shields import club, shield


def retain(o, r):
    name = o.name
    bone = o.parent_bone
    if name in ("M.Body", "F.Body", "Iris", "Brow"):
        return True
    if r.role == "Warden":
        return False
    if bone == "prop_r" and r.stock in ("Chan", "Di", "Min"):
        return name in ("Chan • Shank", "Di | Shaft")
    if r.role == "Civic":
        return bone.startswith(("upperarm", "lowerarm", "hand")) or (
            bone == "prop_r" and r.part != "captive"
        )
    if name.startswith("Escutcheon") and r.stock == "Dart":
        return "cross pattée" not in name
    if bone.startswith(("thigh", "calf", "foot")):
        return r.stock in ("Gong", "Petard", "Nu", "Dart", "Pioneer", "Order")
    if r.stock == "Order" and name.startswith("Watch / "):
        return bone.startswith(("upperarm", "lowerarm", "prop", "hand")) or name.split("/ ")[-1].split(".")[
            0
        ] in (
            "Base",
            "Bottle",
            "Pouch",
            "Pouch flap",
            "Strap",
            "Stopper",
            "Buckle",
            "Cage",
            "Sling",
            "Vial wire",
        )
    if r.stock == "Petard" and "overlapping lames" in name:
        return True
    if any(
        s in name
        for s in (
            "cross pattée",
            "Wing ridge",
            "daystar",
            "fluted",
            "reinforcing ribs",
            "overlapping lames",
            "brass caulking",
        )
    ):
        return False
    if bone.startswith(("upperarm", "lowerarm", "prop", "hand")):
        return True
    return (r.stock == "Gong" and name.startswith(("Yan / case", "Yan / flights"))) or name.startswith(
        (
            "Chest | reserve",
            "Chest | quiver",
            "Chest | pack",
            "Chest | yoke strap",
            "Chest | case",
            "Chest | fletch",
            "Sword",
            "Escutcheon",
        )
    )


def patina(o, d, r):
    name = o.name
    if "Breeches" in name and r.stock in ("Dart", "Nu", "Petard", "Pioneer"):
        # Several stock breeches ended *inside* a long original surcoat.
        # Extend only their upper weave, leaving the knee and boot seated.
        world = o.matrix_world.copy()
        local = world.inverted()
        top = max((world @ v.co).z for v in o.data.vertices)
        if top < 0.902:
            for v in o.data.vertices:
                w = world @ v.co
                k = max(0, min(1, (w.z - 0.607) / (top - 0.607)))
                w.z += k**1.56 * (0.904 - top)
                v.co = local @ w
    for i, m in enumerate(o.data.materials):
        tag = m.name.lower()
        if name in ("Q · Willow edge", "Q · Socket"):
            o.data.materials[i] = d.glass if name.endswith("edge") else d.sun
        elif name == "Q · Tassel":
            o.data.materials[i] = d.quetzal if i % 2 else d.jade
        elif name.startswith("Watch / Silk"):
            o.data.materials[i] = d.blue
        elif "leather" in tag or "hide" in tag or "cordovan" in tag:
            o.data.materials[i] = d.leather if i % 2 else d.bark
        elif any(key in tag for key in ("lacquer", "mail", "iron", "slate", "plate", "silver", "steel")):
            o.data.materials[i] = (
                d.glass if o.parent_bone.startswith("prop") else d.bark if i % 2 else d.sea
            )
        elif any(
            key in tag for key in ("cinnabar", "vermilion", "carmine", "silk red", "team silk", "blue")
        ):
            o.data.materials[i] = d.blue if i % 2 else d.cloth
        elif "saffron" in tag or "brocade" in tag or "wool" in tag:
            o.data.materials[i] = d.flax
        elif "gold" in tag or "gilt" in tag:
            o.data.materials[i] = d.gold
        elif r.role == "Civic" and "sleeve" in name:
            o.data.materials[i] = d.flax if i else d.cloth


def theatre(scene, r, target):
    points = [
        o.matrix_world @ V(p)
        for o in scene.objects
        if o.type == "MESH" and not o.hide_render
        for p in o.bound_box
    ]
    low, high = [V([fn(p[i] for p in points) for i in range(3)]) for fn in (min, max)]
    rotation = (
        26
        if r.role == "Warden"
        else -27
        if r.stock in ("Gong", "Dart", "Petard", "Pioneer", "meso_sun")
        else 20
    )
    view(scene, (low + high) * 0.5, rotation, 6, 2.25, 1080, 1416)
    bpy.context.view_layer.update()
    cam = scene.camera
    frame = [cam.matrix_world.inverted() @ p for p in points]
    x, y = [[fn(p[i] for p in frame) for fn in (min, max)] for i in range(2)]
    cam.location += cam.rotation_euler.to_matrix() @ V((sum(x) * 0.5, sum(y) * 0.5, 0))
    cam.data.ortho_scale = max((x[1] - x[0]) * 1.419, (y[1] - y[0]) * 1.072)
    scene.render.resolution_percentage = 100
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.image_settings.file_format = "PNG"
    scene.cycles.samples = 9
    scene.cycles.max_bounces = 3
    scene.cycles.device = "CPU"
    scene.render.use_persistent_data = False
    scene.render.threads_mode = "FIXED"
    scene.render.threads = 3
    scene.render.filepath = str(target)


def tailor(root, stage, key):
    r = roll[key]
    folder = root / "Solar"
    bpy.ops.wm.open_mainfile(filepath=str(root / (r.source + ".blend")))
    bpy.context.preferences.filepaths.save_version = 0
    scene = bpy.context.scene
    if r.stock == "Dart":
        import neutral

        neutral.dart()
    d = Dyes(r)
    sex = "F" if r.stock == "Gong" else "M"
    body = bpy.data.objects[sex + ".Body"]
    rig = bpy.data.objects[sex + ".Rig"]
    if r.role == "Civic":
        for obj in scene.objects:
            if obj.parent_bone == "prop_r":
                obj.hide_render = False
                obj.hide_set(False)
    for o in list(scene.objects):
        if o.type != "MESH" or o.hide_render:
            continue
        if not retain(o, r):
            bpy.data.objects.remove(o, do_unlink=True)
        elif o.parent_bone:
            patina(o, d, r)
    if r.stock in ("Nu", "Petard"):
        data = {
            s: [list(rig.pose.bones[bone + "_" + s].head) for bone in ("upperarm", "lowerarm", "hand")]
            for s in ("r", "l")
        }
        (stage / "Arms.json").write_text(json.dumps(data))
    initial = set(scene.objects)
    portrait(body, r, d)
    crown(r, d)
    torso(r, d)
    apron(r, d)
    if r.role == "Warden":
        club(r, d)
        shield(r, d)
        for s in (1, -1):
            war_arm(r, d, s)
    if r.stock not in ("Gong", "Petard", "Nu", "Dart", "Pioneer", "Order"):
        for s in (1, -1):
            leg(r, d, s)
    if r.role == "Civic":
        from cord import broadcloth

        broadcloth(r, d, rig)
    from wheelwork import fit

    fit(r, d)
    if r.stock in ("Dart", "Order"):
        from inlay import put, ell
        from regalia import Forge

        for s in (1, -1):
            shell = Forge()
            ell(shell, V((0.22 * s, -0.021, 1.399)), (0.117, 0.129, 0.096), d.cloth, 38, 27)
            put(shell, "Wing", "upperarm_l" if s == 1 else "upperarm_r")
    if r.stock == "Order":
        import steppe

        steppe.palette()
        from heraldry import baldric

        baldric()
    bpy.context.view_layer.update()
    eye = bpy.data.objects["Iris"]
    mid = sum((eye.matrix_world @ V(p) for p in eye.bound_box), V()) / 8
    for o in set(scene.objects) - initial:
        if o["joint"] == "head":
            o.location += mid - V((0, -0.135, 1.666))
        elif sex == "F":
            o.scale = V((0.895, 0.907, 0.914))
            o.location.z = 0.003
    attach(set(scene.objects) - initial, rig)
    scene.name = "曦阳神国 · " + r.cn
    theatre(scene, r, folder / (key + "Front.png"))
    if r.role == "Civic":
        from cord import hands

        hands(folder, stage, key, r, rig)
        return
    bpy.ops.wm.save_as_mainfile(filepath=str(folder / (key + ".blend")), compress=True)
    print(
        "master",
        key,
        sum(len(o.data.loop_triangles) for o in scene.objects if o.type == "MESH" and not o.hide_render),
        flush=True,
    )
    bpy.ops.render.render(write_still=True)
    if r.stock == "Pioneer":
        import neutral

        neutral.pioneer(rig)
        bpy.ops.wm.save_as_mainfile(filepath=str(stage / (key + ".blend")), compress=True)
        extract(stage, stage, key)
    else:
        extract(folder, stage, key)
    for ext in ("npz", "json"):
        (stage / (key + "Source." + ext)).replace(stage / (r.role + "Source." + ext))
    if r.role == "Spear":
        from spear_cast import fitted

        fitted(stage)


if __name__ == "__main__":
    tailor(Path(sys.argv[-3]), Path(sys.argv[-2]), sys.argv[-1])
