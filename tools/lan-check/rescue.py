"""One native Windows co-ruler actually picks, escorts and reroutes the wagon.

The other co-ruler and a silent opponent run ordinary HostRuntime seats on
loopback. Neither sends any rescue order. See escort/native.rs for the checks.
Run with the gpu lease, --test-bin pointing to the matching empire-host tests.
"""
from argparse import ArgumentParser
from contextlib import contextmanager, ExitStack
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

from native import (ROOT, Session, capture, helper_digest, identity, local_relay, reconcile,
                    require, runtime, sha, stamp, win32)
from rescue_focus import FocusCheck

TEST = "network::tests::escort::native::desktop_rescue"
PRIVATE = re.compile(rb"127\.0\.0\.1|wss?://|reconnectToken|reconnect_token", re.IGNORECASE)


def check_build(path, token):
    with path.open("rb") as file, mmap.mmap(file.fileno(), 0, access=mmap.ACCESS_READ) as image:
        require(image.find(token) >= 0, "请先构建含本机护送探针的客户端和宿主测试程序")


@contextmanager
def colleagues(exe, port):
    """Start only our own two scripted seats. Never persist server or room metadata."""
    require(isinstance(port, int) and 0 < port < 65536, "无效端口")
    env = {k: v for k, v in os.environ.items() if not k.startswith("EMPIRE_")}
    env.update(EMPIRE_LAN_AUDIT="1", EMPIRE_LAN_RESCUE_PORT=str(port))
    proc = subprocess.Popen(
        [exe, "--ignored", "--exact", TEST, "--test-threads=1", "--nocapture"],
        cwd=ROOT, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        text=True, encoding="utf8", errors="replace", creationflags=subprocess.CREATE_NO_WINDOW)
    pipe = Queue()

    def consume():
        for line in proc.stdout:
            if "EMPIRE_RESCUE " in line:
                pipe.put(line.split("EMPIRE_RESCUE ", 1)[1])
            elif "test result: ok. 1 passed; 0 failed;" in line:
                pipe.put("ok")
            elif match := re.search(r"([a-z_]+\.rs):(\d+):\d+", line):
                pipe.put("line:" + match[1] + ":" + match[2])
            elif line.startswith(("Error:", "assertion", "called ", "thread ", "relay rejected test room:")):
                # Never save the raw error: it can contain a rendezvous or a token.
                known = re.findall(r"InvalidData|NotConnected|Other|TimedOut|WouldBlock|"
                                   r"ConnectionRefused|ConnectionReset|BrokenPipe|UnexpectedEof|"
                                   r"NotFound|unwrap|None|panic|assertion|[\u4e00-\u9fff，。]{3,}", line)
                pipe.put("line:" + " ".join(known)[:64])

    thread = Thread(target=consume, daemon=True)
    thread.start()
    try:
        yield proc, pipe
        print("recorded", file=proc.stdin, flush=True)
        require(proc.wait(timeout=12) == 0, "宿主测试未退出")
        thread.join(timeout=2)
        require(not pipe.empty() and pipe.get_nowait() == "ok", "未通过指定的独立测试")
    finally:
        proc.stdin.close()
        if proc.poll() is None:
            try:
                proc.wait(timeout=2)
            except subprocess.TimeoutExpired:
                proc.terminate()
                proc.wait(timeout=6)
        thread.join(timeout=2)
        proc.stdout.close()


class Rescue:
    def __init__(self, folder, report, peers, saver):
        self.game = Session(folder, {}, "lobby")
        self.progress = report["stages"] = {}
        self.steps = report["operations"] = []
        self.proc, self.pipe = peers
        self.ui, self.net, self.state, self.frame = {}, {}, {}, {}
        self.ledger = None
        self.errors = []
        self.focus = FocusCheck(report, saver)
        self.started = time.monotonic()

    def start(self, port, code):
        fixture = dict(localProbePort=port, room=code, pauseAt=1450)
        self.game.launch(extra_env=("EMPIRE_PROBE_UI=1", "EMPIRE_LAN_AUDIT=1",
                                    "EMPIRE_LAN_PICKER_FIXTURE=" + json.dumps(fixture)))

    def poll(self):
        while True:
            try:
                raw = self.pipe.get_nowait()
            except Empty:
                break
            if raw.startswith("line:"):
                self.errors.append(raw)
                continue
            notice = json.loads(raw)
            self.progress[notice["stage"]] = notice["proof"]
        require(self.proc.poll() is None, "宿主提前中止 " + " · ".join(self.errors[:3]))
        for line in self.game.lines():
            kind, _, data = line.partition(" ")
            if kind == "EMPIRE_INPUT_FRAME":
                self.frame = json.loads(data)
            elif kind == "EMPIRE_MATCH_SAMPLE":
                self.state = json.loads(data)
            elif kind == "EMPIRE_MATCH_FRAMES":
                self.focus.frames.append(json.loads(data))
            elif kind == "EMPIRE_UI_FRAME":
                self.ui = json.loads(data)
                self.net = self.ui.get("net") or {}
            elif kind == "EMPIRE_LAN_PROBE_AUTHORS":
                self.ledger = json.loads(data)

    def wait(self, test, name, timeout=8):
        until = time.monotonic() + timeout
        while True:
            self.poll()
            if test():
                self.log(name)
                return
            if time.monotonic() >= until:
                raise TimeoutError(name)
            time.sleep(.018)

    def log(self, name, **extra):
        self.steps.append(dict(step=name, tick=self.state.get("tick"),
                               ms=round((time.monotonic()-self.started)*1000), **extra))
        print(name, self.state.get("tick"), flush=True)

    def click(self, name):
        def point():
            return self.ui.get("at", {}).get(name, [0, 0, False])

        self.wait(lambda: point()[2], "button/" + name)
        x, y, _ = point()
        win32.click(self.game.owned(), x, y)

    def button(self, name):
        self.click("net/" + name)

    def locate(self, stage, message, timeout, respond=False):
        self.wait(lambda: stage in self.progress and self.net.get("signals", [])[:1] == [message],
                  "request/" + stage, timeout)
        self.button("chip")
        self.wait(lambda: self.ui.get("at", {}).get("net/locate", [0, 0, False])[2],
                  "marker/" + stage)
        self.game.screenshot(stage + "-marker")
        self.button("locate")
        if respond:
            self.button("ack")
        self.button("close")
        self.wait(lambda: "net/close" not in self.ui.get("at", {}), "close/" + stage)
        time.sleep(.35)
        self.poll()
        return self.progress[stage]["id"]

    def point_at(self, expected, step):
        """Only click when real native picking reports this entity under the cursor."""
        hwnd = self.game.owned()
        seen = set()
        # A marker names a tile, not the exact world position. Search the small
        # central footprint, checking the actual entity before acting on it.
        for radius in (0, 12, 24, 36, 48, 60, 72):
            ring = ((0, 0),) if not radius else (
                (0, -radius), (-radius, 0), (radius, 0), (0, radius),
                (-radius, -radius), (radius, -radius), (-radius, radius), (radius, radius))
            for dx, dy in ring:
                coords = (640 + dx, 360 + dy)
                after = time.time_ns() // 1000
                win32.hover(hwnd, *coords)
                end = time.monotonic() + .105
                while time.monotonic() < end:
                    self.poll()
                    if self.frame.get("publishedUs", 0) > after:
                        hover = self.frame.get("hover")
                        if hover is not None:
                            seen.add(hover)
                        if hover == expected:
                            self.log("pick/" + step, xy=coords, id=expected,
                                     camera=self.frame.get("camera"), zoom=self.frame.get("zoom"))
                            return coords
                    time.sleep(.014)
        self.log("miss/" + step, expected=expected, seen=sorted(seen),
                 camera=self.frame.get("camera"), zoom=self.frame.get("zoom"))
        raise AssertionError("标记附近未能拾取 " + step)

    def select(self, target, name):
        xy = self.point_at(target, name)
        win32.click(self.game.owned(), *xy)
        self.wait(lambda: self.frame.get("selected") == [target], "selected/" + name)

    def assign(self, actor, target, name, count):
        xy = self.point_at(target, name)
        require(self.frame.get("selected") == [actor], "定位后选中目标变化")
        win32.click(self.game.owned(), *xy, button="right")
        self.wait(lambda: self.net.get("synced") == count, "order/" + name, 14)
        self.log("receipt/" + name, sender=actor, target=target,
                 ackMs=self.net.get("ackMs"), hudMs=self.net.get("hudMs"))

    def play(self):
        self.wait(lambda: self.ui.get("exposed") and self.net and self.state.get("coRulers") == 2,
                  "battlefield", 55)
        require(self.state.get("map") == "longwater_demesne" and self.state.get("seed") == 1000
                and self.state.get("viewPlayerId") == 0, "同席或地图不匹配")
        self.focus.prepare(self)
        scout = self.locate("scout", 0, 8)
        self.select(scout, "scout")
        self.button("chip")
        self.button("ack")
        self.button("close")
        self.focus.interrupt(self, scout)
        cart = self.locate("halt", 1, 135, respond=True)
        self.assign(scout, cart, "guard", 1)
        self.wait(lambda: "guarded" in self.progress, "guard-arrived", 26)
        self.select(cart, "cart")
        self.game.screenshot("escorted")
        market = self.locate("guarded", 0, 8)
        self.assign(cart, market, "trade", 2)
        self.game.screenshot("destination")
        self.wait(lambda: self.ledger and "paid" in self.progress, "payment", 85)
        self.wait(lambda: self.ui.get("pauseControl") == "waiting", "room-paused")
        self.game.screenshot("unloaded")
        paid = self.progress["paid"]
        self.focus.verify(paid["unloaded"])
        ledger = paid["ledger"]
        require(self.ledger == ledger and ledger["orders"] == [2, 4], "同席世界或操作归属不同")
        require(ledger["hashKind"] == "world" and len(ledger["tail"]) == min(512, ledger["turns"])
                and ledger["tail"][-1] == ledger["world"], "缺少同刻完整世界校验")
        require(paid["amount"] > 0 and paid["cart"] == cart and paid["enemyMarkers"] == 0,
                "缺少本车的实际到账与敌方隔离证据")


def main():
    parser = ArgumentParser(description="在本机无语音护送一辆停运商车，核对真实卸货、指令与各端世界")
    parser.add_argument("--test-bin", required=True, type=Path, help="与客户端同源的 empire-host --lib 测试程序")
    parser.add_argument("--saver", action="store_true", help="在副手真实菜单开启节能后再打断焦点")
    args = parser.parse_args()
    host = args.test_bin.resolve(strict=True)
    root = runtime.primary_checkout()
    assets = runtime.asset_root(root, os.environ)
    exe = Path(os.environ.get("EMPIRE_PROBE_EXE", root / "target/debug/empire-client.exe")).resolve()
    check_build(host, b"EMPIRE_LAN_RESCUE_PORT")
    check_build(exe, b"localProbePort")
    run = "rescue-" + uuid4().hex
    folder = ROOT / "tmp" / "lan-check" / run
    folder.mkdir(parents=True)
    print("tmp/lan-check/" + run, flush=True)
    scan = capture(assets, exe)
    inputs = dict(template="longwater_demesne", seed=1000, clients=3, windows=1, localOnly=True,
                  roles=["scripted-primary", "scripted-desktop", "silent-opponent"],
                  saver=args.saver, focusSha256=sha(Path(__file__).with_name("rescue_focus.py")),
                  hostSha256=sha(host), harnessSha256=sha(Path(__file__)), toolsSha256=helper_digest())
    report = dict(started=stamp(), passed=False, identity=identity(scan, "fresh", inputs), inputs=inputs)
    stage = "relay"
    try:
        with ExitStack() as stack:
            request = stack.enter_context(local_relay())
            port = request()["guest"]
            peers = stack.enter_context(colleagues(host, port))
            code = request("escort").get("room")
            require(code and re.fullmatch(r"[A-Z0-9]{6}", code), "本机握手失败")
            stage = "native"
            guest = Rescue(folder, report, peers, args.saver)
            stack.callback(guest.game.close)
            guest.start(port, code)
            require(guest.game.report["binarySha256"] == report["identity"]["exeSha256"], "客户端版本变化")
            report["clientRun"] = guest.game.run.name
            stage = "battle"
            try:
                guest.play()
            except Exception:
                if guest.net and guest.ui.get("exposed"):
                    guest.game.screenshot("failure")
                raise
            stage = "receipts"
        log = (guest.game.run / "game.log").read_bytes()
        require(code.encode() not in log and not PRIVATE.search(log), "本机日志可能带有联机信息")
        report["privateLogsChecked"] = True
        report["passed"] = True
    except Exception as exc:
        report.update(failure=dict(stage=stage, kind=type(exc).__name__))
        if isinstance(exc, (AssertionError, TimeoutError)) and stage == "battle":
            report["failure"]["step"] = str(exc)[:74]
        print("本机护商验收未完成。", report["failure"], flush=True)
        return 1
    finally:
        reconcile(scan, capture(assets, exe))
        report["finished"] = stamp()
        report["freshness"] = scan["freshness"]
        report["tree"] = {k: scan.get(k) for k in ("sourceSha256", "assetsSha256", "end")}
        report["helpersStable"] = (sha(host) == inputs["hostSha256"]
                                   and sha(Path(__file__)) == inputs["harnessSha256"]
                                   and sha(Path(__file__).with_name("rescue_focus.py")) == inputs["focusSha256"]
                                   and helper_digest() == inputs["toolsSha256"])
        (folder / "report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n",
                                            encoding="utf8")
    print("本车到账，护卫与商车同行，三方校验通过。", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
