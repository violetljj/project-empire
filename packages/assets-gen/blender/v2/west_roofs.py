"""Closed straw and cleft-shingle roof coverings for the Aegis village."""

from math import hypot, sin

import bpy
import numpy as np

from foliage import image_texture
from mesh import UV_SURFACE, material, mesh


def golden_straw():
    name = "Weathered golden straw"
    if existing := bpy.data.materials.get(name):
        return existing
    straw = material("thatch_straw").copy()
    straw.name = name
    tree = straw.node_tree
    shader = tree.nodes.get("Principled BSDF")
    scan = shader.inputs["Base Color"].links[0].from_node
    width, height = scan.image.size
    pixels = np.empty((height, width, 4), np.float32)
    scan.image.pixels.foreach_get(pixels.ravel())
    tone = pixels[..., :3] @ np.array([.2126, .7152, .0722], np.float32)
    low, high = np.percentile(tone, [8, 96])
    fibers = np.clip((tone - low) / (high - low), 0, 1)[..., None]
    seed = np.array([.655, .402, .125], np.float32)
    straw_tip = np.array([.925, .744, .374], np.float32)
    pixels[..., :3] = seed + fibers * (straw_tip - seed)
    pixels[..., 3] = 1
    scan.image = image_texture("aegis_weathered_straw_diffuse", pixels)
    tree.nodes.get("Normal Map").inputs["Strength"].default_value = .24
    tree.links.new(scan.outputs["Color"], shader.inputs["Emission Color"])
    shader.inputs["Emission Strength"].default_value = .054
    return straw


def closed_cover(name, rows, thickness, surface, u_axis, v_profile, *, smooth=False):
    """Join a continuous top to its underside along all four exposed edges."""
    n, m = len(rows), len(rows[0])
    top = [point for row in rows for point in row]
    base = len(top)
    vertices = top + [(x, y, z - thickness) for x, y, z in top]
    slopes = [(i, i + 1, i + 1 + m, i + m) for i in range(base - m) if i % m != m - 1]
    edge = ([i for i in range(m)] + [i * m + m - 1 for i in range(1, n)]
            + [base - i for i in range(2, m + 1)] + [i * m for i in range(n - 2, 0, -1)])
    faces = slopes + [tuple(i + base for i in reversed(face)) for face in slopes]
    for a, b in zip(edge, edge[1:] + edge[:1], strict=True):
        faces.append((a, b, b + base, a + base))
    obj = mesh(name, vertices, faces, surface)
    uv = obj.data.uv_layers[UV_SURFACE]
    for face in obj.data.polygons:
        if face.index >= len(slopes):
            break
        face.use_smooth = smooth
        for loop in face.loop_indices:
            vertex = obj.data.loops[loop].vertex_index
            px, py, _ = top[vertex]
            uv.data[loop].uv = (px * u_axis[0] + py * u_axis[1], v_profile[vertex // m])
    return obj


def thatched_gable(x, y, eaves, width, depth, rise):
    """Rounded ridge and layered straw ends follow one continuous cross-section."""
    profile = (
        (-1, -.040), (-.980, .022), (-.912, .105), (-.70, .330), (-.37, .666),
        (-.14, .897), (-.075, 1.003), (0, 1.044),
        (.075, 1.003), (.14, .897), (.37, .666), (.70, .330), (.912, .105), (.980, .022), (1, -.040),
    )
    rows = []
    for cross, lift in profile:
        lip = abs(cross)**2
        row = []
        for c in range(13):
            grain = sin(c * 1.69 + cross * 3.6) * .010 + sin(c * .64 + cross * 6) * .012
            ripple = sin(c * 2.4 + cross) * lip
            row.append((x + (width / 2 + .010 * ripple) * cross,
                        y + (c / 12 - .5) * depth, eaves + .056 + rise * lift + grain))
        rows.append(row)
    distance = [0.0]
    for (a, h), (b, k) in zip(profile, profile[1:]):
        distance.append(distance[-1] + hypot((b - a) * width / 2, (k - h) * rise))
    total = distance[-1]
    uv_slope = [min(run, total - run) for run in distance]
    return closed_cover("Reed bundles from rolled ridge to rounded skirt", rows, .095,
                        golden_straw(), (0, 1), uv_slope, smooth=True)


def shingle_slope(start, end, width, *, courses):
    """Lapped cleft shingles run crosswise over continuous timber decking."""
    x, y, z = start
    dx, dy, dz = [b - a for a, b in zip(start, end, strict=True)]
    run = hypot(dx, dy)
    across_x, across_y = -dy / run, dx / run
    steps = [(0, 0)]
    for course in range(1, courses + 1):
        edge = course / courses
        steps.append((edge - .013, .010))
        steps.append((edge, .032 if course < courses else .019))
    rows = [
        [(x + t * dx + across_x * u, y + t * dy + across_y * u, z + t * dz + lip) for u in (-width / 2, width / 2)]
        for t, lip in steps
    ]
    return closed_cover("Cleft shingle courses over closed sheathing", rows, .072, "wood_shingles",
                        (across_x, across_y), [t * hypot(run, dz) for t, _ in steps])
