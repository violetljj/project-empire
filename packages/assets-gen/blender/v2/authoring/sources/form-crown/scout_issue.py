"""30 Hz scout, with a saber arc instead of the lance couched through the charge."""

import sys
from math import sin
from pathlib import Path

here = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path[:0] = [str(here), str(here.parent / "form-oath"), str(here.parent / "form-guard")]
import canter
import canter_rider
import issue
from field import bake
from motion_math import Bone, V, align, mix
from scout_stations import ARMS, BIND, PALM, READY, arm_frame

seconds = {"Scout": canter.seconds["Knight"]}
roster = {"Scout": "v2_scout_cavalry_west_europe"}


def joints(mesh, role):
    links = issue.joints(mesh, "Knight")
    links[(mesh["groups"] == "M.Body") & (mesh["p"][:, 2] > 2.155), 0] = 3 * 17
    return links


def sword_arm(a, chest):
    start, joint, wrist = canter_rider.ARMS[-1]
    # Forward kinetics: the shoulder starts the swing, the elbow opens
    # outwards, and the edge follows the forearm. Never drive the sword
    # independently of the metacarpals just to move the tip further ahead.
    swing = a.pulse(0.39, 0.73, 0.744, 0.98) if a.attack else 0.0
    drive = a.pulse(0.325, 0.523, 0.583, 0.78) if a.attack else 0.0
    setup = a.pulse(0.0, 0.23, 0.292, 0.474) if a.attack else 0.0
    elbow = mix(V(READY), V([-0.97, 0.39, 0.035]), setup)
    elbow = mix(elbow, V([-0.92, -0.41, -0.235]), swing)
    elbow = mix(elbow, V([-0.73, -0.613, -0.275]), drive)
    elbow += V([-0.087, -0.119, 0.106]) * a.move
    elbow += V([-0.081, -0.098, 0.11]) * a.set
    pitch = BIND[1] + 0.047 * sin(a.c) + 0.23 * a.fast + 0.13 * a.charge + 0.265 * a.fall
    pitch += -0.98 * setup + 1.235 * swing + 0.16 * drive
    yaw = BIND[2] + 0.18 * setup + 0.065 * swing + 0.17 * drive - 0.078 * a.set
    bend = BIND[3] - 0.1 * setup + 0.177 * drive + 0.026 * a.charge
    turn = BIND[4] + 0.063 * drive - 0.21 * swing - 0.19 * setup
    if a.attack:
        # The old side-on silhouette hid a cut parallel to the horse,
        # outside the opponent's shoulder. Lead with the elbow, then
        # close the wrist over the neck without moving the grip socket.
        inside = a.pulse(0.333, 0.502, 0.62, 0.827)
        elbow += V([0.19, -0.36, 0.04]) * inside
        pitch -= 0.185 * inside
        yaw += 0.142 * inside
        bend += 0.20 * inside
        turn += 0.06 * inside
    u, v, rotation = arm_frame(elbow, pitch, yaw, bend, turn)
    shoulder = chest(start)
    elbow = shoulder + a.back.r @ u
    end = elbow + a.back.r @ v
    upper = Bone(joint, elbow, align(joint - start, elbow - shoulder))
    forearm = Bone(wrist, end, align(wrist - joint, end - elbow))
    hand = Bone(wrist, end, a.back.r @ rotation @ PALM.T)
    side = a.p[:, 0] < 0
    a.apply(a.ispart("upper") & side, upper)
    a.apply(a.ispart("bracer") & side, forearm)
    a.apply((a.ispart("skin") & side) | a.ispart("lance"), hand)


class Patrol(canter.Canter):
    def __init__(self, p, n, groups, clip, t):
        super().__init__(p, n, groups, clip, t)
        self.travel = 2.90 * 2 * seconds["Scout"][clip]
        face = self.ispart("skin") & (p[:, 2] > 2.155)
        self.parts["skin"][face] = False
        self.parts["helmet"] |= face
        # A scout rides up out of the saddle, never down behind a lance.
        self.lean -= 0.19 * self.charge - 0.187 * self.hit


def pose(p, n, groups, role, clip, t):
    if t >= 1.0 and clip not in ("death", "recoil"):
        t = 0
    return Patrol(p, n, groups, clip, t).produce()


def issue_scout(stage):
    arm, arms, neck = canter_rider.arm, canter_rider.ARMS, canter_rider.NECK
    try:
        canter_rider.arm = lambda a, s, c: sword_arm(a, c) if s < 0 else arm(a, s, c)
        canter_rider.ARMS = {s: V(rows) for s, rows in ARMS.items()}
        canter_rider.NECK = V([0.0, -0.015, 2.306])
        bake(
            stage,
            stage / "issued",
            "Scout",
            animation=sys.modules[__name__],
            roster=roster,
            joints=joints,
        )
    finally:
        canter_rider.arm, canter_rider.ARMS, canter_rider.NECK = arm, arms, neck


if __name__ == "__main__":
    issue_scout(Path(sys.argv[-1]))
