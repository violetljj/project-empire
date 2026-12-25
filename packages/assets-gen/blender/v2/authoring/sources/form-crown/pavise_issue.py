"""Package Pavise using the shared Guard/Oath transfer, animation and test harness.

From form-crown, with Blender in factory-startup, 4 CPU threads and the
job-lock gpu queue for render:
       blender ... -P pavise.py -- OATH CROWN build
       blender ... -P pavise.py -- OATH CROWN render 1440 15 Front Side Hero Helm Rear Brace Grip
       blender ... -P pavise.py -- CROWN STAGE extract
       uv (dependencies as in form-oath/issue.ps1) ... pavise_issue.py STAGE cage
       blender -b -t 4 -P pavise_issue.py -- STAGE bake
       uv ... ../form-guard/outline.py STAGE/issued v2_pavise_warden_west_europe
       uv ... pavise_issue.py STAGE contacts   # from repository root
"""

import sys
from pathlib import Path
from typing import ClassVar

import numpy as np

here = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path[:0] = [
    str(here),
    str(here.parent / "form-oath"),
    str(here.parent / "form-guard"),
]
role = "Pavise"
asset = "v2_pavise_warden_west_europe"


def fit(stage):
    import cage
    from livery import tailor, treatment, uniform
    from ranks import ranks
    from transfer import transfer

    # Split the sun, dyed front, back, grip and edge bands. Preserve the
    # grips even when the player can no longer see individual knuckles.
    cage.CUTS.update(
        {
            "sallet": [980],
            "brow binding": [250, 160, 125, 80, 80, 60],
            "bevor": [980],
            "breaths": [336, 124, 124] + [32] * 13,
            "vaulted plackart": [1180],
            "fan chasing": [238] * 3 + [110] * 4,
            "throat mail": [274, 274],
            "fan gorget": [275] * 3 + [102] * 3,
            "bell lames": [375, 210, 210, 210] + [83] * 4,
            "vaulted enamel": [1490],
            "linden slats": [130] * 9,
            "edge banding": [195] * 10 + [90] * 14,
            "sunrise gilding": [200] * 5 + [90] * 7,
            "sun boss": [160, 110, 48],
            "crossbar grip": [190] * 7 + [55] * 8,
            "mace helve": [520, 324, 210] + [77] * 9,
            "eight flanges": [56] * 8 + [16] * 8,
        }
    )
    # The flat faces and the rolled edge strips have many perfectly
    # coplanar rows: the standard collapse pass leaves thousands of these
    # on the large front alone. A second, error-bounded index pass removes
    # only redundant vertices and never moves a surviving contact vertex.
    import meshoptimizer as mo
    from retopo import reduce

    def planar(points, faces, target):
        p, n, t = reduce(points, faces, target)
        if len(t) > target * 1.25:
            idx = np.ascontiguousarray(t, "I").ravel()
            dest = np.empty_like(idx)
            count = mo.simplify(
                dest,
                idx,
                np.ascontiguousarray(p, "f"),
                target_index_count=3 * target,
                target_error=0.0009,
            )
            if count >= 3:
                ids, local = np.unique(dest[:count], return_inverse=True)
                return p[ids], n[ids], local.reshape(-1, 3)
        return p, n, t

    cage.reduce = planar
    try:
        cage.build(stage, role)
    finally:
        cage.reduce = reduce
    def shield_layers(data, labels, budgets):
        tailor(data, labels, budgets)
        # Keep a continuous shell under the spaced wooden boards at every
        # distance. They must not compete for the same collapse budget.
        for key, name, target in (
            ("boards", "Escutcheon • linden slats", 302),
            ("enamel", "Escutcheon • vaulted enamel", 470),
        ):
            mask = np.char.startswith(data["groups"], name)
            if mask.any():
                labels[mask] = key
                budgets[key] = [target, target // 2, target // 3]

    ranks(stage, role, tailor=shield_layers)
    transfer(stage, role, uniform=uniform, treatment=treatment)


class TowerMarch:
    # The Warden contact frame and arm IK work without picking up the much
    # longer shield shoe. Shorten the root travel rather than speeding up
    # the animation: a tower shield carrier moves at 1.58 m/s at field scale.
    import march

    seconds: ClassVar = {role: march.seconds["Warden"]}

    @staticmethod
    def pose(p, n, groups, name, clip, t):
        from pavise_motion import Tower

        q = Tower(p, n, groups, "Warden", clip, t)
        q.distance = 2 * 1.58 * TowerMarch.seconds[name][clip]
        xyz, normal = q.finish()
        if q.death:
            # The broad iron shoe makes contact earlier than a heater's
            # central tip. Arrest the shield and closed fist as one rigid
            # piece; ease into the landing and distribute the small lift
            # through the vambrace, leaving the elbow and shoulder free.
            shield = q.g["prop_l"]
            gap = 0.002 - xyz[shield, 2].min()
            rise = 0.5 * (gap + np.hypot(gap, 0.008))
            xyz[shield, 2] += rise
            skin = q.g["skin"]
            palm = skin[(p[skin, 0] > 0.19) & (p[skin, 2] < 1.28)]
            xyz[palm, 2] += rise
            from motion_math import smooth

            fore = q.g["forearm_l"]
            xyz[fore, 2] += rise * smooth(0.0, -0.206, p[fore, 1])
        return xyz, normal


if __name__ == "__main__":
    folder, mode = sys.argv[-2:]
    stage = Path(folder)
    if mode == "cage":
        fit(stage)
    elif mode == "bake":
        from field import bake
        from issue import joints

        bake(
            stage,
            stage / "issued",
            role,
            roster={role: asset},
            animation=TowerMarch,
            joints=joints,
        )
    elif mode == "contacts":
        from pavise_checks import check

        check(stage, role, asset)
