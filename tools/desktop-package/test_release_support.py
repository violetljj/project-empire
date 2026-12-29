"""Offline package tests: a tiny fake binary, never execute anything from the fixture."""
import json
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

import package
import release_support as release


class PortableKit(unittest.TestCase):
    def test_friends_pins_only_the_published_snapshot(self):
        from friend_config import MARKER, POLICY
        lobby = self.files["hud/lobby.html"]
        data = f'<meta content="{POLICY}{MARKER}'.encode()
        lobby.write_bytes(data)
        url = "wss://relay.example.com/mp/friends"
        for index, address in enumerate(("", url)):
            files = self.files.copy()
            with patch.dict("os.environ", EMPIRE_FRIENDS_URL=address):
                package.freeze_hud(files, self.root / f"snapshot{index}")
            frozen = files["hud/lobby.html"].read_bytes()
            self.assertEqual(frozen.count(url.encode()), 2 if address else 0)
            self.assertEqual(lobby.read_bytes(), data)
        for index, bad in enumerate((url + "?key=value", url.replace("wss:", "ws:"),
                                     url.replace("relay", "name@relay"), url + '" evil="')):
            with patch.dict("os.environ", EMPIRE_FRIENDS_URL=bad), self.assertRaises(ValueError):
                package.freeze_hud(self.files.copy(), self.root / f"invalid{index}")

    def test_webview_snapshot_survives_edits_but_rejects_torn_copy(self):
        original = self.files["hud/lobby.js"]
        before = original.read_bytes()
        frozen = self.files.copy()
        package.freeze_hud(frozen, self.root / "snapshot")
        original.write_bytes(b"next lobby")
        self.assertEqual(frozen["hud/lobby.js"].read_bytes(), before)
        self.assertEqual(frozen["empire-client.exe"], self.files["empire-client.exe"])
        copy = shutil.copyfileobj

        def changed(src, dst):
            copy(src, dst)
            if Path(src.name) == original:
                original.write_bytes(b"late update to lobby")

        with patch("package.shutil.copyfileobj", changed), self.assertRaisesRegex(ValueError, "HUD changed"):
            package.freeze_hud(self.files.copy(), self.root / "concurrent")

    def setUp(self):
        self.work = TemporaryDirectory(prefix="便携 包 ")
        self.addCleanup(self.work.cleanup)
        root = self.root = Path(self.work.name)
        self.package = root / "测试 版本"
        self.package.mkdir()
        names = {"empire-client.exe", "hud/index.html", "hud/hud.js", "hud/lobby.html", "hud/lobby.js", *release.BOOT}
        self.files = {}
        for name in names:
            path = self.package / name
            path.parent.mkdir(exist_ok=True, parents=True)
            path.write_bytes(name.encode("utf8"))
            self.files[name] = path
        self.refs = {name:{"source":"source/test","record":None,"status":"runtime_only"} for name in names}
        self.info = {"version":"1.0.0", "revision":"a"*40, "dirty":True, "profile":"universal"}

    def test_only_authored_music_notice_is_admitted_among_text_files(self):
        assets = self.root / "assets"
        directory = assets / "audio/music"
        directory.mkdir(parents=True, exist_ok=True)
        for name in ["STANDARDS.txt", "draft.txt", "cue.ogg"]:
            (directory / name).write_text("example", encoding="utf8")
        (assets / "STANDARDS.txt").write_text("wrong location", encoding="utf8")
        files = {}
        package.add_tree(files, assets, "assets", package.RUNTIME_TYPES)
        self.assertEqual(set(files), {package.SCORE_NOTES, "assets/audio/music/cue.ogg"})

    def test_font_notice_does_not_admit_unrelated_notes(self):
        fonts = self.root / "fonts"
        fonts.mkdir()
        for name in ("NotoSerifSC-OFL.txt", "notes.txt", "empire-serif.woff2"):
            (fonts / name).write_bytes(b"fixture")
        files = {}
        package.add_tree(files, fonts, "ui/fonts", package.WEB_TYPES)
        self.assertEqual(set(files), {package.FONT_NOTICE, "ui/fonts/empire-serif.woff2"})

    def build(self):
        members, stamps = release.emit(self.package, self.files,self.info,self.refs)
        self.assertEqual(set(members),set(self.files) | release.SUPPORT)
        path = self.package / release.CHECKER
        shutil.copyfile(members[release.CHECKER],path)
        return members, stamps

    def check(self, code, message):
        run = subprocess.run(["node",str(self.package / release.CHECKER)], cwd=self.root,
            capture_output=True, timeout=20)
        self.assertEqual(run.returncode,code, run.stdout+run.stderr)
        self.assertIn(message,(run.stdout+run.stderr).decode("utf8"))
        self.assertNotIn(str(self.package), (run.stdout+run.stderr).decode("utf8"))

    def test_version_manifest_and_cli_agree(self):
        files, stamps = self.build()
        self.check(0,"核对完毕")
        path = self.root/"包.zip"
        package.archive(path,files,expected=stamps)
        with ZipFile(path) as z:
            meta = json.loads(z.read(release.VERSION))
            self.assertEqual(meta["files"],len(files)-2)
            self.assertEqual(meta["startup"]["hud/lobby.js"],len("hud/lobby.js"))
            listed = json.loads(z.read(release.LIST))
            self.assertEqual(set(listed["items"]),set(files)-{release.LIST,release.VERSION})
            self.assertEqual(listed["counts"]["runtime_only"],len(self.files))
            self.assertNotIn(str(self.root),str(listed)+str(meta))
            self.assertIn("不等于发行许可",z.read(release.README).decode("utf8"))

    def test_removed_modified_or_appended_data_is_detected(self):
        self.build()
        self.files["hud/hud.js"].write_bytes(b"bad/hud.js")
        self.check(1,"内容有变化")
        self.files["hud/index.html"].unlink()
        self.check(1,"缺少、链接或不可访问")
        self.files["empire-client.exe"].write_bytes(b"short")
        self.check(1,"大小不符")
        with (self.package/release.LIST).open("ab") as stream:
            stream.write(b" ")
        self.check(2,"清单不完整")

    def test_source_race_and_disk_full_leave_previous_zip_intact(self):
        files, stamps = self.build()
        destination = self.root / "last-good.zip"
        original = b"known previous release"
        destination.write_bytes(original)
        self.files["hud/hud.js"].write_bytes(b"different now")
        with self.assertRaisesRegex(ValueError,"changed after recording"):
            package.archive(destination,files,expected=stamps)
        with patch.object(ZipFile,"write",side_effect=OSError(28,"disk full")):
            with self.assertRaises(OSError):
                package.archive(destination,files)
        self.assertEqual(destination.read_bytes(),original)
        self.assertEqual(list(self.root.glob("*.partial")),[])


if __name__=="__main__":
    unittest.main()
