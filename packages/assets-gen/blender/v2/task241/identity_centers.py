"""Build the six TASK-241 town-centre families against the real data footprint."""

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import sys

import bpy
from mathutils import Matrix

sys.dont_write_bytecode = True
sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parents[1])]

from finish import attach_geometry_ao, bake_scene_geometry, export_glb, join_architecture, verify_glb
from heraldry import TEAM_MATERIAL
from identity_centers_byz_forge import byzantine_med, ironforge_guild
from identity_centers_east_nordic import east_asia, nordic_viking
from identity_centers_forms import HEIGHT_SAFETY, TEMPLATE_SIZE, Workshop
from identity_centers_meso_oasis import desert_oasis, meso_sun


AGES = ("dark","feudal","castle")
STYLES = {
    "east_asia": east_asia,
    "nordic_viking": nordic_viking,
    "meso_sun": meso_sun,
    "desert_oasis": desert_oasis,
    "byzantine_med": byzantine_med,
    "ironforge_guild": ironforge_guild,
}
TRIANGLE_LIMIT = 25_000


def town_center(style, footprint, age, review, *, detailed=True):
    """Place one grounded model. The shared v2 finisher owns material packing and AO."""
    STYLES[style](Workshop(style,AGES.index(age),Path(review),detailed))
    sx, sy = (edge/TEMPLATE_SIZE for edge in footprint)
    if sx != 1 or sy != 1:
        matrix = Matrix.Diagonal((sx,sy,1.0,1.0))
        for obj in bpy.context.scene.objects:
            if obj.type == "MESH":
                obj.data.transform(matrix)


def geometry_dimensions(obj, footprint):
    width,depth,height=[max(v.co[axis] for v in obj.data.vertices)-
                        min(v.co[axis] for v in obj.data.vertices) for axis in range(3)]
    dims=(width,depth)
    if any(abs(actual-bound)>1e-4 for actual,bound in zip(dims,footprint,strict=True)):
        raise ValueError(f"{obj.name}: designed footprint exceeds or misses cell boundary: {dims}")
    if height <= .8 or height > HEIGHT_SAFETY:
        raise ValueError(f"{obj.name}: height {height:.3f} falls beyond the review envelope")
    return [round(v,6) for v in (width, height, depth)]


def build(stage, style, footprint, age, detailed):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene=bpy.context.scene
    scene.render.threads_mode = "FIXED"
    scene.render.threads = 2
    identity=f"v2_town_center_{style}_{age}"
    town_center(style,footprint,age,stage/"review",detailed=detailed)
    model=join_architecture(identity)
    dims=geometry_dimensions(model,footprint)
    if detailed:
        ao_path=stage/f"{identity}_ao_curve.png"
        bake_scene_geometry(model,ao_path,resolution=1024)
        attach_geometry_ao(model,ao_path)
    dest=stage/f"{identity}.glb"
    export_glb(dest,max_resolution=512)
    glb, info = verify_glb(dest,TRIANGLE_LIMIT,has_baked_geometry=detailed)
    team_indexes={i for i,surface in enumerate(glb["materials"]) if surface["name"]==TEAM_MATERIAL}
    team_primitives=sum(
        prim["material"] in team_indexes for mesh in glb["meshes"] for prim in mesh["primitives"]
    )
    if not team_primitives:
        raise ValueError(f"{identity}: player ownership material missing")
    if detailed:
        decal = next(mat for mat in glb["materials"] if mat["name"]==f"MAT_HERALDRY_{style.upper()}")
        if decal.get("alphaMode") != "MASK" or "baseColorTexture" not in decal["pbrMetallicRoughness"]:
            raise ValueError(f"{identity}: the crest needs its own masked alpha decal")
    entry={"id":identity,"logicalKey":"town_center","archStyle":style,"age":age,
           "category":"building_landmark","footprintTiles":footprint,"scale":1,
           "expectsTeamColor":True,"expectedAnimations":[],"url":f"/assets/models/v2/{identity}.glb"}
    info.update(logicalKey="town_center",archStyle=style,age=age,measuredFootprint=footprint,
                dimensions=dims,teamPrimitives=team_primitives)
    if detailed:
        info["geometryMap"]=ao_path.name
    return entry,info


def write_index(path, rows_key, rows, fields=None):
    merged={}
    if path.is_file():
        previous=json.loads(path.read_text(encoding="utf-8"))
        merged.update((row["id"],row) for row in previous[rows_key])
    merged.update((row["id"],row) for row in rows)
    document={**(fields or {}), rows_key:list(merged.values())}
    staged=path.with_suffix(".tmp")
    staged.write_text(json.dumps(document,indent=2)+"\n",encoding="utf-8")
    staged.replace(path)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--footprint",type=Path,required=True,
                        help="JSON extracted from the authoritative @empire/data ContentPack")
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--clay",action="store_true")
    parser.add_argument("--style",choices=tuple(STYLES),action="append")
    parser.add_argument("--age",choices=AGES,action="append")
    parser.add_argument("--id",choices=tuple(f"v2_town_center_{s}_{a}" for s in STYLES for a in AGES),
                        action="append")
    args=parser.parse_args(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else [])
    spec=json.loads(args.footprint.read_text(encoding="utf-8-sig"))
    if spec["logicalKey"]!="town_center" or tuple(spec["ages"]) != AGES:
        raise ValueError("Expected the town-centre contract and three registered age keys")
    footprint=spec["footprintTiles"]
    out=args.output.resolve()
    out.mkdir(parents=True,exist_ok=True)
    models,reports=[],[]
    for style in args.style or STYLES:
        for age in args.age or AGES:
            if args.id and f"v2_town_center_{style}_{age}" not in args.id:
                continue
            entry,report=build(out,style,footprint,age,not args.clay)
            models.append(entry)
            reports.append(report)
            print("CENTER_CLAY" if args.clay else "CENTER_PBR",report,flush=True)
    write_index(out/"reports.json","assets",reports)
    write_index(out/"manifest.json","models",models,{
        "formatVersion":1,"generatedAt":datetime.now(timezone.utc).isoformat(),
        "blenderVersion":bpy.app.version_string,"textures":{},"icons":{},
    })


if __name__=="__main__":
    main()
