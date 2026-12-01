"""Build v2 character and wildlife GLBs and generate their desktop VAT bakes."""

import argparse
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
import shutil
import sys
import tempfile

import bpy
from mathutils import Vector

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
from finish import pack_png_textures, verify_glb
from heraldry import TEAM_MATERIAL, make_decal
from mesh import UV_SURFACE, activate
from sheep_geometry import SHEEP_ID, SHEEP_PIGMENTS, sheep_mesh
from sheep_motion import animate_sheep
from unit_mesh import UnitMesh
from units_gear import equipment
from units_geometry import DECAL, REGIONS, human, keep_human_proportions
from units_motion import animate
from units_mount import mount
from units_pack import flatten_parts
from units_surface import apply_body_atlas, apply_team_uv, team_surface


ROOT = HERE.parents[3]
MODELS = ROOT / "packages/client/public/assets/models/v2"
VAT_RESULTS = ROOT / "tmp/blackwood-unit-vat"
DESKTOP_VAT = ROOT / "crates/empire-client/assets/vat"
TEXTURE_FILES = ("positions.png", "normals.png", "vat.json")
LIMIT = 6000


@dataclass(frozen=True)
class Unit:
    style: str
    key: str
    footprint: tuple[float, float]
    mounted: bool = False

    @property
    def id(self):
        return f"v2_{self.key}_{self.style}"


ROSTER = tuple(Unit(style, key, (width, depth))
               for style in ("west_europe", "steppe_nomad")
               for key, width, depth in (("villager", .56, .54), ("spearman", .62, .60),
                                        ("shield_swordsman", .71, .60), ("archer", .55, .54))) + (
    Unit("west_europe", "knight", (.76, 1.10), True),
    Unit("steppe_nomad", "steppe_mangudai", (.71, 1.04), True),
)
UNITS = {unit.id: unit for unit in ROSTER}
UNIT_IDS = (*UNITS, SHEEP_ID)


def bind_parts(source):
    """All region draw calls share inverse bind matrices and the grounded scene origin."""
    xyz = tuple(zip(*source.vertices, strict=True))
    shift = Vector((-(min(xyz[0]) + max(xyz[0])) / 2, -(min(xyz[1]) + max(xyz[1])) / 2, -min(xyz[2])))
    armature = bpy.data.armatures.new(f"{source.name} skeleton")
    rig = bpy.data.objects.new(f"{source.name} rig", armature)
    bpy.context.collection.objects.link(rig)
    activate(rig)
    bpy.ops.object.mode_set(mode="EDIT")
    for name, (pivot, parent) in source.bones.items():
        bone = armature.edit_bones.new(name)
        bone.head = pivot + shift
        bone.tail = bone.head + Vector((0, .045, 0))
        if parent:
            bone.parent = armature.edit_bones[parent]
    bpy.ops.object.mode_set(mode="OBJECT")
    groups = {"Body": []}
    groups.update({name: [] for name in (*REGIONS, DECAL)})
    for face, tag in zip(source.faces, source.face_materials, strict=True):
        groups[tag if tag in groups else "Body"].append((face, tag))
    result = {}
    for name, polygons in groups.items():
        if not polygons:
            continue
        original = sorted(set(i for face, _ in polygons for i in face))
        new = {index: j for j, index in enumerate(original)}
        data = bpy.data.meshes.new(name)
        data.from_pydata([source.vertices[index] + shift for index in original], [],
                         [tuple(new[index] for index in face) for face, _ in polygons])
        data.update()
        obj = bpy.data.objects.new(name, data)
        bpy.context.collection.objects.link(obj)
        for bone, ids in source.groups.items():
            part = [new[i] for i in ids if i in new]
            if part:
                obj.vertex_groups.new(name=bone).add(part, 1, "REPLACE")
        for bone, ids in source.groups.items():
            for i in ids:
                if i not in new or i not in source.blended:
                    continue
                joint, amount = source.blended[i]
                index = new[i]
                parent_group = obj.vertex_groups[bone]
                if amount == 1:
                    parent_group.remove([index])
                else:
                    parent_group.add([index], 1 - amount, "REPLACE")
                child_group = obj.vertex_groups.get(joint) or obj.vertex_groups.new(name=joint)
                child_group.add([index], amount, "REPLACE")
        obj.parent = rig
        obj.modifiers.new("Unit skin", "ARMATURE").object = rig
        result[name] = obj, original, [tag for _, tag in polygons]
    return rig, result, shift


def build_unit(identity, output, threads):
    output.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.threads_mode = "FIXED"
    scene.render.threads = threads
    scene.render.fps = 24
    if identity == SHEEP_ID:
        return build_sheep(output)
    unit = UNITS[identity]
    source = UnitMesh(identity)
    source.decal_uv = {}
    source.blended = {}
    source.bone("Root", (0, 0, 0))
    seat = mount(source, unit.style) if unit.mounted else 0
    first_human = len(source.vertices)
    mount_bones = set(source.bones)
    grips = human(source, unit.style, unit.key, seat)
    equipment(source, seat, unit.style, unit.key, grips)
    grips = keep_human_proportions(source, first_human, mount_bones, seat, grips)
    rig, parts, shift = bind_parts(source)
    with tempfile.TemporaryDirectory(prefix="empire-unit-") as temp:
        scratch = Path(temp)
        team = team_surface()
        for name in REGIONS:
            if name in parts:
                apply_team_uv(parts[name][0], team)
        decal, decal_ids, _ = parts[DECAL]
        decal.data.materials.append(make_decal(unit.style, scratch / f"emblem_{unit.style}.png"))
        uv = decal.data.uv_layers.new(name=UV_SURFACE)
        for loop in decal.data.loops:
            uv.data[loop.index].uv = source.decal_uv[decal_ids[loop.vertex_index]]
        obj, _, tags = parts["Body"]
        apply_body_atlas(obj, tags, scratch, identity, unit.style)
        clips = animate(rig, unit.key, seat, grips, shift)
        destination = output / f"{identity}.glb"
        export_rigged(destination, parts)
    glb, report = verify_glb(destination, LIMIT)
    validate_unit(glb, identity, clips, parts.keys())
    row = {"id": identity, "logicalKey": unit.key, "archStyle": unit.style,
           "url": f"/assets/models/v2/{identity}.glb", "category": "cavalry_siege" if unit.mounted else "infantry",
           "footprintTiles": unit.footprint, "expectsTeamColor": True, "expectedAnimations": list(clips), "scale": 1}
    report.update(logicalKey=unit.key, archStyle=unit.style, teamRegions=[name for name in REGIONS if name in parts],
                  skin="heavy" if unit.key in ("shield_swordsman", "knight", "steppe_mangudai") else "light",
                  animations=list(clips))
    print(f"UNIT {identity}: {report['triangles']} triangles, {report['uvSets']} UV sets, {len(clips)} clips", flush=True)
    return row, report


def export_rigged(destination, parts, *, texture_size=1024):
    pack_png_textures(texture_size)
    bpy.ops.export_scene.gltf(filepath=str(destination), export_format="GLB", export_yup=True,
                              export_draco_mesh_compression_enable=False, export_texcoords=True,
                              export_normals=True, export_tangents=True, export_vertex_color="NONE",
                              export_animation_mode="ACTIONS", export_force_sampling=True, export_skins=True)
    flatten_parts(destination, parts)


def build_sheep(output):
    rig, parts, _ = bind_parts(sheep_mesh(SHEEP_ID))
    model, _, tags = parts["Body"]
    destination = output / f"{SHEEP_ID}.glb"
    with tempfile.TemporaryDirectory(prefix="empire-sheep-") as temporary:
        apply_body_atlas(model, tags, Path(temporary), SHEEP_ID, "generic", pigments=SHEEP_PIGMENTS)
        clips = animate_sheep(rig, model)
        export_rigged(destination, parts)
    glb, report = verify_glb(destination, 4500)
    if report["uvSets"] != 2 or glb["materials"][0].get("occlusionTexture", {}).get("texCoord") != 1:
        raise ValueError(f"{SHEEP_ID}: baked occlusion must use the second UV set")
    validate_unit(glb, SHEEP_ID, clips, parts, heraldry=False)
    entry = {"id": SHEEP_ID, "logicalKey": "sheep", "archStyle": "generic", "category": "resource",
             "url": f"/assets/models/v2/{SHEEP_ID}.glb", "footprintTiles": [.72, .72],
             "expectedAnimations": list(clips), "expectsTeamColor": False, "scale": 1}
    report.update(logicalKey="sheep", archStyle="generic", teamRegions=[], animations=list(clips))
    return entry, report


def validate_unit(document, identity, clips, regions, *, heraldry=True):
    clip_names = {action.get("name") for action in document.get("animations", [])}
    if clip_names != set(clips) or len(document["animations"]) != len(clips):
        raise ValueError(f"{identity}: exported actions {sorted(clip_names)} differ from {clips}")
    if len(document["meshes"]) != 1:
        raise ValueError(f"{identity}: VAT regions must share a single glTF mesh")
    team = []
    for node in document["nodes"]:
        if "mesh" not in node:
            continue
        for primitive in document["meshes"][node["mesh"]]["primitives"]:
            if any(key.startswith("COLOR_") for key in primitive["attributes"]):
                raise ValueError(f"{identity}: character pigmentation must be baked into texture maps")
            if not {"JOINTS_0", "WEIGHTS_0"} <= primitive["attributes"].keys():
                raise ValueError(f"{identity}: VAT region lost its skin weights")
            mat = document["materials"][primitive["material"]]
            if mat["name"] == TEAM_MATERIAL:
                team.append(primitive["extras"]["empireRegion"])
                factor = mat["pbrMetallicRoughness"].get("baseColorFactor", [1, 1, 1, 1])
                if len(set(factor[:3])) != 1:
                    raise ValueError(f"{identity}: team material contains a civilization tint")
    if sorted(team) != sorted(set(regions).intersection(REGIONS)):
        raise ValueError(f"{identity}: player-color regions did not survive as independent primitives: {team}")
    decals = [mat for mat in document["materials"] if mat["name"].startswith("MAT_HERALDRY_")]
    if heraldry and (len(decals) != 1 or decals[0].get("alphaMode") != "MASK"
                     or "baseColorTexture" not in decals[0]["pbrMetallicRoughness"]):
        raise ValueError(f"{identity}: expected an independent masked heraldry texture")


def bake_vat(source, archive=VAT_RESULTS, desktop=DESKTOP_VAT, fps=30, preview=False):
    from vat_bake import run

    identity = source.stem
    baked = archive / identity
    index = baked / "vat.json"
    digest = sha256(source.read_bytes()).hexdigest()
    if index.is_file():
        metadata = json.loads(index.read_text(encoding="utf-8"))
    else:
        metadata = {}
    bindings = metadata.get("primitives")
    valid = (metadata.get("sourceSha256") == digest and metadata.get("fps") == fps
             and bindings and all(isinstance(primitive.get("isTeamColor"), bool) for primitive in bindings)
             and all((baked / name).is_file() for name in TEXTURE_FILES)
             and (not preview or (baked / "review.png").is_file()))
    if not valid:
        run(source, baked, fps, preview)
    destination = desktop / identity
    destination.mkdir(parents=True, exist_ok=True)
    if destination.resolve() != baked.resolve():
        with tempfile.TemporaryDirectory(prefix=".vat-sync-", dir=destination) as temp:
            for name in TEXTURE_FILES:
                pending = Path(temp) / name
                shutil.copy2(baked / name, pending)
                pending.replace(destination / name)
    print(f"VAT {identity}: synchronized {destination}", flush=True)


def write_json(path, value):
    pending = path.with_suffix(".tmp")
    pending.write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")
    pending.replace(path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--models", type=Path, default=MODELS)
    parser.add_argument("--archive", type=Path, default=VAT_RESULTS)
    parser.add_argument("--desktop-vat", type=Path, default=DESKTOP_VAT)
    parser.add_argument("--threads", type=int, default=2)
    parser.add_argument("--bake-vat", action="store_true")
    parser.add_argument("--vat-only", action="store_true")
    parser.add_argument("--vat-previews", action="store_true")
    parser.add_argument("ids", nargs="*")
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
    identities = args.ids or UNIT_IDS
    if unknown := set(identities) - set(UNIT_IDS):
        parser.error(f"Unknown units: {', '.join(sorted(unknown))}")
    target = args.models.resolve()
    if not args.vat_only:
        built = [build_unit(identity, target, args.threads) for identity in identities]
        write_json(target / "units-manifest.json", {"models": [entry for entry, _ in built]})
        write_json(target / "units-reports.json", {"assets": [report for _, report in built]})
    if args.bake_vat or args.vat_only:
        for identity in identities:
            bake_vat(target / f"{identity}.glb", args.archive.resolve(), args.desktop_vat.resolve(), preview=args.vat_previews)


if __name__ == "__main__":
    main()
