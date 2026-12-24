"""Blender 5.3. Work only on the registered barracks and stable atlases.

node tools/job-lock/cli.mjs run --name quarters-atlas -- blender -b -t 2 --python-exit-code 1 -P packages/assets-gen/blender/v2/artisan_quarters.py -- --all
For proofs, give one or more v2 IDs instead of --all. Proofs and work files
are under tmp/living-quarters. Always read the pre-pass source, not yesterday's
output: preserves texture bytes, original baked vertex shading, and team masks.
"""
from hashlib import sha256
from pathlib import Path
import struct
import subprocess
import sys
from tempfile import TemporaryDirectory

import numpy as np

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from artisan_civic import ATLAS, ROOT, STYLES, Glb, stock
from artisan_quarters_joinery import Yard
import artisan_quarters_stables as stables
import artisan_quarters_halls as halls

BASE = "fa1c93b83213b455c123fe9001aa0269c25187f7"
WORK = ROOT / "tmp/living-quarters"
PLANS = {f"v2_{role}_{style}": (builder, style)
         for role, builder in (("barracks", halls), ("stable", stables))
         for style in STYLES if not (role == "stable" and style == "meso_sun")}


class Original:
    def __init__(self, path):
        self.path = path.relative_to(ROOT).as_posix()

    def read_bytes(self):
        return subprocess.check_output(["git", "show", f"{BASE}:{self.path}"], cwd=ROOT,
                                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))


def parts(points, faces):
    """Walk complete old timber/masonry parts across split UV and hard normal
    seams. Never remove a triangle by centroid (leaves slivers on the sill).
    """
    _, pos = np.unique(points.round(5), axis=0, return_inverse=True)
    links = np.arange(len(faces))
    def root(i):
        while links[i] != i:
            links[i] = links[links[i]]
            i = links[i]
        return i
    corner = {}
    for i, tri in enumerate(pos.ravel()[faces]):
        for v in tri:
            j = corner.setdefault(v, i)
            links[root(i)] = root(j)
    groups = {}
    for i in range(len(faces)):
        groups.setdefault(root(i), []).append(i)
    for ids in groups.values():
        vertices = points[faces[ids]].reshape(-1, 3)
        yield ids, vertices.min(axis=0), vertices.max(axis=0)


def retire(name, points, faces):
    """Open the west aisle in the original casing. On the Nordic byre,
    exchange over-tessellated posts/rails for a mortised frame in the same
    sockets. Keep the old detailed horse board, turf, hay and half doors.
    """
    remove = np.zeros(len(faces), bool)
    if name not in ("v2_stable_nordic_viking", "v2_stable_west_europe", "v2_barracks_west_europe"):
        return remove
    for ids, low, high in parts(points, faces):
        dx, dy, dz = high-low
        if name == "v2_stable_nordic_viking":
            if len(ids) == 108 and low[1] > 1.0 and dx < .07 and dz > .70:
                remove[ids] = True  # five blind rear piers re-cut below
            if len(ids) == 108 and high[1] < -.045 and low[1] > -.75 and (
                    dx < .10 or (dx < .50 and dz > .23 and high[2] < .46)):
                remove[ids] = True
            continue
        stable = name == "v2_stable_west_europe"
        if dx > 2.3 and dy > 1.5 and dz > .8:
            # Recess openings in the broad, planar returns; retain the
            # original bevels, plaster and oak at every outside corner.
            p = points[faces[ids]]
            cut = (np.abs(p[:, :, 0])-high[0] > -.0001).all(axis=1)
            if stable:
                cut |= (p[:, :, 1] < low[1]+.0001).all(axis=1)
            remove[np.asarray(ids)[cut]] = True
        if stable and abs(dx-.49) < .001 and abs(dz-.68) < .001 and dy < .055:
            remove[ids] = True
        if stable and high[1] < -1.03 and high[0] < -.5:
            remove[ids] = True  # left manger is now the water tank
    if not remove.any():
        raise ValueError(f"{name}: found no wall or rails to replace")
    return remove


def read_streams(glb):
    mesh, = glb.document["meshes"]
    prim, = mesh["primitives"]
    masks = glb.source_accessors[prim["attributes"]["COLOR_0"]]
    if masks["componentType"] != 5121 or not masks["normalized"]:
        raise ValueError("Expected normalized team mask")
    attrs = {key: glb.array(index) for key, index in prim["attributes"].items() if key != "COLOR_0"}
    attrs["COLOR_0"] = np.frombuffer(glb.view(masks["bufferView"]), np.uint8).reshape(-1, 4)
    faces = glb.array(prim["indices"]).astype(np.int64).reshape(-1, 3)
    return prim, attrs, faces


def rehang(name, attrs, faces, points):
    """Move complete cloth, embroidered insignia, pole and crossbar as one
    assembly to the public face of a new gate, including reverse triangles.
    """
    locations = {
        "v2_barracks_byzantine_med": ((-.91, -.016, .39), (-.67, .035, .64), (.056, -.689, .18)),
        "v2_barracks_east_asia": ((-.06, -1.13, .05), (.42, -1.06, 1.49), (.47, -.287, 0)),
        "v2_barracks_meso_sun": ((.51, .41, .30), (.98, .47, .84), (-.152, -.303, 0)),
    }
    if name not in locations:
        return
    low, high, offset = locations[name]
    move = ((points >= low) & (points <= high)).all(axis=1)
    if move[faces].any(axis=1).sum() != move[faces].all(axis=1).sum() or not attrs["COLOR_0"][move, 0].any():
        raise ValueError(f"{name}: incomplete cloth assembly")
    attrs["POSITION"] = attrs["POSITION"].copy()
    dx, dy, dz = offset
    attrs["POSITION"][move] += (dx, dz, -dy)


def combine(name, glb, added, cuts):
    prim, orig, indices = read_streams(glb)
    extras = prim["extras"]
    count, tris = extras["empireFrontVertices"], extras["empireFrontTriangles"]
    points = orig["POSITION"][:, [0, 2, 1]] * (1, -1, 1)
    remove = retire(name, points, indices[:tris])
    rehang(name, orig, indices, points)
    if orig["COLOR_0"][indices[:tris][remove], 0].any() or (indices[tris:] < count).any():
        raise ValueError(f"{name}: cannot cut cloth or retained backs")
    keep, remap = np.unique(indices[:tris][~remove], return_inverse=True)
    front = np.concatenate([remap.reshape(-1, 3), cuts+len(keep)])
    vertex_count = len(keep)+len(added["POSITION"])
    combined = np.concatenate([front, indices[tris:]-count+vertex_count])
    budget = 14000 if name.endswith(("west_europe", "steppe_nomad")) else 6000
    if len(combined) > budget:
        print(f"[art-review] {name}: {len(combined)}/{budget} including drawn backs")
    for key, index in prim["attributes"].items():
        a = glb.source_accessors[index]
        values = np.concatenate([orig[key][keep], added[key].astype(orig[key].dtype), orig[key][count:]])
        prim["attributes"][key] = glb.accessor(values, a["componentType"], a["type"],
                                              normalized=key == "COLOR_0", bounds=key == "POSITION")
    kind, dtype = (5123, "<u2") if combined.max() < 65535 else (5125, "<u4")
    prim["indices"] = glb.accessor(combined.reshape(-1, 1).astype(dtype), kind, "SCALAR",
                                   index=True, bounds=True)
    for image in glb.document["images"]:
        image["bufferView"] = glb.append(glb.view(image["bufferView"]))
    extras.update(empireFrontVertices=vertex_count, empireFrontTriangles=len(front))
    info = glb.document["asset"]["extras"]
    info["empireBuildingAtlas"]["frontTriangles"] = len(front)
    info["artisanQuarters"] = {"originalSha256": sha256(glb.raw).hexdigest(),
                               "retired": int(remove.sum()), "fitted": len(cuts)}
    node, = glb.document["nodes"]
    node["name"] += "__fitted"
    print(f"{name}: {len(indices)} - {remove.sum()} + {len(cuts)} = {len(combined)}/{budget}", flush=True)


def inspect(output, glb):
    other = Glb(output)
    prim, attrs, faces = read_streams(other)
    mat, = other.document["materials"]
    assert mat["name"] == "MAT_BUILDING_ATLAS" and other.document["nodes"][0]["name"].endswith("__fitted")
    original = Glb(Original(ATLAS / output.name))
    _, old, previous = read_streams(original)
    assert original.document["materials"] == other.document["materials"]
    for x, y in zip(original.document["images"], other.document["images"], strict=True):
        assert original.view(x["bufferView"]) == other.view(y["bufferView"])
        dims = struct.unpack_from(">II", other.view(y["bufferView"]), 16)
        if not output.stem.endswith(("west_europe", "steppe_nomad")):
            if max(dims) > 2048:
                print(f"[art-review] {output.name}: atlas {dims} vs 2048 reference")
    assert other.document["asset"]["extras"] == glb.document["asset"]["extras"]
    front = prim["extras"]["empireFrontTriangles"]
    n = prim["extras"]["empireFrontVertices"]
    assert faces[:front].max() < n and (faces[front:] >= n).all()
    masks = attrs["COLOR_0"][faces, 0]
    assert np.all(masks == masks[:, :1])
    assert masks.sum() == old["COLOR_0"][previous, 0].sum()
    for key in ("TEXCOORD_0", "TEXCOORD_1"):
        assert np.isfinite(attrs[key]).all() and 0 <= attrs[key].min() and attrs[key].max() <= 1
    p = attrs["POSITION"]
    assert p[:, 1].min() == 0 and np.abs(p[:, [0, 2]]).max() <= 1.5001
    assert np.allclose(p[:, [0, 2]].min(0), (-1.5, -1.5)) and np.allclose(p[:, [0, 2]].max(0), (1.5, 1.5))
    end = other.document["asset"]["extras"]["artisanQuarters"]["fitted"]
    idx = faces[front-end:front]
    a, b, c = p[idx].transpose(1, 0, 2)
    assert np.min(np.sum(np.cross(b-a, c-a)*attrs["NORMAL"][idx[:, 0]], axis=1)) > 1.e-8
    assert np.allclose(np.sum(attrs["NORMAL"][idx] * attrs["TANGENT"][idx, :3], axis=-1), 0, atol=.0001)


def build(name, scratch):
    module, style = PLANS[name]
    model = Glb(Original(ATLAS / (name+".glb")))
    kit = Yard()
    getattr(module, style)(kit)
    vertices, faces = kit.streams(stock(model, scratch))
    combine(name, model, vertices, faces)
    path = scratch / (name+".glb")
    model.write(path)
    inspect(path, model)
    return path


if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--")+1:]
    if not args or (args != ["--all"] and not set(args) <= PLANS.keys()):
        raise ValueError("Specify individual proof IDs or --all for final publication")
    dest = ATLAS if args == ["--all"] else WORK / "output"
    WORK.mkdir(parents=True, exist_ok=True)
    dest.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=WORK) as folder:
        made = [build(name, Path(folder)) for name in (PLANS if args == ["--all"] else args)]
        for proof in made:
            proof.replace(dest / proof.name)
        print(f"Verified and wrote {len(made)} atlases: {dest}")
