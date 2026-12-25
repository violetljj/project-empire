"""One 2K sheet for the train. Cut timber, chase steel, braid hemp and weave the pennons."""

import io

import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter

TAU = 2 * np.pi


def relief(x, w=0.02):
    a = np.maximum(0, 1 - np.abs(x) / w)
    return a * a * (3 - 2 * a)


def seal(x, y, nation):
    # Eight heraldic dies used on cartouche, cloth and armour.
    x, y = (x - 0.5) * 2, (y - 0.5) * 1.3
    r, a = np.hypot(x, y), np.arctan2(y, x)
    X, Y = np.abs(x), np.abs(y)
    star = lambda n, k: r < 0.375 * (1 + k * np.cos(n * a))
    if nation == 0:
        glyph = (np.minimum(X, Y) < 0.067 + 0.48 * np.maximum(X, Y) ** 2) & (np.maximum(X, Y) < 0.43)
    elif nation == 1:
        glyph = (abs(y + 0.34 - 0.86 * X) < 0.081) & (X < 0.43) | (
            (abs(y - 0.015 - 0.85 * X) < 0.065) & (X < 0.29)
        )
    elif nation == 2:
        glyph = (X + Y < 0.51) & (np.minimum(X, Y) < 0.052) | ((X + Y < 0.43) & (X + Y > 0.29))
    elif nation == 3:
        glyph = ((r < 0.435) & (np.hypot(x - 0.166, y + 0.052) > 0.35)) | (abs(x - 0.29) + Y < 0.135)
    elif nation == 4:
        glyph = ((np.abs(Y - 1.3 * X) < 0.096) & (X < 0.3)) | ((X < 0.04) & (Y < 0.46))
    elif nation == 5:
        glyph = (star(10, 0.24) & (r > 0.23)) | (r < 0.14)
    elif nation == 6:
        glyph = (np.abs(np.hypot(X - 0.181, Y - 0.181) - 0.166) < 0.055) | (r < 0.085)
    else:
        glyph = (star(8, 0.18) & (r > 0.221)) | (np.maximum(X, Y) < 0.111)
    edge = (Y > 0.535) | (X > 0.935)
    braid = (Y > 0.454) & (np.abs(Y - 0.492 - 0.032 * np.cos(40 * x)) < 0.014)
    ink = np.where(glyph | edge | braid, 0.94, 0.23)
    return gaussian_filter(ink, 0.85)


def panel(k, w, h, rng):
    y, x = np.mgrid[0:h, 0:w].astype("f")
    x, y = (x - 14) / (w - 28), (y - 14) / (h - 28)

    def field(fx, fy):
        im = Image.fromarray(rng.standard_normal((fy, fx)).astype("f"))
        return np.asarray(im.resize((w, h), Image.Resampling.BICUBIC))

    def relief_colour(rgb, light):
        return np.array(rgb, dtype="f") * light[..., None]

    metal = 0.0
    wear = field(30, 15)
    dust = field(130, 65)
    if k < 4:
        # A knot deflects the growth rings and has its own darker heartwood.
        cx, cy = [(0.26, 0.32), (0.62, 0.66), (0.74, 0.29), (0.36, 0.7)][k]
        r = np.hypot(8 * (x - cx), 5 * (y - cy))
        arc = y + 0.01 * field(6, 8) + 0.007 * field(3, 3) + 0.59 * (y - cy) * np.exp(-r * r)
        phase = TAU * arc * 34 + field(8, 30)
        grain = 0.44 * np.cos(phase) + 0.46 * np.sin(2 * phase) + 0.63 * field(18, 252)
        heart = np.exp(-3 * r * r) * (0.4 + 0.155 * np.cos(36 * r))
        check = np.clip(field(13, 206) - 1.1, 0, 1) * relief(np.sin(phase * 0.34), 0.66)
        height = 0.34 * grain + 0.11 * field(54, 220) - check - 0.9 * heart
        base = [(162, 100, 54), (197, 144, 81), (160, 62, 33), (91, 61, 44)][k]
        rgb = relief_colour(base, 1 + 0.104 * grain + 0.064 * wear + 0.042 * dust - heart - 0.27 * check)
        rough = 177 + 13 * grain + 23 * check
    elif k in (4, 5, 6, 7, 12, 13):
        base = {
            4: (53, 58, 66),
            5: (126, 136, 143),
            6: (203, 141, 59),
            7: (133, 87, 42),
            12: (27, 23, 24),
            13: (98, 112, 117),
        }[k]
        hammered = field(52, 28)
        pits = np.clip(field(88, 55) - 1.46, 0, 1)
        bloom = np.clip(0.8 * field(9, 6) + 0.46 * wear + 0.27 * dust - 0.45, 0, 1)
        scratch = np.maximum(0, field(7, 180) - 1.63)
        motif = np.zeros_like(x)
        if k == 13:
            motif = (
                relief(abs(y - 0.5) - 0.367, 0.038)
                + relief(abs(y - 0.5) - 0.305, 0.011)
                + relief(np.abs(np.sin(TAU * x * 6)) * 0.22 - abs(y - 0.5), 0.024)
            )
        height = 0.17 * hammered - 0.7 * pits + 0.22 * bloom - 0.53 * scratch + 1.6 * motif
        metal = np.clip(210 - 122 * bloom - 65 * pits + 36 * motif, 25, 248)
        rgb = relief_colour(
            base, 1 + 0.073 * hammered + 0.047 * dust + 0.08 * wear - 0.24 * pits + 0.24 * scratch
        )
        patina = (63, 121, 98) if k in (6, 7) else (113, 61, 31)
        rgb = rgb * (1 - 0.48 * bloom[..., None]) + relief_colour(patina, 0.48 * bloom)
        rgb += relief_colour((102, 61, 12), motif)
        rough = 104 + 13 * hammered + 64 * bloom - 32 * scratch - 23 * motif
    elif k == 8:
        strands = np.cos(TAU * (12 * x - 17 * y + 0.09 * field(6, 6)))
        hairs = np.cos(TAU * (24 * x - 82 * y + 0.12 * field(21, 21)))
        height = strands + 0.38 * hairs
        rgb = relief_colour((201, 163, 105), 1 + 0.19 * strands + 0.092 * hairs + 0.062 * wear)
        rough = 205
    elif k == 9:
        height = 0.6 * field(22, 17) + 0.5 * field(85, 60) + 0.22 * dust
        rgb = relief_colour((110, 56, 31), 1 + 0.091 * height + 0.046 * wear)
        rough = 161 + height * 25
    elif k == 10:
        height = field(18, 12) + 0.72 * field(96, 48)
        rgb = relief_colour((106, 100, 88), 1 + 0.17 * height + 0.13 * wear)
        rough = 208
    else:
        stitch = np.cos(289 * x) * np.cos(174 * y)
        ink = seal(x, y, k - 15) if k >= 15 else 0
        height = 0.28 * stitch + 0.14 * dust + 0.7 * ink
        rgb = relief_colour(
            (232, 218, 181) if k == 11 else (245, 244, 234),
            (0.49 + 0.54 * ink if k >= 15 else 0.96) + 0.043 * wear + 0.042 * stitch + 0.025 * dust,
        )
        rough = 187 + 16 * stitch
    dy, dx = np.gradient(gaussian_filter(height, 0.71))
    n = np.stack([-dx, dy, np.ones_like(dx)], axis=2)
    n /= np.linalg.norm(n, axis=2, keepdims=True)
    orm = np.full_like(rgb, 255)
    orm[:, :, 1] = rough
    orm[:, :, 2] = metal
    return [np.clip(np.rint(a), 0, 255).astype("uint8") for a in (rgb, n * 127 + 128, orm)]


def maps():
    rng = np.random.default_rng(1840)
    pages = [np.full((2048, 2048, 3), 128, dtype="uint8") for _ in range(3)]
    for k in range(23):
        if k < 4:
            x, y, w, h = k % 2 * 1024, k // 2 * 384, 1024, 384
        elif k < 15:
            x, y, w, h = k % 4 * 512, 768 + (k - 4) // 4 * 256, 512, 256
        else:
            x, y, w, h = (k - 15) % 4 * 512, 1536 + (k - 15) // 4 * 256, 512, 256
        for dest, patch in zip(pages, panel(k, w, h, rng)):
            dest[y : y + h, x : x + w] = patch
    # UV1 samples a per-vertex occlusion transfer curve, not the repeating dye atlas.
    pages.append(np.tile(np.arange(256, dtype="uint8"), (16, 1)))
    for page in pages:
        result = io.BytesIO()
        Image.fromarray(page).save(result, "PNG", compress_level=6)
        yield result.getvalue()
