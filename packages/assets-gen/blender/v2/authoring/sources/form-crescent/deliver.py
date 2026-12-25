"""Execution stages for a single member of the caravan."""

import hashlib
import json
import sys
from pathlib import Path
from unittest.mock import patch

sys.dont_write_bytecode = True
here = Path(__file__).resolve().parent
sys.path[:0] = [str(here)] + [
    str(here.parent / ("form-" + k))
    for k in [
        "porphyry",
        "purple",
        "frontier",
        "steeds",
        "jade",
        "banner",
        "oath",
        "guard",
        "court",
        "crown",
        "study",
    ]
]
from diwan import AT, TABLE


def framing(r):
    return {
        "Hilal": ((0, -0.35, 1.531), -22, 3.286, (1170, 1230)),
        "Naqa": ((0, -0.38, 1.508), -72, 3.462, (1220, 1180)),
        "Rih": ((0, -0.12, 1.448), -33, 3.182, (1160, 1180)),
        "Rumh": ((0, -0.02, 1.31), -31, 2.87, (970, 1330)),
        "Shifa": ((-0.106, 0, 1.25), -18, 2.76, (996, 1330)),
        "Turs": ((-0.115, -0.195, 0.978), 29, 2.186, (1120, 1220)),
        "Suq": ((-0.052, -0.123, 0.951), 29, 2.128, (1060, 1210)),
        "Harba": ((0.093, -0.08, 1.055), 16, 2.34, (1030, 1250)),
        "Qaws": ((0.034, -0.099, 0.951), -18, 2.18, (948, 1220)),
        "Qand": ((0, -0.13, 1.04), -29, 2.237, (1120, 1220)),
    }.get(r.code, ((-0.046, 0, 1.04), -18, 2.345, (1020, 1270)))


def high(r, stage, action):
    import bpy
    import extract
    from forge import view

    source = AT / (r.code + ".blend")
    if action == "proof":
        bpy.ops.wm.open_mainfile(filepath=str(source))
        if r.mounted:
            from dunes import rider
            from mounted_proof import strike

            strike(rider(r).pose, "idle", 0)
        elif r.base == "Yao":
            import service

            service.review(r, stage)
    else:
        if r.mounted:
            import bard

            bard.fit(r)
        elif r.base == "Yao" or not r.base:
            import service

            service.fit(r, stage)
        else:
            import market

            market.fit(r, stage)

    sc = bpy.context.scene
    center, yaw, z, res = framing(r)
    view(sc, center, yaw, 6, z, *res)
    sc.render.film_transparent = True
    sc.render.image_settings.color_mode = "RGBA"
    sc.cycles.device = "CPU"
    sc.cycles.samples = 7
    sc.cycles.use_denoising = True
    sc.cycles.max_bounces = 4
    if action == "proof":
        sc.render.filepath = str(AT / (r.code + "Front.png"))
        bpy.ops.render.render(write_still=True)
        return
    sc.name = "新月商邦 • " + r.title
    graph = bpy.context.evaluated_depsgraph_get()
    triangles = sum(
        len(o.evaluated_get(graph).data.loop_triangles)
        for o in sc.objects
        if o.type == "MESH" and not o.hide_render
    )
    print("MASTER", r.asset, triangles, flush=True)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(source), compress=True)
    extract.extract(AT, stage, r.code)
    if not r.mounted and r.base and r.base != "Yao":
        from station import name_source

        name_source(r, stage, r.node)
        if r.node == "Spear":
            from spear_cast import fitted

            fitted(stage)


def mounted(r, stage, action):
    if action == "atlas":
        import delivery

        return delivery.mounted(r, stage, action)
    if action == "bake":
        import stage_ordos
        from dunes import rider

        with patch.object(stage_ordos, "motion", rider):
            stage_ordos.bake(stage, r)
    elif action == "audit":
        import riding_check
        import scrutiny

        scrutiny.ROOT = stage
        scrutiny.audit(stage, r)
        riding_check.audit(stage, r)


def execute(r, stage, action):
    if action == "take" and r.mounted:
        import extract

        return extract.extract(AT, stage, r.code)
    if action == "fit_cuffs":
        import numpy as np
        from march_arms import POINTS

        low = np.load(stage / "Levy.npz")
        p, g = low["p"], low["groups"]
        _, elbow, wrist, _, _ = POINTS[False, 1]
        axis = wrist - elbow
        axis /= np.linalg.norm(axis)
        m = (g == "M.Body") & (p[:, 2] < 1.28) & (p[:, 0] > 0)
        hand = p[m]
        hub = elbow * 0.41 + wrist * 0.59
        rel = hand - hub
        along = rel @ axis
        radius = np.linalg.norm(np.cross(rel, axis), axis=1)
        for t in (
            -0.159,
            -0.119,
            -0.079,
            -0.059,
            -0.039,
            0,
            0.039,
            0.059,
            0.079,
            0.119,
            0.159,
        ):
            mask = abs(along - t) < 0.021
            if mask.any():
                print("CUFF", t, radius[mask].max(), radius[mask].mean())
        import min_check
        from mathutils.bvhtree import BVHTree

        min_check.ASSET = r.asset
        meta, poses = min_check.decode(stage)
        faces = low["f"]
        active = faces[m[faces[:, 0]]]
        offset = next(c["firstFrame"] for c in meta["clips"] if c["name"] == "attack")
        for i in [0, offset + 18, len(poses) - 1]:
            points = poses[i].tolist()
            skin = BVHTree.FromPolygons(points, active.tolist(), all_triangles=True)
            for label in ["Forearm • Zellij", "Lower | spine_02 | Cashmere"]:
                target = faces[np.char.startswith(g[faces[:, 0]], label)]
                mesh = BVHTree.FromPolygons(points, target.tolist(), all_triangles=True)
                hits = skin.overlap(mesh)
                if hits:
                    ix = np.unique(target[[j for _, j in hits]])
                    along = (p[ix] - hub) @ axis
                    radial = np.linalg.norm(np.cross(p[ix] - hub, axis), axis=1)
                    print(
                        "OVERLAP",
                        i,
                        label,
                        len(ix),
                        along.min(),
                        along.max(),
                        radial.min(),
                        radial.max(),
                        p[ix].mean(0),
                    )
        return
    if action == "obstruction":
        import gong_check as arm
        import numpy as np
        from mathutils.bvhtree import BVHTree

        data = np.load(stage / "Archer.npz")
        p, g, t, obj = [data[k] for k in ("p", "groups", "f", "obj")]
        names = json.loads((stage / "ArcherSource.json").read_text(encoding="utf8"))
        with patch.object(arm.proof, "ID", r.asset):
            meta, positions = arm.proof.decode(stage)
        start = next(c["firstFrame"] for c in meta["clips"] if c["name"] == "attack")
        head = t[g[t[:, 0]] == "head"]
        string = t[g[t[:, 0]] == "string"]
        for index in range(23, 29):
            vert = positions[start + index].tolist()
            hits = BVHTree.FromPolygons(
                vert, string.tolist(), all_triangles=True
            ).overlap(BVHTree.FromPolygons(vert, head.tolist(), all_triangles=True))
            if hits:
                ids = np.unique(head[[j for _, j in hits]])
                print(
                    "STRING",
                    index,
                    [names[i][0] for i in np.unique(obj[ids])],
                    p[ids].min(0),
                    p[ids].max(0),
                    flush=True,
                )
        return
    if action in ("dress", "proof"):
        return high(r, stage, action)
    if action == "outline":
        import protect

        return protect.recut(stage, r)
    if action == "atlas":
        import cage

        cage.CUTS = {
            "Zellij fruit": [94] * 8 + [43] * 22,
            "Crescent": [571, 151, 113, 82, 66] + [53] * 12,
            "Zellij": [735, 235, 182, 77, 61] + [46] * 9,
            "Cashmere": [812, 375, 217, 84, 68] + [51] * 7,
            **cage.CUTS,
        }
    if r.mounted:
        return mounted(r, stage, action)
    if r.base == "Yao" or not r.base:
        import station

        if action == "atlas" and r.node == "Regent":
            import king_issue

            ordinary = king_issue.budget

            def crown(name, bone, original):
                if name == "Regent | Cap of maintenance":
                    return bone, [563] + [221] * 6 + [36] * 7
                if name == "Regent | Cross of office":
                    return bone, [258, 113, 82] + [28] * 8
                if name == "Regent | Circlet jewels":
                    return bone, [211] + [72] * 19
                return ordinary(name, bone, original)

            king_issue.budget = crown
        station.ROLES["Shifa"] = "Yao"
        return station.act(r, stage, action)
    import catalog

    catalog.unit = lambda _: r.asset
    import battalion

    if action == "atlas" and r.node == "Levy":
        import ranks

        fit = ranks.ranks

        def silhouette(folder, role, *, tailor):
            def merchant(data, labels, budgets):
                import numpy as np

                tailor(data, labels, budgets)
                for stem, title, counts in [
                    ("Forearm • Zellij", "buckler", [483, 172, 71]),
                    ("Lower | spine_02 | Cashmere", "jerkin", [319, 160, 77]),
                    ("Head • tie", "trail", [287, 127, 79]),
                    ("Head • nape", "drape", [215, 124, 73]),
                ]:
                    labels[np.char.startswith(data["groups"], stem)] = title
                    budgets[title] = counts

            fit(folder, role, tailor=merchant)

        ranks.ranks = silhouette
    if action in ("bake", "audit") and r.node == "Levy":
        import min_motion

        class Targe(min_motion.FieldHand):
            def bones(self, s):
                base = super().bones(s)
                if s != 1 or not self.attack:
                    return base
                # Open the guarding shoulder on the backswing. Keep the wrist and
                # forearm plate in the same frame through the following cut.
                from march_arms import POINTS
                from motion_math import Bone, ry, rz

                a = POINTS[False, 1][0]
                q = base[0](a)
                flare = self.pulse(0.149, 0.363, 0.549, 0.81)
                r = ry(-0.167 * flare) @ rz(0.234 * flare)
                return tuple(
                    Bone(a, q + r @ (bone(a) - q), r @ bone.r) for bone in base
                )

            def arm(self, s, side):
                super().arm(s, side)
                if s == 1:
                    self.transform(self.g["forearm_l"], self.bones(s)[1])

        min_motion.FieldHand = Targe
    if action == "atlas" and r.node == "Archer":
        import gong_issue

        base = gong_issue.cut

        def panel(name, bone, fallback):
            if name == "Yan / veil":
                return bone, [487, 107, 63]
            if name == "Yan / tuft":
                return bone, [137, 113, 28, 28, 28]
            if name == "Yan / crown":
                return bone, [575, 314, 303, 259, 96, 87]
            return base(name, bone, fallback)

        gong_issue.cut = panel
    battalion.run(r.base, stage, action)


if __name__ == "__main__":
    tag, folder, action = sys.argv[-3:]
    stage = Path(folder)
    execute(TABLE[tag], stage, action)
    if action == "audit":
        root = stage / "issued"
        digests = {
            f.relative_to(root).as_posix(): hashlib.sha256(f.read_bytes()).hexdigest()
            for f in root.rglob("*")
            if f.suffix in (".json", ".glb", ".png")
        }
        assert len(digests) == 5, digests
        (stage / "Audit.json").write_text(json.dumps(digests, indent=2))
