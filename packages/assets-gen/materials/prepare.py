"""Prepare Project Empire's shared PBR PNGs from the pinned CC0 sources."""

import argparse
import hashlib
import json
import shutil
import tempfile
import time
import urllib.request
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter, ImageOps

ROOT = Path(__file__).resolve().parent
SIZE = 2048
LUMA = (0.2126, 0.7152, 0.0722)
USER_AGENT = "Project Empire/1.0 (https://github.com/violetljj/project-empire)"


def download(file, folder):
    path = folder / file["name"]
    expected = file["md5"]
    if path.is_file() and checksum(path) == expected:
        return path
    request = urllib.request.Request(file["url"], headers={"User-Agent": USER_AGENT})
    pending = path.with_suffix(".partial")
    for attempt in range(3):
        try:
            with urllib.request.urlopen(request, timeout=45) as response, pending.open("wb") as stream:
                shutil.copyfileobj(response, stream)
            if checksum(pending) != expected:
                raise ValueError(f"Unexpected checksum for {file['url']}")
            pending.replace(path)
            return path
        except (OSError, ValueError):
            if attempt == 2:
                raise
            time.sleep(2 ** attempt)


def checksum(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "md5").hexdigest()


def scaled_image(image, mode):
    if mode == "L" and image.mode.startswith("I;16"):
        image = Image.fromarray((np.asarray(image) >> 8).astype(np.uint8))
    return image.convert(mode).resize((SIZE, SIZE), Image.Resampling.LANCZOS)


def read_source(spec, folder):
    source = spec["source"]
    roles = source["files"]
    folder.mkdir(parents=True, exist_ok=True)
    modes = {"basecolor": "RGB", "normal": "RGB", "orm": "RGB"}
    maps = {}
    for role, file in roles.items():
        with Image.open(download(file, folder)) as image:
            if role == "basecolor" and "photo" in spec:
                photo = spec["photo"]
                if "crop" in photo:
                    image = image.crop(photo["crop"])
                if "quad" in photo:
                    image = image.transform((SIZE, SIZE), Image.Transform.QUAD, photo["quad"], Image.Resampling.BICUBIC)
            maps[role] = scaled_image(image, modes.get(role, "L"))
    if oxide := source.get("oxide"):
        with Image.open(download(oxide["file"], folder)) as image:
            patch = ImageOps.exif_transpose(image).crop(oxide["crop"])
            maps["oxide"] = scaled_image(patch, "RGB")
    return maps


def linear_srgb(values):
    return np.where(values <= 0.04045, values / 12.92, ((values + 0.055) / 1.055) ** 2.4)


def rgb_hex(hexadecimal):
    return np.asarray(list(bytes.fromhex(hexadecimal.lstrip("#"))), dtype=np.float32) / 255.0


def luminance(rgb):
    return rgb[..., 0] * LUMA[0] + rgb[..., 1] * LUMA[1] + rgb[..., 2] * LUMA[2]


def byte_map(values):
    return np.rint(np.clip(values, 0.0, 1.0) * 255.0).astype(np.uint8)


def color_grade(image, target, saturation):
    # Set exposure and chroma around a robust median while retaining local contrast.
    lut = linear_srgb(np.arange(256, dtype=np.float32) / 255.0)
    pixels = lut[np.asarray(image)]
    center = np.median(pixels[::12, ::12], axis=(0, 1))
    goal = linear_srgb(rgb_hex(target))
    source_luma = max(float(luminance(center)), 0.006)
    relative_luma = luminance(pixels) / source_luma
    chroma_gain = float(luminance(goal)) / source_luma * saturation
    for channel in range(3):
        pixels[..., channel] *= chroma_gain
        pixels[..., channel] += relative_luma * (goal[channel] - chroma_gain * center[channel])
    np.clip(pixels, 0.0, 0.97, out=pixels)
    return Image.fromarray(byte_map(np.where(
        pixels <= 0.0031308, pixels * 12.92, 1.055 * pixels ** (1.0 / 2.4) - 0.055
    )))


def slope_normal(height, meters, gain=1.0):
    """Gradients of relief in meters, tangent +X points right and +Y points up."""
    h, w = height.shape
    dx = (np.roll(height, -1, 1) - np.roll(height, 1, 1)) * (-0.5 * gain * w / meters[0])
    dy = (np.roll(height, -1, 0) - np.roll(height, 1, 0)) * (0.5 * gain * h / meters[1])
    return dx, dy


def normal_from_slopes(dx, dy):
    z = 1.0 / np.sqrt(1.0 + dx * dx + dy * dy)
    return Image.fromarray(byte_map(np.stack((dx * z, dy * z, z), axis=-1) * 0.5 + 0.5))


def merge_relief(normal, height, meters, strength):
    dx, dy = slope_normal(height, meters)
    source = np.asarray(normal, dtype=np.float32) * (2.0 / 255.0) - 1.0
    z = np.maximum(0.16, source[..., 2])
    dx += strength * source[..., 0] / z
    dy += strength * source[..., 1] / z
    return normal_from_slopes(dx, dy)


def photo_repeat(image):
    """Offset the crop and feather the two internal joins, keeping a seamless border."""
    pixels = np.asarray(image, dtype=np.float32)
    narrow = int(SIZE * 0.11)
    center = np.arange(SIZE, dtype=np.float32) - SIZE // 2
    feather = np.clip(1.0 - np.abs(center) / narrow, 0.0, 1.0)
    feather = feather * feather * (3.0 - 2.0 * feather)
    for axis, weight in ((0, feather[:, None, None]), (1, feather[None, :, None])):
        shifted = np.roll(pixels, SIZE // 2, axis=axis)
        pixels = shifted + weight * (pixels - shifted)
    return Image.fromarray(np.rint(pixels).astype(np.uint8))


def normalize_photo(image):
    # Reduce broad illumination before matching color. Keep the surface grain in the photograph.
    light = image.convert("L").filter(ImageFilter.GaussianBlur(180))
    illumination = np.asarray(light, dtype=np.float32)
    reference = np.median(illumination[::12, ::12])
    correction = np.clip(reference / np.maximum(1.0, illumination), 0.78, 1.28) ** 0.78
    color = np.asarray(image, dtype=np.float32) * correction[..., None]
    return photo_repeat(Image.fromarray(np.rint(color).clip(0, 255).astype(np.uint8)))


def photo_maps(raw, meters, options):
    gray = raw.convert("L")
    light = np.asarray(gray, dtype=np.float32) / 255.0
    broad = np.asarray(gray.filter(ImageFilter.GaussianBlur(options["detail_radius_px"])), dtype=np.float32) / 255.0
    detail = np.clip((light - broad) * 3.0, -0.5, 0.5)
    normal = normal_from_slopes(*slope_normal(detail * options["relief_m"], meters))
    packed = [byte_map(center + span * detail) for center, span in options["orm"]]
    return normal, Image.fromarray(np.stack(packed, axis=-1))


def periodic_blur(values, radius):
    margin = radius * 4
    padded = np.pad(values, margin, mode="wrap")
    blurred = Image.fromarray(byte_map(padded)).filter(ImageFilter.GaussianBlur(radius))
    return np.asarray(blurred, dtype=np.float32)[margin:-margin, margin:-margin] / 255.0


def patinated_copper(bare_image, oxide_image, meters):
    bare = np.asarray(bare_image, dtype=np.float32) / 255.0
    oxide = normalize_photo(oxide_image)
    values = np.asarray(oxide.convert("L"), dtype=np.float32) / 255.0
    grain = values - periodic_blur(values, 17)
    broad = periodic_blur(values, 59)
    rotated = np.roll(broad.T, (417, -321), axis=(0, 1))
    reflected = np.roll(broad[::-1], (-477, 551), axis=(0, 1))
    field = 0.58 * broad + 0.30 * rotated + 0.12 * reflected
    field += 0.18 * (periodic_blur(values, 13) - broad)
    lo, hi = np.quantile(field[::8, ::8], (0.58, 0.88))
    edge = np.clip((field + 0.11 * grain - lo) / (hi - lo), 0.0, 1.0)
    coverage = edge * edge * (3.0 - 2.0 * edge)

    oxide_rgb = np.asarray(color_grade(oxide, "#597260", 0.34), dtype=np.float32) / 255.0
    bare_linear = linear_srgb(bare)
    bare_linear += coverage[..., None] * (linear_srgb(oxide_rgb) - bare_linear)
    np.clip(bare_linear, 0.0, 1.0, out=bare_linear)
    color = Image.fromarray(byte_map(np.where(
        bare_linear <= 0.0031308, 12.92 * bare_linear, 1.055 * bare_linear ** (1 / 2.4) - 0.055
    )))

    light = luminance(bare)
    scratches = light - periodic_blur(light, 9)
    buffing = np.clip((light - periodic_blur(light, 38)) * 4.5, -0.30, 0.30)
    bare_rough = 0.46 - 0.39 * buffing - 0.58 * scratches
    oxide_rough = 0.78 + 0.11 * periodic_blur(values, 17) - 0.16 * grain
    rough = bare_rough + coverage * (oxide_rough - bare_rough)
    metal = 0.97 - 0.94 * coverage
    ao = 0.99 - 0.12 * coverage + 0.2 * grain * coverage
    depth = 0.0009 * scratches + coverage * (0.00038 + 0.0018 * grain)
    normal = normal_from_slopes(*slope_normal(depth, meters))
    orm = Image.fromarray(byte_map(np.stack((ao, rough, metal), axis=-1)))
    return color, normal, orm


def packed_maps(maps, spec):
    if "orm" in maps:
        ao, rough, metal = maps["orm"].split()
    else:
        ao = maps.get("ao", Image.new("L", (SIZE, SIZE), 255))
        rough = maps["roughness"]
        metal = maps.get("metalness", Image.new("L", (SIZE, SIZE)))
    if not spec["id"].startswith("metal_"):
        metal = Image.new("L", (SIZE, SIZE))
    if "roughness_from_grain" in spec:
        grain = maps["basecolor"].convert("L")
        low = np.asarray(grain.filter(ImageFilter.GaussianBlur(18)), dtype=np.float32)
        high = np.asarray(grain, dtype=np.float32)
        rough = Image.fromarray(byte_map(spec["roughness_from_grain"] + np.clip((low - high) / 210.0, -0.16, 0.16)))
    elif spec.get("roughness_shift"):
        shift = spec["roughness_shift"]
        rough = rough.point(lambda value: min(252, max(9, round(value + 255 * shift))))
    return Image.merge("RGB", (ao, rough, metal))


def overlay_mask(name, raw):
    color = np.asarray(raw, dtype=np.float32) / 255.0
    r, g, b = (color[..., channel] for channel in range(3))
    score = (g - b) + 0.28 * (g - r) if name == "overlay_moss" else 1.0 - luminance(color)
    lo, hi = np.quantile(score[::8, ::8], (0.50, 0.94))
    alpha = np.clip((score - lo) / (hi - lo), 0.0, 1.0)
    return Image.fromarray(byte_map(alpha * alpha * (3.0 - 2.0 * alpha)))


def prepare(spec, cache):
    name = spec["id"]
    inputs = read_source(spec, cache / name)
    raw = inputs["basecolor"]
    if "photo" in spec:
        raw = normalize_photo(raw)
    base = color_grade(raw, spec["median_srgb"], spec["saturation"])
    if "oxide" in inputs:
        base, normal, orm = patinated_copper(base, inputs["oxide"], spec["repeat_tiles"])
    elif "photo" in spec:
        normal, orm = photo_maps(raw, spec["repeat_tiles"], spec["photo"])
    else:
        normal, orm = inputs["normal"], packed_maps(inputs, spec)
    out = ROOT / "shared" / name
    out.mkdir(parents=True, exist_ok=True)
    outputs = {"basecolor": base, "normal": normal, "orm": orm}
    if name.startswith("overlay_"):
        outputs["mask"] = overlay_mask(name, raw)
    with tempfile.TemporaryDirectory(prefix=f".{name}-", dir=out.parent) as draft_dir:
        draft = Path(draft_dir)
        for label, image in outputs.items():
            image.save(draft / f"{label}.png", compress_level=5)
        for image_file in draft.iterdir():
            image_file.replace(out / image_file.name)
    print(name, flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, help="Reuse an explicit source download directory")
    parser.add_argument("ids", nargs="*", help="Rebuild only these material IDs")
    args = parser.parse_args()
    entries = json.loads((ROOT / "catalogue.json").read_text(encoding="utf-8"))["materials"]
    specs = {spec["id"]: spec for spec in entries}
    unknown = set(args.ids) - specs.keys()
    if unknown:
        parser.error(f"Unknown materials: {', '.join(sorted(unknown))}")
    selected = [specs[name] for name in args.ids] if args.ids else entries
    cache = args.cache
    if cache is not None:
        for spec in selected:
            prepare(spec, cache)
    else:
        with tempfile.TemporaryDirectory(prefix="empire-material-sources-") as temp:
            for spec in selected:
                prepare(spec, Path(temp))


if __name__ == "__main__":
    main()
