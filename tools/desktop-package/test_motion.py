"""VAT2 is a delivery transform, not a rebake. In particular seams may split mid-animation."""
import json
from pathlib import Path
import struct
from tempfile import TemporaryDirectory
import unittest
import zlib

import motion


def chunk(kind, data):
    return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))


def png(atlas, up=True):
    h, w, c = atlas.shape
    header = struct.pack(">IIBBBBB", w, h, 16, {2: 4, 3: 2}[c], 0, 0, 0)
    data = atlas.astype(">u2").view("u1")
    if up:
        data[1:] -= data[:-1]
    body = zlib.compress(b"".join((b"\x02" if up else b"\0") + row.tobytes() for row in data))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) + chunk(b"IDAT", body[:5]) +
            chunk(b"IDAT", body[5:]) + chunk(b"IEND", b""))


@unittest.skipUnless(motion.zstd is not None, "requires Python 3.14+ and NumPy")
class MotionPacking(unittest.TestCase):
    def test_exact_across_lanes_repeated_ids_and_u16_wrap(self):
        np = motion.np
        for c in (2, 3):
            a = np.arange(8 * 4 * c, dtype="<u2").reshape(8, 4, c) * 4013
            a[4:, 0] = a[:4, 0]
            a[4, 1] = a[0, 1]  # Only the first sample matches.
            a[4:, 3] = 0
            baked = motion.read_atlas(png(a), c)
            np.testing.assert_array_equal(baked, a)
            pool = {}
            ids = motion.register(pool, baked, 4)
            self.assertEqual(len(pool), 7)
            self.assertEqual(ids[0], ids[4])
            self.assertNotEqual(ids[1], ids[5])
            data = motion.Layer("sample", baked.shape, ids).encode(list(pool), 4)
            motion.verify(data, a, 4)
            with self.assertRaises(motion.zstd.ZstdError):
                motion.verify(data[:-1] + bytes([data[-1] ^ 1]), a, 4)

    def test_target_is_independent_of_source_png_and_unhandled_layers_stay_png(self):
        with TemporaryDirectory() as scratch:
            files = {}
            def add(name, content):
                path = Path(scratch) / name
                path.write_bytes(content)
                files["assets/vat/figure/" + name] = path
            add("vat.json", json.dumps({"formatVersion": 1, "frames": 50,
                "atlas": {"width": 100, "height": 50}}).encode())
            # Repeated motion with a large irrational-looking delta; many IDs share the same track.
            track = motion.np.random.default_rng(1).integers(65536, size=(50, 1, 3), dtype="<u2")
            bake = motion.np.tile(track, (1, 100, 1))
            old = png(bake)
            add("positions.png", old)
            add("normals.png", png(bake[:, :, :2], up=False))
            [(before, after, packed)] = list(motion.replacements(files))
            self.assertEqual(files[before].read_bytes(), old)
            self.assertEqual(after, "assets/vat/figure/positions.evat")
            self.assertLess(len(packed), len(old))
            motion.verify(packed, bake, 50)

    def test_checksum_and_inconsistent_lane_metadata(self):
        texels = motion.np.zeros((3, 2, 3), dtype="<u2")
        with self.assertRaisesRegex(ValueError, "chunk"):
            motion.read_atlas(png(texels)[:-1] + b"\x00", 3)
        with self.assertRaisesRegex(ValueError, "frames"):
            motion.register({}, texels, 2)

    def test_whole_and_partial_sharing_never_include_unrequested_tracks(self):
        np = motion.np
        pool = {}
        # Unaligned width and odd frame count exercise partial blocks of both transforms.
        shared = np.random.default_rng(217).integers(65536, size=(9, 271, 2), dtype="<u2")
        actors = [shared, shared[:, ::-1], np.concatenate((shared, shared[:, :57] ^ 5), axis=1)]
        layers = [motion.Layer(f"assets/vat/u{i}/normals.png", a.shape, motion.register(pool, a, 9))
                  for i, a in enumerate(actors)]
        rows = list(pool)
        motion.share(layers, rows, 9, 2)
        page, = layers[0].pages
        self.assertEqual(len(page.keys), 271)
        self.assertEqual(page.name, layers[-1].pages[0].name)
        for layer, atlas in zip(layers, actors):
            data = layer.encode(rows, 9)
            motion.verify(data, atlas, 9, layer.pages)
            with self.assertRaisesRegex(ValueError, "header"):
                motion.verify(data, atlas, 9)


if __name__ == "__main__":
    unittest.main()
