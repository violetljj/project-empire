"""CPU contact-sheet render of the *decoded* VAT with actual GLB indices, not source bones.
No Blender, engine screenshot or visual substitution. Tiny samples: all four LODs.
"""

import json
import struct
from math import cos, radians, sin

import numpy as np
from foundry import low, mounted
from ledger import out, uid
from PIL import Image, ImageDraw, ImageFont


def meshes(raw):
    n = struct.unpack_from("<I", raw, 12)[0]
    doc = json.loads(raw[20 : 20 + n])
    for mesh in doc["meshes"]:
        acc = doc["accessors"][mesh["primitives"][0]["indices"]]
        addr = doc["bufferViews"][acc["bufferView"]]["byteOffset"] + acc.get("byteOffset", 0) + 28 + n
        yield np.frombuffer(raw, "<u2", acc["count"], addr).astype("i").reshape(-1, 3)


def raster(shape, xy, z, faces, uv, tex, team, shade, visible=None):
    h, w = shape
    points = xy[faces].astype("f")
    a, b, c = points.transpose(1, 0, 2)
    ab = b - a
    ac = c - a
    denom = ab[:, 0] * ac[:, 1] - ab[:, 1] * ac[:, 0]
    base = np.clip(np.floor(points.min(1)), 0, [w - 1, h - 1]).astype("i")
    span = np.clip(np.ceil(points.max(1)), 0, [w - 1, h - 1]).astype("i") - base + 1
    area = np.prod(span, axis=1, dtype="i")
    # Downward screen Y: counterclockwise front-facing triangles have negative area.
    # Match native back-face rejection so an inside-out panel cannot pass by paint.
    area[(denom >= -1e-4) | (area < 1)] = 0
    rgb = np.full((h * w, 3), (230, 226, 215), "B")
    depth = np.full(h * w, -np.inf, "f")
    for first in range(0, len(faces), 2200):
        idx = np.arange(first, min(first + 2200, len(faces)))
        f = np.repeat(idx, area[idx])
        if not len(f):
            continue
        at = np.arange(len(f), dtype="i") - np.repeat(np.cumsum(area[idx]) - area[idx], area[idx])
        x = base[f, 0] + at % span[f, 0]
        y = base[f, 1] + at // span[f, 0]
        u = x + 0.5 - a[f, 0]
        v = y + 0.5 - a[f, 1]
        s = (u * ac[f, 1] - v * ac[f, 0]) / denom[f]
        t = (ab[f, 0] * v - ab[f, 1] * u) / denom[f]
        mask = (s >= 0) & (t >= 0) & (s + t <= 1)
        k = (x + w * y)[mask]
        f = f[mask]
        s, t = s[mask], t[mask]
        bary = np.stack([1 - s - t, s, t], 1).astype("f")
        ids = faces[f]
        dst = (z[ids] * bary).sum(1)
        np.maximum.at(depth, k, dst)
        hit = dst >= depth[k] - 0.0000001
        k = k[hit]
        ids = ids[hit]
        b = bary[hit]
        if visible is not None:
            visible[k] = ids[:, 0]
        coords = np.einsum("ij,ijk->ik", b, uv[ids]) * tex.shape[0]
        ix, iy = np.clip(coords.astype("i"), 0, tex.shape[0] - 1).T
        col = tex[iy, ix].astype("f")[:, :3]
        col[team[ids[:, 0]]] *= [0.50, 0.795, 1.36]
        light = (shade[ids] * b).sum(1)
        rgb[k] = np.clip((col + 4) * light[:, None], 0, 255)
    return Image.fromarray(rgb.reshape(h, w, 3))


def review(tag, stage, meta, positions):
    key = uid(tag)
    tri = list(meshes((stage / "issued" / "desktop" / (key + ".glb")).read_bytes()))
    rig = low(tag)
    with np.load(stage / (rig + ".npz")) as src:
        uv = src["uv"]
        groups = src["groups"]
    with np.load(stage / (rig + "Map.npz")) as masks:
        team = masks["team"].astype(bool)
    tex = np.asarray(Image.open(stage / (rig + "-color.png")).convert("RGB"))
    clips = {c["name"]: c for c in meta["clips"]}
    shots = [
        ("idle", 0, -24, 0),
        ("walk", 0.22, 66, 0),
        ("run", 0.65, -72, 0),
        ("attack", 0.3, -40, 0),
        ("attack", 0.548, -63, 0),
        ("attack", 0.807, -48, 0),
    ]
    if tag in mounted:
        shots += [("charge", 0.38, -42, 0), ("recoil", 0.49, 23, 0)]
    else:
        shots += [("attack", 0.55, 35, 0), ("idle", 0, 152, 0)]
    shots += [("death", 0.58, 33, 0), ("idle", 0, -24, 1), ("idle", 0, -24, 2), ("idle", 0, -24, 3)]
    page = Image.new("RGB", (4 * 366, 3 * 398), "#d1c8b6")
    font = ImageFont.truetype("C:/Windows/Fonts/arial.ttf", 15)
    for i, (clip, t, theta, lod) in enumerate(shots):
        frame = clips[clip]["firstFrame"] + round(t * (clips[clip]["frameCount"] - 1))
        p = positions(frame)
        f = tri[lod]
        used = np.unique(f)
        theta = radians(theta)
        right = np.array([cos(theta), sin(theta), 0])
        view = np.array([sin(theta), -cos(theta), 0.105])
        view /= np.linalg.norm(view)
        screen = np.stack([right, np.cross(right, view)], axis=1)
        z = (p @ view).astype("f")
        points = p @ screen
        xy = points[used]
        if clip == "attack" and i in (4, 5):
            waist = p[
                np.char.startswith(groups, "M.Body") & (p[:, 2] > (1.74 if tag in mounted else 0.79))
            ]
            if len(waist):
                xy = waist @ screen
            else:
                hand = p[np.char.startswith(groups, "hand")]
                if len(hand):
                    xy = hand @ screen
            center = (xy.max(0) + xy.min(0)) * 0.5
            scale = min(320 / max(0.2, np.ptp(xy[:, 0])), 304 / max(0.26, np.ptp(xy[:, 1])), 304)
        else:
            center = (xy.max(0) + xy.min(0)) * 0.5
            scale = min(347 / np.ptp(xy[:, 0]), 343 / np.ptp(xy[:, 1]))
        pix = (points - center) * scale + [182, 187]
        a, b, c = p[f].transpose(1, 0, 2)
        normals = np.zeros_like(p)
        face = np.cross(b - a, c - a)
        for vertex in f.T:
            np.add.at(normals, vertex, face)
        normals /= np.maximum(1e-11, np.linalg.norm(normals, axis=1, keepdims=True))
        shade = (
            0.651
            + 0.472 * np.maximum(0, normals @ np.array([-0.48, -0.602, 0.625]))
            + 0.118 * abs(normals @ view)
        )
        tile = raster((369, 363), pix, z, f, uv, tex, team, shade)
        x, y = i % 4 * 366, i // 4 * 398
        page.paste(tile, (x, y))
        ImageDraw.Draw(page).text(
            (x + 11, y + 374),
            f"{tag.upper()}    /    {clip.upper()}   {frame:03d}                              L{lod}",
            fill="#362d27",
            font=font,
        )
    page.save(out / (tag + "Strip.jpg"), quality=93, subsampling=0)
