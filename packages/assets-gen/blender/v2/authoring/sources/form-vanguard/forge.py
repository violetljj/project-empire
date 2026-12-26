"""Build a garment refit against the existing Form II library. Requires NumPy and Pillow.

From repository root with $src set to this directory, $stage a scratch batch:
  python -B "$src/plates.py" "$stage/studies"
  python -B "$src/forge.py" $stage 0 1
  blender -b --factory-startup -t 2 --python-exit-code 1 -P "$src/bake.py" -- $stage 0 1

Indices follow roster.py; omit both number lists to process all eight. Only
$stage/issued is the candidate authoring tree. Run qa/vat-bounds.mjs for each
model and VAT pair there. After promotion, refresh form-guard/combat-tracks.mjs
with no option and with --edges. Mounted arms omit the thrown dart by design.
"""

import io
import json
import os
import struct
import sys
from pathlib import Path

os.environ["OPENBLAS_NUM_THREADS"] = "1"
sys.dont_write_bytecode = True

import numpy as np
from harness import styles
from pattern import Pattern
from PIL import Image
from roster import kits
from workbench import Workbench, unit


def swatches(i):
    """A 2x8 material strip. Preserve the original cloth atlas at 1:1 density."""
    red, sand, blue = kits[i][-3:]
    recipe = [
        ("8f522e", 175, 0),
        ("673821", 161, 0),
        ("d2a362", 211, 0),
        ("62281e", 102, 18),
        ("7e8e99", 96, 198),
        ("d6e1df", 69, 202),
        ("f3c16a", 96, 186),
        ("b5733f", 112, 177),
        (red[1:], 226, 0),
        (sand[1:], 210, 0),
        ("d2c8b4", 192, 0),
        (blue[1:], 164, 0),
        ("ff9740", 93, 37),
        ("212334", 62, 92),
        ("159780", 143, 11),
        ("383d46", 134, 166),
    ]
    y, x = np.mgrid[:256, :256]
    rng = np.random.default_rng(7426)
    tiles = np.zeros((3, 2048, 512, 3), "u1")
    for m, (color, r, metal) in enumerate(recipe):
        noise = rng.normal(0, 0.36, x.shape)
        if m in (0, 3):
            grain = 4 * np.sin(x * 0.45 + np.sin(y * 0.025)) + 2 * np.sin(x * 0.78 + y * 0.02)
        elif m == 2:
            grain = -7 * np.cos(x * 0.44 + y * 0.36) + 2 * np.cos(x * 1.1)
        elif m in (8, 9, 10, 11):
            grain = 3 * np.sin(x * 2.1) * np.sin(y * 2.2) + 2 * np.sin(0.6 * x + 0.4 * y)
        elif m == 1:
            grain = np.sin(x * 0.22) * np.sin(y * 0.22) * 3
        else:
            grain = np.sin(y * 1.6 + x * 0.015) * 0.9 + np.sin(y * 0.23 + x * 0.42) * 0.56
        height = grain + noise * 3.5
        ny, nx = np.gradient(height)
        normal = unit(np.stack((-nx, -ny, np.full_like(nx, 42)), axis=-1))
        rgb = np.array(list(bytes.fromhex(color)), float)
        tone = height + 7 * np.cos(0.024 * y - 0.02 * x) + 4 * np.cos(0.037 * x)
        if metal > 120:
            tone += 13 * np.sin(x * 0.034 + y * 0.002)
        surface = np.stack((248 + height * 0.76, r + height * 1.9, metal + height * 0.5), axis=-1)
        row, col = divmod(m, 2)
        tiles[:, row * 256 : row * 256 + 256, col * 256 : col * 256 + 256] = np.rint(
            np.clip(np.stack((rgb + tone[:, :, None], surface, (normal + 1) * 127.5)), 0, 255)
        )
    return tiles


def shorten(p, centre, axis):
    """Shorten bow limb projection only; keep draw length unchanged."""
    return p - 0.192 * ((p - centre) * axis).sum(axis=-1, keepdims=True) * axis


def compile_mesh(b, stage):
    pat = b.pat
    lods = [f[~b.drop[f].any(1)] for f in pat.lods]
    keep = np.unique(np.concatenate(lods).ravel())
    remap = np.zeros(len(pat.p), int)
    remap[keep] = np.arange(len(keep))
    streams = {k: [v[keep]] for k, v in pat.streams.items()}
    streams["TEXCOORD_0"][0][:, 0] *= 0.8
    if pat.i == 2:
        bow = (keep >= 5923) & (keep < 7100)
        p = streams["POSITION"][0]
        p[bow] = shorten(p[bow], np.array([0.169, 0.515, 0.123]), np.array([0, 1, 0]))
    lods = [[remap[f]] for f in lods]
    # Store all items for an anchor in adjacent ranges to avoid a skinning pass.
    off = len(keep)
    records = {"keep": keep, "id": pat.name}
    for name, (link, ids) in b.joints.items():
        start = off
        for key, p, n, uv, team, faces, tier in b.parts:
            if key != name:
                continue
            u = uv[faces[:, 1]] - uv[faces[:, 0]]
            v = uv[faces[:, 2]] - uv[faces[:, 0]]
            a = p[faces[:, 1]] - p[faces[:, 0]]
            c = p[faces[:, 2]] - p[faces[:, 0]]
            direction = np.sign(u[:, 0] * v[:, 1] - u[:, 1] * v[:, 0])[:, None]
            tan = (a * v[:, 1:] - c * u[:, 1:]) * direction
            bitan = (c * u[:, :1] - a * v[:, :1]) * direction
            tv, bv = np.zeros_like(p), np.zeros_like(p)
            for i in range(3):
                np.add.at(tv, faces[:, i], tan)
                np.add.at(bv, faces[:, i], bitan)
            tv -= n * (tv * n).sum(1, keepdims=True)
            bad = np.linalg.norm(tv, axis=1) < 1e-7
            tv[bad] = np.cross(n[bad], np.eye(3)[np.argmin(np.abs(n[bad]), axis=1)])
            cross = (np.cross(n, tv) * bv).sum(1)
            streams["POSITION"].append(p * 0.001)
            streams["NORMAL"].append(n)
            streams["TANGENT"].append(np.c_[unit(tv), np.where(cross < 0, -1, 1)])
            streams["TEXCOORD_0"].append(uv)
            streams["COLOR_0"].append(np.tile([255 if team else 0, 255, 255, 255], (len(p), 1)))
            if "TEXCOORD_1" in streams:
                streams["TEXCOORD_1"].append(np.tile([link, 0], (len(p), 1)))
            for rank in range(tier + 1):
                lods[rank].append(faces + off)
            off += len(p)
        records["pin_" + name] = ids
        records["range_" + name] = np.array([start, off])
    assert off < 65536
    streams = {k: np.concatenate(v).astype(pat.streams[k].dtype) for k, v in streams.items()}
    lods = [np.concatenate(f).astype("<u2") for f in lods]
    stage.mkdir(parents=True, exist_ok=True)
    np.savez(stage / (pat.name + ".npz"), **records, rest=streams["POSITION"] * 1000, normals=streams["NORMAL"])
    return streams, lods


def write_glb(pat, streams, lods):
    obj = pat.obj
    buf = bytearray()
    views = []

    def store(raw):
        buf.extend(bytes(-len(buf) % 4))
        views.append({"buffer": 0, "byteOffset": len(buf), "byteLength": len(raw)})
        buf.extend(raw)
        return len(views) - 1

    def accessor(i, arr):
        ac = obj["accessors"][i]
        ac.update(bufferView=store(arr.tobytes()), count=len(arr))
        if "min" in ac:
            ac.update(min=arr.min(0).tolist(), max=arr.max(0).tolist())

    for level, faces in enumerate(lods):
        prim = obj["meshes"][level]["primitives"][0]
        if level == 0:
            for key, index in prim["attributes"].items():
                accessor(index, streams[key])
            prim["extras"].update(empireFrontVertices=len(streams["POSITION"]), empireFrontTriangles=len(faces))
        accessor(prim["indices"], faces.ravel())
    for image, strip in zip(obj["images"], swatches(pat.i)):
        raw = pat.view(image["bufferView"])
        with Image.open(io.BytesIO(raw)) as source:
            assert source.size == (2048, 2048)
            dest = Image.new(source.mode, (2560, 2048))
            dest.paste(source)
            dest.paste(Image.fromarray(strip), (2048, 0))
            out = io.BytesIO()
            dest.save(out, format="PNG", compress_level=4)
            image.update(bufferView=store(out.getvalue()))
    buf.extend(bytes(-len(buf) % 4))
    obj["buffers"][0]["byteLength"] = len(buf)
    obj["bufferViews"] = views
    obj["asset"]["generator"] = "Empire / Form II • Vanguard"
    raw = json.dumps(obj, separators=(",", ":")).encode()
    raw += b" " * (-len(raw) % 4)
    return (
        struct.pack("<4s4I", b"glTF", 2, len(raw) + len(buf) + 28, len(raw), 0x4E4F534A)
        + raw
        + struct.pack("<II", len(buf), 0x004E4942)
        + buf
    )


def forge(stage, i):
    pat = Pattern(i)
    b = Workbench(pat)
    styles[i](b)
    streams, lods = compile_mesh(b, stage)
    out = stage / "issued" / "desktop"
    out.mkdir(parents=True, exist_ok=True)
    data = write_glb(pat, streams, lods)
    (out / (pat.name + ".glb")).write_bytes(data)
    print(pat.name, len(streams["POSITION"]), [len(f) for f in lods], len(data), flush=True)


if __name__ == "__main__":
    for index in map(int, sys.argv[2:] or range(8)):
        forge(Path(sys.argv[1]), index)
