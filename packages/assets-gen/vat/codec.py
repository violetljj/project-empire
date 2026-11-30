"""Linear 16-bit atlas encoding and disk round-trip verification."""

from pathlib import Path
import struct
import zlib

import numpy as np

from glb_source import unit_vectors


MAX_WIDTH = 4096
PNG_MAGIC = b"\x89PNG\r\n\x1a\n"
U16 = 65535


def encode_positions(positions, low, span):
    normalized = (positions - low) / np.where(span > 0, span, 1.0)
    return np.rint(np.clip(normalized, 0.0, 1.0) * U16).astype(np.uint16)


def decode_positions(encoded, low, span):
    return low + encoded.astype(np.float32) * (span / U16)


def encode_normals(normals):
    uniform = normals / np.maximum(np.abs(normals).sum(axis=-1, keepdims=True), 1e-10)
    uv = uniform[..., :2]
    folded = (1.0 - np.abs(uv[..., ::-1])) * np.where(uv < 0.0, -1.0, 1.0)
    uv = np.where(uniform[..., 2:] < 0.0, folded, uv)
    return np.rint(np.clip(uv * 0.5 + 0.5, 0.0, 1.0) * U16).astype(np.uint16)


def decode_normals(encoded):
    uv = encoded.astype(np.float32) * (2.0 / U16) - 1.0
    height = 1.0 - np.abs(uv).sum(axis=-1, keepdims=True)
    uv = uv + np.maximum(-height, 0.0) * np.where(uv < 0.0, 1.0, -1.0)
    return unit_vectors(np.concatenate((uv, height), axis=-1))


def png_chunk(tag, payload):
    return struct.pack(">I", len(payload)) + tag + payload + struct.pack(">I", zlib.crc32(tag + payload))


def write_png(path, atlas):
    height, width, channels = atlas.shape
    color = {2: 4, 3: 2}[channels]  # Gray + alpha for oct XY, RGB for position XYZ.
    encoder = zlib.compressobj(level=6)
    previous = np.zeros(width * channels * 2, dtype=np.uint8)
    with Path(path).open("wb") as stream:
        stream.write(PNG_MAGIC)
        stream.write(png_chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 16, color, 0, 0, 0)))
        for row in atlas:
            current = row.astype(">u2").view(np.uint8).reshape(-1)
            data = encoder.compress(b"\x02" + (current - previous).tobytes())
            if data:
                stream.write(png_chunk(b"IDAT", data))
            previous = current
        stream.write(png_chunk(b"IDAT", encoder.flush()))
        stream.write(png_chunk(b"IEND", b""))


def read_png(path):
    data = Path(path).read_bytes()
    if not data.startswith(PNG_MAGIC):
        raise ValueError("Invalid VAT PNG signature")
    cursor = len(PNG_MAGIC)
    chunks = []
    while cursor < len(data):
        length, tag = struct.unpack_from(">I4s", data, cursor)
        start = cursor + 8
        payload = data[start:start + length]
        if zlib.crc32(tag + payload) != struct.unpack_from(">I", data, start + length)[0]:
            raise ValueError(f"Broken VAT PNG checksum in {path}")
        cursor = start + length + 4
        if tag == b"IHDR":
            width, height, depth, color, _, _, _ = struct.unpack(">IIBBBBB", payload)
        elif tag == b"IDAT":
            chunks.append(payload)
    if depth != 16 or color not in (2, 4):
        raise ValueError(f"Unexpected VAT PNG format in {path}")
    channels = 3 if color == 2 else 2
    stride = width * channels * 2
    raw = np.frombuffer(zlib.decompress(b"".join(chunks)), dtype=np.uint8).reshape(height, stride + 1)
    if not np.all(raw[:, 0] == 2):
        raise ValueError("Unexpected filter in VAT PNG")
    unfolded = np.empty((height, stride), dtype=np.uint8)
    previous = np.zeros(stride, dtype=np.uint8)
    for row, delta in zip(unfolded, raw[:, 1:]):
        row[:] = previous + delta
        previous = row
    return unfolded.view(">u2").reshape(height, width, channels).astype(np.uint16)


def atlas_shape(frame_count, vertices):
    width = min(vertices, MAX_WIDTH)
    lanes = (vertices + width - 1) // width
    return width, lanes, frame_count * lanes


def save_atlas(path, frames):
    count, vertices, channels = frames.shape
    width, lanes, height = atlas_shape(count, vertices)
    atlas = np.zeros((height, width, channels), dtype=np.uint16)
    for lane in range(lanes):
        block = frames[:, lane * width:(lane + 1) * width]
        atlas[lane * count:(lane + 1) * count, :block.shape[1]] = block
    write_png(path, atlas)
    from_disk = read_png(path)
    if not np.array_equal(atlas, from_disk):
        raise ValueError(f"VAT atlas differs after PNG round trip in {path}")
    return from_disk.reshape(lanes, count, width, channels)


def frame_from_atlas(atlas, frame, vertices):
    return atlas[:, frame].reshape(-1, atlas.shape[-1])[:vertices]
