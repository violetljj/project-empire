"""Packed glaze laid out in bind space. Cloth and hair never sample this material."""

import bpy
import numpy as np

W, H = 1000, 1250
DPM = 5


def smooth(t):
    t = np.clip(t, 0, 1)
    return t * t * (3.0 - 2.0 * t)


def granulate(rng, n):
    coarse = rng.uniform(-1.0, 1.0, (n + 1, n + 1)).astype("f")
    x = np.arange(W, dtype="f") * n / W
    z = np.arange(H, dtype="f") * n / H
    i, j = x.astype(int), z.astype(int)
    u = smooth(x - i).astype("f")
    v = smooth(z - j).astype("f")[:, None]
    c = coarse[:, i] * (1 - u) + coarse[:, i + 1] * u
    return c[j] * (1 - v) + c[j + 1] * v


def map_face(female, lip, nose, iris):
    rng = np.random.default_rng(4334 if female else 776)
    x = np.arange(W, dtype="f")[None, :] / DPM - 100
    z = np.arange(H, dtype="f")[:, None] / DPM - 135
    a = abs(x)
    canvas = np.ones((H, W, 3), dtype="f") * 0.79

    def spot(cx, cz, wx, wz):
        return np.exp(-(((a - cx) / wx) ** 2 + ((z - cz) / wz) ** 2))

    def tone(brush, color):
        canvas[:] += brush[..., None] * np.array(color, dtype="f")

    tooth = granulate(rng, 183)
    fleck = granulate(rng, 72)
    cloud = granulate(rng, 30)
    mottling = granulate(rng, 14)
    edge = granulate(rng, 8)
    warm = cloud * 0.31 + tooth * 0.23 + mottling * 0.29 + edge * 0.22
    tone(warm, (0.124, 0.101, 0.084))
    tone(fleck, (0.040, 0.036, 0.020))
    tone(tooth, (0.036, 0.034, 0.032))
    tone(spot(iris, 0, 20, 10), (-0.31, -0.34, -0.34))
    tone(spot(43, -27, 27, 19) * (0.82 + warm * 0.28), (0.037, -0.104, -0.085))
    tone(spot(9, nose + 9, 14, 15), (0.072, -0.087, -0.076))

    # Break light at the orbit and the cheekbone. Folds are tapered line pairs.
    def dry(arc, w, bound, amt):
        crease = arc + 0.21 * tooth + 0.26 * cloud
        a0 = bound * np.exp(-(((z - crease) / w) ** 2))
        a1 = bound * np.exp(-(((z - crease + w * 1.54) / (w * 1.3)) ** 2))
        tone((a0 - a1 * 0.47) * amt, (-0.39, -0.46, -0.43))

    d = a - iris
    dry(-11 + 0.022 * d * d + 0.07 * d, 1.08, spot(iris - 1, -9, 14, 7), 0.42 if female else 0.76)
    dry(8.7 - 0.016 * d * d + 0.093 * d, 0.77, spot(iris, 7, 14, 6), 0.69)
    dry(10.55 - 0.014 * d * d + 0.09 * d, 0.52, spot(iris + 2, 8, 12, 6), 0.24)
    dry(-16 + 0.021 * d * d, 0.6, spot(iris, -15, 10, 5), 0.18 if female else 0.32)
    for i in range(3):
        dry(
            -1 - i * 2.25 + (0.21 - i * 0.24) * (a - 46),
            0.49,
            spot(51, -2 - i * 2, 6.5, 5),
            0.18 if female else 0.36,
        )
    dry(42 - 0.003 * a * a - 0.87 * np.sin(0.24 * x), 0.62, spot(0, 42, 33, 8), 0.10 if female else 0.31)
    dry(34 - 0.002 * a * a + 0.50 * np.sin(0.37 * x), 0.71, spot(0, 34, 29, 9), 0.11 if female else 0.27)
    frown = spot(6 + 0.20 * (z - 19), 19, 1.45, 10)
    tone(frown, (-0.086, -0.104, -0.10) if female else (-0.212, -0.226, -0.213))
    wing = spot(12, nose - 6, 4.35, 2.08)
    tone(wing, (-0.54, -0.62, -0.56))
    naso = spot(14 + 13 * smooth((nose - z + 6) / 34), lip + 13, 1.66, 14)
    tone(naso, (-0.078, -0.092, -0.080) if female else (-0.166, -0.19, -0.167))
    seam = lip + 0.0017 * a * a + 0.68 * np.exp(-(((a - 6) / 3.9) ** 2))
    tone(spot(0, seam, 21, 6), (0.042, -0.199, -0.156))
    dry(seam, 0.64, spot(0, lip, 22, 6), 0.71)
    tone(spot(1, lip - 4, 11, 2.6) * (0.55 + tooth * 0.35), (0.24, 0.117, 0.071))
    tone(spot(0, lip - 13, 15, 3.5), (-0.16, -0.18, -0.165))
    # Sun flecks fade towards the ears. Men get separate short whiskers, not a wash.
    freckles = spot(39, -26, 26, 13) + 0.46 * spot(0, nose + 14, 10, 10)

    def dots(weight, number, whisker):
        rows = rng.integers(3, H - 5, number)
        cols = rng.integers(4, W - 4, number)
        val = weight[rows, cols] * rng.uniform(0.1, 1, number)
        keep = val > 0.02
        rows, cols, val = rows[keep], cols[keep], val[keep]
        radius = rng.uniform(0.48, 1.5, len(val)) if not whisker else rng.uniform(0.48, 0.79, len(val))
        for dy in range(-3, 4):
            for dx in range(-3, 4):
                px = dx - (dy * 0.3 * np.sign(cols - W / 2) if whisker else 0)
                py = dy * (0.43 if whisker else 1.0)
                k = np.exp(-(px * px + py * py) / (radius**2))
                canvas[rows + dy, cols + dx, :] *= (1.0 - val * k * 0.81)[:, None]

    dots(freckles, 28000 if female else 15000, False)
    if not female:
        beard = smooth((lip - 7 - z + 0.46 * a) / 12) * smooth((69 - a) / 14)
        beard += 0.93 * spot(14, lip + 10, 12, 4.3) + 0.50 * spot(59, lip + 25, 11, 30)
        beard *= 1.0 - spot(0, lip, 26, 10)
        tone(beard * (0.89 + 0.24 * fleck), (-0.198, -0.175, -0.141))
        dots(np.clip(beard * 1.6, 0, 1), 145000, True)
    return np.clip(canvas, 0.045, 1.0)


def shade(body, female):
    mesh = body.data
    p = np.array([v.co[:] for v in mesh.vertices])
    eye = (p[6785] + p[13370]) * 0.5
    texture = map_face(female, (p[494, 2] - eye[2]) * 1000, (p[297, 2] - eye[2]) * 1000, eye[0] * 1000)
    texture = 0.79 + (texture - 0.79) * (0.67 if female else 0.84)
    side = smooth((-p[:, 1] - 0.054) / 0.047) * smooth((0.081 - abs(p[:, 0])) / 0.028)
    mask = side * smooth((p[:, 2] - eye[2] + 0.137) / 0.03) * smooth((0.119 + eye[2] - p[:, 2]) / 0.034)
    uv = np.column_stack((0.50 + 5 * p[:, 0], 0.54 + 4 * (p[:, 2] - eye[2])))
    loops = np.empty(len(mesh.loops), dtype="i")
    mesh.loops.foreach_get("vertex_index", loops)
    layer = mesh.uv_layers.new(name="Portrait")
    layer.data.foreach_set("uv", uv[loops].astype("f").ravel())
    mesh.uv_layers.active_index = 0
    i, j = np.clip((uv * np.array([W, H])).astype(int), 0, [W - 1, H - 1]).T
    # Low-frequency accents for the untextured offline inspector.
    attr = mesh.color_attributes["Glaze"]
    vertex = np.empty((len(p), 4), "f")
    attr.data.foreach_get("color", vertex.ravel())
    vertex[:, :3] *= 1.0 + mask[:, None] * (texture[j, i, :] / 0.79 - 1.0) * 0.42
    attr.data.foreach_set("color", vertex.ravel())
    image = bpy.data.images.new("Patina / skin", W, H, alpha=False)
    image.colorspace_settings.name = "Non-Color"
    image.pixels.foreach_set(np.dstack((texture, np.ones((H, W), "f"))).ravel())
    image.pack()
    matte = mesh.attributes.new(name="Portrait factor", type="FLOAT", domain="POINT")
    matte.data.foreach_set("value", mask.astype("f"))
    tree = mesh.materials[0].node_tree

    def node(kind, x, y):
        n = tree.nodes.new("ShaderNode" + kind)
        n.location = (x, y)
        return n

    link = tree.links.new
    bs = tree.nodes["Principled BSDF"]
    bs.inputs["Roughness"].default_value = 0.515
    bs.inputs["Specular IOR Level"].default_value = 0.32
    bs.inputs["Subsurface Weight"].default_value = 0.055
    bs.inputs["Subsurface Scale"].default_value = 0.0025
    old = bs.inputs["Base Color"].links[0].from_node
    old.location = (-1270, 680)
    coord = node("UVMap", -1470, 370)
    coord.uv_map = layer.name
    tex = node("TexImage", -1240, 370)
    tex.image = image
    link(coord.outputs[0], tex.inputs[0])
    fac = node("Attribute", -900, 750)
    fac.attribute_name = matte.name
    compensate = node("VectorMath", -890, 310)
    compensate.operation = "SCALE"
    compensate.inputs["Scale"].default_value = 1.2658
    link(tex.outputs[0], compensate.inputs[0])
    mix = node("MixRGB", -625, 570)
    mix.blend_type = "MULTIPLY"
    link(fac.outputs["Fac"], mix.inputs[0])
    link(old.outputs[0], mix.inputs[1])
    link(compensate.outputs[0], mix.inputs[2])
    noise = next(n for n in tree.nodes if n.type == "TEX_NOISE")
    noise.inputs["Scale"].default_value = 927
    noise.inputs["Detail"].default_value = 2.4
    grain = node("MixRGB", -300, 430)
    grain.blend_type = "OVERLAY"
    grain.inputs[0].default_value = 0.29
    link(mix.outputs[0], grain.inputs[1])
    link(noise.outputs[0], grain.inputs[2])
    link(grain.outputs[0], bs.inputs["Base Color"])
    bump = next(n for n in tree.nodes if n.type == "BUMP")
    bump.inputs["Distance"].default_value = 0.0006
    bump.inputs["Strength"].default_value = 0.265
