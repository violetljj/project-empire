"""Run two signed releases through the actual Windows UI, CNG verifier, downloader and switch."""
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import monotonic, sleep

from build import BASE, WORK, build, compile_cs
from mock_feed import Feed, fixture


def catalog(layout):
    digest = json.loads((layout / "stable.json").read_bytes())["layers"][0]["digest"]
    return layout / "blobs/sha256" / digest.removeprefix("sha256:")


def active(root):
    return json.loads((root / "current.json").read_bytes())["active"]


def install_live(out, public, repo):
    """Exercise the same UI and controller without touching the user's profile or starting gameplay."""
    WORK.mkdir(parents=True, exist_ok=True)
    out.mkdir(exist_ok=False, parents=True)
    with TemporaryDirectory(prefix="readback-", dir=WORK) as work:
        launcher = Path(work) / "Readback.exe"
        build(launcher, public, repo, testing=True)
        before = monotonic()
        subprocess.run([launcher, "live-ui", out, out / "first.png"], check=True, timeout=3600)
        folder = out / "ProjectEmpire"
        game = folder / active(folder) / "game"
        print(f"Anonymous CNB installation in {monotonic() - before:.1f}s: {game}", flush=True)
        subprocess.run([game / "relay/node.exe", game / "support/check.cjs"], cwd=game, check=True)


def verify(live, review, repo, public):
    before = monotonic()
    WORK.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix="integration-", dir=WORK) as work:
        folder = Path(work)
        game = folder / "ProjectEmpire"
        pub = folder / "publisher.pub"
        private = folder / "test.dpapi"
        launcher = folder / "Preview.exe"
        exe = folder / "fixture.exe"
        compile_cs(exe, ["/target:winexe", BASE / "tests/Fixture.cs"])
        publish = [sys.executable, "-B", BASE / "publisher/publish.py"]
        subprocess.run([*publish, "init", "--key", private, "--public", pub], check=True)
        build(launcher, pub, repo, testing=True)
        layouts = []
        for v in (1, 2, 3):
            layouts.append(folder / f"published-{v}")
            source = folder / f"trial-{v}.zip"
            fixture(source, v, exe)
            subprocess.run([*publish, "pack", "--zip", source, "--key", private, "--out", layouts[-1],
                            "--version", f"0.1.{v}", "--serial", str(v),
                            "--notes", "新增风磨渡短局挑战，八分钟守住渡口。\n可在大厅邀请朋友，一起对战六国。"], check=True)
        shot = folder / "first.png"
        with Feed(layouts[0]) as feed:
            def run(op, *extra, reject=False):
                outcome = subprocess.run([launcher, op, folder, feed.origin, *extra],
                                         capture_output=True, timeout=70)
                if (outcome.returncode == 0) == reject:
                    raise AssertionError((op, outcome.stdout, outcome.stderr))
                return outcome.stdout.strip()

            run("ui", "first", shot)
            initial = active(game)
            assert (game / initial / "game/update.txt").read_bytes() == b"1"
            assert (game / initial / "game/快速开始.txt").is_file()
            first_bytes = sum(end - start + 1 for _, start, end in feed.ranges)
            assert first_bytes > 17 * 1024**2
            print("PASS: first install via actual Windows buttons", first_bytes)

            saved = folder / "profile/saves/quick.empiresave"
            saved.parent.mkdir()
            saved.write_bytes(b"my original save")
            feed.layout = layouts[1]
            feed.corrupt = True
            run("install", reject=True)
            assert active(game) == initial and not (game / "backups").exists()
            extra = game / ".downloads/保留.txt"
            extra.write_bytes(b"not a launcher download")
            feed.corrupt = False
            feed.ranges.clear()
            run("ui", "automatic", shot)
            second = active(game)
            assert second != initial and (game / second / "game/update.txt").read_bytes() == b"2"
            delta = sum(end - start + 1 for _, start, end in feed.ranges)
            assert 0 < delta < 100000 and saved.read_bytes() == b"my original save"
            assert next((game / "backups").glob("*/quick.empiresave")).read_bytes() == saved.read_bytes()
            assert extra.read_bytes() == b"not a launcher download"
            extra.unlink()
            print("PASS: corrupt download refused; automatic update and save backup", delta)

            feed.fail = True
            run("ui", "offline", shot)
            deadline = monotonic() + 5
            while not (folder / "ProjectEmpire/started.txt").exists() and monotonic() < deadline:
                sleep(.05)
            assert (game / "started.txt").read_text() == "2"
            feed.fail = False
            run("rollback")
            run("auto")
            assert active(game) == initial
            feed.layout = layouts[0]
            (game / initial / "game/update.txt").write_bytes(b"corrupt")
            run("repair-current")
            initial = active(game)
            assert (game / initial / "game/update.txt").read_bytes() == b"1"
            run("auto", reject=True)
            feed.layout = layouts[1]
            run("auto")
            assert active(game) == initial
            print("PASS: offline play, real process and cwd, rollback held; replay rejected")

            feed.layout = layouts[2]
            # Match the unsigned registry descriptor to a tampered signature: SHA alone is not enough.
            env = catalog(feed.layout)
            doc = json.loads(env.read_bytes())
            doc["signature"] = ("A" if doc["signature"][0] != "A" else "B") + doc["signature"][1:]
            changed = json.dumps(doc).encode()
            fresh = sha256(changed).hexdigest()
            (env.parent / fresh).write_bytes(changed)
            tag = feed.layout / "stable.json"
            original = tag.read_bytes()
            meta = json.loads(original)
            meta["layers"][0].update(size=len(changed), digest="sha256:" + fresh)
            tag.write_text(json.dumps(meta))
            run("auto", reject=True)
            assert active(game) == initial
            tag.write_bytes(original)
            run("auto")
            assert (game / active(game) / "game/update.txt").read_bytes() == b"3"
            assert not (game / second).exists()
            print("PASS: signature refusal, subsequent newer release, old version retired")

            current = game / active(game) / "game/assets/world.bin"
            previous = sha256(current.read_bytes()).hexdigest()
            current.write_bytes(b"broken")
            manifest = json.loads(tag.read_bytes())
            blob = max(manifest["layers"], key=lambda x: x["size"])["digest"].split(":")[1]
            cache = game / ".downloads"
            cache.mkdir(exist_ok=True)
            with (env.parent / blob).open("rb") as src:
                (cache / f"{blob}.zip.0.part").write_bytes(src.read(8388608))
            (cache / f"{blob}.zip.1.part").write_bytes(b"invalid cached fragment")
            feed.ranges.clear()
            run("install")
            assert sha256((game / active(game) / "game/assets/world.bin").read_bytes()).hexdigest() == previous
            ranges = sorted(start for h, start, _ in feed.ranges if h == blob)
            assert ranges == [8388608, 16777216], ranges
            assert not cache.exists()
            print("PASS: repair, checked resume and damaged cache rejection", ranges)
            if live:
                launcher = folder / "Live.exe"
                build(launcher, public, repo, testing=True)
                live_state, fingerprint = run("live").decode("ascii").split()
                print("PASS: signed CNB channel and anonymous range", repo, live_state, fingerprint)
            if review:
                review.mkdir(parents=True, exist_ok=True)
                (review / "review.png").write_bytes(shot.read_bytes())
                (review / "verified.json").write_text(json.dumps({
                    "test": "launcher-loopback", "passes": ["install", "update", "backup", "launch",
                        "rollback", "serial", "signature", "repair", "resume", "corrupt download"],
                    "firstZipBytes": first_bytes, "updateZipBytes": delta, "repairOffsets": ranges,
                    "liveProbeSha256": fingerprint if live else None, "seconds": round(monotonic()-before, 2),
                    "channel": repo, "channelState": live_state if live else None,
                    "note": "Synthetic game and loopback registry; optional live probe is a separate public read."
                }, indent=2), encoding="utf8")
