"""In-memory checks for the optional Windows BC delivery."""
import io
import json
import struct
import unittest
from copy import deepcopy
from unittest.mock import Mock

import compact
from package import png_signature


MODEL = "models/v2/swatch.glb"
KTX = "textures/v2/sample-srgb.ktx2"
SLOT = "pbrMetallicRoughness.baseColorTexture"


def source(data):
    obj = Mock()
    obj.open.side_effect = lambda _: io.BytesIO(data)
    obj.stat.return_value.st_size = len(data)
    obj.read_bytes.return_value = data
    return obj


def encode(doc, binary):
    js = json.dumps(doc).encode()
    js += b" " * (-len(js) % 4)
    start = struct.pack("<4sIII4s", b"glTF", 2, 28 + len(js) + len(binary), len(js), b"JSON")
    return js, start + js + struct.pack("<I4s", len(binary), b"BIN\0") + binary


class CompactTest(unittest.TestCase):
    def setUp(self):
        self.png = b"\x89PNG\r\n\x1a\n" + struct.pack(">I4sI", 0, b"IEND", 0xAE426082)
        self.raw = self.png + b"mesh" + b"grid"
        self.doc = {
            "buffers": [{"byteLength": len(self.raw)}],
            "bufferViews": [{"buffer": 0, "byteLength": len(self.png)},
                            {"buffer": 0, "byteOffset": len(self.png), "byteLength": 4},
                            {"buffer": 0, "byteOffset": len(self.png) + 4, "byteLength": 4}],
            "images": [{"name": "base", "bufferView": 0, "mimeType": "image/png"}],
            "textures": [{"source": 0, "sampler": 0}],
            "samplers": [{"wrapS": 33071, "wrapT": 33071, "magFilter": 9729, "minFilter": 9987}],
            "materials": [{"pbrMetallicRoughness": {"baseColorTexture": {"index": 0, "texCoord": 1,
                           "extensions": {"KHR_texture_transform": {"scale": [0.3, 0.8]}}}}}],
            "accessors": [{"bufferView": 1, "sparse": {"indices": {"bufferView": 2}}}],
        }
        self.entries = [{"imageIndex": 0, "pngChunks": png_signature(self.png), "ktx2": KTX,
                         "width": 4, "height": 4, "mipLevels": 1, "colorSpace": "srgb",
                         "uses": [{"materialIndex": 0, "slot": SLOT}]}]
        self.ktx = (struct.pack("<12s8I", compact.KTX_MAGIC, 146, 1, 4, 4, 0, 0, 1, 1)
                    + bytes(36) + struct.pack("<3Q", 104, 16, 16) + bytes(16))

    def bake(self):
        js, glb = encode(self.doc, self.raw)
        return compact.rewrite(glb, js, MODEL, self.entries, {"assets/" + KTX: source(self.ktx)}, png_signature)

    def test_preserves_sparse_geometry_sampler_and_uv_transform(self):
        self.assertEqual(compact.inspect_model(self.doc, self.entries), {0: (33071, 33071)})
        glb = self.bake()
        _, _, size, js, _ = struct.unpack_from("<4sIII4s", glb)
        self.assertEqual(size, len(glb))
        doc = json.loads(glb[20:20 + js])
        self.assertEqual(doc["images"], [{"name": "base", "uri": "../../" + KTX}])
        for field in ("accessors", "materials", "samplers", "textures"):
            self.assertEqual(doc[field], self.doc[field])
        self.assertNotIn(self.png, glb)
        self.assertEqual(glb[28 + js:], bytes(4) + b"meshgrid")

    def test_do_not_strip_a_source_shared_by_an_accessor(self):
        self.doc["accessors"][0]["sparse"]["indices"]["bufferView"] = 0
        self.assertIsNone(self.bake())

    def test_partial_or_ambiguous_substitution_keeps_normal_loader(self):
        self.assertIsNone(compact.inspect_model(self.doc, self.entries * 2))
        self.doc["materials"][0]["normalTexture"] = {"index": 0}
        self.assertIsNone(compact.inspect_model(self.doc, self.entries))

    def test_sampler_collision_keeps_both_originals(self):
        other = deepcopy(self.doc)
        other["samplers"][0].update(wrapS=10497, wrapT=10497)
        files = {"assets/" + KTX: source(self.ktx)}
        models = {}
        for rel, doc in [(MODEL, self.doc), ("models/v2/other.glb", other)]:
            models[rel] = {"images": self.entries}
            files["assets/" + rel] = source(encode(doc, self.raw)[1])
            files["assets/" + rel + ".meta"] = Mock()
            files["assets/" + rel + ".meta"].read_text.return_value = compact.META
        self.assertEqual(list(compact.candidates(files, models)), [])
        self.assertEqual(len(list(compact.candidates(files, {MODEL: models[MODEL]}))), 1)

    def test_mismatched_png_keeps_original_and_corrupt_ktx_is_rejected(self):
        self.entries[0]["pngChunks"] = "00000000"
        self.assertIsNone(self.bake())
        self.entries[0]["pngChunks"] = png_signature(self.png)
        self.ktx = self.ktx[:-1]
        with self.assertRaisesRegex(ValueError, "Truncated mip"):
            self.bake()


if __name__ == "__main__":
    unittest.main()
