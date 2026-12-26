"""Losslessly repack the baker's 16-bit position and normal atlases for the desktop.

The PNGs from packages/assets-gen/vat/codec.py stay authoritative. Only the delivery
uses VAT2; leave any unsupported input as a normal PNG. A mesh seam can give one
trajectory many vertex IDs. Compare *every sample*, not just the bind pose.
"""
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
import hashlib
import json
import re
import struct
import zlib

try:
    from compression import zstd
    import numpy as np
except ImportError:
    zstd = None


# The checksummed Zstandard frame includes the header, so damage to dimensions
# and to animation samples is detected in the same way.
HEADER = struct.Struct("<4sHHHHIH")
LINK = struct.Struct("<IB32s4s")
MAGIC = b"VAT2"
LINK_LIMIT = 8
LAYERS = {"positions.png": 3, "normals.png": 2}
PIXEL_LIMIT = 1 << 26
SLOT_LIMIT = 1 << 20


def read_atlas(data, channels):
    """Read the exact PNG subset emitted by the VAT baker, without importing Blender."""
    if not data.startswith(b"\x89PNG\r\n\x1a\n"):
        raise ValueError("Not a VAT PNG")
    cursor = 8
    stream = []
    width = height = 0
    while cursor < len(data):
        size, kind = struct.unpack_from(">I4s", data, cursor)
        start, end = cursor + 8, cursor + 8 + size
        if end + 4 > len(data) or zlib.crc32(memoryview(data)[cursor + 4:end]) != struct.unpack_from(">I", data, end)[0]:
            raise ValueError("Corrupt VAT PNG chunk")
        if kind == b"IHDR":
            width, height, bits, color, compression, filters, interlace = struct.unpack(">IIBBBBB", data[start:end])
            if (bits, color, compression, filters, interlace) != (16, {2: 4, 3: 2}[channels], 0, 0, 0):
                return None
            if not (0 < width <= 65535 and 0 < height <= 65535 and width * height <= PIXEL_LIMIT):
                return None
        elif kind == b"IDAT":
            stream.append(memoryview(data)[start:end])
        elif kind == b"IEND":
            if size or end + 4 != len(data):
                raise ValueError("Invalid end of VAT PNG")
            break
        else:
            return None  # Future metadata or alternative PNG encoding: preserve it.
        cursor = end + 4
    else:
        raise ValueError("Missing VAT PNG terminator")
    stride = width * channels * 2 + 1
    inflater = zlib.decompressobj()
    raw = inflater.decompress(b"".join(stream), height * stride + 1)
    if not inflater.eof or inflater.unused_data or len(raw) != height * stride:
        raise ValueError("Invalid VAT PNG data length")
    rows = np.frombuffer(raw, np.uint8).reshape(height, stride)
    if not np.all(rows[:, 0] == 2):
        return None
    # PNG Up is applied to each byte independently, before interpreting big-endian u16.
    pixels = rows[:, 1:].copy()
    for row in range(1, height):
        pixels[row] += pixels[row - 1]
    return pixels.view(">u2").reshape(height, width, channels).astype("<u2")


def register(pool, atlas, frames):
    h, w, c = atlas.shape
    if not (1 <= frames <= h and h % frames == 0):
        raise ValueError("Wrong number of frames for VAT atlas")
    if h // frames * w > SLOT_LIMIT:
        return None
    # Include unused padding in the last lane. Dictionary keys compare *all* the
    # original u16 samples; there is no approximate welding or hash-only match.
    rows = atlas.reshape(-1, frames, w, c).transpose(0, 2, 1, 3).copy().reshape(-1, frames, c)
    ids = (pool.setdefault(row.tobytes(), len(pool)) for row in rows)
    return np.fromiter(ids, np.uint32, len(rows))


def nearby_order(values):
    """Find a short path through motion space, not mesh space.

    Split by pose changes, ignoring bind position. Nearby tracks can be far
    apart in the mesh (e.g. rigid equipment); their velocities are usually
    almost equal. Only search small leaves, never an N x N distance matrix.
    No search data or predictor table is needed by the client.
    """
    frames, n, _ = values.shape
    group = min(96, n)
    if frames < 2 or n < 3:
        return np.arange(n)
    sample = np.linspace(1, frames - 1, min(28, frames - 1), dtype=np.intp)
    motion = values[sample].transpose(1, 0, 2).astype(np.int32)
    motion -= motion.sum(axis=1, keepdims=True, dtype=np.int32) // len(sample)
    motion = motion.reshape(n, -1)

    def split(ids):
        if len(ids) <= group:
            return ids
        x = motion[ids]
        def farthest(p):
            d = x - p
            return x[np.einsum("ij,ij->i", d, d, dtype=np.int64).argmax()]
        a = farthest(x.sum(axis=0) // len(ids))
        b = farthest(a)
        projection = np.einsum("ij,j->i", x, b - a, dtype=np.int64)
        ids = ids[np.argsort(projection, kind="stable")]
        mid = ((len(ids) // 2 + group - 1) // group) * group
        return np.concatenate((split(ids[:mid]), split(ids[mid:])))

    order = split(np.arange(n))
    sample = np.linspace(1, frames - 1, min(16, frames - 1), dtype=np.intp)
    velocities = values[sample] - values[sample - 1]
    rows = velocities[:, order].transpose(0, 2, 1)
    padded = np.pad(rows, ((0, 0), (0, 0), (0, -n % group)), mode="edge")
    # Approximate bits of a signed, wrapping difference. At most 48 samples
    # at 481 units each, leaving u16::MAX as a visited flag.
    words = np.arange(65536)
    bits = np.rint(32 * np.log2(1 + np.minimum(words, 65536 - words))).astype(np.uint16)
    blocks = padded.shape[-1] // group
    costs = np.zeros((blocks, group, group), dtype=np.uint16)
    for row in padded.reshape(-1, blocks, group):
        costs += bits[row[:, :, None] - row[:, None, :]]
    block = np.arange(blocks)
    local = np.empty((blocks, group), dtype=np.intp)
    current = costs.sum(axis=2).argmin(axis=1)
    for i in range(group):
        local[:, i] = current
        costs[block, :, current] = 65535
        current = costs[block, current].argmin(axis=1)
    path = (local + block[:, None] * group).reshape(-1)
    return order[path[path < n]]


def compress(body):
    opt = zstd.CompressionParameter
    # Nearby tracks matter more than distant frames. A 512 KiB history and
    # longer matches reduced both cold bytes and streaming decode CPU.
    return zstd.compress(body, options={opt.compression_level: 8, opt.window_log: 19,
                                        opt.min_match: 6, opt.checksum_flag: 1})


def planes(rows, keys, frames, channels):
    if not len(keys):
        return keys, b""
    samples = b"".join(rows[i] for i in keys)
    values = np.frombuffer(samples, "<u2").reshape(-1, frames, channels).transpose(1, 0, 2)
    order = nearby_order(values)
    values = values[:, order].copy()
    # First sample, initial velocity, then acceleration. Adjacent trajectories often
    # share the same acceleration even where the original vertices are far apart.
    values[1:] -= values[:-1]
    values[2:] -= values[1:-1]
    values[:, 1:] -= values[:, :-1]
    z = (values << 1) ^ (values.view("<i2") >> 15).view("<u2")
    # Interleave two frames per byte: four low-entropy nibble planes per channel,
    # in streaming order. An odd tail gets a zero high nibble.
    parts = np.empty(((frames + 1) // 2, channels, 4, len(keys)), dtype=np.uint8)
    for i in range(4):
        parts[:, :, i] = ((z[::2] >> (4 * i)) & 15).transpose(0, 2, 1)
        parts[:frames // 2, :, i] |= ((z[1::2] >> (4 * i)) << 4).astype("u1").transpose(0, 2, 1)
    return keys[order], parts.tobytes()


@dataclass
class Page:
    keys: object
    prefix: str
    data: bytes

    @property
    def name(self):
        return self.prefix + "." + hashlib.sha256(self.data).hexdigest() + ".evp"

    def link(self):
        owner = self.prefix.split("/")[2].encode("ascii")
        return LINK.pack(len(self.keys), len(owner), hashlib.sha256(self.data).digest(), self.data[-4:]) + owner


@dataclass
class Layer:
    name: str
    shape: tuple
    ids: object
    pages: list = field(default_factory=list)

    def encode(self, rows, frames):
        h, w, c = self.shape
        unique = np.unique(self.ids)
        shared = [page.keys for page in self.pages]
        local = np.setdiff1d(unique, np.concatenate(shared), assume_unique=True) if shared else unique
        ordered, data = planes(rows, local, frames, c)
        keys = np.concatenate([ordered, *shared])
        ids = np.empty(len(rows), dtype="<u2")
        ids[keys] = np.arange(len(keys), dtype="<u2")
        header = HEADER.pack(MAGIC, w, h, frames, c, len(keys), len(shared))
        return compress(b"".join([header, ids[self.ids].tobytes(), *(p.link() for p in self.pages), data]))


def unpack(data, frames, channels, n):
    parts = np.frombuffer(data, np.uint8).reshape((frames + 1) // 2, channels, 4, n)
    z = np.zeros((2 * len(parts), n, channels), dtype="<u2")
    for i in range(4):
        byte = parts[:, :, i].transpose(0, 2, 1).astype("<u2")
        z[::2] |= (byte & 15) << (4 * i)
        z[1::2] |= (byte >> 4) << (4 * i)
    a = (z[:frames] >> 1) ^ (-(z[:frames] & 1))
    for arr, axis in ((a, 1), (a[1:], 0), (a, 0)):
        np.add.accumulate(arr, axis=axis, out=arr, dtype="<u2")
    return a


def verify(blob, atlas, frames, pages=()):
    """Round-trip every output against the unfiltered PNG, including lanes, seams and padding."""
    body = zstd.decompress(blob)
    magic, w, h, count, c, n, links = HEADER.unpack_from(body)
    if (magic, h, w, c, count, links) != (MAGIC, *atlas.shape, frames, len(pages)):
        raise ValueError("VAT2 header mismatch")
    slots = h // count * w
    ids = np.frombuffer(body, dtype="<u2", count=slots, offset=HEADER.size)
    start = HEADER.size + slots * 2
    shared = []
    for page in pages:
        link = page.link()
        if body[start:start + len(link)] != link:
            raise ValueError("VAT2 shared page mismatch")
        start += len(link)
        n -= len(page.keys)
        shared.append(unpack(zstd.decompress(page.data), count, c, len(page.keys)))
    local = unpack(memoryview(body)[start:], count, c, n)
    a = np.concatenate([local, *shared], axis=1) if shared else local
    for lane, picks in enumerate(ids.reshape(-1, w)):
        if not np.array_equal(a[:, picks], atlas[lane * frames:(lane + 1) * frames]):
            raise ValueError("VAT2 round trip differs from the source PNG")


def share(layers, rows, frames, channels):
    """One page per exact reader set: no actor reads another's unique motion."""
    if len(layers) < 2:
        return
    owners = np.zeros(len(rows), dtype=np.uint64)
    for index, layer in enumerate(layers):
        owners[layer.ids] |= np.uint64(1 << index)
    masks, counts = np.unique(owners, return_counts=True)
    # Cap file opens. Prefer pages with the largest total avoided reads on disk,
    # leaving very small intersections in each unit's local dictionary.
    groups = [(int(count) * (int(mask).bit_count() - 1), int(mask))
              for mask, count in zip(masks, counts) if count >= 256 and int(mask).bit_count() > 1]
    for _, mask in sorted(groups, reverse=True):
        readers = [layer for i, layer in enumerate(layers) if mask & (1 << i)]
        if any(len(layer.pages) == LINK_LIMIT for layer in readers):
            continue
        keys, raw = planes(rows, np.flatnonzero(owners == mask), frames, channels)
        page = Page(keys, readers[0].name.removesuffix(".png"), compress(raw))
        for layer in readers:
            layer.pages.append(page)


def pack(batch):
    pool = {}
    layers = []
    for name, path, frames, c, w, h in batch:
        atlas = read_atlas(path.read_bytes(), c)
        if atlas is None:
            continue
        if (h, w, c) != atlas.shape:
            raise ValueError(f"{name}: dimensions disagree with vat.json")
        ids = register(pool, atlas, frames)
        if ids is not None and len(np.unique(ids)) <= 65536:
            layers.append(Layer(name, atlas.shape, ids))
        del atlas
    rows = list(pool)
    del pool
    share(layers, rows, frames, c)
    paths = {name: path for name, path, *_ in batch}
    out = {}
    for layer in layers:
        blob = layer.encode(rows, frames)
        source = paths[layer.name]
        # Even an isolated first load (all cold pages) must read fewer bytes.
        if len(blob) + sum(len(p.data) for p in layer.pages) >= source.stat().st_size:
            continue
        verify(blob, read_atlas(source.read_bytes(), c), frames, layer.pages)
        for page in layer.pages:
            out.setdefault(page.name, (None, page.data))
        out[layer.name.removesuffix(".png") + ".evat"] = (layer.name, blob)
    return out


def batches(files):
    by_clip = {}
    for name, path in files.items():
        if not name.startswith("assets/vat/") or path.name not in LAYERS:
            continue
        owner = name.rsplit("/", 2)[1]
        if not re.fullmatch("[a-zA-Z0-9_-]{1,255}", owner):
            continue  # Not a legal shared-page address, keep the PNG.
        meta = json.loads(files[name.rsplit("/", 1)[0] + "/vat.json"].read_bytes())
        if meta.get("formatVersion") != 1:
            continue
        frames, c = meta["frames"], LAYERS[path.name]
        w, h = meta["atlas"]["width"], meta["atlas"]["height"]
        key = (frames, c, json.dumps(meta.get("bounds"), sort_keys=True) if c == 3 else "")
        by_clip.setdefault(key, []).append((name, path, frames, c, w, h))
    # Only share trajectories of equal length. Group positions with like bounds
    # first. Limit offline working set, never the number of assets or their detail.
    for key in sorted(by_clip):
        batch, size = [], 0
        for layer in sorted(by_clip[key]):
            _, _, frames, c, w, h = layer
            cost = w * h * c * 2 + w * h // max(frames, 1) * 96
            if len(batch) == 64 or batch and size + cost > 384 << 20:
                yield batch
                batch, size = [], 0
            batch.append(layer)
            size += cost
        if batch:
            yield batch


def replacements(files):
    if zstd is None:
        print("[desktop-package] Python 3.14+ with NumPy not available; retaining original VAT PNGs.", flush=True)
        return
    # Consume in source order irrespective of completion order.
    with ThreadPoolExecutor(max_workers=2) as workers:
        for packed in workers.map(pack, batches(files), buffersize=2):
            for name, (source, data) in packed.items():
                yield source, name, data
