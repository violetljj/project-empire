"""Hand-cut residential and civic kits for the desktop building atlas.

blender -b --factory-startup -t 2 --python-exit-code 1 --python packages/assets-gen/blender/v2/artisan_civic.py -- --all
Use concrete ids instead of --all for a proof in tmp/pass-civic/output. The
pinned, packed models (before the joinery pass) keep all original texels,
shading, local space, team coverage and back-face topology across reruns.
"""
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess
import sys

import bpy
from mathutils import Vector
import numpy as np

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
ATLAS = HERE / "authoring/building-atlases"
WORK = ROOT / "tmp/pass-civic"
BASE = "63efc82091b42424bd141ef1d24d96585f18c6f7"
sys.path[:0] = [str(HERE), str(HERE.parents[1] / "vat"), str(HERE.parent)]
from single_mesh import Glb
from material_atlas import read_image
import artisan_civic_forms as forms
import artisan_civic_finishes as finishes

# Surface targets are sRGB search colours, not replacements for the PBR maps.
PALETTE = dict(shade=(42, 32, 28), tar=(64, 49, 39), oak=(111, 75, 48),
               cut=(170, 120, 76), gold=(193, 152, 84), stone=(163, 142, 119),
               chalk=(216, 196, 161), clay=(160, 77, 50), baked=(188, 106, 76),
               jade=(70, 125, 106), slate=(82, 90, 104), blue=(115, 123, 136),
               reed=(173, 146, 95))
STYLES = ("byzantine_med", "meso_sun", "nordic_viking", "desert_oasis",
          "east_asia", "ironforge_guild", "steppe_nomad", "west_europe")
Z = Vector((0, 0, 1))


def stock(glb, scratch):
    """Pick a contiguous patch of the actual atlas for each cut material.
    Check its edges too, so long rails do not straddle unrelated UV islands.
    """
    image = read_image(glb, scratch, 0)
    h, w = image.shape[:2]
    y, x = np.mgrid[16:h-16:12, 16:w-16:12].reshape(2, -1)
    if glb.document["materials"][0].get("alphaMode") == "MASK":
        # Banners and fringes may be cut out from the same sheet. Reject
        # even a single transparent texel inside the patch and its gutter.
        windows = np.lib.stride_tricks.sliding_window_view(image[..., 3], (29, 29))
        opaque = windows[2::12, 2::12][:len(range(16, h-16, 12)), :len(range(16, w-16, 12))]
        keep = opaque.min(axis=(-1, -2)).reshape(-1) == 255
        x, y = x[keep], y[keep]
    blocks = np.stack([image[y + dy, x + dx, :3] for dy in (-12, 0, 12)
                       for dx in (-12, 0, 12)]).astype(np.float32)
    avg = blocks.mean(axis=0)
    spread = blocks.var(axis=0).sum(axis=1)
    colors = {}
    for key, target in PALETTE.items():
        # Stay inside a reasonably uniform island. Slight patina differences
        # on its wood, brick and cut ends come from the original texture.
        score = ((avg - target)**2).sum(axis=1) + spread * 1.5
        i = score.argmin()
        colors[key] = ((x[i]+.5, y[i]+.5),
                       np.clip((np.array(target) / np.maximum(avg[i], 2))**2.1, .08, 1))
    # New work has no old baked contacts; use an open patch of the ORM red
    # channel, adding directional underside shadows with COLOR_1 instead.
    orm = read_image(glb, scratch, 2)
    ao = np.minimum.reduce([orm[y + dy, x + dx, 0] for dy in (-12, 0, 12)
                            for dx in (-12, 0, 12)])
    i = ao.argmax()
    return colors, np.array([w, h]), np.array([x[i]+.5, y[i]+.5]) / (w, h)


class Kit:
    def __init__(self):
        self.verts = []
        self.faces = []
        self.mats = []

    def panel(self, points, mat):
        start = len(self.verts)
        self.verts.extend(points)
        self.faces.append(tuple(range(start, len(self.verts))))
        self.mats.append(mat)

    def extrude(self, profile, delta, mat):
        """Extrude a counter-clockwise cut section along its normal."""
        upper = [Vector(p) + Vector(delta) for p in profile]
        self.panel(profile[::-1], mat)
        self.panel(upper, mat)
        for i, point in enumerate(profile):
            self.panel([profile[i-1], point, upper[i], upper[i-1]], mat)

    def beam(self, a, b, width, depth, mat, bevel=False):
        start, end = Vector(a), Vector(b)
        z = (end-start).normalized()
        u = z.cross(Z).normalized() if abs(z.z) < .99 else Vector((1, 0, 0))
        v = z.cross(u).normalized()
        u = v.cross(z) * (width*.5)
        v *= depth*.5
        profile = [(-1, -1), (1, -1), (1, 1), (-1, 1)]
        if bevel:
            profile = [(-1, -1), (1, -1), (1, .54), (.64, 1), (-.64, 1), (-1, .54)]
        self.extrude([start + x*u + y*v for x, y in profile], end-start, mat)

    def box(self, center, size, mat):
        x, y, z = center
        w, d, h = size
        self.beam((x, y, z-h/2), (x, y, z+h/2), w, d, mat)

    def streams(self, palette):
        colors, dims, ao = palette
        mesh = bpy.data.meshes.new("Dressed timber and masonry")
        try:
            mesh.from_pydata(self.verts, [], self.faces)
            mesh.update()
            mesh.calc_loop_triangles()
            # Independent loops and hard normals on actual edges, shared
            # loops on tessellation diagonals. Blender XYZ -> glTF Y-up.
            n = len(mesh.loops)
            p = np.array(self.verts)
            normal = np.empty((n, 3))
            tang = np.ones((n, 4))
            uv = np.empty((n, 2))
            tint = np.ones((n, 4))
            for poly, key in zip(mesh.polygons, self.mats, strict=True):
                ix = slice(poly.loop_start, poly.loop_start+poly.loop_total)
                pts = p[ix]
                t = Vector(pts[1]-pts[0]).normalized()
                normal[ix], tang[ix, :3] = poly.normal, t
                origin, tone = colors[key]
                frame = np.array([t, poly.normal.cross(t)])
                local = (pts - pts.mean(axis=0)) @ frame.T
                uv[ix] = (origin + local * (11 / np.abs(local).max())) / dims
                tint[ix, :3] = tone * (.76 + .24 * max(poly.normal.z, 0))
            faces = np.array([tuple(t.loops) for t in mesh.loop_triangles])
            if not np.allclose(np.linalg.norm(normal, axis=1), 1, atol=.0001):
                raise ValueError("Degenerate panel")
            def axes(a):
                return a[:, [0, 2, 1]] * (1, 1, -1)
            tang[:, :3] = axes(tang)
            return {"POSITION": axes(p), "NORMAL": axes(normal), "TANGENT": tang,
                    "TEXCOORD_0": uv, "TEXCOORD_1": np.tile(ao, (n, 1)),
                    "COLOR_0": np.tile([0, 255, 255, 255], (n, 1)), "COLOR_1": tint}, faces
        finally:
            bpy.data.meshes.remove(mesh)


class Original:
    def __init__(self, path):
        self.path = path.relative_to(ROOT).as_posix()

    def read_bytes(self):
        return subprocess.check_output(["git", "show", f"{BASE}:{self.path}"], cwd=ROOT,
                                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))


def join(glb, extra, faces):
    mesh, = glb.document["meshes"]
    prim, = mesh["primitives"]
    info = prim["extras"]
    n, t = info["empireFrontVertices"], info["empireFrontTriangles"]
    attrs = prim["attributes"]
    assert attrs.keys() == extra.keys()
    count = len(extra["POSITION"])
    for name, index in attrs.items():
        a = glb.source_accessors[index]
        normalized = a.get("normalized", False)
        if normalized:
            assert name == "COLOR_0" and a["componentType"] == 5121
            base = np.frombuffer(glb.view(a["bufferView"]), np.uint8).reshape(-1, 4)
        else:
            base = glb.array(index)
        values = np.concatenate((base[:n], extra[name].astype(base.dtype), base[n:]))
        if name == "POSITION":
            total = len(values)
        attrs[name] = glb.accessor(values, a["componentType"], a["type"],
                                   bounds=name == "POSITION", normalized=normalized)
    old = glb.array(prim["indices"]).reshape(-1, 3).astype(np.int64)
    assert (old[t:] >= n).all()
    idx = np.concatenate((old[:t], faces+n, old[t:]+count)).reshape(-1, 1)
    dtype, component = ("<u2", 5123) if total <= 65535 else ("<u4", 5125)
    prim["indices"] = glb.accessor(idx.astype(dtype), component, "SCALAR", index=True, bounds=True)
    for im in glb.document["images"]:
        im["bufferView"] = glb.append(glb.view(im["bufferView"]))
    info.update(empireFrontVertices=n+count, empireFrontTriangles=t+len(faces))
    metadata = glb.document["asset"]["extras"]
    metadata["empireBuildingAtlas"]["frontTriangles"] = t+len(faces)
    metadata["artisanCivic"] = {"originalSha256": sha256(glb.raw).hexdigest(),
                                "joineryTriangles": len(faces)}
    return len(idx)//3


def targets():
    for style in STYLES:
        for suffix in ("", "_v2", "_v3", "_tier1", "_tier3"):
            if style != "steppe_nomad" or suffix not in ("_v2", "_v3"):
                yield f"v2_house_{style}{suffix}", (style, False, suffix[1:])
        for age in ("dark", "feudal", "castle"):
            yield f"v2_town_center_{style}_{age}", (style, True, age)


def build(name, spec, dest, scratch):
    style, town, variant = spec
    tier = {"tier1": 1, "tier3": 3, "dark": 1, "castle": 3}.get(variant, 2)
    kit = Kit()
    src = ATLAS / (name+".glb")
    glb = Glb(Original(src))
    getattr(forms if hasattr(forms, style) else finishes, style)(kit, town, tier, variant)
    attrs, tris = kit.streams(stock(glb, scratch))
    total = join(glb, attrs, tris)
    # The six regional kits have a stricter cap on all drawn faces, not
    # just the general front-triangle limit used by the launch models.
    regional = style not in ("west_europe", "steppe_nomad")
    budget = 6000 if regional else (25000 if town else 8000)
    if total > budget:
        print(f"[art-review] {name}: {total} drawn triangles over {budget}")
    if np.abs(attrs["POSITION"][:, [0, 2]]).max() > (2.0001 if town else 1.0001):
        raise ValueError(f"{name}: cutwork outside the plot")
    print(f"{name}: +{len(tris)} = {total} triangles", flush=True)
    glb.write(dest / src.name)


if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--")+1:]
    specs = dict(targets())
    dest = WORK / "output"
    dest.mkdir(parents=True, exist_ok=True)
    if not args or (args != ["--all"] and not set(args) <= specs.keys()):
        raise ValueError("Pass specific atlas ids for proofs or --all to publish")
    with TemporaryDirectory(dir=WORK) as folder:
        for name in specs if args == ["--all"] else args:
            build(name, specs[name], ATLAS if args == ["--all"] else dest, Path(folder))
