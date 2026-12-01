"""PrintWindow's top-down BGRX pixels, PNG encoding, and the desktop jitter metric."""

from dataclasses import dataclass
from pathlib import Path
import struct
import zlib


def _chunk(kind, data):
    return (struct.pack(">I", len(data)) + kind + data
            + struct.pack(">I", zlib.crc32(data, zlib.crc32(kind))))


@dataclass(frozen=True)
class Frame:
    width: int
    height: int
    bgra: bytes

    def save(self, path, crop=None, zoom=1):
        """Write an opaque RGB PNG. Crop uses physical client pixels before zoom."""
        x, y, width, height = crop if crop is not None else (0, 0, self.width, self.height)
        if (min(x, y) < 0 or min(width, height) < 1
                or x + width > self.width or y + height > self.height):
            raise ValueError(f"crop exceeds the {self.width}x{self.height} client area")
        if not isinstance(zoom, int) or zoom < 1:
            raise ValueError("zoom must be a positive integer")

        header = struct.pack(">2I5B", width * zoom, height * zoom, 8, 2, 0, 0, 0)
        compressor = zlib.compressobj(level=3)
        with Path(path).open("wb") as stream:
            stream.write(b"\x89PNG\r\n\x1a\n" + _chunk(b"IHDR", header))
            for row in range(y, y + height):
                start = 4 * (row * self.width + x)
                pixels = self.bgra[start:start + width * 4]
                rgb = bytearray(width * 3 * zoom)
                for repeat in range(zoom):
                    dest = repeat * 3
                    rgb[dest::3 * zoom] = pixels[2::4]
                    rgb[dest + 1::3 * zoom] = pixels[1::4]
                    rgb[dest + 2::3 * zoom] = pixels[0::4]
                # PNG filter 0. Repeat the scanline for nearest-neighbor zoom.
                scanline = b"\0" + rgb
                for _ in range(zoom):
                    packed = compressor.compress(scanline)
                    if packed:
                        stream.write(_chunk(b"IDAT", packed))
            stream.write(_chunk(b"IDAT", compressor.flush()) + _chunk(b"IEND", b""))


def difference(a, b):
    """Mean absolute RGB-sum difference / 3 in each third, in 0..255 units."""
    if (a.width, a.height) != (b.width, b.height):
        raise ValueError("window size changed during the burst")
    columns = [[], [], []]
    for x in range(5, a.width, 7):
        columns[x * 3 // a.width].append(x * 4)
    rows = range(60, a.height - 10, 7)
    if not rows or not all(columns):
        raise ValueError("client area is too small for the jitter sampling grid")
    result = {}
    for name, samples in zip(("left", "mid", "right"), columns):
        total = 0
        for row in rows:
            start = row * a.width * 4
            for offset in samples:
                p = start + offset
                total += abs((a.bgra[p] + a.bgra[p+1] + a.bgra[p+2])
                             - (b.bgra[p] + b.bgra[p+1] + b.bgra[p+2]))
        result[name] = total / (3 * len(samples) * len(rows))
    return result
