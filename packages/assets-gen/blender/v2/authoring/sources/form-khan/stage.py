"""Dress preposed V2 bodies and fitted weapons. Blender: -P stage.py -- ROOT STAGE KEY."""

from pathlib import Path
import sys

sys.dont_write_bytecode = True
here = Path(__file__).resolve().parent
sys.path[:0] = [str(here)] + [
    str(here.parent / ("form-" + s)) for s in ("guard", "oath", "jade", "court", "crown", "banner")
]
from tribes import catalog
import bpy
import steppe as k
from fitting import attach
from extract import extract
from forge import view
from mathutils import Vector as V


def marks(obj, key):
    tag = obj.name.split("/ ")[-1].split(".")[0]
    if key == "Order":
        return tag in (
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
    return tag in (
        "Binding",
        "Centre",
        "Clamp",
        "Cord",
        "Diamond",
        "Harness",
        "Knot",
        "Lozenge",
        "Orphrey",
        "Rack",
        "Socket",
        "Spar",
        "Spar boss",
        "Standard",
        "Stave",
        "Stitch",
        "Tassel",
    )


def keep(obj, key):
    name = obj.name
    joint = obj.parent_bone
    if name in ("M.Body", "F.Body", "Brow", "Iris"):
        return True
    if key == "Nu" and "rain guards" in name:
        return True
    if key == "Dun" and name.startswith("Escutcheon"):
        return False
    if key == "Petard" and "overlapping lames" in name:
        return True
    if any(
        t in name
        for t in (
            "cross pattée",
            "Wing ridge",
            "rain guards",
            "daystar",
            "fluted",
            "reinforcing ribs",
            "overlapping lames",
            "brass caulking",
        )
    ):
        return False
    if joint.startswith(("upperarm", "lowerarm", "calf", "thigh", "foot", "prop", "hand")):
        return True
    if key == "Gong":
        return name.startswith(("Yan / case", "Yan / flights"))
    if key == "Dart":
        return name.startswith(("Chest | reserve", "Chest | quiver"))
    if key == "Pioneer":
        return name.startswith(("Chest | pack", "Chest | yoke strap"))
    if key == "Nu":
        return name.startswith(("Chest | case", "Chest | fletch"))
    if key in ("HeraldPike", "Order"):
        return marks(obj, key)
    return name.startswith(("Sword", "Escutcheon"))


def adapt(obj):
    for i, m in enumerate(obj.data.materials):
        tag = m.name.lower()
        if any(
            s in tag for s in ("horsehair", "cinnabar", "carmine", "vermilion", "team silk", "silk red")
        ):
            obj.data.materials[i] = k.damask if i % 2 == 0 else k.cream
        elif any(s in tag for s in ("lacquer", "mail", "slate", "plate", "guard / iron")):
            obj.data.materials[i] = k.iron if i % 3 == 1 else k.hide
        elif "saffron" in tag or "golden" in tag:
            obj.data.materials[i] = k.felt
        elif "gilt" in tag or "gold" in tag:
            obj.data.materials[i] = k.copper


def fit(root, stage, key):
    role = catalog[key]
    folder = root / "Khan"
    bpy.ops.wm.open_mainfile(filepath=str(root / (role.master + ".blend")))
    scene = bpy.context.scene
    if key == "Dart":
        import neutral

        neutral.dart()
    k.palette()
    stage.mkdir(parents=True, exist_ok=True)
    sex = "F" if key == "Gong" else "M"
    rig = bpy.data.objects[sex + ".Rig"]
    body = bpy.data.objects[sex + ".Body"]
    for o in list(scene.objects):
        if o.type != "MESH" or o.hide_render:
            continue
        if not keep(o, key):
            bpy.data.objects.remove(o, do_unlink=True)
        elif o.parent_bone:
            adapt(o)
            if key == "Di" and o.parent_bone.startswith("thigh"):
                # The under-tunic ends inside the hem, not on the outward-facing
                # surface of the robe. Move only its concealed hip volume.
                matrix = o.matrix_world.copy()
                inverse = matrix.inverted()
                for v in o.data.vertices:
                    p = matrix @ v.co
                    u = min(1, max(0, (p.z - 0.62) / 0.27))
                    v.co = inverse @ V((p.x * (1 - 0.29 * u), p.y * (1 - 0.26 * u), p.z))
            if o.name.startswith(("Vigil / Standard", "Watch / Silk")):
                o.data.materials[0] = k.damask
            if o.name.startswith("Longbow"):
                from heraldry import nocks

                nocks(o)
    start = set(scene.objects)
    if key in ("Nu", "Petard"):
        import json

        data = {
            s: [list(rig.pose.bones[bone + "_" + s].head) for bone in ["upperarm", "lowerarm", "hand"]]
            for s in ("r", "l")
        }
        (stage / "Arms.json").write_text(json.dumps(data))
    k.portrait(body, role)
    k.cap(role)
    k.deel(role)
    if key == "Order":
        from heraldry import baldric

        baldric()
    if key == "Pioneer":
        from heraldry import carrier

        carrier()
    if key == "Dart":
        from heraldry import buckler, scarf

        buckler()
        scarf()
    if key == "HeraldPike":
        from heraldry import tamga

        tamga()
    if key == "Petard":
        from heraldry import barrel

        barrel()
    if key in ("Chan", "Di"):
        from heraldry import solar

        solar(key == "Di")
    if key == "Dun":
        from heraldry import shield

        shield()
    bpy.context.view_layer.update()
    eye = bpy.data.objects["Iris"]
    lo, hi = [
        V([fn((eye.matrix_world @ V(p))[i] for p in eye.bound_box) for i in range(3)])
        for fn in (min, max)
    ]
    delta = (lo + hi) * 0.5 - V((0, -0.135, 1.666))
    for obj in set(scene.objects) - start:
        if obj["joint"] == "head":
            obj.location += delta
        elif sex == "F":
            obj.scale = V((0.9, 0.92, 0.913))
            obj.location.z = 0.005
    attach(set(scene.objects) - start, rig)
    scene.name = "苍穹汗国 · " + role.cn
    rotation = -24 if key in ("Gong", "Dart", "Petard", "Pioneer") else 24
    bpy.context.view_layer.update()
    # Fit the full bounding box including the butt of every pole.
    pts = [
        o.matrix_world @ V(v)
        for o in scene.objects
        if o.type == "MESH" and not o.hide_render
        for v in o.bound_box
    ]
    low, high = [V([fn(p[i] for p in pts) for i in range(3)]) for fn in (min, max)]
    height = high.z - low.z
    view(scene, (low + high) * 0.5, rotation, 5, max(height * 1.09, (high.x - low.x) * 1.65), 930, 1395)
    bpy.context.view_layer.update()
    cam = scene.camera
    transform = cam.matrix_world.inverted()
    framing = [transform @ p for p in pts]
    extents = [[f(p[i] for p in framing) for f in (min, max)] for i in range(2)]
    cam.location += cam.rotation_euler.to_matrix() @ V((sum(extents[0]) * 0.5, sum(extents[1]) * 0.5, 0))
    cam.data.ortho_scale = max((b - a) * v for (a, b), v in zip(extents, (1.58, 1.079)))
    scene.render.resolution_percentage = 100
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.image_settings.file_format = "PNG"
    scene.cycles.samples = 6
    scene.cycles.max_bounces = 3
    scene.cycles.device = "CPU"
    scene.render.threads_mode = "FIXED"
    scene.render.threads = 3
    scene.render.filepath = str(folder / (key + "Front.png"))
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(folder / (key + ".blend")), compress=True)
    print(
        key,
        "master tris",
        sum(len(o.data.loop_triangles) for o in scene.objects if o.type == "MESH" and not o.hide_render),
        flush=True,
    )
    bpy.ops.render.render(write_still=True)
    if key == "Pioneer":
        import neutral

        neutral.pioneer(rig)
        bpy.ops.wm.save_as_mainfile(filepath=str(stage / "Pioneer.blend"), compress=True)
        extract(stage, stage, key)
    else:
        extract(folder, stage, key)
    for ext in ("npz", "json"):
        (stage / (key + "Source." + ext)).replace(stage / (role.role + "Source." + ext))
    if key in ("Qiang", "Ji", "HeraldPike"):
        from spear_cast import fitted

        fitted(stage)


if __name__ == "__main__":
    root, stage, key = sys.argv[-3:]
    fit(Path(root), Path(stage), key)
