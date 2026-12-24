"""Task-specific motion derived from one armature, in metres. 30 Hz, 8 VAT clips."""

import json
import sys
from pathlib import Path

import numpy as np
from mathutils import Matrix

here = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path[:0] = [str(here), str(here.parent / "form-guard"), str(here.parent / "form-oath")]
from field import bake, save
from issue import joints
from march import Step
from march_arms import POINTS, arms, forward, frame, through
from motion_math import Bone, V, rx, ry, rz, smooth, unit

DURATION = {
    "idle": 82,
    "walk": 17,
    "attack": 38,
    "death": 42,
    "gather": 40,
    "build": 28,
    "mine": 48,
    "forage": 52,
}
TOOL = {"attack": "axe", "gather": "axe", "build": "mallet", "mine": "pick"}
BASIS = V([[1.0, 0.0, 0.0], [0.0, 0.0, 1.0], [0.0, -1.0, 0.0]])
SOCKET = V([0.0, 0.14, 1.252])
ARM = forward(False)
LEFT = POINTS[False, 1]
PALM = frame(ARM[4], ARM[3] - ARM[2])


class Labour(Step):
    def __init__(self, p, n, groups, clip, t):
        self.clip = clip
        self.task = clip in ("gather", "build", "mine", "forage")
        self.pick = clip == "forage"
        self.phase = t if t != 1 or clip in ("attack", "death") else 0.0
        super().__init__(p, n, groups, "Levy", "idle" if self.task else clip, self.phase)
        if not self.task:
            return
        mine = clip == "mine"
        build = clip == "build"
        wind = self.pulse(0.008, 0.258, 0.317, 0.555)
        down = self.pulse(0.341, 0.577, 0.613, 0.94)
        self.wind = wind
        self.hit = down
        if self.pick:
            down = self.pulse(0.012, 0.435, 0.616, 0.991)
            turn = self.pulse(0.29, 0.52, 0.65, 0.96)
            h = V([0.041 * turn, 0.084 * down, -0.274 * down])
            lean = 0.249 + 0.845 * down
            yaw = 0.151 * turn
        else:
            h = V(
                [
                    -0.019 * wind + 0.018 * down,
                    0.031 * wind - 0.057 * down,
                    -0.041 - 0.044 * down - 0.098 * mine * (0.44 + 0.56 * down),
                ]
            )
            lean = 0.127 - 0.111 * wind + 0.231 * down + (0.174 + 0.148 * down) * mine
            yaw = (0.101 * down - 0.09 * wind) if build else 0.214 * down - 0.231 * wind
        root = V([0.0, -0.006, 0.963])
        self.hip = Bone(root, root + h, rz(0.32 * yaw))
        self.chest = Bone(root, root + h, ry(0.026 * down) @ rx(lean) @ rz(yaw))
        neck = V([0.0, -0.032, 1.532])
        self.head = Bone(neck, self.chest(neck), rx(0.414 * lean + 0.19 + 0.157 * mine) @ rz(0.17 * yaw))

    def action(self, s):
        a, e, w, _grip, _axis = ARM if s < 0 else LEFT
        if s > 0 or self.pick:
            if self.pick:
                theta = -0.228 - 0.197 * self.hit if s < 0 else -0.197 + 0.136 * self.hit
                bend = 0.12 + 0.91 * self.pulse(0.581, 0.843, 0.882, 0.993) if s < 0 else 0.29
                wide = 0.052 + 0.072 * self.hit
            else:
                theta = -0.27 - 0.345 * self.wind + 0.56 * self.hit
                bend = 0.35 + 0.23 * self.wind - 0.17 * self.hit
                wide = 0.16 + 0.122 * self.hit
            upper = Bone(a, self.chest(a), ry(-s * wide) @ rx(theta))
            fore = Bone(e, upper(e), upper.r @ rx(-bend))
            hand = Bone(w, fore(w), fore.r)
            return upper, fore, hand
        # FK arm sweep: wind from the shoulder, follow through the elbow, then
        # pronate towards the face of the tool. The off hand balances outside.
        mine = self.clip == "mine"
        build = self.clip == "build"
        offset = 0.265 if build else -0.104 if mine else 0.0
        base = V([-0.194, 0.392, 0.151, 0.14])
        angles = through(
            [
                (0, base),
                (0.171, V([-0.599 + offset, 0.43, 0.08, 0.24])),
                (0.313, V([-1.426 + offset, 0.634, 0.01, 0.218])),
                (0.408, V([-1.158 + offset, 0.605, 0.092, 0.164])),
                (0.494, V([-0.444, 0.347, 0.184, 0.094])),
                (0.578, V([-0.083, 0.185, 0.405, 0.051])),
                (0.672, V([-0.034, 0.18, 0.408, 0.078])),
                (0.839, V([-0.097, 0.331, 0.155, 0.093])),
                (1, base),
            ],
            self.t,
        )
        theta, bend, roll, wide = angles
        if mine:
            roll += 0.119 * self.hit
        upper = Bone(a, self.chest(a), ry(wide) @ rx(theta))
        fore = Bone(e, upper(e), upper.r @ rx(-bend))
        # Turn around the grip toward the tangent before driving down.
        # A stationary compass direction costs nearly 28 degrees at hammer contact.
        pronation = PALM @ rz(-0.168 * self.pulse(0.302, 0.466, 0.646, 0.819)) @ PALM.T
        hand = Bone(w, fore(w), fore.r @ rx(roll) @ pronation)
        return upper, fore, hand

    def arm(self, s, side):
        a, e, w, grip, axis = ARM if s < 0 else LEFT
        upper, fore, hand = self.action(s) if self.task else arms(self, s)
        if self.death or (self.attack and s > 0):
            hand = Bone(w, fore(w), fore.r)
        idx = self.g["upperarm" + side]
        self.transform(idx, upper, fore, smooth(e[2] + 0.057, e[2] - 0.053, self.p[idx, 2]))
        idx = self.g["mantle"]
        pts = self.p[idx]
        weight = smooth(0.084, 0.273, s * pts[:, 0]) * smooth(1.51, 1.263, pts[:, 2])
        self.u[idx] += (upper(pts) - self.chest(pts)) * (0.69 * weight[:, None])
        skin = self.g["skin"]
        x, _, z = self.p[skin].T
        idx = skin[(s * x > 0.19) & (z < 1.28) & (z > 0.69)]
        distal = (self.p[idx] - w) @ unit(grip - w if s < 0 else w - e)
        self.transform(idx, fore, hand, smooth(-0.034, 0.013, distal))
        if s < 0:
            self.transform(self.g["prop_r"], hand)
            self.right = hand
            self.joints = [upper(a), upper(e), fore(w), hand(grip)]
            self.edge = hand.r @ PALM[:, 1]
            self.axis = hand.r @ axis


class Take:
    def __init__(self, stage):
        self.seconds = {"Civic": {k: v / 30 for k, v in DURATION.items()}}
        self.poses = []
        self.tools = None
        self.logs = {name: [] for name in DURATION}
        hand = np.load(stage / "Reach.npz")
        self.idx = hand["ids"]
        self.dp = hand["delta"]
        self.nrm = unit(hand["normal"])

    def pose(self, p, n, groups, role, clip, t):
        if self.tools is None:
            self.tools = {
                key: np.flatnonzero(groups == "Lower | prop_r | " + key)
                for key in ["axe", "mallet", "pick", "handle"]
            }
            assert all(len(ids) > 5 for ids in self.tools.values())
        active = TOOL.get(clip)
        if active is None:
            p, n = p.copy(), n.copy()
            p[self.idx] += self.dp
            n[self.idx] = self.nrm
        state = Labour(p, n, groups, clip, t)
        v, w = state.finish()
        # Hide every unused piece inside the fist; neither normals nor wrist
        # transform change. Keep just one grip and one working head in play.
        for slot, (key, idx) in enumerate(self.tools.items()):
            if active and key == "handle":
                continue
            if key != active:
                v[idx] = state.right(ARM[3])
            else:
                v[idx] -= state.right.r @ PALM[:, 0] * (slot * 0.181)
        q = Matrix((BASIS @ state.chest.r @ BASIS.T).tolist()).to_quaternion()
        shift = BASIS @ state.chest(SOCKET) * 0.5
        self.poses.append([round(float(x), 6) for x in (*shift, q.x, q.y, q.z, q.w)])
        self.logs[clip].append([a.tolist() for a in [*state.joints, state.axis, state.edge]])
        return v, w

    def record(self, stage, out, asset):
        meta = out / "desktop" / "vat" / asset / "vat.json"
        ref = out / "sources" / "form-guard" / "reference" / (asset + ".json")
        data = json.loads(meta.read_bytes())
        digest = json.loads(ref.read_bytes())
        data["backSocket"] = {"travel": 1.84 * 17 / 30, "scale": 1.0, "poses": self.poses}
        for clip in data["clips"]:
            if clip["loopByDefault"]:
                first = clip["firstFrame"]
                assert self.poses[first] == self.poses[first + clip["frameCount"] - 1]
        digest["metadata"] = save(meta, data)
        save(ref, digest)
        save(stage / "contacts.json", self.logs)


if __name__ == "__main__":
    stage = Path(sys.argv[-2])
    asset = "v2_villager_" + sys.argv[-1]
    out = stage / "issued"
    take = Take(stage)
    bake(
        stage,
        out,
        "Civic",
        animation=take,
        roster={"Civic": asset},
        joints=lambda mesh, role: joints(mesh, "Levy"),
    )
    take.record(stage, out, asset)
