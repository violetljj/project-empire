"""Re-cut only distance indices. Coordinates stay at their original VAT addresses."""

import ctypes
import json
import struct
import sys
from hashlib import sha256
from pathlib import Path

import meshoptimizer as mo
import numpy as np
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import connected_components


def visibility(pos, faces):
    """Sixteen low-resolution views weight exposed islands, not isolated
    faces. Cutting whole sheets avoids tearing them when an arm swings.
    """

    from embreex.mesh_construction import TriangleMesh
    from embreex.rtcore_scene import EmbreeScene

    scene = EmbreeScene()
    geom = TriangleMesh(scene, pos, faces.astype("i"))
    counts = np.zeros(len(faces), dtype="i")
    centre = (pos.max(axis=0) + pos.min(axis=0)) * 0.5
    for step in range(16):
        angle = step * np.pi / 8
        slope = (0.15, 0.65, 0.0, 1.0)[step % 4]
        d = np.array(
            [
                np.sin(angle) * np.cos(slope),
                -np.sin(slope),
                np.cos(angle) * np.cos(slope),
            ]
        )
        x = np.array([np.cos(angle), 0, -np.sin(angle)])
        y = np.cross(d, x)
        u, v = (pos - centre) @ x, (pos - centre) @ y
        xx, yy = np.meshgrid(
            np.arange(u.min(), u.max(), 0.014), np.arange(v.min(), v.max(), 0.014)
        )
        ray = centre + xx.reshape(-1, 1) * x + yy.reshape(-1, 1) * y - 8 * d
        hit = scene.run(
            ray.astype("f"), np.broadcast_to(d, ray.shape).copy().astype("f")
        )
        counts += np.bincount(hit[hit >= 0], minlength=len(counts)).astype("i")
    del geom
    return counts


def sheets(pos, faces):
    # Weld UV seams for measurement only. Preserve long, narrow shafts as
    # well as high-area cloth, heads, hands and boots. Never pool the
    # decision across the entire figure: PRUNE can delete all four limbs.
    _, welded = np.unique(pos, axis=0, return_inverse=True)
    tri = welded[faces]
    graph = csr_matrix(
        (np.ones(tri.size, "B"), (tri.ravel(), np.roll(tri, 1, 1).ravel()))
    )
    count, groups = connected_components(graph, directed=False)
    ids = groups[tri[:, 0]]
    a, b, c = pos[faces].transpose(1, 0, 2)
    areas = np.bincount(
        ids, 0.5 * np.linalg.norm(np.cross(b - a, c - a), axis=1), minlength=count
    )
    lo = np.full((count, 3), np.inf)
    hi = -lo
    np.minimum.at(lo, groups[welded], pos)
    np.maximum.at(hi, groups[welded], pos)
    return (
        areas[ids],
        np.linalg.norm(hi - lo, axis=1)[ids],
        np.bincount(ids, visibility(pos, faces), minlength=count)[ids],
    )


def cut(pos, normal, uv, faces, target, far, metrics, saddle, cuffs):
    area, span, pixels = metrics
    keep = (area >= 0.08) | (span >= 0.45) | (pixels >= (460 if far else 150))
    keep |= (pixels > 15) & (span > 0.26) & (area > 0.01)
    if saddle:
        keep = (pixels > (720 if far else 225)) | (span >= 0.85) | (area > 0.14)
        keep |= (pixels > 100) & (span > 0.4) & (area > 0.018)
    elif not far:
        keep |= pixels >= 80
    # The unarmoured levy has separate shallow folds for the hood, wraps
    # and ankle cuffs. Do not collapse these sheets into the underclothes.
    if cuffs:
        keep = (area >= (0.009 if far else 0.004)) | (span >= (0.12 if far else 0.08))
    indices = np.ascontiguousarray(faces[keep].ravel(), dtype="I")
    out = np.empty_like(indices)
    attrs = np.ascontiguousarray(np.column_stack((normal, uv)), "f")
    weights = np.array([0.005, 0.005, 0.005, 0.018, 0.018], "f")
    tolerance = 0.0075 if far else 0.0045
    if cuffs:
        target = 3850 if far else 6650
        weights = np.array([0.014, 0.014, 0.014, 0.06, 0.06], "f")
        tolerance = 0.008 if far else 0.004
    n = mo.simplify_with_attributes(
        out,
        indices,
        pos,
        attrs,
        weights,
        target_index_count=min(target * 3, len(indices)),
        target_error=ctypes.c_float(tolerance),
    )
    opt = np.empty_like(out[:n])
    mo.optimize_vertex_cache(opt, out[:n], vertex_count=len(pos))
    return opt.astype("<u2")


def recut(raw):
    size = struct.unpack_from("<I", raw, 12)[0]
    doc = json.loads(raw[20 : 20 + size])
    buf = raw[28 + size :]
    prim = [m["primitives"][0] for m in doc["meshes"]]
    acc = doc["accessors"]
    views = doc["bufferViews"]

    def view(i):
        return views[acc[i]["bufferView"]]

    def read(i, width, kind):
        v = view(i)
        assert "byteStride" not in v and not acc[i].get("byteOffset")
        return np.frombuffer(
            buf, kind, width * acc[i]["count"], v["byteOffset"]
        ).reshape(-1, width)

    attr = prim[0]["attributes"]
    pos = read(attr["POSITION"], 3, "<f4") * 2
    normal = read(attr["NORMAL"], 3, "<f4")
    uv = read(attr["TEXCOORD_0"], 2, "<f4")
    tri = read(prim[0]["indices"], 1, "<u2").reshape(-1, 3)
    assert len(prim) == 4 and [view(p["indices"]) for p in prim[2:]] == views[-2:]
    buf = bytearray(buf[: views[-2]["byteOffset"]])
    saddle = doc["nodes"][0]["name"] in {
        "Paladin",
        "Knight",
        "Scout",
        "Hussar",
        "Cavalier",
    }
    counts = [acc[p["indices"]]["count"] // 3 for p in prim[:2]]
    metrics = sheets(pos, tri)
    for level, target in enumerate(([8200, 3900] if saddle else [4400, 2200]), 2):
        ix = prim[level]["indices"]
        t = cut(
            pos,
            normal,
            uv,
            tri,
            target,
            level == 3,
            metrics,
            saddle,
            doc["nodes"][0]["name"] == "Levy",
        )
        counts.append(len(t) // 3)
        assert counts[-1] < counts[-2], counts
        acc[ix]["count"] = len(t)
        view(ix).update(byteOffset=len(buf), byteLength=t.nbytes)
        buf.extend(t.tobytes())
        buf.extend(bytes(-len(buf) % 4))
    doc["buffers"][0]["byteLength"] = len(buf)
    js = json.dumps(doc, separators=(",", ":")).encode()
    js += b" " * (-len(js) % 4)
    header = struct.pack(
        "<4s4I", b"glTF", 2, len(js) + len(buf) + 28, len(js), 0x4E4F534A
    )
    return header + js + struct.pack("<II", len(buf), 0x004E4942) + buf, counts


def digest(data):
    return sha256(data).hexdigest()


def pack(obj):
    return (json.dumps(obj, separators=(",", ":")) + "\n").encode()


def refresh(root, asset):
    glb = root / "desktop" / (asset + ".glb")
    vat = root / "desktop" / "vat" / asset / "vat.json"
    reference = root / "sources" / "form-guard" / "reference" / (asset + ".json")
    raw = glb.read_bytes()
    meta = json.loads(vat.read_bytes())
    ref = json.loads(reference.read_bytes())
    assert digest(raw) == meta["sourceSha256"] == ref["source"]
    assert digest(vat.read_bytes()) == ref["metadata"]
    data, counts = recut(raw)
    print(asset, counts, flush=True)
    if raw == data:
        return
    meta["sourceSha256"] = ref["source"] = digest(data)
    ref["metadata"] = digest(pack(meta))
    glb.write_bytes(data)
    vat.write_bytes(pack(meta))
    reference.write_bytes(pack(ref))


if __name__ == "__main__":
    for key in sys.argv[2:]:
        refresh(Path(sys.argv[1]), key)
