"""Turn a verified desktop portable ZIP into content-addressed, deterministic ZIP groups."""
from collections import defaultdict
from hashlib import sha256
import ntpath
import os
from pathlib import Path
import re
import stat
import time
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED, ZIP_STORED

from signing import PRODUCT, check_header, decode, encode, load_private, sign

PART = 8 * 1024**2
TARGET = 32 * 1024**2
EXE = "empire-client.exe"
INVENTORY = "support/inventory.json"
VERSION = "support/version.json"
MANIFEST = "application/vnd.oci.image.manifest.v1+json"
CONFIG = "application/vnd.oci.empty.v1+json"
DATA = "application/octet-stream"
HEX = re.compile("[a-f0-9]{64}")


def digest(data):
    return sha256(data).hexdigest()


def index(source):
    """Never extract supplied paths; enforce the same namespace Windows will use."""
    seen, members = set(), {}
    for info in source.infolist():
        name = info.filename
        if (not name or name != info.orig_filename or "\\" in name or len(name.encode("utf-16-le")) > 800 or
                any(not part or len(part.encode("utf-16-le")) > 510 or
                    part.endswith((" ", ".")) or ntpath.isreserved(part)
                    for part in name.split("/"))):
            raise ValueError(f"Unsafe ZIP path: {name!r}")
        if (info.flag_bits & 1 or info.compress_type not in (ZIP_STORED, ZIP_DEFLATED)
                or info.external_attr & (stat.FILE_ATTRIBUTE_REPARSE_POINT | stat.FILE_ATTRIBUTE_DIRECTORY)
                or stat.S_IFMT(info.external_attr >> 16) not in (0, stat.S_IFREG)):
            raise ValueError(f"Expected a regular, unencrypted portable file: {name}")
        folded = name.casefold()
        if folded in seen:
            raise ValueError(f"Duplicate Windows path: {name}")
        seen.add(folded)
        members[name] = info
    if (any(item.file_size > 32 << 30 for item in members.values()) or
            sum(item.file_size for item in members.values()) > 128 << 30):
        raise ValueError("Install size exceeds the launcher limits")
    for name in seen:
        parent = name
        while "/" in parent:
            parent = parent.rsplit("/", 1)[0]
            if parent in seen:
                raise ValueError(f"ZIP member is also a directory: {parent}")

    if any(name not in members or members[name].file_size > 32 * 1024**2 for name in (VERSION, INVENTORY)):
        raise ValueError("Expected support/version.json and support/inventory.json from desktop:package")
    meta, inventory = source.read(VERSION), source.read(INVENTORY)
    version, table = decode(meta), decode(inventory)
    if (version["schema"] != 1 or table["schema"] != 1 or digest(inventory) != version["payloadSha256"]
            or version.get("target", "windows-x86_64") != "windows-x86_64"):
        raise ValueError("Invalid portable inventory digest, schema or platform")
    rows = table["items"]
    if (version["files"] != len(rows) or set(members) - {VERSION, INVENTORY} != rows.keys()
            or EXE not in rows or not members[EXE].file_size
            or rows[EXE]["sha256"] != version["executableSha256"]):
        raise ValueError("ZIP membership or executable identity mismatch")
    rows[VERSION] = {"bytes": len(meta), "sha256": digest(meta)}
    rows[INVENTORY] = {"bytes": len(inventory), "sha256": digest(inventory)}
    for name, row in rows.items():
        if (type(row["bytes"]) is not int or members[name].file_size != row["bytes"]
                or not HEX.fullmatch(row["sha256"])):
            raise ValueError(f"Invalid size or hash record: {name}")
    return members, rows


def split(items, bit=0):
    # A path-hash split confines additions and removals to one branch. Never roll a
    # single file change into a cascade of shifted boundaries for unrelated textures.
    if len(items) == 1 or sum(i.file_size for i in items) <= TARGET:
        yield items
        return
    if bit == 256:
        raise ValueError("Unexpected path hash collision")
    buckets = [[], []]
    for i in items:
        buckets[(int(digest(i.filename.encode()), 16) >> bit) & 1].append(i)
    for bucket in buckets:
        if bucket:
            yield from split(bucket, bit + 1)


def groups(members):
    buckets = defaultdict(list)
    for name, info in sorted(members.items()):
        parts = name.split("/")
        if name == EXE or info.file_size >= TARGET // 2:
            group = "single:" + name
        elif len(parts) == 1:
            group = "root"
        else:
            group = "/".join(parts[:2] if parts[0] == "assets" and len(parts) > 2 else parts[:1])
        buckets[group].append(info)
    for items in buckets.values():
        yield from split(items)


def build_group(source, items, rows, blobs):
    temp = blobs / "writing"
    files = []
    with ZipFile(temp, "x", allowZip64=True) as bundle:
        for original in items:
            name = original.filename
            info = ZipInfo(name)  # Fixed timestamps; no source comments or extra fields.
            info.compress_type = original.compress_type
            if info.compress_type == ZIP_DEFLATED:
                info.compress_level = 4
            info.file_size = original.file_size
            h = sha256()
            with source.open(original) as src, bundle.open(info, "w") as dst:
                while block := src.read(1024**2):
                    dst.write(block)
                    h.update(block)
            if h.hexdigest() != rows[name]["sha256"] or info.file_size != rows[name]["bytes"]:
                raise ValueError(f"Portable content does not match inventory: {name}")
            files.append({"path": name, "bytes": info.file_size, "sha256": h.hexdigest()})
    h, parts = sha256(), []
    with temp.open("rb") as stream:
        while block := stream.read(PART):
            h.update(block)
            parts.append(digest(block))
    size = temp.stat().st_size
    if size > 32 << 30:
        raise ValueError("A ZIP pack exceeds the launcher limit")
    temp.rename(blobs / h.hexdigest())
    return {"sha256": h.hexdigest(), "bytes": size, "parts": parts, "files": files}


def descriptor(media, fingerprint, size, **annotations):
    result = {"mediaType": media, "digest": "sha256:" + fingerprint, "size": size}
    if annotations:
        result["annotations"] = annotations
    return result


def manifest_for(envelope, catalog):
    title = "org.opencontainers.image.title"
    layers = [descriptor(DATA, digest(envelope), len(envelope), **{title: "catalog.json"})]
    for item in catalog["packs"]:
        layers.append(descriptor(DATA, item["sha256"], item["bytes"], **{title: item["sha256"] + ".zip"}))
    return encode({"schemaVersion": 2, "mediaType": MANIFEST, "artifactType": "application/vnd.empire.update.v1",
                   "config": descriptor(CONFIG, digest(b"{}"), 2), "layers": layers})


def promote_layout(work, out):
    # A Windows scanner can briefly hold the completed staging directory.
    # Retry only the rename; never overwrite a conflicting release or resign.
    for attempt in range(6):
        try:
            os.rename(work, out)
            return
        except PermissionError as exc:
            if (attempt == 5 or getattr(exc, "winerror", None) not in (5, 32, 33)
                    or os.path.lexists(out)):
                raise
            time.sleep(.1 * 2**attempt)


def pack(key, archive, out, serial, version, notes):
    check_header(serial, version, notes)
    private = load_private(key)
    if out.exists():
        raise FileExistsError(f"Choose a new layout directory: {out}")
    out.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(archive) as source, TemporaryDirectory(dir=out.parent, prefix="empire-pack-") as stage:
        work = Path(stage) / "layout"
        blobs = work / "blobs/sha256"
        blobs.mkdir(parents=True)
        members, rows = index(source)
        batches = list(groups(members))
        if len(batches) > 4096:
            raise ValueError("More than 4096 ZIP packs")
        packs = []
        for i, batch in enumerate(batches, 1):
            packs.append(build_group(source, batch, rows, blobs))
            if i % 10 == 0 or i == len(batches):
                print(f"Checked and packed {i}/{len(batches)}", flush=True)
        catalog = {"schema": 1, "product": PRODUCT, "serial": serial, "version": version,
                   "notes": notes, "packs": packs}
        envelope = sign(private, catalog)
        manifest = manifest_for(envelope, catalog)
        for raw in (b"{}", envelope, manifest):
            (blobs / digest(raw)).write_bytes(raw)
        (work / "oci-layout").write_bytes(encode({"imageLayoutVersion": "1.0.0"}))
        stable = descriptor(MANIFEST, digest(manifest), len(manifest),
                            **{"org.opencontainers.image.ref.name": "stable"})
        (work / "index.json").write_bytes(encode({"schemaVersion": 2, "manifests": [stable]}))
        (work / "stable.json").write_bytes(manifest)
        promote_layout(work, out)
    print(f"Ready: {out} | {len(members)} files / {sum(p['bytes'] for p in packs):,} ZIP bytes")
