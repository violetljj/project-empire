"""Local evidence relationships; no real assets, Git history or network needed."""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import sources as s
from package import build_notices


class SourceIndexTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(prefix="empire-source-test-")
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.files = {}

    def write(self, name, data=b"sample"):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data if isinstance(data, bytes) else json.dumps(data).encode())
        return path

    def ship(self, name, data=b"sample", original=None):
        original = original or ("crates/empire-client/" + name if name.startswith("assets/") else "scratch/" + name)
        self.files[name] = self.write(original, data)
        return self.files[name]

    def rows(self):
        rows = s.source_index(self.root, self.files)
        self.assertEqual(rows.keys(), self.files.keys())
        self.assertNotIn(self.root.name, json.dumps(rows))
        self.assertTrue(all(set(row) == {"source", "record", "status"} for row in rows.values()))
        return rows

    def test_allocator_notice_tracks_the_checkout_that_builds_the_exe(self):
        build = self.root / "独立工作树"
        note = s.ALLOCATOR_NOTICE
        self.assertEqual(build_notices(build, self.root), {})
        primary = self.write(note, b"MIT License\nCopyright: original")
        self.assertEqual(build_notices(build, self.root), {note: primary})
        actual = self.write("独立工作树/" + note, b"MIT License\nCopyright: patched")
        self.files.update(build_notices(build, self.root))
        self.assertEqual(self.files, {note: actual})
        self.assertEqual(self.rows()[note], {"source": note, "record": note, "status": "notice_record"})
        actual.write_bytes(b"")
        with self.assertRaisesRegex(ValueError, "dependency notice"):
            build_notices(build, self.root)

    def test_legacy_is_a_pinned_object_not_a_path_in_the_web_checkout(self):
        model = "models/v2/oak.glb"
        self.write(s.PINNED, {model: "d" * 40})
        self.write(s.CONVERT + "legacy-inputs.ts")
        self.write(s.CONVERT + "pipeline.ts")
        self.write("packages/client/public/assets/" + model)
        self.ship("assets/" + model)
        pinned = self.rows()["assets/" + model]
        self.assertEqual(pinned["source"][0], "git:blob:" + "d" * 40)
        self.assertEqual(pinned["record"], s.PINNED)
        self.assertEqual(pinned["status"], "source_record")
        # A replacement in desktop authoring must win over the frozen model.
        authored = s.AUTHOR + "building-atlases/oak.glb"
        self.write(authored)
        self.write(s.AUTHOR + "building-atlases/manifest.json")
        row = self.rows()["assets/" + model]
        self.assertEqual(row["source"][0], authored)
        self.assertNotIn("git:blob:", str(row))
        self.assertEqual(row["status"], "source_record")

    def test_shared_ktx_uses_pre_compaction_mapping_and_only_shipped_glbs(self):
        texture = "textures/v2/tree.ktx2"
        models = [f"models/v2/{stem}.glb" for stem in ("fir", "oak", "unshipped")]
        self.write(s.MAPPING, {"models": {m: {"images": [{"ktx2": texture}]} for m in models}})
        self.write(s.CONVERT + "v2-textures.ts")
        self.write(s.CONVERT + "pipeline.ts")
        self.write(s.PACKAGE + "compact.py")
        self.write(s.GEN + "src/desktop-models.ts")
        self.ship("assets/texture-formats.json", {"models": {}}, "bc/texture-formats.json")
        for model in models[:2]:
            self.write(s.ASSETS + model)
            self.write(s.AUTHOR + "desktop/" + Path(model).name)
            self.ship("assets/" + model, original="bc/" + model)
        self.ship("assets/" + texture)
        self.ship("assets/textures/v2/unknown.ktx2")
        rows = self.rows()
        mapped = rows["assets/" + texture]
        self.assertEqual(mapped["status"], "source_record")
        self.assertEqual(mapped["source"][:2], [s.ASSETS + m for m in models[:2]])
        self.assertNotIn("unshipped", str(mapped))
        self.assertIn(s.PACKAGE + "compact.py", rows["assets/" + models[0]]["source"])
        self.assertEqual(rows["assets/textures/v2/unknown.ktx2"]["status"], "incomplete")
        # Add the geometry recipe only when the delivered file is packed.
        self.write(s.PACKAGE + "geometry.py")
        self.files["assets/" + models[0]].write_bytes(b"\x28\xb5\x2f\xfd")
        packed = self.rows()
        self.assertIn(s.PACKAGE + "geometry.py", packed["assets/" + models[0]]["source"])
        self.assertNotIn(s.PACKAGE + "geometry.py", packed["assets/" + models[1]]["source"])

    def test_vat_requires_the_matching_author_glb(self):
        master = s.AUTHOR + "desktop/"
        glb = self.write(master + "horse.glb", b"old")
        self.write(master + "vat/horse/vat.json",
                   {"assetId": "horse", "sourceSha256": hashlib.sha256(b"old").hexdigest()})
        self.write(s.CONVERT + "authored-vat.ts")
        self.write(master + "vat/horse/positions.png")
        name = "assets/vat/horse/positions.png"
        self.ship(name)
        self.assertEqual(self.rows()[name]["status"], "source_record")
        packed = "assets/vat/horse/positions.evat"
        self.ship(packed, original="scratch/" + packed)
        self.write(s.PACKAGE + "motion.py")
        row = self.rows()[packed]
        self.assertEqual(row["status"], "source_record")
        self.assertIn(master + "vat/horse/positions.png", row["source"])
        self.assertIn(s.PACKAGE + "motion.py", row["source"])
        page = "assets/vat/horse/positions." + "2" * 64 + ".evp"
        self.ship(page, original="scratch/" + page)
        self.assertEqual(self.rows()[page]["source"], row["source"])
        glb.write_bytes(b"different")
        self.assertEqual(self.rows()[name]["status"], "incomplete")
        self.assertEqual(self.rows()[packed]["status"], "incomplete")

    def test_external_png_retains_parent_model_and_packaging_recipe(self):
        model = "models/v2/oak.glb"
        digest = "1" * 64
        self.write(s.MAPPING, {"models": {model: {"images": [{"png": f"textures/v2/{digest}-srgb.png"}]}}})
        self.write(s.CONVERT + "v2-textures.ts")
        self.write(s.PACKAGE + "compact.py")
        self.ship("assets/" + model)
        page = f"assets/textures/fallback/{digest}.png"
        self.ship(page, original="pack/" + page)
        row = self.rows()[page]
        self.assertEqual(row["status"], "source_record")
        self.assertIn(s.ASSETS + model, row["source"])
        self.assertIn(s.PACKAGE + "compact.py", row["source"])

    def test_material_checks_specific_credit_not_just_the_file(self):
        self.write(s.TERRAIN + "catalogue.json", {"materials": [
            {"id": "sand", "source": {"license": "known", "authors": {"a": "b"}, "page": "url"}}
        ]})
        self.write(s.TERRAIN + "shared/sand/orm.png")
        self.write(s.CONVERT + "materials.ts")
        record = self.write(s.TERRAIN + "LICENSES.md", b"| ~sandpit~ | Name |\n")
        slot = "assets/materials/sand/orm.ktx2"
        self.ship(slot)
        self.assertEqual(self.rows()[slot]["status"], "incomplete")
        record.write_text("| `sand` | Name |\n")
        self.assertEqual(self.rows()[slot]["status"], "notice_record")

    def test_field_citations_are_per_clip_and_do_not_cover_speech(self):
        sound, speech = "sfx/bow.ogg", "voices/zh/test.ogg"
        self.write(s.EVENTS, {"events": {"arrow": {"authored": True, "variants": [sound]},
                                         "spoken": {"category": "speech", "variants": [speech]}}})
        audio = "assets/audio/"
        self.ship(audio + sound)
        self.ship(audio + speech)
        info = {"license": "L", "files": {sound: ["clip"]}, "recordings": {}}
        self.write(s.FIELD, info)
        self.assertEqual(self.rows()[audio + sound]["status"], "incomplete")
        info["recordings"]["clip"] = {"creator": "c", "url": "redacted", "downloadSha256": "c" * 64}
        self.write(s.FIELD, info)
        rows = self.rows()
        self.assertEqual(rows[audio + sound]["record"], s.FIELD)
        self.assertEqual(rows[audio + sound]["status"], "notice_record")
        self.assertEqual(rows[audio + speech]["status"], "runtime_only")
        self.assertNotIn("redacted", str(rows))

    def test_a_historical_runtime_blob_is_not_an_author_or_a_license(self):
        (self.root / ".git").mkdir()
        self.write(s.CURSORS, {name: {"file32": name} for name in ("a.png", "b.png", "c.png")})
        first, same, changed = ["assets/ui/cursors/" + name for name in ("a.png", "b.png", "c.png")]
        for key in [first, same, changed]:
            self.ship(key, b"a\nb\xff")
        # The staged copy, not a similarly named file in the original tree, is authoritative.
        self.files[changed] = self.write("scratch/c.png", b"a\nb!")
        with patch.object(s.subprocess, "run") as git:
            def replies(*args, **kwargs):
                queries = kwargs["input"].splitlines()
                self.assertEqual(len(queries), 3)
                self.assertEqual(kwargs["env"]["GIT_NO_LAZY_FETCH"], "1")
                raw = queries[0] + b" missing\n" + (b"d"*40 + b" blob 4\na\nb\xff\n") * 2
                return s.subprocess.CompletedProcess([], 0, stdout=raw)
            git.side_effect = replies
            rows = self.rows()
            git.assert_called_once()
            self.assertEqual(rows[same]["source"], [s.ASSETS+"ui/cursors/b.png", "git:blob:"+"d"*40])
            self.assertEqual(rows[same]["status"], "runtime_only")
            self.assertEqual(rows[same]["record"], s.CURSORS)
            self.assertNotIn("git:blob:", str([rows[first], rows[changed]]))
            git.side_effect = FileNotFoundError()
            self.assertNotIn("git:blob:", str(self.rows()))

    def test_score_needs_the_right_take_loop_points_and_credits(self):
        name = "east_asia/battle_1.ogg"
        key = "assets/audio/music/" + name
        cue = {"id": "east_asia.battle.1", "file": "music/" + name,
               "loopEndSample": 3500000, "lufs": -18}
        take = dict(cue, sha256=hashlib.sha256(b"performance").hexdigest())
        self.write(s.TAKES, {"tracks": {name: take}})
        self.write(s.CUES, {"cues": [cue]})
        self.write("tools/audio-gen/music.py")
        self.write("packages/client/src/audio/civ-motifs.ts")
        for part in ("east_asia", "pit", "struck", "press"):
            self.write(s.SCORES + part + ".py")
        master = self.ship(key, b"performance")
        self.assertEqual(self.rows()[key]["status"], "incomplete")
        notice = "assets/audio/music/STANDARDS.txt"
        self.ship(notice)
        self.assertEqual(self.rows()[key]["status"], "source_record")
        self.assertEqual(self.rows()[notice]["status"], "notice_record")
        self.assertIn(s.SCORES + "east_asia.py", self.rows()[key]["source"])
        self.write(s.CUES, {"cues": [dict(cue, loopEndSample=200)]})
        self.assertEqual(self.rows()[key]["status"], "incomplete")
        self.write(s.CUES, {"cues": [cue]})
        master.write_bytes(b"replaced")
        self.assertEqual(self.rows()[key]["status"], "incomplete")

    def test_replacement_music_is_not_attributed_to_a_historical_batch(self):
        name = "shared/menu_1.ogg"
        self.write(s.CUES, {"cues": [{"file": "music/" + name}]})
        self.write("docs/ASSET_PIPELINE.md")
        key = "assets/audio/music/" + name
        master = self.ship(key, b"first version")
        with patch.dict(s.MUSIC, {name: hashlib.sha256(b"first version").hexdigest()}):
            self.assertEqual(self.rows()[key]["status"], "source_record")
            master.write_bytes(b"new version")
            changed = self.rows()[key]
            self.assertEqual(changed["status"], "runtime_only")
            self.assertEqual(changed["record"], s.CUES)

    def test_font_recipe_and_native_lock_are_not_packaged_license_notices(self):
        self.ship("ui/fonts/empire-serif.woff2", original=s.GEN + "interface/fonts/empire-serif.woff2")
        self.write("tools/font-subset/subset_display_font.py")
        self.ship("empire-client.exe")
        for file in ("crates/empire-client/src/main.rs", "crates/empire-client/Cargo.toml",
                     s.PACKAGE + "build.ps1", "Cargo.lock"):
            self.write(file)
        rows = self.rows()
        self.assertEqual(rows["ui/fonts/empire-serif.woff2"]["status"], "source_record")
        self.assertEqual(rows["empire-client.exe"]["status"], "build_record")

    def test_shipped_font_notice_must_match_its_source(self):
        self.ship(s.FONT, original=s.GEN + "interface/fonts/empire-serif.woff2")
        self.write("tools/font-subset/subset_display_font.py")
        notice = b"Noto Serif SC\nSIL OPEN FONT LICENSE"
        self.write(s.GEN + "interface/fonts/NotoSerifSC-OFL.txt", notice)
        shipped = self.ship(s.FONT_NOTICE, notice)
        rows = self.rows()
        self.assertEqual({r["status"] for r in rows.values()}, {"notice_record"})
        self.assertEqual(rows[s.FONT]["record"], s.GEN + "interface/fonts/NotoSerifSC-OFL.txt")
        shipped.write_bytes(notice + b"\nnot the same")
        self.assertEqual({r["status"] for r in self.rows().values()}, {"incomplete"})

    def test_relay_staged_licenses_and_missing_license_no_public_endpoint(self):
        self.write(s.PACKAGE + "relay.mjs")
        module = "@node-datachannel/win32-x64-msvc"
        self.write(s.PACKAGE + "relay-runtime.json", {module: ["addon.node", "package.json"],
                                                     "node-datachannel": ["LICENSE"]})
        self.write("pnpm-lock.yaml")
        folder = f"relay/node_modules/{module}/"
        addon = folder + "addon.node"
        self.ship(addon)
        self.ship(folder + "package.json", {"name": module, "version": "1.0.0"})
        self.ship(s.NOTICES)
        self.ship("relay/public.txt", b"do_not_copy_this_value")
        self.assertEqual(self.rows()[addon]["status"], "incomplete")
        self.ship("relay/node_modules/node-datachannel/LICENSE")
        rows = self.rows()
        self.assertEqual(rows[addon]["status"], "notice_record")
        self.assertEqual(rows[addon]["record"], "relay/node_modules/node-datachannel/LICENSE")
        self.assertNotIn("do_not_copy_this_value", str(rows))

    def test_unknown_and_missing_entries_remain_in_the_index(self):
        self.ship("extra/unknown.xyz")
        self.files["extra/not-read.bin"] = self.root / "nonexistent"
        self.ship("assets/audio/voices/new.ogg")
        self.write(s.EVENTS, b"invalid")
        rows = self.rows()
        self.assertEqual(rows["extra/unknown.xyz"]["status"], "unmapped")
        self.assertEqual(rows["extra/not-read.bin"]["status"], "incomplete")
        self.assertEqual(rows["assets/audio/voices/new.ogg"]["status"], "incomplete")
        self.assertEqual(self.rows(), rows)

    def test_no_absolute_or_traversal_names(self):
        for name in ("C:/user/foo", "../a", "/tmp/user", "assets/../secret", r"assets\foo"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                s.source_index(self.root, {name: self.root})


if __name__ == "__main__":
    unittest.main()
