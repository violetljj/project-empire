"""Restore whole lost or collapsed parts to Guard distance indices using envelope.py --tiers --detailed.

Never create, move or weld an actual vertex: keep every original address into
the 30 Hz baked positions, normals and joints. The writing mode is explicit.
"""

import argparse
import ctypes
import json
import struct
from io import BytesIO
from pathlib import Path

import meshoptimizer as mo
import numpy as np
from PIL import Image
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import connected_components

from outline import digest, pack


def components(p, tri):
    """Group islands across UV seams; coincident vertices remain distinct in the output."""
    _, mapping = np.unique(p, axis=0, return_inverse=True)
    indices = mapping[tri]
    graph = csr_matrix(
        (np.ones(tri.size, "B"), (indices.ravel(), np.roll(indices, 1, 1).ravel())),
        shape=(mapping.max() + 1,) * 2,
    )
    return connected_components(graph, directed=False)[1][mapping]


def sheet_area(pos, cluster, high):
    a, b, c = pos[high].transpose(1, 0, 2)
    areas = np.linalg.norm(np.cross(b - a, c - a), axis=1) * 0.5
    return np.bincount(cluster[high[:, 0]], areas, minlength=cluster.max() + 1)


def devices(gl, packet, uv, high, cluster, areas):
    """Light appliqués lie just above the backing. Surface distance alone
    misses them, even when a white standard becomes a plain dark flag.
    Evaluate in authored sRGB, before faction dye or scene lighting.
    """
    pbr = gl["materials"][0]["pbrMetallicRoughness"]
    colour = gl["textures"][pbr["baseColorTexture"]["index"]]["source"]
    view = gl["bufferViews"][gl["images"][colour]["bufferView"]]
    start = view.get("byteOffset", 0)
    image = np.asarray(Image.open(BytesIO(packet[start : start + view["byteLength"]])).convert("RGB"))
    w, h = image.shape[1], image.shape[0]
    x, y = (uv[high].mean(1) * [w, h]).astype(int).T
    rgb = image[np.clip(y, 0, h - 1), np.clip(x, 0, w - 1)]
    part = cluster[high[:, 0]]
    count = np.bincount(part, minlength=len(areas)).clip(1)
    pale = np.bincount(
        part, (rgb[:, 0] > 207) & (rgb[:, 1] > 185) & (rgb[:, 2] > 149), minlength=len(areas)
    )
    # Do not resurrect individual rivets or hair. Keep fields broad enough
    # to read as a charge on a flag, caparison or breastplate.
    return (areas >= 0.0028) & (pale > count * 0.62)


def fit(pos, cluster, high, previous, level, limit, areas, light):
    groups = cluster[high[:, 0]]
    retained = cluster[previous[:, 0]]
    rank = level["rank"]
    # A boot can have vertices at both ends and still be pinched to a
    # needle at the shin. Large garment shells should not be two quads.
    count = np.bincount(retained, minlength=len(areas))
    collapsed = np.flatnonzero((count > 0) & (count <= 12) & (areas > 0.145) & (areas > 0.011 * count))
    orig = np.bincount(groups, minlength=len(areas))
    plates = (count > 0) & (count <= 3) & (areas >= 0.021) & (orig > 42)
    grips = (count == 0) & (orig >= 520) & (areas >= 0.022) & (areas < 0.05)
    # Several earlier riders have a palm, thumb and four independent
    # fingers rather than a single glove. The fist around the reins would
    # otherwise vanish against the forearm and the animal's neck.
    fingers = (count == 0) & (orig >= 238) & (areas >= 0.007) & (areas < 0.022)
    relief = light & (count < 8)
    # A barding panel can lie flush on the horse, as can shoulder armour
    # above a padded sleeve. Retain a shell on larger overlays even if they
    # are not white and the base underneath passes a nearest-point test.
    shells = (count == 0) & (orig >= 32) & (areas > (0.040, 0.061, 0.075)[rank - 1])
    picked = set(collapsed)
    picked.update(np.flatnonzero(plates | grips | fingers | relief | shells))
    distant = {int(cluster[i]) for i, d in level["misses"] if d > limit}
    picked.update(distant)
    if not picked:
        return previous
    # Never graft a few flying triangles to a hand. Regenerate an entire
    # island, including its UV seam vertices, or leave it untouched.
    protected = set(cluster[previous[np.any(cluster[previous] != retained[:, None], axis=1)]].ravel())
    remove = []
    ratio = (0.32, 0.105, 0.048)[rank - 1]
    tolerance = (0.0020, 0.0042, 0.0069)[rank - 1]
    added = []
    for component in sorted(picked - protected):
        src = np.ascontiguousarray(high[groups == component], dtype="I").ravel()
        target = max(4, round(src.size * ratio / 3))
        # A minimum for larger armour, leg and cloth shells. Do not make
        # an already dense part coarser to fix a nearby missing detail.
        if light[component] or plates[component] or areas[component] >= 0.060:
            target = max(target, 12 if rank < 3 else 9)
        if areas[component] > 0.145:
            target = max(target, 34 if rank == 3 else 52)
        # A sliver through a shoulder or the loop of a rein may have
        # plenty of triangles at one end, none at the other. Allow one
        # finer cut on a measured miss, with a cap for crowd budgets.
        if component in distant and count[component] >= target:
            fraction = (0.74, 0.63, 0.56)[rank - 1]
            target = max(target, min(224, round(orig[component] * fraction)))
        if count[component] >= target:
            continue
        result = np.empty_like(src)
        n = mo.simplify(
            result,
            src,
            pos,
            target_index_count=min(src.size, target * 3),
            target_error=ctypes.c_float(tolerance),
        )
        if not n:
            raise ValueError(f"rank {rank}: island {component} collapsed")
        # Small optional shells include tightly pleated hair under hats.
        # Do not spend hundreds of triangles on an almost hidden layer.
        if (
            shells[component]
            and component not in distant
            and not light[component]
            and n > 3 * max(128, 3 * target)
            and np.ptp(pos[src], axis=0).max() < 0.33
        ):
            continue
        if n <= 3 * count[component]:
            continue
        remove.append(component)
        added.append(result[:n].reshape(-1, 3))
    if not added:
        return previous
    mask = ~np.isin(retained, remove)
    return np.vstack([previous[mask], *added]).astype("<u2")


def amend(raw, report, limits):
    size = struct.unpack_from("<I", raw, 12)[0]
    gl = json.loads(raw[20 : 20 + size])
    packet = raw[28 + size :]
    if raw[:4] != b"glTF" or len(gl["meshes"]) != 4 or any(len(m["primitives"]) != 1 for m in gl["meshes"]):
        raise ValueError("expected a Guard author GLB with four single-primitive meshes")
    prim = [m["primitives"][0] for m in gl["meshes"]]
    accessors = gl["accessors"]
    views = gl["bufferViews"]

    def view(i):
        return views[accessors[i]["bufferView"]]

    def read(i, columns, dtype):
        v = view(i)
        a = accessors[i]
        if (
            a.get("byteOffset")
            or v.get("byteStride")
            or a["componentType"] != (5123 if dtype == "<u2" else 5126)
        ):
            raise ValueError("expected packed uint16 indices and float32 attributes")
        count = a["count"] * {"SCALAR": 1, "VEC2": 2, "VEC3": 3}[a["type"]]
        assert v["byteLength"] == count * np.dtype(dtype).itemsize
        return np.frombuffer(packet, dtype, count, v["byteOffset"]).reshape(-1, columns)

    pos = read(prim[0]["attributes"]["POSITION"], 3, "<f") * 2
    ids = [x["indices"] for x in prim]
    if [view(i) for i in ids[1:]] != views[-3:] or any(
        x["attributes"] != prim[0]["attributes"] for x in prim[1:]
    ):
        raise ValueError("expected shared VAT attributes followed by three distance index buffers")
    if any(k in accessors[i] for i in ids[1:] for k in ("min", "max")):
        raise ValueError("guard distance indices must not have cached min/max bounds")
    tiers = [read(i, 3, "<u2") for i in ids]
    cluster = components(pos, tiers[0])
    areas = sheet_area(pos, cluster, tiers[0])
    uv = read(prim[0]["attributes"]["TEXCOORD_0"], 2, "<f")
    light = devices(gl, packet, uv, tiers[0], cluster, areas)
    old = [len(t) for t in tiers]
    for j, (level, limit) in enumerate(zip(report["levels"], limits, strict=True), start=1):
        if level["rank"] != j or "misses" not in level or limit < 50 or not np.isfinite(limit):
            raise ValueError("use envelope.py --tiers --detailed and limits >= 50 mm")
        tiers[j] = fit(pos, cluster, tiers[0], tiers[j], level, limit, areas, light)
    new = [len(t) for t in tiers]
    if old == new:
        return None
    if not all(a > b for a, b in zip(new, new[1:])):
        raise ValueError(f"rebudget before issuing: {new}")
    buf = bytearray(packet[: views[-3]["byteOffset"]])
    for ix, indices in zip(ids[1:], tiers[1:], strict=True):
        assert indices.max() < len(pos)
        accessors[ix]["count"] = indices.size
        view(ix).update(byteOffset=len(buf), byteLength=indices.nbytes)
        buf.extend(indices.tobytes())
        buf.extend(bytes(-len(buf) % 4))
    gl["buffers"][0]["byteLength"] = len(buf)
    js = json.dumps(gl, separators=(",", ":")).encode()
    js += b" " * (-len(js) % 4)
    header = struct.pack("<4s4I", b"glTF", 2, len(js) + len(buf) + 28, len(js), 0x4E4F534A)
    output = header + js + struct.pack("<II", len(buf), 0x004E4942) + buf
    return output, old, new


def restore(root, report, limits, write):
    key = report["id"]
    if not key.startswith("v2_") or not key.replace("_", "").isalnum():
        raise ValueError(key)
    model = root / "desktop" / (key + ".glb")
    metadata = root / "desktop/vat" / key / "vat.json"
    reference = root / "sources/form-guard/reference" / (key + ".json")
    raw = model.read_bytes()
    vat = json.loads(metadata.read_bytes())
    ref = json.loads(reference.read_bytes())
    if (
        report["source"] != digest(raw)
        or vat["sourceSha256"] != ref["source"]
        or ref["source"] != report["source"]
    ):
        raise ValueError(f"{key}: measure this revision first")
    if vat["assetId"] != key or ref["asset"] != key or ref["metadata"] != digest(metadata.read_bytes()):
        raise ValueError(f"{key}: stale animation reference")
    fitted = amend(raw, report, limits)
    if fitted is None:
        return
    output, old, new = fitted
    print(key, old, new, "apply" if write else "dry", flush=True)
    if write:
        vat["sourceSha256"] = ref["source"] = digest(output)
        ref["metadata"] = digest(pack(vat))
        model.write_bytes(output)
        metadata.write_bytes(pack(vat))
        reference.write_bytes(pack(ref))


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("root", type=Path)
    cli.add_argument("reports", type=Path)
    cli.add_argument("ids", nargs="+")
    cli.add_argument("--limits", type=float, nargs=3, default=(50, 55, 58))
    cli.add_argument("--write", action="store_true")
    args = cli.parse_args()
    for asset in dict.fromkeys(args.ids):
        if not asset.startswith("v2_") or not asset.replace("_", "").isalnum():
            cli.error(f"bad asset ID: {asset}")
        record = json.loads((args.reports / (asset + ".json")).read_bytes())
        if record["id"] != asset:
            raise ValueError(asset)
        restore(args.root, record, args.limits, args.write)
