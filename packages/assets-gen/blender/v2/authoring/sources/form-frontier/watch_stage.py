"""Frontier surface transfer, fitted sockets and VAT clips."""

import json

import numpy as np
from patterns import out, uid

names = {
    "Gong": "Pioneer",
    "Yan": "Gunner",
    "Lei": "Petard",
    "Ping": "Pavise",
    "Biao": "Skirmisher",
    "Yao": "Order",
    "Li": "Official",
}


def atlas(stage, role):
    import cage
    import livery

    name = names[role]
    for ext in ["Source.npz", "Source.json"]:
        (stage / (name + ext)).write_bytes((stage / (role + ext)).read_bytes())
    cage.CUTS = {
        "Crown roots": [588, 318],
        "Neck tiles": [730, 106, 72, 69, 55],
        "Daystar": [319, 174, 91, 57],
        "Border crown": [1070, 346, 245, 129, 119] + [69] * 12,
        "Sable whiskers": [42] * 24,
        "East scale": [2070, 233, 120, 99, 84],
        "Bright binding": [366, 234, 127, 106, 104, 96],
        "Envoy collar": [736, 178, 128, 93],
        "Silk sleeve": [841],
        "Bracer": [583, 159, 119, 112] + [56] * 7,
        "Scales": [671, 121, 94, 86],
        "winged roll": [394, 86, 86],
        "Jade tiles": [642, 109, 83, 72, 68],
        "Cloud border": [94] * 4 + [44] * 12,
        "Apron tie": [144, 144] + [44] * 5,
        "Frontier hem": [1628, 289, 271, 241, 114, 114],
        "Jade tablet": [521, 88, 77] + [41] * 8,
        "Lacquer staff": [539, 97, 86, 84, 84, 81, 78],
        "Sun ring": [214, 121, 93, 92],
        "swallowtail Medicine": [1280, 420, 210, 194, 185, 113, 108, 105] + [49] * 14,
        "Seal": [975, 295, 138, 121, 118, 85, 71],
        "Wicker": [125] * 18,
        "Gate": [122] * 8 + [52] * 18,
        "Fire muzzle": [114] * 3,
        **cage.CUTS,
    }

    def silhouette(base):
        def tailor(data, labels, budgets):
            base(data, labels, budgets)
            for prefix, key, tri in [
                ("Spangenhelm", "helmet", [1084, 520, 272]),
                ("Chest | East", "lamellar", [948, 438, 216]),
                ("Chest | Bright", "trimchest", [277, 103, 44]),
                ("Lower | pelvis | Frontier", "coat", [966, 491, 218]),
                ("Field • winged", "knee", [286, 144, 72]),
            ]:
                labels[np.char.startswith(data["groups"], prefix)] = key
                budgets[key] = tri

        return tailor

    if role == "Yan":
        import gunner_stage

        gunner_stage.tailor = silhouette(gunner_stage.tailor)

        gunner_stage.build(stage)
    elif role == "Lei":
        import petard_stage

        petard_stage.tailor = silhouette(petard_stage.tailor)
        petard_stage.build(stage)
    elif role == "Gong":
        import pioneer_issue

        pioneer_issue.fit(stage)
    elif role == "Biao":
        import dart_issue

        dart_issue.fit(stage)
    elif role == "Ping":
        import pavise_issue

        pavise_issue.fit(stage)
    else:
        cage.build(stage, name)
        livery.ranks(stage, name, tailor=livery.tailor)
        livery.transfer(stage, name, uniform=livery.uniform, treatment=livery.treatment)


def setup(stage, role):
    import issue

    joints = issue.joints
    if role == "Yan":
        import gunner_motion as motion
        from gunner_issue import joints

        motion.setup(stage)
    elif role == "Lei":
        import petard_motion as motion
        from petard_issue import joints

        motion.Carrier.limbs = {
            k: np.array(v) for k, v in json.loads((stage / "Arms.json").read_text()).items()
        }
        with np.load(stage / "Petard.npz") as m:
            motion.Carrier.ember = np.flatnonzero(m["groups"] == "Sword • ember")
    elif role == "Gong":
        import pioneer_motion as motion
        from pioneer_issue import joints
    elif role == "Ping":
        from pavise_issue import TowerMarch as motion
    elif role == "Biao":
        import dart_motion as motion
        from dart_issue import joints
    else:
        import civil_motion as motion
    return motion, joints


def bake(stage, role):
    from field import bake

    name = names[role]
    if role == "Yan":
        import gunner_hand

        gunner_hand.release(out / "Yan.blend", stage)
    motion, joints = setup(stage, role)
    bake(stage, stage / "issued", name, animation=motion, roster={name: uid(role)}, joints=joints)
