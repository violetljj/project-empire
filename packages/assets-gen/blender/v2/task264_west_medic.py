"""Dress the anatomical Aegis medic in an ivory coif and a charcoal infirmary habit."""

import argparse
from functools import partial
from pathlib import Path
import sys

import bpy
import numpy as np

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path[:0] = [str(HERE),str(HERE.parent),str(HERE.parents[1]/"vat")]

from mesh import UV_SURFACE
from task264_land_hospitaller import AUTHORING, build_medic, dress
from task264_medic_motion import animate
from task264_west_medic_gear import gear
from villagers.body import select
from villagers.steppe_infantry import cloth_cell
from villagers.workwear_maps import CELL, SIZE, cell


ID = "v2_hospitaller_standard_west_europe"
SCRATCH = HERE.parents[3]/"tmp/task-264/west-medic"
DONOR = HERE.parents[3]/"packages/client/public/assets/models/v2/v2_villager_west_europe.glb"


def sew_cross(shirt, pixels):
    """Print the broad cross in the garment's actual UVs, so it follows every torso weight."""
    mesh = shirt.data
    mesh.calc_loop_triangles()
    data = mesh.uv_layers[UV_SURFACE].data
    for triangle in mesh.loop_triangles:
        vertices = np.array([mesh.vertices[i].co for i in triangle.vertices])
        if triangle.normal.y>-.23 or vertices[:,1].min()>-.08 or vertices[:,2].max()<1.16 or vertices[:,2].min()>1.36:
            continue
        uv = np.array([data[i].uv for i in triangle.loops])*SIZE
        x0,y0 = np.maximum(0,np.floor(uv.min(axis=0))).astype(int)
        x1,y1 = np.minimum(SIZE-1,np.ceil(uv.max(axis=0))).astype(int)
        a,b,c = uv
        v,w = b-a,c-a
        det = v[0]*w[1]-v[1]*w[0]
        if abs(det)<1e-7:
            continue
        yy,xx = np.mgrid[y0:y1+1,x0:x1+1]
        dx,dy = xx+.5-a[0], yy+.5-a[1]
        u,vv = (dx*w[1]-dy*w[0])/det,(v[0]*dy-v[1]*dx)/det
        weights = np.stack((1-u-vv,u,vv),axis=-1)
        p = weights@vertices
        x,z = abs(p[:,:,0]+.038),p[:,:,2]-1.256
        cross = ((x<.021)&(abs(z)<.078))|((x<.067)&(abs(z-.011)<.021))
        selected = cross & (weights.min(axis=-1)>=-.001)
        region = pixels[y0:y1+1,x0:x1+1,:3]
        weave = np.maximum(.44,region[:,:,1]/.109)
        region[selected] = np.minimum(1,weave[selected,None]*np.array((.70,.65,.49)))


def dye_habit(objects):
    shirt = next(obj for obj in objects if obj.name.startswith("Tunic · rust wool"))
    node = shirt.data.materials[0].node_tree.nodes["Principled BSDF"].inputs["Base Color"].links[0].from_node
    pixels = np.empty((SIZE,SIZE,4),dtype=np.float32)
    node.image.pixels.foreach_get(pixels.ravel())
    dyes = {"Hood": (.68,.62,.47), "Mantle": (.075,.096,.106),
            "Tunic · rust": (.072,.109,.113), "Tunic · wool": (.53,.47,.37),
            "Apron": (.63,.58,.44)}
    dyed = set()
    for obj in objects:
        color = next((target for prefix,target in dyes.items() if obj.name.startswith(prefix)),None)
        if color is None:
            continue
        station = cloth_cell(obj)
        if station in dyed:
            continue
        dyed.add(station)
        x,y = cell(station)
        region = pixels[y:y+CELL,x:x+CELL,:3]
        luminance = region @ np.array((.2126,.7152,.0722))
        levels = luminance/np.median(luminance[12:-12,12:-12])
        region[:] = np.minimum(.96,levels[:,:,None]*np.array(color))
    sew_cross(shirt,pixels)
    image = bpy.data.images.new("Aegis infirmary linen and charcoal wool",SIZE,SIZE,alpha=False)
    image.colorspace_settings.name = node.image.colorspace_settings.name
    image.pixels.foreach_set(pixels.ravel())
    image.pack()
    node.image = image


def wardrobe(rig):
    with bpy.data.libraries.load(str(AUTHORING/"desktop/aegis-villager-workwear.blend")) as (library,dst):
        dst.objects = [n for n in library.objects if n.startswith(
            ("Hood ·","Mantle ·","Tunic ·","Apron ·","Boot ·","Belt · split leather","Belt · forged brass"))]
    for obj in dst.objects:
        bpy.context.scene.collection.objects.link(obj)
        obj.hide_render = obj.hide_viewport = False
        obj.parent = rig
        for modifier in obj.modifiers:
            if modifier.type=="ARMATURE":
                modifier.object = rig
        if obj.name.startswith(("Hood ·","Boot ·","Belt ·","Apron ·")):
            select(obj)
            modifier = obj.modifiers.new("Field-scale textile folds","DECIMATE")
            modifier.ratio = .50
            bpy.ops.object.modifier_move_to_index(modifier=modifier.name,index=0)
            bpy.ops.object.modifier_apply(modifier=modifier.name)
    dye_habit(dst.objects)
    return dst.objects


def build(output_dir: Path, *, threads=2):
    tailor = partial(dress,identity=ID,steppe=False,wardrobe=wardrobe,equipment=gear)
    return build_medic(output_dir,identity=ID,scratch=SCRATCH,dress_body=tailor,
                       animate_body=partial(animate,source=DONOR),threads=threads)


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",type=Path,default=AUTHORING/"desktop")
    parser.add_argument("--threads",type=int,default=2)
    args = parser.parse_args(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else [])
    build(args.output,threads=args.threads)
