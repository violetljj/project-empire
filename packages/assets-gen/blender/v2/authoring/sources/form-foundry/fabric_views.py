"""Decoded triangles in the native clockwise/downwards-screen convention; inspect both sides."""

from math import cos, radians, sin

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from strip import meshes, raster


def sheet(stage, tag, role, raw, p, select, target, mark=None):
    with np.load(stage / (role + ".npz")) as mesh:
        uv = mesh["uv"]
    with np.load(stage / (role + "Map.npz")) as mask:
        team = mask["team"].astype(bool)
    texture = np.asarray(Image.open(stage / (role + "-color.png")).convert("RGB"))
    lo, hi = p[select].min(0), p[select].max(0)
    center = (hi + lo) / 2
    # Fitted heading follows the actual sheet orientation at idle, then 38° depression.
    _, _, vt = np.linalg.svd(p[select] - p[select].mean(0), full_matrices=False)
    heading = vt[-1]
    heading[2] = 0
    heading /= np.linalg.norm(heading)
    width = 287
    page = Image.new("RGB", (4 * width, 2 * width), "#22221e")
    font = ImageFont.truetype("C:/Windows/Fonts/arial.ttf", 15)
    draw = ImageDraw.Draw(page)
    painted = [[], []]
    for row, sign in enumerate([1, -1]):
        view = sign * heading * cos(radians(38)) + np.array([0, 0, sin(radians(38))])
        right = sign * np.cross([0.0, 0.0, 1.0], heading)
        screen = np.stack([right, np.cross(right, view)], axis=1)
        local = (p - center) @ screen
        pix = local * min(118 / np.abs(local[select]).max(), 760) + [142, 132]
        z = (p @ view).astype("f")
        for i, f in enumerate(meshes(raw)):
            a, b, c = p[f].transpose(1, 0, 2)
            normals = np.zeros_like(p)
            face = np.cross(b - a, c - a)
            for vertex in f.T:
                np.add.at(normals, vertex, face)
            normals /= np.maximum(1e-11, np.linalg.norm(normals, axis=1, keepdims=True))
            shade = 0.739 + 0.368 * np.maximum(0, normals @ view)
            owner = np.full((width - 22) * (width - 2), -1, "i") if mark is not None else None
            im = raster((width - 22, width - 2), pix, z, f, uv, texture, team, shade, owner)
            if owner is not None:
                painted[row].append(int(mark[owner[owner >= 0]].sum()))
            page.paste(im, (i * width, row * width))
            draw.text(
                (i * width + 4, row * width + width - 20),
                f"{tag}    {row + 1} / LOD {i}     38°    CULL",
                fill="#e7ddba",
                font=font,
            )
    page.save(target, quality=93, subsampling=0)
    if mark is not None:
        print("PAINTED", tag, painted, flush=True)
        for side in painted:
            assert side[0] > 500 and min(side) > 0.76 * side[0], painted
        return {"visibleCrossPixels38Deg": painted}
    return {}
