"""One owned HWND, one private profile, incremental log reads and fresh quick saves."""
from pathlib import Path
from types import SimpleNamespace
import json
import os
import sys
import time

from receipts import (covers_lobby, field_picture, market_picture, read_quick, require,
                      require_field_picture, require_market_picture)

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools" / name) for name in ("desktop-probe", "qa-desktop")]

LOBBY = dict(skeleton="blackwood_pass", seed=1000, seats=2, competitive=False,
             civs=["solaris_dominion", "random"], difficulties=["standard"])
FIELD_LOBBY = {**LOBBY, "civs": ["frostwolf_jarldom", "random"]}
PICKERS = {"lobby": LOBBY, "field": FIELD_LOBBY, "interrupt": FIELD_LOBBY, "lesson": LOBBY, "challenge": LOBBY,
           "layers": LOBBY, "lesson-trade": LOBBY}
DIRECT = {"market": "market_street", "terms": "border_exchange", "border": "border_war",
          "settings": "market_street",
          "archive": "market_street"}


class Session:
    def __init__(self, folder, report, scenario):
        self.scenario = scenario
        self.folder = folder
        self.report = report
        self.profile = folder / scenario
        self.game = None
        self.pending = b""
        self.times = {}

    def launch(self, *, second=False, extra_env=(), clean_backend=None, adapter=None,
               size=(1280, 720), scale=1.0, saved_quality=None):
        import runtime
        import win32
        from provenance import sha

        self.launched = time.monotonic()
        if not second:
            self.profile.mkdir()
            if saved_quality:
                pref = self.profile / "ProjectEmpire" / "graphics.txt"
                pref.parent.mkdir()
                pref.write_text(saved_quality, encoding="utf8")
        else:
            require(self.profile.is_dir(), "Cannot restart without an existing private profile")
            self.pending = b""
        env = [f"APPDATA={self.profile}", "EMPIRE_PROBE_INPUT=1", "EMPIRE_PROBE_TRACE=1",
               "EMPIRE_MATCH_PROBE=1", "EMPIRE_ASSET_WATCH=0", "EMPIRE_AUDIO=0", "EMPIRE_AI=off"]
        lobby = PICKERS.get(self.scenario)
        env.append("EMPIRE_PROBE_LOBBY=1" if lobby else "EMPIRE_SCENARIO="+DIRECT[self.scenario])
        if self.scenario in ("lesson", "lesson-trade", "challenge", "terms", "settings", "archive", "layers"):
            env.append("EMPIRE_PROBE_UI=1")
        if self.scenario in ("settings", "layers"):
            env.extend(("EMPIRE_PROBE_FPS=1", "EMPIRE_FRAME_US=1"))
        env.extend(extra_env)
        # Do not inherit somebody's frozen scene, capture timers or match fixtures.
        inherited = {k: v for k, v in os.environ.items() if k.startswith("EMPIRE_")
                     and k not in ("EMPIRE_PROBE_EXE", "EMPIRE_JOB_LOCK_LEASE")}
        try:
            for key in inherited:
                del os.environ[key]
            args = SimpleNamespace(size=size, scale=scale, timeout=55, env=env)
            args.adapter = adapter
            if clean_backend:
                args.backend, args.clean_sdk = clean_backend, True
            self.game = runtime.launch(args, win32, lobby=lobby)
        finally:
            os.environ.update(inherited)
        self.run = Path(self.game["log"]).parent
        self.stream = Path(self.game["log"]).open("rb")
        key = self.scenario + ("-restart" if second else "")
        self.report.setdefault("logs", {})[key] = self.game["log"]
        binary = sha(self.run / "empire-client.exe")
        require(self.report.setdefault("binarySha256", binary) == binary, "Executable changed across scenes")
        self.size = win32.client_size(self.owned())
        self.ratio = args.scale
        require(self.size == args.size, "Unexpected client size")
        if "identity" in self.report:
            require(self.report["identity"]["exeSha256"] == binary, "Executable changed after the input scan")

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
        self.game = None
        # A failed test can still get a clean WM_CLOSE. Release its staged
        # binaries before the runner exits and leave the failing profile intact.
        # Ordinary scene transitions keep using the background worker.
        failure = sys.exc_info()[1]
        try:
            runtime.release_binaries(self.run, closed=code == 0 and failure is None)
        except OSError as error:
            if failure is None:
                raise
            failure.add_note(f"Probe cleanup failed: {error}")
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

    def ui(self, test, label="Control unavailable", timeout=8):
        recent = None
        prefix = "EMPIRE_UI_FRAME "

        def read():
            nonlocal recent
            for line in self.lines():
                if line.startswith(prefix):
                    recent = json.loads(line[len(prefix):])
                    if test(recent):
                        return recent
        try:
            return self.wait(label, read, timeout)
        except TimeoutError as error:
            raise TimeoutError(f"{error}. Last visible controls: {recent}") from error

    def press(self, name, timeout=8):
        self.lines()
        sample = self.ui(lambda f: f["at"].get(name, [0, 0, False])[2],
                         f"No clickable {name}", timeout)
        self.send("click", *sample["at"][name][:2])
        return sample

    def battlefield(self, sample, stage):
        import win32
        frame = win32.capture(self.owned())
        number = len(self.report.get("fieldViews", []))
        name = f"{self.scenario}-{stage}-{number}.png"
        shot_time = time.time_ns() // 1000
        evidence = dict(stage=stage, tick=sample["tick"], scenario=self.scenario,
                        pid=self.game["pid"], image=name, shotUs=shot_time, **field_picture(frame))
        self.report.setdefault("fieldViews", []).append(evidence)
        frame.save(self.folder / name)
        require_field_picture(evidence)
        return frame, shot_time

    def start(self, name, seed, *, rematch=False, sentinel=False, timeout=30, chapter=1):
        held = False

        def running(value):
            nonlocal held
            if self.scenario in PICKERS or self.scenario in DIRECT:
                if value["paused"]:
                    require(value["tick"] == 0, "Match advanced before the first frame")
                    held = True
                    return False
                require(held, "Match did not start held at tick zero")
                return True
            return value["tick"] > 0

        if self.scenario in PICKERS and not rematch:
            self.wait("Lobby never mounted", lambda: any(
                covers_lobby(line, self.size, self.ratio) for line in self.lines()), timeout=20)
            if self.scenario in ("lesson", "lesson-trade"):
                self.press("guided")
                self.press("start")
            elif self.scenario == "challenge":
                self.press("challenges")
                self.press(f"chapter/{chapter}")
            elif sentinel:
                self.press("plan/sentinel")
                self.press("start")
            elif self.scenario == "layers":
                # Both choices must be directly clickable on the map, without
                # opening a picker first or changing this duel's saved setup.
                lobby = self.press("start")["at"]
                require(all(lobby.get(k, [0, 0, False])[2] for k in
                            ("lobby/aegis", "lobby/random", "plan/sentinel", "lobby/style")),
                        "Civilizations and plans must be available together in the lobby")
            else:
                self.send("click", 1100, 651)
        sample = self.sample(running, "No live match", timeout=timeout)
        require((sample["map"], sample["seed"], sample["viewPlayerId"]) == (name, seed, 0)
                and not sample["paused"] and not sample["observing"], f"Unexpected match: {sample}")
        if self.scenario == "challenge":
            # All three crossings start on the same template and seed.
            expected = ("hearthford_watch", "hearthford_relief", "hearthford_push")[chapter]
            require(sample.get("mapId") == expected, f"Expected {expected}, got {sample.get('mapId')}")
        self.report.setdefault("scenes", {})[self.scenario] = {key: sample.get(key) for key in
            ("map", "mapId", "seed", "seats", "viewPlayerId", "tick", "aiSeats", "teams", "observing")}
        frame, captured_us = self.battlefield(sample, "first")
        if self.scenario == "market":
            frame.save(self.folder / "market-first.png")
            picture = market_picture(frame)
            self.report["marketOpening"] = {"heldTick": 0, "releasedTick": sample["tick"],
                "elapsedMs": round((time.monotonic() - self.launched) * 1000),
                "processToShotMs": round((captured_us - self.game["createdUs"]) / 1000),
                "firstShotUs": captured_us, **picture}
            require_market_picture(picture)
        if self.scenario == "lobby" and not rematch:
            # Blackwood #1000 at 1280×720. The central clearing should be lit
            # when play starts, not just the floating trees, town and soldiers.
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
