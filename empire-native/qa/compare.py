"""Compare raw replay runs. Requires Python 3 and Pillow; see --help."""

import argparse
import hashlib
import json
import math
import os
from pathlib import Path
from statistics import median

from PIL import Image, ImageChops, ImageDraw, ImageStat


def load_runs(path):
    if path.is_file():
        files = [path]
    elif (path / "run.json").is_file():
        files = [path / "run.json"]
    else:
        files = sorted(path.glob("*/run.json"))
    if not files:
        raise ValueError(f"No run.json files in {path}")
    runs = []
    for file in files:
        record = json.loads(file.read_text(encoding="utf-8-sig"))
        if record.get("error"):
            raise ValueError(f"{file}: {record['error']}")
        intervals = []
        cpu = []
        phases = []
        for i, frame in enumerate(record["frames"]):
            elapsed = frame.get("frameMs")
            if i == 0 and elapsed is None:
                pass
            elif not isinstance(elapsed, (int, float)) or not math.isfinite(elapsed) or elapsed <= 0:
                raise ValueError(f"{file}: invalid frameMs at frame {i}: {elapsed}")
            else:
                intervals.append(elapsed)
                phases.append(frame.get("phase"))
            value = frame.get("cpuMs")
            if value is not None:
                if not isinstance(value, (int, float)) or not math.isfinite(value) or value < 0:
                    raise ValueError(f"{file}: invalid cpuMs at frame {i}: {value}")
                cpu.append(value)
        if not intervals:
            raise ValueError(f"{file}: empty measurements")
        stats = summarize(intervals, cpu)
        stats["longestFrames"] = [
            {"phaseSeconds": phases[i], "frameMs": intervals[i]}
            for i in sorted(range(len(intervals)), key=intervals.__getitem__, reverse=True)[:3]
        ]
        runs.append((file, record, stats))
    return runs


def percentiles(values):
    ordered = sorted(values)
    return {f"p{percent}": ordered[math.ceil(len(ordered) * percent / 100) - 1]
            for percent in (50, 95, 99)}


def summarize(intervals, cpu):
    duration = sum(intervals)
    count = len(intervals)
    over33 = sum(ms > 33.3 for ms in intervals)
    over50 = sum(ms > 50 for ms in intervals)
    return {
        "intervals": count,
        "measuredSeconds": duration / 1000,
        "fps": count * 1000 / duration,
        **percentiles(intervals),
        "max": max(intervals),
        "over33": over33,
        "over50": over50,
        "pctOver33": over33 * 100 / count,
        "pctOver50": over50 * 100 / count,
        "cpuMs": percentiles(cpu) if cpu else None,
    }


def metadata(record):
    meta = record.get("meta", {})
    result = {}
    for key in ("scene", "fixtureSha256", "tick", "stateHash", "viewport", "cameraPath",
                "backend", "adapter", "vsync", "seconds", "timingSource", "scope", "coldStartMs",
                "presentMode", "monitorHz", "terrainVariant", "quality", "cpuScope", "cameraPoses", "sceneSeconds"):
        value = record.get(key)
        if value is None:
            value = meta.get(key)
        if key == "viewport" and isinstance(value, dict) and {"width", "height"} <= value.keys():
            value = [value["width"], value["height"]]
        if value is not None:
            result[key] = value
    aliases = {"tick": "startTick", "cameraPath": "camera", "timingSource": "clock", "vsync": "refresh"}
    for name, alias in aliases.items():
        if name not in result and meta.get(alias) is not None:
            result[name] = meta[alias]
    installed = meta.get("installed") or {}
    if "stateHash" not in result and "hash" in installed:
        result["stateHash"] = installed["hash"]
    if "stateHash" not in result and "initialHash" in meta:
        result["stateHash"] = meta["initialHash"]
    if "scope" not in result and "liveWorker" in meta:
        result["scope"] = "旧版完整游戏与实时模拟" if meta["liveWorker"] else "冻结战局回放"
    return result


def collect_identity(runs):
    identity = {}
    for file, record, _ in runs:
        for key, value in metadata(record).items():
            if key == "coldStartMs":
                continue
            if key in identity and identity[key] != value:
                raise ValueError(f"Mixed {key} values at {file}; pass one backend and protocol per group")
            identity[key] = value
    return identity


def capture(runs, pose):
    for file, record, _ in runs:
        value = record.get("pictures", {}).get(pose)
        if isinstance(value, dict):
            value = value.get("file")
        possibilities = ([file.parent / value] if isinstance(value, str) else []) + [file.parent / f"{pose}.png"]
        for p in possibilities:
            if p.is_file():
                return p
    raise ValueError(f"Missing {pose} picture for {runs[0][0]}")


def relative(path, folder):
    path = path.resolve()
    folder = folder.resolve()
    if path.anchor.lower() != folder.anchor.lower():
        return path.as_posix()
    return Path(os.path.relpath(path, folder)).as_posix()


def picture_comparison(left, right, pose, out):
    with Image.open(left) as left_file, Image.open(right) as right_file:
        old = left_file.convert("RGB")
        new = right_file.convert("RGB")
    if old.size != new.size:
        raise ValueError(f"{pose}: different image sizes {old.size} / {new.size}; compare at the same viewport")
    difference = ImageChops.difference(old, new)
    red, green, blue = difference.split()
    largest = ImageChops.lighter(ImageChops.lighter(red, green), blue)
    histogram = largest.histogram()
    changed = 100 * sum(histogram[13:]) / sum(histogram)
    mae = sum(ImageStat.Stat(difference).mean) / 3
    # Only the contact sheet is downscaled. Compute statistics at native resolution.
    width = min(940, old.width)
    height = max(1, round(old.height * width / old.width))
    sheet = Image.new("RGB", (width * 2, height + 28), (24, 26, 28))
    sheet.paste(old.resize((width, height), Image.Resampling.LANCZOS), (0, 28))
    sheet.paste(new.resize((width, height), Image.Resampling.LANCZOS), (width, 28))
    labels = ImageDraw.Draw(sheet)
    labels.text((8, 7), f"REFERENCE  |  {pose}", fill=(240, 240, 240))
    labels.text((width + 8, 7), f"NATIVE  |  {pose}", fill=(240, 240, 240))
    sheet.save(out / f"{pose}-pair.png")
    difference.point(lambda v: min(255, v * 4)).save(out / f"{pose}-diff.png")
    return {
        "size": list(old.size),
        "reference": relative(left, out),
        "native": relative(right, out),
        "referenceSha256": hashlib.sha256(left.read_bytes()).hexdigest(),
        "nativeSha256": hashlib.sha256(right.read_bytes()).hexdigest(),
        "meanAbsoluteRgbError": mae,
        "pixelsAnyChannelDifferenceOver12Percent": changed,
    }


def number(value):
    return f"{value:.2f}"


def link(path):
    return f"<{path}>"


def main():
    parser = argparse.ArgumentParser(description="Compare matched camera PNGs and raw frame intervals.")
    parser.add_argument("--reference", required=True, type=Path, help="run.json or directory containing one or more round directories")
    parser.add_argument("--native", required=True, type=Path, help="run.json or directory for one native backend")
    parser.add_argument("--out", required=True, type=Path, help="report directory")
    parser.add_argument("--reference-label", default="Three.js")
    parser.add_argument("--native-label", default="Rust + wgpu")
    args = parser.parse_args()
    groups = [
        ("reference", args.reference_label, load_runs(args.reference)),
        ("native", args.native_label, load_runs(args.native)),
    ]
    identities = [collect_identity(runs) for _, _, runs in groups]
    observed = {}
    for key in ("fixtureSha256", "stateHash", "viewport", "tick", "cameraPath"):
        left, right = [identity.get(key) for identity in identities]
        if left is not None and right is not None and left != right:
            raise ValueError(f"Input mismatch for {key}: {left} / {right}")
        observed[key] = left is not None and right is not None
    out = args.out
    out.mkdir(parents=True, exist_ok=True)
    comparison = {}
    for pose in ("near", "far"):
        comparison[pose] = picture_comparison(capture(groups[0][2], pose), capture(groups[1][2], pose), pose, out)
        for identity in identities:
            viewport = identity.get("viewport")
            if isinstance(viewport, list) and viewport != comparison[pose]["size"]:
                raise ValueError(f"{pose}: PNG has {comparison[pose]['size']} pixels, expected {viewport}")
    table_header = "| 实现 | 样本轮 | FPS | P50 ms | P95 ms | P99 ms | 最大 ms | >33.3 ms | >50 ms |"
    rule = "|---|---:|---:|---:|---:|---:|---:|---:|---:|"
    summary_rows = []
    detailed_rows = []
    descriptions = []
    result = {"matchedMetadata": observed, "pictures": comparison, "groups": {}}
    for idx, (group, label, runs) in enumerate(groups):
        aggregation = {key: median(s[key] for _, _, s in runs)
                       for key in ("fps", "p50", "p95", "p99", "max", "pctOver33", "pctOver50")}
        stats = [aggregation[k] for k in ("fps", "p50", "p95", "p99", "max")]
        summary_rows.append(f"| {label} | {len(runs)} | " + " | ".join(map(number, stats))
                            + f" | {aggregation['pctOver33']:.2f}% | {aggregation['pctOver50']:.2f}% |")
        identity = identities[idx]
        descriptions.append(f"| {label} | {identity.get('timingSource', '应用帧循环')} | "
                            f"{identity.get('backend', '未记录')} | {identity.get('vsync', '未记录')} |")
        source_rows = []
        for file, record, values in runs:
            path = relative(file, out)
            stats = [values[k] for k in ("fps", "p50", "p95", "p99", "max")]
            detailed_rows.append(f"| {label} | [{file.parent.name}]({link(path)}) | " + " | ".join(map(number, stats))
                                 + f" | {values['over33']}/{values['intervals']} | {values['over50']}/{values['intervals']} |")
            source_rows.append({"file": path, "metadata": metadata(record), "metrics": values})
        result["groups"][group] = {"label": label, "metadata": identities[idx], "medians": aggregation, "runs": source_rows}
    lines = [
        "# 黑林隘道原生回放对照", "", "## 拖镜帧间隔", "",
        "以下为应用帧循环的采样。FPS 采用有效间隔数除以总时长。"
        "分位数使用最近秩法，汇总取各轮指标的中位数，最大值一栏也按各轮最大值取中位数。"
        "屏幕实际显示时刻需要独立的显示链路追踪。", "", table_header, rule, *summary_rows, "",
        "| 实现 | 计时来源 | 后端 | 垂直同步 |", "|---|---|---|---|", *descriptions, "",
        "## 逐轮原始记录", "", table_header, rule, *detailed_rows, "",
        "## 同机位截图", "", "| 机位 | RGB 平均绝对误差（0–255） | 任一通道相差超过 12 的像素 | 画面 |",
        "|---|---:|---:|---|",
    ]
    for pose, pair in comparison.items():
        lines.append(f"| {pose} | {pair['meanAbsoluteRgbError']:.3f} | "
                     f"{pair['pixelsAnyChannelDifferenceOver12Percent']:.3f}% | "
                     f"[并排]({pose}-pair.png) · [差异 ×4]({pose}-diff.png) · "
                     f"[旧版原图]({link(pair['reference'])}) · [原生原图]({link(pair['native'])}) |")
    lines += ["", "像素误差按原分辨率 RGB 计算。并排预览缩放显示，差异图放大四倍亮度。"
              "需要结合材质、动画、阴影、雾和镜头是否一致解释性能差异。", "",
              "已从两边原始记录核对的字段为 " + (", ".join(k for k, ok in observed.items() if ok) or "无") + "。"
              "字段值、逐轮 CPU 计时、三个最长帧的镜头时间和两张原图的校验和见 [report.json](report.json)。"]
    (out / "report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    (out / "report.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(out / "report.md")


if __name__ == "__main__":
    main()
