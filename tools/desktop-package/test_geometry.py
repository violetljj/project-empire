import json
import struct
from unittest import TestCase, skipUnless
from unittest.mock import patch

import geometry


def model():
    vertices = struct.pack("<6I", 0, 0x80000000, 0x7fc00001, 0xffffffff, 1, 0x7fffffff) * 200
    indices = b"\x00\x00\x01\x00\x02\x00" * 641
    doc = {
        "asset": {"version": "2.0"},
        "buffers": [{"byteLength": len(vertices) + len(indices)}],
        "bufferViews": [
            {"buffer": 0, "byteOffset": 0, "byteLength": len(vertices), "byteStride": 12},
            {"buffer": 0, "byteOffset": len(vertices), "byteLength": len(indices), "target": 34963},
        ],
        "accessors": [
            {"bufferView": 0, "componentType": 5126, "type": "VEC3", "count": len(vertices) // 12},
            {"bufferView": 1, "componentType": 5123, "type": "SCALAR", "count": len(indices) // 2},
        ],
    }
    js = json.dumps(doc).encode("utf8")
    js += b" " * (-len(js) % 4)
    payload = vertices + indices + bytes(-len(indices) % 4)
    return (struct.pack("<4sIII4s", b"glTF", 2, 28 + len(js) + len(payload), len(js), b"JSON")
            + js + struct.pack("<I4s", len(payload), b"BIN\0") + payload)


class GeometryTests(TestCase):
    @skipUnless(geometry.zstd, "Python 3.14 Zstd not installed")
    def test_vertex_and_index_planes_round_trip_and_reject_damage(self):
        glb = model()
        self.assertEqual([stride for _, _, stride in geometry.spans(glb)], [12, 4])
        packed = geometry.encode(glb)
        self.assertLess(len(packed), len(glb))
        self.assertTrue(packed.startswith(geometry.FRAME))
        self.assertEqual(geometry.decode(packed), glb)
        for broken in (packed[:-1], packed + packed, packed[:-1] + bytes([packed[-1] ^ 1])):
            with self.assertRaises((ValueError, geometry.zstd.ZstdError)):
                geometry.decode(broken)

    def test_invalid_plane_ranges_cannot_change_unrelated_bytes(self):
        for spans in [[(28, 12, 4), (34, 12, 4)], [(63, 20, 4)], [(28, 5, 4)], [(28, 2, 0)]]:
            with self.assertRaises(ValueError):
                geometry.rearrange(bytes(64), spans)

    def test_raw_legacy_and_missing_packer_keep_the_identical_glb(self):
        glb = model()
        self.assertIs(geometry.decode(glb), glb)
        with patch("geometry.zstd", None):
            self.assertIs(geometry.encode(glb), glb)
