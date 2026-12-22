"""Two addressed, private Windows desktops on one machine, never an internet room.

node tools/job-lock/cli.mjs run --name local-pair --resource gpu -- python -B tools/lan-check/native.py
Append --shutdown owner or --shutdown abrupt to check the two terminal messages and lobby hand-off.
Use --ten-minutes for the extended --saver case, including every committed turn.
"""
from contextlib import ExitStack, contextmanager
from datetime import datetime, timezone
import hashlib
import json
import mmap
import os
from pathlib import Path
from queue import Empty, Queue
import re
import subprocess
import sys
from threading import Thread
import time
from uuid import uuid4

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "tools" / "desktop-playtest"))
from session import Session
from receipts import require
from provenance import capture, identity, reconcile, sha
import runtime
import win32


def stamp():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def helper_digest():
    files = [Path(__file__).resolve(), HERE/"native-relay.mjs", HERE/"proxies.mjs",
             HERE/"rescue_focus.py", HERE/"native_exit.py", ROOT/"tools/desktop-playtest/lifetime.py",
             ROOT/"tools/desktop-playtest/session.py", ROOT/"tools/desktop-probe/runtime.py",
             ROOT/"tools/desktop-probe/win32.py", ROOT/"tools/qa-desktop/provenance.py"]
    for path, extension in (("tools/mp-server/src", "*.ts"), ("packages/contracts/dist", "*.js")):
        files.extend((ROOT / path).rglob(extension))
    digest = hashlib.sha256()
    for path in sorted(files):
        digest.update(path.relative_to(ROOT).as_posix().encode() + b"\0" + sha(path).encode())
    return digest.hexdigest()


@contextmanager
def local_relay(shutdown=None):
    """Only the two child processes and this private pipe see the invitation."""
    proc = subprocess.Popen(
        ["node", "--import", "tsx", HERE / "native-relay.mjs"], cwd=ROOT,
        env={**os.environ, "EMPIRE_PAIR_PIPE": "1", "EMPIRE_PAIR_EXIT": shutdown or ""},
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
        text=True, encoding="utf8", creationflags=subprocess.CREATE_NO_WINDOW)
    incoming = Queue()

    def read():
        for line in proc.stdout:
            incoming.put(line)
        incoming.put(None)

    reader = Thread(target=read, daemon=True)
    reader.start()

    def request(action=None):
        if action:
            print(action, file=proc.stdin, flush=True)
        try:
            line = incoming.get(timeout=28)
        except Empty:
            raise TimeoutError("本机中继未响应") from None
        require(line is not None, "本机中继提前结束")
        return json.loads(line)

    try:
        yield request
    finally:
        proc.stdin.close()
        try:
            code = proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            proc.terminate()
            proc.wait(timeout=5)
            raise
        finally:
            reader.join(timeout=2)
            proc.stdout.close()
        require(code == 0, "本机中继退出异常")


class Player:
    def __init__(self, folder, side, proof):
        self.side = side
        self.proof = proof
        self.folder = folder / side
        self.folder.mkdir()
        self.game = Session(self.folder, {}, "lobby")
        self.ui = {}
        self.net = {}
        self.view, self.frame, self.frames = {}, {}, []
        self.receipt = None
        self.observed_move = None
        self.meters = []
        self.pending = False
        self.retried = False

    def start(self, port, guest_code=None, saver=False, chain=False, long=False):
        require(isinstance(port, int) and 0 < port < 65536, "未取得本机测试端口")
        guest = guest_code is not None
        lead = 180 if saver else 0
        fixture = dict(localProbePort=port, moveAt=lead + (495 if guest else 300),
                       moveBy=1500 if guest else -1500, pauseAt=735 + lead)
        if long:
            fixture.update(auditAll=True, pauseAt=12000)
        if guest:
            fixture["room"] = guest_code
        self.game.launch(extra_env=("EMPIRE_PROBE_UI=1", "EMPIRE_LAN_AUDIT=1",
                                    "EMPIRE_PROBE_CHAIN=" + ("1" if chain else "0"),
                                    "EMPIRE_LAN_PICKER_FIXTURE=" + json.dumps(fixture)))
        self.proof.update(run=self.game.run.name, exeSha256=self.game.report["binarySha256"])

    def poll(self):
        for line in self.game.lines():
            name, _, data = line.partition(" ")
            if name == "EMPIRE_MATCH_SAMPLE":
                self.view = json.loads(data)
            elif name == "EMPIRE_MATCH_FRAMES":
                self.frames.append(json.loads(data))
            elif name == "EMPIRE_INPUT_FRAME":
                self.frame = json.loads(data)
            elif name == "EMPIRE_UI_FRAME":
                self.ui = json.loads(data)
                self.net = self.ui.get("net") or {}
                self.retried |= bool(self.net.get("reconnecting"))
                if self.net.get("pending") and not self.pending:
                    self.pending = True
                    if self.ui.get("exposed"):
                        self.capture("pending")
                if self.net.get("rttMs") is not None:
                    self.meters.append(self.net["rttMs"])
            elif name == "EMPIRE_LAN_PROBE_ORDER":
                move = re.fullmatch(r"tick=(\d+) entity=(\d+) dx=(-?\d+)", data)
                require(move, "发令回执格式异常")
                self.observed_move = list(map(int, move.groups()))
            elif name == "EMPIRE_LAN_PROBE_AUTHORS":
                self.receipt = json.loads(data)
            elif name == "EMPIRE_LAN_PROBE_SCOUTS":
                self.proof["scoutSamples"] = json.loads(data)

    def control(self, label):
        return self.ui.get("at", {}).get("net/" + label, [0, 0, False])[2]

    def ready(self):
        return self.ui.get("exposed") and self.control("chip") and self.view.get("coRulers") == 2

    def capture(self, label):
        require(self.net and self.ui.get("exposed"), "不截取登录或联机大厅")
        self.game.screenshot(label)

    def finish(self):
        self.proof.update(move=self.observed_move, pendingSeen=self.pending, receipt=self.receipt,
                          rttMaxMs=max(self.meters, default=None), lastTick=self.view.get("tick"))
        self.game.close()


def verify_long_pair(players, ledger):
    # These two command payloads describe one scout; the identity-bearing
    # wrappers stay inside the client. No other order should enter this match.
    edges = ledger.get("edges")
    require(edges and len(edges) == ledger["turns"] <= 8192, "回合边界已截断")
    next_tick = 0
    issued = []
    for index, (turn, start, ticks, count) in enumerate(edges):
        require(turn == index and start == next_tick and 1 <= ticks <= 10,
                "回合边界不连续")
        next_tick += ticks
        if count:
            require(count == 1, "同回合出现计划外指令")
            issued.append(turn)
    require(next_tick == ledger["tick"] >= 12000, "联机不足十分钟")
    moves = ledger.get("moves", [])
    require(len(issued) == len(moves) == 2, "不是双方各一次移动")
    source = []
    for turn, (bundle, command), player in zip(issued, moves, players, strict=True):
        submitted, entity, dx = player.observed_move
        require(bundle == turn and submitted <= edges[turn][1]
                and command["type"] == "move" and command["playerId"] == 0
                and command["entityIds"] == [entity], "实际移动与受控指令不符")
        target = command["target"]
        source.append((target["x"] - dx, target["y"]))
    require(source[0] == source[1] and players[0].observed_move[2] == -1500
            and players[1].observed_move[2] == 1500, "移动并非围绕初始位置反向发令")
    first, second = (edges[t][1] for t in issued)
    x0, y0 = source[0]
    for p in players:
        path = p.proof.get("scoutSamples", [])
        require(path and all(unit == entity for _, unit, _, _ in path)
                and all(a[0] < b[0] for a, b in zip(path, path[1:]))
                and path[0][0] <= first, "缺少起点或侦骑观测顺序不符")
        west = next((t for t, _, x, _ in path if first < t <= second and x < x0 - 500), None)
        east = next((t for t, _, x, _ in path if second < t and x > x0 + 500), None)
        require(west and east, "没有实见侦骑先西行再向东越过起点半格")
        p.proof.update(crossings=dict(origin=[x0, y0], west=west, east=east), frameWindows=p.frames)


def play(primary, guest, request, report):
    players = (primary, guest)
    events = report["observations"] = []
    start = time.monotonic()

    def wait(test, reason, timeout=10):
        deadline = time.monotonic() + timeout
        while True:
            for p in players:
                p.poll()
            now = time.monotonic()
            if test():
                events.append(dict(event=reason, afterMs=round(1000 * (now - start)),
                                   ticks=[p.view.get("tick") for p in players]))
                print(reason, events[-1]["ticks"], flush=True)
                return now
            if now >= deadline:
                raise TimeoutError(reason)
            time.sleep(.024)

    def press(p, name):
        wait(lambda: p.control(name), p.side + "/" + name)
        x, y, _ = p.ui["at"]["net/" + name]
        win32.click(p.game.owned(), x, y)

    def clocks(owner, peer):
        def can_press(p):
            return bool(p.ui.get("at", {}).get("match/pause", [0, 0, False])[2])

        wait(lambda: primary.ui.get("pauseControl") == owner
             and guest.ui.get("pauseControl") == peer
             and can_press(primary) and not can_press(guest), "clock/" + owner)

    wait(lambda: all(p.ready() for p in players), "shared-field", 55)
    clocks("pause-all", "guest")
    if report.get("shutdown"):
        from native_exit import shutdown_pair
        return shutdown_pair(primary, guest, wait, request, report)
    focus = None
    if report["saver"]:
        from rescue_focus import PairCheck
        focus = PairCheck(report, primary, guest, wait)
        focus.prepare()
    for p in players:
        require(p.view["map"] == "blackwood_pass" and p.view["seed"] == 1000
                and p.view["viewPlayerId"] == 0, "未共同控制同一国")
        press(p, "chip")
    wait(lambda: primary.control("revoke") and guest.control("ack"), "role-controls")
    require(not guest.control("revoke"), "副手能收回主控")
    press(primary, "convoy")
    wait(lambda: 1 in guest.net.get("signals", []), "request-received")
    guest.capture("request")
    press(guest, "locate")
    press(guest, "ack")
    wait(lambda: 4 in primary.net.get("signals", []), "acknowledged")
    press(guest, "mute")
    wait(lambda: guest.net.get("muted"), "muted")
    press(primary, "wood")
    wait(lambda: 2 in primary.net.get("signals", []), "wood-sent")
    press(primary, "economy")
    wait(lambda: 3 in primary.net.get("signals", []), "economy-sent")
    require(not {2, 3}.intersection(guest.net.get("signals", [])), "静音仍收到新信号")
    press(guest, "mute")
    wait(lambda: guest.net.get("muted") is False, "listening")
    press(primary, "revoke")
    press(primary, "keep")
    wait(lambda: primary.control("revoke") and guest.control("ack"), "handback-cancelled")
    if focus:
        focus.interrupt()
        press(primary, "wood")
        wait(lambda: 2 in guest.net.get("signals", []), "inactive-received")

    def receipt(p):
        wait(lambda: p.net.get("synced") == 1 and p.net.get("hudMs") is not None,
             p.side + "/hud-receipt", 35)
        require(p.net.get("ackMs") is not None and p.observed_move, "缺少发令到同步回执")
        p.proof.update(ackMs=p.net["ackMs"], hudMs=p.net["hudMs"])
        press(p, "detail")
        wait(lambda: p.net.get("rttTail") and p.net.get("turnTail"), p.side + "/link-timing")
        for key in ("rttTail", "turnTail"):
            count, longest, half, second = p.net[key]
            require(count > 0 and count >= half >= second >= 0
                    and (longest > 500) == (half > 0) and (longest > 1000) == (second > 0),
                    "本局延迟分母、最长或超时次数不符")
            p.proof[key] = p.net[key]
        if p is guest:
            require(p.net["turnTail"][1] >= 2000, "重连间隔未计入访客的回合间隔")
        time.sleep(.35)
        p.capture("delivery")
        press(p, "detail")

    wait(lambda: primary.pending, "visible-pending", 25)
    receipt(primary)
    require(not guest.observed_move and guest.view["tick"] < (620 if focus else 440), "断线前副手已经发令")
    if focus:
        focus.before_cut()
    cut = time.monotonic()
    require(request("cut").get("cut"), "代理未切断副手连接")
    wait(lambda: guest.net.get("reconnecting"), "guest-reconnecting")
    guest.capture("reconnecting")
    returned = wait(lambda: guest.control("chip") and not guest.net.get("reconnecting")
                    and not guest.net.get("offline") and guest.view.get("coRulers") == 2,
                    "guest-restored", 20)
    report["cutToConnectedMs"] = round(1000 * (returned - cut))
    if focus:
        focus.returned()
    if not guest.control("ack") and not guest.control("close"):
        press(guest, "chip")
    usable = wait(lambda: guest.control("ack"), "guest-can-act")
    report["cutToRestoredMs"] = round(1000 * (usable - cut))
    require(not guest.observed_move, "副手未在重连后发令")
    press(guest, "flag")
    wait(lambda: 0 in primary.net.get("signals", []), "post-rejoin-flag")
    receipt(guest)
    require(primary.observed_move[1] == guest.observed_move[1], "两人并未指挥同一单位")
    if report["tenMinutes"]:
        for mark in range(1200, 12000, 1200):
            wait(lambda: all(p.view["tick"] >= mark for p in players)
                 or any(p.view.get("matchEnded") or p.net.get("offline") for p in players),
                 "minute/" + str(mark // 1200), 90)
            require(all(p.ui.get("exposed") and p.view.get("coRulers") == 2
                        and not p.view.get("matchEnded") and p.net and not p.net.get("offline")
                        for p in players), "十分钟内提前离场")
        wait(lambda: min(p.view["tick"] for p in players) >= 11700, "near-end", 72)
        require(guest.net.get("signals", [])[:1] != [1]
                and primary.net.get("signals", [])[:1] != [4], "不能区分新旧信号")
        press(primary, "convoy")
        wait(lambda: guest.net.get("signals", [])[:1] == [1], "late-request")
        guest.capture("late-request")
        press(guest, "locate")
        press(guest, "ack")
        wait(lambda: primary.net.get("signals", [])[:1] == [4], "late-ack")
        primary.capture("late-ack")
    wait(lambda: all(p.receipt for p in players), "paired-ledger", 32)
    ledger = primary.receipt
    require(ledger == guest.receipt and ledger["orders"] == [1, 1], "双方发令或世界不一致")
    require(ledger["tick"] >= (915 if focus else 735) and ledger["hashKind"] == "world"
            and len(ledger["tail"]) == ledger["turns"] > 0
            and ledger["tail"][-1] == ledger["world"], "缺少各回合的真世界")
    if report["tenMinutes"]:
        verify_long_pair(players, ledger)
    clocks("resume-all", "waiting")
    if focus:
        focus.verify(ledger["tick"])
    primary.capture("paused")
    guest.capture("waiting")
    press(primary, "revoke")
    press(primary, "end")
    wait(lambda: guest.net.get("offline") and guest.ui.get("pauseControl") == "offline"
         and not primary.control("revoke"), "revoked")
    guest.capture("released")


def main():
    from argparse import ArgumentParser
    parser = ArgumentParser(description="本机双窗口断线、协作、撤权和锁步检查")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--saver", action="store_true", help="开启节能，失焦时收令并断线重连")
    group.add_argument("--ten-minutes", action="store_true", help="节能长场：十分钟双窗，末段再次联络，核对全程每轮")
    group.add_argument("--shutdown", choices=["owner", "abrupt"], help="开房者离场或中继无通知中断，检查访客退回大厅")
    args = parser.parse_args()
    args.saver |= args.ten_minutes
    run = "native-" + uuid4().hex
    folder = ROOT / "tmp" / "lan-check" / run
    folder.mkdir(parents=True)
    print("tmp/lan-check/" + run, flush=True)
    root = runtime.primary_checkout()
    assets = runtime.asset_root(root, os.environ)
    exe = Path(os.environ.get("EMPIRE_PROBE_EXE", root / "target/debug/empire-client.exe")).resolve()
    # Older builds fall back to a separate foreground map picker. Never
    # pass an unattended fixture to one of those binaries.
    with exe.open("rb") as binary, mmap.mmap(binary.fileno(), 0, access=mmap.ACCESS_READ) as image:
        require(image.find(b"localProbePort") >= 0, "请先构建含后台联机探针的 debug 客户端")
        if args.ten_minutes:
            require(image.find(b"auditAll") >= 0, "请先构建含整场核对探针的 debug 客户端")
    scan = capture(assets, exe)
    inputs = dict(template="blackwood_pass", seed=1000, localOnly=True, clients=2, actors="scripted",
                  primaryJitterMs=None if args.shutdown else [100, 300], cutMs=0 if args.shutdown else 2300,
                  shutdown=args.shutdown, saver=args.saver, tenMinutes=args.ten_minutes, toolsSha256=helper_digest())
    report = dict(started=stamp(), passed=False, identity=identity(scan, "fresh", inputs),
                  primary={}, guest={}, saver=args.saver, tenMinutes=args.ten_minutes, shutdown=args.shutdown)
    stage = "relay"
    try:
        with ExitStack() as stack:
            request = stack.enter_context(local_relay(args.shutdown))
            ports = request()
            players = [Player(folder, side, report[side]) for side in ("primary", "guest")]
            for p in players:
                stack.callback(p.finish)
                stage = p.side
                code = request("room").get("room") if p.side == "guest" else None
                if p.side == "guest":
                    require(code and re.fullmatch(r"[A-Z0-9]{6}", code), "未取得本机房间")
                p.start(ports[p.side], code, args.saver, bool(args.shutdown and code), args.ten_minutes)
                require(p.proof["exeSha256"] == report["identity"]["exeSha256"], "客户端版本变化")
            stage = "paired"
            try:
                play(*players, request, report)
            except Exception:
                for p in players:
                    if p.game.game and p.net and p.ui.get("exposed") and not p.proof.get("leaving"):
                        p.capture("failure")
                raise
        for p in players:
            log = (p.game.run / "game.log").read_bytes()
            require(code.encode() not in log and not re.search(
                rb"(?:127\.0\.0\.1|wss?://|reconnectToken|reconnect_token)", log, re.IGNORECASE),
                "客户端日志包含不应导出的联机信息")
        report["privateLogsChecked"] = True
        report["passed"] = True
    except Exception as exc:
        report.update(failure=dict(stage=stage, kind=type(exc).__name__))
        if isinstance(exc, (AssertionError, TimeoutError)) and stage == "paired":
            step = str(exc).split(" · see ")[0]
            report["failure"]["step"] = step[:72] if not re.search(r"[\\:]|//", step) else "本机步骤中断"
        print("本机双端验收未完成。", report["failure"], flush=True)
        return 1
    finally:
        reconcile(scan, capture(assets, exe))
        report["tree"] = {k: scan.get(k) for k in ("sourceSha256", "assetsSha256", "end")}
        report["helpersStable"] = inputs["toolsSha256"] == helper_digest()
        report["finished"] = stamp()
        report["freshness"] = scan["freshness"]
        (folder / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n",
                                            encoding="utf8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
