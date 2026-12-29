"""Private desktop tail-frame and audio reconnection trial.

node tools/job-lock/cli.mjs run --resource gpu --name battle-tail -- python -X utf8 tools/desktop-review/field_trial.py throng --out tmp/battle-tail

Outputs raw post-present timings and the exact match config, not an FPS-derived
estimate. --passes adds an instrumented diagnostic run; keep that separate.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from hashlib import file_digest
import json
import math
import os
from pathlib import Path
import re
import sys
import time
from types import SimpleNamespace
import wave

import field_muster
import field_match

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools" / name) for name in ("desktop-playtest", "desktop-probe", "qa-desktop")]


def fixture(case):
    n = 64 if case == "army" else 40
    nations = {
        "army": ["aegis_kingdom", "aurelian_empire", "xuanyao_dynasty", "steppe_khanate"],
        "siege": ["aegis_kingdom", "aurelian_empire", "steppe_khanate"],
        "throng": ["aegis_kingdom", "frostwolf_jarldom"],
        "ward": ["aegis_kingdom", "frostwolf_jarldom"],
        "civic": ["aegis_kingdom", "frostwolf_jarldom"],
    }[case]
    players = [dict(playerId=i, name=f"席位 {i+1}", civId=civ, team=(i % 2 if case == "army" else i)+1,
                    colorIndex=i, isAI=False) for i,civ in enumerate(nations)]
    field = dict(formatVersion=1, id=case, templateId=case, name="回归场", seed=1221, width=n, height=n,
                 elevation=[0]*(n*n), playerStarts=[], placements=[], triggers=[],
                 terrain=["meadow" if (x*19+y*13)%17 < 3 else "grass" for y in range(n) for x in range(n)])

    def put(owner, kind, x, y, facing=None):
        yaw = (180 if owner%2 else 0) if facing is None else facing
        field["placements"].append(dict(defId=kind, ownerId=owner, tileX=x, tileY=y, facingMilliDeg=yaw*1000))

    if case == "civic":
        # The central four fit the near camera. Outer stalls exercise both
        # compact market designs and the address-selected covered arcade.
        put(0,"castle",4,34)
        put(1,"castle",34,4)
        for kind,sites in (
            ("town_center",[(18,18),(12,12)]),
            ("market",[(23,18),(18,28),(12,28),(20,14)]),
            ("barracks",[(18,23),(25,13),(28,24)]),
            ("blacksmith",[(23,23),(12,18),(23,28)]),
            ("house",[(14,22),(14,25),(17,13),(11,22),(11,25),(27,28),(30,14)]),
            ("villager",[(16,21),(20,21),(25,20),(19,25),(23,16)]),
        ):
            for x,z in sites:
                put(0,kind,x,z,90 if x<27 else 0)
        # The 4x3 plan, unlike a rotated 3x3 plot, opens a public street.
        put(0,"market",28,18,90)
        field["placements"][-1].update(footprintTilesX=4, footprintTilesY=3)
        for x,z in [(10,15),(16,16),(27,15),(32,22),(17,27),(10,30),(27,31)]:
            put(-1,"oak_tree",x,z)
    elif case == "ward":
        # Real buildable lots on both sides of a market lane. No extra scenery
        # in the asset root; the client chooses tier, neighbours and frontage.
        put(0, "castle", 4, 34)
        put(1, "castle", 34, 4)
        put(0, "town_center", 14, 14, 90)
        put(0, "market", 20, 14, 90)
        put(0, "mill", 25, 14, 90)
        for x in (11, 14, 17, 20, 23, 26, 29):
            for z in (18, 22, 25, 28):
                put(0, "house", x, z, 90 if z in (18, 25) else 0)
        for x, z in ((14, 20), (20, 20), (24, 20), (18, 16)):
            put(0, "villager", x, z, 90)
        for x, z in ((11, 14), (16, 20), (26, 20), (29, 14), (22, 24), (12, 24)):
            put(-1, "oak_tree", x, z)
    elif case == "siege":
        for owner,kind,x,y,crew in [(1,"house",13,16,1),(1,"stone_wall",20,18,2),(2,"house",25,17,3)]:
            put(owner,kind,x,y,90)
            for i in range(crew):
                put(0,"battering_ram",x+i,y+(3 if kind=="house" else 2),270)
            if kind == "stone_wall":
                for xx in [18,19,21,22]:
                    put(owner,"stone_wall",xx,y,90)
        for i in range(3):
            put(i,"castle",3+12*i,32)
    else:
        large = case == "army"
        for i in range(len(players)):
            edge = n//2
            start = (16+16*(i//2)) if large else 13
            kinds = ["spearman", "militia", "archer", "skirmisher"]
            if large:
                kinds.extend(["archer", "spearman"])
            for rank,kind in enumerate(kinds):
                for row in range(16 if large else 14):
                    put(i,kind,edge+rank if i%2 else edge-1-rank,start+row)
            put(i,"castle",n-8 if i%2 else 3,start+10 if large else 30)
        if large:
            for x in range(22,42):
                put(1,"stone_wall",x,13,90)
                put(2,"battering_ram",x,15,270)
    return dict(ruleset="desktop_v1", seed=1221, map=field, players=players, retainHistory=True,
                revealMode="visible", startingAge="feudal", maxPopulationCap=250)


def distribution(values):
    ordered = sorted(values)
    if not ordered:
        return None
    out = {f"p{p}":round(ordered[math.ceil(len(ordered)*p/100)-1], 3) for p in (50,95,99,100)}
    return dict(n=len(ordered), **out)


def presents(log):
    """An interval belongs to its ending presentation; each batch is timestamped at its end."""
    result = []
    for stamp, data in re.findall(r"EMPIRE_FRAME_US end_unix_us=(\d+) intervals=(\[[\d, ]*\])", log):
        stamp = int(stamp)
        batch = []
        for delta in reversed(json.loads(data)):
            batch.append((stamp,delta))
            stamp -= delta
        result.extend(reversed(batch))
    return result


def input_latency(actions, log):
    inputs = [json.loads(line[19:]) for line in log.splitlines() if line.startswith("EMPIRE_INPUT_FRAME ")]
    delays, seen = [], set()
    for command in actions:
        if command["action"] != "right":
            continue
        release = command["releasedUs"]
        for p in inputs:
            echo = p.get("echo")
            if echo and echo["seq"] not in seen and release <= p["publishedUs"] < release+350000:
                seen.add(echo["seq"])
                delays.append((p["publishedUs"]-release)/1000)
                break
    return {"selected":max((len(p["selected"]) for p in inputs),default=0),
            "publishedAfterReleaseMs":distribution(delays)}


def movement(session, size, mode):
    import win32
    actions = []
    scale = size[0]/1280
    def px(x):
        return round(scale*x)

    def call(name, *args):
        hwnd = session.owned()
        if name == "right":
            release = win32.click(hwnd,*args,button="right")
        else:
            release = getattr(win32,name)(hwnd,*args)
        actions.append(dict(action=name, args=args, releasedUs=release or time.time_ns()//1000))

    if mode == "orders":
        call("drag",px(290),px(118),px(970),px(522))
        for i in range(12):
            time.sleep(.36)
            call("right", px(438+65*(i%5)), px(322+42*(i%3)))
    elif mode == "pan":
        for _ in range(3):
            for key,steps in [("RIGHT",-4),("LEFT",4)]:
                call("wheel",px(640),px(360),steps)
                call("key",key,490)
                time.sleep(.40)
    return actions


def audio_segments(folder,log):
    segments = []
    for path in sorted(folder.glob("*.wav")):
        with wave.open(str(path)) as wav:
            segments.append(dict(file=path.name,frames=wav.getnframes(),hz=wav.getframerate(),
                                 channels=wav.getnchannels()))
    states = re.findall(r"EMPIRE_AUDIO_DEVICE (state=[^\r\n]+)",log)
    endings = re.findall(r"EMPIRE_MIX_END ([^\r\n]+)",log)
    return dict(segments=segments,states=states,endings=endings)


def startup(log):
    stamps = [(phase, datetime.fromisoformat(stamp)) for stamp, phase in
              re.findall(r"(\d{4}-\d{2}-\d{2}T\S+Z).*?EMPIRE_STARTUP phase=(\w+)", log)]
    # Bevy announces a new first_present on every swapchain resize,
    # including minimize/restore. A later surface is not another boot.
    phases = {}
    for phase, at in stamps:
        phases.setdefault(phase, round((at - stamps[0][1]).total_seconds()*1000, 1))
    # Handoff is a paused-host measurement, not the ready probe or a visible-frame promise.
    handoff = re.search(r"Battlefield handoff after ([0-9.]+)s", log)
    if handoff:
        phases["battlefieldHandoff"] = round(float(handoff[1])*1000, 1)
    return phases


def gpu_request(log, adapter, backend):
    """Bevy silently falls back if a name is missing; driver text is not the adapter."""
    match = re.search(r"\bgpu: ([^\r\n]+?) · backend (\w+)\b", log)
    actual, api = match.groups() if match else (None, None)
    matches = bool(match and (not adapter or adapter.casefold() in actual.casefold())
                   and (not backend or api.casefold() == backend.casefold()))
    return dict(requested=adapter, backend=backend, name=actual, actualBackend=api, matched=matches)


def summarize(out, options, start, finish, pid_samples, match, actions, log):
    all_frames = presents(log)
    values = [dt/1000 for stamp,dt in all_frames if start <= stamp-dt and stamp <= finish]
    # A heavily loaded host may have emitted several periodic samples before
    # the probe got scheduled. Their shared read timestamp belongs to the
    # latest state, not to a backlog of earlier paused or initial ticks.
    latest = {s["unixUs"]: s for s in match if start <= s["unixUs"] <= finish}
    field = [s for s in latest.values() if not s["paused"]]
    if not values or len(field) < 2:
        raise RuntimeError("Missing post-present intervals or live tick samples; verify probe and binary")
    a, b = field[0], field[-1]
    elapsed = (b["unixUs"]-a["unixUs"])/1e6
    meters = [s for s in pid_samples if start <= s["unixUs"] <= finish]
    peaks = {key:max(s[key] for s in meters if key in s) for key in
             ("privateMiB","workingMiB","gpuDedicatedMiB","gpuSharedMiB") if any(key in s for s in meters)}
    if len(meters) >= 2:
        peaks["meanProcessCores"] = round(1000*(meters[-1]["cpuMs"]-meters[0]["cpuMs"])/
                                          (meters[-1]["unixUs"]-meters[0]["unixUs"]),2)
    peaks["gpu3dPct"] = distribution([s["gpu3dPct"] for s in meters if "gpu3dPct" in s])
    frame = dict(ms=distribution(values),over16ms=sum(t>16.667 for t in values),over33ms=sum(t>33.333 for t in values))
    raw = dict(boundsUs=[start,finish],allPresentUs=all_frames,counters=pid_samples,simulation=match,actions=actions)
    (out/"raw.json").write_text(json.dumps(raw,separators=(",",":")),"utf8")
    summary = dict(frame=frame,pidResources=peaks,input=input_latency(actions,log),startupMs=startup(log),
                   tickRange=[a["tick"],b["tick"]],tickRate=round((b["tick"]-a["tick"])/elapsed,2),
                   entities=[a["entities"],b["entities"]],map=a["map"],speed=a["speed"],
                   graphics=re.findall(r"graphics quality: (\w+)",log),ground=re.findall(r"ground: ([^\r\n]+)",log),
                   adapter=re.findall(r"\bgpu: ([^\r\n]+)",log)[:1],
                   errors=[l for l in log.splitlines() if re.search(r"ERROR|panicked|Shader error",l)][:6])
    summary["formation"] = dict(
        tiers=[dict(mesh=mesh, tier=int(tier), faces=int(faces), pixelsPerTile=float(density))
               for mesh, tier, faces, density in re.findall(
                   r"guard (\S+) tier=([0-3]) faces=(\d+) pixels_per_tile=([\d.]+)", log)],
        variants=[dict(mesh=mesh, fullFaces=int(near), farFaces=int(far), cpuUs=int(cost))
                  for mesh, near, far, cost in re.findall(r"formation detail (\S+) (\d+) -> (\d+) faces cpu_us=(\d+)", log)],
        changes=re.findall(r"formation far=\w+ pixels_per_tile=[\d.]+", log))
    if options.outage:
        summary["audio"] = audio_segments(out,log)
    if options.passes:
        (out/"diagnostics.log").write_text("\n".join(l for l in log.splitlines() if
            re.search("EMPIRE_CPU_|EMPIRE_GPU_PASSES|EMPIRE_GPU_WORK|EMPIRE_RENDER_PHASES", l)),"utf8")
    return summary


def run(o):
    from session import Session
    import runtime, win32
    from field_counters import Counters
    folder = Path(o.out).resolve()
    if not folder.is_relative_to((ROOT/"tmp").resolve()):
        raise ValueError("Provide a new directory under tmp/")
    folder.mkdir(parents=True)
    size = tuple(map(int,o.size.split("x")))
    session = Session(folder,{},o.case)
    session.profile.mkdir()
    env = [f"APPDATA={session.profile}","EMPIRE_ASSET_WATCH=0","EMPIRE_PROBE_INPUT=1",
           "EMPIRE_PROBE_TRACE=1","EMPIRE_MATCH_PROBE=1","EMPIRE_PROBE_FPS=1","EMPIRE_FRAME_US=1",
           f"EMPIRE_GRAPHICS={o.quality}",f"EMPIRE_AUDIO={int(not o.mute)}",
           f"EMPIRE_WEBVIEW2_HUD={int(not o.no_hud)}"]
    ranks = o.case in field_muster.TEAMS
    hold = getattr(o, "hold", False)
    if hold and not ranks:
        raise ValueError("--hold is only for wings, sun or desert")
    live = None
    if getattr(o, "limit", 0):
        prefs = session.profile/"ProjectEmpire"/"player-settings.json"
        prefs.parent.mkdir()
        prefs.write_text(json.dumps({"frameLimit": o.limit}), "utf8")
    if o.case == "match":
        live = field_match.Match(o, ROOT/"crates/empire-client/src/host/registry.generated.json", env)
    else:
        env.append("EMPIRE_AI=off")
    if o.case == "fog":
        env.extend(["EMPIRE_MAP_SKELETON=blackwood_pass","EMPIRE_MAP_SEED=1221","EMPIRE_MAP_SEATS=2",
                    "EMPIRE_MAP_CIVS=aegis_kingdom,random"])
    elif live is None:
        registry = ROOT/"crates/empire-client/src/host/registry.generated.json"
        if ranks:
            match_config = field_muster.arrange(fixture("army"), o.case, hold)
            if hold:
                registry = field_muster.durable_copy(match_config, registry, folder)
            focus = "50,49.5" if hold else "32,31.5"
            env.extend(["EMPIRE_LAB_FOCUS="+focus, "EMPIRE_SPEED=1"])
        else:
            match_config = fixture(o.case)
        (folder/"scenario.json").write_text(json.dumps(match_config,ensure_ascii=False),"utf8")
        env.extend(["EMPIRE_CONTENT_REGISTRY="+str(registry),
                    "EMPIRE_MATCH_CONFIG="+str(folder/"scenario.json")])
        if o.case=="siege":
            env.append("EMPIRE_SPEED=2")
    env.append(f"EMPIRE_LAB_ZOOM={o.zoom:g}")
    if o.case in ("ward","civic"):
        env.append("EMPIRE_LAB_FOCUS=20,20")
    if o.passes:
        env.append("EMPIRE_GPU_PASSES=1")
    env.append("RUST_LOG=info,wgpu=warn,naga=warn,empire_client::hud=debug,empire_client::render::formation=debug")
    if o.full_formation:
        env.append("EMPIRE_LAB_FULL_FORMATION=1")
    if o.png:
        env.append("EMPIRE_TEST_GROUND_PNG=1")
    if o.outage:
        env.extend(["EMPIRE_AUDIO_TEST_OUTAGE_MS="+o.outage,"EMPIRE_MIX_SECONDS=8",
                    "EMPIRE_MIX_CAPTURE="+str(folder/"mix.wav")])
    for key in list(os.environ):
        if key.startswith("EMPIRE_") and key not in ("EMPIRE_PROBE_EXE","EMPIRE_JOB_LOCK_LEASE"):
            del os.environ[key]
    monitor, start, movement_task, match, samples = None,None,None,[],[]
    first = time.monotonic()
    with ThreadPoolExecutor(max_workers=1) as pool:
        try:
            args = SimpleNamespace(size=size,scale=1,timeout=80,env=env)
            if o.backend:
                args.backend, args.clean_sdk, args.adapter = o.backend, True, o.adapter
            elif o.adapter:
                env.append("WGPU_ADAPTER_NAME="+o.adapter)
            session.game = runtime.launch(args,win32)
            session.run = Path(session.game["log"]).parent
            session.stream = Path(session.game["log"]).open("rb")
            session.owned()
            monitor = Counters(session.game["pid"], include_hud=True)
            with (session.run/"empire-client.exe").open("rb") as exe:
                binary = file_digest(exe,"sha256").hexdigest()
            print("Client",binary[:12],session.game["log"],flush=True)
            deadline = time.monotonic()+(100 if live else 40)
            next_sample = 0
            while True:
                now = time.time_ns()//1000
                for line in session.lines():
                    if line.startswith("EMPIRE_MATCH_SAMPLE "):
                        sample=json.loads(line[20:])
                        match.append(dict(unixUs=now,**sample))
                        # A HUD-free host may already have advanced while its
                        # window is attaching. Anchor all motions to 4 seconds of
                        # actual play, not four seconds after finding the HWND.
                        # The mixed columns need their first volleys and all 16 models loaded.
                        target = 200 if ranks else round(80*sample["speed"])
                        if live:
                            target = live.sample(match[-1], lambda: win32.key(session.owned(), "P", 90))
                        if not sample["paused"] and start is None and sample["tick"] >= target:
                            start = now
                            finish = start + int(o.seconds * 1_000_000)
                if start is None and time.monotonic()>deadline:
                    raise RuntimeError("The match never became active: "+session.game["log"])
                if now >= next_sample:
                    samples.append(dict(unixUs=now, **monitor.sample()))
                    next_sample = now+500000
                if start is not None:
                    if now>=start and movement_task is None:
                        movement_task = pool.submit(movement,session,size,o.motion)
                    if now>finish+1300000:
                        break
                time.sleep(.009)
            actions = movement_task.result()
            session.screenshot("after")
        finally:
            if movement_task is not None:
                pool.shutdown(wait=True)
            if monitor:
                monitor.close()
            session.close()
    logfile = session.run/"game.log"
    log = logfile.read_text(encoding="utf8",errors="replace")
    report = summarize(folder,o,start,finish,samples,match,actions,log)
    if live:
        report["match"] = live.receipt(match, log)
    if ranks:
        field_muster.check(report, folder, registry, hold)
    if o.adapter or o.backend:
        check = gpu_request(log, o.adapter, o.backend)
        report["gpuRequest"] = check
        if not check["matched"]:
            report["errors"].append(f"GPU not confirmed (missing, fallback, or incompatible): {check}")
    report.update(binary=binary,log=str(logfile),options=vars(o),wallS=round(time.monotonic()-first,3))
    (folder/"report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),"utf8")
    print(json.dumps(report,ensure_ascii=False))
    if report["errors"] or report["graphics"][-1:] != [o.quality] or report["tickRate"] <= 0:
        raise RuntimeError("Invalid trial")
    if o.png and not any("0 BC7, 12 PNG" in g for g in report["ground"]):
        raise RuntimeError("Terrain fallback not exercised")
    if o.motion == "orders":
        echoes = report["input"]["publishedAfterReleaseMs"]
        if not report["input"]["selected"] or not echoes or echoes["n"] != 12:
            raise RuntimeError("Not all 12 commands produced selection and order feedback")
    if o.outage:
        a = report["audio"]
        states = [s.split()[0] for s in a["states"]]
        required = ["state=missing","state=ready"] if o.outage.startswith("0:") else [
            "state=ready","state=lost","state=missing","state=ready"]
        for state in required:
            states = states[states.index(state)+1:]
        if not a["endings"] or not all("clippedSamples=0" in s for s in a["endings"]):
            raise RuntimeError("Incomplete audio sample or clipping")
        resumed = "mix.resumed.wav" if "state=lost" in required else "mix.wav"
        expected = 1 if resumed == "mix.resumed.wav" else 0
        if len(a["segments"]) != expected+1 or len(a["endings"]) != expected+1:
            raise RuntimeError("Unexpected number of recordings or output switches")
        if not any(f"complete=true segment={expected}" in s and "peak=0.00000" not in s for s in a["endings"]):
            raise RuntimeError("No returning mix")
        clip = next(segment for segment in a["segments"] if segment["file"] == resumed)
        if (clip["frames"], clip["channels"], clip["hz"]) != (8*48000, 2, 48000):
            raise RuntimeError("Returning stream is not a complete 8 s stereo mix")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case",choices=["throng","siege","army","fog","match","ward","civic",*field_muster.TEAMS])
    parser.add_argument("--checkpoint", help="Resume an autonomous .empire-lab image for match")
    parser.add_argument("--seat", type=int, help="Observer's player ID in a checkpoint")
    parser.add_argument("--focus", help="Match camera focus x,z")
    parser.add_argument("--limit", type=int, choices=[0,30,60,90,120], default=0, help="Private client FPS setting")
    parser.add_argument("--hold", action="store_true", help="Isolated 40x HP load fixture for wings, sun or desert")
    parser.add_argument("--out",required=True)
    parser.add_argument("--size",choices=["1280x720","1920x1080"],default="1280x720")
    parser.add_argument("--adapter", type=str.strip, help="Require an actual GPU name containing this text")
    parser.add_argument("--backend", choices=["vulkan","dx12"], help="Require a backend in a clean SDK child")
    parser.add_argument("--quality",choices=["low","medium","high"],default="low")
    parser.add_argument("--motion",choices=["still","orders","pan"],default="still")
    parser.add_argument("--zoom", type=float, help="Initial orthographic height in tiles (lab only)")
    parser.add_argument("--seconds",type=int,default=12,choices=range(8,91),metavar="8..90")
    parser.add_argument("--outage",help="Simulate no game output e.g. 6000:2500 or 0:2000 (start:duration ms)")
    parser.add_argument("--full-formation", action="store_true", help="A/B control: keep full infantry geometry at distance")
    for option in ("passes","no-hud","mute","png"):
        parser.add_argument("--"+option,action="store_true")
    options=parser.parse_args()
    try:
        field_match.validate(options)
    except ValueError as error:
        parser.error(str(error))
    if options.hold and options.case not in field_muster.TEAMS:
        parser.error("--hold is only for wings, sun or desert")
    if options.zoom is None:
        options.zoom = 7.8 if options.case in field_muster.TEAMS else {"fog": 19, "army": 25}.get(options.case, 17)
    if not math.isfinite(options.zoom) or options.zoom <= 0:
        parser.error("--zoom must be finite and positive")
    if options.adapter is not None and (not options.adapter or not options.adapter.isprintable()):
        parser.error("--adapter needs a nonempty, single-line GPU name")
    if options.outage and options.mute:
        parser.error("--outage requires audio")
    if options.outage and not re.fullmatch(r"(0|[1-9]\d*):[1-9]\d*", options.outage):
        parser.error("--outage needs start:duration in whole milliseconds")
    run(options)
