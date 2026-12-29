"""No real GPU, executable or user profile is touched."""
from io import BytesIO
import hashlib
import json
import os
from pathlib import Path
import unittest
from unittest.mock import Mock, patch
from zipfile import ZipFile, ZipInfo
from tempfile import TemporaryDirectory

import portable
import release_support
import portable_game
import upgrade


class PortableTest(unittest.TestCase):
    def check_names(self, names):
        payload = BytesIO()
        with ZipFile(payload, "w") as archive:
            for name in names:
                archive.writestr(name, b"data")
        with patch.object(portable, "ZipFile", return_value=ZipFile(payload)):
            portable.prepare("zip", Path("nonexistent.zip"))

    def test_layout(self):
        self.check_names(portable.REQUIRED)
        linked = ZipInfo("new-name")
        linked.external_attr = 0o120777 << 16
        for name in ("../bad", "a/../b", "dir\\..\\x", "bad./x", "/abs", "Nul.txt",
                     "c:/assets", "a:b", "HUD/HUD.JS", linked):
            with self.subTest(name=name), self.assertRaises(ValueError):
                self.check_names([*portable.REQUIRED, name])
        for name in ["hud/index.html", *portable.RELAY_FILES]:
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, name):
                self.check_names(portable.REQUIRED - {name})

    def test_upgrade_slot_is_a_separate_copy_before_any_game_can_write(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            source = root / "旧局.empiresave"
            source.write_bytes(b"from-previous")
            name = "c" * 64 + ".empiresave"
            profile = root / "隔离 档案"
            with patch.object(upgrade, "facts", return_value=("same", 12)):
                with self.assertRaises(ValueError):
                    upgrade.copied_slot(profile, source, "../" + name)
                slot, key, digest = upgrade.copied_slot(profile, source, name)
                self.assertEqual((key, slot.read_bytes()), (("same", 12), b"from-previous"))
                slot.write_bytes(b"advanced")
                self.assertEqual(portable_game.fingerprint(source), digest)
                with self.assertRaises(FileExistsError):
                    upgrade.copied_slot(profile, source, name)
                self.assertEqual(slot.read_bytes(), b"advanced")

    def test_upgrade_checks_positions_resources_and_same_tick_not_only_hashes(self):
        actor = dict(id=73, owner_id=0, def_id="villager", x=13, y=15, hp=30)
        world = dict(tick=1437, game_over=None, players={0: {"resources": {"wood": 110}}},
                     entities={"slots": [actor]})
        engine = dict(config={"seed": 112, "map": {"name":"A"}}, world=world, state_hash=13, checkpoint=2)
        with patch.object(upgrade, "read_snapshot", return_value=({"simulationVersion":"legacy"}, {"engine":engine})):
            original, _ = upgrade.facts(b"")
            actor["x"] += 1
            self.assertNotEqual(upgrade.facts(b"")[0], original)
            actor["x"] -= 1
            world["players"][0] = {"resources":{"wood":120}}
            self.assertNotEqual(upgrade.facts(b"")[0], original)
        with patch.object(upgrade, "read_snapshot", return_value=None), self.assertRaises(ValueError):
            upgrade.facts(b"")

    def test_profile(self):
        profile = Path("scratch/profile").resolve()
        with patch.dict(os.environ, APPDATA="user", EMPIRE_SAVE_FILE="user", NODE_OPTIONS="--require=local",
                        BEVY_ASSET_ROOT="checkout", WEBVIEW2_USER_DATA_FOLDER="user",
                        CARGO_MANIFEST_DIR="checkout", SYSTEMROOT="system",
                        VULKAN_SDK="sdk", VK_ADD_LAYER_PATH="layer", WGPU_BACKEND="gl", WGPU_DEBUG="1"):
            env = portable.environment(profile)
        for name in ("APPDATA", "LOCALAPPDATA", "TEMP", "EMPIRE_WEBVIEW2_DATA_DIR", "USERPROFILE"):
            self.assertTrue(Path(env[name]).is_relative_to(profile))
        for key in ("BEVY_ASSET_ROOT", "CARGO_MANIFEST_DIR", "EMPIRE_SAVE_FILE", "WEBVIEW2_USER_DATA_FOLDER",
                    "NODE_OPTIONS", "WGPU_BACKEND", "VK_ADD_LAYER_PATH", "VULKAN_SDK"):
            self.assertNotIn(key, env)
        self.assertEqual(env["WGPU_DEBUG"], "0")
        self.assertEqual((env["EMPIRE_PORTABLE_SMOKE"], env["EMPIRE_WINDOW_BACKGROUND"]), ("1","1"))

    def test_release_signals_not_debug_ready(self):
        assets = Path("scratch/app/assets").resolve()
        lines = [f"Asset Server using {assets} as its base path.",
                 "Opening map on seed 1388 (2 seats)", "WebView2 HUD attached by DirectComposition",
                 "WebView2 HUD physical hit regions: [[0,0,10,10]]",
                 "EMPIRE_FROZEN tick=20 checkpoint_hash=42"]
        log = "\n".join(lines)
        self.assertEqual(portable.evidence(log, assets), "42")
        for line in lines:
            self.assertIsNone(portable.evidence(log.replace(line, "EMPIRE_READY"), assets))
        with self.assertRaises(RuntimeError):
            portable.evidence(log, Path("other-install").resolve())
        with self.assertRaises(RuntimeError):
            portable.evidence(log + "\nERROR asset missing", assets)

    def test_hud_alone_is_not_the_first_game_frame(self):
        # A detailed HUD over a clear framebuffer used to pass the color check.
        frame = Mock(width=360, height=240)
        gradient = bytes(v for x in range(360*240) for v in (x % 255, 80, 52, 255))
        frame.bgra = gradient[:360*50*4] + bytes(360*190*4)
        self.assertFalse(portable.field_visible(frame))
        frame.bgra = bytes((90, 86, 83, 255)) * (360*240)
        self.assertFalse(portable.field_visible(frame))
        # Terrain is not present when only the town and trees have arrived.
        frame.bgra = b"".join(gradient[i:i+4] if (i//4 % 360) < 160 else bytes((35, 28, 21, 255))
                              for i in range(0, len(gradient), 4))
        self.assertFalse(portable.field_visible(frame))
        frame.bgra = gradient
        self.assertTrue(portable.field_visible(frame))

    def test_close_checks_hwnd_owner(self):
        game, windows = Mock(pid=123), Mock()
        game.poll.return_value = None
        windows.find_window.return_value = 10
        windows.pid_of.return_value = 456
        portable.stop(game, windows)
        windows.close.assert_not_called()
        game.terminate.assert_called_once()

    def test_installed_clock_requires_a_real_time_label(self):
        self.assertEqual(portable_game.clock({}), -1)
        self.assertEqual(portable_game.clock({"clock":"加载中"}), -1)
        self.assertEqual(portable_game.clock({"clock":"24:55"}), 1495)

    def test_manifest_and_actual_bytes_are_checked_even_with_valid_zip_crcs(self):
        with TemporaryDirectory(prefix="portable-test-") as folder:
            root = Path(folder)
            fake = root/"fake"
            fake.write_bytes(b"data")
            names = portable.REQUIRED | {"hud/lobby.js"}
            paths, _ = release_support.emit(root,{name:fake for name in names},
                {"version":"1.2.3","profile":"universal","dirty":True,"revision":"a"*40,"sourceSha256":"b"*64},
                {name:{"status":"runtime_only","source":"repo/test","record":None} for name in names})
            files = {name:file.read_bytes() for name,file in paths.items()}

            def check(members, stage=None):
                data = BytesIO()
                with ZipFile(data,"w") as archive:
                    for name, blob in members.items():
                        archive.writestr(name, blob)
                with patch.object(portable,"ZipFile",return_value=ZipFile(data)):
                    portable.prepare("zip", root/"source.zip", stage)
            check(files)
            check(files, root)
            self.assertEqual((root/portable.FOLDER/"hud/hud.js").read_bytes(), b"data")
            with self.assertRaisesRegex(ValueError,"SHA-256"):
                check({**files,"hud/hud.js":b"edit"})
            with self.assertRaisesRegex(ValueError,"inventory"):
                check({**files,"unexpected.js":b"data"})
            with self.assertRaisesRegex(ValueError,"Incomplete portable"):
                check({name:b for name,b in files.items() if name!=release_support.LIST})
            with self.assertRaisesRegex(ValueError,"fingerprint"):
                check({**files, release_support.LIST:files[release_support.LIST]+b" "})
            index = json.loads(files[release_support.LIST])
            meta = json.loads(files[release_support.VERSION])
            for source in ("C:/private/name", "../file", "relay/absent", []):
                index["items"]["hud/index.html"]["source"] = source
                listing=release_support.encode(index)
                meta["payloadSha256"]=hashlib.sha256(listing).hexdigest()
                with self.subTest(source=source), self.assertRaisesRegex(ValueError,"source"):
                    check({**files,release_support.LIST:listing,release_support.VERSION:release_support.encode(meta)})

    def test_not_enough_room_stops_before_extraction(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            with ZipFile(root/"fake.zip","w") as z:
                for name in portable.REQUIRED:
                    z.writestr(name,b"data")
            with patch.object(portable.shutil,"disk_usage", return_value=Mock(free=0)):
                with self.assertRaisesRegex(OSError,"Insufficient space"):
                    portable.prepare("zip", root/"fake.zip", root)
            self.assertFalse((root/portable.FOLDER).exists())


if __name__ == "__main__":
    unittest.main()
