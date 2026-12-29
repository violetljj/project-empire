"""Cheap, repeatable checkout and runtime input fingerprints for desktop QA.

These are not build attestations. The game can be compiled in another checkout;
the current source tree and timestamps alone cannot establish which source it used.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools/desktop-package"))
from checkout_png import CheckoutPng
sys.path.pop(0)

INPUTS = ("Cargo.toml", "Cargo.lock", ".cargo/config.toml", "packages/contracts/src/skeleton.ts",
          "packages/data/src/packs/base/map-skeletons.ts", "packages/data/src/packs/desktop/content.json",
          "packages/data/src/packs/desktop/hearthford/chapters.json",
          "packages/data/src/packs/desktop/hearthford/field.json",
          "tools/map-preview/skeletons.mjs", "crates/empire-client/src/host/lobby.ps1")
# Do not treat launchers, measurement scripts or generators as compiler inputs.
# Explicit script exceptions above are embedded or consumed by build.rs.
COMPILED = (".rs", ".wesl", ".wgsl", ".json", ".html")
OFFSET_ALLOCATOR = "third_party/offset-allocator"
TEST_PARITY = "crates/empire-sim/src/nav/parity.rs"
HUD = "crates/empire-hud/src/webview/web"
UI = "packages/assets-gen/interface"


def sha(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def checkout(root):
    sources = [f":(glob){package}/src/**/*{suffix}"
               for package in ("crates/empire-*", OFFSET_ALLOCATOR) for suffix in COMPILED]
    sources.extend(f"{OFFSET_ALLOCATOR}/{name}" for name in ("Cargo.toml", "build.rs", "README.md"))
    git = subprocess.run(["git", "--no-optional-locks", "status", "--porcelain=v2", "--branch",
                          "--no-ahead-behind", "--", *INPUTS, *sources, "crates/*/fonts",
                          "crates/*/Cargo.toml", "crates/*/build.rs", f":(exclude){HUD}", f":(exclude){TEST_PARITY}",
                          ":(exclude,glob)**/tests.rs", ":(exclude,glob)**/tests/**", ":(exclude,glob)**/fixtures/**"],
                         cwd=root, capture_output=True, check=True, timeout=5,
                         creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    lines = git.stdout.splitlines()
    head = next((line.split()[-1].decode("ascii") for line in lines if line.startswith(b"# branch.oid ")), None)
    return head, any(not line.startswith(b"# ") for line in lines)


def identity(provenance, mode, inputs, root=ROOT):
    """Identity of this execution, distinct from a cache key or a build attestation."""
    try:
        git = subprocess.run(["git", "--no-optional-locks", "status", "--porcelain=v1", "--untracked-files=all"],
                             cwd=root, capture_output=True, check=True, timeout=12,
                             creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        # Non-z porcelain quotes embedded line breaks; a rename is one dirty path.
        count = len(git.stdout.splitlines())
    except (OSError, subprocess.SubprocessError):
        count = None
    payload = {k: provenance.get(k) for k in ("sourceSha256", "assetsSha256")}
    payload["options"] = inputs
    digest = hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf8")).hexdigest()
    return {"revision": provenance.get("commit"), "dirty": bool(count) if count is not None else None,
            "dirtyFiles": count, "exeSha256": provenance.get("exeSha256"), "inputSha256": digest,
            "runMode": mode, "options": inputs, "inputsComplete": all(v is not None for v in payload.values())}


def source_inputs(root):
    for name in INPUTS:
        yield root / name
    packages = sorted((root / "crates").glob("empire-*"))
    # Cargo.lock does not checksum a local patch. Keep old registry-only
    # checkouts unchanged, but don't silently omit a missing sparse subtree.
    allocator = root / OFFSET_ALLOCATOR
    manifest = root / "Cargo.toml"
    declared = manifest.is_file() and any(OFFSET_ALLOCATOR.encode() in line.partition(b"#")[0]
                                          for line in manifest.read_bytes().splitlines())
    if declared or (allocator / "Cargo.toml").is_file():
        packages.append(allocator)
        yield allocator / "README.md"  # included by src/lib.rs
    for package in packages:
        yield package / "Cargo.toml"
        if (package / "build.rs").is_file():
            yield package / "build.rs"
        for base in (package / "src", package / "fonts"):
            if not base.is_dir():
                continue
            for directory, folders, files in os.walk(base, onerror=_raise):
                parent = Path(directory)
                folders[:] = sorted(d for d in folders if d not in ("tests", "fixtures", "__pycache__")
                                    and parent / d != root / HUD)
                for name in sorted(files):
                    if (base.name == "fonts" or name.endswith(COMPILED)) and (
                            name != "tests.rs" and parent / name != root / TEST_PARITY):
                        yield parent / name


def _raise(error):
    raise error


def sources(root):
    digest = hashlib.sha256()
    latest, name = 0, ""
    for count, path in enumerate(source_inputs(root), 1):
        relative = path.relative_to(root).as_posix()
        digest.update(relative.encode("utf8") + b"\0" + bytes.fromhex(sha(path)))
        mtime = path.stat().st_mtime_ns
        if mtime > latest:
            latest, name = mtime, relative
    return {"sourceSha256": digest.hexdigest(), "sourceFiles": count,
            "newestSource": name, "newestSourceNs": str(latest)}


def inventory(base, label):
    # Keep DirEntry's cached attributes: on Windows, stat'ing paths instead
    # means opening thousands of handles for assets we never read in full.
    with os.scandir(base) as stream:
        entries = sorted(stream, key=lambda entry: entry.name)
    for entry in entries:
        if entry.name == ".desktop-cache":
            continue
        key = label + "/" + entry.name
        if entry.is_dir(follow_symlinks=False):
            yield from inventory(entry.path, key)
        else:
            yield key, entry


def assets(root, asset_root):
    digest = hashlib.sha256()
    count = 0
    manifests = {"assets/manifest.json", "assets/texture-formats.json",
                 "assets/audio/manifest.json", "assets/audio/music/cues.json"}
    for label, base in (("assets", asset_root / "assets"), ("hud", root / HUD), ("ui", root / UI)):
        for key, entry in inventory(base, label):
            stat = entry.stat(follow_symlinks=False)
            digest.update(f"{key}\0{stat.st_size}\0{stat.st_mtime_ns}\0".encode("utf8"))
            if key in manifests or label == "hud":
                digest.update(bytes.fromhex(sha(Path(entry.path))))
            count += 1
    # A sparse worktree may use the primary checkout's runtime. Never infer
    # authoring inputs for a custom deployment or include other cache files.
    if asset_root.name == "empire-client" and asset_root.parent.name == "crates":
        for key, stat, content in CheckoutPng(asset_root.parent.parent).fingerprints():
            digest.update(f"{key}\0{stat.st_size}\0{stat.st_mtime_ns}\0".encode("utf8"))
            digest.update(content)
            count += 1
    return {"assetsSha256": digest.hexdigest(), "assetFiles": count}


def capture(asset_root, binary, root=ROOT):
    start = time.monotonic()
    notes = ["Checkout inputs, not a build attestation. Timestamps are hints only.",
             "Dirty status covers selected source paths. HUD and interface paths assume this checkout.",
             "Runtime: paths, sizes, mtimes + manifest and HUD content; only the checkout PNG index is included "
             "from .desktop-cache. Not a full asset hash."]
    result = {"commit": None, "dirty": None, "sourceSha256": None, "assetsSha256": None,
              "assetRoot": str(asset_root), "notes": notes, "freshness": "unknown"}
    try:
        result["commit"], result["dirty"] = checkout(root)
    except (OSError, subprocess.SubprocessError):
        notes.append("Git revision unavailable.")
    try:
        result.update(sources(root))
        result["exeSha256"] = sha(binary)
        mtime = binary.stat().st_mtime_ns
        result["binaryModifiedNs"] = str(mtime)
        result["freshness"] = "stale" if int(result["newestSourceNs"]) > mtime else "not-newer"
        if result["freshness"] == "stale":
            notes.append("A checkout source is newer than the executable: " + result["newestSource"])
    except OSError as exc:
        notes.append("Source or executable inaccessible: " + str(exc))
    try:
        result.update(assets(root, asset_root))
    except (OSError, ValueError) as exc:
        result["freshness"] = "unknown"
        notes.append("Runtime inputs inaccessible: " + str(exc))
    result["elapsedMs"] = round((time.monotonic() - start) * 1000)
    return result


def reconcile(before, after):
    before["endScanMs"] = after["elapsedMs"]
    for field in ("sourceSha256", "assetsSha256"):
        if before[field] is None or after[field] is None:
            before["notes"].append(f"Could not compare {field} across the run.")
            if before["freshness"] != "changed":
                before["freshness"] = "unknown"
        elif before[field] != after[field]:
            before["freshness"] = "changed"
            before["notes"].append(f"{field} changed during QA; results may span different inputs.")
            before.setdefault("end", {})[field] = after[field]
    if before["commit"] != after["commit"]:
        before["notes"].append("Git HEAD moved during QA.")
        before.setdefault("end", {})["commit"] = after["commit"]
    if before.get("exeSha256") != after.get("exeSha256"):
        before["freshness"] = "changed"
        before["notes"].append("Executable was replaced during this run.")
        before.setdefault("end", {})["exeSha256"] = after.get("exeSha256")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exe", type=Path)
    args = parser.parse_args()
    sys.path.insert(0, str(ROOT / "tools/desktop-probe"))
    from runtime import asset_root, primary_checkout

    start = time.monotonic()
    primary = primary_checkout()
    path = (args.exe or Path(os.environ.get("EMPIRE_PROBE_EXE", primary / "target/debug/empire-client.exe"))).resolve()
    report = capture(asset_root(primary, os.environ), path)
    report["executableSource"] = str(path)
    try:
        report["binarySha256"] = sha(path)
    except OSError:
        report["binarySha256"] = None
    report["elapsedMs"] = round((time.monotonic() - start) * 1000)
    print(json.dumps(report))


if __name__ == "__main__":
    main()
