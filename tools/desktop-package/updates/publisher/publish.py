"""Local key setup, offline packaging and explicit public CNB publishing."""
import argparse
import getpass
import os
from pathlib import Path
import subprocess
import sys
from zipfile import BadZipFile

from cryptography.exceptions import InvalidSignature

from catalog import pack
from signing import init


def git_token(checkout, repo):
    """Only consult the explicitly selected CNB distribution clone, never the source remote."""
    def git(*args, data=None):
        result = subprocess.run(["git", *args], cwd=checkout, capture_output=True, input=data,
                                env={**os.environ, "GIT_TERMINAL_PROMPT": "0"})
        if result.returncode:
            raise RuntimeError("CNB credential lookup failed. Check the distribution clone and CNB CLI login.")
        return result.stdout
    remote = git("remote", "get-url", "origin").decode().strip().removesuffix(".git")
    project = remote.removeprefix("https://cnb.cool/")
    if project == remote or not (repo == project or repo.startswith(project + "/")):
        raise ValueError("Expected the HTTPS clone of the target CNB repository")
    request = f"protocol=https\nhost=cnb.cool\npath={project}.git\n\n".encode()
    lines = git("credential", "fill", data=request).splitlines()
    return next((line[9:].decode() for line in lines if line.startswith(b"password=")), None)


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    commands = parser.add_subparsers(dest="command", required=True)
    setup = commands.add_parser("init", help="Create or reopen the DPAPI key and export its public point")
    setup.add_argument("--key", type=Path, required=True)
    setup.add_argument("--public", type=Path, required=True)
    build = commands.add_parser("pack", help="Verify and sign an offline OCI layout; no upload")
    build.add_argument("--key", type=Path, required=True)
    build.add_argument("--zip", type=Path, required=True)
    build.add_argument("--out", type=Path, required=True)
    build.add_argument("--serial", type=int, required=True)
    build.add_argument("--version", required=True)
    build.add_argument("--notes", default="")
    send = commands.add_parser("push", help="Upload a signed build to a public CNB OCI repository")
    send.add_argument("--input", type=Path, required=True)
    send.add_argument("--repo", required=True, help="group/repo/desktop, without registry or tag")
    send.add_argument("--public", type=Path, required=True)
    send.add_argument("--cnb-checkout", type=Path)
    args = parser.parse_args()
    if args.command == "init":
        init(args.key, args.public)
    elif args.command == "pack":
        pack(args.key, args.zip, args.out, args.serial, args.version, args.notes)
    else:
        from registry import push
        token = git_token(args.cnb_checkout, args.repo) if args.cnb_checkout else os.environ.get("CNB_TOKEN")
        if not token:
            if not sys.stdin.isatty():
                parser.error("Set CNB_TOKEN for non-interactive publishing")
            token = getpass.getpass("CNB write token (never give this to players): ")
        push(args.input, args.repo, args.public.read_bytes(), token)


if __name__ == "__main__":
    try:
        main()
    except InvalidSignature:
        sys.exit("Signature verification failed: wrong public key or modified catalog.")
    except (BadZipFile, KeyError, ValueError, OSError, RuntimeError, TypeError, IndexError) as exc:
        sys.exit(f"Publisher stopped: {exc}")
