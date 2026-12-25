"""Keep the medical cross conforming to its backing fabric at all ranges."""

import json
import struct
from unittest.mock import patch

import numpy as np
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import connected_components


def panels(tag, stage):
    with np.load(stage / "Order.npz") as m:
        p, t, g, mat = [m[k] for k in ("p", "f", "groups", "mat")]
    all_mark = np.char.startswith(g, "Sword • swallowtail") & (mat == (2 if tag == "Salve" else 3))
    # The red rim has the same yarn as the centre cross. Identify the
    # open embroidered panels, not the cylinders, by net oriented area.
    faces = t[all_mark[t[:, 0]]]
    _, weld = np.unique(np.round(p, 6), axis=0, return_inverse=True)
    w = weld[faces]
    graph = csr_matrix((np.ones(w.size, "B"), (w.ravel(), np.roll(w, 1, 1).ravel())), shape=(len(p),) * 2)
    island = connected_components(graph, directed=False)[1][weld]
    plate = np.zeros(len(p), bool)
    count = 0
    for k in np.unique(island[faces[:, 0]]):
        ids = faces[island[faces[:, 0]] == k]
        a, b, c = p[ids].transpose(1, 0, 2)
        if np.linalg.norm(np.cross(b - a, c - a).sum(0)) > 0.009:
            plate[ids] = True
            count += 1
    assert count == 4, (tag, count)
    return plate


def reserve(tag, stage, key):
    import ctypes

    import meshoptimizer as mo
    import outline
    from strip import meshes

    plate = panels(tag, stage)
    with np.load(stage / "Order.npz") as model:
        cloth = np.char.startswith(model["groups"], "Sword • swallowtail") & (model["mat"] == 0)
        p = np.ascontiguousarray(model["p"], "f")
        attrs = np.ascontiguousarray(np.column_stack((model["n"], model["uv"])), "f")
    weights = np.array([0.007, 0.007, 0.007, 0.04, 0.04], "f")

    def reduce(tri, quota):
        indices = tri.astype("I").ravel()
        dest = np.empty_like(indices)
        count = mo.simplify_with_attributes(
            dest,
            indices,
            p,
            attrs,
            weights,
            target_index_count=min(indices.size, 3 * quota),
            target_error=ctypes.c_float(0.0017),
        )
        return dest[:count].reshape(-1, 3)

    def preserve(raw):
        tiers = list(meshes(raw))
        source = tiers[0]
        gold = reduce(source[plate[source[:, 0]]], 220)
        ground = reduce(source[cloth[source[:, 0]]], 496)
        print("RELIEF", tag, len(gold), len(ground), flush=True)
        size = struct.unpack_from("<I", raw, 12)[0]
        doc = json.loads(raw[20 : 20 + size])
        stream = raw[28 + size :]

        def view(i):
            acc = doc["accessors"][doc["meshes"][i]["primitives"][0]["indices"]]
            return acc, doc["bufferViews"][acc["bufferView"]]

        assert [view(i)[1] for i in range(1, 4)] == doc["bufferViews"][-3:]
        data = bytearray(stream[: view(1)[1]["byteOffset"]])
        counts = [len(source)]
        for i, old in enumerate(tiers[1:], 1):
            current = np.vstack((old[~(plate | cloth)[old[:, 0]]], gold, ground)).astype("<u2")
            acc, v = view(i)
            v.update(byteOffset=len(data), byteLength=current.nbytes)
            acc["count"] = current.size
            counts.append(len(current))
            data.extend(current.tobytes())
            data.extend(bytes(-len(data) % 4))
        doc["buffers"][0]["byteLength"] = len(data)
        body = json.dumps(doc, separators=(",", ":")).encode()
        body += b" " * (-len(body) % 4)
        header = struct.pack("<4s4I", b"glTF", 2, len(body) + len(data) + 28, len(body), 0x4E4F534A)
        return header + body + struct.pack("<II", len(data), 0x004E4942) + data, counts

    with patch.object(outline, "recut", preserve):
        outline.refresh(stage / "issued", key)
