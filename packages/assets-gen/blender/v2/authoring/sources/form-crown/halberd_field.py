"""Independent bake recipe. Blender stages: see halberd.py. Use the form-guard uv pins.

uv ... python halberd_field.py <stage>
blender -b -t 4 --factory-startup --python-exit-code 1 -P halberd_field.py -- <stage> <issued>
"""

import json
import sys
from pathlib import Path

import numpy as np

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).parent.parent / "form-guard"))
ROLE = "Spear"
ID = "v2_halberdier_west_europe"


def plates(path):
    import xatlas
    from embellish import grid
    from retopo import build

    # Reuse the spear tailor for inherited articulated pauldrons, sleeves,
    # gloves, eyes, mail liner and pole; lay out all new parts with them.
    build(path, ROLE)
    parts = json.loads((path / "SpearSource.json").read_text("utf8"))
    cuts = json.loads((path / "cut.json").read_text("utf8"))
    raw = np.load(path / "SpearSource.npz")
    low = np.load(path / "Spear.npz")
    keys = ("p", "n", "f", "groups", "obj", "mat", "fixed")
    merged = {key: [low[key]] for key in keys}
    offset = len(low["p"])
    for i, (name, bone, mats) in enumerate(parts):
        if name not in cuts:
            continue
        group, width, (rows, cols), loop, trim = cuts[name]
        label = name[8:].split(".")[0]
        if label in ("Flute", "Greave chasing", "Shoe piping", "Pin", "Clasp") and not (
            label == "Pin" and group == "prop_r"
        ):
            continue
        p, n = raw["p" + str(i)], raw["n" + str(i)]
        rr = np.rint(np.linspace(0, len(p) // width - 1, rows)).astype("i")
        cc = np.rint(np.linspace(0, width - 1 + int(loop), cols, endpoint=not loop)).astype("i")
        v, axis, f = grid(p, n, width, rr, cc, loop)
        assert len(mats) == 1 and len(v) > 0
        values = (
            v,
            axis,
            f + offset,
            np.full(len(v), group),
            np.full(len(v), i),
            np.zeros(len(v), "i"),
            np.full(len(v), trim),
        )
        for k, x in zip(keys, values, strict=True):
            merged[k].append(x)
        offset += len(v)
    result = {k: np.concatenate(values) for k, values in merged.items()}
    p, n, t, g, o = [result[k] for k in keys[:5]]
    # Uniform pose-bone scaling changes the length of object-space normals.
    n /= np.linalg.norm(n, axis=1, keepdims=True)
    assert np.isfinite(p).all() and np.min(np.linalg.norm(n, axis=1)) > 0.98
    proxy = p.copy()
    proxy[g == "head"] *= 1.19
    proxy[np.isin(o, [i for i, (name, _, _) in enumerate(parts) if name in ("Iris", "Brow")])] *= 1.68
    atlas = xatlas.Atlas()
    atlas.add_mesh(proxy, t)
    pack = xatlas.PackOptions()
    pack.resolution = 2048
    pack.padding = 5
    charts = xatlas.ChartOptions()
    charts.max_iterations = 1
    atlas.generate(chart_options=charts, pack_options=pack)
    index, f, uv = atlas[0]
    assert np.array_equal(index[f], t)
    print("Crown topology", len(index), len(f), atlas.width, atlas.height, flush=True)
    mapped = {k: a[index] for k, a in result.items() if k != "f"}
    np.savez(path / "Spear.npz", **mapped, f=f.astype("i"), uv=uv)
    return parts


def detail(path, files):
    import ranks

    def tailor(data, labels, budgets):
        # Keep blade, crest and breast insignia readable even when the trimmings vanish.
        for i, (name, _, _) in enumerate(files):
            ix = data["obj"] == i
            if name == "Watch / Torse":
                labels[ix] = "socket"
                continue
            ix &= ~data["fixed"]
            if name.startswith(("Watch / Luna", "Watch / Raven", "Watch / Collar")):
                labels[ix] = "headpiece"
            elif name.startswith(("Watch / Bevor", "Watch / Sallet", "Watch / Gorget")):
                labels[ix] = "steel"
            elif name.startswith("Lower | pelvis | Parted") or name.endswith("Undercoat"):
                labels[ix] = "robe"
            elif name.startswith("Watch / Cuirass"):
                labels[ix] = "breast"
            elif name.startswith("Watch / Throat"):
                labels[ix] = "neck"
            elif "overlapping lames" in name:
                labels[ix] = "shoulder"
            elif (
                name.startswith(("Watch / Knee", "Watch / Greave.", "Watch / Sabaton", "Watch / Toe"))
                or name == "Watch / Greave"
            ):
                labels[ix] = "legs"
            elif name.startswith("Watch / Gauntlet"):
                labels[ix] = "glove"
            elif name.startswith("Watch / Tasset.") or name == "Watch / Tasset":
                labels[ix] = "skirt"
            elif name.startswith("Watch / Plume"):
                labels[ix] = "mane"
            elif name.startswith(("Watch / Gonfalon", "Watch / Cross")):
                labels[ix] = "heraldry"
        # Never prune a forearm or a disconnected boot just because the
        # adjacent plate absorbed its screen-space error budget.
        labels[labels == "body"] = "silhouette"
        budgets.update(
            weapon=[420, 205, 110],
            headpiece=[470, 230, 178],
            mane=[470, 105, 43],
            heraldry=[455, 188, 80],
            silhouette=[5870, 2150, 1600],
            socket=[26, 18, 12],
            robe=[550, 180, 107],
            breast=[670, 174, 73],
            neck=[125, 46, 24],
            trim=[1770, 0, 0],
            steel=[792, 293, 152],
            shoulder=[780, 360, 213],
            legs=[821, 331, 208],
            skirt=[280, 126, 65],
            glove=[200, 98, 50],
        )

    ranks.ranks(path, ROLE, tailor=tailor)


def issue(path):
    from transfer import transfer

    files = plates(path)
    detail(path, files)

    def uniform(name, _, m):
        return (m == 0) & name.startswith(
            ("Lower | pelvis | Parted tabard", "Watch / Gonfalon", "Watch / Plume")
        )

    def treatment(files, srcid, paint, q, normal, high, tint, applique, ambient, role):
        from finish import finish, links

        finish(files, srcid, paint, q, normal, high, tint, applique, ambient, role)
        idx = srcid == next(i for i, v in enumerate(files) if v[0] == "Watch / Throat")
        chain = paint[idx]
        high[idx] = links(q[idx], normal[idx], high[idx], chain, False)
        paint[idx] = chain

    transfer(path, ROLE, uniform=uniform, treatment=treatment)


if __name__ == "__main__":
    if "--" in sys.argv:
        sys.path.insert(0, str(Path(__file__).parent))
        from field import bake

        import halberd_motion

        stage, out = map(Path, sys.argv[sys.argv.index("--") + 1 :])
        from halberd_grip import bind

        bind(stage)
        halberd_motion.load(stage)
        bake(stage, out, ROLE, roster={ROLE: ID}, animation=halberd_motion)
    else:
        issue(Path(sys.argv[1]))
