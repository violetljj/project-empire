"""Backend binding of a Foundry kit to the V2 rest stations and motion clock."""

import sys
from pathlib import Path

sys.dont_write_bytecode = True
here = Path(__file__).resolve().parent
sys.path[:0] = [str(here)] + [
    str(here.parent / ("form-" + n))
    for n in [
        "frontier",
        "purple",
        "jade",
        "banner",
        "court",
        "crown",
        "oath",
        "guard",
        "study",
        "steeds",
    ]
]
from ledger import kits, out, uid

border = {
    "Crucible": "Yan",
    "Match": "Yan",
    "Nettle": "Biao",
    "Mallet": "Gong",
    "Salve": "Yao",
    "Bulwark": "Ping",
    "Kiln": "Lei",
}
mounted = {"Breech": "Long", "Swift": "Yi", "Gable": "Gable", "Porter": "Tan"}
regular = {
    "Bastion": "Skouton",
    "Wedge": "Chora",
    "Spindle": "Dory",
    "Cleaver": "Pelekys",
    "Tiller": "Toxon",
    "Windlass": "Cheira",
}


def low(tag):
    return "Shuo" if tag in mounted else kits[tag][2]


def profile(tag):
    if tag in regular:
        from process import profile as old

        focus, angle, span, _ = old(regular[tag])
        return focus, angle, span * 1.13
    if tag in mounted:
        if tag == "Gable":
            return (0, -0.18, 2.034), -48, 4.53
        return (0, -0.18, 1.43), -48, 3.66
    if tag in ("Master", "Vigil"):
        return (0, 0, 1.08), -19, 2.49
    if tag == "Salve":
        return (-0.1, 0, 1.226), -16, 2.729
    if tag == "Bulwark":
        return (0.071, 0, 0.967), -19, 2.26
    if tag == "Nettle":
        return (0, 0, 1.053), -6, 2.45
    if tag == "Crucible":
        return (0.064, -0.1, 1.034), -17, 2.36
    return (0.05, -0.1, 0.972), -22, 2.315


def model(tag, stage):
    if tag in border:
        import rivets

        rivets.build(tag, border[tag], stage)
    elif tag in regular:
        import guild

        guild.build(tag, regular[tag], stage)
    elif tag in mounted:
        import parade

        parade.build(tag, mounted[tag])
    else:
        import senate

        senate.build(tag, stage)
    save(tag, stage, "赤铁工坊邦", profile(tag))


def save(tag, stage, house, shot):
    import bpy
    import extract
    from forge import view

    sc = bpy.context.scene
    sc.name = house + " · " + kits[tag][1]
    sc.cycles.samples = 6
    sc.cycles.max_bounces = 3
    sc.cycles.device = "CPU"
    sc.cycles.use_denoising = True
    sc.render.image_settings.color_mode = "RGBA"
    sc.render.film_transparent = True
    center, angle, span = shot
    view(sc, center, angle, 6, span, 910, 1140)
    for area in bpy.context.screen.areas:
        if area.type == "VIEW_3D":
            view3 = area.spaces.active.region_3d
            view3.view_location = center
            view3.view_distance = span
            view3.view_rotation = sc.camera.rotation_euler.to_quaternion()
            area.spaces.active.overlay.show_overlays = False
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(out / (tag + ".blend")), compress=True)
    extract.extract(out, stage, tag)
    name = "Spear" if low(tag) == "Friar" else border.get(tag, low(tag))
    for ext in ("Source.json", "Source.npz"):
        (stage / (tag + ext)).replace(stage / (name + ext))
    if low(tag) == "Spear":
        from spear_cast import fitted

        fitted(stage)


def proof(tag, stage):
    import bpy

    bpy.ops.wm.open_mainfile(filepath=str(out / (tag + ".blend")))
    if tag in border and border[tag] in ("Gong", "Yao", "Biao"):
        from mounted_proof import strike
        from watch_stage import setup

        motion, _ = setup(stage, border[tag])

        def fit(p, n, g, role, clip, t):
            g[g == "Armet • Face"] = "Iris"
            g[(g == "M.Body") & (p[:, 2] < 0.8)] = "Lower | pelvis | lining"
            return motion.pose(p, n, g, low(tag), clip, t)

        strike(fit, "idle", 0)
    sc = bpy.context.scene
    sc.render.filepath = str(out / (tag + "Front.png"))
    bpy.ops.render.render(write_still=True)


def fieldwork(tag, stage, op):
    if op != "atlas" or tag not in ("Rim", "Tar", "Mallet"):
        return work(tag, stage, op)
    import json
    from unittest.mock import patch

    import livery
    import numpy as np
    import ranks

    # Keep coherent clothing pieces separate from the miscellaneous trim.
    # Otherwise L1 prunes the mask or entire apron while L2 still carries it.
    targets = {
        "Rim": (
            ("Spangenhelm • open crown", "eyehelm", [1650, 785, 432]),
            ("Head • tie", "bound", [563, 241, 145]),
            ("Lower | pelvis | Seal", "seal", [190, 90, 33]),
        ),
        "Tar": (
            ("Head | Envoy fur", "fur", [864, 461, 247]),
            ("Head | Envoy collar", "collar", [419, 177, 88]),
        ),
        "Mallet": (("Lower | pelvis | Apron tie", "apron", [483, 241, 134]),),
    }
    ordinary = ranks.ranks

    def reserve(folder, role, *, tailor):
        names = [item[0] for item in json.loads((folder / (role + "Source.json")).read_bytes())]

        def keep(data, labels, budget):
            tailor(data, labels, budget)
            for name, key, tiers in targets[tag]:
                mask = np.isin(data["obj"], [i for i, n in enumerate(names) if n.startswith(name)])
                assert mask.any(), name
                labels[mask] = key
                budget[key] = tiers

        return ordinary(folder, role, tailor=keep)

    with patch.object(ranks, "ranks", reserve), patch.object(livery, "ranks", reserve):
        return work(tag, stage, op)


def work(tag, stage, op):
    if tag in border:
        from watch_stage import atlas, setup

        old = border[tag]
        if op == "atlas":
            import cage

            cage.CUTS.update(
                {
                    "Border crown": [1780, 730, 490, 332, 221, 147, 135, 114] + [81] * 14,
                    "Sable whiskers": [536, 136, 93, 71, 61],
                    "Jade tiles": [601, 476, 466, 148, 114, 114] + [39] * 10,
                    "Assay": [255, 158, 121, 79, 79] + [46] * 20,
                    "Case": [390, 237, 170, 127, 100] + [48] * 14,
                    "Charter": [351, 351, 102, 102],
                    "Kettle": [823, 205, 127, 108, 93, 72, 70] + [51] * 9,
                }
            )
            if old in ("Gong", "Yao"):
                for label in ("Border crown", "Sable whiskers", "Jade tiles"):
                    cage.CUTS.pop(label, None)
            if tag == "Crucible":
                import gunner_stage
                import numpy as np

                original = gunner_stage.tailor

                def reserved(data, labels, budgets):
                    original(data, labels, budgets)
                    groups = data["groups"]
                    for label, prefix, targets in [
                        ("silk", "Chest | Charter", [246, 110, 72]),
                        ("badge", "Chest | Assay", [119, 45, 32]),
                        ("case", "Chest | Case", [495, 221, 157]),
                    ]:
                        labels[np.char.startswith(groups, prefix)] = label
                        budgets[label] = targets

                gunner_stage.tailor = reserved
            return atlas(stage, old)
        from field import bake

        if old == "Yan":
            from gunner_hand import release

            release(out / (tag + ".blend"), stage)
        motion, joints = setup(stage, old)
        if old == "Yao":
            from unittest.mock import patch

            class StandardBearer(motion.Reader):
                gait_speed = 4.20

            rig = low(tag)
            with patch.object(motion, "Reader", StandardBearer):
                return bake(
                    stage, stage / "issued", rig, animation=motion, roster={rig: uid(tag)}, joints=joints
                )
        if old == "Yan":
            import cadence

            motion = cadence.program(tag, motion)
        rig = low(tag)
        return bake(stage, stage / "issued", rig, animation=motion, roster={rig: uid(tag)}, joints=joints)
    if tag in regular:
        import catalog

        catalog.unit = lambda _: uid(tag)
        if tag == "Cleaver" and op == "atlas":
            import cage

            cage.CUTS["Crane crest"] = [159, 149, 138, 126, 116, 84]
        if low(tag) == "Archer" and op == "atlas":
            import gong_issue

            standard = gong_issue.cut

            def feather(name, bone, fallback):
                if name.startswith("Yan / crown"):
                    return bone, [990, 510, 315, 290, 214, 120, 76, 64]
                if name.startswith("Yan / temple"):
                    return bone, [325, 197, 98, 71]
                return standard(name, bone, fallback)

            gong_issue.cut = feather
        from battalion import run

        if tag in ("Wedge", "Keel") and op == "atlas":
            from unittest.mock import patch

            import ranks

            ordinary = ranks.ranks

            def preserve(stage, role, *, tailor):
                def fit(mesh, labels, budget):
                    tailor(mesh, labels, budget)
                    for name, label in (
                        (
                            "Lower | spine_02 | folded lapels"
                            if tag == "Keel"
                            else "Lower | spine_02 | folded lapels.002",
                            "mark",
                        ),
                        ("Lower | pelvis | belt.001", "purse"),
                    ):
                        labels[mesh["groups"] == name] = label
                        budget[label] = [248, 113, 62]

                return ordinary(stage, role, tailor=fit)

            with patch.object(ranks, "ranks", preserve):
                return run(regular[tag], stage, op)

        return run(regular[tag], stage, op)
    if tag in mounted:
        from parade_stage import run

        return run(tag, mounted[tag], stage, op)
    from senate_stage import run

    return run(tag, stage, op)


if __name__ == "__main__":
    tag, folder, op = sys.argv[-3:]
    stage = Path(folder)
    if op == "model":
        model(tag, stage)
    elif op == "proof":
        proof(tag, stage)
    elif op in ("rank", "verify"):
        from verdict import evaluate

        evaluate(tag, stage, op)
    else:
        fieldwork(tag, stage, op)
