"""Build the two civilization trim atlases from the prepared CC0 surfaces."""

import argparse
import json

import numpy as np
from PIL import Image

from prepare import ROOT, SIZE, byte_map, color_grade, merge_relief, rgb_hex

BAND = 256
GUTTER = 16
FACE = BAND - 2 * GUTTER
U = (np.arange(SIZE, dtype=np.float32)[None, :] + 0.5) / SIZE
V = (np.arange(FACE, dtype=np.float32)[:, None] + 0.5) / FACE

# id, scan, repeats of the scan in U, height in tiles, design, optional color median
DESIGNS = {
    "west_europe": (
        ("eave_stone_dentil", "stone_limestone", 1, 0.30, "dentil", None),
        ("eave_oak_rafters", "wood_old_planks", 1, 0.28, "rafters", None),
        ("door_arch_quoin", "stone_ashlar", 1, 0.34, "quoins", None),
        ("door_oak_threshold", "wood_old_planks", 1, 0.24, "pinned", None),
        ("window_lancet_moulding", "stone_ashlar", 1, 0.20, "bead", None),
        ("window_mullion", "stone_limestone", 1, 0.24, "mullion", None),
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
    metal = 0.0
    if design == "dentil":
        shape = edge(0.30 - np.abs(position(16)), 0.05) * stripe(0.53, 0.28)
        height = 0.010 * stripe(0.24, 0.12) + 0.006 * rim + 0.008 * shape
    elif design == "rafters":
        shape = edge(0.30 - np.abs(position(9)) - 0.18 * np.abs(V - 0.44), 0.06) * stripe(0.48, 0.60)
        height = 0.006 * rim + 0.013 * shape
        pigment = 0.17 * (1.0 - shape) * stripe(0.50, 0.52)
    elif design == "quoins":
        joint = edge(0.055 - np.abs(position(8)), 0.034)
        chamfer = np.maximum(0.0, 1.0 - 2.0 * np.abs(V - 0.5))
        height = 0.006 * rim + 0.016 * chamfer * (1.0 - 0.92 * joint)
        pigment = 0.30 * joint * stripe(0.5, 0.72)
    elif design == "pinned":
        metal = studs(11, 0.50)
        height = 0.010 * stripe(0.50, 0.62) + 0.004 * rim + 0.0035 * metal
        pigment, shade = 0.92 * metal, "#6E6860"
    elif design == "bead":
        height = 0.007 * rail + 0.006 * ribs(0.31, 0.69, 0.10) + 0.012 * stripe(0.50, 0.26)
    elif design == "mullion":
        channel = stripe(0.52, 0.095)
        height = 0.007 * rim + 0.010 * stripe(0.50, 0.63) - 0.007 * channel
        pigment = 0.11 * channel
    elif design == "beam":
        height = 0.015 * np.clip(2.7 - 6.0 * np.abs(V - 0.5), 0.0, 1.0) + 0.003 * rail
    else:
        x = position(10)
        y = (V - 0.5) * 1.25
        lobe = np.minimum((np.abs(x) - 0.139) ** 2 + y * y, x * x + (np.abs(y) - 0.139) ** 2)
        ring = edge(0.154 - np.sqrt(lobe), 0.040) - edge(0.098 - np.sqrt(lobe), 0.042)
        height = 0.007 * rim + 0.005 * rail + 0.004 * ring
        pigment, shade = 0.62 * ring, "#9C7B59"
    return height, pigment, shade, metal


def steppe_profile(design):
    s = 17.0 * U
    lash = edge(0.11 - np.abs(np.mod(s + 0.45 * V, 1.0) - 0.5), 0.05)
    stitch = lash * ribs(0.18, 0.82, 0.13)
    rail = ribs(0.09, 0.91, 0.055)
    metal = 0.0
    shade = "#D4BE95"
    if design == "rope":
        wave = 0.5 + 0.5 * np.sin(2.0 * np.pi * (94.0 * U + 1.9 * V))
        strands = stripe(0.41, 0.16) + stripe(0.59, 0.16)
        height = 0.010 * strands * (0.73 + 0.27 * wave) + 0.007 * lash * stripe(0.5, 0.56)
        pigment = 0.75 * strands
    elif design == "felt_roll":
        roll = np.sqrt(np.maximum(0.0, 1.0 - ((V - 0.46) / 0.33) ** 2))
        height = 0.011 * roll + 0.003 * stitch
        pigment, shade = 0.65 * stitch, "#766249"
    elif design == "cut_steps":
        shape = edge(0.055 - np.abs(V - (0.30 + 0.39 * stepped(9))), 0.031)
        height = 0.007 * rail + 0.005 * stripe(0.5, 0.67) - 0.006 * shape
        pigment, shade = 0.70 * shape, "#583F2D"
    elif design == "strap":
        strap = stripe(0.50, 0.52)
        metal = studs(10, 0.50, 0.08, 0.068)
        height = 0.005 * strap + 0.003 * stitch + 0.0017 * metal
        pigment, shade = 0.48 * strap + 0.40 * metal, "#5F4B3C"
    elif design == "lattice":
        a = np.abs(np.mod(14.0 * U + V, 1.0) - 0.5)
        b = np.abs(np.mod(14.0 * U - V, 1.0) - 0.5)
        lattice = edge(0.088 - np.minimum(a, b), 0.040)
        height = 0.008 * lattice + 0.007 * rail
        pigment, shade = 0.46 * (1.0 - lattice) * stripe(0.5, 0.75), "#543A2A"
    elif design == "tied_beam":
        tie = edge(0.14 - np.abs(position(7) + 0.12 * (V - 0.5)), 0.032)
        twist = 0.5 + 0.5 * np.sin(2.0 * np.pi * (84.0 * U + V))
        height = 0.011 * stripe(0.5, 0.77) + 0.006 * tie * (0.7 + 0.3 * twist)
        pigment, shade = 0.68 * tie, "#C5A47C"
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
    return height, pigment, shade, metal


def take_strip(source, image_name, repeats, meters_v, scan_v, index):
    with Image.open(ROOT / "shared" / source / f"{image_name}.png") as image:
        extent = min(SIZE, round(SIZE * meters_v / scan_v))
        top = round((SIZE - extent) * (0.14 + 0.07 * index))
        crop = image.crop((0, top, SIZE, top + extent))
        stripe_image = crop.resize((SIZE // repeats, FACE), Image.Resampling.LANCZOS)
        return np.tile(np.asarray(stripe_image), (1, repeats, 1))


def pad_edges(array):
    return np.pad(array, ((GUTTER, GUTTER), (0, 0), (0, 0)), mode="edge")


def build_strip(style, spec, scan_tiles, index):
    name, source, repeats, height_m, design, tint = spec
    scan_u, scan_v = scan_tiles
    width_m = scan_u * repeats
    base, normal, orm = [take_strip(source, kind, repeats, height_m, scan_v, index) for kind in (
        "basecolor", "normal", "orm"
    )]
    if tint:
        base = np.asarray(color_grade(Image.fromarray(base), tint, 0.86))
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
    row = index * BAND
    layout = {
        "id": name, "source_material": source,
        "rect_px_top_left": [0, row + GUTTER, SIZE, row + BAND - GUTTER],
        "uv_v_range_blender_bottom_up": [1.0 - (row + BAND - GUTTER) / SIZE, 1.0 - (row + GUTTER) / SIZE],
        "repeat_u_tiles": round(width_m, 3), "height_tiles": height_m,
    }
    return (Image.fromarray(pad_edges(base)), normal, Image.fromarray(pad_edges(orm))), layout


def main():
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("styles", nargs="*", help="Rebuild only the given civilization IDs")
    styles = args.parse_args().styles or DESIGNS.keys()
    if unknown := set(styles) - DESIGNS.keys():
        args.error(f"Unknown civilizations: {', '.join(sorted(unknown))}")
    catalogue = json.loads((ROOT / "catalogue.json").read_text(encoding="utf-8"))["materials"]
    scale = {entry["id"]: entry["repeat_tiles"] for entry in catalogue}
    for style in styles:
        atlases = [Image.new("RGB", (SIZE, SIZE)) for _ in range(3)]
        layout = []
        for index, recipe in enumerate(DESIGNS[style]):
            maps, band = build_strip(style, recipe, scale[recipe[1]], index)
            layout.append(band)
            for atlas, band_image in zip(atlases, maps, strict=True):
                atlas.paste(band_image, (0, index * BAND))
        output = ROOT / "trims" / style
        output.mkdir(parents=True, exist_ok=True)
        for name, atlas in zip(("basecolor", "normal", "orm"), atlases, strict=True):
            atlas.save(output / f"{name}.png", compress_level=5)
        contract = {"size": [SIZE, SIZE], "gutter_px": GUTTER, "repeat_axis": "U", "bands": layout}
        (output / "layout.json").write_text(json.dumps(contract, indent=2) + "\n", encoding="utf-8")
        print(style, flush=True)


if __name__ == "__main__":
    main()
