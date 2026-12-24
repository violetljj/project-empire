"""Read back actual VAT, register the limbs independently of the staff, check casts."""

from pathlib import Path
import sys
import json
import numpy as np

sys.dont_write_bytecode = True
here = Path(__file__).resolve().parent
sys.path[:0] = [str(here), str(here.parent / "form-guard"), str(here.parents[4] / "vat")]
from arm_review import review
from motion_math import limbs, unit
from motion_arms import STAFF, FREE
from chan_issue import ASSET
from qiang_check import register
from codec import read_png


def decode(stage):
    folder = stage / "issued" / "desktop" / "vat" / ASSET
    meta = json.loads((folder / "vat.json").read_text("utf8"))
    f, v, w = meta["frames"], meta["vertices"], meta["atlas"]["width"]
    atlas = read_png(folder / "positions.png")
    pixels = atlas.reshape((-1, f, w, 3)).transpose(1, 0, 2, 3).reshape(f, -1, 3)[:, :v]
    lo, hi = map(np.array, (meta["bounds"]["min"], meta["bounds"]["max"]))
    p = lo + pixels * (hi - lo) / 65535
    return p[:, :, [0, 2, 1]] * [2, -2, 2], meta["clips"]


def check(stage):
    poses, clips = decode(stage)
    with np.load(stage / "Friar.npz") as model:
        p, g = model["p"], model["groups"]
    result = {}
    failures = []
    pole = g == "prop_r"
    for clip in clips:
        name = clip["name"]
        i = clip["firstFrame"]
        v = poses[i : i + clip["frameCount"]]
        shaft = np.array([register(p[pole], frame[pole], [STAFF, STAFF + [0, 0, 0.95]]) for frame in v])
        axis = unit(shaft[:, 1] - shaft[:, 0])
        ground = v[:, :, 2].min(0)
        print(
            name,
            "minimum",
            g[ground.argmin()],
            round(float(ground.min()), 4),
            "staff",
            round(float(ground[pole].min()), 4),
        )
        if ground.min() < -0.002:
            failures.append((name, "ground"))
        result[name] = {}
        for side, s, socket in [("_r", -1, STAFF), ("_l", 1, FREE)]:
            (a, b, c), _ = limbs(s, True)
            up = g == "upperarm" + side
            low = g == "lowerarm" + side
            hand = g == "hand" + side
            points = []
            gaps = []
            for frame in v:
                shoulder, elbow = register(p[up], frame[up], [a, b])
                hinge, end = register(p[low], frame[low], [b, c])
                wrist, grip = register(p[hand], frame[hand], [c, socket])
                gaps.append(max(np.linalg.norm(elbow - hinge), np.linalg.norm(wrist - end)) * 1000)
                points.append([shoulder, elbow, wrist, grip])
            pts = np.array(points)
            held = np.full(len(v), s < 0 and name != "death")
            report = review(
                *pts.transpose(1, 0, 2),
                held=held,
                limits={
                    "elbow_min": 39,
                    "elbow_max": 169,
                    "wrist_max": 45,
                    "step_max": 24,
                    "spike_max": 10,
                },
            )
            report["seam_mm"] = gaps
            if max(gaps) > 0.12 or report["violations"]:
                failures.append((name, side, max(gaps), report["violations"][:1]))
            print(
                side,
                {
                    k: round(x["value"], 1)
                    for k, x in report["overall"]["peaks"].items()
                    if "speed" not in k
                },
            )
            if held.any():
                offset = np.linalg.norm(pts[:, 3] - shaft[:, 0], axis=1) * 1000
                radius = (
                    np.linalg.norm(np.cross(v[:, hand] - shaft[:, 0, None], axis[:, None]), axis=2)
                    * 1000
                )
                contacts = (radius < 18.5).sum(1)
                report.update(
                    offset_mm=offset.tolist(),
                    contact_vertices=contacts.tolist(),
                    radius_mm=radius.min(1).tolist(),
                )
                print("grip drift mm", offset.max(), "radius", radius.min(), "contacts", contacts.min())
                if offset.max() >= 0.15 or radius.min() < 16.3 or contacts.min() < 20:
                    failures.append((name, "grasp"))
            if name == "attack":
                rise = pts[len(v) // 2, 3] - pts[0, 3]
                print("lift", rise)
                if rise[2] < (0.12 if s < 0 else 0.45):
                    failures.append((name, "lift", side))
            result[name][side] = report
    (stage / "arms.json").write_text(json.dumps(result, indent=2))
    assert not failures, failures


if __name__ == "__main__":
    check(Path(sys.argv[-1]))
