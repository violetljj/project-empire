"""Offline evidence index for exactly the files selected by desktop-package.

Paths are relative to the checkout, except relay/ (inside the ZIP) and
git:blob:… (a pinned model input or an exact historical runtime copy).
No checkout path, endpoint, source URL or account name goes into the index.

notice_record: a matching credits, license or notices record exists.
source_record: a production source, recipe or attribution lead exists.
build_record: program source/build inputs exist, not a transitive license audit.
runtime_only: only a runtime master, cue/event table or equivalent was found.
incomplete: a referenced input or part of the evidence is missing/inconsistent.
unmapped: a new or unknown type; keep it visible for manual investigation.

These describe available records, never rights or permission to redistribute.
"""
from collections import defaultdict
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess

from checkout_png import ASSETS, AUTHOR, GEN, RESYNC, TERRAIN, CheckoutPng, source_name

CONVERT = "tools/desktop-assets/src/"
PACKAGE = "tools/desktop-package/"
MAPPING = ASSETS + "texture-formats.json"
PINNED = CONVERT + "legacy-inputs.json"
WARD = AUTHOR + "ward/assets/"
EVENTS = ASSETS + "audio/manifest.json"
CUES = ASSETS + "audio/music/cues.json"
NOTES = ASSETS + "audio/music/STANDARDS.txt"
SCORES = "tools/audio-gen/standards/"
TAKES = SCORES + "recordings.json"
FIELD = "tools/audio-gen/field-sources.json"
CURSORS = ASSETS + "ui/cursors/cursors.json"
NOTICES = "relay/THIRD-PARTY-NOTICES.txt"
ALLOCATOR_NOTICE = "third_party/offset-allocator/LICENSE-MIT"
FONT = "ui/fonts/empire-serif.woff2"
FONT_NOTICE = "ui/fonts/NotoSerifSC-OFL.txt"

# These exact files survive the c09479ab (TASK-254) batch.
# New pairs have their own score, mix and per-take digest in TAKES.
# Don't misattribute replacement recordings just because the names match.
# Package a shallow/exported tree without git or the historical master tapes.
MUSIC = {
    "shared/menu_1.ogg": "ab5c68653503dd059b2a0554ba3066e50791231c95e2dfc9e0c9ec23d8f5b36b",
    "steppe_nomad/age_up_1.ogg": "885f5f913e4934d0c0822d8fb3beb19e37be3b0a48ea37bdf3158113544a444a",
    "steppe_nomad/battle_1.ogg": "d8a753f40fce60047e54275072d38e7110b8f0fd75440ab5b431d3fe8c6b1d86",
    "steppe_nomad/battle_2.ogg": "dc36bb06c5530c85306b3766894641465acbf3ac92b6778efefa14983440b343",
    "steppe_nomad/defeat_1.ogg": "ec237dfd7974860e3752e078a17af529248b2ed3185b88511ffaa06a45ebe426",
    "steppe_nomad/peace_1.ogg": "c8ff22f629565be57bdf45bce18761cb784f907913013af477c00377fcaf44fd",
    "steppe_nomad/peace_2.ogg": "3cb90d4d44392852d29805d42b0b3f437cc536071e8130184597e71154dbec1b",
    "steppe_nomad/peace_3.ogg": "02979a9c19d3ae0258572d79ca32e596bbcc27a9a69b6440c69fcdefc7dd7a7e",
    "steppe_nomad/tension_1.ogg": "b1af440018aaef9329168760eeda47f35f8c825f6e0f3e37f6fb62fe2c93fadc",
    "steppe_nomad/victory_1.ogg": "f016d632b0bf1239822d750ab36d8a22b4ff10a7c49faa2add215db19c66d0ef",
    "west_europe/age_up_1.ogg": "8b93d29302abc550cafcf96f32c9f8cc8cee0a5cfa27118c9d7dafc5498e9c85",
    "west_europe/battle_1.ogg": "ee62bd408ec9b3126d8f952afe7c8526a8c6cb7bac9157a75d7ea97fc4defd72",
    "west_europe/battle_2.ogg": "80f963cb3094abc02b169a168c47d802e8a12258a372c1cba62102cc647bbecf",
    "west_europe/defeat_1.ogg": "eab58d5ec853dab1fb16d21f3e8574b21bd50b1e62e1cef094b3c865d9912f6e",
    "west_europe/peace_1.ogg": "e5a7471fcb94876e6c0fd6b5028a520c5057c4bb59a8be958aa05cd33742dd47",
    "west_europe/peace_2.ogg": "c3726d6458c272ab195bd2aedd3be2fb8015a4b5cf68f273d8a0178c23ec3b39",
    "west_europe/peace_3.ogg": "94d6c79c16730180a9579fbfe07d7134225590f3fb3ee5cd6f46bd5cca38b338",
    "west_europe/tension_1.ogg": "202614588882e86d1a338e5eda12bb843dc50406886bcfd54b4c15b0a6d99373",
    "west_europe/victory_1.ogg": "ab0841900c8f3f29138c8601ed9405a9e62c88b122b156079057ab2f288cba41",
}


def _json(path):
    try:
        value = json.loads(path.read_bytes())
        return value if isinstance(value, dict) else {}
    except (OSError, ValueError):
        return {}


def _digest(path):
    try:
        with path.open("rb") as src:
            return hashlib.file_digest(src, "sha256").hexdigest()
    except OSError:
        return None


def _present(path):
    if path is None:
        return False
    try:
        details = path.stat()
    except OSError:
        return False
    return stat.S_ISREG(details.st_mode) and details.st_size > 0


def _entry(source, record, status):
    return {"source": source, "record": record, "status": status}


class _Index:
    def __init__(self, root, files):
        self.root, self.files = root, files
        self.checkout = CheckoutPng(root)
        self.checked = {}
        self.pinned = _json(root / PINNED)
        self.ward = {row.get("url") for row in _json(root / (WARD + "manifest.json")).get("models", [])}
        self.materials = {row.get("id"): row.get("source", {})
                          for row in _json(root / (TERRAIN + "catalogue.json")).get("materials", [])}
        try:
            self.credits = (root / (TERRAIN + "LICENSES.md")).read_text(encoding="utf8")
        except (OSError, UnicodeError):
            self.credits = ""
        self.vat = {}
        self.events = {clip: event for event in _json(root / EVENTS).get("events", {}).values()
                       for clip in event.get("variants", [])}
        self.field = _json(root / FIELD)
        self.cues = {cue.get("file"): cue for cue in _json(root / CUES).get("cues", [])}
        self.takes = _json(root / TAKES).get("tracks", {})
        self.cursors = {row.get(key) for row in _json(root / CURSORS).values() for key in ("file32", "file48")}
        self.modules = _json(root / (PACKAGE + "relay-runtime.json"))
        # compact.py removes rewritten models from the shipped mapping. Use
        # the original inputs, but never list a model absent from this ZIP.
        self.textures = defaultdict(set)
        self.mapping = _json(root / MAPPING).get("models", {})
        for model, data in self.mapping.items():
            if "assets/" + model in files and model.endswith(".glb"):
                for image in data.get("images", []):
                    self.textures[image.get("ktx2")].add(model)
                    if match := re.match(r"textures/v2/([a-f0-9]{64})-", image.get("png") or ""):
                        self.textures[f"textures/fallback/{match[1]}.png"].add(model)

    def has(self, path):
        if path not in self.checked:
            file = self.files.get(path) if path.startswith("relay/") else self.root / path
            self.checked[path] = _present(file)
        return self.checked[path]

    def link(self, source, record, status="source_record", valid=True):
        paths = source if isinstance(source, list) else [source]
        if not record or not self.has(record):
            record, valid = None, False
        if not all(self.has(p) for p in paths if not p.startswith("git:blob:")):
            valid = False
        return _entry(source, record, status if valid else "incomplete")

    def model(self, file, compact):
        ward_path = file.removeprefix("patina/assets/")
        if "/assets/" + ward_path in self.ward or file.startswith("patina/assets/"):
            # Four PNGs are deliberately shared by the modular set, not
            # separate models in its manifest.
            record = WARD + "manifest.json" if file.endswith(".glb") else CONVERT + "ward.ts"
            return self.link([WARD + ward_path, CONVERT + "ward.ts"], record,
                             valid=not file.endswith(".glb") or "/assets/" + ward_path in self.ward)

        steps = [CONVERT + "pipeline.ts"]
        if compact:
            steps.extend([ASSETS + file, PACKAGE + "compact.py"])
            if file.endswith(".glb"):
                from geometry import compressed
                packed = self.files["assets/" + file]
                if _present(packed) and compressed(packed):
                    steps.append(PACKAGE + "geometry.py")
        if file.startswith("models/v2/"):
            # Matches authoredDesktopSource() then buildingAtlasModel(); do
            # not let an older shared model with the same ID shadow either.
            for folder in ("desktop", "terrain-props", "groves", "building-atlases"):
                original = AUTHOR + folder + "/" + file.split("/")[-1]
                if self.has(original):
                    record = (GEN + "src/desktop-models.ts" if folder in ("desktop", "groves")
                              else AUTHOR + folder + "/manifest.json")
                    return self.link([original, *steps], record)
        oid = self.pinned.get(file)
        if isinstance(oid, str) and re.fullmatch("[0-9a-f]{40}", oid):
            return self.link(["git:blob:" + oid, CONVERT + "legacy-inputs.ts", *steps], PINNED)
        return _entry(ASSETS + file, None, "unmapped")

    def animation(self, file):
        _, model, layer = file.split("/")
        steps = [CONVERT + "authored-vat.ts"]
        if re.fullmatch(r"(positions|normals)\.(evat|[a-f0-9]{64}\.evp)", layer):
            layer = layer.split(".")[0] + ".png"
            file = f"vat/{model}/{layer}"
            # A verified checkout PNG is the authoring input itself, not a
            # second, missing runtime copy. Keep the old evidence otherwise.
            if self.checkout.fallback(file) is None:
                steps.append(ASSETS + file)
            steps.append(PACKAGE + "motion.py")
        original = AUTHOR + "desktop/" + model + ".glb"
        record = AUTHOR + "desktop/vat/" + model + "/vat.json"
        if model not in self.vat:
            bake = _json(self.root / record)
            self.vat[model] = (bake.get("assetId") == model and bool(bake.get("sourceSha256"))
                               and bake["sourceSha256"] == _digest(self.root / original))
        source = AUTHOR + "desktop/" + file
        return self.link([original, source, *steps], record,
                         valid=self.vat[model] and layer in {"positions.png", "normals.png", "vat.json"})

    def material(self, model, channel):
        source = self.materials.get(model, {})
        image = TERRAIN + f"shared/{model}/{channel}.png"
        match = (source.get("license") and source.get("authors") and source.get("page")
                 and f"| `{model}` |" in self.credits)
        return self.link([image, TERRAIN + "catalogue.json", CONVERT + "materials.ts"],
                         TERRAIN + "LICENSES.md", "notice_record", valid=match)

    def audio(self, clip, path):
        master = ASSETS + "audio/" + clip
        record = CUES if clip.startswith(("music/", "ambience/")) else EVENTS
        if master == NOTES:
            return self.link(NOTES, TAKES, "notice_record", valid=bool(self.takes))
        if clip in ("manifest.json", "music/cues.json"):
            return self.link(master, "docs/ASSET_PIPELINE.md", "source_record")
        ids = self.field.get("files", {}).get(clip)
        if ids is not None:
            items = self.field.get("recordings", {})
            valid = bool(ids and self.field.get("license")) and all(
                items.get(key, {}).get("creator") and items[key].get("url")
                and re.fullmatch("[0-9a-f]{64}", items[key].get("downloadSha256", "")) for key in ids)
            return self.link([master, record], FIELD, "notice_record", valid)
        if clip.startswith("music/") and clip in self.cues:
            name = clip.removeprefix("music/")
            take = self.takes.get(name)
            if take and re.fullmatch(r"[a-z_]+/(?:battle|tension)_1\.ogg", name):
                style = name.split("/")[0]
                cue = self.cues[clip]
                same = (isinstance(take, dict) and take.get("sha256")
                        and _digest(path) == take["sha256"]
                        and self.has(NOTES)
                        and all(cue.get(k) is not None and cue[k] == take.get(k)
                                for k in ("id", "loopEndSample", "lufs")))
                score = [SCORES + part + ".py" for part in (style, "pit", "struck", "press")]
                return self.link([master, CUES, TAKES, *score, "tools/audio-gen/music.py",
                                  "packages/client/src/audio/civ-motifs.ts"], NOTES, valid=same)
            if name in MUSIC and _digest(path) == MUSIC[name]:
                return self.link([master, CUES], "docs/ASSET_PIPELINE.md")
        event = self.events.get(clip)
        if event and clip.startswith("sfx/") and event.get("category") != "speech":
            if re.fullmatch(r"sfx/(?:collapse_(?:fracture|canvas|timber|field|stone)|woodwork_(?:frame|beam|strike))_0[12]\.ogg", clip):
                # The recording IDs for these cues are in the recipe rather
                # than a per-output attribution row in the field catalogue.
                return self.link([master, "tools/audio-gen/collapse.py"], FIELD,
                                 valid=bool(self.field.get("recordings")))
            if not event.get("authored"):
                return self.link([master, "tools/audio-gen/generate.py"], EVENTS)
        # In particular, desktop speech is NOT the legacy web voice bank.
        return self.link(master, record, "runtime_only", valid=clip in self.cues or event is not None)

    def relay(self, name):
        build = PACKAGE + "relay.mjs"
        if name in ("relay/node.exe", "relay/NODE-LICENSE.txt"):
            return self.link([build, NOTICES], "relay/NODE-LICENSE.txt", "notice_record")
        if name == NOTICES:
            return self.link(build, NOTICES, "notice_record")
        if name == "relay/server.cjs":
            return self.link(["tools/mp-server/src/embedded.ts", "packages/contracts/src/index.ts",
                              "pnpm-lock.yaml", build], NOTICES, "notice_record")
        if name == "relay/public.txt":
            return self.link(build, build, "build_record")
        for module, files in self.modules.items():
            folder = f"relay/node_modules/{module}/"
            if name.startswith(folder) and name[len(folder):] in files:
                license_file = ("relay/node_modules/node-datachannel/LICENSE"
                                if module == "@node-datachannel/win32-x64-msvc" else folder + "LICENSE")
                package = folder + "package.json"
                info = _json(self.files[package]) if package in self.files else {}
                return self.link([package, PACKAGE + "relay-runtime.json", "pnpm-lock.yaml", NOTICES],
                                 license_file, "notice_record",
                                 valid=info.get("name") == module and bool(info.get("version")))
        return _entry(name, None, "unmapped")

    def locate(self, name, path):
        if name.startswith("relay/"):
            return self.relay(name)
        if name == ALLOCATOR_NOTICE:
            # The EXE's checkout can differ from this asset checkout. The
            # notice keeps its repository-relative path inside the ZIP.
            text = path.read_bytes() if _present(path) else b""
            valid = b"MIT License" in text and b"Copyright" in text
            return _entry(name, name, "notice_record" if valid else "incomplete")
        if name == "empire-client.exe":
            return self.link(["crates/empire-client/src/main.rs", "crates/empire-client/Cargo.toml",
                              PACKAGE + "build.ps1"], "Cargo.lock", "build_record")
        if name in {FONT, FONT_NOTICE}:
            source = GEN + "interface/fonts/empire-serif.woff2"
            recipe = "tools/font-subset/subset_display_font.py"
            # A partial inventory may have only the recipe, not a shipped notice.
            if FONT_NOTICE not in self.files:
                return self.link(source, recipe)
            note = GEN + "interface/fonts/NotoSerifSC-OFL.txt"
            shipped = self.files[FONT_NOTICE]
            present = self.has(note) and _present(shipped)
            text = shipped.read_bytes() if present else b""
            return self.link([source, recipe], note, "notice_record", valid=(
                b"Noto Serif SC" in text and b"SIL OPEN FONT LICENSE" in text
                and text == (self.root / note).read_bytes()))
        if name.startswith("hud/"):
            source = "crates/empire-hud/src/webview/web/" + name[4:]
            return self.link(source, PACKAGE + "package.py",
                             "build_record" if name.endswith((".js", ".css", ".html")) else "runtime_only")
        if not name.startswith("assets/"):
            return _entry(name, None, "unmapped")
        file = name[7:]
        master = ASSETS + file
        # Unpacked PNGs can be read again in a later process after the build.
        # Do not certify a changed source or a since-removed checkout mapping.
        if file.endswith(".png") and (source := source_name(file)):
            if path.absolute() == (self.root / source).absolute() and self.checkout.fallback(file) is None:
                raise ValueError(f"Checkout PNG selection changed: {file}. {RESYNC}")
        if file.startswith("audio/"):
            return self.audio(file[6:], path)
        if file.startswith("ui/cursors/"):
            item = file.removeprefix("ui/cursors/")
            return self.link(master, CURSORS, "runtime_only", item == "cursors.json" or item in self.cursors)
        if match := re.fullmatch(r"materials/([\w-]+)/([\w-]+)\.(?:png|ktx2)", file):
            return self.material(*match.groups())
        if match := re.fullmatch(r"materials/trims/([a-z0-9_]+)/([a-z_]+)\.(?:png|ktx2)", file):
            folder = TERRAIN + "trims/" + match[1] + "/"
            return self.link([folder + match[2] + ".png", CONVERT + "materials.ts"], folder + "layout.json")
        if re.fullmatch(r"vat/[\w-]+/[\w.-]+", file):
            return self.animation(file)
        if file.startswith(("models/", "patina/assets/")) and file.endswith((".glb", ".png")):
            return self.model(file, path.absolute() != (self.root / master).absolute())
        converter = CONVERT + "v2-textures.ts"
        if file == "texture-formats.json":
            sources = [converter]
            if path.absolute() != (self.root / master).absolute():
                sources += [master, PACKAGE + "compact.py"]
            return self.link(sources, MAPPING, valid=bool(self.mapping))
        if file.endswith(".glb.meta"):
            model = file.removesuffix(".meta")
            return self.link([ASSETS + model, converter], MAPPING,
                             valid=model in self.mapping and "assets/" + model in self.files)
        if file.startswith("textures/") and file.endswith(".ktx2"):
            parents = sorted(self.textures[file])
            return self.link([*(ASSETS + model for model in parents), converter], MAPPING,
                             valid=bool(parents))
        if re.fullmatch(r"textures/fallback/[a-f0-9]{64}\.png", file):
            parents = sorted(self.textures[file])
            return self.link([*(ASSETS + model for model in parents), converter, PACKAGE + "compact.py"],
                             MAPPING, valid=bool(parents))
        return _entry(master, None, "unmapped")


def _runtime_history(root, files, entries):
    """Add immutable runtime references, not inferred authors or licenses.

    These three local revisions introduced/replaced the respective files.
    A shallow clone, changed payload or missing object keeps the ordinary
    runtime_only row. Never fetch historical material during a package build.
    """
    if not (root / ".git").exists():
        return
    requests = []
    for key, entry in entries.items():
        source = entry["source"]
        if entry["status"] != "runtime_only" or not isinstance(source, str):
            continue
        if not re.fullmatch(r"[\w./ -]+", source):
            continue
        if source.startswith(ASSETS + "ui/cursors/"):
            commit = "5a785632e21d747752fa68f8d50f01089a8119f3"
        elif source.startswith(ASSETS + "audio/music/") and source.endswith(("/peace_1.ogg", "/peace_2.ogg")):
            commit = "cd8d45f608bfd5e0d4e401a7fa4733d4118e51bd"
        elif source.startswith((ASSETS + "audio/voices/", ASSETS + "audio/music/")):
            commit = "233f8d428e3d2467c7cf583ecf8631a0119d09c2"
        else:
            continue
        requests.append((key, f"{commit}:{source}\n".encode("utf8")))
    if not requests:
        return
    try:
        data = subprocess.run(
            ["git", "--no-optional-locks", "cat-file", "--batch"], cwd=root,
            input=b"".join(query for _, query in requests),
            env={**os.environ, "GIT_NO_LAZY_FETCH": "1", "GIT_NO_REPLACE_OBJECTS": "1"},
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, check=True, timeout=30,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout
    except (OSError, subprocess.SubprocessError):
        return
    cursor = 0
    for key, query in requests:
        end = data.find(b"\n", cursor)
        if end < 0:
            break
        header = data[cursor:end]
        cursor = end + 1
        if header == query[:-1] + b" missing":
            continue
        match = re.fullmatch(rb"([0-9a-f]{40}) blob (\d{1,18})", header)
        if not match:
            break
        end = cursor + int(match[2])
        if data[end:end + 1] != b"\n":
            break
        try:
            exact = files[key].read_bytes() == data[cursor:end]
        except OSError:
            exact = False
        if exact:
            ref = entries[key]
            ref["source"] = [ref["source"], "git:blob:" + match[1].decode("ascii")]
        cursor = end + 1


def source_index(root: Path, files: dict[str, Path]) -> dict:
    """Map one row per input. Unknown files must never disappear from the report."""
    if any(not name or ":" in name or "\\" in name or
           any(segment in ("", ".", "..") for segment in name.split("/")) for name in files):
        raise ValueError("Expected relative POSIX archive names")
    index = _Index(root, files)
    result = {}
    for name, path in sorted(files.items()):
        result[name] = index.locate(name, path)
        if not _present(path):
            result[name]["status"] = "incomplete"
    _runtime_history(root, files, result)
    return result
