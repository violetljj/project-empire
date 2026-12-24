"""Check motion contacts on the actual encoded 16-bit stream, separately
from guard-frames' byte-level validation. Millimetres in master (human) space."""

import json
from pathlib import Path
import subprocess
import sys

import numpy as np

here = Path(__file__).resolve().parent
sys.path[:0] = [str(here)] + [
    str(here.parent / ("form-" + s)) for s in ("guard", "oath", "jade", "court", "crown", "banner")
]
from tribes import catalog
from contacts import decoder, transfer
from march_arms import forward, POINTS
from motion_arms import STAFF, GRIP
from arbalest_stations import GRIP as TRIGGER, REST, FRONT
from dart_socket import GRIP as DART


def stations(key):
    if key == "Nu":
        return [(TRIGGER, "Sword • trigger"), (TRIGGER - REST[:, 1] * FRONT, "Sword • foregrip")]
    if key == "Order":
        return [(np.array([-0.347, -0.3812, 1.1558]), "prop_r")]
    if key == "Gong":
        return [(GRIP, "prop_l")]
    if key == "Dun":
        return [(forward(True)[3], "Sword • braided hilt"), (POINTS[True, 1][3], "Escutcheon • grip")]
    if key == "Dart":
        return [(DART, "Sword • throwing dart"), (POINTS[True, 1][3], "Escutcheon • wrapped")]
    if key == "Min":
        return [(forward(False)[3], "Lower | prop_r | pear")]
    if key == "Pioneer":
        return [(POINTS[True, s][3], "Sword • ash") for s in (-1, 1)]
    if key == "Petard":
        return [(np.array([0.286 * s, -0.46, 1.182]), "Sword • bail") for s in (-1, 1)]
    return [(STAFF, "prop_r")]


def audit(stage, key):
    stage = stage / key
    row = catalog[key]
    folder = stage / "issued/desktop/vat" / row.asset
    meta = json.loads((folder / "vat.json").read_bytes())
    raw = subprocess.check_output(["node", "-e", decoder, str(folder / "positions.png")])
    frame_count = meta["frames"]
    width = meta["atlas"]["width"]
    samples = np.frombuffer(raw, dtype="<u2").reshape(-1, frame_count, width, 3).transpose(1, 0, 2, 3)
    lo, hi = [np.array(meta["bounds"][k]) for k in ("min", "max")]
    model = np.load(stage / (row.role + ".npz"))
    p, g = model["p"].astype(float), model["groups"]
    assert len(p) == meta["vertices"]

    def read(ix):
        return (lo + samples[:, ix // width, ix % width, :] * ((hi - lo) / 65535.0))[:, :, [0, 2, 1]] * [
            2,
            -2,
            2,
        ]

    def closest(mask, c, r, name):
        found = np.flatnonzero(mask)
        dist = np.linalg.norm(p[found] - c, axis=1)
        selected = found[dist <= r]
        if len(selected) < 10:
            selected = found[np.argsort(dist)[:24]]
        assert len(selected) >= 5, (key, name, len(selected))
        return selected

    result = []
    for center, part in stations(key):
        hand = closest(np.isin(g, ["M.Body", "hand_l", "hand_r"]), center, 0.052, "hand")
        tool = closest(np.char.startswith(g, part), center, 0.149, part)
        if key == "Pioneer":
            tool = np.flatnonzero(np.char.startswith(g, part))
        # Align the reference to frame 0. Some captures compress the glove
        # against the shaft at bind time. A constant compression is not slip.
        h = read(hand)
        t = read(tool)
        pivot = transfer(p[tool], t[:1], center)[0]
        if key == "Pioneer":
            pivot = transfer(p[hand], h[:1], center)[0]
        grip = transfer(h[0], h, pivot)
        prop = transfer(t[0], t, pivot)
        delta = grip - prop
        if key == "Pioneer":
            from pioneer_motion import REST

            axis = REST[3:6] / np.linalg.norm(REST[3:6])
            along = transfer(t[0], t, pivot + axis) - prop
            delta -= along * (along * delta).sum(axis=1, keepdims=True)
        # During the throw the simulated projectile takes over; then the
        # palm slides back along the replacement shaft, not away from it.
        release = None
        if key == "Dart" and "throwing" in part:
            from dart_socket import AXIS

            axis = transfer(p[tool], t[:1], center + AXIS)[0] - pivot
            direction = transfer(t[0], t, pivot + axis) - prop
            distance = (delta * direction).sum(axis=1, keepdims=True)
            active = next(c for c in meta["clips"] if c["name"] == "attack")
            phase = (np.arange(frame_count) - active["firstFrame"]) / (active["frameCount"] - 1)
            release = (phase > 0.56) & (phase < 0.8)
            slide = (phase >= 0.8) & (phase < 0.93)
            assert abs(abs(distance[slide]).max() - 0.26) < 0.001
            delta[slide] -= (direction * distance)[slide]
        dist = np.linalg.norm(delta, axis=1) * 1000
        limits = {}
        for clip in meta["clips"]:
            if clip["name"] == "death":
                continue
            start = clip["firstFrame"]
            motion = dist[start : start + clip["frameCount"]]
            if release is not None:
                motion = motion[~release[start : start + clip["frameCount"]]]
            limits[clip["name"]] = round(float(np.max(motion)), 3)
        result.append(dict(prop=part, hand=len(hand), tool=len(tool), maxMM=limits))
    return dict(asset=row.asset, frames=frame_count, checks=result)


if __name__ == "__main__":
    for key in sys.argv[2:]:
        state = audit(Path(sys.argv[1]), key)
        print(json.dumps(state, ensure_ascii=False), flush=True)
        (Path(sys.argv[1]).parent / (key + ".contacts.json")).write_text(
            json.dumps(state, indent=2, ensure_ascii=False), encoding="utf8"
        )
