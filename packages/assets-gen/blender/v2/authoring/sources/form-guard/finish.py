"""Bind-space dye, tooled hide and staggered mail relief, sampled before UV padding."""

import numpy as np
from scipy.ndimage import map_coordinates


def mottling(points, seed):
    # Three-dimensional noise stays continuous across atlas charts.
    rng = np.random.default_rng(seed)
    cells = rng.standard_normal((43, 43, 43)).astype("f")

    def layer(scale):
        return map_coordinates(cells, points.T * scale, order=1, mode="grid-wrap")

    return 0.063 * layer(31) + 0.074 * layer(91) + 0.053 * layer(225)


def links(pos, axis, high, tex, hem):
    # 4-in-1 links on the coif project to only a few pixels even at close
    # range. Filter their openings into bands instead of isolated hot dots.
    x, y, z = pos.T
    u = np.arctan2(x, -(y + 0.03)) * (59 if hem else 32) / np.pi
    v = (z if hem else z + 0.33 * np.hypot(x, y + 0.03)) / 0.0105
    row = np.rint(v)
    h = (u + 0.5 * row + 0.5) % 1 - 0.5
    w = v - row + 0.27 * h * (1 - 2 * (row % 2))
    radius = np.hypot(h * 1.95, w * 2.1)
    band = np.exp(-(((radius - 0.70) / 0.27) ** 2))
    reflection = band * (0.42 + 0.58 * np.clip(0.54 - 1.6 * w, 0.0, 1.0))
    tex[:, :3] = np.array([0.012, 0.011, 0.013]) + reflection[:, None] * [
        0.108,
        0.110,
        0.129,
    ]
    tex[:, 3] = 0.61 - 0.15 * reflection
    tex[:, 4] = 0.12 + 0.20 * reflection
    normal = axis + 0.18 * high
    slope = (radius - 0.70) * band
    normal[:, 2] += 4.7 * slope * w
    normal[:, 0] -= 4.2 * slope * h * axis[:, 1]
    normal[:, 1] += 4.2 * slope * h * axis[:, 0]
    return normal / np.maximum(1e-7, np.linalg.norm(normal, axis=1, keepdims=True))


def finish(files, srcid, paint, q, normal, high, tint, applique, ambient, role):
    rgb = paint[:, :3]
    grain = mottling(q, 2702)
    rigid = paint[:, 4] > 0.58
    # Differentiate gilt edges from dark polished iron; the metal lobe
    # receives reflected daylight in addition to the PBR direct highlight.
    iron = rigid & (rgb[:, 0] < 1.38 * rgb[:, 2])
    rgb[iron] *= [0.235, 0.248, 0.277]
    rgb[rigid & ~iron] *= [0.73, 0.51, 0.28]
    paint[iron, 3] = np.clip(paint[iron, 3], 0.33, 0.39)
    # Seat cloth stores density, *not* a baked player colour. Keep broad
    # light variation from the cut as well as the short pile.
    x, y, z = q[tint].T
    pleat = np.sin(107 * x + 8 * z + 21 * y + 0.8 * np.cos(15 * z - 6 * x)) * 0.072
    rgb[tint] = np.array([0.083, 0.093, 0.107]) * (1 + pleat[:, None])
    paint[tint, 3:] = [0.78, 0]
    rgb[applique] = [0.84, 0.73, 0.53]
    for i, (name, _, _) in enumerate(files):
        ix = srcid == i
        if not ix.any():
            continue
        if "Parted tabard" in name:
            rgb[ix & ~tint] = [0.62, 0.33, 0.072]
        elif "padded arming" in name or ("Undercoat" in name and role == "Spear"):
            tex = paint[ix]
            high[ix] = links(q[ix], normal[ix], high[ix], tex, "Undercoat" in name)
            paint[ix] = tex
        elif name.endswith(".Body"):
            grain[ix] *= 0.28
            rgb[ix] *= [0.84, 0.76, 0.76]
            if role == "Spear":
                # Stubble has a solid undertone, including the gaps between strands.
                x, y, z = q[ix].T
                shade = np.clip((1.616 - z + 0.13 * np.abs(x)) * 64, 0, 1) * np.clip(
                    (-y - 0.061) * 27, 0, 1
                )
                rgb[ix] *= 1 - 0.31 * shade[:, None]
        elif name == "Brow":
            rgb[ix] = [0.045, 0.015, 0.008]
            high[ix] = normal[ix]
        elif "Chestnut" in name:
            rgb[ix] *= [0.44, 0.37, 0.34]
        elif (
            "diamond gambeson" in name
            or "boot" in name
            or "shoe" in name
            or "bracer" in name
        ):
            rgb[ix & ~rigid] *= 0.50
            grain[ix] *= 1.38
        elif "Breeches" in name:
            rgb[ix] *= 0.64
    crease = 0.61 + 0.39 * np.clip((normal * high).sum(axis=1), 0, 1)
    detail = (1 + np.clip(grain, -0.32, 0.32)) * crease * (0.24 + 0.76 * ambient)
    rgb *= detail[:, None]
