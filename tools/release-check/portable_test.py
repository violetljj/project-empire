"""No real GPU, executable or user profile is touched."""
from io import BytesIO
import os
from pathlib import Path
import unittest
from unittest.mock import Mock, patch
from zipfile import ZipFile, ZipInfo

import portable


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

    def test_profile(self):
        profile = Path("scratch/profile").resolve()
        with patch.dict(os.environ, APPDATA="user", EMPIRE_SAVE_FILE="user", NODE_OPTIONS="--require=local",
                        BEVY_ASSET_ROOT="checkout", WEBVIEW2_USER_DATA_FOLDER="user",
                        CARGO_MANIFEST_DIR="checkout", SYSTEMROOT="system"):
            env = portable.environment(profile)
        for name in ("APPDATA", "LOCALAPPDATA", "TEMP", "EMPIRE_WEBVIEW2_DATA_DIR", "USERPROFILE"):
            self.assertTrue(Path(env[name]).is_relative_to(profile))
        for key in ("BEVY_ASSET_ROOT", "CARGO_MANIFEST_DIR", "EMPIRE_SAVE_FILE", "WEBVIEW2_USER_DATA_FOLDER", "NODE_OPTIONS"):
            self.assertNotIn(key, env)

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

    def test_close_checks_hwnd_owner(self):
        game, windows = Mock(pid=123), Mock()
        game.poll.return_value = None
        windows.find_window.return_value = 10
        windows.pid_of.return_value = 456
        portable.stop(game, windows)
        windows.close.assert_not_called()
        game.terminate.assert_called_once()


if __name__ == "__main__":
    unittest.main()
