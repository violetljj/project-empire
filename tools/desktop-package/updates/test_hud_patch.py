"""Tiny synthetic base; no signing, real game, CNB, source checkout inputs or published ZIP."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile

import hud_patch as hud
from catalog import build_group, groups, index
import release_support as support


class HudPatch(unittest.TestCase):
    def setUp(self):
        work = hud.TOOLS.parent / "tmp/cnb-updates/_scratch"
        work.mkdir(parents=True, exist_ok=True)
        tmp = TemporaryDirectory(dir=work, prefix="hud-unit-")
        self.addCleanup(tmp.cleanup)
        self.root = root = Path(tmp.name)
        self.base, self.out = root / "old.zip", root / "new.zip"
        self.overlay = root / "增量"
        self.overlay.mkdir()
        self.assets = {name: b"asset" for name in support.BOOT}
        self.assets.update({
            "empire-client.exe": b"v1-binary", "relay/node.exe": b"v1-node",
            "hud/index.html": b'<script src="hud.js"></script>',
            "hud/lobby.html": b'<link href="./lobby.css"><script src="lobby.js"></script>',
            "hud/lobby.js": b"const base = 0;", "hud/hud.js": b"/* field */",
            "hud/lobby.css": b"/* original */",
        })
        build = root / "plain"
        for name, raw in self.assets.items():
            p = build / name
            p.parent.mkdir(exist_ok=True, parents=True)
            p.write_bytes(raw)
        files = {name: build / name for name in self.assets}
        refs = {name: {"record": None, "source": "fixture/input", "status": "runtime_only"}
                for name in files}
        info = {"version": "0.1.0", "profile": "universal", "target": "windows-x86_64", "dirty": True,
                "dirtyFiles": 12, "sourceFiles": 321, "revision": "1" * 40, "sourceSha256": "2" * 64,
                "assetCheckout": {"dirty": False, "revision": "3" * 40}}
        members, _ = support.emit(build, files, info, refs)
        self.master = {name: path.read_bytes() for name, path in members.items()}
        self.write_source()
        self.add("lobby.js", 'import "./friends.js";')
        self.add("friends.js", 'export async function open() { return import("./contacts.js"); }')
        self.add("contacts.js", "export const name = '好友';")
        self.add("lobby.css", '@import "friends.css";')
        self.add("friends.css", 'div { background:url("https://ui.empire/fonts/empire-serif.woff2"); }')

    def add(self, name, text):
        (self.overlay / name).write_text(text, encoding="utf-8")

    def write_source(self, extra=None):
        with ZipFile(self.base, "w") as z:
            for name, raw in {**self.master, **(extra or {})}.items():
                method = ZIP_DEFLATED if name.endswith((".exe", ".js", ".json")) else ZIP_STORED
                z.writestr(name, raw, compress_type=method)

    def run_patch(self, version="0.1.1"):
        hud.patch(self.base, self.out, version, self.overlay)

    def stable_groups(self, path):
        blobs = self.root / path.stem
        blobs.mkdir()
        seen = {}
        with ZipFile(path) as source:
            members, rows = index(source)
            for items in groups(members):
                pack = build_group(source, items, rows, blobs)
                for file in pack["files"]:
                    seen[file["path"]] = pack["sha256"]
        return seen

    def test_patched_bytes_identity_and_reuse(self):
        before = self.base.read_bytes()
        self.run_patch()
        self.assertEqual(self.base.read_bytes(), before)
        with ZipFile(self.out) as actual, ZipFile(self.base) as old:
            _, rows = hud.validated_index(actual)
            old_meta = hud.decode(old.read(hud.VERSION))
            new_meta = hud.decode(actual.read(hud.VERSION))
            for k in ("revision", "dirty", "dirtyFiles", "sourceSha256", "sourceFiles",
                      "executableSha256", "assetCheckout"):
                self.assertEqual(old_meta[k], new_meta[k])
            self.assertEqual(new_meta["hudPatch"]["basePayloadSha256"], old_meta["payloadSha256"])
            self.assertEqual(new_meta["version"], "0.1.1")
            self.assertIn("0.1.1", actual.read(hud.README).decode("utf-8-sig").splitlines()[0])
            for name in old.namelist():
                self.assertEqual(old.getinfo(name).compress_type, actual.getinfo(name).compress_type)
            for name, row in rows.items():
                raw = actual.read(name)
                self.assertEqual(hud.digest(raw), row["sha256"])
                if name.startswith("hud/"):
                    self.assertEqual(len(raw), new_meta["startup"][name])
            for f in self.overlay.iterdir():
                path = "hud/" + f.name
                self.assertEqual(rows[path]["record"], hud.RECORD)
                self.assertEqual(actual.read(path), f.read_bytes())
        prior, after = self.stable_groups(self.base), self.stable_groups(self.out)
        for name in ("empire-client.exe", "relay/node.exe", *support.BOOT):
            self.assertEqual(prior[name], after[name])
        with self.assertRaises(FileExistsError):
            self.run_patch()

    def test_bad_base_does_not_commit_even_replaced_member(self):
        for name in ("empire-client.exe", "hud/lobby.js"):
            self.write_source({name: b"x" * len(self.master[name])})
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, "SHA-256"):
                self.run_patch()
            self.assertFalse(self.out.exists())
        self.write_source({"HUD/Lobby.js": b"alias"})
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            self.run_patch()
        self.write_source({hud.LIST: self.master[hud.LIST] + b" "})
        with self.assertRaisesRegex(ValueError, "digest"):
            self.run_patch()
        self.assertFalse(self.out.exists())

    def test_orphan_comments_and_missing_references(self):
        self.add("lobby.js", '// import "./friends.js";')
        with self.assertRaisesRegex(ValueError, "Unreferenced"):
            self.run_patch()
        self.add("lobby.js", 'import "./freinds.js";')
        with self.assertRaisesRegex(ValueError, "Missing HUD dependency"):
            self.run_patch()
        self.assertFalse(self.out.exists())

    def test_bad_overlay_or_version(self):
        with self.assertRaisesRegex(ValueError, "newer"):
            self.run_patch("0.1.0")
        self.add("HUD.js", "/* ambiguous */")
        with self.assertRaisesRegex(ValueError, "Case mismatch"):
            self.run_patch()
        self.add("foo.cmd", "not a HUD file")
        with self.assertRaisesRegex(ValueError, "flat"):
            self.run_patch()
        (self.overlay / "a.js").mkdir()
        with self.assertRaisesRegex(ValueError, "flat"):
            self.run_patch()
        self.assertFalse(self.out.exists())


if __name__ == "__main__":
    unittest.main()
