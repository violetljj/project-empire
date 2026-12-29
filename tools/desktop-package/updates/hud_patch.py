"""Build a HUD-only revision of a trusted Windows portable ZIP. Offline, never signs or publishes."""
import argparse
from collections import Counter
from html.parser import HTMLParser
import ntpath
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import BadZipFile, ZIP_DEFLATED, ZipFile, ZipInfo

HERE = Path(__file__).resolve().parent
TOOLS = HERE.parent.parent
sys.path[:0] = [str(HERE / "publisher"), str(HERE.parent), str(TOOLS / "release-check")]

from catalog import digest, index
from package_evidence import copy_member, describe
from release_support import BOOT, LIST, README, VERSION, encode
from signing import decode

RECORD = "tools/desktop-package/updates/hud_patch.py"
WEB = "crates/empire-hud/src/webview/web/"
ENTRY = ("hud/lobby.html", "hud/index.html")
HUD_NAME = re.compile(r"[\w-]+(?:\.[\w-]+)*\.(?:js|html|css)")


def snapshot(folder):
    """Read exactly the explicit, already-configured overlays, never the development HUD."""
    if not folder.is_dir() or folder.lstat().st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT:
        raise ValueError("Expected a plain directory of HUD overlays")
    files, seen = {}, set()
    for path in sorted(folder.iterdir()):
        info = path.lstat()
        if (not stat.S_ISREG(info.st_mode) or info.st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT
                or not HUD_NAME.fullmatch(path.name) or ntpath.isreserved(path.name)
                or path.name.casefold() in seen):
            raise ValueError(f"Expected unique, flat HTML, JS and CSS files: {path.name}")
        data = path.read_bytes()
        if not data.decode("utf-8-sig").strip() or b"\0" in data:
            raise ValueError(f"Expected nonempty UTF-8 HUD text: {path.name}")
        files["hud/" + path.name] = data
        seen.add(path.name.casefold())
    if not files:
        raise ValueError("No HUD files supplied")
    return files


# Parse, never execute, the packaged JavaScript. Unlike matching text, this skips
# commented-out and quoted imports and recognizes literal dynamic import() calls.
PARSE_JS = r"""
const ts = require('typescript');
const sources = JSON.parse(require('node:fs').readFileSync(0, 'utf8'));
const result = {};
for (const [name, code] of Object.entries(sources)) {
  const file = ts.createSourceFile(name, code, ts.ScriptTarget.Latest, false, ts.ScriptKind.JS);
  if (file.parseDiagnostics.length) throw Error('Invalid JavaScript in ' + name);
  const refs = result[name] = [];
  function scan(node) {
    const dynamic = ts.isCallExpression(node) && node.expression.kind === ts.SyntaxKind.ImportKeyword;
    const spec = dynamic ? node.arguments[0] : node.moduleSpecifier;
    if (dynamic || spec) {
      if (!spec || !ts.isStringLiteralLike(spec)) throw Error('Expected literal import in ' + name);
      refs.push(spec.text);
    }
    ts.forEachChild(node, scan);
  }
  scan(file);
}
process.stdout.write(JSON.stringify(result));
"""


class Page(HTMLParser):
    def __init__(self, text):
        super().__init__()
        self.links, self.scripts, self.styles = [], [], []
        self.inline = None
        self.feed(text)
        self.close()

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        if tag == "script" and "src" in values:
            self.links.append(values["src"])
        elif tag == "link" and "href" in values:
            self.links.append(values["href"])
        elif tag in ("script", "style"):
            self.inline = tag

    def handle_endtag(self, tag):
        if self.inline == tag:
            self.inline = None

    def handle_data(self, data):
        if self.inline == "script":
            self.scripts.append(data)
        elif self.inline == "style":
            self.styles.append(data)


def css_refs(text):
    stripped = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    for match in re.finditer(r"""(?:@import\s+['"]|url\(\s*['"]?)([^'"\s)]+)""", stripped, re.I):
        ref = match[1]
        if not ref.startswith(("data:", "#")):
            yield ref


def verify_links(hud, names):
    links, scripts = {}, {}
    for name, data in hud.items():
        text = data.decode("utf-8-sig")
        if name.endswith(".html"):
            page = Page(text)
            links[name] = page.links + list(css_refs("\n".join(page.styles)))
            if page.scripts:
                scripts[name] = "\n".join(page.scripts)
        elif name.endswith(".js"):
            scripts[name] = text
        elif name.endswith(".css"):
            links[name] = list(css_refs(text))
    if scripts:
        proc = subprocess.run(["node", "-e", PARSE_JS], cwd=TOOLS.parent,
                              input=encode(scripts), stdout=subprocess.PIPE, check=True, timeout=60)
        for name, refs in decode(proc.stdout).items():
            if any(not ref.startswith("./") or not ref.endswith(".js") for ref in refs):
                raise ValueError(f"Expected literal ./module.js imports in {name}")
            links.setdefault(name, []).extend(refs)

    pending, visited = list(ENTRY), set()
    while pending:
        name = pending.pop()
        if name in visited:
            continue
        if name not in hud:
            raise ValueError(f"Missing HUD dependency: {name}")
        visited.add(name)
        for ref in links[name]:
            if ref and ref.startswith("https://ui.empire/"):
                if "ui/" + ref.removeprefix("https://ui.empire/") not in names:
                    raise ValueError(f"Missing UI asset in {name}")
            elif ref and HUD_NAME.fullmatch(ref.removeprefix("./")):
                path = "hud/" + ref.removeprefix("./")
                if path not in hud:
                    raise ValueError(f"Missing HUD dependency {path} from {name}")
                pending.append(path)
            else:
                raise ValueError(f"Unexpected file reference in {name}")
    if unused := hud.keys() - visited:
        raise ValueError(f"Unreferenced HUD files: {sorted(unused)}")


def validated_index(source):
    members, rows = index(source)  # Includes digest rows for the two support files.
    files = [(name, member.file_size, member) for name, member in members.items()]
    describe(files, source.read)   # Same build, provenance and startup checks as release smoke.
    return members, rows


def revision(version):
    if not re.fullmatch(r"\d+\.\d+\.\d+", version, re.ASCII) or len(version) > 48:
        raise ValueError("Expected a numeric major.minor.patch release")
    return tuple(map(int, version.split(".")))


def prepare(source, names, overlays, version):
    meta, inventory = decode(source.read(VERSION)), decode(source.read(LIST))
    old = meta["version"]
    if revision(version) <= revision(old):
        raise ValueError("HUD version must be newer than the base")
    hud = {n: source.read(n) for n in names if n.startswith("hud/")}
    aliases = {n.casefold(): n for n in names}
    changes = {}
    for name, data in overlays.items():
        if aliases.get(name.casefold(), name) != name:
            raise ValueError(f"Case mismatch in HUD file: {name}")
        if hud.get(name) != data:
            changes[name] = data
    if not changes:
        raise ValueError("No HUD changes")
    verify_links(hud | changes, names)

    # Build/source/revision fields identify the original executable. Keep them
    # intact and record the new overlay separately; no local build paths or URLs.
    meta["hudPatch"] = {"baseVersion": old, "basePayloadSha256": meta["payloadSha256"],
                        "files": sorted(changes), "generator": RECORD}
    guide = source.read(README)
    heading, newline, body = guide.partition(b"\n")
    if not newline or heading.count(old.encode()) != 1:
        raise ValueError("Quick start does not name the base version")
    changes[README] = heading.replace(old.encode(), version.encode()) + newline + body
    rows = inventory["items"]
    for name, data in changes.items():
        origin = rows[name]["source"] if name == README else WEB + name.removeprefix("hud/")
        rows[name] = {"bytes": len(data), "sha256": digest(data), "source": origin,
                      "record": RECORD, "status": "build_record"}
    inventory.update(generator=RECORD, counts=dict(Counter(r["status"] for r in rows.values())))
    changes[LIST] = encode(inventory)
    meta.update(version=version, files=len(rows), payloadSha256=digest(changes[LIST]),
                startup={n: r["bytes"] for n, r in rows.items() if n in BOOT or n.startswith("hud/")})
    changes[VERSION] = encode(meta)
    return changes


def write_zip(source, target, members, rows, changes):
    with ZipFile(target, "x", allowZip64=True) as dest:
        for name, original in members.items():
            with source.open(original) as src:
                if name in changes:
                    # Verify even the old HUD/guide bytes we are replacing.
                    copy_member(src, None, name, rows[name])
                    dest.writestr(name, changes[name], compress_type=original.compress_type)
                    continue
                info = ZipInfo(name, original.date_time)
                info.compress_type = original.compress_type
                info.external_attr = original.external_attr
                info.file_size = original.file_size
                if info.compress_type == ZIP_DEFLATED:
                    info.compress_level = 9 if name.startswith("relay/") else 4 if name.endswith(".glb") else 1
                with dest.open(info, "w") as dst:
                    copy_member(src, dst, name, rows[name])
        for name in sorted(changes.keys() - members.keys()):
            dest.writestr(name, changes[name], compress_type=ZIP_DEFLATED)


def patch(archive, out, version, hud_dir):
    if os.path.lexists(out):
        raise FileExistsError(f"Choose a new output: {out}")
    if out.resolve().is_relative_to(hud_dir.resolve()):
        raise ValueError("Keep the output outside the HUD overlay directory")
    overlays = snapshot(hud_dir)
    with ZipFile(archive) as source:
        members, rows = validated_index(source)
        changes = prepare(source, members, overlays, version)
        out.parent.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(dir=out.parent, prefix="hud-revision-") as staging:
            candidate = Path(staging) / "candidate.zip"
            write_zip(source, candidate, members, rows, changes)
            with ZipFile(candidate) as result:
                final, records = validated_index(result)
                for name, entry in members.items():
                    if final[name].compress_type != entry.compress_type:
                        raise ValueError(f"Changed compression: {name}")
                    if name not in changes and records[name] != rows[name]:
                        raise ValueError(f"Unexpected record change: {name}")
                for name, data in changes.items():
                    if result.read(name) != data:
                        raise ValueError(f"Incomplete HUD revision: {name}")
            os.rename(candidate, out)  # Windows: fail on a late destination collision.
    print(f"Verified base and staged {version}: {out} | EXE {rows['empire-client.exe']['sha256']}")
    print("Changed:", ", ".join(sorted(changes)))


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--zip", type=Path, required=True, help="Trusted, accepted Windows ZIP")
    parser.add_argument("--out", type=Path, required=True, help="New ZIP path")
    parser.add_argument("--version", required=True)
    parser.add_argument("--hud-dir", type=Path, required=True, help="Only the changed flat HUD files")
    args = parser.parse_args()
    patch(args.zip, args.out, args.version, args.hud_dir)


if __name__ == "__main__":
    try:
        main()
    except (BadZipFile, KeyError, ValueError, OSError, RuntimeError, TypeError, subprocess.SubprocessError) as exc:
        sys.exit(f"HUD patch stopped: {exc}")
