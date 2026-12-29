"""Isolated checkout selection, provenance and QA. No real cache or package output."""
import hashlib
import json
import os
from pathlib import Path
import stat
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import checkout_png as checkout
import motion_cache
import package
import sources


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools/qa-desktop"))
import provenance
sys.path.pop(0)

UNIT = "v2_villager_west_europe"
VAT = "vat/" + UNIT + "/"
POSITION = VAT + "positions.png"
TRIM = "materials/trims/west_europe/height.png"
GROUND = "materials/terrain_grass/"
MASTER = sources.AUTHOR + "desktop/"


class CheckoutSelection(unittest.TestCase):
    def setUp(self):
        scratch = TemporaryDirectory(prefix="checkout-png-", dir=ROOT / "tmp" if (ROOT / "tmp").is_dir() else None)
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)
        self.client = self.root / "crates/empire-client"
        self.runtime = self.client / "assets"
        self.records = {}
        self.want = {VAT + layer for layer in motion_cache.LAYERS} | {TRIM}
        self.enterContext(patch.object(package, "runtime_model_paths", return_value=self.want))
        self.enterContext(patch.object(package, "TERRAIN_LAYERS", ("terrain_grass",)))
        for name in ("empire-serif.woff2", "NotoSerifSC-OFL.txt"):
            self.write(self.root / package.TREES["ui/fonts"] / name)
        for name in ("index.html", "lobby.html"):
            self.write(self.root / package.TREES["hud"] / name)
        self.write(self.runtime / "texture-formats.json", {"schemaVersion": 1, "models": {"a": {}}})
        self.write(self.runtime / "models/v2/v2_town_center_west_europe_dark.glb")
        self.write(self.runtime / (VAT + "vat.json"), dict(formatVersion=1, frames=1, atlas=dict(width=1, height=1)))
        self.write(self.runtime / "ui/cursors/cursors.json", {})
        self.write(self.runtime / "audio/manifest.json", {"events": {"a": {"variants": []}}})
        self.write(self.runtime / "audio/music/cues.json", {"cues": [{"file": "manifest.json"}]})
        self.write(self.runtime / "audio/music/STANDARDS.txt")
        for layer in ("positions.png", "normals.png"):
            self.master(VAT + layer, MASTER + VAT + layer)
        for channel in ("basecolor", "normal", "orm"):
            name = GROUND + channel
            self.write(self.runtime / (name + ".ktx2"))
            self.master(name + ".png", sources.TERRAIN + "shared/terrain_grass/" + channel + ".png")
        self.master(TRIM, sources.GEN + TRIM)

    @staticmethod
    def write(path, data=b"sample"):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data if isinstance(data, bytes) else json.dumps(data).encode())
        return path

    def master(self, name, original):
        path = self.write(self.root / original, name.encode())
        self.records[name] = dict(bytes=path.stat().st_size, mtimeNs=str(path.stat().st_mtime_ns),
                                  sha256=hashlib.sha256(path.read_bytes()).hexdigest())

    def sync(self):
        return self.write(self.root / checkout.INDEX, {"version": 1, "files": self.records})

    def test_lazy_selection_preserves_names_sources_and_motion_stamps(self):
        self.records["vat/v2_unselected/positions.png"] = self.records[POSITION]
        self.records[TRIM]["path"] = "../not-a-source.png"
        self.sync()
        source = self.root / (MASTER + POSITION)
        info = source.stat()
        os.utime(source, ns=(info.st_atime_ns, info.st_mtime_ns + 2_000_000_000))
        selected = package.inputs(self.root)
        self.assertFalse(any(".desktop-cache" in k or "unselected" in k or "packages/" in k for k in selected))
        self.assertEqual(selected["assets/" + TRIM], self.root / (sources.GEN + TRIM))
        self.assertEqual(selected["assets/" + GROUND + "normal.png"],
                         self.root / (sources.TERRAIN + "shared/terrain_grass/normal.png"))
        vat = motion_cache.sources(selected)
        self.assertEqual(set(vat), {"assets/" + VAT + layer for layer in motion_cache.LAYERS})
        self.assertEqual(motion_cache.snapshot(vat)["assets/" + POSITION], motion_cache.stamp(source))
        self.assertEqual(sum(map(len, motion_cache.motion.batches(vat))), 2)
        self.assertFalse((self.runtime / POSITION).exists())
        self.assertEqual(source.read_bytes(), POSITION.encode())

    def test_runtime_files_always_win_even_with_broken_index(self):
        for name in self.records:
            self.write(self.runtime / name, b"physical")
        self.write(self.root / checkout.INDEX, b"broken")
        selected = package.inputs(self.root)
        for name in self.records:
            self.assertEqual(selected["assets/" + name], self.runtime / name)

    def test_no_implicit_source_and_no_arbitrary_index_paths(self):
        with self.assertRaisesRegex(ValueError, "incomplete"):
            package.inputs(self.root)
        bad = ["../a.png", "/vat/v2_b/positions.png", r"vat\v2_a\positions.png",
               "vat/v2_a/other.png", "vat/a/positions.png", "materials/a/../orm.png",
               "materials/trims/../a.png", "materials/trims/a/b:c.png", "materials/x/review.png",
               "materials/a/basecolor.ktx2", "ui/cursors/hand.png"]
        record = self.records.pop(TRIM)
        self.records.update(dict.fromkeys(bad, record))
        self.sync()
        reader = checkout.CheckoutPng(self.root)
        for name in bad:
            self.assertIsNone(reader.fallback(name), name)
        with self.assertRaisesRegex(ValueError, "incomplete.*trims"):
            package.inputs(self.root)

    def test_validate_schema_and_content_even_at_identical_size_and_time(self):
        index = self.sync()
        for value in (b"broken", b"{}", {"version": True, "files": self.records}, {"version": 1, "files": []}):
            self.write(index, value)
            with self.assertRaisesRegex(ValueError, "resync"):
                package.inputs(self.root)
        for value in ({"bytes": True}, {"mtimeNs": 1}, {"sha256": "A" * 64}):
            self.write(index, {"version": 1, "files": {**self.records, POSITION: self.records[POSITION] | value}})
            with self.assertRaisesRegex(ValueError, "Invalid checkout PNG record.*resync"):
                package.inputs(self.root)
        self.sync()
        path = self.root / (MASTER + POSITION)
        info = path.stat()
        path.write_bytes(b"x" * info.st_size)
        os.utime(path, ns=(info.st_atime_ns, info.st_mtime_ns))
        with self.assertRaisesRegex(ValueError, "source changed.*resync"):
            package.inputs(self.root)

    def test_reject_index_and_source_redirects_including_ancestors(self):
        index = self.sync()
        source = self.root / (MASTER + POSITION)
        lstat = Path.lstat
        for linked in (index, index.parent, source, source.parent, self.root / "packages"):
            def redirect(path):
                info = lstat(path)
                if path == linked:
                    return SimpleNamespace(st_mode=info.st_mode, st_file_attributes=stat.FILE_ATTRIBUTE_REPARSE_POINT)
                return info

            with self.subTest(linked=linked), patch.object(Path, "lstat", redirect):
                with self.assertRaisesRegex(ValueError, "linked"):
                    package.inputs(self.root)
        os.link(source, self.root / "alias")
        with self.assertRaisesRegex(ValueError, "linked"):
            package.inputs(self.root)

    def test_evidence_uses_real_masters_for_raw_and_repacked_layers(self):
        self.sync()
        selected = package.inputs(self.root)
        files = {"assets/" + key: selected["assets/" + key] for key in (POSITION, TRIM)}
        self.write(self.root / (MASTER + UNIT + ".glb"))
        self.write(self.root / (MASTER + VAT + "vat.json"),
                   {"assetId": UNIT, "sourceSha256": hashlib.sha256(b"sample").hexdigest()})
        self.write(self.root / (sources.TERRAIN + "trims/west_europe/layout.json"))
        for script in ("authored-vat.ts", "materials.ts"):
            self.write(self.root / (sources.CONVERT + script))
        self.write(self.root / (sources.PACKAGE + "motion.py"))
        for extension in ("evat", "a" * 64 + ".evp"):
            name = "assets/" + VAT + "positions." + extension
            files[name] = self.write(self.root / "scratch" / name)
        rows = sources.source_index(self.root, files)
        for name, row in rows.items():
            self.assertEqual(row["status"], "source_record", row)
            if name.endswith(TRIM):
                self.assertIn(sources.GEN + TRIM, row["source"])
            else:
                self.assertEqual(row["source"].count(MASTER + POSITION), 1)
                self.assertNotIn(sources.ASSETS + POSITION, row["source"])
        self.write(self.root / (MASTER + POSITION), b"rebaked")
        with self.assertRaisesRegex(ValueError, "resync"):
            sources.source_index(self.root, files)

    def test_qa_tracks_index_and_only_active_source_stats(self):
        def fingerprint():
            with patch.object(hashlib, "file_digest", side_effect=AssertionError("QA should only stat PNGs")):
                return provenance.assets(self.root, self.client)

        old = fingerprint()
        index = self.sync()
        self.write(index.parent / "vat2/current.json")
        before = fingerprint()
        self.assertEqual(before["assetFiles"], old["assetFiles"] + 1 + len(self.records))
        stamp = index.stat()
        self.records[POSITION]["sha256"] = "0" * 64
        self.sync()
        os.utime(index, ns=(stamp.st_atime_ns, stamp.st_mtime_ns))
        self.assertNotEqual(before, fingerprint())
        path = self.root / (MASTER + POSITION)
        before = fingerprint()
        self.write(path, b"changed")
        self.assertNotEqual(before, fingerprint())
        self.write(self.runtime / POSITION)
        before = fingerprint()
        self.write(path, b"ignored change")
        self.write(index.parent / "vat2/current.json", b"ignored cache")
        self.assertEqual(before, fingerprint())

    def test_qa_follows_the_asset_checkout_only_for_standard_roots(self):
        self.sync()
        primary = self.root / "primary"
        self.write(primary / checkout.INDEX, {"version": 1, "files": {POSITION: self.records[POSITION]}})
        source = self.write(primary / (MASTER + POSITION), POSITION.encode())
        runtime = primary / "crates/empire-client"
        before = provenance.assets(self.root, runtime)
        self.write(source, b"changed")
        self.assertNotEqual(before, provenance.assets(self.root, runtime))
        custom = self.root / "candidate"
        self.write(custom / "assets/.desktop-cache/checkout-png.json", b"broken")
        before = provenance.assets(self.root, custom)
        self.write(self.root / (MASTER + POSITION), b"not deployed")
        self.assertEqual(before, provenance.assets(self.root, custom))
