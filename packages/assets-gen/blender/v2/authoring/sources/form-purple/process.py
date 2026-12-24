"""Internal stage commands; see produce.py for the authoring entry."""

import sys
from pathlib import Path

sys.dont_write_bytecode = True
base = Path(__file__).resolve().parent
sys.path[:0] = [str(base)] + [
    str(base.parent / ("form-" + k))
    for k in ["jade", "banner", "court", "crown", "oath", "guard", "study"]
]
from catalog import atelier, themes, unit


def render(name, master):
    import bpy
    from forge import view

    bpy.ops.wm.open_mainfile(filepath=str(master))
    scene = bpy.context.scene
    scene.cycles.device = "CPU"
    scene.cycles.samples = 6
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 3
    scene.render.image_settings.color_mode = "RGBA"
    center, yaw, distance, resolution = profile(name)
    view(scene, center, yaw, 7, distance, *resolution)
    scene.render.filepath = str(atelier / (name + "Front.png"))
    bpy.ops.render.render(write_still=True)


def profile(name):
    if name == "Klibanos":
        return ((0, -0.19, 2.03), -49, 4.31, (1080, 1320))
    if name in ("Dory", "Pelekys"):
        return ((0, -0.02, 1.327), -28, 2.855, (880, 1340))
    if name == "Skouton":
        return ((0, -0.19, 0.94), 19, 2.13, (1080, 1260))
    if name == "Chora":
        return ((-0.104, -0.15, 0.945), 20, 2.08, (996, 1220))
    if name == "Akontion":
        return ((0.09, -0.088, 1.055), 16, 2.34, (996, 1220))
    if name == "Toxon":
        return ((0.046, -0.091, 0.966), -17, 2.08, (860, 1170))
    return ((0, -0.13, 1.055), -31, 2.22, (1080, 1250))


def dress(name, stage):
    import bpy
    from extract import extract
    from forge import view

    if name == "Klibanos":
        import klibanos

        klibanos.dress()
        role = "Shuo"
    else:
        from infantry import make

        role = make(name, stage)
    scene = bpy.context.scene
    center, yaw, distance, resolution = profile(name)
    view(scene, center, yaw, 7, distance, *resolution)
    scene.name = "紫宸拜占庭 · " + themes[name][1]
    scene.render.image_settings.color_mode = "RGBA"
    deps = bpy.context.evaluated_depsgraph_get()
    meshes = [o for o in scene.objects if o.type == "MESH" and not o.hide_render]
    faces = sum(len(o.evaluated_get(deps).data.loop_triangles) for o in meshes)
    print("MASTER", name, len(meshes), faces, flush=True)
    bpy.context.preferences.filepaths.save_version = 0
    master = atelier / (name + ".blend")
    bpy.ops.wm.save_as_mainfile(filepath=str(master), compress=True)
    # Reuse the source extractor's semantic rig name without copying the master.
    extract(atelier, stage, name)
    if role != name:
        for ext in (".json", ".npz"):
            (stage / (name + "Source" + ext)).replace(stage / (role + "Source" + ext))

    if role == "Spear":
        from spear_cast import fitted

        fitted(stage)


def dispatch(name, stage, command):
    if command == "dress":
        return dress(name, stage)
    if command == "proof":
        return render(name, atelier / (name + ".blend"))
    if command == "outline":
        import outlines

        return outlines.refresh(stage, name)
    if name == "Klibanos":
        import shuo_stage

        shuo_stage.ID = unit(name)
        if command == "audit":
            import shuo_audit

            return shuo_audit.audit(stage)
        return getattr(shuo_stage, command)(stage)
    import battalion

    return battalion.run(name, stage, command)


if __name__ == "__main__":
    k, folder, op = sys.argv[-3:]
    dispatch(k, Path(folder), op)
