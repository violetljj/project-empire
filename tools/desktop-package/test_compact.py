"""Checks for the common GLB fast path and the universal edition's PNG fallbacks."""
import hashlib
import io
import json
import struct
import unittest
import zlib
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

import compact
import geometry
from package import FONT_NOTICE, SCORE_NOTES, TERRAIN_LAYERS, inputs, png_signature, unit_variants


MODEL = "models/v2/swatch.glb"
PNG = (Path(__file__).resolve().parents[2] / "crates/empire-client/src/host/fixtures/swatch.png").read_bytes()
KTX = "textures/v2/" + hashlib.sha256(PNG).hexdigest() + "-srgb.ktx2"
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
        self.png = PNG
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
                         "width": 4, "height": 4, "mipLevels": 3, "colorSpace": "srgb",
                         "uses": [{"materialIndex": 0, "slot": SLOT}]}]
        dfd = bytes.fromhex("2c0000000000000002002800860102000303000010000000") + bytes(20)
        self.ktx = (struct.pack("<12s13I2Q", compact.KTX_MAGIC, 146, 1, 4, 4, 0, 0, 1, 3, 0, 152, 44, 0, 0, 0, 0)
                    + b"".join(struct.pack("<3Q", 196 + i * 16, 16, 16) for i in (2, 1, 0))
                    + dfd + bytes(48))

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

    def test_an_unrelated_valid_texture_cannot_replace_the_only_original(self):
        js, glb = encode(self.doc, self.raw)
        self.entries[0]["png"] = KTX.replace(".ktx2", ".png")
        self.entries[0]["ktx2"] = "textures/v2/" + "a" * 64 + "-srgb.ktx2"
        self.assertIsNone(compact.png_pages(glb, js, self.entries))

    def test_universal_stores_one_identical_page_and_preserves_the_original(self):
        digest = hashlib.sha256(self.png).hexdigest()
        self.entries[0]["png"] = "textures/v2/" + digest + "-srgb.png"
        files = {"assets/" + KTX: source(self.ktx)}
        models = {}
        original = encode(self.doc, self.raw)[1]
        for model in (MODEL, "models/v2/other.glb"):
            models[model] = {"images": self.entries}
            files["assets/" + model] = source(original)
            files["assets/" + model + ".meta"] = source(compact.META.encode())
            files["assets/" + model + ".meta"].read_text.return_value = compact.META
        files[compact.MAPPING] = source(json.dumps({"schemaVersion": 1, "models": models}).encode())
        with TemporaryDirectory() as root:
            packed = compact.prepare(files, png_signature, Path(root) / "universal", universal=True)
            pages = [key for key in packed if key.startswith("assets/textures/fallback/")]
            self.assertEqual(pages, ["assets/textures/fallback/" + digest + ".png"])
            self.assertEqual(packed[pages[0]].read_bytes(), self.png)
            self.assertEqual(files["assets/" + MODEL].read_bytes(), original)
            mapping = json.loads(packed[compact.MAPPING].read_bytes())
            for model in models:
                self.assertNotIn(self.png, packed["assets/" + model].read_bytes())
                self.assertEqual(mapping["models"][model]["pngFallbacks"], [{
                    "digest": digest, "imageIndex": 0, "ktx2": KTX, "pngChunks": png_signature(self.png),
                }])
            bc = compact.prepare(files, png_signature, Path(root) / "bc")
            self.assertNotIn(pages[0], bc)
            self.assertEqual(bc["assets/" + MODEL].read_bytes(), packed["assets/" + MODEL].read_bytes())
            modern = compact.prepare(files, png_signature, Path(root) / "modern", universal=True, pack_models=True)
            converted = modern["assets/" + MODEL].read_bytes()
            self.assertEqual(geometry.decode(converted), packed["assets/" + MODEL].read_bytes())
            if geometry.zstd:
                self.assertTrue(converted.startswith(geometry.FRAME))
            standalone = Path(root) / "png"
            png = compact.prepare(files, png_signature, standalone, deploy=True,
                                  universal=True, png_only=True, pack_models=True)
            receipt = json.loads((standalone / "ready.json").read_bytes())
            self.assertEqual(receipt["profile"], "png")
            self.assertEqual(receipt["resourceBytes"], sum(v.stat().st_size for v in png.values()))
            self.assertFalse((standalone / "assets" / KTX).exists())
            self.assertEqual(set(modern) - set(png), {"assets/" + KTX})
            for name in png:
                self.assertEqual(png[name].read_bytes(), modern[name].read_bytes())
            missing = dict(modern)
            del missing[pages[0]]
            with self.assertRaisesRegex(ValueError, "Missing or inconsistent"):
                compact.png_exclusions(missing, png_signature)
            del modern["assets/" + MODEL + ".meta"]
            with self.assertRaisesRegex(ValueError, "PNG-aware loader"):
                compact.png_exclusions(modern, png_signature)
            # A legacy mapping without a matching source digest must not break a universal delivery.
            self.entries[0]["png"] = None
            files[compact.MAPPING] = source(json.dumps({"schemaVersion": 1, "models": models}).encode())
            kept = compact.prepare(files, png_signature, Path(root) / "old", universal=True)
            self.assertNotIn(pages[0], kept)
            self.assertEqual(kept["assets/" + MODEL].read_bytes(), original)
            self.assertEqual(json.loads(kept[compact.MAPPING].read_bytes())["models"], models)
            self.assertEqual(compact.png_exclusions(kept, png_signature), {"assets/" + KTX})

    def test_png_profile_only_omits_proven_optional_dependencies(self):
        texture = "assets/materials/terrain_grass/basecolor.ktx2"
        files = {texture: source(self.ktx), compact.MAPPING: source(b'{"schemaVersion":1,"models":{}}')}
        with self.assertRaisesRegex(ValueError, "Missing terrain PNG"):
            compact.png_exclusions(files, png_signature)
        files[texture.replace(".ktx2", ".png")] = source(self.png)
        self.assertEqual(compact.png_exclusions(files, png_signature), {texture})
        files["assets/" + KTX] = source(self.ktx)
        with self.assertRaisesRegex(ValueError, "Unknown KTX2 dependency"):
            compact.png_exclusions(files, png_signature)
        self.doc["images"] = [{"uri": "../../" + KTX.replace(".ktx2", "%2Ektx2")}]
        files["assets/" + MODEL] = source(encode(self.doc, self.raw)[1])
        with self.assertRaisesRegex(ValueError, "Direct KTX2 dependency"):
            compact.png_exclusions(files, png_signature)
        with self.assertRaisesRegex(ValueError, "requires the universal"):
            compact.prepare(files, png_signature, png_only=True)

    def test_deployment_follows_complete_worker_and_standard_bearer_kits(self):
        worker = "v2_villager_west_europe"
        pair = [worker + "_man", worker + "_woman"]
        self.assertEqual(list(unit_variants(worker, pair, pair)), [worker, *pair])
        self.assertEqual(list(unit_variants(worker, pair[:1], pair)), [worker])
        rider = "v2_scout_cavalry_steppe_nomad"
        standard = "v2_standard_bearer_light_cavalry_steppe_nomad"
        self.assertEqual(list(unit_variants(rider, [standard], [standard])), [rider, standard])
        self.assertEqual(list(unit_variants(rider, [], [standard])), [rider])

    def test_a_concurrent_export_cannot_pair_a_new_mapping_with_the_old_selection(self):
        # Model selection can take several seconds. Emulate an exporter finishing
        # right after we read the previous texture inventory.
        with TemporaryDirectory() as folder:
            root = Path(folder)
            file = root / "nonempty"
            file.write_text("data", encoding="utf8")
            mapping = root / "texture-formats.json"
            mapping.write_text('{"schemaVersion":1,"models":{"a":{}}}', encoding="utf8")

            def populate(inventory, *_):
                names = {"ui/fonts/empire-serif.woff2", FONT_NOTICE, SCORE_NOTES, "hud/index.html", "hud/lobby.html",
                         "assets/models/v2/v2_town_center_west_europe_dark.glb", "assets/vat/v2_villager_west_europe/vat.json"}
                for layer in TERRAIN_LAYERS:
                    for channel in ("basecolor", "normal", "orm"):
                        names.update(f"assets/materials/{layer}/{channel}.{ext}" for ext in ("png", "ktx2"))
                inventory.update(dict.fromkeys(names, file))
                inventory[compact.MAPPING] = mapping
                for name, data in (("ui/cursors/cursors.json", {}), ("audio/manifest.json", {"events": {"e": {"variants": []}}}),
                                   ("audio/music/cues.json", {"cues": [{"file": "manifest.json"}]})):
                    out = root / Path(name).name
                    out.write_text(json.dumps(data))
                    inventory["assets/" + name] = out

            def changed(_, models):
                self.assertIn("a", models)
                mapping.write_text('{"schemaVersion":1,"models":{"different":{}}}', encoding="utf8")
                return set()

            with patch("package.add_tree", populate), patch("package.runtime_model_paths", changed):
                with self.assertRaisesRegex(ValueError, "changed while selecting.*texture-formats"):
                    inputs(root)

    def test_bc_ground_requires_all_mips_and_matching_channels(self):
        try:
            from compression import zstd
        except ImportError:
            self.skipTest("requires Python 3.14+")
        ihdr = b"IHDR" + struct.pack(">IIBBBBB", 4, 4, 8, 2, 0, 0, 0)
        png = source(b"\x89PNG\r\n\x1a\n\0\0\0\r" + ihdr + struct.pack(">I", zlib.crc32(ihdr)))
        level = zstd.compress(b"x" * 16)
        head = struct.pack("<12s13I2Q", compact.KTX_MAGIC, 146, 1, 4, 4, 0, 0, 1, 3, 2, 152, 44, 0, 0, 0, 0)
        dfd = bytes.fromhex("2c0000000000000002002800860102000303000010000000") + bytes(20)
        index = b"".join(struct.pack("<3Q", 196 + i * len(level), len(level), 16) for i in (2, 1, 0))
        raw = head + index + dfd + level * 3
        self.assertTrue(compact.verified_ground(png, source(raw), "basecolor"))
        self.ktx = raw
        with patch.object(compact, "zstd", None):
            self.assertFalse(compact.verified_ground(png, source(raw), "basecolor"))
            self.assertIsNone(self.bake())
        with self.assertRaisesRegex(ValueError, "2D BC7"):
            compact.verified_ground(png, source(raw), "normal")
        with self.assertRaisesRegex(ValueError, "incomplete"):
            compact.verified_ground(png, source(raw[:-1]), "basecolor")
        broken = head + index + dfd + bytes(len(level)) + level * 2
        with self.assertRaises(zstd.ZstdError):
            compact.verified_ground(png, source(broken), "basecolor")


if __name__ == "__main__":
    unittest.main()
