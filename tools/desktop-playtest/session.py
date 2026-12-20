"""One owned HWND, one private profile, incremental log reads and fresh quick saves."""
from pathlib import Path
from types import SimpleNamespace
import json
import os
import sys
import time

from receipts import read_quick, require

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools" / name) for name in ("desktop-probe", "qa-desktop")]

LOBBY = dict(skeleton="blackwood_pass", seed=1000, seats=2, competitive=False,
             civs=["solaris_dominion", "random"], difficulties=["standard"])


class Session:
    def __init__(self, folder, report, scenario):
        self.scenario = scenario
        self.folder = folder
        self.report = report
        self.profile = folder / scenario
        self.game = None
        self.pending = b""
        self.times = {}

    def launch(self):
        import runtime
        import win32
        from provenance import sha

        self.profile.mkdir()
        env = [f"APPDATA={self.profile}", "EMPIRE_PROBE_INPUT=1", "EMPIRE_PROBE_TRACE=1",
               "EMPIRE_MATCH_PROBE=1", "EMPIRE_ASSET_WATCH=0", "EMPIRE_AUDIO=0", "EMPIRE_AI=off"]
        lobby = self.scenario == "lobby"
        env.append("EMPIRE_PROBE_LOBBY=1" if lobby else "EMPIRE_SCENARIO=market_street")
        # Do not inherit somebody's frozen scene, capture timers or match fixtures.
        inherited = {k: v for k, v in os.environ.items() if k.startswith("EMPIRE_")
                     and k not in ("EMPIRE_PROBE_EXE", "EMPIRE_JOB_LOCK_LEASE")}
        try:
            for key in inherited:
                del os.environ[key]
            args = SimpleNamespace(size=(1280, 720), scale=1.0, timeout=55, env=env)
            self.game = runtime.launch(args, win32, lobby=LOBBY if lobby else None)
        finally:
            os.environ.update(inherited)
        self.run = Path(self.game["log"]).parent
        self.stream = Path(self.game["log"]).open("rb")
        self.report.setdefault("logs", {})[self.scenario] = self.game["log"]
        binary = sha(self.run / "empire-client.exe")
        require(self.report.setdefault("binarySha256", binary) == binary, "Executable changed across scenes")
        require(win32.client_size(self.owned()) == args.size, "Unexpected client size")

    def owned(self):
        import runtime
        import win32
        hwnd = self.game["hwnd"]
        require(win32.pid_of(hwnd) == self.game["pid"] and
                runtime.process_path(self.game["pid"]) == self.run / "empire-client.exe", "Client identity changed")
        return hwnd

    def close(self):
        import runtime
        import win32
        from case import terminate_owned_game

        if not self.game:
            return
        if hasattr(self, "stream"):
            self.stream.close()
        try:
            self.owned()
            code = runtime.close_game(self.game, win32)
        except Exception:
            terminate_owned_game(self.game)
            raise
        runtime.release_binaries(self.run, closed=code == 0)
        require(code == 0, f"Client exited {code}")

    def lines(self):
        lines = (self.pending + self.stream.read()).split(b"\n")
        self.pending = lines.pop()
        return [line.decode("utf8", errors="replace").rstrip("\r") for line in lines]

    def wait(self, label, test, timeout=6):
        end = time.monotonic() + timeout
        while True:
            result = test()
            if result:
                return result
            if time.monotonic() > end:
                raise TimeoutError(f"{label} · see {self.game['log']}")
            time.sleep(.025)

    def sample(self, test, label, *, frame=False, timeout=6):
        prefix = "EMPIRE_INPUT_FRAME " if frame else "EMPIRE_MATCH_SAMPLE "

        def poll():
            for line in self.lines():
                if line.startswith(prefix):
                    value = json.loads(line[len(prefix):])
                    if test(value):
                        return value
        return self.wait(label, poll, timeout)

    def send(self, operation, *args, **kwargs):
        import win32
        self.lines()  # exclude feedback from earlier actions
        return getattr(win32, operation)(self.owned(), *args, **kwargs)

    def screenshot(self, label):
        import win32
        win32.capture(self.owned()).save(self.folder / (label + ".png"))

    def start(self, name, seed):
        held = False

        def running(value):
            nonlocal held
            if self.scenario == "lobby":
                if value["paused"]:
                    require(value["tick"] == 0, "Skirmish advanced behind the lobby")
                    held = True
                    return False
                require(held, "Skirmish did not start held at tick zero")
                return True
            return value["tick"] > 0

        if self.scenario == "lobby":
            self.wait("Lobby never mounted", lambda: any(
                "physical hit regions: [[0, 0, 1280, 720]]" in line for line in self.lines()))
            self.send("click", 1100, 651)
        sample = self.sample(running, "No live match", timeout=30)
        require((sample["map"], sample["seed"], sample["viewPlayerId"]) == (name, seed, 0)
                and not sample["paused"] and not sample["observing"], f"Unexpected match: {sample}")
        if self.scenario == "lobby":
            import win32
            # Blackwood #1000 at 1280×720. The central clearing should be lit
            # when play starts, not just the floating trees, town and soldiers.
            frame = win32.capture(self.owned())
            frame.save(self.folder / "opening.png")
            greens = [frame.bgra[(y * frame.width + x) * 4 + 1]
                      for y in range(150, 470, 10) for x in range(390, 880, 10)]
            lit = sum(value > 62 for value in greens) / len(greens)
            self.report["opening"] = {"heldTick": 0, "releasedTick": sample["tick"], "lit": lit}
            require(lit > .7, f"Opening clearing missing at release ({lit:.1%} lit)")
            sample = self.sample(lambda v: not v["paused"] and v["tick"] > 0, "Clock did not advance")
        return sample

    def drag(self, corners):
        self.send("drag", *corners)
        boxed = False

        def released(frame):
            nonlocal boxed
            if frame["box"]:
                boxed = True
            return boxed and not frame["box"] and bool(frame["selected"])
        return self.sample(released, f"No marquee release at {corners}", frame=True)["selected"]

    def move(self, x, y):
        released = self.send("click", x, y, button="right")
        feedback = self.sample(lambda v: v["publishedUs"] >= released and
                               (v["echo"] or {}).get("kind") == "Move", "No move feedback", frame=True)
        # Advance partway, not all the way to the destination, before the redirect.
        time.sleep(.75)
        return (feedback["publishedUs"] - released) / 1000

    def pause(self, paused):
        self.send("key", "P")
        return self.sample(lambda v: v["paused"] == paused, "Pause did not toggle")

    def save(self):
        saves = self.profile / "ProjectEmpire" / "saves"

        def fresh():
            for path in saves.glob("*.empiresave"):
                stamp = path.stat().st_mtime_ns
                if stamp != self.times.get(path):
                    image = read_quick(path.read_bytes())
                    self.times[path] = stamp
                    if image is not None:
                        return image
        self.send("key", "F5")
        return self.wait("No fresh quick save", fresh, timeout=10)
