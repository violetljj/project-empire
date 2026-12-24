"""Author the registered slice buildings and pack their desktop atlases.

Pass explicit model IDs after Blender's -- separator. --source-root retains the
unpacked models for assets:inspect. Atlas output uses the registered desktop IDs.
"""

import argparse
from datetime import datetime, timezone
import importlib
import json
from pathlib import Path
import sys
from tempfile import NamedTemporaryFile, TemporaryDirectory

import bpy

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from building_single_mesh import MILL_DRIVES, atlas_building
import artisan_production
import artisan_exchange
from task269_atlases import limit_material_atlases
from finish import (attach_geometry_ao, bake_scene_geometry, bake_surface_repeats,
                    export_glb, glb_document, join_architecture, verify_glb)


ATLAS = HERE / "authoring/building-atlases"
WORKSHOPS = {
    "v2_castle_west_europe": ("task263_castle", "build"),
    "v2_landmark_castle_eco_west_europe": ("task263_eco", "build"),
    "v2_monastery_steppe_nomad": ("task263_monastery", "build"),
    "v2_wonder_west_europe": ("task263_cathedral", "build"),
}
WORKSHOPS.update({
    "v2_stable_nordic_viking": ("task285_markets", "stable"),
    "v2_market_nordic_viking": ("task285_markets", "market"),
    "v2_neutral_market": ("task285_markets", "neutral_market"),
    "v2_trade_waystation": ("task286_waystation", "build"),
    "v2_mead_hall_nordic_viking": ("task274_pilot_buildings", "mead_hall"),
    "v2_bellows_foundry_ironforge_guild": ("task280_hot_foundry", "build"),
    "v2_bellows_foundry_ironforge_guild_cold": ("task280_hot_foundry", "build_cold"),
    "v2_farm_meso_sun": ("task274_pilot_buildings", "farm"),
})
for style, module, keys in (
    ("west_europe", "task263_west_military",
     ("siege_workshop", "keep_tower", "chapter_house", "jousting_arena", "landmark_castle_mil")),
    ("west_europe", "task263_west_civic",
     ("monastery", "university", "guild_hall", "treasury_vault", "trade_waystation", "field_stakes")),
    ("steppe_nomad", "task263_steppe_military",
     ("castle", "siege_workshop", "khan_ger_fort", "landmark_castle_mil", "field_stakes")),
    ("steppe_nomad", "task263_steppe_civic",
     ("university", "guild_hall", "treasury_vault", "trade_waystation", "landmark_castle_eco")),
    ("west_europe", "task263_west_imperial",
     ("arsenal", "stone_bastion", "landmark_imperial_eco", "landmark_imperial_mil", "dock", "harbor_fort")),
    ("steppe_nomad", "task263_steppe_water", ("harbor_fort", "dock", "stone_bastion", "arsenal")),
    ("steppe_nomad", "task263_steppe_imperial", ("wonder", "landmark_imperial_mil")),
    ("steppe_nomad", "task263_caravan", ("landmark_imperial_eco",)),
    ("east_asia", "task271_east_buildings", ("ward_gate", "house")),
    ("desert_oasis", "task271_desert_buildings", ("oasis_well", "market")),
):
    WORKSHOPS.update({f"v2_{key}_{style}": (module, key) for key in keys})


WORKSHOPS.update({
    "v2_theodosian_bastion_byzantine_med": ("task274_fourth_buildings", "triple_wall"),
    "v2_monastery_byzantine_med": ("task274_fourth_buildings", "monastery"),
    "v2_timber_rail_depot_ironforge_guild": ("task274_fourth_buildings", "track"),
})


artisan_production.install(sys.modules[__name__])
artisan_exchange.install(sys.modules[__name__])
FITTED = artisan_production.RECIPES.keys() | artisan_exchange.RECIPES.keys()


def native_assemblies():
    # Do not let this legacy entry point overwrite the newer, packed source
    # with one of the old silhouette studies. Keep other workshops intact.
    from boroughs.publish import identifiers
    return dict(identifiers())


def registered_buildings():
    assemblies = native_assemblies()
    entries = {entry["id"]: entry for entry in json.loads((ATLAS / "manifest.json").read_text("utf8"))}
    # The first two cultures use the slice registry, not the expansion list.
    base = HERE.parents[2] / "client/public/assets/models/v2/manifest.json"
    for entry in json.loads(base.read_text("utf8"))["models"]:
        if entry["id"] in FITTED or entry["id"] in assemblies:
            entries.setdefault(entry["id"], entry)
    return entries


def build(entry, root, work, *, density=.20, native_size=False):
    identity = entry["id"]
    assembly = native_assemblies().get(identity)
    if assembly:
        from boroughs.publish import publish
        publish(root, identity, *assembly)
        name = identity + ".glb"
        if root.resolve() != ATLAS.resolve():
            (ATLAS / name).write_bytes((root / name).read_bytes())
        return
    footprint = entry["footprintTiles"]
    limit = 25_000 if entry["category"] == "building_landmark" else 8_000
    bounded_atlas = identity == "v2_trade_waystation" or entry["archStyle"] in (
        "east_asia", "desert_oasis", "nordic_viking", "meso_sun", "ironforge_guild", "byzantine_med")
    if bounded_atlas:
        limit = 6_000
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.render.threads_mode="FIXED"
    bpy.context.scene.render.threads=2
    if identity in WORKSHOPS:
        module, function = WORKSHOPS[identity]
        getattr(importlib.import_module(module), function)(footprint, work)
    else:
        style, key = entry["archStyle"], entry["logicalKey"]
        variant = identity.removeprefix(f"v2_{key}_{style}")
        regional_module = {"byzantine_med": "task274_byzantine_buildings",
                           "ironforge_guild": "task274_iron_buildings"}.get(style)
        if regional_module:
            importlib.import_module(regional_module).build(key + variant, footprint, work)
        else:
            from task274_full_buildings import build as third_pair
            third_pair(style, key + variant, footprint, work)
    if identity in MILL_DRIVES:
        # Isolate the drive while the named Blender parts are still available.
        # Material copies are folded into the same atlas after the AO bake.
        moving = {}
        for obj in bpy.context.scene.objects:
            if not obj.name.startswith("Mill drive/"):
                continue
            for slot in obj.material_slots:
                original = slot.material
                if original not in moving:
                    surface = original.copy()
                    surface.name = "Mill drive/" + original.name
                    moving[original] = surface
                slot.material = moving[original]
    model = join_architecture(identity)
    if identity not in WORKSHOPS or WORKSHOPS[identity][0] == "task274_fourth_buildings":
        # The new construction kits include slight roof overhangs. Fit the
        # finished envelope to the registered plot, including the outer sill.
        for axis, size in enumerate(footprint):
            points=[vertex.co[axis] for vertex in model.data.vertices]
            low,high=min(points),max(points)
            centre=(low+high)*.5
            ratio=size/(high-low)
            for vertex in model.data.vertices:
                vertex.co[axis]=(vertex.co[axis]-centre)*ratio
        model.data.update()
    # Outward-facing masonry, planks and timbers are solids. Keep the exposed
    # backs of felt sheets, drumheads, pennants and their applied heraldry.
    for surface in model.data.materials:
        two_sided = (surface.name.startswith(("MAT_TEAM_COLOR", "MAT_HERALDRY_")) or
                     surface.name in ("Empire PBR/cloth_felt", "Oiled rawhide on the chapter drum"))
        surface.use_backface_culling = not two_sided
    for axis, required in enumerate(footprint):
        coordinates = [v.co[axis] for v in model.data.vertices]
        if abs(max(coordinates) - min(coordinates) - required) > .001:
            raise ValueError(f"{identity}: geometry exceeds or falls short of {footprint}")
    bake_surface_repeats(model)
    geometry_map = work / (identity + "_ao.png")
    bake_scene_geometry(model, geometry_map, resolution=768, ao_strength=.70)
    attach_geometry_ao(model, geometry_map)
    source = root / (identity + ".glb")
    export_glb(source)
    verify_glb(source, limit, has_baked_geometry=True)
    packed = work / source.name
    atlas_building(source, packed, density=density)
    if bounded_atlas and not native_size:
        limit_material_atlases(packed)
    if identity in FITTED:
        artisan_production.mark_fitted(packed)
    doc = glb_document(packed)
    parts = [p for mesh in doc["meshes"] for p in mesh["primitives"]]
    triangles = sum(doc["accessors"][p["indices"]]["count"] // 3 for p in parts)
    if identity in MILL_DRIVES:
        drive = MILL_DRIVES[identity][0]
        if [n["name"] for n in doc["nodes"] if n["name"] == drive] != [drive]:
            raise ValueError(f"{identity}: missing or duplicate {drive}")
    if len(parts) != 1 + int(identity in MILL_DRIVES) or triangles <= 0:
        raise ValueError(f"{identity}: packed {len(parts)} primitives and {triangles}/{limit} triangles")
    if triangles > limit:
        print(f"[art-review] {identity}: {triangles} packed triangles vs {limit} reference")
    packed.replace(ATLAS / packed.name)
    print(f"[blender-gen] {identity}: {triangles}/{limit} packed triangles", flush=True)


def main():
    entries = registered_buildings()
    for identity, entry in entries.items():
        style = entry["archStyle"]
        if identity in WORKSHOPS or style not in ("east_asia", "desert_oasis"):
            continue
        key = entry["logicalKey"]
        # The renderer puts housing variants and TC ages after the style suffix.
        variant = identity.removeprefix(f"v2_{key}_{style}")
        module = "task271_east_buildings" if style == "east_asia" else "task271_desert_full"
        WORKSHOPS[identity] = (module, key + variant)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", type=Path, required=True)
    parser.add_argument("--native-size", action="store_true", help="Keep original legacy atlas dimensions")
    assemblies = native_assemblies()
    parser.add_argument("ids", nargs="+", choices=sorted(k for k, e in entries.items()
        if k in WORKSHOPS or k in assemblies or e["archStyle"] in {"nordic_viking", "meso_sun", "byzantine_med", "ironforge_guild"}))
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    root = args.source_root.resolve()
    models = root / "models/v2"
    models.mkdir(parents=True, exist_ok=True)
    for identity in args.ids:
        with TemporaryDirectory(dir=root) as work:
            build(entries[identity], models, Path(work), native_size=args.native_size)
    # The inspection CLI accepts a standalone AssetManifest via EMPIRE_ASSET_ROOT.
    manifest = {"formatVersion": 1, "generatedAt": datetime.now(timezone.utc).isoformat(),
                "blenderVersion": bpy.app.version_string, "textures": {}, "icons": {},
                "models": [entry for id_, entry in entries.items() if id_ in WORKSHOPS or id_ in args.ids]}
    with NamedTemporaryFile(mode="w", dir=root, suffix=".json", encoding="utf8", delete=False) as staged:
        json.dump(manifest, staged, indent=2)
    Path(staged.name).replace(root / "manifest.json")


if __name__ == "__main__":
    main()
