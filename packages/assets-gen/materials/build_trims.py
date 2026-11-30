"""Build civilization trim atlases from prepared CC0 scans and Blender sculpt bakes."""

import argparse
import json

import numpy as np
from PIL import Image, ImageFilter

from prepare import ROOT, SIZE, byte_map, color_grade, merge_relief, rgb_hex
from trim_civ_recipes import CIV_BANDS

BAND = 256
GUTTER = 16
FACE = BAND - 2 * GUTTER
RELIEF = json.loads((ROOT / "trim_relief.json").read_text(encoding="utf-8"))
BAKES = ROOT / "trims" / "bakes"
CORD_TINT = {
    "eave_lashed_rope": "#AE9065",
    "eave_rolled_felt": "#867157",
    "door_felt_strap": "#695141",
    "beam_larch_lashed": "#A18A6E",
}
U = (np.arange(SIZE, dtype=np.float32)[None, :] + 0.5) / SIZE
V = (np.arange(FACE, dtype=np.float32)[:, None] + 0.5) / FACE

# id, scan, repeats of the scan in U, height in tiles, design, optional color median
DESIGNS = {
    "west_europe": (
        ("eave_stone_dentil", "stone_ashlar", 1, 0.30, "dentil", None),
        ("eave_oak_rafters", "wood_old_planks", 1, 0.28, "rafters", None),
        ("door_arch_quoin", "stone_ashlar", 1, 0.34, "quoins", None),
        ("door_oak_threshold", "wood_old_planks", 1, 0.24, "pinned", None),
        ("window_lancet_moulding", "stone_ashlar", 1, 0.20, "bead", None),
        ("window_mullion", "stone_ashlar", 1, 0.24, "mullion", None),
        ("beam_oak_chamfer", "wood_old_planks", 1, 0.32, "beam", "#71604D"),
        ("carving_quatrefoil", "wood_old_planks", 1, 0.28, "quatrefoil", "#635040"),
    ),
    "steppe_nomad": (
        ("eave_lashed_rope", "wood_planed", 1, 0.23, "rope", "#896B4D"),
        ("eave_rolled_felt", "cloth_felt", 4, 0.24, "felt_roll", "#AAA18D"),
        ("door_stepped_lintel", "wood_planed", 1, 0.31, "cut_steps", "#886A4C"),
        ("door_felt_strap", "cloth_linen", 8, 0.24, "strap", "#9D896C"),
        ("window_lattice", "wood_planed", 1, 0.22, "lattice", "#906D4C"),
        ("beam_larch_lashed", "wood_planed", 1, 0.32, "tied_beam", "#806044"),
        ("woven_step_chevron", "cloth_wool", 8, 0.25, "weave_step", "#794638"),
        ("woven_diamond", "cloth_wool", 8, 0.23, "weave_diamond", "#377575"),
    ),
}


def position(count):
    return np.mod(U * count + 0.5, 1.0) - 0.5


def edge(distance, feather=0.015):
    t = np.clip(0.5 + distance / feather, 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def stripe(center, width):
    return edge(width * 0.5 - np.abs(V - center))


def ribs(a, b, width):
    return stripe(a, width) + stripe(b, width)


def studs(count, center, rx=0.09, ry=0.075):
    return edge(1.0 - (position(count) / rx) ** 2 - ((V - center) / ry) ** 2, 0.20)


def stepped(count, *, quantized=True):
    face = 1.0 - 2.0 * np.abs(position(count))
    if quantized:
        face = np.floor(face * 7.0) / 7.0
    return face


def west_profile(design):
    rim = ribs(0.10, 0.90, 0.10)
    rail = ribs(0.20, 0.80, 0.045)
    pigment = 0.0
    shade = "#625247"
    if design == "rafters":
        shape = edge(0.30 - np.abs(position(9)) - 0.18 * np.abs(V - 0.44), 0.06) * stripe(0.48, 0.60)
        height = 0.006 * rim + 0.013 * shape
        pigment = 0.17 * (1.0 - shape) * stripe(0.50, 0.52)
    elif design == "beam":
        height = 0.015 * np.clip(2.7 - 6.0 * np.abs(V - 0.5), 0.0, 1.0) + 0.003 * rail
    else:
        x = position(10)
        y = (V - 0.5) * 1.25
        lobe = np.minimum((np.abs(x) - 0.139) ** 2 + y * y, x * x + (np.abs(y) - 0.139) ** 2)
        ring = edge(0.154 - np.sqrt(lobe), 0.040) - edge(0.098 - np.sqrt(lobe), 0.042)
        height = 0.007 * rim + 0.005 * rail + 0.004 * ring
        pigment, shade = 0.62 * ring, "#9C7B59"
    return height, pigment, shade, 0.0


def steppe_profile(design):
    s = 17.0 * U
    lash = edge(0.11 - np.abs(np.mod(s + 0.45 * V, 1.0) - 0.5), 0.05)
    stitch = lash * ribs(0.18, 0.82, 0.13)
    rail = ribs(0.09, 0.91, 0.055)
    shade = "#D4BE95"
    if design == "cut_steps":
        shape = edge(0.055 - np.abs(V - (0.30 + 0.39 * stepped(9))), 0.031)
        height = 0.007 * rail + 0.005 * stripe(0.5, 0.67) - 0.006 * shape
        pigment, shade = 0.70 * shape, "#583F2D"
    elif design == "lattice":
        a = np.abs(np.mod(14.0 * U + V, 1.0) - 0.5)
        b = np.abs(np.mod(14.0 * U - V, 1.0) - 0.5)
        lattice = edge(0.088 - np.minimum(a, b), 0.040)
        height = 0.008 * lattice + 0.007 * rail
        pigment, shade = 0.46 * (1.0 - lattice) * stripe(0.5, 0.75), "#543A2A"
    else:
        if design == "weave_step":
            wave = stepped(11)
            motif = edge(0.060 - np.abs(V - (0.28 + 0.39 * wave)), 0.025)
        else:
            distance = (np.floor(np.abs(position(10)) * 16.0) / 16.0) * 2.35 + np.abs(V - 0.5)
            motif = edge(0.29 - distance, 0.019) - edge(0.18 - distance, 0.019)
            motif += studs(10, 0.5, 0.06, 0.058)
        height = 0.0018 * motif + 0.0028 * stitch + 0.0012 * rail
        pigment = 0.76 * motif + 0.61 * stitch + 0.60 * rail
    return height, pigment, shade, 0.0


def join_scan_edges(image, width=16):
    values = np.asarray(image, dtype=np.float32)
    left = values[:, :width].copy()
    right = values[:, -width:][:, ::-1].copy()
    phase = np.linspace(0.0, 1.0, width, dtype=np.float32)
    blend = (0.5 * (1 - phase * phase * (3 - 2 * phase)))[None, :, None]
    values[:, :width] = left * (1 - blend) + right * blend
    values[:, -width:] = (right * (1 - blend) + left * blend)[:, ::-1]
    return np.rint(values).astype(np.uint8)


def take_strip(source, image_name, repeats, meters_v, scan_v, index, *, stone_blank=False, loop_scan=False):
    with Image.open(ROOT / "shared" / source / f"{image_name}.png") as image:
        if stone_blank:
            # Low-frequency colour across a single large stone face. Joints come from the sculpt.
            face = image.crop((800, 470, 1430, 773)).resize((160, 80), Image.Resampling.LANCZOS)
            face = face.filter(ImageFilter.GaussianBlur(2.2)).resize((SIZE // 2, FACE), Image.Resampling.BICUBIC)
            patch = np.asarray(face)
            if image_name == "basecolor":
                center = np.median(patch, axis=(0, 1))
                patch = np.rint(center + 0.58 * (patch.astype(np.float32) - center)).astype(np.uint8)
            mirrored = patch[:, ::-1].copy()
            if image_name == "normal":
                mirrored[..., 0] = 255 - mirrored[..., 0]
            return np.concatenate((patch, mirrored), axis=1)
        extent = min(SIZE, round(SIZE * meters_v / scan_v))
        top = round((SIZE - extent) * (0.14 + 0.07 * index))
        crop = image.crop((0, top, SIZE, top + extent))
        stripe_image = crop.resize((SIZE // repeats, FACE), Image.Resampling.LANCZOS)
        surfaces = join_scan_edges(stripe_image) if loop_scan else np.asarray(stripe_image)
        mapped = np.tile(surfaces, (1, repeats, 1))
        if mapped.shape[1] != SIZE:
            mapped = np.array(Image.fromarray(mapped).resize((SIZE, FACE), Image.Resampling.BILINEAR))
        return mapped


def pad_edges(array):
    return np.pad(array, ((GUTTER, GUTTER), (0, 0), (0, 0)), mode="edge")


def bake_array(name, kind, atlas=None, index=0):
    with Image.open(BAKES / f"{atlas or name}.{kind}.png") as image:
        if atlas:
            if image.size != (SIZE, SIZE):
                raise ValueError(f"{atlas}: packed sculpt bake must match the atlas size")
            y = index * BAND + GUTTER
            image = image.crop((0, y, SIZE, y + FACE))
        if image.size != (SIZE, FACE):
            raise ValueError(f"{name}: bake must match the active area of the band")
        return np.asarray(image.convert("RGB"), dtype=np.float32) / 255.0


def mix_normals(geometry, grain, strength):
    shape = geometry * 2.0 - 1.0
    pores = grain.astype(np.float32) * (2.0 / 255.0) - 1.0
    pores[..., :2] *= strength
    pores /= np.maximum(1e-6, np.linalg.norm(pores, axis=-1, keepdims=True))
    shape[..., 2] += 1.0
    pores[..., :2] *= -1.0
    output = shape * (np.sum(shape * pores, axis=-1, keepdims=True) / np.maximum(0.06, shape[..., 2:])) - pores
    output /= np.maximum(1e-6, np.linalg.norm(output, axis=-1, keepdims=True))
    return byte_map(output * 0.5 + 0.5)


def apply_bake(name, base, normal, orm, height_m, *, stone_blank=False, atlas=None, index=0, accent=None):
    surface = bake_array(name, "surface", atlas, index)
    height, cord, iron = (surface[..., i] for i in range(3))
    ao = bake_array(name, "ao", atlas, index)[..., 0]
    rgb = base.astype(np.float32) / 255.0
    grain = 0.74 + 0.40 * rgb.mean(axis=-1)
    tint = accent or CORD_TINT.get(name)
    if tint:
        alpha = cord[..., None] * .83
        rgb = rgb * (1.0 - alpha) + rgb_hex(tint) * grain[..., None] * alpha
    iron_alpha = iron[..., None] * .95
    rgb = rgb * (1.0 - iron_alpha) + rgb_hex("#77716B") * iron_alpha
    data = orm.astype(np.float32) / 255.0
    data[..., 0] = (.10 + .90 * ao**1.65) * (.90 + .10 * data[..., 0])
    data[..., 1] = data[..., 1] * (1.0 - iron) + .55 * iron
    data[..., 2] = np.maximum(data[..., 2], .88 * iron)
    rgba = (
        Image.fromarray(pad_edges(byte_map(rgb))),
        Image.fromarray(pad_edges(mix_normals(bake_array(name, "normal", atlas, index), normal, .13 if stone_blank else .25))),
        Image.fromarray(pad_edges(byte_map(data))),
    )
    height_band = Image.fromarray(byte_map(np.pad(height, ((GUTTER, GUTTER), (0, 0)), mode="edge")))
    info = {"geometry": "selected_to_active", "height_range_tiles": [0.0, height_m]}
    return rgba, height_band, info


def build_strip(style, spec, scan_tiles, index, expansion=None):
    name, source, repeats, height_m, design, tint = spec
    scan_u, scan_v = scan_tiles
    width_m = expansion.width if expansion else scan_u * repeats
    baked_height = expansion.depth if expansion else RELIEF[style].get(name)
    stone_blank = style == "west_europe" and baked_height is not None and source == "stone_ashlar"
    base, normal, orm = [
        take_strip(source, kind, repeats, height_m, scan_v, index,
                   stone_blank=stone_blank, loop_scan=name == "eave_rolled_felt")
        for kind in ("basecolor", "normal", "orm")
    ]
    if tint:
        base = np.asarray(color_grade(Image.fromarray(base), tint, 0.86))
    row = index * BAND
    layout = {
        "id": name, "source_material": source,
        "rect_px_top_left": [0, row + GUTTER, SIZE, row + BAND - GUTTER],
        "uv_v_range_blender_bottom_up": [1.0 - (row + BAND - GUTTER) / SIZE, 1.0 - (row + GUTTER) / SIZE],
        "repeat_u_tiles": round(width_m, 3), "height_tiles": height_m,
    }
    if baked_height is not None:
        maps, height_band, info = apply_bake(name, base, normal, orm, baked_height, stone_blank=stone_blank,
                                             atlas=style if expansion else None, index=index,
                                             accent=expansion.accent if expansion else None)
        return maps, height_band, layout | info

    relief, pigment, shade, metal = (west_profile if style == "west_europe" else steppe_profile)(design)
    relief = np.broadcast_to(relief, (FACE, SIZE))
    mix = np.clip(np.broadcast_to(pigment, (FACE, SIZE)), 0.0, 0.96)
    # Preserve scan texture in both the dyed region and its substrate.
    neutral = base.astype(np.float32) / 255.0
    grain = 0.86 + 0.28 * (neutral.mean(axis=-1) / max(0.10, float(neutral[::8, ::8].mean())) - 0.5)
    color = neutral * (1.0 - mix[..., None]) + rgb_hex(shade) * grain[..., None] * mix[..., None]
    base = byte_map(color)
    raised = np.clip((relief - relief.min()) / max(0.001, float(relief.max() - relief.min())), 0, 1)
    orm[..., 0] = (orm[..., 0] * (0.76 + 0.24 * raised)).astype(np.uint8)
    orm[..., 1] = np.rint(orm[..., 1] * (1.0 - metal * 0.50)).astype(np.uint8)
    orm[..., 2] = np.maximum(orm[..., 2], np.rint(226 * metal).astype(np.uint8))
    normal = merge_relief(Image.fromarray(pad_edges(normal)), np.pad(relief, ((GUTTER, GUTTER), (0, 0)), mode="edge"),
                          (width_m, height_m * BAND / FACE), 0.48)
    return (Image.fromarray(pad_edges(base)), normal, Image.fromarray(pad_edges(orm))), None, layout


def recipes(style, scales):
    if style in CIV_BANDS:
        for band in CIV_BANDS[style]:
            repeats = max(1, round(band.width / scales[band.source][0]))
            yield (band.id, band.source, repeats, band.height, band.sculpt, band.tint), band
    else:
        for recipe in DESIGNS[style]:
            yield recipe, None


def main():
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("styles", nargs="*", help="Rebuild only the given civilization IDs")
    available = DESIGNS.keys() | CIV_BANDS.keys()
    styles = args.parse_args().styles or (*DESIGNS, *CIV_BANDS)
    if unknown := set(styles) - available:
        args.error(f"Unknown civilizations: {', '.join(sorted(unknown))}")
    catalogue = json.loads((ROOT / "catalogue.json").read_text(encoding="utf-8"))["materials"]
    scale = {entry["id"]: entry["repeat_tiles"] for entry in catalogue}
    for style in styles:
        atlases = [Image.new("RGB", (SIZE, SIZE)) for _ in range(3)]
        height_atlas = Image.new("L", (SIZE, SIZE))
        layout = []
        for index, (recipe, expansion) in enumerate(recipes(style, scale)):
            maps, height_band, band = build_strip(style, recipe, scale[recipe[1]], index, expansion)
            layout.append(band)
            for atlas, band_image in zip(atlases, maps, strict=True):
                atlas.paste(band_image, (0, index * BAND))
            if height_band is not None:
                height_atlas.paste(height_band, (0, index * BAND))
        output = ROOT / "trims" / style
        output.mkdir(parents=True, exist_ok=True)
        for name, atlas in zip(("basecolor", "normal", "orm"), atlases, strict=True):
            atlas.save(output / f"{name}.png", compress_level=5)
        height_atlas.save(output / "height.png", compress_level=5)
        contract = {"size": [SIZE, SIZE], "gutter_px": GUTTER, "repeat_axis": "U", "height_map": "height.png", "bands": layout}
        (output / "layout.json").write_text(json.dumps(contract, indent=2) + "\n", encoding="utf-8")
        print(style, flush=True)


if __name__ == "__main__":
    main()
