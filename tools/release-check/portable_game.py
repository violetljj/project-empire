"""Exercise the installed client, not the source tree or debug input API.

The Python reader is in the harness only. The launch environment contains
neither SDK search paths nor the user's settings, saves or browser profile.
"""
from contextlib import contextmanager
import errno
import hashlib
import json
from pathlib import Path
import re
import stat
import subprocess
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "desktop-playtest"))
from receipts import read_quick, saved_state


def snapshot(install):
    return {p.relative_to(install).as_posix(): (s.st_size, s.st_mtime_ns, s.st_mode)
            for p in install.rglob("*") if (s := p.lstat()) and not stat.S_ISDIR(s.st_mode)}


def fingerprint(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def clock(data):
    value = data.get("clock") or ""
    if re.fullmatch(r"\d+:\d{2}", value):
        m, s = value.split(":")
        return 60 * int(m) + int(s)
    return -1


class Window:
    def __init__(self, game, path, saves):
        import win32
        self.w = win32
        self.game = game
        self.log = path
        self.saves = saves
        self.cursor = 0
        self.hwnd = self.wait(lambda: win32.find_window(game.pid), "No package window", 60)

    def owned(self):
        if self.game.poll() is not None or self.w.pid_of(self.hwnd) != self.game.pid:
            raise RuntimeError("Lost ownership of the private test window")
        return self.hwnd

    def wait(self, condition, error, timeout=12):
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            if self.game.poll() is not None:
                raise RuntimeError(f"Exited during play: {self.game.returncode}, see {self.log}")
            if value := condition():
                return value
            time.sleep(.06)
        raise TimeoutError(f"{error}, see {self.log}")

    def ui(self, test, label, timeout=12):
        # Consume only complete new frames. Never click coordinates from a
        # previously rendered page or the boot/loading screen.
        self.cursor = self.log.stat().st_size

        def check():
            with self.log.open("rb") as stream:
                stream.seek(self.cursor)
                for line in stream:
                    if not line.endswith(b"\n"):
                        break
                    self.cursor += len(line)
                    if line.startswith(b"EMPIRE_UI_FRAME "):
                        sample = json.loads(line[len(b"EMPIRE_UI_FRAME "):])
                        if sample["exposed"] and test(sample):
                            return sample
        return self.wait(check, label, timeout)

    def press(self, name):
        item = self.ui(lambda d: d["at"].get(name, [0, 0, False])[2], "Missing button "+name)
        self.w.click(self.owned(), *item["at"][name][:2])

    def grab(self, target):
        self.w.capture(self.owned()).save(target)

    def save(self):
        current = {path:path.stat().st_mtime_ns for path in self.saves.glob("*.empiresave")}

        def updated():
            for path in self.saves.glob("*.empiresave"):
                if current.get(path) != path.stat().st_mtime_ns:
                    state = read_quick(path.read_bytes())
                    if state is not None:
                        return path, saved_state(state)
        self.w.key(self.owned(), "F5")
        return self.wait(updated, "Quick save missing from private profile")

    def load(self, stamp):
        self.w.key(self.owned(), "F8")
        self.ui(lambda d: d.get("paused") and clock(d) == stamp, "Wrong time after load")


@contextmanager
def client(profile, install, run, name, env, stop):
    import win32
    path = run / (name + ".log")
    with path.open("xb") as out:
        game = subprocess.Popen([install / "empire-client.exe"], cwd=profile / "cwd", env=env,
                                stdout=out, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                                creationflags=subprocess.CREATE_NO_WINDOW)
    try:
        window = Window(game, path, profile/"roaming/ProjectEmpire/saves")
        try:
            window.ui(lambda d: clock(d) >= 1 and not d.get("paused"), "No live HUD", timeout=65)
            yield window
        except Exception:
            if game.poll() is None:
                window.grab(run / (name + "-failed.png"))
            raise
    finally:
        stop(game, win32)
    if game.returncode != 0:
        raise RuntimeError(f"Unclean exit ({game.returncode}), see {path}")


def missing(profile, install, run, env, relative, code):
    # Temporarily move one file from this run's fresh extraction. Never touch
    # the supplied ZIP, source package, real install, or another user's profile.
    path = (install/relative).resolve(strict=True)
    held = (profile/("held-" + code)).absolute()
    if (not path.is_relative_to(install.resolve(strict=True)) or held.exists()
            or held.parent.resolve() != profile.resolve(strict=True)
            or install.parent != profile.parent or not (install.parent/".owner").is_file()):
        raise ValueError("Not a private staging installation")
    path.rename(held)
    try:
        result = subprocess.run([install/"empire-client.exe"], env=env, cwd=profile/"cwd",
                                creationflags=subprocess.CREATE_NO_WINDOW, timeout=15,
                                capture_output=True, stdin=subprocess.DEVNULL)
        text = (profile/"roaming/ProjectEmpire/diagnostics/latest.txt").read_text(encoding="utf-8")
        if (result.returncode != 1 or code not in text or code.encode() not in result.stderr
                or any(token in text for token in ("://", str(install), str(profile), "\\", "@"))):
            raise RuntimeError("Missing or unsafe recovery message for "+relative)
        (run/(code+".txt")).write_text(text, encoding="utf8")
        return {"omitted":relative,"diagnosis":code,"exit":result.returncode}
    finally:
        held.rename(path)


@contextmanager
def read_only(install, owner):
    def mode(action):
        subprocess.run(["pwsh.exe", "-NoProfile", "-NonInteractive", "-File",
                        Path(__file__).with_name("install-mode.ps1"), install.parent, owner, action],
                       check=True, creationflags=subprocess.CREATE_NO_WINDOW, stdin=subprocess.DEVNULL)

    mode("protect")
    try:
        checked = []
        for relative, flag in [("write-test.tmp", "xb"), ("hud/write-test.tmp", "xb"),
                               ("hud/index.html", "r+b"), ("assets/audio/manifest.json", "r+b")]:
            try:
                with (install / relative).open(flag):
                    raise RuntimeError(f"Expected write to be denied for {relative}")
            except PermissionError as error:
                # The MS C runtime can propagate only EACCES for a denied open.
                if error.errno != errno.EACCES or getattr(error, "winerror", None) not in (None, 5):
                    raise
                checked.append(relative)
        yield checked
    finally:
        mode("restore")
    # A recovered editor can open HUD files for modification without changing a byte.
    with (install / "hud/index.html").open("r+b"):
        pass


def journey(profile, install, run, environment, stop):
    env = environment(profile)
    env.pop("EMPIRE_FREEZE_AT")
    env.update(EMPIRE_PROBE_UI="1", EMPIRE_PROBE_INPUT="1")
    # The same offline utility the player gets, run with the packaged Node.
    checker = subprocess.run([install/"relay/node.exe","--no-global-search-paths",install/"support/check.cjs"],
                             cwd=profile/"cwd", env=env, capture_output=True, timeout=300,
                             creationflags=subprocess.CREATE_NO_WINDOW, stdin=subprocess.DEVNULL)
    (run/"verify-files.log").write_bytes(checker.stdout + checker.stderr)
    checker.check_returncode()
    with read_only(install, run.name) as denied:
        with client(profile, install, run, "play", env, stop) as game:
            pid = game.game.pid
            game.press("match/pause")
            current = clock(game.ui(lambda d:d.get("paused") and clock(d) >= 1, "Pause not displayed"))
            slot, saved = game.save()
            game.press("match/pause")
            game.ui(lambda d:clock(d) >= current+2, "Clock did not advance")
            game.press("match/pause")
            advanced = clock(game.ui(lambda d:d.get("paused") and clock(d) >= current+2, "No second pause"))
            game.load(current)
            _, restored = game.save()
            if saved != restored or saved[0] <= 0:
                raise RuntimeError("Quick-load did not restore the tick, world and checkpoint")
            digest = fingerprint(slot)
            game.grab(run/"loaded.png")
            game.press("btn-game-menu")
            game.press("menu/ask-surrender")
            game.press("menu/surrender")
            game.ui(lambda d:d["result"]=="败北" and "match/again" in d["at"],"No verdict or rematch")
            time.sleep(.4)
            game.grab(run/"result.png")
    faults = [missing(profile, install, run, env, "hud/hud.js", "P02"),
              missing(profile, install, run, env, "assets/audio/manifest.json", "P04")]
    with read_only(install, run.name) as denied_again:
        with client(profile, install, run, "restart", env, stop) as game:
            if fingerprint(slot) != digest:
                raise RuntimeError("Restart or recovery wrote to the original quick save")
            game.ui(lambda d:clock(d)>current+1, "No live second game")
            game.press("match/pause")
            game.ui(lambda d:d.get("paused") and clock(d)>current+1, "No second-game pause")
            game.load(current)
            game.grab(run/"restart.png")
            _, again = game.save()
            if again != saved:
                raise RuntimeError("Restart did not reproduce the saved state")
            print(f"[release] F5 {current}s -> {advanced}s -> F8 {current}s, defeat, P02 + P04, restart, tick {saved[0]}",flush=True)
            return dict(playPid=pid, restartPid=game.game.pid, privateProfile=True, seconds=[current,advanced,current],
                        restoredTick=saved[0], worldHash=saved[1], checkpoint=saved[2], quickBeforeRestart=digest,
                        quickFile=slot.name,
                        restartedSameState=True, playerSeat=0, faults=faults, accessDenied=[denied, denied_again],
                        accountIsolation="environment only", sdkPath=False, verdict="defeat")
