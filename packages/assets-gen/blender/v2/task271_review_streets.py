"""Place four different town assets in each continuous 3D world. Nothing is pasted over a render."""
import math
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix

from task271_review_data import (GATE,HOUSE,OFFICIAL,WELL,MARKET,CARAVAN,UNITS,checked_current,
                                 digest,old_static,save_json,WORK)
import task271_review_studio as art


LAYOUT={
    "east_asia":((GATE,0,-2.45,0),(HOUSE,-3.05,.45,0),(OFFICIAL,1.10,-3.40,-20),
                 ("v2_town_center_east_asia_dark",.75,3.3,0)),
    "desert_oasis":((WELL,-.25,-.6,-20),(MARKET,2.95,1.35,17),(CARAVAN,.65,-3.05,132),
                    ("v2_town_center_desert_oasis_dark",-2.50,3.65,12)),
}


def surface(scene,outline,z,mat,name):
    return art.solid(scene,name,[(x,y,z) for x,y in outline],[tuple(range(len(outline)))],mat)


def textured(label,base,light,scale):
    mat=art.material(label,base,.95)
    tree=mat.node_tree
    # Fixed room coordinates, not the camera, drive the paving and sand colours.
    uv=tree.nodes.new("ShaderNodeTexCoord")
    noise=tree.nodes.new("ShaderNodeTexNoise")
    tree.links.new(uv.outputs["Object"],noise.inputs["Vector"])
    noise.inputs["Scale"].default_value=scale
    noise.inputs["Detail"].default_value=3
    ramp=tree.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color=art.rgba(base)
    ramp.color_ramp.elements[1].color=art.rgba(light)
    tree.links.new(noise.outputs["Fac"],ramp.inputs[0])
    shader=tree.nodes.get("Principled BSDF")
    tree.links.new(ramp.outputs[0],shader.inputs["Base Color"])
    return mat


def street_ground(scene,style):
    east=style=="east_asia"
    earth=textured("City ground",*( ((.42,.40,.31),(.61,.56,.43)) if east else
                                    ((.51,.37,.23),(.82,.69,.45)) ),2.6)
    xmin,xmax,ymin,ymax=-5.5,5.6,-4.6,5.9
    art.box(scene,"Earth section",.05,.65,-.205,11.1,10.5,.38,earth)
    if east:
        stone=[art.material("Paving",(.56+.013*j,.54+.013*j,.47+.011*j)) for j in range(4)]
        for row in range(25):
            y=ymin+.20+row*.41
            for col in range(3):
                x=(col-1)*.635
                art.box(scene,"Axial paving",x,y,-.012,.624,.396,.020,stone[(col*3+row)%4])
        path=textured("Earth cross street",(.46,.40,.31),(.66,.59,.46),5)
        surface(scene,[(xmin,-.60),(xmax,-.60),(xmax,.12),(xmin,.12)],-.008,path,"Cross street")
    else:
        road=textured("Worn caravan road",(.58,.45,.30),(.88,.76,.54),4)
        shelves=[]
        for i in range(33):
            y=ymin+(ymax-ymin)*i/32
            x=1.35*math.sin(.43*y-.5)+.20
            shelves.append([(x-1.12,y),(x+1.12,y)])
        verts=[(x,y,-.005) for pair in shelves for x,y in pair]
        art.solid(scene,"Continuous curved trade lane",verts,
                  [(2*i,2*i+1,2*i+3,2*i+2) for i in range(len(shelves)-1)],road)
        margin=art.material("Tamped edge stones",(.60,.51,.37),1)
        # A worn, slightly eccentric apron gives a cart space to turn between
        # the well and the trading counter; no mesh is added as a fake building.
        outline=[]
        for i in range(36):
            a=2*math.pi*i/36
            r=1.76+math.sin(3*a)*.09
            outline.append((-.25+r*math.cos(a),-.6+r*.86*math.sin(a)))
        surface(scene,outline,-.004,road,"Water court")
        for i in range(21):
            y=ymin+.2+i*.48
            x=1.35*math.sin(.43*y-.5)+1.43
            art.box(scene,"Low road edging",x,y,-.003,.14,.31,.06,margin)


def render_street(style,scratch):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene=bpy.context.scene
    street_ground(scene,style)
    entries=[]
    all_points=[]
    for key,x,y,angle in LAYOUT[style]:
        if key.startswith("v2_town_center"):
            path=old_static(key)
            signature=digest(path)
        else:
            path,signature=checked_current(key)
        if key in UNITS:
            model=art.animated(path,scratch)
            clip=model.vat.clips["walk"]
            f=max(1,(clip["frameCount"]-1)//4)
            shape=art.pose(model,"walk",f)
        else:
            shape=art.static(path)
        matrix=Matrix.Translation((x,y,0))@Matrix.Rotation(math.radians(angle),4,"Z")
        art.attach(scene,shape,"blue",matrix)
        wm=np.asarray(matrix)
        all_points.append(shape.points@wm[:3,:3].T+wm[:3,3])
        entries.append({"id":key,"sha256":signature,"x":x,"y":y,"yawDegrees":angle})
    # Include the edges of the tiny stage, not an invisible overhead map.
    all_points.append(np.array([(x,y,z) for x in (-5.5,5.6) for y in (-4.6,5.9) for z in (-.39,0)]))
    frame=art.view_frame(all_points,art.GAME_DIRECTION,1400,940,.91)
    target=WORK/"streets"/style
    target.mkdir(parents=True,exist_ok=True)
    art.shoot(scene,target/"street.png",frame,1400,940)
    save_json(target/"stamp.json",{"style":style,"objects":entries,"camera":"inspect 37°","sha256":digest(target/"street.png")})
