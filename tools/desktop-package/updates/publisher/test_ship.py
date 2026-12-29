"""Only synthetic packages, a fake source origin and an in-memory CNB registry."""
from contextlib import redirect_stderr
from io import StringIO
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from catalog import EXE, INVENTORY
from registry import push
import ship
from test_publisher import OfflineCNB, PublisherFixture

BASE, TIP, OTHER = "a" * 40, "b" * 40, "c" * 40
FULL = {"revision": TIP, "dirty": False, "version": "0.1.0",
        "assetCheckout": {"revision": TIP, "dirty": False}}


class PairTests(PublisherFixture):
    def setUp(self):
        super().setUp()
        self.enterContext(redirect_stderr(StringIO()))
        self.service = OfflineCNB()
        self.enterContext(patch("ship.requests.Session", return_value=self.service))
        self.enterContext(patch("ship.git_token", return_value="test"))
        self.enterContext(patch("ship.git", side_effect=self.git))
        self.args = SimpleNamespace(base=BASE, commit=TIP, input=self.folder, cnb_checkout=self.folder,
                                    repo=self.service.repo, unchanged=False)
        self.local, self.remote = TIP, BASE
        self.dirty = b""
        self.changes = ["crates/empire-sim/src/lib.rs"]
        self.pushed = []
        self.refuse = False

    def git(self, op, *args):
        if op == "remote":
            return b"https://github.com/owner/project-empire.git\n"
        if op == "merge-base":
            self.assertEqual(args, ("--is-ancestor", BASE, TIP))
            return b""
        if op == "ls-remote":
            self.assertEqual(args[-2:], ("origin", ship.MAIN))
            return f"{self.remote}\t{ship.MAIN}\n".encode()
        if op == "symbolic-ref":
            return (ship.MAIN + "\n").encode()
        if op == "rev-parse":
            return self.local.encode()
        if op == "diff":
            self.assertIn("--no-renames", args)
            self.assertEqual(args[-3:], (BASE, TIP, "--"))
            return ("\0".join(self.changes) + "\0").encode()
        if op == "--no-optional-locks":
            return self.dirty
        if op == "show":
            self.assertEqual(args, (f"{TIP}:{ship.HUD}index.html",))
            return b"new\n"
        if op == "push":
            self.assertEqual(args, ("--no-follow-tags", "--recurse-submodules=no", "origin", f"{TIP}:{ship.MAIN}"))
            if self.refuse:
                raise RuntimeError("git push rejected")
            self.pushed.append(self.remote)
            self.remote = TIP
            return b""
        self.fail(f"Unexpected git command {op}")

    def stage_previous(self, dest="prior"):
        initial = self.build(dest=dest)
        push(initial, self.service.repo, self.public, "test")
        self.service.writes.clear()
        return initial

    def run_ship(self):
        ship.paired(self.args, self.public, ship.Registry(self.service, self.service.repo), self.service)

    def test_documents_recheck_both_tags_without_creating_a_player_update(self):
        self.stage_previous(dest="channel")
        self.args.unchanged = True
        self.changes = ["AGENTS.md", "docs/DEV_TOOLKIT.md", ship.UPDATES + "publisher/ship.py"]
        with patch("ship.git_token", side_effect=AssertionError("no credentials for unchanged")):
            self.run_ship()
            self.run_ship()
        self.assertEqual(self.pushed, [BASE])
        self.assertEqual(self.service.writes, [])

    def test_no_old_package_for_game_changes_or_moving_branch(self):
        self.stage_previous(dest="channel")
        self.args.unchanged = True
        for path in ["crates/empire-client/src/main.rs", "packages/data/new.json", ship.UPDATES + "client/Program.cs"]:
            self.changes = [path]
            with self.assertRaisesRegex(ValueError, "prepare a new"):
                self.run_ship()
        self.args.unchanged = False
        with self.assertRaisesRegex(ValueError, "new signed version"):
            self.run_ship()
        self.args.unchanged = True
        self.changes = ["AGENTS.md"]
        self.local = OTHER
        with self.assertRaisesRegex(ValueError, "Local main"):
            self.run_ship()
        self.local, self.remote = TIP, OTHER
        with self.assertRaisesRegex(ValueError, "origin/main"):
            self.run_ship()
        self.remote = BASE
        self.service.entries.pop("manifests/v1")
        with self.assertRaisesRegex(RuntimeError, "same anonymous"):
            self.run_ship()
        self.assertEqual(self.pushed, [])
        self.assertEqual(self.service.writes, [])

    def test_bad_revision_and_modified_local_blobs_fail_before_remote_writes(self):
        channel = self.build(dest="channel", metadata={**FULL, "revision": OTHER})
        with self.assertRaisesRegex(ValueError, "reviewed commit"):
            self.run_ship()
        digest = self.catalog(channel)["packs"][0]["sha256"]
        (channel / "blobs/sha256" / digest).write_bytes(b"broken")
        with self.assertRaisesRegex(ValueError, "Modified local blob"):
            self.run_ship()
        self.assertEqual(self.pushed, [])
        self.assertEqual(self.service.writes, [])

    def test_stage_git_failure_then_stable_failure_then_exact_retry(self):
        self.stage_previous()
        self.files[EXE] = b"second"
        self.build(serial=2, dest="channel", metadata=FULL)
        self.refuse = True
        with self.assertRaisesRegex(RuntimeError, "git push"):
            self.run_ship()
        self.assertEqual(self.service.writes[-1], "manifests/v2")
        self.assertEqual(self.remote, BASE)
        self.refuse = False
        with patch.object(ship.Registry, "tag", side_effect=RuntimeError("promotion failed")):
            with self.assertRaisesRegex(RuntimeError, "promotion"):
                self.run_ship()
        self.assertEqual(self.remote, TIP)
        self.service.writes.clear()
        self.run_ship()
        self.run_ship()
        self.assertEqual(self.service.writes, ["manifests/stable"])
        self.assertEqual(self.pushed, [BASE])

    def test_only_exact_hud_patch_from_current_stable(self):
        before = ship.files(self.catalog(self.stage_previous()))
        self.files["hud/index.html"] = b"new\r\n"
        self.build(serial=2, dest="channel", metadata={
            "hudPatch": {"files": ["hud/index.html"], "basePayloadSha256": before[INVENTORY][1]}})
        with self.assertRaisesRegex(ValueError, "HUD-only patch"):
            self.run_ship()
        self.changes = [ship.HUD + "lobby.html"]
        with self.assertRaisesRegex(ValueError, "exact reviewed HUD"):
            self.run_ship()
        self.changes = [ship.HUD + "index.html"]
        self.run_ship()
        self.run_ship()
        self.assertEqual(self.pushed, [BASE])
        self.assertEqual(self.service.writes[-1], "manifests/stable")

    def test_anonymous_failure_does_not_push_main_or_promote(self):
        self.build(dest="channel", metadata=FULL)
        self.service.public = False
        with self.assertRaisesRegex(RuntimeError, "403"):
            self.run_ship()
        self.assertEqual(self.pushed, [])
        self.assertNotIn("manifests/stable", self.service.writes)

    def test_dirty_docs_do_not_hide_changes_in_the_reviewed_source_or_assets(self):
        meta = {**FULL, "dirty": True, "sourceSha256": "1" * 64}
        self.build(dest="channel", metadata=meta)
        self.dirty = b" M crates/empire-client/src/main.rs\0"
        with self.assertRaisesRegex(ValueError, "Unreviewed"):
            self.run_ship()
        self.dirty = b" M AGENTS.md\0?? docs/wip.md\0"
        source = {"sourceSha256": "2" * 64}
        mocks = {"provenance": SimpleNamespace(sources=lambda root: source),
                 "package": SimpleNamespace(TREES={"hud": "hud"})}
        with patch.dict("sys.modules", mocks), patch.object(ship, "ROOT", self.folder):
            with self.assertRaisesRegex(ValueError, "Compiled inputs"):
                self.run_ship()
            source.update(sourceSha256=meta["sourceSha256"])
            (self.folder / "hud").mkdir()
            page = self.folder / "hud/index.html"
            (self.folder / "hud/empty").write_bytes(b"")
            page.write_bytes(b"corrupt")
            with self.assertRaisesRegex(ValueError, "Runtime assets"):
                self.run_ship()
            self.assertEqual(self.service.writes, [])
            page.write_bytes(self.files["hud/index.html"])
            self.run_ship()
        self.assertEqual(self.pushed, [BASE])


if __name__ == "__main__":
    unittest.main()
