"""Visibility is a poor proxy for fingers, bridle ends and the narrow bowstring.
Re-cut the far tiers with structural sheets retained; verify four actual GLB streams.
"""

import json
import struct
import sys
from pathlib import Path

import numpy as np
from patterns import CATALOG, here, out, uid
from watch_stage import names

sys.path.insert(0, str(here.parent / "form-guard"))

CORE = {
    "Long": ["Lance • shaft Dragon", "Lance • shaft Lock"],
    "Tan": ["Lance • shaft Swallow"],
    "Yi": ["Lance • shaft Swallow"],
    "Yu": ["Lance • shaft Horn", "Lance • shaft Cord", "Lance • shaft Dart"],
    "Yan": ["Sword • barrel", "Sword • fishtail", "Sword • foregrip", "Sword • trigger"],
    "Lei": ["Sword • bail", "Sword • wine", "Sword • ember"],
    "Gong": ["Sword • ash", "Sword • driving", "Sword • trench", "Chest | pack split"],
    "Ping": ["Sword • mace", "Sword • eight", "Escutcheon • vaulted", "Escutcheon • crossbar"],
    "Biao": ["Sword • throwing", "Escutcheon • lacquer", "Escutcheon • wrapped"],
    "Li": ["Sword • Jade", "Escutcheon • Seal"],
    "Yao": ["Sword • swallowtail", "Sword • Lacquer", "Escutcheon • Seal"],
}


def reinforce(stage, asset, keys):
    """L1 uses a per-material quota. On a shield, wicker braid can take
    the entire budget from the curved backing. Restore a lost structural
    sheet with the *original* VAT vertices; do not move or duplicate it."""
    import outline

    root = stage / "issued"
    model = root / "desktop" / (asset + ".glb")
    raw = model.read_bytes()
    n = struct.unpack_from("<I", raw, 12)[0]
    doc = json.loads(raw[20 : 20 + n])
    stream = raw[28 + n :]

    def info(i):
        acc = doc["accessors"][doc["meshes"][i]["primitives"][0]["indices"]]
        v = doc["bufferViews"][acc["bufferView"]]
        return acc, v, np.frombuffer(stream, "<u2", acc["count"], v["byteOffset"]).reshape(-1, 3)

    tri = info(0)[2]
    ranks = []
    touched = False
    for i in range(1, 4):
        acc, v, t = info(i)
        lost = np.zeros(len(tri), bool)
        for name, mask in keys.items():
            if not mask[t[:, 0]].any():
                lost |= mask[tri[:, 0]]
                print("recover", i, name, int(mask[tri[:, 0]].sum()), flush=True)
        if lost.any():
            t = np.vstack([t, tri[lost]])
            touched = True
        ranks.append(t)
    if not touched:
        return
    data = bytearray(stream[: info(1)[1]["byteOffset"]])
    for i, t in enumerate(ranks, 1):
        idx = doc["meshes"][i]["primitives"][0]["indices"]
        acc = doc["accessors"][idx]
        v = doc["bufferViews"][acc["bufferView"]]
        v.update(byteOffset=len(data), byteLength=t.nbytes)
        acc["count"] = t.size
        data.extend(t.tobytes())
        data.extend(bytes(-len(data) % 4))
    doc["buffers"][0]["byteLength"] = len(data)
    body = json.dumps(doc, separators=(",", ":")).encode()
    body += b" " * (-len(body) % 4)
    header = struct.pack("<4s4I", b"glTF", 2, len(body) + len(data) + 28, len(body), 0x4E4F534A)
    output = header + body + struct.pack("<II", len(data), 0x004E4942) + data
    path = root / "desktop" / "vat" / asset / "vat.json"
    reference = root / "sources" / "form-guard" / "reference" / (asset + ".json")
    vat = json.loads(path.read_bytes())
    ref = json.loads(reference.read_bytes())
    assert vat["sourceSha256"] == ref["source"] == outline.digest(raw)
    vat["sourceSha256"] = ref["source"] = outline.digest(output)
    ref["metadata"] = outline.digest(outline.pack(vat))
    model.write_bytes(output)
    path.write_bytes(outline.pack(vat))
    reference.write_bytes(outline.pack(ref))


def recut(stage, role, check=False):
    asset = uid(role)
    rider = CATALOG[role][-1] == "mount"
    low = "Shuo" if rider else names[role]
    with np.load(stage / (low + ".npz")) as m:
        g = m["groups"]
        x, _y, z = m["p"].T
    keys = {k: np.char.startswith(g, k) for k in CORE[role]}
    if rider:
        keys.update(
            {
                "leads": np.char.startswith(g, "Bridle • Lead"),
                "knot": np.char.startswith(g, "Bridle • Hand"),
            }
        )
    flesh = (g == "M.Body") & (z < (2.25 if rider else 1.464))
    keys.update({"L": flesh & (x > 0), "R": flesh & (x < 0)})
    assert all(mask.any() for mask in keys.values()), {k: int(m.sum()) for k, m in keys.items()}
    if not check:
        import outline

        sheets = outline.sheets
        vital = np.logical_or.reduce(list(keys.values()))

        def preserve(pos, tri):
            area, span, pixels = sheets(pos, tri)
            return np.where(vital[tri[:, 0]], np.inf, area), span, pixels

        outline.sheets = preserve
        try:
            outline.refresh(stage / "issued", asset)
        finally:
            outline.sheets = sheets
        reinforce(stage, asset, keys)
    raw = (stage / "issued" / "desktop" / (asset + ".glb")).read_bytes()
    n = struct.unpack_from("<I", raw, 12)[0]
    d = json.loads(raw[20 : 20 + n])
    ranks = []
    for mesh in d["meshes"]:
        acc = d["accessors"][mesh["primitives"][0]["indices"]]
        start = d["bufferViews"][acc["bufferView"]]["byteOffset"] + acc.get("byteOffset", 0) + n + 28
        t = np.frombuffer(raw, "<u2", acc["count"], start).reshape(-1, 3)
        row = {k: int(np.count_nonzero(mask[t[:, 0]])) for k, mask in keys.items()}
        print(role, len(t), row, flush=True)
        assert min(row.values()) >= 2, (role, row)
        ranks.append(row)
    (out / (role + "LOD.json")).write_text(
        json.dumps(ranks, indent=2, ensure_ascii=False), encoding="utf8"
    )


if __name__ == "__main__":
    recut(Path(sys.argv[1]), sys.argv[2], "check" in sys.argv)
