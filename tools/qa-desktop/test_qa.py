"""Fast QA regressions with synthetic frames. No game, foreground input or GPU."""
from contextlib import redirect_stderr, redirect_stdout
import io
import json
import os
from pathlib import Path
import runpy
import struct
import sys
import tempfile
import time
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import case
import provenance
from selection import OUT, selection

sys.path.insert(0, str(case.PROBE))
from evidence import diagnose
from frames import Frame, difference
from runtime import launch_environment, stage

PROBE_CLI = runpy.run_path(str(case.PROBE / "__main__.py"))
QA_CLI = runpy.run_path(str(case.HERE / "__main__.py"))


def frame(first, middle, last):
    row = b"".join(bytes([v, v, v, 255]) * 42 for v in (first, middle, last))
    return Frame(126, 91, row * 91)


def sandbox():
    OUT.mkdir(exist_ok=True)
    return tempfile.TemporaryDirectory(dir=OUT, prefix=".qa-test-")


@unittest.skipUnless(sys.platform == "win32", "Win32 probe")
class CaptureCommands(unittest.TestCase):
    def test_gpu_debug_is_a_child_default_even_after_sdk_isolation(self):
        args = SimpleNamespace(env=[], size=None, scale=None, backend="vulkan")
        with patch.dict(os.environ, {"SYSTEMROOT": "system"}, clear=True):
            self.assertEqual(launch_environment(args)["WGPU_DEBUG"], "0")
            self.assertNotIn("WGPU_DEBUG", os.environ)
            os.environ.update(WGPU_DEBUG="1", VK_LAYER_PATH="sdk")
            self.assertEqual(launch_environment(args)["WGPU_DEBUG"], "1")
            args.clean_sdk = True
            clean = launch_environment(args)
            self.assertEqual((clean["WGPU_DEBUG"], clean["WGPU_BACKEND"]), ("0", "vulkan"))
            self.assertNotIn("VK_LAYER_PATH", clean)
            args.env = ["WGPU_DEBUG=1"]
            self.assertEqual(launch_environment(args)["WGPU_DEBUG"], "1")
            args.env = ["wgpu_debug=0"]
            args.clean_sdk = False
            self.assertEqual(launch_environment(args)["WGPU_DEBUG"], "0")
            self.assertEqual(os.environ["WGPU_DEBUG"], "1")

    def test_capture_worker_binds_one_run_and_closes_after_reply(self):
        run = "1a" * 16
        commands = [["launch"], ["--run", "b1" * 16, "close"], ["shot", "A"], ["stable", "--frames", "6"],
                    ["resize", "1920x1080"], ["close"], ["shot", "after"]]
        response = io.StringIO()
        worker = PROBE_CLI["control"]
        execute = Mock(return_value={"run": run})
        with patch.dict(worker.__globals__, execute=execute), redirect_stdout(response):
            worker(run, map(json.dumps, commands))
        replies = list(map(json.loads, response.getvalue().splitlines()))
        self.assertEqual([r["ok"] for r in replies], [False, False, True, True, True, True])
        self.assertEqual([(a.args[0].run, a.args[0].command) for a in execute.call_args_list],
                         [(run, k) for k in ("shot", "stable", "resize", "close")])
        self.assertEqual(execute.call_args_list[1].args[0].count, 6)
        with self.assertRaises(ValueError):
            worker(None, [])

    def test_worker_disappearing_during_shutdown_still_reaps_handles(self):
        capture = case.CaptureProcess()
        reader = capture.reader = Mock()
        worker = capture.proc = Mock()
        worker.stdin.close.side_effect = BrokenPipeError()
        worker.wait.side_effect = [case.subprocess.TimeoutExpired([], 1), 0]
        capture.stop()
        capture.stop()
        worker.kill.assert_called_once_with()
        worker.stdout.close.assert_called_once_with()
        reader.shutdown.assert_called_once_with(wait=True)
        self.assertIsNone(capture.proc)


@unittest.skipUnless(sys.platform == "win32", "Win32 probe")
class KeyMessages(unittest.TestCase):
    def test_navigation_keys_stay_distinct_from_keypad(self):
        import win32
        # MapVirtualKeyW can omit E0. Send neither key presses nor releases
        # to a real window, and check that the two messages agree.
        cases = (("DELETE", 0x53), ("INSERT", 0x52), ("HOME", 0x47), ("END", 0x4F),
                 ("LEFT", 0xE04B), ("PAGEUP", 0x49), ("CTRL", 0x1D), ("1", 0x02))
        for name, scan in cases:
            with self.subTest(key=name), patch.object(win32, "_scan_code", return_value=scan), \
                    patch.object(win32, "_message") as post:
                win32.key(42, name, hold_ms=0)
                flags = 1 | ((scan & 0xFF) << 16)
                if name not in ("CTRL", "1"):
                    flags |= 1 << 24
                self.assertEqual([c.args for c in post.call_args_list], [
                    (42, 0x0100, win32._KEYS[name], flags),
                    (42, 0x0101, win32._KEYS[name], flags | 0xC0000000),
                ])


class EvidenceTest(unittest.TestCase):
    def capture(self, frames, threshold):
        window = Mock()
        window.capture.side_effect = frames
        args = SimpleNamespace(command="stable", count=len(frames), every=0,
                               evidence_at=threshold, hit_regions=[[0, 0, 42, 91]])
        return PROBE_CLI["capture_series"](args, Path("scene"), 1, window)

    def test_worst_adjacent_pair_preserves_gate(self):
        frames = [frame(0, 0, 0), frame(1, 0, 0), frame(1, 6, 0), frame(1, 6, 2)]
        with patch.object(Frame, "save", autospec=True) as save:
            original = self.capture(frames, None)
            below = self.capture(frames, 6.01)
            save.assert_not_called()
            result = self.capture(frames, 6)
        self.assertEqual(original["diff"], below["diff"])
        self.assertEqual(original["diff"], result["diff"])
        self.assertEqual(result["max"], 6)
        evidence = result["evidence"]
        self.assertEqual(evidence["band"], "mid")
        self.assertEqual(evidence["pair"], [1, 2])
        self.assertEqual(evidence["captureMs"], result["capture_ms"][1:3])
        self.assertEqual([r["share"] for r in evidence["regions"]], [0, 1])
        self.assertEqual([r["gateShare"] for r in evidence["regions"]], [0, 1])
        self.assertEqual(evidence["hotspots"][0]["bounds"], [0, 0, 112, 91])
        self.assertEqual(save.call_count, 3)
        for i, key in enumerate(("before", "after", "heatmap")):
            image, path = save.call_args_list[i].args
            self.assertEqual(str(path), evidence[key])
            if i < 2:
                self.assertIs(image, frames[i + 1])
            else:
                self.assertEqual((image.width, image.height), (126, 91))

    def test_hue_only_delta_is_diagnostic_not_a_new_gate(self):
        a = Frame(126, 91, bytes([0, 1, 0, 255]) * (126 * 91))
        b = Frame(126, 91, bytes([0, 0, 1, 255]) * (126 * 91))
        self.assertEqual(max(difference(a, b).values()), 0)
        _, summary = diagnose(a, b, [])
        stats, = summary["regions"]
        self.assertEqual(stats["name"], "unknown")
        self.assertEqual(stats["changed"], stats["samples"])
        self.assertEqual(stats["share"], 1)

    def test_hud_delta_visible_but_outside_gate(self):
        a = frame(0, 0, 0)
        b = frame(0, 1, 0)
        n = 4 * b.width * 60
        b = Frame(b.width, b.height, bytes([255]) * n + b.bgra[n:])
        _, summary = diagnose(a, b, [[0, 0, b.width, 60]], "mid")
        hud, outside = summary["regions"]
        self.assertGreater(hud["share"], .99)
        self.assertEqual(hud["gateShare"], 0)
        self.assertEqual(outside["gateShare"], 1)

    def test_loading_gradient_is_not_a_battlefield(self):
        span = PROBE_CLI["centre_range"]
        self.assertLess(span(frame(25, 26, 28)), 12)
        self.assertGreater(span(frame(43, 89, 136)), 12)

    def test_permanently_empty_frame_fails_even_if_stable(self):
        log = Mock()
        log.read_text.return_value = (
            "EMPIRE_READY\nEMPIRE_FROZEN tick=20 checkpoint_hash=42\nEMPIRE_SCENARIO name=battle seed=1\n"
            "WebView2 HUD physical hit regions: [[0,0,1280,50]]\n")
        command = Mock(side_effect=[
            {"size": [1280, 720], "path": "empty.png", "centreRange": 1},
            {"diff": [{"left": 0, "mid": 0, "right": 0}]}])
        row = {"failures": []}
        with patch("case.time.sleep"), patch("case.fps_sample", return_value={"fps": 60}), \
                patch("case.shutil.copyfile"):
            case.check_viewport("battle", (1280, 720), log, command, Path("out"), 60, row, 0)
        self.assertEqual(row["failures"], ["no visible scene before capture deadline"])

    def test_capture_keeps_evidence_in_the_run(self):
        log = Mock()
        log.read_text.return_value = (
            "EMPIRE_READY\nEMPIRE_FROZEN tick=20 checkpoint_hash=42\nEMPIRE_SCENARIO name=battle seed=1\n"
            "WebView2 HUD physical hit regions: [[0,0,1280,50]]\n")
        command = Mock(side_effect=[
            {"size": [1280, 720], "path": "loading.png", "centreRange": 2},
            {"size": [1280, 720], "path": "shot.png", "centreRange": 103},
            {"diff": [{"left": 0, "mid": .3, "right": 0}],
             "evidence": {k: f"session/{k}.png" for k in ("before", "after", "heatmap")}}])
        row = {"failures": []}
        with patch("case.time.sleep"), patch("case.fps_sample", return_value={"fps": 60}), \
                patch("case.shutil.copyfile") as copy:
            case.check_viewport("battle", (1280, 720), log, command, Path("out"), 60, row, time.monotonic() + 5)
        self.assertEqual(row["emptyFrames"], 1)
        self.assertEqual(copy.call_count, 4)
        self.assertEqual(row["failures"], ["frame difference >= 0.3"])
        self.assertEqual(row["evidence"]["heatmap"], "battle-1280x720-heatmap.png")
        self.assertEqual(command.call_args.args[-1], "[[0,0,1280,50]]")


class SelectionTest(unittest.TestCase):
    def test_default_and_scoped_matrix(self):
        args, plan = selection([])
        self.assertEqual(args.scope, "full")
        self.assertEqual(sum(map(len, plan.values())), 10)
        args, plan = selection(["--scene", "battle", "--size", "1920x1080", "--plan"])
        self.assertEqual(args.scope, "focused")
        self.assertEqual(plan, {"battle": [(1920, 1080)]})

    def test_failed_retries_exact_pairs_only(self):
        previous = {"limits": {"minimumFps": 75}, "sessions": [
            {"scene": "town", "checks": [{"size": [1280, 720], "passed": False},
                                         {"size": [1920, 1080], "passed": True}]},
            {"scene": "fog", "checks": [{"size": [1920, 1080], "passed": False}]}]}
        with patch.object(Path, "read_text", return_value=json.dumps(previous)):
            args, plan = selection(["--failed"])
            self.assertEqual(args.min_fps, 75)
            self.assertEqual(plan, {"town": [(1280, 720)], "fog": [(1920, 1080)]})
            args, plan = selection(["--failed", "old.json", "--scene", "fog", "--min-fps", "65"])
            self.assertEqual(args.min_fps, 65)
            self.assertEqual(plan, {"fog": [(1920, 1080)]})
            self.assertEqual(selection(["--failed", "--scene", "battle", "--plan"])[1], {})
            with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                selection(["--failed", "--scene", "battle"])

    def test_bad_report_and_no_failures_abort(self):
        for previous in ({}, {"sessions": [{"scene": "town", "checks": [{}]}]},
                         {"sessions": [{"scene": "town", "checks": [{"size": [1280, 720], "passed": True}]}]}):
            with patch.object(Path, "read_text", return_value=json.dumps(previous)), \
                    redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                selection(["--failed"])

    def test_retry_at_large_size_resizes_before_capture(self):
        def probe(args, *rest):
            if args[0] == "launch":
                self.assertIn("EMPIRE_PROBE_INPUT=1", args[args.index("--env") + 1:])
                return {"run": "session", "log": "game.log", "hwnd": 1}
            calls.append(args[2:])

        calls = []
        with patch("case.probe", probe), patch("case.check_viewport") as check, \
                patch.object(Path, "is_file", return_value=False):
            case.run_scene("fog", Path("out"), {}, 60, [], time.monotonic() + 15, [(1920, 1080)])
        self.assertEqual(calls, [["resize", "1920x1080"], ["close"]])
        self.assertEqual(check.call_count, 1)

    @unittest.skipUnless(os.name == "nt", "Windows publication lock")
    def test_focused_alias_does_not_replace_full_or_retire_history(self):
        publish = QA_CLI["publish"]
        with sandbox() as work, redirect_stdout(io.StringIO()), \
                patch.dict(publish.__globals__, OUT=Path(work)):
            for identifier, scope in (("1", "full"), ("2", "focused"), ("3", "focused")):
                folder = Path(work) / (identifier * 32)
                folder.mkdir()
                report = {"scope": scope, "artifactsDirectory": folder.name,
                          "seconds": 1, "passed": True, "summary": {"passed": 1, "total": 1}}
                QA_CLI["write_json"](folder / "report.json", report)
                (folder / "overview.png").write_bytes(identifier.encode())
                publish(folder, report)
            self.assertEqual((Path(work) / "overview.png").read_bytes(), b"1")
            self.assertEqual((Path(work) / "focused.png").read_bytes(), b"3")
            self.assertEqual(json.loads((Path(work) / "report.json").read_text())["scope"], "full")
            self.assertTrue((Path(work) / ("1" * 32) / "report.json").is_file())
            self.assertTrue((Path(work) / ("2" * 32) / "report.json").is_file())

    @unittest.skipUnless(os.name == "nt", "PowerShell 7 and System.Drawing")
    def test_single_viewport_montage(self):
        with sandbox() as work:
            path = Path(work) / "report.json"
            report = {"scope": "focused", "freezeAt": 20, "summary": {"passed": 0, "total": 1},
                      "limits": {"minimumFps": 60, "maximumDifferenceExclusive": .3},
                      "sessions": [{"scene": "battle", "checks": [
                          {"size": [1920, 1080], "passed": False, "failures": ["capture unavailable"]}]}]}
            QA_CLI["write_json"](path, report)
            QA_CLI["montage"](path, report)
            self.assertNotIn("montageError", report)
            header = (Path(work) / "overview.png").read_bytes()[:24]
            self.assertEqual(struct.unpack(">II", header[16:]), (724, 601))


class ProvenanceTest(unittest.TestCase):
    def test_allocator_patch_changes_the_build_digest_without_a_registry_checksum(self):
        with sandbox() as work:
            root = Path(work)
            for name in (*provenance.INPUTS, "crates/empire-client/Cargo.toml"):
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.touch()
            (root / "Cargo.toml").write_bytes(b"# before third_party/offset-allocator\n")
            original = provenance.sources(root)
            allocator = root / "third_party/offset-allocator"
            (root / "Cargo.toml").write_text(
                '[patch.crates-io]\noffset-allocator = { path = "third_party/offset-allocator" }\n')
            with self.assertRaises(FileNotFoundError):
                provenance.sources(root)
            (allocator / "src").mkdir(parents=True)
            names = ("Cargo.toml", "README.md", "src/lib.rs", "src/ext.rs", "src/small_float.rs")
            for name in names:
                (allocator / name).write_bytes(b"1")
            patched = provenance.sources(root)
            self.assertEqual(patched["sourceFiles"], original["sourceFiles"] + len(names))
            (allocator / "src/tests.rs").touch()
            (allocator / "LICENSE-MIT").touch()  # shipped separately, not compiled
            self.assertEqual(provenance.sources(root), patched)
            for name in ("README.md", "src/lib.rs"):
                path = allocator / name
                info = path.stat()
                path.write_bytes(b"2")
                os.utime(path, ns=(info.st_atime_ns, info.st_mtime_ns))
                self.assertNotEqual(provenance.sources(root)["sourceSha256"], patched["sourceSha256"])
                path.write_bytes(b"1")

    def test_launch_script_not_embedded_but_lobby_script_is(self):
        with sandbox() as work:
            root = Path(work)
            host = root / "crates/empire-client/src/host"
            host.mkdir(parents=True)
            for name in ("launch.mjs", "lobby.ps1", "mod.rs", "tests.rs"):
                (host / name).touch()
            inputs = set(provenance.source_inputs(root))
            self.assertIn(host / "lobby.ps1", inputs)
            self.assertIn(host / "mod.rs", inputs)
            self.assertIn(root / "packages/data/src/packs/desktop/hearthford/field.json", inputs)
            self.assertIn(root / "packages/data/src/packs/desktop/hearthford/chapters.json", inputs)
            self.assertNotIn(host / "tests.rs", inputs)
            self.assertNotIn(host / "launch.mjs", inputs)

    def test_relink_during_snapshot_aborts_before_launch(self):
        with sandbox() as work:
            root = Path(work)
            exe = root / "client.exe"
            exe.write_bytes(b"EMPIRE_READY EMPIRE_WINDOW_BACKGROUND")
            run = root / "run"
            run.mkdir()

            def relink(_):
                exe.write_bytes(b"other build")
                return []

            with patch.dict(os.environ, SystemRoot=work), patch("runtime.shutil.which", return_value=None), \
                    patch("runtime.remember_copy"), patch("runtime.imports", side_effect=relink), \
                    self.assertRaisesRegex(RuntimeError, "changed while staging"):
                stage(exe, run)

    def test_asset_inventory_skips_cache_but_hashes_hud_content(self):
        with sandbox() as work:
            root = Path(work)
            cache = root / "assets/.desktop-cache"
            cache.mkdir(parents=True)
            (root / provenance.UI).mkdir(parents=True)
            hud = root / provenance.HUD / "page.js"
            hud.parent.mkdir(parents=True)
            hud.write_bytes(b"1")
            before = provenance.assets(root, root)
            (cache / "bake.tmp").write_bytes(b"2")
            self.assertEqual(before, provenance.assets(root, root))
            stat = hud.stat()
            hud.write_bytes(b"2")
            os.utime(hud, ns=(stat.st_atime_ns, stat.st_mtime_ns))
            self.assertNotEqual(before["assetsSha256"], provenance.assets(root, root)["assetsSha256"])

    def test_changed_or_unavailable_inputs_are_not_a_current_stamp(self):
        before = {"sourceSha256": "a", "assetsSha256": "b", "notes": [], "freshness": "not-newer", "commit": "c"}
        after = {**before, "elapsedMs": 10, "assetsSha256": None}
        provenance.reconcile(before, after)
        self.assertEqual(before["freshness"], "unknown")
        after["sourceSha256"] = "new"
        provenance.reconcile(before, after)
        self.assertEqual(before["freshness"], "changed")
        self.assertEqual(before["end"]["sourceSha256"], "new")


if __name__ == "__main__":
    unittest.main()
