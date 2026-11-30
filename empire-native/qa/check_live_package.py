"""Check a portable Windows live build, its ZIP, and the bundled simulation process."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import zipfile


def file_hash(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def check_archive(bundle, archive, expected):
    with zipfile.ZipFile(archive) as compressed:
        names = compressed.namelist()
        if len(names) != len(expected) or set(names) != expected:
            raise ValueError("ZIP files differ from the portable distribution manifest")
        for name in names:
            with compressed.open(name) as stream:
                if hashlib.file_digest(stream, "sha256").hexdigest() != file_hash(bundle / name):
                    raise ValueError(f"ZIP member differs from its deployed file: {name}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bundle", type=Path)
    parser.add_argument("--archive", type=Path, help="also verify every archived member")
    parser.add_argument("--out", type=Path, help="save results as JSON")
    args = parser.parse_args()
    bundle = args.bundle.resolve(strict=True)
    scene = json.loads((bundle / "scene/scene.json").read_bytes())
    runtime = bundle / "runtime"
    manifest = json.loads((runtime / "manifest.json").read_bytes())
    if not scene.get("live") or manifest["revision"] != scene["sourceRevision"]:
        raise ValueError("Scene and simulation are from different builds")
    for name, sha in manifest["files"].items():
        if Path(name).name != name or file_hash(runtime / name) != sha:
            raise ValueError(f"Simulation dependency checksum failed: {name}")
    expected = {"empire-native.exe", "使用说明.txt", "scene/scene.bin", "scene/scene.json",
                "runtime/manifest.json", *("scene/" + name for name in scene["textures"]),
                *("runtime/" + name for name in manifest["files"])}
    missing = [name for name in expected if not (bundle / name).is_file()]
    if missing:
        raise ValueError(f"Missing distribution files: {missing}")
    if args.archive:
        check_archive(bundle, args.archive, expected)

    system32 = Path(os.environ["SystemRoot"]) / "System32"
    environment = {k: v for k, v in os.environ.items()
                   if not k.upper().startswith("NODE_") and k.upper() != "PATH"}
    environment["PATH"] = str(system32)
    if shutil.which("node.exe", path=str(system32)):
        raise ValueError("A system Node installation is visible in the isolated PATH")
    result = subprocess.run([runtime / "node.exe", runtime / "host.mjs", "--start-tick", str(scene["tick"])],
                            input='{"op":"step","count":1}\n{"op":"quit"}\n', cwd=system32,
                            capture_output=True, text=True, encoding="utf-8", env=environment, timeout=180)
    if result.returncode:
        raise RuntimeError(result.stderr)
    ready, frame = [json.loads(line) for line in result.stdout.splitlines()]
    if (ready["type"] != "ready" or frame["type"] != "frame"
            or ready["tick"] != scene["tick"] or ready["stateHash"] != scene["stateHash"]
            or frame["tick"] != ready["tick"] + 1 or len(ready["seats"]) != 6
            or ready["revision"] != manifest["revision"] or ready["replaySha256"] != manifest["replaySha256"]):
        raise ValueError("Portable simulation did not reproduce the Blackwood 3v3 boundary and next tick")
    report = {"bundle": str(bundle), "files": len(expected), "archiveChecked": bool(args.archive),
              "executableSha256": file_hash(bundle / "empire-native.exe"), "nodeVersion": manifest["nodeVersion"],
              "isolatedPath": str(system32), "replaySha256": ready["replaySha256"], "seats": len(ready["seats"]),
              "ticks": [{"tick": entry["tick"], "stateHash": entry["stateHash"]} for entry in (ready, frame)]}
    text = json.dumps(report, indent=2, ensure_ascii=False)
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text + "\n", encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
