"""Reversible GLP1 filter, only for GLBs proven to use MappedGltfLoader.

The decoded bytes are an ordinary GLB including all accessor offsets, normals,
seams, material slots and animation channels. Never touch authoring files.
"""
import json
import struct

try:
    from compression import zstd
    import numpy as np
except ImportError:
    zstd = None

FRAME = b"\x28\xb5\x2f\xfd"
PLANES = b"GLP1"
MAX_BYTES = 128 << 20
SPAN = struct.Struct("<IIB")


def compressed(path):
    with path.open("rb") as stream:
        return stream.read(4) == FRAME


def spans(glb):
    """Select interleaved vertex words and index pairs, not JSON or images."""
    n, = struct.unpack_from("<I", glb, 12)
    doc = json.loads(glb[20:20 + n])
    for view in doc["bufferViews"]:
        # ELEMENT_ARRAY_BUFFER: two adjacent u16 indices or one u32 index.
        # Leave a possible last u16 untouched. No accessor data is interpreted.
        stride = view.get("byteStride", 4 if view.get("target") == 34963 else 0)
        if 4 <= stride <= 252 and stride % 4 == 0:
            size = view["byteLength"] // stride * stride
            if size >= 1024:
                yield 28 + n + view.get("byteOffset", 0), size, stride


def rearrange(data, ranges, *, undo=False):
    result = bytearray(data)
    end = 28
    for start, size, stride in ranges:
        if (start < end or start + size > len(data) or not 4 <= stride <= 252
                or stride % 4 or not size or size % stride):
            raise ValueError("Invalid GLB plane range")
        end = start + size
        # A float is just 32 bits here. Wrapping subtraction even preserves
        # signed zeros and NaN payloads; no quantization or float operations.
        if undo:
            lanes = np.frombuffer(data, "u1", size, start).reshape(stride, -1)
            z = lanes.T.copy().view("<u4")
            words = (z >> 1) ^ (-(z & 1))
            np.add.accumulate(words, axis=0, out=words, dtype="<u4")
            result[start:end] = words.tobytes()
        else:
            words = np.frombuffer(data, "<u4", size // 4, start).reshape(-1, stride // 4)
            delta = words.copy()
            delta[1:] -= words[:-1]
            z = (delta << 1) ^ (delta.view("<i4") >> 31).view("<u4")
            result[start:end] = z.view("u1").T.tobytes()
    return result


def decode(frame):
    """Inverse used for complete round-trip checks and the old-layout size control."""
    if not frame.startswith(FRAME):
        return frame
    if zstd is None or len(frame) < 9 or not frame[4] & 4:
        raise ValueError("A checksummed Zstd frame, Python 3.14 and NumPy are required")
    stream = zstd.ZstdDecompressor(options={zstd.DecompressionParameter.window_log_max: 21})
    raw = stream.decompress(frame, max_length=MAX_BYTES + 1)
    if (len(raw) != zstd.get_frame_info(frame).decompressed_size or len(raw) > MAX_BYTES
            or not stream.eof or stream.unused_data or not raw.startswith(PLANES)):
        raise ValueError("Invalid model frame")
    count, = struct.unpack_from("<H", raw, 4)
    start = 6 + count * SPAN.size
    data = rearrange(raw[start:], SPAN.iter_unpack(raw[6:start]), undo=True)
    if data[:8] != b"glTF\x02\0\0\0" or int.from_bytes(data[8:12], "little") != len(data):
        raise ValueError("Invalid decoded GLB")
    return bytes(data)


def encode(glb):
    if zstd is None or len(glb) > MAX_BYTES:
        return glb
    ranges = sorted(spans(glb))
    if len(ranges) > 65535 or len(glb) + 6 + SPAN.size * len(ranges) > MAX_BYTES:
        return glb
    head = PLANES + struct.pack("<H", len(ranges)) + b"".join(SPAN.pack(*r) for r in ranges)
    opt = zstd.CompressionParameter
    frame = zstd.compress(head + rearrange(glb, ranges),
                          options={opt.compression_level: 8, opt.window_log: 21, opt.checksum_flag: 1})
    if len(frame) >= len(glb):
        return glb
    if decode(frame) != glb:
        raise ValueError("GLB frame is not lossless")
    return frame
