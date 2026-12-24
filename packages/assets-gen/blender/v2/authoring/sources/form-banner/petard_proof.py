"""CPU contact sheet from the decoded VAT and atlas; not an in-game screenshot."""

import sys
from pathlib import Path

import numpy as np
from embreex.mesh_construction import TriangleMesh
from embreex.rtcore_scene import EmbreeScene
from PIL import Image, ImageDraw

d = Path(sys.argv[1])
mesh = np.load(d / "Petard.npz")
tri = mesh["f"]
uv = mesh["uv"]
team = np.load(d / "PetardMap.npz")["team"]
q = np.load(d / "decoded.npy", mmap_mode="r")
atlas = np.asarray(Image.open(d / "Petard-color.png"))
canvas = Image.new("RGB", (1320, 1032), "#ebe4d7")
draw = ImageDraw.Draw(canvas)


def render(frame, yaw, triangles):
    a = np.radians(yaw)
    front = np.array([np.sin(a), -np.cos(a), 0.11])
    right = np.array([np.cos(a), np.sin(a), 0.0])
    up = np.cross(front, right)
    y, x = np.indices((620, 640))
    direction = (
        np.array([0, 0.286, 0.827]) if frame > 200 else np.array([0, -0.08, 0.927])
    )
    ray = (
        direction
        + front * 3
        + ((x.ravel() - 320) / 306)[:, None] * right
        - ((y.ravel() - 310) / 306)[:, None] * up
    )
    scene = EmbreeScene()
    _geom = TriangleMesh(scene, q[frame].copy(), triangles)
    r = scene.run(ray.astype("f"), np.tile(-front, (len(ray), 1)).astype("f"), output=1)
    ok = r["primID"] >= 0
    ids = triangles[r["primID"][ok]]
    u, v = r["u"][ok], r["v"][ok]
    coords = np.einsum("nij,ni->nj", uv[ids], np.column_stack((1 - u - v, u, v)))
    tx, ty = np.clip((coords * atlas.shape[0]).astype(int), 0, atlas.shape[0] - 1).T
    color = atlas[ty, tx, :3].astype("f")
    color[team[ids[:, 0]].astype(bool)] *= [0.61, 1.17, 2.05]
    normal = r["Ng"][ok]
    norm = np.linalg.norm(normal, axis=1)
    light = (normal @ (0.35 * front - 0.4 * right + 0.78 * up)) / np.maximum(1e-8, norm)
    rgb = np.full((len(ray), 3), [235, 228, 215], "B")
    rgb[ok] = np.clip(color * (0.75 + 0.66 * np.abs(light[:, None])), 0, 255)
    return Image.fromarray(rgb.reshape(620, 640, 3)).resize(
        (320, 310), Image.Resampling.LANCZOS
    )


for i, (key, frame, yaw) in enumerate(
    [
        ("IDLE", 1, -25),
        ("WALK", 102, -82),
        ("RUN", 118, -82),
        ("BACK", 20, 140),
        ("BRACE", 140, -70),
        ("DRIVE", 151, -70),
        ("CATCH", 155, -70),
        ("SETTLE", 164, -70),
        ("FALL", 193, -88),
        ("GROUND", 214, -86),
        ("LOD 2", 151, -25),
        ("LOD 3", 151, -25),
    ]
):
    tx, ty = 5 + 330 * (i % 4), 10 + 344 * (i // 4)
    faces = (
        tri
        if i < 10
        else np.load(d / "PetardRanks.npz")["lod" + key[-1]].reshape(-1, 3).astype("i")
    )
    canvas.paste(render(frame, yaw, faces), (tx, ty))
    draw.text((tx + 35, ty + 310), f"{key}     /     {frame:03d}", fill="#4c2c22")
canvas.save(d / "PetardMotion.png")
