"""Build a self-contained offline report from the two reference paths and native backends."""

import argparse
import hashlib
import html
import json
import math
import shutil
import zipfile
from pathlib import Path
from statistics import median

from PIL import Image, ImageChops, ImageDraw, ImageFont, ImageStat

from compare import capture, collect_identity, load_runs, metadata


def escape(value):
    return html.escape(str(value), quote=True)


def check_cameras(groups, protocol_path):
    protocol = json.loads(protocol_path.read_text(encoding="utf-8"))
    fixture_bytes = protocol_path.with_name("fixture.json").read_bytes()
    if hashlib.sha256(fixture_bytes).hexdigest() != protocol["fixtureSha256"]:
        raise ValueError("The camera fixture does not match its protocol hash")
    fixture = json.loads(fixture_bytes)
    camera = protocol["camera"]
    origin, path = camera["origin"], camera["path"]
    if origin != fixture["origin"] or path != fixture["path"]:
        raise ValueError("Camera capture differs from the frozen fixture")
    width, height = fixture["width"], fixture["height"]

    def target(x, z):
        tx, tz = math.floor(x - 0.5), math.floor(z - 0.5)
        fx, fz = x - 0.5 - tx, z - 0.5 - tz
        def elevation(i, j):
            return 0.75 * fixture["elevation"][min(max(j, 0), height-1)*width + min(max(i, 0), width-1)]
        lower = elevation(tx,tz)*(1-fx) + elevation(tx+1,tz)*fx
        upper = elevation(tx,tz+1)*(1-fx) + elevation(tx+1,tz+1)*fx
        return [x, lower*(1-fz) + upper*fz, z]

    start = target(origin["x"], origin["z"])
    turn = target(origin["x"] + path["x"], origin["z"] + path["z"])
    expected = {"start": start, "turn": turn, "offset": camera["offset"], "orthoHeight": path["height"]}
    for group in groups:
        for run in group["rounds"]:
            m = run["metadata"]
            if m.get("fixtureSha256") != protocol["fixtureSha256"] or m.get("viewport") != protocol["viewport"]:
                raise ValueError(f"{run['file']}: fixture hash or pixel viewport differs")
            if group["key"] in ("game", "three"):
                if m.get("cameraPath") != camera:
                    raise ValueError(f"{run['file']}: reference camera configuration differs")
            else:
                actual = m.get("cameraPoses", {})
                for key, value in expected.items():
                    numbers = value if isinstance(value, list) else [value]
                    observed = actual.get(key)
                    if not isinstance(observed, list):
                        observed = [observed]
                    if len(observed) != len(numbers) or any(a is None or abs(a-b)>0.0001 for a,b in zip(observed, numbers)):
                        raise ValueError(f"{run['file']}: expected camera {key}={value}, got {actual.get(key)}")
                if m.get("sceneSeconds") != path["seconds"]:
                    raise ValueError(f"{run['file']}: native camera loop duration differs")
    return expected


def add_group(out, key, title, description, source):
    runs = load_runs(source)
    identity = collect_identity(runs)
    pictures = {}
    for pose in ("near", "far"):
        file = capture(runs, pose)
        copied = f"images/{key}-{pose}.png"
        shutil.copyfile(file, out / copied)
        with Image.open(file) as pic:
            if "viewport" in identity and list(pic.size) != identity["viewport"]:
                raise ValueError(f"{file}: screenshot differs from viewport {identity['viewport']}")
        pictures[pose] = copied
    rounds = []
    for index, (file, record, metrics) in enumerate(runs, start=1):
        copied = f"data/{key}-round-{index}.json"
        shutil.copyfile(file, out / copied)
        timeline = []
        for frame in record["frames"]:
            if frame.get("frameMs") is not None:
                phase, elapsed = frame["phase"], frame["frameMs"]
                timeline.append([round(phase, 5), round(elapsed, 3)])
        rounds.append({"file": copied, "metrics": metrics, "timeline": timeline,
                       "metadata": metadata(record)})
    keys = ("fps", "p50", "p95", "p99", "max", "pctOver33", "pctOver50")
    summary = {field: median(item["metrics"][field] for item in rounds) for field in keys}
    for field in ("intervals", "over33", "over50"):
        summary["total_" + field] = sum(item["metrics"][field] for item in rounds)
    summary["worstOverall"] = max(item["metrics"]["max"] for item in rounds)
    return {"key": key, "title": title, "description": description, "pictures": pictures,
            "metadata": identity, "rounds": rounds, "summary": summary}


def compare_views(groups, out):
    metrics = {}
    for pose in ("near", "far"):
        images = {}
        for group in groups:
            with Image.open(out / group["pictures"][pose]) as raw:
                images[group["key"]] = raw.convert("RGB")
        if len({img.size for img in images.values()}) != 1:
            raise ValueError(f"{pose}: different screenshot sizes")
        for index, left in enumerate(groups):
            for right in groups[index + 1:]:
                a, b = left["key"], right["key"]
                diff = ImageChops.difference(images[a], images[b])
                red, green, blue = diff.split()
                histogram = ImageChops.lighter(ImageChops.lighter(red, green), blue).histogram()
                metrics[f"{pose}:{a}:{b}"] = {
                    "mae": sum(ImageStat.Stat(diff).mean) / 3,
                    "over12": 100 * sum(histogram[13:]) / sum(histogram),
                }
    return metrics


def make_preview(groups, out):
    reference = groups[0]
    featured = next((g for g in groups if g["key"].startswith("extra-") and "DX12" in g["title"].upper()),
                    next((g for g in groups if g["key"] == "dx12"), groups[2]))
    width = 800
    with Image.open(out / reference["pictures"]["near"]) as first:
        height = round(first.height * width / first.width)
    sheet = Image.new("RGB", (width*2, height+42), (27, 33, 29))
    draw = ImageDraw.Draw(sheet)
    try:
        font = ImageFont.truetype("msyh.ttc", 18)
        labels = [reference["title"], featured["title"]]
    except OSError:
        font = ImageFont.load_default(size=18)
        labels = ["Original game", featured["metadata"].get("backend", "Rust + wgpu")]
    for i, (group, label) in enumerate(zip((reference, featured), labels)):
        with Image.open(out / group["pictures"]["near"]) as view:
            scaled = view.convert("RGB").resize((width, height), Image.Resampling.LANCZOS)
            sheet.paste(scaled, (i*width, 42))
        draw.text((i*width + 14, 6), label, font=font, fill=(240, 241, 223))
    sheet.save(out / "blackwood-near-comparison.jpg", quality=94, subsampling=0)
    return featured["key"]


def summary_rows(groups):
    rows = []
    for group in groups:
        s = group["summary"]
        columns = [group["title"], str(len(group["rounds"])), f"{s['fps']:.1f}"]
        columns += [f"{s[k]:.2f}" for k in ("p50", "p95", "p99", "worstOverall")]
        columns += [f"{s[k]} ({100*s[k]/s['total_intervals']:.2f}%)" for k in ("total_over33", "total_over50")]
        rows.append("<tr>" + "".join(f"<td>{escape(c)}</td>" for c in columns) + "</tr>")
    return "\n".join(rows)


def raw_rows(groups):
    rows = []
    for group in groups:
        for index, run in enumerate(group["rounds"], start=1):
            stats = run["metrics"]
            cpu = stats["cpuMs"]
            cpu_p99 = f"{cpu['p99']:.2f}" if cpu else "—"
            rows.append(f"<tr><td>{escape(group['title'])}</td><td>{index}</td>"
                        f"<td>{stats['intervals']}</td><td>{stats['measuredSeconds']:.2f}</td>"
                        f"<td>{stats['p99']:.2f}</td><td>{cpu_p99}</td>"
                        f"<td>{stats['over33']}</td><td>{stats['over50']}</td>"
                        f"<td><a href='{run['file']}'>原始 JSON</a></td></tr>")
    return "\n".join(rows)


def describe(group):
    m = group["metadata"]
    adapter = m.get("adapter")
    if isinstance(adapter, dict):
        adapter = adapter.get("description") or adapter.get("vendor")
    details = [adapter, m.get("backend"), m.get("presentMode"), m.get("terrainVariant"), m.get("timingSource")]
    if m.get("monitorHz"):
        details.append(f"显示器标称 {m['monitorHz']:g} Hz")
    return (f"<li><strong>{escape(group['title'])}</strong> {escape(group['description'])}"
            f"<small>{escape(' · '.join(str(item) for item in details if item))}</small></li>")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--old-game", required=True, type=Path)
    parser.add_argument("--three-replay", required=True, type=Path)
    parser.add_argument("--vulkan", type=Path)
    parser.add_argument("--dx12", type=Path)
    parser.add_argument("--extra", action="append", default=[], help="additional native quality setting as LABEL=rounds-directory")
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--protocol", type=Path,
                        default=Path(__file__).resolve().parents[1] / "local/history/protocol.json")
    parser.add_argument("--note", action="append", default=[], help="Observed visual or measurement difference")
    parser.add_argument("--archive", action="store_true", help="write a relocatable ZIP beside index.html")
    args = parser.parse_args()
    if not (args.vulkan or args.dx12):
        parser.error("supply at least one native backend")
    out = args.out
    (out / "data").mkdir(parents=True, exist_ok=True)
    (out / "images").mkdir(exist_ok=True)
    source_specs = [
        ("game", "旧版完整游戏", "历史客户端运行实时模拟、正式渲染与 HUD。截图采用同机位的纯场景层。", args.old_game),
        ("three", "Three.js 战局回放", "浏览器用冻结轨迹重放，计时覆盖回放场景的渲染。", args.three_replay),
        ("vulkan", "Rust · Vulkan", "原生窗口重放冻结轨迹，计时覆盖本后端的帧循环。", args.vulkan),
        ("dx12", "Rust · DX12", "原生窗口重放冻结轨迹，计时覆盖本后端的帧循环。", args.dx12),
    ]
    for i, value in enumerate(args.extra):
        label, separator, source = value.partition("=")
        if not label or not separator or not source:
            parser.error("--extra requires LABEL=rounds-directory")
        source_specs.append((f"extra-{i}", label, "原生窗口重放冻结轨迹，使用该行所记录的画质设置。", Path(source)))
    groups = [add_group(out, *spec) for spec in source_specs if spec[-1] is not None]
    camera_audit = check_cameras(groups, args.protocol)
    for field in ("fixtureSha256", "viewport", "tick", "stateHash", "cameraPath"):
        distinct = {json.dumps(g["metadata"][field], sort_keys=True) for g in groups if field in g["metadata"]}
        if len(distinct) > 1:
            raise ValueError(f"Conflicting {field}: {distinct}")
    identity = {}
    for g in groups:
        identity.update(g["metadata"])
    diffs = compare_views(groups, out)
    featured = make_preview(groups, out)
    notes = args.note + ["FPS 使用有效间隔数除以总采样时长。P50、P95 和 P99 取最近秩，汇总值为各轮中位数。"
                         "最慢帧和长帧计数覆盖全部采样轮次。",
                         "Chrome rAF 与 winit 帧回调记录应用端节奏。当前 Windows 令牌无法启动显示事件追踪。"
                         "各实现的 CPU 计时范围由原始记录说明。"]
    notes.append(f"核对了各轮战局哈希与像素尺寸。按冻结地图高程计算，镜头起点 {camera_audit['start']}，"
                 f"折返点 {camera_audit['turn']}，正交高度 {camera_audit['orthoHeight']} 瓦片。"
                 "原生端记录的两个目标点、相机偏移和正交高度均已逐轮复核。")
    groups_json = json.dumps({"groups": groups, "diffs": diffs, "featured": featured}, separators=(",", ":"), ensure_ascii=False)
    viewport = identity.get("viewport", [])
    parts = ["黑林隘道 3v3", f"tick {identity['tick']}" if "tick" in identity else None,
             " × ".join(str(n) for n in viewport), "往返拖镜 8 秒"]
    film_section = ""
    film_path = out / "film/pair.json"
    if film_path.is_file():
        film = json.loads(film_path.read_text(encoding="utf-8"))
        if film["native"].get("fixtureSha256") != identity.get("fixtureSha256"):
            raise ValueError("The film and timed measurements use different battle recordings")
        file = escape("film/" + film["file"])
        player = (f'<video controls playsinline loop preload="metadata" src="{file}"></video>'
                  if file.endswith(".mp4") else f'<img loading="lazy" src="{file}" alt="左右并排的同相位战场回放">')
        film_section = (f'<section class="film"><h2>原版与原生版的八秒拖镜</h2>{player}'
                        f'<p class="caption">左侧为旧版正式游戏，右侧为原生展示版本。'
                        f'离线锁定相机与回放相位，每秒 {film["fps"]} 张，共 {film["frames"]} 张。'
                        f'拖镜长帧来自下方独立的实时采样。 <a href="{file}">打开原片</a></p></section>')
    replacements = {
        "@@IDENTITY@@": escape(" · ".join(p for p in parts if p)),
        "@@SUMMARY@@": summary_rows(groups),
        "@@RAW@@": raw_rows(groups),
        "@@SCOPE@@": "\n".join(describe(g) for g in groups),
        "@@NOTES@@": "\n".join(f"<li>{escape(n)}</li>" for n in notes),
        "@@DATA@@": groups_json.replace("<", "\\u003c"),
        "@@FIXTURE@@": escape(identity.get("fixtureSha256", "未记录")),
        "@@FILM@@": film_section,
    }
    template = Path(__file__).with_name("viewer.html").read_text(encoding="utf-8")
    for token, value in replacements.items():
        template = template.replace(token, value)
    html_path = out / "index.html"
    html_path.write_text(template, encoding="utf-8")
    artifact_hashes = {}
    for group in groups:
        for path in group["pictures"].values():
            artifact_hashes[path] = hashlib.sha256((out / path).read_bytes()).hexdigest()
    report = json.loads(groups_json)
    for group in report["groups"]:
        for run in group["rounds"]:
            del run["timeline"]  # Raw timing is preserved in the linked per-run JSON.
    report["notes"] = notes
    report["imageSha256"] = artifact_hashes
    report["cameraAudit"] = camera_audit
    (out / "comparison.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    if args.archive:
        files = ["index.html", "comparison.json", "blackwood-near-comparison.jpg", *artifact_hashes.keys()]
        files += [run["file"] for group in groups for run in group["rounds"]]
        if film_path.is_file():
            files += ["film/pair.json", "film/" + film["file"]]
        target = out / "Blackwood-camera-comparison.zip"
        temporary = target.with_suffix(".part")
        try:
            with zipfile.ZipFile(temporary, "w") as archive:
                for name in files:
                    kind = zipfile.ZIP_DEFLATED if name.endswith((".html", ".json")) else zipfile.ZIP_STORED
                    archive.write(out / name, name, compress_type=kind, compresslevel=1)
            temporary.replace(target)
        finally:
            temporary.unlink(missing_ok=True)
    print(html_path)


if __name__ == "__main__":
    main()
