"""Stock two-hand solvers follow dressed primitives; bindings follow both wrist goals."""

from math import sin, cos, pi
from pathlib import Path
import sys

sys.dont_write_bytecode = True
here = Path(__file__).resolve().parent
sys.path[:0] = [str(here)] + [
    str(here.parent / ("form-" + s))
    for s in ("guard", "oath", "jade", "court", "crown", "banner", "khan", "civic")
]

from codex_sun import roll
import numpy as np
from field import bake
from issue import joints
from march import Step
from march_arms import POINTS, forward
from motion_math import V, Bone, rx, rz, align, chain, smooth, unit, limbs


WRISTS = {s: V([s * 0.065, -0.328, 1.064]) for s in (-1, 1)}


def restraint(side):
    arm = forward(False) if side < 0 else POINTS[False, 1]
    shoulder, elbow, wrist, grip = arm[:4]
    destination = WRISTS[side]
    upper, fore = chain(
        (shoulder, elbow, wrist), shoulder, destination, V([side * 0.68, 0.52, -0.74]), np.eye(3)
    )
    assert np.linalg.norm(upper(elbow) - fore(elbow)) < 1e-5
    axis = unit(grip - wrist)
    palm = unit(V([side * -0.215, -0.741, -0.645]))
    hand = Bone(wrist, destination, align(axis, palm))
    return arm, upper, fore, hand


class Escort(Step):
    def __init__(self, p, n, g, clip, t):
        super().__init__(p, n, g, "Levy", clip, t if t != 1 else 0.0)
        w = self.a
        hip = V([0.0, -0.006, 0.963])
        neck = V([0.0, -0.032, 1.534])
        if not self.moving:
            # A two-knee rest with insteps folded behind the body. The pelvis
            # bears weight through both femurs instead of shrinking the legs.
            h = V([0.004 * sin(w), 0.065, 0.463])
            self.hip = Bone(hip, h, rx(0.092))
            self.chest = Bone(hip, h, rx(0.181 + 0.017 * sin(w)) @ rz(0.028 * cos(w)))
        else:
            self.chest = Bone(hip, self.chest(hip), self.chest.r @ rx(0.122))
        self.head = Bone(
            neck, self.chest(neck), self.chest.r @ rx(0.33 + 0.04 * sin(w - 0.86)) @ rz(-0.069 * sin(w))
        )

    def leg(self, s, side):
        if self.moving:
            return super().leg(s, side)
        hip, knee, ankle = limbs(s, True)[1]
        hip_goal = self.hip(hip)
        ky = -0.144
        knee_goal = V(
            [
                s * 0.132,
                ky,
                hip_goal[2]
                - np.sqrt(
                    ((hip - knee) ** 2).sum() - (hip_goal[1] - ky) ** 2 - (hip_goal[0] - s * 0.132) ** 2
                ),
            ]
        )
        to_sole = unit(V([s * 0.087, 1.0, 0.033]))
        ankle_goal = knee_goal + to_sole * np.linalg.norm(knee - ankle)
        thigh = Bone(hip, hip_goal, align(knee - hip, knee_goal - hip_goal))
        shin = Bone(knee, knee_goal, align(ankle - knee, to_sole))
        foot = Bone(ankle, ankle_goal, rz(-s * 0.077) @ rx(-pi + 0.116))
        self.transform(self.g["thigh" + side], thigh)
        self.transform(self.g["calf" + side], shin)
        self.transform(self.g["foot" + side], foot)
        return thigh

    def arm(self, s, side):
        limb, upper, fore, hand = restraint(s)
        _, elbow, wrist, grip = limb[:4]

        def follow(b):
            return Bone(target=self.chest(b.d), r=self.chest.r @ b.r)

        upper, fore, hand = map(follow, (upper, fore, hand))
        ix = self.g["upperarm" + side]
        self.transform(ix, upper, fore, smooth(elbow[2] + 0.057, elbow[2] - 0.053, self.p[ix, 2]))
        skin = self.g["skin"]
        x, _, z = self.p[skin].T
        ix = skin[(s * x > 0.19) & (z < 1.28)]
        w = (self.p[ix] - wrist) @ unit(grip - wrist if s < 0 else wrist - elbow)
        self.transform(ix, fore, hand, smooth(-0.027, 0.021, w))

    def finish(self):
        v, n = super().finish()
        if not self.moving:
            # One vertical root adjustment, not deformation of the contact patch.
            v[:, 2] += 0.001 - v[:, 2].min()
        return v, n


class Kneel:
    seconds = {"Civic": {"idle": 94 / 30, "walk": 17 / 30}}

    @staticmethod
    def pose(p, n, g, role, clip, t):
        return Escort(p, n, g, clip, t).finish()


class Press:
    """Bend textile hems and feather tips against the ground, never the rig.

    The hook is continuous in position and slope at height h. In the lower
    band distal fibres are laid towards the top of the fallen figure. The
    normal follows the inverse transpose of the same local deformation.
    """

    def __init__(self, take, stage, role):
        import json

        self.core = take
        self.seconds = take.seconds
        parts = json.loads((stage / (role + "Source.json")).read_bytes())
        soft = [
            i
            for i, (name, _, _) in enumerate(parts)
            if name.startswith(
                ("Sun / Fan", "Sun / Flight mantle", "Sun / Lappet", "Sun / Skirt", "Sun / Pelt mantle")
            )
        ]
        with np.load(stage / (role + ".npz")) as cage:
            self.soft = np.flatnonzero(np.isin(cage["obj"], soft))

    def pose(self, p, n, g, role, clip, t):
        v, n0 = self.core.pose(p, n, g, role, clip, t)
        if clip != "death":
            return v, n0
        h = 0.052
        ix = self.soft[v[self.soft, 2] < h]
        z = v[ix, 2]
        slope = np.exp((z - h) / (h - 0.001))
        dz = 0.001 + (h - 0.001) * slope - z
        v[ix, 2] += dz
        v[ix, 1] += 0.56 * dz
        n0[ix, 2] = (n0[ix, 2] + 0.56 * (1 - slope) * n0[ix, 1]) / slope
        n0[ix] /= np.linalg.norm(n0[ix], axis=1)[:, None]
        return v, n0


def produce(stage, key):
    r = roll[key]
    if r.role != "Civic":
        from animate import issue

        issue(stage, r.stock, pattern=r, drape=Press if r.crown in ("鹰", "月", "日") else None)
        return
    if r.part == "captive":
        take = Kneel()
    else:
        import civic_motion as labour

        class Quarry(labour.Take):
            def pose(self, p, n, groups, role, clip, t):
                return super().pose(p, n, groups, role, "mine" if clip == "gather" else clip, t)

        take = Quarry(stage)
        take.seconds["Civic"] = {
            k: d / 30
            for k, d in zip(
                ("idle", "walk", "run", "attack", "death", "gather", "build", "mine"),
                (82, 17, 14, 38, 42, 48, 28, 48),
                strict=True,
            )
        }
        take.logs["run"] = []
    bake(
        stage,
        stage / "issued",
        r.role,
        animation=take,
        roster={r.role: r.asset},
        joints=lambda mesh, role: joints(mesh, "Levy"),
    )
    if r.part != "captive":
        take.record(stage, stage / "issued", r.asset)


if __name__ == "__main__":
    produce(Path(sys.argv[-2]), sys.argv[-1])
