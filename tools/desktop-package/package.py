"""Stream the desktop-only runtime to a ZIP64 container. Invoked under cli.mjs's exclusive lease."""
import json
import os
from pathlib import Path
import posixpath
import re
import shutil
import struct
import subprocess
import sys
from tempfile import mkdtemp, NamedTemporaryFile
from urllib.parse import unquote
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile

from checkout_png import ASSETS, CheckoutPng, reject_link

# WebView2's three virtual hosts are defined in empire-hud/src/webview/native.rs.
TREES = {
    "assets": ASSETS.rstrip("/"),
    "hud": "crates/empire-hud/src/webview/web",
    "ui/fonts": "packages/assets-gen/interface/fonts",
}
RUNTIME_TYPES = {".glb", ".bin", ".ktx2", ".png", ".ogg", ".meta", ".json", ".jpg", ".webp"}
WEB_TYPES = {".css", ".js", ".mjs", ".html", ".woff2", ".webp", ".jpg", ".png", ".svg", ".json"}
SCORE_NOTES = "assets/audio/music/STANDARDS.txt"
FONT_NOTICE = "ui/fonts/NotoSerifSC-OFL.txt"
TERRAIN_LAYERS = (
    "terrain_grass", "terrain_dirt_road", "terrain_forest_floor", "terrain_gravel",
    "terrain_steppe_turf", "terrain_dry_track", "terrain_dry_rock",
    "terrain_frost_litter", "terrain_north_rock", "terrain_tropical_gravel",
)
DEFLATE = {".glb", ".exe", ".json", ".meta", ".css", ".js", ".html", ".svg"}
RELAY_FILES = {"relay/node.exe", "relay/server.cjs", "relay/NODE-LICENSE.txt", "relay/THIRD-PARTY-NOTICES.txt"}
RELAY_MODULES = json.loads(Path(__file__).with_name("relay-runtime.json").read_bytes())
RELAY_FILES.update(f"relay/node_modules/{module}/{file}" for module, paths in RELAY_MODULES.items() for file in paths)


def relay_inputs(scratch=None):
    """Check in memory, or stage in the same recovery area as the game EXE."""
    command = [os.environ["EMPIRE_PACKAGE_NODE"], str(Path(__file__).with_name("relay.mjs"))]
    if scratch is None:
        subprocess.run(command, check=True)
        return
    subprocess.run([*command, str(scratch / "relay")], check=True)
    names = RELAY_FILES | ({"relay/public.txt"} if "EMPIRE_PUBLIC_RELAY" in os.environ else set())
    for name in names:
        reject_link(scratch / name)
        if not (scratch / name).stat().st_size:
            raise ValueError(f"Empty LAN relay file: {name}")
    return {name: scratch / name for name in sorted(names)}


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
            if name.startswith(".") or name in {"review.png", "preview.png"}:
                continue
            archive_name = target + "/" + path.relative_to(folder).as_posix()
            if path.suffix.lower() not in types and archive_name not in (SCORE_NOTES, FONT_NOTICE):
                continue
            reject_link(path)
            files[archive_name] = path
    if len(files) == before:
        raise ValueError(f"No runtime files in {folder} (required for {target}/)")


def raise_error(error):
    raise error


def build_notices(*checkouts):
    """Prefer the executable's checkout; older checkouts can predate this local patch."""
    from sources import ALLOCATOR_NOTICE
    for checkout in checkouts:
        path = checkout / ALLOCATOR_NOTICE
        if path.exists():
            for entry in (path.parent.parent, path.parent, path):
                reject_link(entry)
            if not path.is_file() or not path.stat().st_size:
                raise ValueError(f"Invalid dependency notice: {path}")
            return {ALLOCATOR_NOTICE: path}
    return {}


def unit_variants(unit, catalog, bakes):
    """Mirror the complete casts in actors::unit_look and the six kits in actors::colours."""
    yield unit  # The original remains the runtime fallback for an incomplete or failed kit.
    pair = (unit + "_man", unit + "_woman")
    if all(name in bakes and name in catalog for name in pair):
        yield from pair
    for style in ("west_europe", "steppe_nomad"):
        roles = {"spearman": "spearman", "knight": "heavy_cavalry"}
        if style == "west_europe":
            roles["archer"] = "archer"
        else:
            roles["scout_cavalry"] = "light_cavalry"
        for base, role in roles.items():
            if unit == f"v2_{base}_{style}":
                kit = f"v2_standard_bearer_{role}_{style}"
                if kit in bakes and kit in catalog:
                    yield kit


def runtime_model_paths(root, mappings):
    """Mirror the normal actor, state, and terrain lookups on the full inventory, before filtering."""
    assets = root / ASSETS
    frozen = json_data(root / "crates/empire-client/src/host/registry.generated.json")
    pack = json_data(root / "packages/data/src/packs/desktop/content.json")
    defs = {d["id"]: d for d in frozen["entities"] + pack["entities"]}
    civs = {c["id"]: c for c in frozen["civilizations"] + pack["civilizations"]}
    rules = next(a["params"] for t in pack["triggers"] for a in t["actions"] if a["type"] == "civilization_mechanics")
    styles = {c["archStyle"] for c in civs.values()}
    catalog = {p.stem for p in (assets / "models/v2").glob("*.glb")}
    catalog.update(Path(name).stem for name in mappings if name.startswith("models/v2/"))
    bakes = {p.parent.name for p in (assets / "vat").glob("*/vat.json")}
    results = set()

    def model(id):
        results.add(f"models/v2/{id}.glb")

    def vat(id):
        for name in unit_variants(id, catalog, bakes):
            model(name)
            results.update(f"vat/{name}/{file}" for file in ("vat.json", "positions.png", "normals.png"))

    def variants(key):
        return ("v2_" + key + suffix for suffix in ("", "_v2", "_v3"))

    def actor(id, key, style):
        region = f"v2_{key}_{style}"
        neutral = "v2_" + key
        for name in ((region, neutral) if style else (neutral,)):
            if name in bakes:
                vat(name)
                return
        if key in {"pine_tree", "oak_tree", "palm_tree", "sakura_tree", "bamboo_grove"}:
            # Match canopy::tree_model. The generic broadleaf resource supplies
            # the oak/birch fallback; the other stands have their own poses.
            trees = ("birch_tree", "oak_tree") if key == "oak_tree" else (key,)
            for tree in trees:
                for name in variants(tree):
                    if name in catalog:
                        model(name)
                        if name + "_lod1" in catalog:
                            model(name + "_lod1")
            return
        if key in {"trade_cart", "steppe_camp_wagon"}:
            ox = f"v2_ox_cart_{style}"
            name = ox if style and ox in catalog else "v2_cart"
        elif key in {"rich_stone_mine", "rich_gold_mine", "stone_mine", "gold_mine", "berry_bush"}:
            name = neutral if neutral in catalog else "v2_" + key.removeprefix("rich_")
        else:
            name = region if style else neutral
            if style and key == "town_center":
                for age in ("feudal", "castle"):
                    if f"{region}_{age}" in catalog:
                        model(f"{region}_{age}")
                name += "_dark"
        if name in catalog:
            model(name)
            if style and key == "house":
                for suffix in ("tier1", "tier3", "v2", "v3"):
                    if name + "_" + suffix in catalog:
                        model(name + "_" + suffix)
            return
        nature = f"models/nature/{key}.glb"
        if (assets / nature).is_file():
            results.add(nature)
            return
        # Missing building placeholders and missing neutral entities do not request another model.
        if not style or id in placeholder:
            return
        cavalry = "steppe_mangudai" if style == "steppe_nomad" else "knight"
        roles = (("villager", ("villager",)),
                 (cavalry, ("cavalry", "knight", "horse", "paladin", "mangudai", "hussar", "camel", "cataphract", "dragoon")),
                 ("archer", ("archer", "bow", "crossbow", "skirmisher", "javelin")), ("spearman", ("spear", "pike", "halberd")))
        role = next((role for role, words in roles if any(w in key for w in words)), "shield_swordsman")
        last = "v2_steppe_mangudai_steppe_nomad" if cavalry != "knight" else "v2_knight_west_europe"
        for candidate in (f"v2_{role}_{style}", f"v2_{role}_west_europe", last):
            if candidate in bakes:
                vat(candidate)
                break

    placeholder = {d["id"] for d in frozen["entities"] if d["kind"] == "building"}
    aliases = rules.get("definitionAliases", {}).get("entities", {})
    owners = (*sorted(styles), None)
    # Both official rulesets can be loaded from saves. Units can change owners;
    # buildings cannot be converted by monks. Keep each ruleset's permitted
    # architecture for buildings, notably the two original Ironforge save IDs.
    building_styles = {}
    base_ids = {entity["id"] for entity in frozen["entities"]}
    for era_civs, era_ids in ((frozen["civilizations"], base_ids), (civs.values(), defs.keys() - aliases.keys())):
        faction_buildings = {
            civ["id"]: {civ.get("uniqueBuildingId"), *civ.get("extraUniqueBuildingIds", [])}
            for civ in era_civs
        }
        all_exclusive = set().union(*faction_buildings.values())
        for civ in era_civs:
            unavailable = set(civ["disabledEntityIds"]) | (all_exclusive - faction_buildings[civ["id"]])
            for entity_id in era_ids - unavailable:
                if defs[entity_id]["kind"] == "building":
                    building_styles.setdefault(entity_id, set()).add(civ["archStyle"])
    for id, definition in defs.items():
        canonical = aliases.get(id, id)
        visual = defs[canonical].get("visualAssetKey") or canonical
        owner_styles = (*building_styles.get(id, ()), None) if definition["kind"] == "building" else owners
        # Sacred-site and trade-route control live in separate fields; relics are
        # picked up/deposited, not reassigned to a faction. None has a train/build route.
        if definition.get("isTradeWaystation") or {"sacred_site", "relic"} & set(definition.get("tags", [])):
            owner_styles = (None,)
        # Saves/pregenerated matches can keep entities unavailable to their current owner.
        # The two compact keys cover both full opening/resolved content and sparse remembered views.
        for style in owner_styles:
            dedicated = f"v2_{id}_{style}"
            has_own = style and (dedicated in catalog or dedicated in bakes)
            for key in ({id} if has_own else {id, visual}):
                actor(id, key, style)

    # Captives and building-state substitutions do not travel through unit_model.
    vat("v2_captive")
    for stem in catalog:
        if match := re.fullmatch(r"(.+)_(?:stage[1-9][0-9]*|cold)", stem):
            if f"models/v2/{match[1]}.glb" in results:
                model(stem)
    for cid, rule in rules["civilizations"].items():
        if rule.get("mechanics", {}).get("ward"):
            for condition in ("complete", "incomplete"):
                name = f"v2_ward_{condition}_{civs[cid]['archStyle']}"
                if name in catalog:
                    model(name)

    # Battlefield dressing uses these three together whenever decorations are non-empty.
    model("v2_rock")
    model("v2_shrub")
    # Working yards and regional age complexes are scenery, not simulation definitions.
    for prop in ("barrel", "fence", "cart", "cargo_wheat", "haystack", "cargo_stone", "cargo_logs"):
        name = "v2_" + prop
        if name in catalog:
            model(name)
    for style in styles:
        # The street layout and a yard's address choose these *after* the
        # ordinary actor lookup (actors/identity.rs). A compact shop is solid
        # across the two walkable centre tiles of a through market.
        for name in (f"v2_market_{style}_through", f"v2_lumber_camp_{style}_v2"):
            if name in catalog:
                model(name)
        for hall in ("treasury_vault", "monastery", "guild_hall", "arsenal", "university",
                     "barracks", "stone_gate", "watch_tower", "market", "keep_tower"):
            name = f"v2_{hall}_{style}"
            if name in catalog:
                model(name)
    if "v2_market_west_europe_arcade" in catalog:
        model("v2_market_west_europe_arcade")
    results.add("models/props/prop_waystone_milestone.glb")
    # Bridges can enter in four-map/lobby, via another seeded map, or from an existing map/save.
    results.update(f"models/props/{p}.glb" for p in ("prop_stone_arch_bridge", "prop_bridge_wood", "prop_bamboo_bridge"))
    # This dedicated kit lists only pieces picked by the in-game street and lot
    # generators. Shared PNGs follow the GLBs through glb_dependencies below.
    kit = json_data(root / "packages/assets-gen/blender/v2/authoring/ward/assets/manifest.json")
    for piece in kit["models"]:
        path = piece["url"].removeprefix("/assets/")
        results.add(path if path.startswith("models/props/") else "patina/assets/" + path)
    for prop in ("reed_clump", "pebble_shore", "layered_cliff_straight", "gold_vein_outcrop", "tall_grass_clump", "island_edge_shrub"):
        for name in variants(prop):
            model(name if name in catalog else "v2_" + prop)
    # The lab's AnimationGraph loads six clips BEFORE checking whether the lab is active.
    results.add("models/units/villager.glb")
    return results


def glb_dependencies(path, relative, mappings):
    """Resolve URI dependencies and the image substitutions used by MappedGltfLoader."""
    with path.open("rb") as source:
        header = source.read(20)
        magic, version, size, json_size, chunk = struct.unpack("<4sIII4s", header)
        if (magic, version, chunk) != (b"glTF", 2, b"JSON") or size != path.stat().st_size:
            raise ValueError(f"Invalid GLB header: {path}")
        doc = json.loads(source.read(json_size))
        for resource in [*doc.get("buffers", []), *doc.get("images", [])]:
            uri = resource.get("uri")
            if uri and not uri.startswith("data:"):
                yield posixpath.normpath(posixpath.join(posixpath.dirname(relative), unquote(uri)))
        if not mappings:
            return
        bin_size, chunk = struct.unpack("<I4s", source.read(8))
        if chunk != b"BIN\0":
            raise ValueError(f"Expected embedded GLB buffer in {path}")
        bin_start = source.tell()

        # A missing/stale replacement leaves the original embedded PNG in use (also the
        # non-BC GPU path). Neither the mapping's external PNG nor its auxiliary maps
        # are loaded. Match the source's PNG chunk signatures, not its export filename.
        images = doc.get("images", [])
        for entry in mappings:
            index = entry["imageIndex"]
            if index >= len(images):  # Stale mapping from a previous export.
                continue
            image = images[index]
            if "bufferView" not in image or not any(mapped_slot(doc, site, index) for site in entry["uses"]):
                continue
            view = doc["bufferViews"][image["bufferView"]]
            offset, length = view.get("byteOffset", 0), view["byteLength"]
            if offset + length > bin_size:
                raise ValueError(f"Image outside GLB buffer: {path}")
            source.seek(bin_start + offset)
            if png_signature(source.read(length)) == entry["pngChunks"]:
                yield entry["ktx2"]


def mapped_slot(doc, site, index):
    if site["materialIndex"] >= len(doc.get("materials", [])):
        return False
    value = doc["materials"][site["materialIndex"]]
    for key in site["slot"].split("."):
        value = value.get(key, {})
    return "index" in value and doc["textures"][value["index"]].get("source") == index


def png_signature(data):
    if not data.startswith(b"\x89PNG\r\n\x1a\n"):
        return None
    cursor, crcs = 8, []
    while cursor < len(data):
        size = int.from_bytes(data[cursor:cursor + 4], "big")
        crc = cursor + 8 + size
        if crc + 4 > len(data):
            return None
        crcs.append(data[crc:crc + 4].hex())
        cursor = crc + 4
    return "".join(crcs)


def freeze_hud(inventory, folder):
    # The WebView tree stays editable during a long release. Follow imports, pack
    # and hash the very same bytes, not a later mix of pages and modules.
    from release_support import stamp
    from friend_config import configure
    originals = {name: path for name, path in inventory.items() if name.startswith("hud/")}
    before = {name: stamp(path) for name, path in originals.items()}
    for name, source in originals.items():
        target = folder / name
        target.parent.mkdir(parents=True, exist_ok=True)
        with source.open("rb") as src, target.open("xb") as dst:
            shutil.copyfileobj(src, dst)
        inventory[name] = target
    for name, path in originals.items():
        if stamp(path) != before[name] or inventory[name].stat().st_size != before[name][0]:
            raise ValueError(f"HUD changed during snapshot: {name}")
    configure(folder / "hud/lobby.html")


def inputs(root, *, release_bc=False, hud_snapshot=None):
    inventory = {}
    for target, relative in TREES.items():
        add_tree(inventory, root / relative, target, RUNTIME_TYPES if target == "assets" else WEB_TYPES)
    if hud_snapshot is not None:
        freeze_hud(inventory, hud_snapshot)
    files = {}
    selected = {}
    checkout = CheckoutPng(root)

    def require(name):
        path = inventory.get(name)
        # Preserve runtime names and let real files win. Only resolve missing
        # PNGs selected by the loader; never enumerate the index into a build.
        if path is None and name.startswith("assets/") and name.endswith(".png"):
            path = checkout.fallback(name[7:])
            if path is not None:
                inventory[name] = path
        info = path.stat() if path else None
        if not info or not info.st_size:
            raise ValueError(f"Desktop runtime is incomplete: {name}. Build/populate this checkout's assets before compiling.")
        selected.setdefault(name, (info.st_size, info.st_mtime_ns))
        files[name] = path
        return path

    def asset(relative):
        return require("assets/" + relative)

    # The lobby and the battle HUD are self-contained modules. Follow their
    # literal links, including the optional field review, not the retired
    # gallery or the browser client's generated PNG and portrait inventories.
    require("ui/fonts/empire-serif.woff2")
    require(FONT_NOTICE)
    pending = ["hud/index.html", "hud/lobby.html"]
    references = {
        ".html": r'''(?:src|href)=["'](?:\./)?([\w./-]+\.(?:js|css))["']''',
        ".js": r'''(?:\bfrom\s*|\bimport\s*\(?\s*)["']\./([\w./-]+\.js)["']''',
    }
    while pending:
        name = pending.pop()
        if name in files:
            continue
        page = require(name)
        if page.suffix in references:
            links = re.findall(references[page.suffix], page.read_text(encoding="utf-8"))
            pending.extend(posixpath.join(posixpath.dirname(name), link) for link in links)
    stylesheets = [path for name, path in files.items() if name.startswith("hud/") and name.endswith(".css")]
    for css in stylesheets:
        for relative in re.findall(r"https://ui\.empire/([\w./-]+)", css.read_text(encoding="utf-8")):
            require("ui/" + relative)

    mapping = json_data(asset("texture-formats.json"))
    if mapping["schemaVersion"] != 1 or not mapping["models"]:
        raise ValueError("Unsupported or empty desktop texture mapping")
    for required in ("models/v2/v2_town_center_west_europe_dark.glb", "vat/v2_villager_west_europe/vat.json"):
        asset(required)
    wanted = runtime_model_paths(root, mapping["models"])
    # Do not use the authoring manifest as a shipping list. Models the desktop loader
    # never requests must not pull in their textures, VAT, or Bevy loader settings.
    for relative in sorted(wanted):
        path = asset(relative)
        if not relative.endswith(".glb"):
            continue
        mapped = mapping["models"].get(relative)
        if mapped or "assets/" + relative + ".meta" in inventory:
            asset(relative + ".meta")
        for dependency in glb_dependencies(path, relative, mapped["images"] if mapped else []):
            asset(dependency)

    # Terrain uses pre-mipped BC7 on supported adapters and PNG elsewhere.
    # Match empire_render::terrain::palette. Only four are bound on any map.
    for layer in TERRAIN_LAYERS:
        for channel in ("basecolor", "normal", "orm"):
            key = f"materials/{layer}/{channel}"
            name = f"assets/{key}.png"
            needed_elsewhere = name in files
            png, texture = asset(key + ".png"), asset(key + ".ktx2")
            if release_bc and not needed_elsewhere:
                from compact import verified_ground
                if verified_ground(png, texture, channel):
                    del files[name]
    for cursor in json_data(asset("ui/cursors/cursors.json")).values():
        for size in ("file32", "file48"):
            asset("ui/cursors/" + cursor[size])
    sounds = json_data(asset("audio/manifest.json"))["events"]
    music = json_data(asset("audio/music/cues.json"))["cues"]
    require(SCORE_NOTES)
    if not sounds or not music:
        raise ValueError("Desktop audio catalogue has no events or cues")
    for event in sounds.values():
        for clip in event["variants"]:
            asset("audio/" + clip)
    for cue in music:
        asset("audio/" + cue["file"])
    # Selection itself reads the GLBs, mapping and HUD. A concurrent model export
    # can otherwise select the old KTX dependencies for a new model *before*
    # the later packing/ZIP guards start tracking files.
    for name, before in selected.items():
        info = inventory[name].stat()
        if before != (info.st_size, info.st_mtime_ns):
            raise ValueError(f"Source changed while selecting desktop resources: {name}")
    return files


def write_zip(target, files, *, expected=None):
    """The same ZIP64 writer accepts a real file or a seekable size-counting stream."""
    with ZipFile(target, "w", compression=ZIP_STORED, allowZip64=True) as output:
        for name, path in files.items():
            original = path.stat()
            if expected is not None and expected[name] != (original.st_size, original.st_mtime_ns):
                raise ValueError(f"Input changed after recording its digest: {name}")
            method = ZIP_DEFLATED if name.startswith("relay/") or path.suffix.lower() in DEFLATE else ZIP_STORED
            # zlib-ng's level 1 can expand the already-compressed PNG payloads
            # in GLBs. Change only ZIP compression, not the GLB or its PNG CRCs:
            # the host checks those before substituting BC7 textures.
            level = 9 if name.startswith("relay/") else 4 if path.suffix.lower() == ".glb" else 1
            output.write(path, name, compress_type=method, compresslevel=level if method == ZIP_DEFLATED else None)
            current = path.stat()
            if (current.st_size, current.st_mtime_ns) != (original.st_size, original.st_mtime_ns):
                raise ValueError(f"Input changed while archiving: {path}")
        return output.infolist()


def archive(destination, files, *, fresh=False, expected=None):
    destination.parent.mkdir(exist_ok=True, parents=True)
    # Same-volume temporary file keeps an existing ZIP intact on disk-full, read errors, or cancellation.
    with NamedTemporaryFile(prefix=destination.stem+"-", suffix=".partial", dir=destination.parent, delete=False) as temp:
        candidate = Path(temp.name)
    try:
        write_zip(candidate, files, expected=expected)
        with ZipFile(candidate) as verify:
            if set(verify.namelist()) != files.keys() or any(
                item.file_size != files[item.filename].stat().st_size for item in verify.infolist()
            ):
                raise ValueError("ZIP central directory does not match the packaged files")
        if fresh:
            # On Windows, rename refuses a late collision even after mkdir reserved the run.
            os.rename(candidate, destination)
        else:
            os.replace(candidate, destination)
    finally:
        candidate.unlink(missing_ok=True)


def main(root, build, target, output=None, *, bc=False, png=False):
    from release_support import start
    def matches(*paths):
        return root == build or all((build / p).is_file() and (root / p).read_text(encoding="utf8") ==
                                    (build / p).read_text(encoding="utf8") for p in paths)

    version = json_data(root / "package.json")["version"]
    if not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+(?:[-+][a-zA-Z0-9.+-]+)?", version):
        raise ValueError(f"Invalid package version: {version}")
    work = root / "tmp/task-286"
    work.mkdir(parents=True, exist_ok=True)
    scratch = Path(mkdtemp(dir=work, prefix="portable-"))
    suffix = "-bc" if bc else "-png" if png else ""
    destination = (output or root / "dist/desktop") / f"ProjectEmpire-{version}-win64{suffix}.zip"
    try:
        files = inputs(root, release_bc=bc and matches("crates/empire-render/src/terrain.rs"),
                       hud_snapshot=scratch / "snapshot")
        files.update(build_notices(build, root))
        size = sum(path.stat().st_size for path in files.values())
        print(f"[desktop-package] Verified {len(files):,} resource files / {size/2**30:.2f} GiB before Cargo", flush=True)
        params = start(root, build, version, bc, png=png)
        (scratch / "origin.json").write_text(json.dumps(params), encoding="utf-8")
        files.update(relay_inputs(scratch))
        if output is not None:
            output.mkdir(parents=True, exist_ok=False)
        # A different build checkout can predate the new decoders. Never install
        # an archive that its executable cannot open; retain the old layout then.
        codecs = ("crates/empire-client/src/host/texture_mapping.rs",
                  "crates/empire-client/src/host/texture_mapping/frame.rs",
                  "crates/empire-client/src/host/texture_mapping/transport.rs",
                  "crates/empire-client/src/host/texture_mapping/portable.rs",
                  "crates/empire-client/src/host/texture_mapping/motion.rs",
                  "crates/empire-client/src/host/texture_mapping/motion/compact.rs",
                  "crates/empire-render/src/vat.rs")
        modern = matches(*codecs)
        if png and not matches("crates/empire-client/src/host/texture_mapping.rs",
                               "crates/empire-client/src/host/texture_mapping/portable.rs",
                               "crates/empire-render/src/terrain.rs"):
            raise ValueError("The PNG package requires matching model and terrain loaders.")
        if bc or png or modern:
            from compact import prepare
            files = prepare(files, png_signature, scratch / "runtime", universal=not bc,
                            png_only=png, pack_vat=modern, pack_models=modern)
        if not modern:
            print("[desktop-package] Different runtime decoders: retaining standard GLBs and VAT PNGs.", flush=True)
        if output is not None:
            (scratch / "fresh-output").touch()
        manifest = {name: str(path) for name, path in files.items()}
        (scratch / "inputs.json").write_text(json.dumps(manifest), encoding="utf-8")
        subprocess.run(["pwsh.exe", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
                        "-File", str(Path(__file__).with_name("build.ps1")), "-BuildCheckout", str(build),
                        "-SharedTarget", str(target), "-Scratch", str(scratch), "-Destination", str(destination),
                        "-Python", sys.executable], check=True)
    finally:
        if (scratch / "cleanup.pending").exists():
            print(f"[desktop-package] Shared-cache restore did not finish. Saved output retained at {scratch}", file=sys.stderr)
            print('Recover without Cargo or ZIP from this checkout:\n'
                  '  node tools/job-lock/cli.mjs run --name portable-cleanup --exclusive -- '
                  'pwsh.exe -NoProfile -ExecutionPolicy Bypass -File tools/desktop-package/build.ps1 '
                  f'-RecoverOnly -Scratch "{scratch}"', file=sys.stderr)
        elif (scratch / "archive.pending").exists():
            print(f"[desktop-package] Archive failed. Kept built exe and manifest at {scratch}; retry the archive without Cargo:\n"
                  f'  "{sys.executable}" "{Path(__file__).resolve()}" --archive "{scratch}" "{destination}"', file=sys.stderr)
            shutil.rmtree(scratch / "previous")
        else:
            shutil.rmtree(scratch)
    print(f"[desktop-package] {destination} ({destination.stat().st_size/2**30:.2f} GiB)")


if __name__ == "__main__":
    bc = sys.argv[1] == "--bc"
    png = sys.argv[1] == "--png"
    if bc or png:
        from compact import prepare
        sys.argv.pop(1)
        if sys.argv[1] in ("--bc", "--png"):
            raise ValueError("Choose only one texture profile")
    if sys.argv[1] == "--assets-dir":
        from compact import prepare
        prepare(inputs(Path(sys.argv[2]).resolve(strict=True), release_bc=bc), png_signature, Path(sys.argv[3]),
                deploy=True, universal=not bc, png_only=png, pack_vat=True, pack_models=True)
    elif sys.argv[1] == "--check":
        relay_inputs()
        verified = inputs(Path(sys.argv[2]).resolve(strict=True), release_bc=bc)
        verified.update(build_notices(Path(sys.argv[2])))
        if bc or png:
            prepare(verified, png_signature, universal=png, png_only=png)
        print(f"[desktop-package] Verified {len(verified):,} runtime files from the checkout; no Cargo or ZIP")
    elif sys.argv[1] == "--archive":
        from release_support import finish
        scratch, destination = map(Path, sys.argv[2:])
        sources = {name: Path(path) for name, path in json_data(scratch / "inputs.json").items()}
        members = {"empire-client.exe": scratch / "empire-client.exe", **sources}
        # Recovery areas from earlier packagers predate the support manifest.
        # Never relabel an older executable with this checkout's current commit.
        if (scratch / "origin.json").is_file():
            members, stamps = finish(scratch, members)
        else:
            print("[desktop-package] Legacy recovery: no version claim was added", file=sys.stderr)
            stamps = None
        archive(destination, members, expected=stamps, fresh=(scratch / "fresh-output").exists())
    else:
        root, build, target, *output = map(Path, sys.argv[1:])
        main(root.resolve(strict=True), build.resolve(strict=True), target.resolve(), *output, bc=bc, png=png)
