"""Build the optional source-checkout VAT2 mirror using the shipping packer.

Run via motion-cache.ps1. A stale or interrupted bake never replaces authored data.
"""
import hashlib
import json
import os
from pathlib import Path
import argparse
import uuid

import motion
from package import inputs

ROOT = Path(__file__).resolve().parents[2]
CACHE = ROOT / "crates/empire-client/assets/.desktop-cache/vat2"
LAYERS = ("vat.json", "positions.png", "normals.png")


def stamp(path):
    st = path.stat()
    return [st.st_size, st.st_mtime_ns]


def write(folder, name, data, hashes):
    target = folder / name
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("xb") as stream:
        stream.write(data)
    hashes[name] = hashlib.sha256(data).hexdigest()


def sources(files):
    return {k: v for k, v in files.items() if k.startswith("assets/vat/")}


def snapshot(selected):
    return {k: stamp(v) for k, v in selected.items()}


def digest(stamps):
    return hashlib.sha256(json.dumps(stamps, sort_keys=True).encode()).hexdigest()


def intact(receipt, folder, selected):
    if digest(snapshot(selected)) != receipt.get("sourceDigest"):
        return False
    try:
        hashes = json.loads((folder / "contents.json").read_bytes())
        if not hashes or receipt != json.loads((folder / "index.json").read_bytes()):
            return False
        for name, expected in hashes.items():
            file = folder / name
            if not file.resolve().is_relative_to(folder.resolve()):
                return False
            with file.open("rb") as stream:
                if hashlib.file_digest(stream, "sha256").hexdigest() != expected:
                    return False
    except (OSError, ValueError, AttributeError):
        return False
    return True


def install(files, folder):
    if motion.zstd is None:
        raise RuntimeError("This developer cache requires Python 3.14+ with NumPy")
    selected = sources(files)
    stamps = snapshot(selected)
    if not selected:
        raise ValueError("No VAT assets selected")
    groups = {name.split("/")[2] for name in selected}
    hashes = {}
    replaced = set()
    raw = sum(stamp(p)[0] for p in files.values())
    equivalent = sum(v[0] for v in stamps.values())
    before = equivalent
    for source, name, data in motion.replacements(selected):
        if not name.startswith("assets/vat/") or ".." in Path(name).parts:
            raise ValueError(f"Invalid VAT path: {name}")
        write(folder, name.removeprefix("assets/"), data, hashes)
        equivalent += len(data)
        if source:
            replaced.add(source)
            equivalent -= stamps[source][0]
            if len(replaced) % 40 == 0:
                print("Verified", len(replaced), "layers", flush=True)

    pairs = {}
    for key in sorted(groups):
        base = f"assets/vat/{key}/"
        if all(base + file in replaced for file in LAYERS[1:]):
            write(folder, f"vat/{key}/vat.json", selected[base + "vat.json"].read_bytes(), hashes)
            pairs[key] = [stamps[base + layer] for layer in LAYERS]
    if not pairs:
        raise ValueError("Not a single verified animation pair")
    if stamps != snapshot(selected):
        raise ValueError("Animation sources changed. Regenerate after the current bake.")
    metrics = dict(sets=len(groups), pairs=len(pairs), layers=len(replaced),
                   sharedPages=sum(k.endswith(".evp") for k in hashes),
                   rawMotion=before, packedMotion=equivalent, sourceResources=raw,
                   vatOnlyResources=raw - before + equivalent)
    receipt = dict(version=1, generation=folder.name, units=pairs, metrics=metrics,
                   sourceDigest=digest(stamps))
    write(folder, "index.json", json.dumps(receipt, separators=(",", ":")).encode(), hashes)
    (folder / "contents.json").write_text(json.dumps(hashes, sort_keys=True), "utf8")
    return receipt


def publish(refresh=False):
    current = CACHE / "current.json"
    files = inputs(ROOT)
    if current.exists():
        old = json.loads(current.read_bytes())
        if old.get("version") != 1 or uuid.UUID(old["generation"]).hex != old["generation"]:
            raise ValueError("Unknown motion cache format")
        if not refresh and intact(old, CACHE / old["generation"], sources(files)):
            print("Verified installed motion; unchanged:", old["generation"])
            return
    folder = CACHE / uuid.uuid4().hex
    folder.mkdir(parents=True, exist_ok=False)
    print("Preparing", folder, flush=True)
    receipt = install(files, folder)
    # The pointer only changes once both layers and every shared page are present.
    pending = folder / "publish.json"
    pending.write_bytes((folder / "index.json").read_bytes())
    os.replace(pending, current)
    print(json.dumps(receipt["metrics"]), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--refresh", action="store_true")
    publish(parser.parse_args().refresh)
