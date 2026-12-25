"""Generate the 41 workshop originals; retain only skin, joint pivots and clip tracks.
Usage: python -B issue.py --output <empty directory> [--blender <exe>] [v2_...]
"""

import argparse
import json
import os
import struct
import subprocess
import sys
import time
from pathlib import Path

os.environ["OPENBLAS_NUM_THREADS"] = "1"
sys.dont_write_bytecode = True
import numpy as np
from carriage import STYLES, banner, base, tradition
from forge import Foundry
from scipy.spatial import cKDTree
from surfaces import maps
from works import equip

HERE = Path(__file__).resolve().parent
ORIGINAL = HERE.parents[1] / "desktop"
ROLES = ("battering_ram", "trebuchet", "springald", "mangonel", "bombard_cannon")
KINDS = {
    f"v2_{role}_{style}": (role, i)
    for i, style in enumerate(STYLES)
    for role in (*ROLES, "organ_gun")
    if role != "organ_gun" or style == "ironforge_guild"
}


def coverage(p, n, f):
    """Gather hemisphere blockers on the nearby surface; split normals keep hard edges."""
    rng = np.random.default_rng(8731)
    a, b, c = p[f].transpose(1, 0, 2)
    area = np.linalg.norm(np.cross(b - a, c - a), axis=1)
    ids = rng.choice(len(f), 95000, p=area / area.sum())
    u, v = rng.uniform(size=(2, len(ids), 1))
    samples = a[ids] + np.sqrt(u) * ((1 - v) * (b[ids] - a[ids]) + v * (c[ids] - a[ids]))
    tree = cKDTree(samples)
    shade = []
    for start in range(0, len(p), 1500):
        pts, ns = p[start : start + 1500], n[start : start + 1500]
        dist, i = tree.query(pts, k=88)
        cos = np.sum((samples[i] - pts[:, None]) * ns[:, None], axis=2) / (dist + 1e-7)
        occlusion = np.mean(np.maximum(cos - 0.025, 0) * np.exp(-dist / 0.035), axis=1)
        shade.extend(np.clip(1.0 - 2.86 * occlusion, 0.39, 1.0))
    return np.column_stack((np.array(shade) * 0.99, np.full(len(p), 0.5)))


class Rig:
    def __init__(self, path):
        raw = path.read_bytes()
        length = struct.unpack_from("<I", raw, 12)[0]
        self.g = g = json.loads(raw[20 : 20 + length])
        self.bin = raw[28 + length :]
        self.old_views = g["bufferViews"]
        self.old_accessors = g["accessors"]
        self.out = bytearray()
        self.kept = {}
        g.update(
            accessors=[],
            bufferViews=[],
            textures=[],
            images=[],
            samplers=[{"magFilter": 9729, "minFilter": 9987, "wrapS": 33071, "wrapT": 33071}],
        )
        g.pop("extensionsUsed", None)
        g.pop("extensionsRequired", None)
        skin = g["skins"][0]
        k = skin["inverseBindMatrices"]
        matrices = np.frombuffer(self.extract(k), "<f4").reshape(-1, 4, 4).transpose(0, 2, 1)
        points = np.linalg.inv(matrices)[:, :3, 3]
        self.pivots = {g["nodes"][j]["name"]: pt.astype(float) for j, pt in zip(skin["joints"], points)}
        self.skin = skin

    def extract(self, k):
        acc = self.old_accessors[k]
        view = self.old_views[acc["bufferView"]]
        if view.get("byteStride"):
            raise ValueError("Rig animation must be packed")
        start = view.get("byteOffset", 0) + acc.get("byteOffset", 0)
        length = acc["count"] * 4 * {"MAT4": 16, "VEC3": 3, "VEC4": 4, "SCALAR": 1}[acc["type"]]
        return self.bin[start : start + length]

    def write(self, raw):
        self.out.extend(bytes(-len(self.out) % 4))
        views = self.g["bufferViews"]
        views.append({"buffer": 0, "byteOffset": len(self.out), "byteLength": len(raw)})
        self.out.extend(raw)
        return len(views) - 1

    def keep(self, k, upward=False):
        if (k, upward) not in self.kept:
            fields = self.old_accessors[k].copy()
            data = self.extract(k)
            if upward:
                # Pull the long end UP, not through the deck. Preserve clock and release.
                q = np.frombuffer(data, "<f4").reshape(-1, 4).copy()
                if q[:, 0].min() < -0.1:
                    q[:, 0] *= -1
                data = q.tobytes()
                for bound in ("min", "max"):
                    fields.pop(bound, None)
            fields.update(bufferView=self.write(data), byteOffset=0)
            self.kept[k, upward] = len(self.g["accessors"])
            self.g["accessors"].append(fields)
        return self.kept[k, upward]

    def track(self, role):
        self.skin["inverseBindMatrices"] = self.keep(self.skin["inverseBindMatrices"])
        for clip in self.g["animations"]:
            moving = {
                ch["sampler"]
                for ch in clip["channels"]
                if ch["target"]["path"] == "rotation"
                and self.g["nodes"][ch["target"]["node"]]["name"] == "Mechanism"
            }
            for i, s in enumerate(clip["samplers"]):
                s["input"] = self.keep(s["input"])
                s["output"] = self.keep(
                    s["output"], role in ("mangonel", "trebuchet") and clip["name"] == "attack" and i in moving
                )

    def stream(self, values, kind=5126, **kw):
        values = np.array(values, dtype={5121: "u1", 5123: "<u2", 5125: "<u4", 5126: "<f4"}[kind])
        assert np.isfinite(values).all()
        typ = {1: "SCALAR", 2: "VEC2", 3: "VEC3", 4: "VEC4"}[values.shape[1]]
        k = len(self.g["accessors"])
        self.g["accessors"].append(
            dict(componentType=kind, type=typ, bufferView=self.write(values.tobytes()), count=len(values), **kw)
        )
        return k

    def assemble(self, m, output, textures, fast):
        p, n, t, uv, dye, b, f = m.data()
        ao = np.full((len(p), 2), 0.9) if fast else coverage(p, n, f)
        assert dye.any() and (~dye).any() and np.all((uv >= 0) & (uv <= 1))
        assert abs(p[:, 1].min()) < 0.003 and np.max(np.abs(p[:, 0])) < 0.434
        mask = np.full((len(p), 4), 255, dtype="u1")
        mask[:, 0] = dye * 255
        joints = np.zeros_like(mask)
        joints[:, 0] = b
        weights = np.zeros_like(mask)
        weights[:, 0] = 1
        g = self.g
        attr = {
            "POSITION": self.stream(p, min=p.min(0).tolist(), max=p.max(0).tolist()),
            "NORMAL": self.stream(n),
            "TEXCOORD_0": self.stream(uv),
            "TANGENT": self.stream(t),
            "JOINTS_0": self.stream(joints, 5121),
            "WEIGHTS_0": self.stream(weights),
            "TEXCOORD_1": self.stream(ao),
            "COLOR_0": self.stream(mask, 5121, normalized=True),
        }
        prim = {
            "attributes": attr,
            "indices": self.stream(f.reshape(-1, 1), 5123 if len(p) < 65535 else 5125),
            "material": 0,
            "mode": 4,
            "extras": {
                "empireTeamColorAttribute": "COLOR_0.r",
                "empireFrontVertices": len(p),
                "empireFrontTriangles": len(f),
            },
        }
        g["meshes"] = [{"name": output.stem, "primitives": [prim]}]
        for i, (name, raw) in enumerate(zip(("base", "normal", "orm", "ao"), textures)):
            g["images"].append(
                {"name": "VAT atlas " + name, "mimeType": "image/png", "bufferView": self.write(raw)}
            )
            g["textures"].append({"source": i, "sampler": 0})
        g["materials"] = [
            {
                "name": "MAT_VAT_ATLAS",
                "doubleSided": False,
                "pbrMetallicRoughness": {
                    "baseColorTexture": {"index": 0},
                    "metallicRoughnessTexture": {"index": 2},
                },
                "normalTexture": {"index": 1},
                "occlusionTexture": {"index": 3, "texCoord": 1},
            }
        ]
        g["asset"] = {"version": "2.0", "generator": "Empire / Ash and Bronze"}
        self.out.extend(bytes(-len(self.out) % 4))
        g["buffers"] = [{"byteLength": len(self.out)}]
        doc = json.dumps(g, separators=(",", ":"), allow_nan=False).encode()
        doc += b" " * (-len(doc) % 4)
        output.write_bytes(
            struct.pack("<4sIIII", b"glTF", 2, 28 + len(doc) + len(self.out), len(doc), 0x4E4F534A)
            + doc
            + struct.pack("<II", len(self.out), 0x004E4942)
            + self.out
        )
        return len(p), len(f)


def create(source, output, textures, fast=False):
    role, style = KINDS[source.stem]
    rig = Rig(source)
    yard = Foundry(rig.pivots, style)
    base(yard, role)
    tradition(yard, role)
    equip(yard, role)
    banner(yard, role)
    rig.track(role)
    return rig.assemble(yard, output, textures, fast)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=ORIGINAL)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--blender", type=Path)
    parser.add_argument(
        "--proof", action="store_true", help="Geometry only: omit contact shadows and motion bake"
    )
    parser.add_argument("names", nargs="*")
    opt = parser.parse_args()
    if opt.output.resolve() in (opt.source.resolve(), ORIGINAL.resolve()):
        parser.error("Use an independent output directory for review")
    opt.output.mkdir(parents=True, exist_ok=True)
    sheets = list(maps())
    for name in opt.names or KINDS:
        start = time.monotonic()
        target = (opt.output / (name + ".glb")).resolve()
        counts = create(opt.source / target.name, target, sheets, opt.proof)
        print(name, *counts, "mesh seconds", round(time.monotonic() - start, 2), flush=True)
        if opt.blender and not opt.proof:
            subprocess.run(
                [
                    opt.blender,
                    "-b",
                    "--factory-startup",
                    "-t",
                    "2",
                    "--python-exit-code",
                    "1",
                    "-P",
                    HERE.parents[3] / "vat_bake.py",
                    "--",
                    target,
                    "--output",
                    target.parent / "vat" / name,
                    "--skip-preview",
                ],
                check=True,
            )
            print(name, "total seconds", round(time.monotonic() - start, 2), flush=True)
