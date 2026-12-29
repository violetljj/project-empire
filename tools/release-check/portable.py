"""Inspect or stage an existing local portable package, then launch without checkout overrides."""
from contextlib import nullcontext
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import sys
import time
from zipfile import BadZipFile, ZipFile

TOOLS = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(TOOLS / subdir) for subdir in ("desktop-package", "desktop-probe", "qa-desktop")]
from package import FONT_NOTICE, RELAY_FILES, reject_link
from case import telemetry
from package_evidence import describe, copy_member

FOLDER = "代号 帝国"

REQUIRED = RELAY_FILES | {"empire-client.exe", "assets/texture-formats.json", "assets/audio/manifest.json",
            "assets/audio/music/cues.json", "hud/index.html", "hud/hud.js", "hud/lobby.html",
            "ui/fonts/empire-serif.woff2", FONT_NOTICE}
RESERVED = re.compile(r"(?:con|prn|aux|nul|com[1-9¹²³]|lpt[1-9¹²³])(?:\.|$)", re.I)


def safe_name(name):
    # Never let archive aliases redirect writes outside our fresh installation.
    for part in name.split("/"):
        if (not part or part.endswith((".", " ")) or RESERVED.match(part)
                or re.search(r'[\x00-\x1f<>:"\\|?*]', part)):
            raise ValueError(f"Unsafe package path: {name!r}")


def inventory(source, archive):
    if archive is not None:
        for entry in archive.infolist():
            if entry.orig_filename != entry.filename or stat.S_ISLNK(entry.external_attr >> 16):
                raise ValueError(f"Invalid or linked ZIP member: {entry.orig_filename!r}")
            safe_name(entry.filename.removesuffix("/"))
            if not entry.is_dir():
                yield entry.filename, entry.file_size, entry
    else:
        reject_link(source)
        # Reject a development target directory before walking its build cache.
        if missing := [name for name in sorted(REQUIRED) if not (source / name).is_file()]:
            raise ValueError("Not a portable folder; missing: " + ", ".join(missing))

        def fail(error):
            raise error

        for folder, subdirs, names in os.walk(source, onerror=fail):
            for child in subdirs + names:
                reject_link(Path(folder) / child)
            for child in names:
                path = Path(folder) / child
                yield path.relative_to(source).as_posix(), path.stat().st_size, path


def prepare(kind, source, scratch=None):
    if scratch is not None and scratch.is_relative_to(source):
        raise ValueError("The package may not contain the staging directory")
    with ZipFile(source) if kind == "zip" else nullcontext() as archive:
        files = list(inventory(source, archive))
        names = {name.casefold() for name, _, _ in files}
        if len(files) != len(names):
            raise ValueError("Duplicate package names on Windows")
        missing = REQUIRED - {name for name, size, _ in files if size > 0}
        if missing:
            raise ValueError("Missing or empty portable files: " + ", ".join(sorted(missing)))
        if any(name.startswith("bevy_dylib") and name.endswith(".dll") for name in names):
            raise ValueError("Use a portable release, not a dynamic debug build")
        total = sum(size for _, size, _ in files)
        print(f"[release] {len(files)} entries; layout OK; {total:,} bytes uncompressed", flush=True)
        read = archive.read if archive else lambda name: (source/name).read_bytes()
        recorded = describe(files, read)
        if recorded:
            print(f"[release] Build {recorded['versions']['revision'][:12]}, {recorded['counts']}", flush=True)
        else:
            print("[release] Legacy layout without a build inventory. No SHA or origin claim.",flush=True)
        if scratch is None and not recorded:
            return
        if scratch is not None:
            if total > shutil.disk_usage(scratch).free:
                raise OSError(f"Insufficient space for portable copy in {scratch}")
            install = scratch / FOLDER
            install.mkdir()
        for name, size, entry in files:
            target = install / name if scratch is not None else None
            if target:
                target.parent.mkdir(parents=True, exist_ok=True)
            with (archive.open(entry) if archive else entry.open("rb")) as src, (
                target.open("xb") if target else nullcontext()
            ) as dst:
                copy_member(src,dst,name, recorded["items"].get(name) if recorded else None)
            if target and target.stat().st_size != size:
                raise ValueError(f"Truncated portable file: {name}")
        if recorded:
            print(f"[release] {len(recorded['items'])} payload SHA-256 checks passed",flush=True)


def environment(profile):
    # Do not inherit source-tree asset resolution, match overrides, a user's
    # WebView session, or Cargo PATH entries that could mask a missing runtime.
    env = {k: v for k, v in os.environ.items()
           if not k.upper().startswith(("EMPIRE_", "CARGO_", "RUSTUP_", "BEVY_", "WGPU_", "WEBVIEW2_",
                                         "NODE_", "VULKAN_", "VK_", "DXC_", "DIRECTX_"))}
    system = Path(env["SYSTEMROOT"])
    env.update(PATH=os.pathsep.join(map(str, (system / "System32", system))),
               USERPROFILE=str(profile), HOME=str(profile), HOMEDRIVE=profile.drive,
               HOMEPATH=str(profile)[len(profile.drive):],
               APPDATA=str(profile / "roaming"), LOCALAPPDATA=str(profile / "local"),
               TEMP=str(profile / "temp"), TMP=str(profile / "temp"),
               EMPIRE_WEBVIEW2_DATA_DIR=str(profile / "webview"), EMPIRE_WEBVIEW2_HUD="1",
               EMPIRE_MAP_SKELETON="twin_river_crossings", EMPIRE_MAP_SEED="1388",
               EMPIRE_FREEZE_AT="20", EMPIRE_AI="off", EMPIRE_AUDIO="0", NO_COLOR="1",
               EMPIRE_WINDOW_BACKGROUND="1", EMPIRE_PROBE_SIZE="1280x720",
               EMPIRE_PORTABLE_SMOKE="1", EMPIRE_NO_DIALOG="1", WGPU_DEBUG="0",
               RUST_LOG="info,wgpu=warn,naga=warn,bevy_asset::io::file=debug,empire_client::hud=debug")
    return env


def evidence(log, assets):
    # EMPIRE_READY is debug-only. Require the native
    # release's own resource, host, simulation, WebView and HWND signals instead.
    data = telemetry(log)
    failure = re.search(r"panicked at|WebView2 HUD (?:unavailable|process failed)", log)
    if data["errors"] or failure:
        raise RuntimeError(data["errors"][0] if data["errors"] else failure[0])
    roots = re.findall(r"Asset Server using (.+?) as its base path\.", log)
    if any(Path(item.removeprefix("\\\\?\\")).resolve() != assets for item in roots):
        raise RuntimeError(f"Bevy loaded assets outside the portable installation: {roots}")
    if (roots and re.search(r"Opening .+ on seed 1388 \(", log)
            and "WebView2 HUD attached by DirectComposition" in log
            and data["hitRegionCount"] and data["frozenTick"] == 20):
        return data["checkpointHash"]
    return None


def stop(game, win32):
    if game.poll() is not None:
        return
    try:
        hwnd = win32.find_window(game.pid)
        if hwnd and win32.pid_of(hwnd) == game.pid and game.poll() is None:
            win32.close(hwnd)
            game.wait(timeout=4)
    except (OSError, subprocess.TimeoutExpired):
        pass
    finally:
        if game.poll() is None:
            game.terminate()  # Owned Popen handle only. Never use taskkill by name.
            game.wait(timeout=5)


def field_visible(frame):
    # The HUD can be ready before Bevy has presented a single terrain pixel.
    # The fixed twin-river opening spawns on lit grass in the middle of the view.
    w, h = frame.width, frame.height
    pixels = [bytes(frame.bgra[i:i+3])
              for y in range(h//3, 2*h//3, 12) for x in range(w//3, 2*w//3, 12)
              for i in (4*(y*w+x),)]
    # The models also arrive a frame before terrain. At that point most of
    # the center is the blue-black clear color, even though the HUD is live.
    lit = [pixel for pixel in pixels if pixel[1] >= 60]
    return len(lit) * 3 >= len(pixels) * 2 and len(set(lit)) >= 32


def probe(profile, install, run):
    import win32

    relay = install / "relay"
    log = run / "game.log"
    with log.open("xb") as out:
        subprocess.run([relay / "node.exe", "--no-global-search-paths", Path(__file__).resolve().with_name("relay-smoke.mjs"),
                        relay / "server.cjs"], env=environment(profile), cwd=profile / "cwd", timeout=50,
                       stdout=out, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, check=True,
                       creationflags=subprocess.CREATE_NO_WINDOW)
        start = time.monotonic()
        game = subprocess.Popen([install / "empire-client.exe"], cwd=profile / "cwd",
                                env=environment(profile), stdout=out, stderr=subprocess.STDOUT,
                                stdin=subprocess.DEVNULL, creationflags=subprocess.CREATE_NO_WINDOW)
    presented = 0
    try:
        while time.monotonic() - start < 75:
            if game.poll() is not None:
                raise RuntimeError(f"Portable client exited early ({game.returncode})")
            text = log.read_text(encoding="utf-8", errors="replace")
            checkpoint = evidence(text[:text.rfind("\n") + 1], install / "assets")
            if checkpoint and (hwnd := win32.find_window(game.pid)):
                frame = win32.capture(hwnd)
                presented = presented + 1 if field_visible(frame) else 0
                if presented >= 2:
                    startup = round((time.monotonic() - start) * 1000)
                    frame.save(run / "window.png")
                    if game.poll() is not None:
                        raise RuntimeError("Portable client exited during window capture")
                    with (install / "empire-client.exe").open("rb") as exe:
                        digest = hashlib.file_digest(exe, "sha256").hexdigest()
                    receipt = {"pid": game.pid, "assetRoot": str(install / "assets"), "exeSha256": digest,
                               "loopbackRelay": "host + guest vs 2 AI",
                               "p2pRuntime": "local direct RTC + matching order",
                               "map": "twin_river_crossings", "seed": 1388, "tick": 20, "checkpointHash": checkpoint,
                               "startupMs": startup, "viewport": [frame.width, frame.height]}
                    print(f"[release] PID {game.pid}, seeded map 1388, tick 20 hash {checkpoint}, "
                          f"WebView2 + {frame.width}x{frame.height} window, {startup} ms", flush=True)
                    return receipt
            time.sleep(.15)
        raise TimeoutError(f"Portable window or runtime evidence missing after 75s: {log}")
    finally:
        stop(game, win32)


def private_profile(profile):
    for name in ("roaming", "local", "temp", "webview", "cwd"):
        (profile / name).mkdir(parents=True)
    return profile


def launch(scratch, run, previous=None):
    from release_support import VERSION
    from portable_game import journey, snapshot

    profile = private_profile(scratch / "profile")
    install = scratch / FOLDER
    modern = (install / VERSION).is_file()
    if previous and not modern:
        raise ValueError("The previous-save test needs a current build with the field probe")
    before = snapshot(install) if modern else None
    receipt = probe(profile, install, run)
    if modern:
        version = json.loads((install / VERSION).read_bytes())
        if receipt["exeSha256"] != version["executableSha256"]:
            raise RuntimeError("Executable changed after staging")
        receipt["identity"] = {k:v for k,v in version.items() if k != "startup"}
        receipt["journey"] = journey(profile, install, run, environment, stop)
        if previous:
            from upgrade import upgrade
            other = private_profile(scratch / "previous")
            receipt["upgrade"] = upgrade(other, install, run, environment, stop, previous,
                                         receipt["journey"]["quickFile"])
        if snapshot(install) != before:
            raise RuntimeError("Installation changed during the isolated game")
        receipt["installUnchanged"] = True
    with (run / "launch.json").open("x", encoding="utf8") as file:
        json.dump(receipt, file, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    try:
        mode, *args = sys.argv[1:]
        if mode == "launch":
            if json.loads(os.environ.get("EMPIRE_JOB_LOCK_LEASE", "{}")).get("resource") != "gpu":
                raise ValueError("Use verify:release to launch in the GPU queue")
            launch(*map(Path, args))
        elif mode in ("stage", "check"):
            kind, source, *work = args
            prepare(kind, Path(source).resolve(strict=True), *map(Path, work))
        else:
            raise ValueError("Use verify:release --help")
    except (OSError, RuntimeError, ValueError, BadZipFile) as error:
        sys.exit(f"[release] {error}")
