"""Generate the offline Blackwood live-simulation report from measured runs."""

import argparse
import hashlib
import json
import shutil
from pathlib import Path
from statistics import median
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile

from compare import load_runs, percentiles
from dashboard import add_group, check_cameras, compare_views, describe, escape, make_preview, raw_rows, summary_rows


def json_read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def audit_run(record, old_client, expected, host=None):
    if old_client:
        host = record.get("host", {})
        live = record["final"]["live"]
        start, end = live["startTick"], live["endTick"]
        hashes = [(end, live["stateHash"])]
        ticks = live["clock"]
        decisions = [s["decisions"] for s in sorted(live["seats"], key=lambda s: s["playerId"])]
        orders = [s["proposed"] for s in sorted(live["seats"], key=lambda s: s["playerId"])]
        tick_times = [t["endMs"] - t["beginMs"] for t in ticks]
        elapsed = live["finalSnapshotSeconds"]
        at_deadline = live["tickAtBoundary"]
        projection = None
        clock_driver = live.get("clockDriver", "camera")
    else:
        live = record["simulation"]
        start, end = live["startTick"], live["finalTick"]
        ticks = live["ticks"]
        hashes = [(start, live["startHash"])] + [(t["tick"], t["stateHash"]) for t in ticks]
        if live["finalHash"] != expected[end] or live["targetTps"] != 20:
            raise ValueError("Mismatched native simulation end or tick rate")
        decisions = [v - initial for v, initial in zip(ticks[-1]["aiDecisions"], live["aiDecisionsAtStart"], strict=True)]
        orders = [v - initial for v, initial in zip(ticks[-1]["aiCommands"], live["aiCommandsAtStart"], strict=True)]
        tick_times = [t["stepMs"] for t in ticks]
        elapsed = ticks[-1]["appliedMs"] / 1000
        at_deadline = live["lastRenderedTickAtDeadline"]
        clock_driver = "independent Rust tick clock"
        projection = {"worldMin": min(t["worldEntities"] for t in ticks),
                      "worldMax": max(t["worldEntities"] for t in ticks),
                      "missingModelsMax": max(t["missingModels"] for t in ticks),
                      "maxTickLag": live["maxTickLag"]}
    if start not in expected or end not in expected:
        raise ValueError(f"Missing oracle for simulation {start}–{end}")
    if [t["tick"] for t in ticks] != list(range(start + 1, end + 1)):
        raise ValueError(f"Simulation missed a tick in {start}–{end}")
    for tick, checksum in hashes:
        if expected[tick] != checksum:
            raise ValueError(f"State diverged at {tick}: expected {expected[tick]}, got {checksum}")
    if len(decisions) != 6 or len(orders) != 6 or min(decisions) <= 0:
        raise ValueError(f"Expected to observe all six AI controllers: {decisions}")
    return {"start":start, "end":end, "stateHash":expected[end], "matchedHashes":len(hashes),
            "ticks":len(ticks), "atBoundary":at_deadline, "elapsed":elapsed, "decisions":decisions, "orders":orders,
            "deliveredTps":len(ticks)/elapsed, "clockDriver":clock_driver, "stepP99":percentiles(tick_times)["p99"],
            "projection":projection, "host":host or {}}


def telemetry_table(groups, audits):
    rows = []
    for group in groups:
        for round_id, entry in enumerate(audits[group["key"]], start=1):
            host = entry["host"]
            before = host.get("systemTotalCpuPctBefore", host.get("backgroundCpuPctBeforeLaunch"))
            during = host.get("systemTotalCpuPctDuring", host.get("timedCpuPercent"))
            available = host.get("minimumTimedAvailableMiB")
            if available is None and host.get("freeMemoryBytes") is not None:
                available = host["freeMemoryBytes"] / 2**20
            cpu = f"{before:.0f}%" if before is not None else "—"
            cpu += f" / {during:.0f}%" if during is not None else " / —"
            memory = f"{available:.0f}" if available is not None else "—"
            rows.append(f"<tr><td>{escape(group['title'])}</td><td>{round_id}</td><td>{entry['ticks']}</td>"
                        f"<td>{entry['atBoundary']}</td><td>{entry['elapsed']:.3f}</td>"
                        f"<td>{entry['deliveredTps']:.2f}</td><td>{cpu}</td><td>{memory}</td>"
                        f"<td>{sum(entry['decisions'])}</td><td>{sum(entry['orders'])}</td>"
                        f"<td>{entry['stateHash']}</td></tr>")
    headers = ["实现", "轮次", "执行 tick 数", "8 秒边界观察到的 tick", "终点快照到达 s",
               "交付 TPS", "系统 CPU 开始前 / 采样中", "可用内存 MiB", "六席决策次数", "六席提议指令", "终点状态哈希"]
    return ('<section><h2>模拟与 AI 实测</h2><div class="scroll"><table><thead><tr>'
            + "".join(f"<th>{h}</th>" for h in headers) + "</tr></thead><tbody>"
            + "".join(rows) + "</tbody></table></div><p class='caption'>旧版由游戏原有的 50 ms Worker 定时器推进，"
             "原生版由独立的 Rust 20 TPS 时钟推进。系统 CPU 包含游戏与后台作业，"
             "内存列为旧端采样结束时的可用量、原生端采样期间的一秒样本最小值。</p></section>")


def machine_run(raw, out, key):
    host_file = raw.with_name("host.json")
    host = json_read(host_file) if host_file.is_file() else {}
    load_file = raw.with_name("system-load.json")
    if load_file.is_file():
        load = json_read(load_file)
        for field in ("timedCpuPercent", "minimumTimedAvailableMiB"):
            host[field] = load[field]
        filename = f"data/{key}-system-load.json"
        shutil.copyfile(load_file, out / filename)
        host["loadFile"] = filename
    return host


def long_run(directory, out, expected):
    loaded = load_runs(directory)
    if len(loaded) != 1:
        raise ValueError("Expected one full-length native run")
    raw, record, stats = loaded[0]
    measured = audit_run(record, False, expected, machine_run(raw, out, "full"))
    if measured["start"] != 0 or measured["end"] != max(expected):
        raise ValueError("Full-match record does not span the reference")
    shutil.copyfile(raw, out / "data/full-native.json")
    message = (f"从开局到第 {measured['end']} tick 连续采样 {stats['measuredSeconds']:.2f} 秒，"
               f"共 {stats['intervals']:,} 个帧间隔。平均 {stats['fps']:.2f} FPS，"
               f"P95 {stats['p95']:.2f} ms，P99 {stats['p99']:.2f} ms，最慢 {stats['max']:.2f} ms。"
               f"其中 {stats['over33']} 次超过 33.3 ms，{stats['over50']} 次超过 50 ms。"
               f"摄像机每 8 秒沿同一路径往返，全部 {measured['matchedHashes']} 个权威状态哈希均已核对。"
               f"此轮采用较早的模型目录，全程单 tick 最多 {measured['projection']['missingModelsMax']} 个实体使用替代显示。"
               "三轮 DX12 短窗使用最终发行包，资料分列。")
    return (f'<section><h2>原生端整段录像持续运行</h2><p>{message} '
            '<a href="data/full-native.json">逐帧与逐 tick 原始数据</a></p></section>',
            {"metrics":stats, "simulation":measured, "file":"data/full-native.json"})


def paired_film(out, expected, fixture_sha):
    path = out / "film/pair.json"
    if not path.is_file():
        return ""
    info = json_read(path)
    for key in ("reference", "native"):
        movie = info[key]
        if movie["fixtureSha256"] != fixture_sha or movie["frames"] != 96 or movie["fps"] != 12:
            raise ValueError(f"{key}: film configuration differs from the timed battle")
        indices = movie["indices"]
        if len(indices) != 96:
            raise ValueError(f"{key}: missing offline frame states")
        for index, pose in enumerate(indices):
            tick = 7180 + index * 20 // 12
            if pose["index"] != index or pose["tick"] != tick or pose["hash"] != expected[tick]:
                raise ValueError(f"{key}: film frame {index} does not match oracle tick {tick}")
    file = "film/" + info["file"]
    if not (out / file).is_file():
        raise ValueError(f"Missing {file}")
    media = (f'<video controls playsinline loop preload="metadata" src="{escape(file)}"></video>'
             if file.endswith(".mp4") else f'<img loading="lazy" src="{escape(file)}" alt="新旧端同镜头实景">')
    return ('<section class="film"><h2>8 秒同镜头分屏</h2>' + media +
            '<p class="caption">左侧为原版正式客户端，右侧为原生窗口。影片使用较早的模型目录，'
            '该 8 秒机位未发生模型降级。离线锁定 96 个镜头相位，'
            f'两侧逐帧核对了模拟 tick 和状态哈希。 <a href="{escape(file)}">打开原片</a></p></section>')


def diagnostic_rounds(runs_root, out):
    tables = []
    for key, label in [("old-game", "第一组"), ("old-game-quiet", "第二组")]:
        source = runs_root / key
        if not (source / "round-1/run.json").is_file():
            continue
        data = load_runs(source)
        links = []
        for index, (file, _, _) in enumerate(data, 1):
            filename = f"data/camera-clock-{key}-{index}.json"
            shutil.copyfile(file, out / filename)
            links.append(f'<a href="{filename}">第 {index} 轮</a>')
        p99 = median(stats["p99"] for _, _, stats in data)
        fps = median(stats["fps"] for _, _, stats in data)
        peak = max(stats["max"] for _, _, stats in data)
        arrival = max(record["final"]["live"]["finalSnapshotSeconds"] for _, record, _ in data)
        tables.append(f"<li>{label} · {fps:.2f} FPS，P99 {p99:.2f} ms，最慢帧 {peak:.2f} ms，"
                      f"最迟终点快照 {arrival:.3f} s。{' · '.join(links)}</li>")
    if not tables:
        return ""
    return ("<details><summary>早期镜头驱动的旧端采样</summary><p>这两组由绘制回调请求模拟步。"
            "正式对照使用独立的 50 ms Worker 时钟。第二组同时留下了主机总负载记录。</p><ul>"
            + "".join(tables) + "</ul></details>")


def main():
    root = Path(__file__).resolve().parents[1] / "local"
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--runs", type=Path, default=root / "live-comparison")
    cli.add_argument("--old-game", type=Path, help="historical client rounds using --live --clock worker")
    cli.add_argument("--oracle", type=Path, default=root / "live-audit/reference.ndjson")
    cli.add_argument("--actual", type=Path, default=root / "live-audit/final-host.ndjson")
    cli.add_argument("--parity", type=Path, default=root / "live-audit/parity.json")
    cli.add_argument("--out", type=Path, default=root / "live-report")
    cli.add_argument("--protocol", type=Path, default=root / "history/protocol.json")
    cli.add_argument("--full", type=Path, help="one full-length native raw run")
    cli.add_argument("--archive", action="store_true", help="build a portable ZIP of the HTML, evidence and optional film")
    args = cli.parse_args()
    out = args.out
    for directory in ("images", "data"):
        (out / directory).mkdir(parents=True, exist_ok=True)
    with args.oracle.open(encoding="utf-8-sig") as file:
        reference = [json.loads(line) for line in file if line.strip()]
    if [r["tick"] for r in reference] != list(range(7341)):
        raise ValueError("Expected oracle ticks 0 through 7340")
    expected = {r["tick"]: r["stateHash"] for r in reference}
    parity = json_read(args.parity)
    if not parity["passed"] or parity["matchedBoundaryCount"] != len(reference):
        raise ValueError("The recorded whole-match parity comparison did not pass")
    for source, target, tag in [(args.oracle, "reference.ndjson", "expected"), (args.actual, "native.ndjson", "actual")]:
        if hashlib.sha256(source.read_bytes()).hexdigest() != parity["sha256"][tag]:
            raise ValueError(f"{source}: tick series differs from its parity record")
        shutil.copyfile(source, out / "data" / target)
    shutil.copyfile(args.parity, out / "data/parity.json")
    protocol = json_read(args.protocol)
    if [expected[t] for t in (7180, 7340)] != [protocol["startHash"], protocol["endHash"]]:
        raise ValueError("Historical scene and simulation oracle disagree at the two boundaries")
    specs = [("game", "旧版完整客户端", "历史正式客户端运行模拟 Worker、六席 AI、游戏界面及渲染。",
              args.old_game or args.runs / "old-game-paired"),
             ("dx12", "原生 DX12", "Rust 窗口绘制玩家视野，独立模拟进程运行历史规则和 AI。",
              args.runs / "native-dx12"),
             ("vulkan", "原生 Vulkan", "Rust 窗口使用 Vulkan 呈现相同模拟进程提供的实时战局。",
              args.runs / "native-vulkan")]
    groups = [add_group(out, *spec) for spec in specs]
    camera = check_cameras(groups, args.protocol)
    audits = {}
    for group, spec in zip(groups, specs, strict=True):
        runs = group["rounds"]
        audits[group["key"]] = []
        for index, (run, raw) in enumerate(zip(runs, sorted(spec[-1].glob("*/run.json")), strict=True), 1):
            host = machine_run(raw, out, f"{group['key']}-{index}")
            audits[group["key"]].append(audit_run(json_read(out / run["file"]), group["key"] == "game", expected, host))
        expected_rounds = (1, 3) if group["key"] == "vulkan" else (3,)
        if len(runs) not in expected_rounds or any(s["start"] != 7180 or s["end"] != 7340 for s in audits[group["key"]]):
            raise ValueError(f"Invalid paired rounds for {group['title']}")
    baseline = audits["game"][0]
    if any(run["clockDriver"] != "worker" for run in audits["game"]):
        raise ValueError("Use historical full-game runs measured with the independent 50 ms Worker clock")
    for name, rounds in audits.items():
        for i, run in enumerate(rounds, 1):
            if run["decisions"] != baseline["decisions"] or run["orders"] != baseline["orders"]:
                raise ValueError(f"{name} round {i}: AI decisions or proposed commands differ by seat")
    diffs, featured = compare_views(groups, out), make_preview(groups, out)
    checks = paired_film(out, expected, protocol["fixtureSha256"]) + telemetry_table(groups, audits)
    full = None
    if args.full:
        section, full = long_run(args.full, out, expected)
        checks += section
    checks += diagnostic_rounds(args.runs, out)
    checks += (f'<p class="caption">已比对 {len(reference):,} 个 tick 边界，原档案的 {parity["archiveCheckpoints"]} 个校验点全部通过。'
               '旧版参考在第 0 至 7180 tick 依据原命令流重演，并在存档终点恢复实时 AI。'
               '原生端从开局只输入玩家 0 的一条托管指令，六席自主决策。'
               f'档案段 {parity["commandBundles"]} 个命令束及续局的 {parity["continuedOrdinaryAiCommandBundles"]} 个普通 AI 命令束均已核对。'
               ' <a href="data/reference.ndjson">逐 tick 旧版参考</a> · '
               '<a href="data/native.ndjson">原生端逐 tick 记录</a> · <a href="data/parity.json">一致性核对</a></p>')
    data = {"groups":groups, "diffs":diffs, "featured":featured}
    template = Path(__file__).with_name("viewer.html").read_text(encoding="utf-8")
    substitutions = {"@@IDENTITY@@":"黑林隘道 3v3 · 第 7180 至 7340 tick · 20 TPS · 1913 × 1005",
                     "@@SUMMARY@@":summary_rows(groups), "@@RAW@@":raw_rows(groups),
                     "@@SCOPE@@":"".join(describe(g) for g in groups),
                     "@@NOTES@@":("<li>每轮计时 8 秒。旧版与 DX12 的 FPS 和分位数取三轮中位数，"
                                  "Vulkan 按表中轮数单列。最慢帧与超过阈值的次数覆盖该实现的全部轮次。</li>"
                                  "<li>Chrome 记录 rAF 帧间隔，原生窗口记录 winit 帧间隔。两者测量应用侧帧节奏。</li>"
                                  "<li>图中机位分别位于第 0 秒及第 4 秒。完整客户端的 HUD 参与计时，截图另取纯场景层。</li>"
                                  "<li>城镇布局、道路与视野边界可以对齐。原生端的林冠偏浅，建筑与路面的接地细节仍有差异。</li>"),
                     "@@FILM@@":checks, "@@FIXTURE@@":protocol["fixtureSha256"],
                     "@@DATA@@":json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c"),
                     "原生战场回放对照":"实时 3v3 模拟对照", "黑林隘道原生回放对照":"黑林隘道实时 3v3 对照"}
    for key, value in substitutions.items():
        template = template.replace(key, value)
    (out / "index.html").write_text(template, encoding="utf-8")
    for group in groups:
        for run in group["rounds"]:
            del run["timeline"]
    hashes = {name:hashlib.sha256((out / name).read_bytes()).hexdigest() for group in groups for name in group["pictures"].values()}
    data.update(simulation=audits, full=full, camera=camera, imageSha256=hashes, parity=parity)
    (out / "comparison.json").write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    if args.archive:
        target = out / "Blackwood-live-comparison.zip"
        temporary = target.with_suffix(".zip.part")
        roots = [out / name for name in ("images", "data", "film") if (out / name).is_dir()]
        files = [out / name for name in ("index.html", "comparison.json", "blackwood-near-comparison.jpg")]
        files += [p for directory in roots for p in directory.iterdir() if p.is_file()]
        try:
            with ZipFile(temporary, "w") as bundle:
                for p in files:
                    method = ZIP_DEFLATED if p.suffix in (".json", ".ndjson", ".html") else ZIP_STORED
                    bundle.write(p, p.relative_to(out).as_posix(), compress_type=method, compresslevel=1)
            with ZipFile(temporary) as bundle:
                if bundle.testzip() is not None:
                    raise ValueError("Offline report archive failed its CRC check")
            temporary.replace(target)
        finally:
            temporary.unlink(missing_ok=True)
    print(out / "index.html")


if __name__ == "__main__":
    main()
