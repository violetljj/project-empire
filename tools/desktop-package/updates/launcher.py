"""Under the project job lock. Only ship, push and release --push can write remotely."""
import argparse
import os
from pathlib import Path
import subprocess
import sys

from build import BASE, build

DEFAULT_REPO = "project-empire-2026/windows/desktop"


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    cmds = parser.add_subparsers(dest="action", required=True)
    binary = cmds.add_parser("build", help="Build a player EXE pinned to an OCI repository or local channel")
    binary.add_argument("--repo", default=DEFAULT_REPO, help="group/repo/desktop or local")
    binary.add_argument("--out", type=Path, required=True, help="New player .exe")
    release = cmds.add_parser("release", help="Prepare a signed game update, optionally publish it")
    release.add_argument("--repo", default=DEFAULT_REPO)
    release.add_argument("--out", type=Path, required=True, help="New release folder")
    release.add_argument("--zip", type=Path, required=True)
    release.add_argument("--version", required=True)
    release.add_argument("--serial", type=int, required=True)
    release.add_argument("--notes", default="")
    release.add_argument("--push", action="store_true", help="Upload to public OCI and advance stable")
    push = cmds.add_parser("push", help="Upload a prepared release and verify anonymous access")
    push.add_argument("--input", type=Path, required=True, help="Release folder")
    push.add_argument("--repo", default=DEFAULT_REPO)
    ship = cmds.add_parser("ship", help="Pair a reviewed main push with the production CNB channel",
                           allow_abbrev=False)
    ship.set_defaults(repo=DEFAULT_REPO)
    ship.add_argument("--input", type=Path, required=True, help="Prepared signed release folder")
    ship.add_argument("--base", required=True, help="Full origin/main SHA before this batch")
    ship.add_argument("--commit", required=True, help="Full reviewed main SHA to deliver")
    ship.add_argument("--unchanged", action="store_true",
                      help="Docs/publishing tools only: verify the existing public release, no new update")
    for command in (push, release, ship):
        command.add_argument("--cnb-checkout", type=Path,
                             help="Local clone of the CNB distribution repository with a Git credential helper")
    test = cmds.add_parser("test")
    test.add_argument("--live", action="store_true", help="Also check a public CNB range; read only")
    test.add_argument("--review", type=Path)
    check = cmds.add_parser("verify-live", help="Install the live game anonymously in a new test directory")
    check.add_argument("--out", type=Path, required=True)
    check.add_argument("--repo", default=DEFAULT_REPO)
    args = parser.parse_args()
    profile = Path(os.environ["LOCALAPPDATA"]) / "ProjectEmpirePublisher"
    key = profile / "signing.dpapi"
    pub = profile / "publisher.pub"
    if args.action == "verify-live":
        sys.path.insert(0, str(BASE / "tests"))
        from acceptance import install_live
        install_live(args.out.resolve(), pub, args.repo)
        return
    if args.action == "test":
        sys.path.insert(0, str(BASE / "tests"))
        from acceptance import verify
        subprocess.run([sys.executable, "-B", BASE / "publisher/test_publisher.py"], check=True)
        subprocess.run([sys.executable, "-B", BASE / "publisher/test_ship.py"], check=True)
        verify(args.live, args.review, DEFAULT_REPO, pub)
        return

    publisher = [sys.executable, "-B", BASE / "publisher/publish.py"]
    if args.action in ("build", "release"):
        subprocess.run([*publisher, "init", "--key", key, "--public", pub], check=True)
    if args.action == "build":
        build(args.out, pub, args.repo)
        return
    if args.action == "release":
        if args.push and args.repo == "local":
            raise ValueError("Use a CNB repository to publish.")
        args.out.mkdir(parents=True, exist_ok=False)
        build(args.out / "代号帝国.exe", pub, args.repo)
        subprocess.run([*publisher, "pack", "--zip", args.zip, "--key", key, "--out", args.out / "channel",
                        "--serial", str(args.serial), "--version", args.version, "--notes", args.notes], check=True)
        (args.out / "source.txt").write_text(args.repo, encoding="utf8")
        if not args.push:
            print("Local preparation finished. No upload.")
            return
        args.input = args.out

    if args.repo == "local" or (args.input / "source.txt").read_text("utf8") != args.repo:
        raise ValueError("Use the same CNB repository as the player launcher.")
    if args.action == "ship":
        sys.path.insert(0, str(BASE / "publisher"))
        from ship import deliver
        deliver(args, pub.read_bytes())
        return
    auth = ["--cnb-checkout", args.cnb_checkout] if args.cnb_checkout else []
    subprocess.run([*publisher, "push", "--repo", args.repo, "--input", args.input / "channel",
                    "--public", pub, *auth], check=True)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, RuntimeError, subprocess.CalledProcessError) as exc:
        sys.exit(f"Launcher: {exc}")
