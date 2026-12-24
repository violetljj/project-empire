"""Check a staged 16-bit VAT for hand-tool contact, head clearance and socket motion."""

import json
import subprocess
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "form-oath"), str(HERE.parent / "form-guard")]
from arm_review import review
from contacts import decoder, transfer
from march_arms import forward, frame
from scipy.spatial import cKDTree


def decode(stage):
    asset = "v2_villager_" + stage.name
    folder = stage / "issued" / "desktop" / "vat" / asset
    meta = json.loads((folder / "vat.json").read_bytes())
    raw = subprocess.check_output(["node", "-e", decoder, str(folder / "positions.png")])
    n = meta["frames"]
    width = meta["atlas"]["width"]
    table = np.frombuffer(raw, dtype="<u2").reshape(-1, n, width, 3).transpose(1, 0, 2, 3)
    lo, hi = [np.array(meta["bounds"][k]) for k in ("min", "max")]

    def sample(ids, selection=slice(None)):
        pts = lo + table[selection][:, ids // width, ids % width, :] * ((hi - lo) / 65535.0)
        return pts[:, :, [0, 2, 1]] * [2, -2, 2]

    return meta, sample


def fittings(low, npz):
    """Verify the actual LOD triangle streams preserve both hands and each working edge."""
    p, g = low["p"], low["groups"]
    _, _, wrist, grip, axis = forward(False)
    _, edge, _ = frame(axis, grip - wrist).T
    face = {}
    for label, stream in [("lod0", low["f"]), *npz.items()]:
        tris = stream.reshape(-1, 3)
        assert np.all(g[tris] == g[tris[:, 0], None])
        parts = {}
        for key in ["left", "right", "handle", "axe", "mallet", "pick"]:
            if key in ["left", "right"]:
                # Check palm-side triangles, not aggregate forearm counts.
                mask = (g == "M.Body") & (p[:, 2] < 0.913) & ((p[:, 0] > 0) == (key == "left"))
                direction = np.array([0.0, 0.0, 1.0])
            else:
                mask = np.char.endswith(g, "| " + key)
                direction = axis if key == "handle" else edge
            fitted = tris[mask[tris].all(axis=1)]
            assert len(fitted) > 10, (label, key, len(fitted))
            retained = np.ptp(p[np.unique(fitted)] @ direction) / np.ptp(p[mask] @ direction)
            assert retained > 0.78, (label, key, retained)
            parts[key] = [len(fitted), round(float(retained), 4)]
        face[label] = parts
    return face


def check(stage):
    low = np.load(stage / "Civic.npz")
    p = low["p"].astype(float)
    g = low["groups"]
    meta, sample = decode(stage)
    log = json.loads((stage / "contacts.json").read_bytes())
    assert meta["vertices"] == len(p)
    shaft = np.flatnonzero(np.char.endswith(g, "| handle"))
    face = np.flatnonzero(np.char.startswith(g, "Head •") | ((g == "M.Body") & (p[:, 2] > 1.49)))
    axial = forward(False)
    grip, axis = axial[-2:]
    x, edge, _ = frame(axis, grip - axial[2]).T
    along = (p - grip) @ axis
    radial = np.linalg.norm(p - grip - axis * along[:, None], axis=1)
    fingers = np.flatnonzero((g == "M.Body") & (abs(along) < 0.044) & (radial < 0.031))
    assert min(len(fingers), len(shaft), len(face)) > 25
    report = {}
    shaft_points = sample(shaft)
    hand = transfer(p[fingers], sample(fingers), grip)
    handles = transfer(p[shaft], shaft_points, grip)
    drift = 1000 * np.linalg.norm(handles - hand, axis=1)
    poses = np.array(meta["backSocket"]["poses"])
    assert len(poses) == meta["frames"] and np.max(abs(np.linalg.norm(poses[:, 3:], axis=1) - 1)) < 0.0001
    assert np.isfinite(poses).all()
    tools = ["axe", "mallet", "pick"]
    for clip in meta["clips"]:
        name = clip["name"]
        n = clip["frameCount"]
        first = clip["firstFrame"]
        frames = slice(first, first + n)
        active = {"attack": "axe", "gather": "axe", "build": "mallet", "mine": "pick"}.get(name)
        checks = review(
            *np.asarray(log[name])[:, :4].transpose(1, 0, 2),
            limits={"wrist_max": 36, "elbow_min": 55, "elbow_max": 175, "step_max": 22, "spike_max": 8},
        )
        assert not checks["violations"], checks["violations"]
        row = {k: round(v["value"], 3) for k, v in checks["overall"]["peaks"].items() if "speed" not in k}
        delta = np.diff(poses[frames, :3], axis=0)
        row["socketStep"] = round(float(np.max(np.linalg.norm(delta, axis=1))), 5)
        if clip["loopByDefault"]:
            assert np.array_equal(poses[first], poses[first + n - 1])
        for j, tool in enumerate(tools):
            ids = np.flatnonzero(np.char.endswith(g, "| " + tool))
            blade = sample(ids, frames)
            if tool != active:
                assert np.ptp(blade, axis=1).max() == 0
                continue
            row["gripDriftMM"] = round(float(drift[frames].max()), 5)
            origin = grip + 0.344 * axis
            src = p[ids] - 0.181 * j * x
            cut = transfer(src, blade, origin)
            outward = transfer(src, blade, origin + edge) - cut
            length = transfer(src, blade, origin + axis) - cut
            velocity = np.gradient(cut, axis=0)
            velocity -= length * (velocity * length).sum(1, keepdims=True)
            agreement = (velocity * outward).sum(axis=1) / np.maximum(
                1e-8, np.linalg.norm(velocity, axis=1)
            )
            impact = agreement[round(0.47 * (n - 1)) : round(0.59 * (n - 1)) + 1]
            row["minEdgeDot"] = round(float(impact.min()), 4)
            carried = np.concatenate([shaft_points[frames], blade], axis=1)
            row["minHeadVertexMM"] = round(
                float(
                    1000
                    * min(cKDTree(k).query(l)[0].min() for k, l in zip(sample(face, frames), carried))
                ),
                3,
            )
        if not active:
            assert np.ptp(shaft_points[frames], axis=1).max() == 0
        report[name] = row
        print(
            name,
            {
                k: v
                for k, v in row.items()
                if k
                not in (
                    "upper_step_max",
                    "upper_spike_max",
                    "fore_step_max",
                    "fore_spike_max",
                    "hand_spike_max",
                    "hand_step_max",
                )
            },
        )
    for name, row in report.items():
        if "gripDriftMM" in row:
            assert row["gripDriftMM"] < 0.5 and row["minEdgeDot"] > 0.9 and row["minHeadVertexMM"] > 10, (
                name,
                row,
            )
    npz = np.load(stage / "CivicRanks.npz")
    counts = [len(low["f"]), *(len(npz[k]) // 3 for k in ("lod1", "lod2", "lod3"))]
    data = {
        "id": meta["assetId"],
        "triangles": counts,
        "contactParts": fittings(low, npz),
        "vertices": len(p),
        "frames": meta["frames"],
        "clips": report,
    }
    (stage / "audit.json").write_text(json.dumps(data, indent=2), encoding="utf8")
    print(data["id"], counts)


if __name__ == "__main__":
    for folder in sys.argv[1:]:
        check(Path(folder))
