"""Stage the Windows debug client and its non-system PE imports in a private run."""
import ctypes
from ctypes import wintypes
import json
import mmap
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import time
from uuid import uuid4

from retire import RUNS, ROOT, remember_copy, release_binaries, stage_receipt


def primary_checkout():
    result = subprocess.run(
        ["git", "rev-parse", "--path-format=absolute", "--git-common-dir"],
        cwd=ROOT, capture_output=True, text=True, creationflags=subprocess.CREATE_NO_WINDOW,
    )
    return Path(result.stdout.strip()).parent if result.returncode == 0 else ROOT


def asset_root(primary, env):
    local = ROOT / "crates/empire-client"
    default = local if (local / "assets/manifest.json").is_file() else primary / "crates/empire-client"
    return Path(env.get("BEVY_ASSET_ROOT", default)).resolve()


def imports(path):
    # IMAGE_IMPORT_DESCRIPTOR.Name is an RVA, converted via the section table.
    with path.open("rb") as file, mmap.mmap(file.fileno(), 0, access=mmap.ACCESS_READ) as pe:
        nt = struct.unpack_from("<I", pe, 60)[0]
        if pe[nt:nt + 4] != b"PE\0\0":
            raise ValueError(f"Invalid Windows executable: {path}")
        count, optional_size = (struct.unpack_from("<H", pe, nt + n)[0] for n in (6, 20))
        optional = nt + 24
        directories = optional + (112 if struct.unpack_from("<H", pe, optional)[0] == 0x20b else 96)
        table, size = struct.unpack_from("<II", pe, directories + 8)
        if not table:
            return []
        sections = [struct.unpack_from("<IIII", pe, optional + optional_size + i * 40 + 8)
                    for i in range(count)]

        def offset(rva):
            for virtual_size, start, raw_size, raw in sections:
                if start <= rva < start + max(raw_size, virtual_size):
                    return raw + rva - start
            raise ValueError(f"Invalid import address in {path}")

        names = []
        start = offset(table)
        for pos in range(start, start + size, 20):
            name = struct.unpack_from("<I", pe, pos + 12)[0]
            if not name:
                break
            at = offset(name)
            names.append(pe[at:pe.find(b"\0", at)].decode("ascii"))
        return names


def file_identity(path):
    stat = path.stat()
    return stat.st_dev, stat.st_ino, stat.st_size, stat.st_mtime_ns


def stage(exe, run):
    system = Path(os.environ["SystemRoot"]) / "System32"
    paths = [exe.parent, exe.parent / "deps"]
    rustc = shutil.which("rustc")
    if rustc:
        result = subprocess.run([rustc, "--print", "target-libdir"], capture_output=True,
                                text=True, creationflags=subprocess.CREATE_NO_WINDOW)
        if result.returncode == 0:
            paths.append(Path(result.stdout.strip()))
    paths.extend(Path(p) for p in os.get_exec_path() if p)
    pending = [(exe, run / "empire-client.exe")]
    inputs = {}
    while pending:
        source, dest = pending.pop()
        if dest.exists():
            continue
        inputs[source] = file_identity(source)
        shutil.copy2(source, dest)
        remember_copy(dest)
        try:
            dependencies = imports(dest)
        except struct.error as exc:
            raise ValueError(f"Truncated Windows executable: {source}") from exc
        for name in dependencies:
            if name != Path(name).name or ":" in name or not name.lower().endswith(".dll"):
                raise ValueError(f"Invalid DLL import: {name!r}")
            if name.lower().startswith(("api-ms-", "ext-ms-")) or (system / name).is_file():
                continue
            dependency = next((d / name for d in paths if (d / name).is_file()), None)
            if dependency is None:
                raise FileNotFoundError(f"{source.name} requires {name}; check the Rust toolchain/PATH")
            pending.append((dependency, run / name))
    # GPU work may overlap compilation. Never launch a mixture of files
    # observed changing as we copied the executable and its local imports.
    for source, identity in inputs.items():
        if file_identity(source) != identity:
            raise RuntimeError(f"Build output changed while staging: {source}; retry after linking")
    with (run / "empire-client.exe").open("rb") as f, mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as pe:
        if pe.find(b"EMPIRE_READY") < 0 or pe.find(b"EMPIRE_WINDOW_BACKGROUND") < 0:
            raise RuntimeError("Rebuild the debug empire-client with desktop-probe support")


def process_path(pid):
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.OpenProcess.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
    kernel.OpenProcess.restype = wintypes.HANDLE
    handle = kernel.OpenProcess(0x1000, False, pid)
    if not handle:
        return None
    try:
        kernel.QueryFullProcessImageNameW.argtypes = (
            wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD))
        buf = ctypes.create_unicode_buffer(32768)
        length = wintypes.DWORD(len(buf))
        if kernel.QueryFullProcessImageNameW(handle, 0, buf, ctypes.byref(length)):
            return Path(buf.value)
    finally:
        kernel.CloseHandle.argtypes = (wintypes.HANDLE,)
        kernel.CloseHandle(handle)
    return None


def close_game(data, win32):
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.OpenProcess.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
    kernel.OpenProcess.restype = wintypes.HANDLE
    kernel.WaitForSingleObject.argtypes = (wintypes.HANDLE, wintypes.DWORD)
    kernel.GetExitCodeProcess.argtypes = (wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD))
    kernel.CloseHandle.argtypes = (wintypes.HANDLE,)
    handle = kernel.OpenProcess(0x100000 | 0x1000, False, data["pid"])  # SYNCHRONIZE | QUERY_LIMITED_INFORMATION
    if not handle:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        win32.close(data["hwnd"])
        if kernel.WaitForSingleObject(handle, 10000) != 0:
            raise TimeoutError("Client did not exit after WM_CLOSE")
        code = wintypes.DWORD()
        if not kernel.GetExitCodeProcess(handle, ctypes.byref(code)):
            raise ctypes.WinError(ctypes.get_last_error())
        return code.value
    finally:
        kernel.CloseHandle(handle)


def launch_environment(args):
    env = dict(os.environ)
    env.update(EMPIRE_WEBVIEW2_HUD="1", RUST_LOG="info,wgpu=warn,naga=warn,empire_client::hud=debug",
               NO_COLOR="1")
    debug = None
    for item in args.env:
        key, sep, value = item.partition("=")
        if not sep or not re.fullmatch(r"[a-zA-Z_][a-zA-Z_0-9]*", key):
            raise ValueError(f"Expected --env K=V, got {item!r}")
        if key.upper() == "WGPU_DEBUG":
            debug = value
        else:
            env[key] = value
    if args.size:
        env["EMPIRE_PROBE_SIZE"] = "%dx%d" % args.size
    if args.scale:
        env["EMPIRE_PROBE_SCALE"] = env["EMPIRE_WEBVIEW2_SCALE"] = str(args.scale)
    if getattr(args, "clean_sdk", False):
        # Affect only the launched game: the staging process still needs its
        # Rust toolchain. No user environment or driver cache is modified.
        system = Path(env["SYSTEMROOT"])
        env = {k:v for k,v in env.items() if not k.upper().startswith(
               ("WGPU_", "VK_", "VULKAN_", "CARGO_", "RUSTUP_", "DXC_", "DIRECTX_"))}
        env.update(PATH=os.pathsep.join(map(str,(system / "System32", system))),
                   WGPU_BACKEND=args.backend)
        # An explicit QA request, never inherited from the developer shell.
        if adapter := getattr(args, "adapter", None):
            env["WGPU_ADAPTER_NAME"] = adapter
    # Apply after SDK isolation. Explicit --env wins, but a clean run never
    # inherits SDK overrides from the shell.
    env["WGPU_DEBUG"] = debug if debug is not None else env.get("WGPU_DEBUG", "0")
    return env


def launch(args, win32, *, lobby=None):
    primary = primary_checkout()
    exe = Path(os.environ.get("EMPIRE_PROBE_EXE", primary / "target/debug/empire-client.exe")).resolve()
    if not exe.is_file():
        raise FileNotFoundError(f"Build empire-client first: {exe}")
    env = launch_environment(args)
    env["BEVY_ASSET_ROOT"] = str(asset_root(primary, env))
    run = RUNS / uuid4().hex
    run.mkdir(parents=True)
    log = run / "game.log"
    env.update(EMPIRE_WINDOW_BACKGROUND="1", EMPIRE_WEBVIEW2_DATA_DIR=str(run / "webview"),
               EMPIRE_PROBE_LOG=str(log))
    game = None
    try:
        stage(exe, run)
        if lobby is not None:
            profile = run / "webview"
            profile.mkdir()
            (profile / "skirmish-lobby.json").write_text(json.dumps(lobby), encoding="utf8")
        with log.open("wb") as out:
            created_us = time.time_ns() // 1000
            game = subprocess.Popen([run / "empire-client.exe"], cwd=run, env=env,
                                    stdout=out, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                                    creationflags=subprocess.CREATE_NO_WINDOW)
        end = time.monotonic() + args.timeout
        with log.open("rb") as stream:
            buffer = b""
            ready = False
            while time.monotonic() < end:
                if game.poll() is not None:
                    raise RuntimeError(f"Client exited {game.returncode} before readiness; see {log}")
                if not ready:
                    lines = (buffer + stream.read()).split(b"\n")
                    buffer = lines.pop()
                    ready = any(line.rstrip(b"\r") == b"EMPIRE_READY" for line in lines)
                if ready and (hwnd := win32.find_window(game.pid)):
                    if args.size and win32.client_size(hwnd) != args.size:
                        win32.resize(hwnd, *args.size)
                    data = {"run": run.name, "pid": game.pid, "hwnd": hwnd, "log": str(log),
                            "createdUs": created_us}
                    temp = run / "run.tmp"
                    temp.write_text(json.dumps({**data, "staged": stage_receipt(run)}), encoding="utf8")
                    temp.replace(run / "run.json")
                    return data
                time.sleep(.05)
        raise TimeoutError(f"Timed out waiting for EMPIRE_READY; see {log}")
    except BaseException:
        if game is not None and game.poll() is None:
            game.terminate()
            game.wait(10)
        release_binaries(run)
        raise
