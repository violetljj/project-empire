"""Compare like-for-like Bevy captures at their native resolution."""

import argparse
import json
from pathlib import Path
import re
import sys

from PIL import Image, ImageChops, ImageDraw, ImageStat


def load_capture(folder):
    data = json.loads((folder / "capture.json").read_text(encoding="utf-8"))
    if data.get("version") != 1 or not data.get("images"):
        raise ValueError(f"{folder} 没有可比较的 v1 截图清单")
    images = {}
    for shot in data["images"]:
        name = shot["id"]
        if (not re.fullmatch(r"[a-z0-9][a-z0-9_-]*", name) or name in images
                or shot["file"] != f"view-{name}.png"):
            raise ValueError(f"{folder} 包含重复机位或无效的截图文件名")
        images[name] = shot
    return data["render"], images


def load_image(folder, shot):
    path = folder / shot["file"]
    with Image.open(path) as image:
        if image.format != "PNG" or list(image.size) != shot["viewport"]:
            raise ValueError(f"{path} 的 PNG 尺寸与拍摄清单不符")
        return image.convert("RGB")


def differences(old, new, threshold):
    difference = ImageChops.difference(old, new)
    red, green, blue = difference.split()
    max_delta = ImageChops.lighter(ImageChops.lighter(red, green), blue)
    histogram = max_delta.histogram()
    changed = sum(histogram[threshold + 1:])
    return difference, changed, sum(ImageStat.Stat(difference).mean) / 3


def save_sheet(path, old, new, diff):
    width = min(old.width, 720)
    height = max(1, round(old.height * width / old.width))
    sheet = Image.new("RGB", (width * 3, height + 24), (24, 26, 28))
    draw = ImageDraw.Draw(sheet)
    for index, (label, image) in enumerate((("Baseline", old), ("Candidate", new),
                                           ("RGB delta x4", diff.point(lambda value: min(255, value * 4))))):
        x = index * width
        sheet.paste(image.resize((width, height), Image.Resampling.LANCZOS), (x, 24))
        draw.text((x + 8, 6), label, fill=(240, 240, 240))
    sheet.save(path)


def compare(baseline, candidate, out, threshold, limit=None):
    left_render, left = load_capture(baseline)
    right_render, right = load_capture(candidate)
    if left_render != right_render or left.keys() != right.keys():
        raise ValueError("两组截图的渲染设置或机位列表不同")
    for name, shot in left.items():
        if any(shot[key] != right[name][key] for key in ("focus", "zoom", "viewport")):
            raise ValueError(f"{name} 的机位、缩放或像素尺寸不同")

    results = []
    for name, shot in left.items():
        old = load_image(baseline, shot)
        new = load_image(candidate, right[name])
        diff, changed, mean_delta = differences(old, new, threshold)
        percent = changed * 100 / (old.width * old.height)
        sheet = f"view-{name}-comparison.png"
        save_sheet(out / sheet, old, new, diff)
        results.append({
            "id": name,
            "viewport": shot["viewport"],
            "baselineGpu": shot.get("gpu"),
            "candidateGpu": right[name].get("gpu"),
            "changedPixels": changed,
            "changedPercent": percent,
            "meanAbsoluteRgbDelta": mean_delta,
            "comparison": sheet,
        })
        print(f"{name} · {changed:,} px（{percent:.3f}%）· RGB 平均绝对差 {mean_delta:.3f}")
    passed = None if limit is None else all(item["changedPercent"] <= limit for item in results)
    report = {
        "version": 1, "baseline": str(baseline), "candidate": str(candidate),
        "render": left_render, "channelThreshold": threshold, "maxChangedPercent": limit,
        "passed": passed, "images": results,
    }
    (out / "comparison.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(out)
    if passed is False:
        print(f"至少一个机位的变化像素比例超过 {limit:g}%")
        return 2
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=Path)
    parser.add_argument("candidate", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("threshold", type=int)
    parser.add_argument("limit", type=float, nargs="?")
    args = parser.parse_args()
    try:
        return compare(args.baseline, args.candidate, args.out, args.threshold, args.limit)
    except (OSError, ValueError, KeyError) as error:
        print(error, file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
