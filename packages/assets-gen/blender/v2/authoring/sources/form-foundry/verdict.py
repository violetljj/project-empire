"""Gate each actual four-mesh GLB against the high-value named sheets and sampled motion."""

import hashlib
import itertools
import json
import subprocess

import numpy as np
from foundry import border, low, mounted, regular
from ledger import out, uid


def cut(tag, stage):
    import continuity as v

    v.uid = uid
    v.out = out
    template = border.get(tag, mounted.get(tag))
    if template and tag != "Gable":
        v.CORE[tag] = list(v.CORE[template])
        v.CORE[tag].append("Armet • Kettle" if tag in mounted else "Spangenhelm • Border crown")
        if tag == "Swift":
            v.CORE[tag] += [
                "Lance • shaft Guard",
                "Panache • Crown",
                "Panache • Eagles",
                "Panache • Eagles.001",
                "Skirts • Apron",
                "Skirts • Seat lining",
                "Destrier • Eyes",
            ]
        if tag == "Tar":
            v.CORE[tag] += ["Head | Envoy fur", "Head | Envoy collar"]
        if tag == "Mallet":
            v.CORE[tag] += ["Lower | pelvis | Apron tie"]
        if tag == "Porter":
            v.CORE[tag] += ["Skirts • Apron", "Destrier • Eyes"]
        if tag in ("Match", "Crucible"):
            v.CORE[tag] += ["Sword • serpentine", "Sword • heel"]
        if tag == "Crucible":
            v.CORE[tag] += ["Chest | Case", "Chest | Charter"]
        v.CATALOG[tag] = v.CATALOG[template]
        v.names[tag] = low(tag)
        v.recut(stage, tag)
        if tag in ("Salve", "Gull"):
            from medic import reserve

            reserve(tag, stage, uid(tag))
            v.recut(stage, tag, check=True)
        return
    if tag in regular or low(tag) in ("Regent", "Friar"):
        from unittest.mock import patch

        import outline
        import outlines

        rig = low(tag)
        labels = outlines.targets(stage, rig)
        # Keep the staff head, hand grip and lantern as distinct endpoint classes.
        extras = {
            "Regent": {"Regent | Baton": "rod", "Regent | Orb": "hammer"},
            "Friar": {"Watch / Ash": "rod", "Watch / Lamp": "lamp"},
            "Warden": {"Spangenhelm • open crown": "helm"},
            "Archer": {"Yan / crown": "cap"},
        }.get(rig, {})
        if tag == "Rim":
            extras.update({"Head • tie": "hairband", "Lower | pelvis | Seal": "purse"})
        if tag in ("Spindle", "Cleaver", "Skald"):
            extras = {"Q · Cloak": "lining"} if tag == "Skald" else {"Q · Tassel": "pennant"}
        if tag == "Cleaver":
            extras["Q · Crane crest"] = "plume"
        if extras:
            names = [o[0] for o in json.loads((stage / (rig + "Source.json")).read_bytes())]
            with np.load(stage / (rig + ".npz")) as m:
                for prefix, label in extras.items():
                    idx = [i for i, n in enumerate(names) if n.startswith(prefix)]
                    keep = np.isin(m["obj"], idx)
                    assert keep.any(), (prefix, names)
                    labels[keep] = label
        keys = {str(s): labels == s for s in np.unique(labels) if s}
        normal = outline.sheets

        def sheet(p, f):
            area, span, pixels = normal(p, f)
            return np.where(labels[f[:, 0]] != "", np.inf, area), span, pixels

        # A few triangles can retain a group name and still break the shaft in two.
        # Reuse actual L1 pole faces in both distant tiers, without duplicating vertices.
        path = stage / "issued" / "desktop" / (uid(tag) + ".glb")
        base_cut = outline.cut
        pole = (
            np.isin(
                labels,
                [
                    "Shaft",
                    "Willow",
                    "East crescent",
                    "West crescent",
                    "prop_r",
                    "pennant",
                    "lining",
                    "plume",
                ],
            )
            if rig == "Spear"
            else (labels == "rod")
            if rig in ("Regent", "Friar")
            else None
        )
        if pole is not None:
            from strip import meshes

            medium = list(meshes(path.read_bytes()))[1]
            keep = medium[pole[medium[:, 0]]]

        def restore(*args):
            t = base_cut(*args)
            if pole is None:
                return t
            tri = t.reshape(-1, 3)
            return np.vstack([tri[~pole[tri[:, 0]]], keep]).astype("<u2").ravel()

        with patch.object(outline, "sheets", sheet), patch.object(outline, "cut", restore):
            outline.refresh(stage / "issued", uid(tag))
        v.reinforce(stage, uid(tag), keys)
        path = stage / "issued" / "desktop" / (uid(tag) + ".glb")
        tiers = outlines.report(path.read_bytes(), labels)
        print("TIERS", tag, tiers, flush=True)
        for hand in ("hand_l", "hand_r"):
            assert min(tiers[hand]) >= 8, (tag, hand, tiers)
        assert all(min(t) > 0 for t in tiers.values())
        (out / (tag + "LOD.json")).write_text(
            json.dumps([{n: a[i] for n, a in tiers.items()} for i in range(4)], indent=2), encoding="utf8"
        )
        return
    v.CORE[tag] = [
        "Lance • shaft of ash",
        "Lance • shaft spearhead",
        "Lance • shaft Bell",
        "Lance • shaft Pennon",
        "Armet • Kettle",
    ]
    v.CATALOG[tag] = v.CATALOG["Yi"]
    from unittest.mock import patch

    import outline
    from strip import meshes

    path = stage / "issued" / "desktop" / (uid(tag) + ".glb")
    with np.load(stage / "Shuo.npz") as m:
        pole = np.char.startswith(m["groups"], "Lance • shaft")
    mid = list(meshes(path.read_bytes()))[1]
    saved = mid[pole[mid[:, 0]]]
    old = outline.cut

    def lance(*args):
        tri = old(*args).reshape(-1, 3)
        return np.vstack([tri[~pole[tri[:, 0]]], saved]).astype("<u2").ravel()

    with patch.object(outline, "cut", lance):
        return v.recut(stage, tag)


def frontier(tag, stage):
    import contact

    key = "Yi" if tag == "Gable" else border.get(tag, mounted.get(tag))

    class Slot:
        def __truediv__(self, path):
            return stage

    class Channel:
        def __truediv__(self, path):
            return out / (tag + "Contact.json")

    # A role selects the anatomical evaluator, not the path.
    class Source:
        def __truediv__(self, path):
            return Slot()

    contact.root = Source()
    contact.out = Channel()
    contact.uid = lambda _: uid(tag)
    contact.qa(key)
    result = json.loads((out / (tag + "Contact.json")).read_bytes())
    for side in ("left", "right"):
        d = result[side]
        peak = d.get("peakDriftMm", d.get("peakLateralDriftMm", 0))
        assert peak < 0.45, (tag, side, peak)
        for clip, c in d.items():
            if isinstance(c, dict):
                assert c["wrist_max"] <= 39, (tag, side, clip, c)
                assert c["elbow_min"] >= 36 and c["elbow_max"] < 177, (tag, side, clip, c)
    return result


def evaluate(tag, stage, op):
    if op == "rank":
        return cut(tag, stage)
    import outlines

    key = uid(tag)
    issued = stage / "issued"
    model = issued / "desktop" / (key + ".glb")
    raw = model.read_bytes()
    _, doc = outlines.decode(raw)
    vat = issued / "desktop" / "vat" / key
    meta = json.loads((vat / "vat.json").read_bytes())
    ref = json.loads((issued / "sources" / "form-guard" / "reference" / (key + ".json")).read_bytes())
    assert meta["assetId"] == key == ref["asset"] and len(ref["samples"]) == meta["frames"]
    for file, field in [
        (model, "source"),
        (vat / "vat.json", "metadata"),
        (vat / "normals.png", "normals"),
    ]:
        assert hashlib.sha256(file.read_bytes()).hexdigest() == ref[field]
    tri = [doc["accessors"][m["primitives"][0]["indices"]]["count"] // 3 for m in doc["meshes"]]
    assert len(tri) == 4 and all(a > b for a, b in itertools.pairwise(tri))
    labels = json.loads((out / (tag + "LOD.json")).read_bytes())
    assert all(min(r.values()) > 0 for r in labels)
    node = doc["nodes"][0]["name"]
    command = """import {inspectVat} from './packages/assets-gen/qa/vat-bounds.mjs';
const [id,model,folder]=process.argv.slice(1);const r=await inspectVat({id,model,folder});console.log(r.pass||r.error);if(!r.pass)process.exit(1);"""
    output = subprocess.check_output(
        ["node", "--input-type=module", "-e", command, key, str(model), str(vat)],
        text=True,
        encoding="utf8",
    )
    print(output.strip(), flush=True)
    if tag in border or tag in mounted:
        report = frontier(tag, stage)
    else:
        report = {}
    with np.load(stage / (low(tag) + "Source.npz")) as src:
        faces = sum(len(src[k]) for k in src.files if k.startswith("t"))
    report.update(
        id=key,
        source=faces,
        triangles=tri,
        vertices=meta["vertices"],
        frames=meta["frames"],
        node=node,
        clips=meta["clips"],
        sha256=ref["source"],
        passVat=output.strip(),
        digests={
            p.relative_to(issued).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in (
                model,
                vat / "vat.json",
                vat / "positions.png",
                vat / "normals.png",
                issued / "sources" / "form-guard" / "reference" / (key + ".json"),
            )
        },
        lod=labels,
    )
    for leaf in ("arms", "edges", "blade", "contacts", "check"):
        path = stage / (leaf + ".json")
        if leaf == "contacts" and not path.is_file():
            path = stage / "Contacts.json"
        if path.is_file():
            report["witness_" + leaf] = json.loads(path.read_bytes())
    from stride import examine

    report.update(examine(tag, stage, vat, meta))
    from sight import scan

    report.update(scan(tag, stage))
    (out / (tag + "Audit.json")).write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf8"
    )
    print("AUDIT", tag, node, faces, tri, meta["frames"], flush=True)
