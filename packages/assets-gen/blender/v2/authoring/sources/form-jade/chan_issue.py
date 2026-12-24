"""Build field mesh with form-oath/issue.ps1 uv pins, then bake via Blender with -- stage."""

from pathlib import Path
import json
import sys
import numpy as np

sys.dont_write_bytecode = True
src = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(src / ("form-" + key)) for key in ("jade", "guard", "oath", "court", "crown")]
from qiang_field import fit_glove
from motion_arms import STAFF

ROLE = "Friar"
ASSET = "v2_monk_east_asia"
CUT = {
    "Binding": [120, 120, 89],
    "Brocade": [517, 517, 188, 188, 178, 178],
    "Clasp": [117, 104] + [24] * 9,
    "Cloth shoe": [458, 133],
    "Neck fold": [225],
    "Collar": [421, 421, 119, 119],
    "Cuff": [476],
    "Fields": [4220],
    "Mala": [270] + [59] * 37,
    "Puttees": [274],
    "Saffron": [2794],
    "Sleeve": [946],
    "Sutures": [144] * 7 + [71] * 14 + [24] * 14,
    "Lotus": [247, 160, 116, 105] + [32] * 9,
    "Mandorla": [241, 241],
    "Shank": [329, 81, 81, 81],
    "Six rings": [148] * 6,
    "Snow brows": [43] * 16,
}


def anchor(stage):
    import cage
    from ranks import ranks

    cage.CUTS = {**CUT, **cage.CUTS}
    cage.build(stage, ROLE)
    path = stage / "Friar.npz"
    with np.load(path) as mesh:
        data = dict(mesh)
    parts = json.loads((stage / "FriarSource.json").read_text("utf8"))
    p, idx, f = data["p"], data["obj"], data["f"]
    groups = np.array([bone or "head" for name, bone, _ in parts], "<U18")[idx]
    for i, (name, bone, _) in enumerate(parts):
        if name == "M.Body":
            groups[(idx == i) & (p[:, 0] < -0.18)] = "hand_r"
            groups[(idx == i) & (p[:, 0] > 0.18)] = "hand_l"
        if any(k in name for k in ("Fields", "Brocade", "Sutures", "Saffron")):
            groups[idx == i] = "skirt"
    r = groups == "hand_r"
    hand, data["n"][r] = fit_glove(p[r] - STAFF, data["n"][r])
    p[r] = hand + STAFF
    data["groups"] = groups
    assert (groups[f] == groups[f[:, 0], None]).all()
    np.savez(path, **data)

    def tailor(mesh, labels, budgets):
        labels[:] = "cloth"
        for i, (name, bone, _) in enumerate(parts):
            m = idx == i
            if name == "M.Body":
                labels[m] = "face"
            if name in ("Iris", "Brow"):
                labels[m] = "eyes"
            if "Snow brows" in name:
                labels[m] = "groom"
            if "Binding" in name or "Clasp" in name:
                labels[m] = "trim"
            if "Cuff" in name or "Brocade" in name or "Collar" in name:
                labels[m] = "hems"
            if "Sutures" in name:
                labels[m] = "seams"
            if "Mala" in name:
                labels[m] = "beads"
            if "Sleeve" in name:
                labels[m] = "arms"
            if bone.startswith(("calf", "thigh", "foot")):
                labels[m] = "legs"
            if bone == "prop_r":
                labels[m] = "weapon"
            if "Shank" in name:
                labels[m] = "shaft"
            if "Six rings" in name:
                labels[m] = "hoops"
        labels[np.isin(groups, ["hand_l", "hand_r"])] = "hands"
        budgets.update(
            face=[1790, 830, 582],
            hands=[1250, 440, 190],
            groom=[150, 0, 0],
            eyes=[310, 141, 94],
            trim=[492, 0, 0],
            cloth=[3030, 1220, 665],
            hems=[1060, 425, 244],
            arms=[1550, 633, 359],
            legs=[1070, 446, 236],
            seams=[1130, 419, 0],
            beads=[951, 343, 158],
            weapon=[566, 332, 251],
            shaft=[237, 192, 162],
            hoops=[420, 200, 103],
        )

    ranks(stage, ROLE, tailor=tailor)
    with np.load(stage / "FriarRanks.npz") as streams:
        for level, tri in [("lod0", f), *streams.items()]:
            faces = tri.reshape(-1, 3)
            counts = {k: int((groups[faces[:, 0]] == k).sum()) for k in np.unique(groups)}
            assert min(counts.values()) > 0
            print(level, len(faces), counts, flush=True)


def dye(files, srcid, paint, q, normal, high, tint, applique, ambient, role):
    from finish import mottling

    rgb = paint[:, :3]
    grain = mottling(q, 7364)
    x, y, z = q[tint].T
    weave = 0.092 + 0.009 * np.sin(153 * z + 21 * x + 32 * y)
    rgb[tint] = weave[:, None] * [0.92, 1, 1.12]
    paint[tint, 3:] = [0.78, 0]
    for i, (name, _, _) in enumerate(files):
        m = srcid == i
        if name == "M.Body":
            grain[m] *= 0.29
            rgb[m] *= [0.94, 0.83, 0.74]
    contrast = 0.76 + 0.24 * np.clip((normal * high).sum(axis=1), 0, 1)
    rgb *= ((1 + np.clip(grain, -0.23, 0.23)) * contrast * (0.368 + 0.632 * ambient))[:, None]


if __name__ == "__main__":
    stage = Path(sys.argv[-1])
    if "--" in sys.argv:
        from field import bake
        from monk_field import joints
        import chan_motion

        bake(stage, stage / "issued", ROLE, animation=chan_motion, roster={ROLE: ASSET}, joints=joints)
    else:
        from transfer import transfer
        from qiang_cage import team

        anchor(stage)
        transfer(stage, ROLE, uniform=team, treatment=dye)
