"""Stream the desktop-only runtime to a ZIP64 container. Invoked under cli.mjs's exclusive lease."""
import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import sys
from tempfile import mkdtemp, NamedTemporaryFile
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile

# WebView2's three virtual hosts are defined in empire-hud/src/webview/native.rs.
TREES = {
    "assets": "crates/empire-client/assets",
    "hud": "crates/empire-hud/src/webview/web",
    "ui/assets/ui": "packages/client/public/assets/ui",
    "ui/fonts": "packages/client/public/fonts",
    "ui/assets/hud/selection": "packages/client/public/assets/hud/selection",
    "ui/assets/hud/era": "packages/client/public/assets/hud/era",
}
RUNTIME_TYPES = {".glb", ".ktx2", ".png", ".ogg", ".meta", ".json", ".jpg", ".webp"}
WEB_TYPES = {".css", ".js", ".mjs", ".html", ".woff2", ".webp", ".jpg", ".png", ".svg", ".json"}
DEFLATE = {".glb", ".exe", ".json", ".meta", ".css", ".js", ".html", ".svg"}


def json_data(path):
    return json.loads(path.read_bytes())


def add_tree(files, folder, target, types):
    before = len(files)
    for directory, subdirs, names in os.walk(folder, onerror=raise_error):
        parent = Path(directory)
        subdirs[:] = sorted(d for d in subdirs if not d.startswith(".") and d not in {"__pycache__", "previews"})
        for d in [parent, *(parent / name for name in subdirs)]:
            reject_link(d)
        for name in sorted(names):
            path = parent / name
            if name.startswith(".") or name in {"review.png", "preview.png"} or path.suffix.lower() not in types:
                continue
            reject_link(path)
            archive_name = target + "/" + path.relative_to(folder).as_posix()
            files[archive_name] = path
    if len(files) == before:
        raise ValueError(f"No runtime files in {folder} (required for {target}/)")


def raise_error(error):
    raise error


def reject_link(path):
    info = path.lstat()
    if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
        raise ValueError(f"Not packaging a linked or redirected source: {path}")


def inputs(root):
    files = {}
    for target, relative in TREES.items():
        add_tree(files, root / relative, target, RUNTIME_TYPES if target == "assets" else WEB_TYPES)

    def require(name):
        if name not in files or files[name].stat().st_size == 0:
            raise ValueError(f"Desktop runtime is incomplete: {name}. Build/populate this checkout's assets before compiling.")
        return files[name]

    for name in ("hud/index.html", "hud/hud.js", "hud/lobby.html", "ui/fonts/empire-serif.woff2",
                 "assets/materials/catalogue.json", "assets/models/v2/v2_town_center_west_europe_dark.glb",
                 "assets/vat/v2_villager_west_europe/vat.json"):
        require(name)
    for model in json_data(require("assets/manifest.json"))["models"]:
        require("assets/" + model["url"].removeprefix("/assets/"))
    models = json_data(require("assets/texture-formats.json"))["models"]
    if not models:
        raise ValueError("Desktop texture mapping has no models")
    for model, mapping in models.items():
        require("assets/" + model)
        for entry in [*mapping["images"], *mapping.get("auxiliary", [])]:
            require("assets/" + entry["ktx2"])
            require("assets/" + entry["png"])
    for name in files:
        if name.startswith("assets/vat/") and name.endswith("/vat.json"):
            directory, _ = name.rsplit("/", 1)
            identifier = directory.rsplit("/", 1)[-1]
            if identifier.startswith("v2_"):
                require("assets/models/v2/" + identifier + ".glb")
            require(directory + "/positions.png")
            require(directory + "/normals.png")
        if name.endswith(".glb.meta"):
            require(name.removesuffix(".meta"))
    sound = json_data(require("assets/audio/manifest.json"))["events"]
    music = json_data(require("assets/audio/music/cues.json"))["cues"]
    if not sound or not music:
        raise ValueError("Desktop audio catalogue has no events or cues")
    for event in sound.values():
        for clip in event["variants"]:
            require("assets/audio/" + clip)
    for cue in music:
        require("assets/audio/" + cue["file"])
    return files


def archive(destination, files):
    destination.parent.mkdir(exist_ok=True, parents=True)
    # Same-volume temporary file keeps an existing ZIP intact on disk-full, read errors, or cancellation.
    with NamedTemporaryFile(prefix=destination.stem+"-", suffix=".partial", dir=destination.parent, delete=False) as temp:
        candidate = Path(temp.name)
    try:
        with ZipFile(candidate, "w", compression=ZIP_STORED, allowZip64=True) as output:
            for name, path in files.items():
                original = path.stat()
                method = ZIP_DEFLATED if path.suffix.lower() in DEFLATE else ZIP_STORED
                output.write(path, name, compress_type=method, compresslevel=1 if method == ZIP_DEFLATED else None)
                current = path.stat()
                if (current.st_size, current.st_mtime_ns) != (original.st_size, original.st_mtime_ns):
                    raise ValueError(f"Input changed while archiving: {path}")
        with ZipFile(candidate) as verify:
            if set(verify.namelist()) != files.keys() or any(
                item.file_size != files[item.filename].stat().st_size for item in verify.infolist()
            ):
                raise ValueError("ZIP central directory does not match the packaged files")
        os.replace(candidate, destination)
    finally:
        candidate.unlink(missing_ok=True)


def main(root, build, target):
    version = json_data(root / "package.json")["version"]
    if not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+(?:[-+][a-zA-Z0-9.+-]+)?", version):
        raise ValueError(f"Invalid package version: {version}")
    files = inputs(root)
    size = sum(path.stat().st_size for path in files.values())
    print(f"[desktop-package] Verified {len(files):,} resource files / {size/2**30:.2f} GiB before Cargo", flush=True)
    work = root / "tmp/task-286"
    work.mkdir(parents=True, exist_ok=True)
    scratch = Path(mkdtemp(dir=work, prefix="portable-"))
    destination = root / "dist/desktop" / f"ProjectEmpire-{version}-win64.zip"
    try:
        manifest = {name: str(path) for name, path in files.items()}
        (scratch / "inputs.json").write_text(json.dumps(manifest), encoding="utf-8")
        subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
                        "-File", str(Path(__file__).with_name("build.ps1")), "-BuildCheckout", str(build),
                        "-SharedTarget", str(target), "-Scratch", str(scratch), "-Destination", str(destination),
                        "-Python", sys.executable], check=True)
    finally:
        if (scratch / "cleanup.pending").exists():
            print(f"[desktop-package] Shared-cache restore did not finish. Saved output retained at {scratch}", file=sys.stderr)
            print('Recover without Cargo or ZIP from this checkout:\n'
                  '  node tools/job-lock/cli.mjs run --name portable-cleanup --exclusive -- '
                  'powershell.exe -NoProfile -ExecutionPolicy Bypass -File tools/desktop-package/build.ps1 '
                  f'-RecoverOnly -Scratch "{scratch}"', file=sys.stderr)
        elif (scratch / "archive.pending").exists():
            print(f"[desktop-package] Archive failed. Kept built exe and manifest at {scratch}; retry the archive without Cargo:\n"
                  f'  "{sys.executable}" "{Path(__file__).resolve()}" --archive "{scratch}" "{destination}"', file=sys.stderr)
            shutil.rmtree(scratch / "previous")
        else:
            shutil.rmtree(scratch)
    print(f"[desktop-package] {destination} ({destination.stat().st_size/2**30:.2f} GiB)")


if __name__ == "__main__":
    if sys.argv[1] == "--archive":
        scratch, destination = map(Path, sys.argv[2:])
        sources = {name: Path(path) for name, path in json_data(scratch / "inputs.json").items()}
        archive(destination, {"empire-client.exe": scratch / "empire-client.exe", **sources})
    else:
        root, build, target = map(Path, sys.argv[1:])
        main(root.resolve(strict=True), build.resolve(strict=True), target.resolve())
