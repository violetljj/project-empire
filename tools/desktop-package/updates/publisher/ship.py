"""Paired main/CNB delivery. Git only sees a pinned commit, CNB only a signed release."""
from hashlib import file_digest
import os
import re
import subprocess
import sys
from zipfile import BadZipFile, ZipFile

from cryptography.exceptions import InvalidSignature
import requests

from catalog import INVENTORY, VERSION, digest
from publish import git_token
from registry import Registry, checked_layout, publish, read_signed, signed_catalog
from signing import ROOT, decode

MAIN = "refs/heads/main"
HUD = "crates/empire-hud/src/webview/web/"
UPDATES = "tools/desktop-package/updates/"


def git(*args):
    env = {**os.environ, "GIT_TERMINAL_PROMPT": "0"}
    env.pop("CNB_TOKEN", None)
    try:
        result = subprocess.run(["git", *args], cwd=ROOT, env=env, capture_output=True, timeout=300)
    except subprocess.TimeoutExpired:
        raise RuntimeError(f"Source git {args[0]} timed out; check origin/main.") from None
    if result.returncode:
        # Output may include repository URLs, credentials, or arbitrary server text.
        raise RuntimeError(f"Source git {args[0]} failed; check origin, permissions and the reviewed range.")
    return result.stdout


def remote_head():
    line = git("ls-remote", "--refs", "origin", MAIN).strip().split()
    if len(line) != 2 or line[1] != MAIN.encode():
        raise RuntimeError("Could not establish origin/main")
    return line[0].decode("ascii")


def local_head():
    if git("symbolic-ref", "--quiet", "HEAD").strip() != MAIN.encode():
        raise ValueError("Run ship on main")
    return git("rev-parse", "--verify", "HEAD").strip().decode("ascii")


def tools_only(path):
    return (path in {"README.md", "AGENTS.md"} or path.startswith("docs/") or
            path.startswith(UPDATES) and not path.startswith(UPDATES + "client/"))


def review(base, commit):
    if base == commit or not all(re.fullmatch("[0-9a-f]{40}", sha) for sha in (base, commit)):
        raise ValueError("Use distinct full --base and --commit SHAs; retain the pair for retries")
    fetch = git("remote", "get-url", "--all", "origin").splitlines()
    push = git("remote", "get-url", "--push", "--all", "origin").splitlines()
    if (len(fetch) != 1 or fetch != push or
            not re.fullmatch(rb"(?:https://github\.com/|git@github\.com:|ssh://git@github\.com/)"
                             rb"[\w-]+/project-empire(?:\.git)?", fetch[0], flags=re.I)):
        raise ValueError("Expected one matching GitHub project-empire source origin, not the CNB clone")
    git("merge-base", "--is-ancestor", base, commit)
    remote = remote_head()
    if remote not in (base, commit):
        raise ValueError("origin/main moved outside this reviewed pair. Reconcile the release before retrying.")
    if local_head() != commit and remote != commit:
        raise ValueError("Local main moved after review. No later commits will be pushed automatically.")
    paths = git("diff", "--no-renames", "--name-only", "-z", base, commit, "--").decode("utf8").split("\0")
    return remote, {path for path in paths if path and not tools_only(path)}


def push_source(base, commit):
    # The preparatory registry upload may have taken several minutes.
    current = remote_head()
    if current == base and local_head() == commit:
        git("push", "--no-follow-tags", "--recurse-submodules=no", "origin", f"{commit}:{MAIN}")
    elif current != commit:
        raise RuntimeError("Main moved before delivery; not pushing any additional commits")
    if remote_head() != commit:
        raise RuntimeError("Could not confirm the reviewed SHA at origin/main")
    print(f"Verified origin/main: {commit}", flush=True)


def files(catalog):
    return {row["path"]: (pack["sha256"], row["sha256"])
            for pack in catalog["packs"] for row in pack["files"]}


def member(folder, index, name):
    pack, expected = index[name]
    with ZipFile(folder / "blobs/sha256" / pack) as source:
        if source.getinfo(name).file_size > 32 * 1024**2:
            raise ValueError("Unexpectedly large release metadata or HUD file")
        data = source.read(name)
        if digest(data) != expected:
            raise ValueError("Invalid signed member")
        return data


def match_hud(expected, packaged, name):
    # Normalize git's line endings, not content. The only permitted deployment
    # transformation here is the explicit, path-pinned social service.
    if name == "hud/lobby.html":
        from friend_config import configured_lobby
        match = re.search(rb'<meta name="empire-friends" content="([^"]+)">', packaged)
        if match:
            expected = configured_lobby(expected, match[1].decode("ascii"))
    if packaged.replace(b"\r\n", b"\n") != expected.replace(b"\r\n", b"\n"):
        raise ValueError(f"HUD does not match the reviewed commit: {name}")


def match_release(folder, catalog, commit, changes, current, retry):
    index = files(catalog)
    meta = decode(member(folder, index, VERSION))
    if "hudPatch" in meta:
        patch = meta["hudPatch"]
        if not changes or any(not p.startswith(HUD) for p in changes):
            raise ValueError("A HUD-only patch cannot deliver this batch")
        names = {"hud/" + name[len(HUD):] for name in changes}
        if names != set(patch["files"]):
            raise ValueError("Expected the exact reviewed HUD changes in this patch")
        if not retry:
            if current is None:
                raise ValueError("HUD revisions require a signed stable base")
            old = files(current)
            diff = {p for p in old.keys() | index.keys() if old.get(p, (None, None))[1] != index.get(p, (None, None))[1]}
            if (patch["basePayloadSha256"] != old[INVENTORY][1] or
                    diff - {VERSION, INVENTORY, "快速开始.txt"} != names):
                raise ValueError("HUD patch is not based on the current stable payload")
        for name in names:
            expected = git("show", f"{commit}:{HUD}{name[4:]}")
            match_hud(expected, member(folder, index, name), name)
        return

    # The signed launcher display version is independent of the portable build's version.
    if meta["revision"] != commit or meta["assetCheckout"]["revision"] != commit:
        raise ValueError("The full build and asset checkout must both identify the reviewed commit")
    if not retry and (meta["dirty"] or meta["assetCheckout"]["dirty"]):
        # A dirty marker alone can mean just an unrelated documentation edit.
        status = git("--no-optional-locks", "status", "--porcelain=v1", "--no-renames",
                     "--untracked-files=all", "-z").decode("utf8")
        if local_head() != commit or any(not tools_only(p[3:]) for p in status.split("\0") if p):
            raise ValueError("Unreviewed player inputs: verify the full package from the reviewed checkout")
        from provenance import sources
        if sources(ROOT)["sourceSha256"] != meta["sourceSha256"]:
            raise ValueError("Compiled inputs do not match the reviewed checkout")
        from package import TREES
        for name, (_, checksum) in index.items():
            for prefix, root in TREES.items():
                if name.startswith(prefix + "/"):
                    path = ROOT / root / name[len(prefix) + 1:]
                    if name == "hud/lobby.html":
                        match_hud(path.read_bytes(), member(folder, index, name), name)
                    else:
                        with path.open("rb") as stream:
                            if file_digest(stream, "sha256").hexdigest() != checksum:
                                raise ValueError("Runtime assets do not match the reviewed checkout")
                    break


def published(reader, manifest, serial, public):
    if (reader.manifest(f"v{serial}") != manifest or reader.manifest("stable") != manifest
            or read_signed(manifest, public, reader.envelope) != serial):
        raise RuntimeError("Expected the same anonymous signed CNB version and stable tags")


def paired(args, public, reader, writer):
    remote, changes = review(args.base, args.commit)
    if args.unchanged and changes:
        raise ValueError("--unchanged is for documentation/publishing tools only; prepare a new game release")
    folder = args.input / "channel"
    serial, manifest, blobs = checked_layout(folder, public)
    catalog = signed_catalog(manifest, public, lambda h: (folder / "blobs/sha256" / h).read_bytes())
    print(f"Deliver {args.base}..{args.commit} with {args.repo}:v{serial} ({catalog['version']})", flush=True)

    if args.unchanged:
        published(reader, manifest, serial, public)
        push_source(args.base, args.commit)
    else:
        existing = reader.manifest("stable")

        def deliver_source():
            if reader.manifest("stable") != existing:
                raise RuntimeError("CNB stable changed during staging. Check the paired release before pushing.")
            push_source(args.base, args.commit)

        previous = None
        if existing == manifest:
            if remote != args.commit:
                raise ValueError("Use a new signed version for player changes, or --unchanged for tools/docs")
        elif existing is not None:
            previous = signed_catalog(existing, public, reader.envelope)
            if previous["serial"] >= serial:
                raise ValueError("The prepared release would regress or conflict with stable")
        match_release(folder, catalog, args.commit, changes, previous, existing == manifest)
        if existing != manifest:
            token = git_token(args.cnb_checkout, args.repo) if args.cnb_checkout else os.environ.get("CNB_TOKEN")
            if not token or not token.strip():
                raise ValueError("Use --cnb-checkout or the publishing process's CNB_TOKEN")
            publish(Registry(writer, args.repo, token), reader, serial, manifest, blobs, public,
                    before_stable=deliver_source)
    published(reader, manifest, serial, public)
    if remote_head() != args.commit:
        raise RuntimeError("origin/main changed during final verification")
    print(f"Paired delivery verified: {args.commit} / {args.repo}:stable v{serial} / {digest(manifest)}")


def deliver(args, public):
    sys.path[:0] = [str(ROOT / "tools/desktop-package"), str(ROOT / "tools/qa-desktop")]
    try:
        with requests.Session() as writer, requests.Session() as reader:
            writer.trust_env = reader.trust_env = False
            paired(args, public, Registry(reader, args.repo), writer)
    except Exception as exc:
        print("Delivery NOT confirmed. The version, origin/main or stable may already have advanced. "
              "Check both remotes; retry the original ship arguments and exact release directory.", file=sys.stderr)
        if isinstance(exc, requests.RequestException):
            raise RuntimeError(f"CNB request failed ({type(exc).__name__})") from None
        if isinstance(exc, (InvalidSignature, BadZipFile, KeyError, TypeError, IndexError)):
            raise ValueError("Invalid signed release, provenance or registry response") from None
        raise
