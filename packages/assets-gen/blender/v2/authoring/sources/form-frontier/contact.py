"""Check actual author GLB/VAT, not just bind. Run from repo with Python 3.12 and NumPy."""

import hashlib
import json
import struct
import subprocess
import sys

import numpy as np
from patterns import CATALOG, here, out, uid
from watch_stage import names

sys.path[:0] = [
    str(here.parent / ("form-" + k)) for k in ("oath", "guard", "banner", "steeds", "court", "crown")
]
import contacts
from arm_review import review
from cavalier_motion import ARMS, GRIP, REIN
from gunner_stations import FRONT, REST
from gunner_stations import GRIP as SHOT
from march_arms import POINTS

root = here.parents[6] / "tmp" / "frontier50"


def qa(role):
    stage = root / "_scratch" / role
    key = uid(role)
    rider = CATALOG[role][-1] == "mount"
    station = "Shuo" if rider else names[role]
    model = stage / "issued" / "desktop" / (key + ".glb")
    folder = model.parent / "vat" / key
    raw = model.read_bytes()
    n = struct.unpack_from("<I", raw, 12)[0]
    gltf = json.loads(raw[20 : 20 + n])
    tri = [gltf["accessors"][m["primitives"][0]["indices"]]["count"] // 3 for m in gltf["meshes"]]
    node = gltf["nodes"][0]["name"]
    vat = json.loads((folder / "vat.json").read_bytes())
    assert hashlib.sha256(raw).hexdigest() == vat["sourceSha256"]
    with np.load(stage / (station + ".npz")) as data:
        p, g = data["p"].astype(float), data["groups"]
    with np.load(stage / (station + "Source.npz")) as data:
        source = sum(len(data[k]) for k in data.files if k.startswith("t"))
    frames = vat["frames"]
    width = vat["atlas"]["width"]
    b = subprocess.check_output(["node", "-e", contacts.decoder, str(folder / "positions.png")])
    encoded = np.frombuffer(b, "<u2").reshape(-1, frames, width, 3).transpose(1, 0, 2, 3)
    lo, hi = (np.array(vat["bounds"][k]) for k in ("min", "max"))
    live = np.ones(frames, dtype=bool)
    at = next(c["firstFrame"] for c in vat["clips"] if c["name"] == "attack")
    for c in vat["clips"]:
        if c["name"] == "death":
            live[c["firstFrame"] : c["firstFrame"] + c["frameCount"]] = False

    def xyz(mask):
        ids = np.flatnonzero(mask)
        res = lo + encoded[:, ids // width, ids % width, :] * ((hi - lo) / 65535.0)
        return res[:, :, [0, 2, 1]] * [2, -2, 2]

    result = {
        "id": key,
        "source": source,
        "triangles": tri,
        "node": node,
        "frames": frames,
        "vertices": len(p),
    }

    def part(name):
        return np.char.startswith(g, name)

    def rec(mask, point):
        assert mask.sum() >= 5, (key, point, mask.sum())
        return contacts.transfer(p[mask], xyz(mask), point)

    def contact(s, c, tool, hand=None, active=None):
        a, elbow, wrist = ARMS[s] if rider else POINTS[True, s][:3]
        if role in ["Yan", "Lei"]:
            a, elbow, wrist = np.array(
                json.loads((stage / "Arms.json").read_text())["l" if s > 0 else "r"]
            )
        if hand is None:
            hand = (g == "M.Body") & (np.linalg.norm(p - c, axis=1) < 0.057)
        active = live if active is None else active
        h = rec(hand, c)
        if tool is not None:
            tool = tool & (np.linalg.norm(p - c, axis=1) < 0.132)
            grip = rec(tool, c)
        upper = part("Arm •") & (p[:, 0] * s > 0)
        lower = part("Forearm") & (p[:, 0] * s > 0)
        A, B, C = rec(upper, a), rec(upper, elbow), rec(lower, wrist)
        stats = {}
        if tool is not None:
            d = np.linalg.norm(grip - h, axis=1) * 1000.0
            stats["peakDriftMm"] = round(float(d[active].max()), 3)
            stats["sampleCount"] = int(active.sum())
        for clip in vat["clips"]:
            if clip["name"] == "death":
                continue
            i = clip["firstFrame"]
            cut = slice(i, i + clip["frameCount"])
            metrics = review(A[cut], B[cut], C[cut], h[cut])["overall"]["peaks"]
            stats[clip["name"]] = {
                k: round(v["value"], 2)
                for k, v in metrics.items()
                if k in ["wrist_max", "elbow_min", "elbow_max", "step_max"]
            }
        if role == "Gong":
            from pioneer_motion import REST as center

            m = part("Sword • ash")
            start = rec(m, center[:3])
            axis = rec(m, center[:3] + center[3:6]) - start
            axis /= np.linalg.norm(axis, axis=1)[:, None]
            offset = h - start
            delta = offset - axis * np.sum(axis * offset, axis=1)[:, None]
            stats["peakLateralDriftMm"] = round(
                float(np.linalg.norm(delta[live], axis=1).max() * 1000), 3
            )
        result["left" if s > 0 else "right"] = stats

    if rider:
        contact(-1, GRIP, part("Lance") if role != "Yu" else None)
        contact(
            1,
            REIN,
            part("Bridle • Hand")
            if role != "Yu"
            else part("Lance • shaft Horn") & (np.abs(p[:, 2] - REIN[2]) < 0.073),
        )
        if role == "Long":
            from mounted_shot import AXIS

            m = part("Lance • shaft Dragon")
            d = rec(m, GRIP + AXIS) - rec(m, GRIP)
            result["aim"] = d[at + 25].round(5).tolist()
        from scipy.spatial import cKDTree

        # Vertex-pair witness, not a proof of continuous surface separation.
        checks = (
            [
                ("Lance • shaft Cord", "Armet", "bowstringHelmet"),
                ("Lance • shaft Dart", "Armet", "arrowHead"),
                ("Lance • shaft Horn", "Destrier", "bowHorse"),
            ]
            if role == "Yu"
            else [
                ("Lance", "Armet", "weaponHead"),
                ("Lance", "Destrier", "weaponHorse"),
            ]
        )
        for subject, target, keyname in checks:
            small = xyz(part(subject))
            big = xyz(part(target))
            indices = np.flatnonzero(live)
            d = [cKDTree(big[i]).query(small[i])[0].min() for i in indices]
            result[keyname] = (round(float(min(d) * 1000), 2), int(indices[np.argmin(d)]))
    elif role in ["Yan", "Lei"]:
        for s in [-1, 1]:
            p0 = (
                SHOT - REST[:, 1] * (FRONT if s > 0 else 0)
                if role == "Yan"
                else np.array([0.286 * s, -0.46, 1.182])
            )
            mask = part("Sword • " + ("bail" if role == "Lei" else "trigger" if s < 0 else "foregrip"))
            active = live.copy()
            if role == "Yan" and s < 0:
                active[at + 54 : at + 84] = False
            contact(s, p0, mask, active=active)
    elif role in ["Li", "Ping", "Biao", "Yao", "Gong"]:
        from dart_socket import GRIP as dart
        from pavise_socket import GRIP as mace

        for s in [-1, 1]:
            c = POINTS[True, s][3]
            if role == "Biao" and s < 0:
                c = dart
            if role == "Ping" and s < 0:
                c = mace
            active = live.copy()
            if role == "Biao" and s < 0:
                active[at + 28 : at + 51] = False
            contact(
                s,
                c,
                None if role == "Gong" else part("Escutcheon" if s > 0 else "Sword"),
                active=active,
            )
    print(json.dumps(result, ensure_ascii=False), flush=True)
    (out / (role + "QA.json")).write_text(json.dumps(result, indent=2))


if __name__ == "__main__":
    for k in sys.argv[1:]:
        qa(k)
