"""Double-hand chop; windup and follow-through are set by the axe, not the spear point."""

import json
from typing import ClassVar
from unittest.mock import patch

import numpy as np
import qiang_field
from motion import Character, seconds
from motion_arms import STAFF, spear
from motion_math import Bone, V, mix, rx, rz, smooth, unit
from roll import uid
from spear_cast import capture, two_hands


class Boarding(Character):
    def __init__(self, p, n, groups, role, clip, t):
        super().__init__(p, n, groups, role, clip, t)
        self.speed = 3.84 * seconds[role][clip]


class Raider(Boarding):
    def frame(self):
        super().frame()
        bias = 0.121 if not self.move else 0.035
        if self.attack:
            bias *= 1 - self.pulse(0, 0.128, 0.907, 1)
        if self.death:
            bias *= smooth(0.101, 0, self.t)
        # Offset the breast over the lead leg. Recompute neck anchor, not
        # just the silhouette, so the beard follows the sight line.
        self.chest = Bone(self.root, self.chest(self.root), rx(bias) @ rz(-0.47 * bias) @ self.chest.r)
        neck = V([0, -0.028, 1.526])
        self.head = Bone(neck, self.chest(neck), rx(0.181 * bias) @ self.head.r)


class Dane(qiang_field.Pike):
    seconds: ClassVar = {"Spear": {k: v for k, v in seconds["Spear"].items() if k != "brace"}}

    def set_point(self, q):
        axe = self.tag == "Ulf"
        catch = q.pulse(0.006, 0.306, 0.737, 0.989)
        # Both peaks arrive at the game clock (0.55): short axe travels a
        # steeper arc. Keep the first hand on the lower socket throughout.
        cut = q.pulse(0.316 if axe else 0.34, 0.556, 0.578, 0.807)
        stop = q.pulse(0.548, 0.634, 0.657, 0.771)
        gather = q.pulse(0.275, 0.354, 0.392, 0.52)
        tilt = (
            0.085
            + 1.074 * catch
            + 0.408 * cut
            + (0.18 if axe else 0.126) * stop
            - (0.126 if axe else 0.062) * gather
        )
        yaw = 0.377 * catch - 0.227 * cut - 0.056 * stop
        seat = mix(q.chest(STAFF), V([-0.291, -0.044, 1.059]), catch)
        seat += (
            V([0.017, -0.355, 0.007]) * cut
            + V([0.016, 0.043, -0.034]) * stop
            + V([-0.012, 0, 0.041 if axe else 0.019]) * gather
        )
        seat[2] = max(seat[2], 1.154 * np.cos(tilt) + 0.018)
        reach = 0.435 - 0.144 * cut - 0.073 * q.pulse(0.56, 0.679, 0.746, 0.851)
        frame = rz(yaw) @ rx(tilt)
        staff = Bone(STAFF, seat, frame @ rz(1.612 * catch))
        q.apply(q.g == "prop_r", staff)
        two_hands(
            q,
            self.hand,
            self.hand["orientation"],
            seat,
            frame,
            yaw,
            tilt,
            catch,
            reach,
            front_roll=-1.62,
            front_ease=0.61,
            rear_roll=0.65,
            bend=(-0.87, 0.342, 0.41),
        )
        return staff

    def pose(self, p, n, g, role, clip, t):
        u, v = super().pose(p, n, g, role, clip, t)
        if clip == "death":
            # A flat axe head settles on its broad face.
            q = Character(p, n, g, role, clip, t)
            rod = spear(q)
            turn = Bone(STAFF, rod(STAFF), rod.r @ rz(0.87 * smooth(0.038, 0.729, t)))
            m = g == "prop_r"
            u[m] = turn(p[m])
            v[m] = n[m] @ turn.r.T
        for side in ("foot_l", "foot_r"):
            m = g == side
            u[m, 2] += max(0, 0.0001 - u[m, 2].min())
        return u, v


def issue(tag, stage, op):
    if op == "bake":
        from field import bake

        capture().bind(stage)
        profile = Dane(stage)
        profile.tag = tag
        with patch.object(qiang_field, "Character", Raider if tag == "Ulf" else Boarding):
            return bake(stage, stage / "issued", "Spear", animation=profile, roster={"Spear": uid(tag)})
    import qiang_check

    qiang_check.ASSET = uid(tag)
    qiang_check.check(stage)
    v, clips = qiang_check.unpack(stage)
    names = [row[0] for row in json.loads((stage / "SpearSource.json").read_bytes())]
    with np.load(stage / "Spear.npz") as d:
        p, idx = d["p"], d["obj"]
    edge = idx == names.index("Q · West crescent")
    haft = idx == names.index("Q · Shaft")
    z = 1.871 if tag == "Ulf" else 1.98
    edge &= p[:, 0] < p[edge, 0].min() + 0.028
    blade = v[:, edge].mean(1)
    center = np.array([qiang_check.register(p[haft], q[haft], [[STAFF[0], STAFF[1], z]])[0] for q in v])
    face = unit(blade - center)
    report = {}
    for c in clips:
        name = c["name"]
        a = c["firstFrame"]
        b = a + c["frameCount"]
        w = face[a:b]
        peak = np.degrees(np.arccos(np.clip((w[1:] * w[:-1]).sum(1), -1, 1))).max()
        report[name] = {"turn": round(float(peak), 3), "minZ": round(float(v[a:b, edge, 2].min()), 4)}
        assert peak < 23 and report[name]["minZ"] > 0
        if name == "attack":
            velocity = np.gradient(blade[a:b], axis=0)
            i = 15 + np.argmax(np.linalg.norm(velocity[15:23], axis=1))
            report[name]["downward"] = round(float(-w[22, 2]), 4)
            report[name]["edgeDot"] = round(float(unit(velocity[i]) @ w[i]), 4)
            assert report[name]["downward"] > 0.92 and report[name]["edgeDot"] > 0.65, report
    (stage / "blade.json").write_text(json.dumps(report, indent=2), encoding="utf8")
    print("EDGE", tag, report, flush=True)
