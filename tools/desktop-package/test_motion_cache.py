"""Checkout acceleration must not invalidate or alter a source bake."""
from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
import motion_cache as cache
from test_motion import png


@unittest.skipUnless(cache.motion.zstd, "requires Python 3.14+ with NumPy")
class InstalledMotion(unittest.TestCase):
    def setUp(self):
        scratch = TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        root = Path(scratch.name)
        self.files = {}
        np = cache.motion.np
        track = np.random.default_rng(9).integers(65536, size=(50, 1, 3), dtype="<u2")
        samples = np.tile(track, (1, 100, 1))
        meta = dict(formatVersion=1, frames=50, vertices=100, atlas=dict(width=100, height=50))
        for key in ["guard", "archer"]:
            folder = root / key
            folder.mkdir()
            for name, body in zip(cache.LAYERS, [json.dumps(meta).encode(), png(samples),
                                                 png(samples[:, :, :2])], strict=True):
                path = folder / name
                path.write_bytes(body)
                self.files[f"assets/vat/{key}/{name}"] = path
        self.enterContext(patch.object(cache, "inputs", return_value=self.files))
        self.enterContext(patch.object(cache, "CACHE", root / "installed"))
        self.enterContext(redirect_stdout(StringIO()))
        self.pointer = cache.CACHE / "current.json"

    def test_publish_and_reuse_exact_verified_files_only(self):
        original = {name: path.read_bytes() for name, path in self.files.items()}
        cache.publish()
        receipt = json.loads(self.pointer.read_bytes())
        folder = cache.CACHE / receipt["generation"]
        self.assertEqual(receipt["metrics"]["pairs"], 2)
        self.assertEqual(receipt["metrics"]["layers"], 4)
        self.assertLess(receipt["metrics"]["packedMotion"], receipt["metrics"]["rawMotion"])
        self.assertEqual(original, {name: path.read_bytes() for name, path in self.files.items()})
        with patch.object(cache, "install", side_effect=AssertionError("redundant encode")):
            cache.publish()
        (folder / "vat/guard/normals.evat").write_bytes(b"broken")
        self.assertFalse(cache.intact(receipt, folder, self.files))
        cache.publish()
        self.assertNotEqual(receipt["generation"], json.loads(self.pointer.read_bytes())["generation"])

    def test_interrupted_rebake_never_changes_pointer(self):
        cache.publish()
        prior = self.pointer.read_bytes()
        meta = self.files["assets/vat/guard/vat.json"]
        real = cache.motion.replacements

        def rebake(files):
            yield from real(files)
            meta.write_bytes(meta.read_bytes() + b" ")

        with patch.object(cache.motion, "replacements", side_effect=rebake):
            with self.assertRaisesRegex(ValueError, "sources changed"):
                cache.publish(refresh=True)
        self.assertEqual(prior, self.pointer.read_bytes())
        receipt = json.loads(prior)
        self.assertFalse(cache.intact(receipt, cache.CACHE / receipt["generation"], self.files))
