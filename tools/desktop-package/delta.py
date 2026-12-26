"""Distribute only changed desktop ZIP members, without opening an installed game.

Reuse the actual compressed member bytes. Never recompress a mesh or reinterpret
a path. Local headers, central directory, descriptors and ZIP64 records come from
the new build verbatim, even if every timestamp has changed. SHA-256 covers the
whole result, not just its contents. Only use releases from a trusted source.
"""
from collections import defaultdict
from contextlib import contextmanager
import argparse
import hashlib
import json
import os
from pathlib import Path
from struct import Struct
from tempfile import TemporaryDirectory
from zipfile import BadZipFile, ZipFile
import zlib

HEADER = Struct("<8sQQ32s32s")
MAGIC = b"EMPDLT1\0"
ENTRY = Struct("<QQ")  # raw base ZIP offset, count; LITERAL is followed by count bytes
LITERAL = (1 << 64) - 1
LOCAL = Struct("<4s22xHH")
BLOCK = 2 << 20


def exact(file, count):
    data = file.read(count)
    if len(data) != count:
        raise ValueError("Truncated ZIP or patch")
    return data


def transfer(file, count, *sinks):
    if count < 0:
        raise ValueError("Input changed during patch preparation")
    while count:
        chunk = exact(file, min(BLOCK, count))
        for sink in sinks:
            sink(chunk)
        count -= len(chunk)


def index(file):
    """One sequential fingerprint pass including headers, gaps and trailer."""
    with ZipFile(file) as archive:
        members = sorted(archive.infolist(), key=lambda item: item.header_offset)
        directory = archive.start_dir
    full = hashlib.sha256()
    rows = []
    file.seek(0)
    for member in members:
        gap = member.header_offset - file.tell()
        if gap < 0:
            raise ValueError("Overlapping ZIP records")
        transfer(file, gap, full.update)
        record = exact(file, LOCAL.size)
        signature, name, extra = LOCAL.unpack(record)
        if signature != b"PK\x03\x04":
            raise ValueError("Missing ZIP local header")
        full.update(record)
        transfer(file, name + extra, full.update)
        offset = file.tell()
        size = member.compress_size
        if offset + size > directory:
            raise ValueError("Member overlaps central directory")
        payload = hashlib.sha256()
        transfer(file, size, full.update, payload.update)
        # Don't split a literal span unless two extra opcodes are worth it.
        if size > 2 * ENTRY.size:
            rows.append((offset, size, payload.digest(), member.filename))
    transfer(file, os.fstat(file.fileno()).st_size - file.tell(), full.update)
    return file.tell(), full.digest(), rows


def describe(length, digest, patch_size, reused):
    return {"targetSha256": digest.hex(), "targetBytes": length, "patchBytes": patch_size,
            "reuseBytes": reused, "savedPct": round(100 * (1 - patch_size / length), 3)}


def matching_runs(old, new):
    """A DEFLATE stored block has a short header but its body is unchanged.

    Scan forward with a small anchor and extend both ways, checking EVERY
    byte. Missed opportunities cost bandwidth, never correctness. Bound
    searches even if the hint was stale or the previous ZIP was repacked.
    """
    probe = cursor = origin = 0
    wide_searches = 12
    while probe + 128 <= len(new):
        key = new[probe:probe + 48]
        end = min(len(old), origin + (128 << 10))
        start = old.find(key, origin, end)
        if start < 0 and wide_searches and (not origin or probe - cursor > 65536):
            wide_searches -= 1
            start = old.find(key, max(origin, end - 47))
        if start < 0:
            probe += 4096
            continue
        length = min(start - origin, probe - cursor, 128 << 10)
        left = common(old[start - length:start][::-1], new[probe - length:probe][::-1])
        right = common(memoryview(old)[start:], memoryview(new)[probe:])
        if left + right > 2 * ENTRY.size:
            yield start - left, probe - left, left + right
        origin, cursor = start + right, probe + right
        probe = cursor + 192


def common(first, second):
    """Length of a shared prefix. Do not scan or clone the remaining image."""
    length = min(len(first), len(second))
    low, high = 0, min(1024, length)
    while high < length and first[low:high] == second[low:high]:
        low, high = high, min(length, 2 * high)
    while low < high:
        mid = (low + high + 1) // 2
        if first[low:mid] == second[low:mid]:
            low = mid
        else:
            high = mid - 1
    return low


def origins(base):
    """The old texture inventory is an optional *hint*, never a copy instruction."""
    try:
        with ZipFile(base) as archive:
            item = archive.getinfo("assets/texture-formats.json")
            if item.file_size > 12 << 20 or item.compress_size > 12 << 20:
                return {}
            models = json.loads(archive.read(item))["models"]
        return {
            entry["png"].rsplit("/", 1)[-1].split("-", 1)[0]: "assets/" + model
            for model, info in models.items()
            for entry in info.get("images", ()) if entry.get("png")
        }
    except (KeyError, ValueError, TypeError, AttributeError, RecursionError,
            BadZipFile, RuntimeError, OSError, zlib.error):
        return {}


def embedded(base, target, old, new, used, paired):
    """A texture can move OUT of an old GLB. Reuse its bytes even then.

    This affects patch generation only. The client still copies bounded
    ranges from an opaque file; it never has to expand either ZIP.
    """
    available = {name: (pos, size) for pos, size, _, name in old
                 if pos not in used and name.endswith(".glb") and size <= 64 << 20}
    missing = {
        digest.hex(): (pos, size) for pos, size, digest, name in new
        if pos not in paired and name.startswith("assets/textures/fallback/")
        and name.endswith(".png") and 4096 <= size <= 32 << 20
    }
    if not available or not missing:
        return
    hints = origins(base)
    pages = defaultdict(list)
    for key, (dest, size) in missing.items():
        source = available.get(hints.get(key))
        if source:
            pages[source].append((dest, size))
    for (pos, size), group in pages.items():
        base.seek(pos)
        packed = exact(base, size)
        # Never reference a source byte twice, even with identical pictures
        # or repetitive data. This preserves the consumer's expansion bound.
        reserved = []
        for dest, length in group:
            target.seek(dest)
            runs = list(matching_runs(packed, exact(target, length)))
            for source, offset, n in runs:
                if any(source < b and source + n > a for a, b in reserved):
                    continue
                yield (dest + offset, pos + source, n)
            reserved.extend((a, a + n) for a, _, n in runs)


def create(base, target, patch):
    """Match by exact compressed bytes, not path, CRC or file order."""
    base_size, before, old = index(base)
    size, after, new = index(target)
    pool = defaultdict(list)
    for start, count, key, _ in old:
        pool[count, key].append(start)
    used, paired = set(), {}
    for start, count, key, _ in new:
        if available := pool.get((count, key)):
            origin = available.pop()
            used.add(origin)
            paired[start] = origin, count
    copies = [(dest, src, n) for dest, (src, n) in paired.items()]
    copies.extend(embedded(base, target, old, new, used, paired))
    patch.write(HEADER.pack(MAGIC, base_size, size, before, after))
    cursor = reused = 0

    def literal(end):
        if end > cursor:
            patch.write(ENTRY.pack(LITERAL, end - cursor))
            target.seek(cursor)
            transfer(target, end - cursor, patch.write)

    for start, origin, count in sorted(copies):
        literal(start)
        patch.write(ENTRY.pack(origin, count))
        reused += count
        cursor = start + count
    literal(size)
    return describe(size, after, patch.tell(), reused)


def apply(base, patch, out=None, expected=None):
    """Parse no paths and no compressed data. Check mode needs no second ZIP."""
    magic, length, size, before, after = HEADER.unpack(exact(patch, HEADER.size))
    if magic != MAGIC or not size:
        raise ValueError("Unknown or empty patch")
    if expected is not None and after.hex() != expected.lower():
        raise ValueError("Target does not match the supplied SHA-256")
    if base.seek(0, os.SEEK_END) != length:
        raise ValueError("Wrong base ZIP length")
    base.seek(0)
    actual = hashlib.sha256()
    transfer(base, length, actual.update)
    if actual.digest() != before:
        raise ValueError("Wrong base ZIP digest")
    actual = hashlib.sha256()
    sinks = [actual.update] if out is None else [actual.update, out.write]
    reused = 0
    remaining = size
    while remaining:
        start, count = ENTRY.unpack(exact(patch, ENTRY.size))
        if not 0 < count <= remaining:
            raise ValueError("Invalid copy length")
        if start == LITERAL:
            transfer(patch, count, *sinks)
        else:
            reused += count
            # A generated patch reuses each input byte at most once. Even invalid
            # inputs cannot make the output larger than both inputs combined.
            if start + count > length or reused > length:
                raise ValueError("Copy exceeds base ZIP")
            base.seek(start)
            transfer(base, count, *sinks)
        remaining -= count
    if patch.read(1) or actual.digest() != after:
        raise ValueError("Patch did not restore the exact target ZIP")
    return describe(size, after, patch.tell(), reused)


@contextmanager
def fresh(path):
    """Publish only complete files and never replace an existing release."""
    if os.path.lexists(path):
        raise FileExistsError(path)
    with TemporaryDirectory(dir=path.parent, prefix=".empire-delta-") as work:
        temp = Path(work) / "partial"
        with temp.open("xb") as file:
            yield file
        if os.name == "nt":
            os.rename(temp, path)  # Windows refuses a late collision
        else:
            os.link(temp, path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    for action in ("make", "apply", "check"):
        cmd = sub.add_parser(action)
        cmd.add_argument("base", type=Path, help="previous portable ZIP (read-only)")
        cmd.add_argument("target" if action == "make" else "patch", type=Path)
        if action != "check":
            cmd.add_argument("out", type=Path, help="new path in an existing directory")
        if action != "make":
            cmd.add_argument("--sha256", help="target ZIP digest from the trusted release channel")
    opts = parser.parse_args()
    with opts.base.open("rb") as base:
        if opts.action == "make":
            with opts.target.open("rb") as target, fresh(opts.out) as dest:
                result = create(base, target, dest)
        else:
            with opts.patch.open("rb") as delta:
                if opts.action == "check":
                    result = apply(base, delta, expected=opts.sha256)
                else:
                    with fresh(opts.out) as dest:
                        result = apply(base, delta, dest, opts.sha256)
    print(json.dumps(result))


if __name__ == "__main__":
    main()
