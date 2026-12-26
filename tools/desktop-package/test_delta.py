from hashlib import sha256, shake_128
from io import BytesIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

import delta


class DistributionDelta(unittest.TestCase):
    def setUp(self):
        scratch = TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)
        self.base = self.root / "原包.zip"
        self.target = self.root / "新版.zip"
        self.output = self.root / "重建.zip"

    @staticmethod
    def archive(path, day, rows):
        with ZipFile(path, "w") as package:
            package.comment = b"portable" * day
            for name, data, method in rows:
                info = ZipInfo(name, (2026, 12, day, 9, 3, 0))
                info.compress_type = method
                with package.open(info, "w", force_zip64=True) as f:
                    f.write(data)

    def releases(self):
        stored = bytes(range(256)) * 320
        compressed = stored * 3
        self.archive(self.base, 20, [("gone", b"gone", 0), ("assets/units", stored, 0),
                                     ("old.glb", compressed, ZIP_DEFLATED)])
        self.archive(self.target, 23, [("新名.glb", compressed, ZIP_DEFLATED),
                                       ("追加", b"x" * 97, 0), ("assets/units", stored, 0),
                                       ("zero", b"", 0)])
        buf = BytesIO()
        with self.base.open("rb") as old, self.target.open("rb") as new:
            result = delta.create(old, new, buf)
        self.assertGreater(result["savedPct"], 90)
        self.assertGreater(result["reuseBytes"], len(stored))
        return result, buf.getvalue()

    def test_zip64_reorder_rename_and_timestamps_preserve_every_byte(self):
        with patch.object(delta, "BLOCK", 127):
            result, payload = self.releases()
            with self.base.open("rb") as old:
                self.assertEqual(delta.apply(old, BytesIO(payload)), result)
                with delta.fresh(self.output) as out:
                    expected = sha256(self.target.read_bytes()).hexdigest().upper()
                    self.assertEqual(delta.apply(old, BytesIO(payload), out, expected), result)
            self.assertEqual(self.target.read_bytes(), self.output.read_bytes())

    def test_texture_split_out_of_a_deflated_model_moves_without_a_second_download(self):
        png = shake_128(b"already compressed").digest(500_000)
        digest = sha256(png).hexdigest()
        model = "models/v2/arch.glb"
        index = {"models": {model: {"images": [{"png": f"textures/v2/{digest}-srgb.png"}]}}}
        self.archive(self.target, 23, [(f"assets/textures/fallback/{digest}.png", png, 0)])
        for hint in (index, None, {"models": []}):
            self.archive(self.base, 20, [
                ("assets/texture-formats.json", json.dumps(hint).encode(), ZIP_DEFLATED),
                ("assets/" + model, b"vertices" * 600 + png + b"trailer", ZIP_DEFLATED),
            ])
            buf, out = BytesIO(), BytesIO()
            with self.base.open("rb") as old, self.target.open("rb") as new:
                report = delta.create(old, new, buf)
                if hint is index:
                    self.assertGreater(report["reuseBytes"], int(.8 * len(png)))
                else:
                    self.assertEqual(report["reuseBytes"], 0)
                buf.seek(0)
                self.assertEqual(delta.apply(old, buf, out), report)
                self.assertEqual(out.getvalue(), self.target.read_bytes())

    def test_similar_but_not_identical_spans_are_never_claimed_as_equal(self):
        data = shake_128(b"image").digest(160_008)
        for pos in (3, 128, 3993, 65537, len(data) - 1):
            changed = data[:pos] + b"!" + data[pos + 1:]
            runs = list(delta.matching_runs(data, changed))
            self.assertGreater(sum(n for _, _, n in runs), 150_000)
            for start, dest, length in runs:
                self.assertEqual(data[start:start + length], changed[dest:dest + length])

    def test_corruption_wrong_base_excess_and_truncation_never_publish(self):
        _, payload = self.releases()
        first = delta.HEADER.size
        for bad in [payload[:-1], payload + b"?", payload[:-2] + b"??",
                    payload[:first] + delta.ENTRY.pack(1, 0),
                    payload[:first] + delta.ENTRY.pack(self.base.stat().st_size, 1)]:
            with self.base.open("rb") as base, self.assertRaises(ValueError), delta.fresh(self.output) as out:
                delta.apply(base, BytesIO(bad), out)
            self.assertFalse(self.output.exists())
        with self.base.open("rb") as base, self.assertRaisesRegex(ValueError, "supplied"):
            delta.apply(base, BytesIO(payload), expected="00"*32)
        with self.base.open("r+b") as file:
            file.write(b"X")
        with self.base.open("rb") as base, self.assertRaisesRegex(ValueError, "digest"):
            delta.apply(base, BytesIO(payload))
        self.assertEqual(set(self.root.iterdir()), {self.base, self.target})

    def test_repeated_member_cannot_expand_reuse_and_no_overwrites(self):
        same = b"z" * 4200
        self.archive(self.base, 1, [("a", same, 0)])
        self.archive(self.target, 2, [("a", same, 0), ("b", same, 0)])
        buf = BytesIO()
        with self.base.open("rb") as old, self.target.open("rb") as new:
            self.assertEqual(delta.create(old, new, buf)["reuseBytes"], len(same))
            self.assertEqual(delta.apply(old, BytesIO(buf.getvalue()))["reuseBytes"], len(same))
        with self.assertRaises(FileExistsError), delta.fresh(self.output):
            self.output.write_text("other release")
        self.assertEqual(self.output.read_text(), "other release")


if __name__ == "__main__":
    unittest.main()
