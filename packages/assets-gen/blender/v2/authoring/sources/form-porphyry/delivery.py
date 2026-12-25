"""One high master and matched contact rig per role. Only scratch receives intermediate exports."""

import sys
from pathlib import Path

sys.dont_write_bytecode = True
here = Path(__file__).resolve().parent
sys.path[:0] = [str(here)] + [
    str(here.parent / ("form-" + k))
    for k in (
        "purple",
        "frontier",
        "steeds",
        "jade",
        "banner",
        "oath",
        "guard",
        "court",
        "crown",
    )
]
from taxis import AT, TABLE


def framing(r):
    if r.mounted:
        z = 4.75 if r.mount == "camel" else 4.42 if r.tool == "spear" else 3.39
        return (
            (0, -0.275 if r.mount == "camel" else -0.152, z * 0.453),
            -48 if r.tool == "bow" else -29 if r.tool == "sabre" else -54,
            z,
            (1130, 1180),
        )
    return {
        "Ambrosia": ((-0.11, 0, 1.238), -15, 2.75, (972, 1340)),
        "Porta": ((0.08, 0, 0.99), -28, 2.28, (1110, 1230)),
        "Basileus": ((0, 0, 1.04), -24, 2.34, (1030, 1290)),
        "Stavros": ((-0.05, 0, 1.02), -17, 2.36, (1030, 1290)),
    }.get(r.code, ((0, 0, 0.97), -26, 2.24, (1050, 1240)))


def dress(r, stage):
    import bpy
    import extract
    from forge import view

    if r.mounted:
        import equites

        equites.fit(r)
    else:
        import station

        station.fit(r, stage)
    sc = bpy.context.scene
    focus, yaw, z, res = framing(r)
    view(sc, focus, yaw, 6, z, *res)
    sc.name = "紫宸拜占庭 • " + r.title
    sc.render.image_settings.color_mode = "RGBA"
    sc.render.film_transparent = True
    sc.cycles.samples = 7
    sc.cycles.device = "CPU"
    sc.cycles.use_denoising = True
    sc.cycles.max_bounces = 4
    deps = bpy.context.evaluated_depsgraph_get()
    count = sum(
        len(o.evaluated_get(deps).data.loop_triangles)
        for o in sc.objects
        if o.type == "MESH" and not o.hide_render
    )
    print("MASTER", r.asset, count, flush=True)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(AT / (r.code + ".blend")), compress=True)
    extract.extract(AT, stage, r.code)


def proof(r, stage):
    import bpy
    from forge import view

    bpy.ops.wm.open_mainfile(filepath=str(AT / (r.code + ".blend")))
    sc = bpy.context.scene
    if r.mounted and r.tool != "spear":
        from mounted_proof import strike
        from stage_ordos import motion

        strike(
            motion(r).pose,
            "attack" if r.tool == "bow" else "idle",
            0.476 if r.tool == "bow" else 0,
        )
    elif not r.mounted:
        import station

        station.stance(r, stage)
    focus, yaw, z, res = framing(r)
    view(sc, focus, yaw, 6, z, *res)
    sc.render.filepath = str(AT / (r.code + "Front.png"))
    bpy.ops.render.render(write_still=True)
    if r.mount == "camel":
        # Consistent scale and floor across the four orthographic conformation studies.
        sc.cycles.samples = 5
        for angle in (-90, 0, 90, 180):
            view(sc, (0, -0.407, 2.096), angle, 0, 4.466, 832, 891)
            sc.render.filepath = str(stage / f"Profile{angle}.png")
            bpy.ops.render.render(write_still=True)


def mounted(r, stage, action):
    import stage_ordos

    if action == "atlas":
        import cage

        cage.CUTS = {
            "Porphyry": [602, 198, 112, 89, 84] + [42] * 10,
            "Bridge": [549, 198, 124, 92, 64] + [64] * 8,
            "Silk": [472, 129, 71, 59, 50],
            "Geometric": [122] * 10,
            **cage.CUTS,
        }
        from selvage import faced

        with faced():
            stage_ordos.atlas(stage, r)
    elif action == "bake":
        if r.mount == "camel":
            import palfrey

            stage_ordos.motion = lambda _: palfrey
        stage_ordos.bake(stage, r)
    elif action == "audit":
        import scrutiny

        scrutiny.ROOT = stage
        scrutiny.audit(stage, r)
        import riding_check

        riding_check.audit(stage, r)


def run(r, stage, action):
    if action == "take":
        import extract

        return extract.extract(AT, stage, r.code)
    if action == "stock":
        import stock_fit

        return stock_fit.inspect(stage, r.asset)
    if action in ("dress", "proof"):
        return globals()[action](r, stage)
    if action == "outline":
        import continuity_13

        return continuity_13.recut(stage, r)
    if r.mounted:
        return mounted(r, stage, action)
    import station

    return station.act(r, stage, action)


if __name__ == "__main__":
    code, work, op = sys.argv[-3:]
    stage = Path(work)
    run(TABLE[code], stage, op)
    if op == "audit":
        import hashlib
        import json

        # Bind approval to exactly the five products sampled; replacing a VAT or
        # re-cutting any tier after the motion check invalidates the gate.
        root = stage / "issued"
        digests = {
            path.relative_to(root).as_posix(): hashlib.sha256(
                path.read_bytes()
            ).hexdigest()
            for path in root.rglob("*")
            if path.is_file() and path.suffix in (".glb", ".json", ".png")
        }
        assert len(digests) == 5, digests
        (stage / "Audit.json").write_text(json.dumps(digests, indent=2))
