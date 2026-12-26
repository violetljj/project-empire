"""Compare the same desktop content, EXE, relay, support files and ZIP settings.

Run after release-check has staged a universal ZIP from this checkout. The
controls are counted streams, not extra installs. Optionally emit a new
BC7 and PNG-only ZIPs using that exact release without another Cargo build.
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from compact import MAPPING, png_exclusions
from geometry import compressed, decode
from package import archive as publish, inputs, png_signature, write_zip
from release_support import LIST, README, SUPPORT, VERSION, emit, source_index
from sources import ALLOCATOR_NOTICE


class ByteCount:
    """ZIP rewrites local headers: counting write() lengths alone overestimates every member."""

    def __init__(self):
        self.cursor = self.length = 0

    def tell(self):
        return self.cursor

    def seek(self, offset, whence=0):
        self.cursor = (0, self.cursor, self.length)[whence] + offset
        return self.cursor

    def write(self, data):
        self.cursor += len(data)
        self.length = max(self.length, self.cursor)
        return len(data)

    def flush(self):
        pass


def count(files, expected=None):
    sink = ByteCount()
    members = write_zip(sink, files, expected=expected)
    totals, payload = Counter(), Counter()
    for item in members:
        name = item.filename
        category = name.split("/", 1)[0]
        if category == "assets":
            category = name.split("/")[1]
            if name.startswith("assets/textures/fallback/"):
                category = "fallback"
        totals[category] += item.file_size
        payload[category] += item.compress_size
    # GLBs used to benefit from ZIP deflate. Their installation savings
    # cannot be counted a second time as a reduction in transfer bytes.
    return {"files": len(files), "installedBytes": sum(totals.values()), "zipBytes": sink.length,
            "components": dict(sorted(totals.items())), "zipPayload": dict(sorted(payload.items())),
            "zipOverheadBytes": sink.length - sum(payload.values())}


def verified_install(archive, install):
    with ZipFile(archive) as zipped:
        if any("\\" in name or ":" in name or ".." in name.split("/") or name.startswith("/")
               for name in zipped.namelist()):
            raise ValueError("Unsafe archive member")
        actual = {name: install / name for name in zipped.namelist()}
        if len(actual) != len(zipped.namelist()):
            raise ValueError("Duplicate archive member")
        meta = json.loads(zipped.read(VERSION))
        data = zipped.read(LIST)
        if (meta["profile"] != "universal" or data != (install / LIST).read_bytes()
                or zipped.read(VERSION) != (install / VERSION).read_bytes()
                or hashlib.sha256(data).hexdigest() != meta["payloadSha256"]):
            raise ValueError("Expected the verified installation of this universal ZIP")
        records = json.loads(data)["items"]
        raw_mapping = zipped.read(MAPPING)
        if set(records) | {LIST, VERSION} != actual.keys():
            raise ValueError("Unexpected members in the universal ZIP")
        if (hashlib.sha256(raw_mapping).hexdigest() != records[MAPPING]["sha256"]
                or raw_mapping != actual[MAPPING].read_bytes()):
            raise ValueError("The universal texture mapping is corrupt")
    return actual, meta, records, raw_mapping


def png_layout(archive, install, work):
    """Reuse the verified universal bytes in place, generating only the new support files."""
    actual, meta, records, _ = verified_install(archive, install)
    exclude = png_exclusions(actual, png_signature) | SUPPORT
    payload = {name: path for name, path in actual.items() if name not in exclude}
    refs = {name: {k: v for k, v in records[name].items() if k not in ("bytes", "sha256")} for name in payload}
    work.mkdir()
    members, stamps = emit(work, payload, dict(meta, profile="png"), refs)
    for name, item in json.loads(members[LIST].read_bytes())["items"].items():
        if name != README and records.get(name) != item:
            raise ValueError(f"Not the same build as the universal ZIP: {name}")
    result = count(members, stamps)
    result["payloadSha256"] = json.loads(members[VERSION].read_bytes())["payloadSha256"]
    return result, members, stamps


def profiles(root, archive, install, work):
    """Return the measured profiles and sealed BC7 inputs. No second full-size ZIP required."""
    actual, meta, records, raw_mapping = verified_install(archive, install)
    universal = count(actual)
    universal["payloadSha256"] = meta["payloadSha256"]
    if universal["zipBytes"] != archive.stat().st_size:
        raise ValueError("The measured stream does not match the real ZIP")
    original = inputs(root)
    shared = {name: path for name, path in actual.items() if name == ALLOCATOR_NOTICE or name.startswith("relay/")}
    exe = {"empire-client.exe": actual["empire-client.exe"]}

    def layout(files, profile, *, current=False):
        members = {**exe, **files, **shared}
        members, stamps = emit(work, members, dict(meta, profile=profile), source_index(root, members))
        result = count(members, stamps)
        result["payloadSha256"] = json.loads(members[VERSION].read_bytes())["payloadSha256"]
        if current:
            # Only the texture fallback table and profile label may change
            # within this subset of the original payload.
            for name, item in json.loads(members[LIST].read_bytes())["items"].items():
                if name not in {MAPPING, README} and records.get(name) != item:
                    raise ValueError(f"Not the same build as the universal ZIP: {name}")
        return result, members, stamps

    baseline, _, _ = layout(original, "universal")
    mapping = json.loads(raw_mapping)
    baked = {model for model, entry in mapping["models"].items() if "pngFallbacks" in entry}
    if not baked:
        raise ValueError("No universal fallback pages found")
    # Both packer profiles use the same proven GLBs and texture mips. The BC7-only
    # edition has no sidecars or fallback records. Keep unresolved runtime mappings.
    bc = {**original, **shared}  # VAT additions come after the relay in the actual ZIP.
    for model in baked:
        del mapping["models"][model]
        bc["assets/" + model] = actual["assets/" + model]
    bc[MAPPING] = work / "texture-formats.json"
    bc[MAPPING].write_text(json.dumps(mapping, separators=(",", ":")), encoding="utf-8")
    # The old BC profile had the same image redirections but *plain* model
    # bytes. Restore those before counting both the member lengths and ZIP;
    # charging the new compression to the control would hide its benefit.
    with TemporaryDirectory(dir=work, prefix="classic-") as folder:
        earlier = bc.copy()
        for model in baked:
            key = "assets/" + model
            if compressed(bc[key]):
                path = Path(folder) / key
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(decode(bc[key].read_bytes()))
                earlier[key] = path
        previous_bc, _, _ = layout(earlier, "bc7")
    release = inputs(root, release_bc=True)
    if not release.keys() <= original.keys():
        raise ValueError("Runtime selection changed during measurement")
    terrain = original.keys() - release.keys()
    for name in terrain:
        if not re.fullmatch(r"assets/materials/terrain_[a-z_]+/(basecolor|normal|orm)\.png", name):
            raise ValueError(f"Not a terrain fallback: {name}")
        with original[name].open("rb") as source:
            if (name.removesuffix(".png") + ".ktx2" not in release
                    or hashlib.file_digest(source, "sha256").hexdigest() != records[name]["sha256"]):
                raise ValueError(f"Terrain changed since the universal release: {name}")
        del bc[name]
    for name, path in actual.items():
        if name.startswith("assets/vat/") and name.endswith((".evat", ".evp")):
            if name.endswith(".evat"):
                del bc[name.removesuffix(".evat") + ".png"]
            bc[name] = path
    pages = {name for name in actual if name.startswith("assets/textures/fallback/")}
    if not pages or actual.keys() - SUPPORT - exe.keys() - pages - terrain != bc.keys():
        raise ValueError("Unexpected differences in package selections")
    current, members, stamps = layout(bc, "bc7", current=True)
    result = {"revision": meta["revision"], "sourceSha256": meta["sourceSha256"],
              "executableSha256": meta["executableSha256"], "payloadSha256": meta["payloadSha256"],
              "original": baseline, "universal": universal, "originalBc7": previous_bc, "bc7": current}
    return result, members, stamps


def compare(root, archive, install, work, bc_zip=None, png_zip=None):
    if bc_zip and (bc_zip.exists() or not bc_zip.name.endswith("-bc.zip")):
        raise ValueError("Choose a new -bc.zip destination")
    if png_zip and (png_zip.exists() or not png_zip.name.endswith("-png.zip")):
        raise ValueError("Choose a new -png.zip destination")
    result, members, stamps = profiles(root, archive, install, work)
    if png_zip:
        result["png"], png, times = png_layout(archive, install, work / "png")
        publish(png_zip, png, fresh=True, expected=times)
        if png_zip.stat().st_size != result["png"]["zipBytes"]:
            raise ValueError("The PNG stream does not match the real ZIP")
    if bc_zip:
        publish(bc_zip, members, fresh=True, expected=stamps)
        if bc_zip.stat().st_size != result["bc7"]["zipBytes"]:
            raise ValueError("The BC7 stream does not match the real ZIP")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("installation", type=Path)
    parser.add_argument("--bc-zip", type=Path, help="Also write a distinct, BC7-only -bc.zip")
    parser.add_argument("--png-zip", type=Path, help="Also write a distinct -png.zip for non-BC hardware")
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[2]
    (root / "tmp").mkdir(exist_ok=True)
    with TemporaryDirectory(dir=root / "tmp", prefix="package-measure-") as folder:
        result = compare(root, args.archive, args.installation, Path(folder), args.bc_zip, args.png_zip)
    print(json.dumps(result, indent=2))
