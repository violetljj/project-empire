import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile

from compact import META
from geometry import encode
from measure import MAPPING, compare, count, png_layout
from package import archive, png_signature
from release_support import LIST, README, VERSION, emit
from sources import ALLOCATOR_NOTICE
from test_compact import KTX, PNG, encode as glb
from test_geometry import model as model_fixture


class SizeMeasurement(unittest.TestCase):
    def test_counting_writer_matches_empty_and_compressed_members(self):
        # Even an empty deflated entry has a nonempty compressed stream.
        # Legacy archives may contain these; new release manifests disallow them.
        with TemporaryDirectory() as folder:
            work = Path(folder)
            for case, names in enumerate([(), ("界面/空.json", "静态/空.png")]):
                files = {name: work / name for name in names}
                for path in files.values():
                    path.parent.mkdir(exist_ok=True)
                    path.write_bytes(b"")
                target = work / f"legacy-{case}.zip"
                archive(target, files)
                result = count(files)
                self.assertEqual(result["zipBytes"], target.stat().st_size)
                self.assertEqual(result["installedBytes"], 0)
                with ZipFile(target) as zipped:
                    self.assertEqual(zipped.namelist(), list(names))
                    self.assertIsNone(zipped.testzip())
                    self.assertEqual(sum(result["zipPayload"].values()),
                                     sum(z.compress_size for z in zipped.infolist()))
                    if names:
                        packed, plain = zipped.infolist()
                        self.assertEqual((packed.compress_type, plain.compress_type), (ZIP_DEFLATED, ZIP_STORED))
                        self.assertGreater(packed.compress_size, 0)
                        self.assertEqual(plain.compress_size, 0)

    def test_zip64_and_rewritten_headers_count_once(self):
        with TemporaryDirectory() as folder, patch("zipfile.ZIP64_LIMIT", 1024):
            work = Path(folder)
            files = {}
            for name in ("assets/models/test.glb", "assets/vat/sample/positions.evat",
                         "assets/textures/fallback/swatch.png", "relay/node.exe", "说明.txt"):
                path = work / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(bytes(range(256)) * 16)
                files[name] = path
            target = work / "output.zip"
            archive(target, files)
            result = count(files)
            self.assertEqual(result["zipBytes"], target.stat().st_size)
            self.assertEqual(result["installedBytes"], len(files) * 4096)
            self.assertEqual(result["components"]["fallback"], 4096)
            self.assertEqual(result["components"]["vat"], 4096)
            self.assertLess(result["zipPayload"]["models"], 4096)
            self.assertEqual(result["zipPayload"]["vat"], 4096)
            self.assertGreater(result["zipOverheadBytes"], 0)
            self.assertEqual(sum(result["zipPayload"].values()) + result["zipOverheadBytes"], target.stat().st_size)

    def test_same_verified_payload_yields_standalone_bc7_and_png_zips(self):
        def refs(_, files):
            return {name: {"source": "recipe", "record": None, "status": "runtime_only"} for name in files}

        def write(folder, entries):
            files = {}
            for name, contents in entries.items():
                path = folder / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(contents)
                files[name] = path
            return files

        with TemporaryDirectory() as folder:
            root = Path(folder)
            staging, install, work = root / "stage", root / "install", root / "metrics"
            work.mkdir()
            model = "models/v2/m.glb"
            plain = model_fixture()
            n = int.from_bytes(plain[12:16], "little")
            doc = json.loads(plain[20:20+n])
            doc["images"] = [{"uri": "../../" + KTX}]
            plain = glb(doc, plain[28+n:])[1]
            packed = encode(plain)
            digest = hashlib.sha256(PNG).hexdigest()
            page = "assets/textures/fallback/" + digest + ".png"
            loader = "assets/" + model + ".meta"
            terrain = "assets/materials/terrain_grass/basecolor.png"
            blocks = terrain.replace(".png", ".ktx2")
            atlas = "assets/vat/m/positions.evat"
            tracks = "assets/vat/m/positions." + "1" * 64 + ".evp"
            mapping = {"schemaVersion": 1, "models": {model: {"pngFallbacks": [{
                "digest": digest, "imageIndex": 0, "ktx2": KTX, "pngChunks": png_signature(PNG)}]}}}
            original = write(root / "source", {
                MAPPING: b"source mapping", "assets/" + model: b"original GLB", terrain: PNG, blocks: b"bc7",
                atlas.replace(".evat", ".png"): b"long animation", "assets/" + KTX: b"mips", loader: META.encode()})
            payload = write(staging, {
                "empire-client.exe": b"same exe", "relay/server.cjs": b"same relay",
                ALLOCATOR_NOTICE: b"same license",
                MAPPING: json.dumps(mapping).encode(), "assets/" + model: packed, page: PNG, loader: META.encode(),
                atlas: b"lossless", tracks: b"pairs", terrain: PNG, blocks: b"bc7", "assets/" + KTX: b"mips"})
            meta = {"version": "1", "revision": "a"*40, "dirty": False,
                    "profile": "universal", "sourceSha256": "b"*64}
            members, stamps = emit(staging, payload, meta, refs(None, payload))
            game, optional = root / "universal.zip", root / "game-bc.zip"
            fallback = root / "game-png.zip"
            archive(game, members, expected=stamps)
            with ZipFile(game) as src:
                src.extractall(install)
            release = {k: v for k, v in original.items() if k != terrain}
            with patch("measure.inputs", side_effect=[original, release]), patch("measure.source_index", refs):
                result = compare(root, game, install, work, optional, fallback)
            self.assertEqual(result["universal"]["zipBytes"], game.stat().st_size)
            self.assertEqual(result["bc7"]["zipBytes"], optional.stat().st_size)
            self.assertEqual(result["originalBc7"]["components"]["models"], len(plain) + len(META.encode()))
            self.assertEqual(result["bc7"]["components"]["models"], len(packed) + len(META.encode()))
            self.assertEqual(result["png"]["components"]["models"], result["bc7"]["components"]["models"])
            for profile in ("original", "originalBc7", "universal", "bc7", "png"):
                self.assertEqual(result[profile]["components"]["third_party"], len(b"same license"))
            with ZipFile(optional) as bc:
                self.assertEqual(bc.read(ALLOCATOR_NOTICE), b"same license")
                self.assertIn(ALLOCATOR_NOTICE, bc.read(README).decode("utf-8-sig"))
                self.assertEqual(bc.read("assets/" + model), packed)
                self.assertEqual(result["bc7"]["payloadSha256"], json.loads(bc.read(VERSION))["payloadSha256"])
                self.assertNotEqual(result["bc7"]["payloadSha256"], result["original"]["payloadSha256"])
                self.assertNotIn(page, bc.namelist())
                self.assertNotIn(terrain, bc.namelist())
                self.assertEqual(bc.read(blocks), b"bc7")
                self.assertEqual(bc.read("empire-client.exe"), b"same exe")
                self.assertEqual(bc.read(atlas), b"lossless")
                self.assertEqual(bc.read(tracks), b"pairs")
                self.assertEqual(json.loads(bc.read(MAPPING))["models"], {})
                self.assertEqual(json.loads(bc.read(VERSION))["profile"], "bc7")
            with ZipFile(game) as source, ZipFile(fallback) as png:
                self.assertIsNone(png.testzip())
                self.assertEqual(result["png"]["zipBytes"], fallback.stat().st_size)
                self.assertEqual(set(source.namelist()) - set(png.namelist()), {"assets/" + KTX, blocks})
                for name in set(png.namelist()) - {LIST, VERSION, README}:
                    self.assertEqual(png.read(name), source.read(name), name)
                self.assertIn("PNG 专版", png.read(README).decode("utf-8-sig"))
                self.assertNotIn("BC7 专版", png.read(README).decode("utf-8-sig"))
                version = json.loads(png.read(VERSION))
                self.assertEqual(version["profile"], "png")
                self.assertEqual(version["payloadSha256"], hashlib.sha256(png.read(LIST)).hexdigest())
                self.assertEqual(version["payloadSha256"], result["png"]["payloadSha256"])
                self.assertNotEqual(version["payloadSha256"], result["universal"]["payloadSha256"])
            with self.assertRaisesRegex(ValueError, "new -png"):
                compare(root, game, install, work, png_zip=fallback)
            (install / page).write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError, "Changed fallback"):
                png_layout(game, install, work / "mismatch")
            (install / page).write_bytes(PNG)
            original[terrain].write_bytes(b"other-source")
            with patch("measure.inputs", side_effect=[original, release]), patch("measure.source_index", refs):
                with self.assertRaisesRegex(ValueError, "Terrain changed"):
                    compare(root, game, install, work)


if __name__ == "__main__":
    unittest.main()
