"""Decode actual VAT and solve the local rigid fits independently for each item."""

import json
import struct
import subprocess
import sys

from ordos import HERD, HERE, HOME

sys.path[:0] = [str(HERE.parent / ("form-" + k)) for k in ["oath", "banner", "guard"]]
import numpy as np
from arm_review import review
from cavalier_motion import ARMS, GRIP, REIN, SHAFT
from contacts import decoder, transfer
from motion_math import Z
from motion_math import unit as direction

ROOT = HOME / "tmp" / "steeds50"
R = np.linalg.norm


def sample(stage, unit):
    desktop = stage / "issued" / "desktop"
    folder = desktop / "vat" / unit.asset
    meta = json.loads((folder / "vat.json").read_bytes())
    width = meta["atlas"]["width"]
    total = meta["frames"]
    raw = subprocess.check_output(
        ["node", "-e", decoder, str(folder / "positions.png")], cwd=HOME
    )
    vault = np.frombuffer(raw, "<u2").reshape(-1, total, width, 3).transpose(1, 0, 2, 3)
    vault = vault.reshape(total, -1, 3)[:, : meta["vertices"]]
    lo, hi = (np.array(meta["bounds"][k], "f") for k in ["min", "max"])
    q = (lo + vault * ((hi - lo) / 65535.0))[:, :, [0, 2, 1]] * np.array(
        [2, -2, 2], "f"
    )
    clips = {
        c["name"]: slice(c["firstFrame"], c["firstFrame"] + c["frameCount"])
        for c in meta["clips"]
    }
    low = np.load(stage / "Knight.npz")
    p, g = low["p"].astype(float), low["groups"]
    glb = (desktop / (unit.asset + ".glb")).read_bytes()
    size = struct.unpack_from("<I", glb, 12)[0]
    data = json.loads(glb[20 : 20 + size])
    faces = []
    for mesh in data["meshes"]:
        ac = data["accessors"][mesh["primitives"][0]["indices"]]
        view = data["bufferViews"][ac["bufferView"]]
        offset = 28 + size + view.get("byteOffset", 0) + ac.get("byteOffset", 0)
        faces.append(np.frombuffer(glb, "<u2", ac["count"], offset).reshape(-1, 3))
    return p, g, q, clips, faces


def audit(stage, unit):
    p, g, q, clips, faces = sample(stage, unit)
    names = np.unique(g)

    def part(*prefix):
        return np.isin(g, [x for x in names if x.startswith(prefix)])

    live = np.ones(len(q), bool)
    live[clips["death"]] = False

    def fit(mask, center):
        return transfer(p[mask], q[:, mask].astype(float), center)

    def delta(x, y):
        return round(float(R(x - y, axis=1)[live].max() * 1000), 4)

    report = {
        "id": unit.asset,
        "frames": len(q),
        "vertices": len(p),
        "surfaces": {},
        "contact": {},
    }
    for tag in [
        "M.Body",
        "Arm •",
        "Forearm",
        "Armet",
        "Lance",
        "Sabatons",
        "Greave",
        "Stirrups",
        "Destrier • Anatomy",
        "Destrier • Hooves",
        "Bridle • Lead",
        "Saddle • tree",
    ]:
        m = part(tag)
        counts = [int(m[f[:, 0]].sum()) for f in faces]
        report["surfaces"][tag] = counts
        if min(counts) == 0:
            raise ValueError((tag, counts))
    for s, center, axis in [(-1, GRIP, SHAFT), (1, REIN, Z)]:
        label = "right" if s < 0 else "left"
        side = p[:, 0] * s > 0
        palm = side & part("M.Body")
        fore = side & part("Forearm")
        a, b, c = ARMS[s]
        # Omit only the blended shoulder transition from this rigid fit.
        sleeve = side & part("Arm •") & (((p - a) @ direction(b - a)) > 0.074)
        chest = part("Chest | Scaled coat", "Chest | Plain deel")
        A, B, C, H = fit(sleeve, a), fit(sleeve, b), fit(fore, c), fit(palm, center)
        foot = part("Sabatons") & side
        iron = side & part("Stirrups") & (p[:, 2] < 0.93)
        tread = np.array([s * 0.478, -0.17845, 0.892])
        grip = part("Lance • shaft") if s < 0 else part("Bridle • Hand")
        if unit.tool == "bow":
            grip = part("Lance • shaft Horn") if s > 0 else np.zeros_like(grip)
        along = (p - center) @ axis
        radius = R(p - center - along[:, None] * axis, axis=1)
        handle = grip & (abs(along) < 0.073) & (radius < 0.034)
        drifts = {
            "tread": delta(fit(iron, tread), fit(foot, tread)),
            "shoulder": delta(A, fit(chest, a)),
            "elbow": delta(B, fit(fore, b)),
            "wrist": delta(C, fit(palm, c)),
        }
        if handle.sum() >= 3:
            drifts["palm"] = delta(H, fit(handle, center))
        elif not (unit.tool == "bow" and s < 0):
            raise ValueError(("No tool", label, int(handle.sum())))
        angles = {}
        for clip, sl in clips.items():
            peaks = review(A[sl], B[sl], C[sl], H[sl])["overall"]["peaks"]
            angles[clip] = {k: round(v["value"], 2) for k, v in peaks.items()}
        report["contact"][label] = {"driftMm": drifts, "angles": angles}
        print(unit.code, label, drifts, angles["attack"], flush=True)
    if unit.tool == "bow":
        # Measure the actual meeting point of the two string halves. A hand
        # centre alone is a poor proxy for a moving nock during the loose.
        nock = part("Lance • shaft Cord") & (
            R(p - REIN - [0.0, 0.181, 0.071], axis=1) < 0.027
        )
        fingers = part("M.Body") & (p[:, 0] < 0)
        attack = q[clips["attack"]]
        dist = R(attack[:, nock].mean(1)[:, None] - attack[:, fingers], axis=2).min(
            axis=1
        )
        # Sampled strike spans 1.5 s at 30Hz; draw ends at 55.2%.
        held = int(0.552 * (len(attack) - 1)) + 1
        report["nockToNearestGloveVertexMm"] = {
            "drawFrames": held,
            "drawMax": round(float(dist[:held].max() * 1000), 2),
            "releaseMax": round(float(dist.max() * 1000), 2),
            "recovery": round(float(dist[-1] * 1000), 2),
        }
        assert dist[:held].max() < 0.012 and dist.max() > 0.4 and dist[-1] < 0.012
    report["seamMm"] = {
        clip: round(float(R(q[sl][-1] - q[0], axis=1).max() * 1000), 4)
        for clip, sl in clips.items()
        if clip in ("recoil", "attack")
    }
    for contact in report["contact"].values():
        assert max(contact["driftMm"].values()) < 0.1, contact
        for angles in contact["angles"].values():
            assert angles["wrist_max"] < 36 and angles["elbow_min"] > 35, angles
            assert angles["elbow_max"] < 175, angles
    assert max(report["seamMm"].values()) < 0.1, report["seamMm"]
    (ROOT / (unit.code + "Fit.json")).write_text(
        json.dumps(report, indent=2), encoding="utf8"
    )
    return report


if __name__ == "__main__":
    for code in sys.argv[1:]:
        audit(ROOT / "_scratch" / code, next(u for u in HERD if u.code == code))
