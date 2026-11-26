"""Gouache pigments, heraldry and chased metal for the mounted muster.

One embedded sRGB atlas serves both the leather/cloth and metal PBR primitives.
The saddlecloth has its own sewn UV layout so its heraldry bends with the horse.
"""
from math import ceil, sqrt
from pathlib import Path

import bpy
import imbuf
import numpy as np

from common_utils import make_pbr_material, make_team_color_material

N = 128
PAD = 2
CELL = N + 2 * PAD
Y, X = np.mgrid[0:N, 0:N] / (N-1)
GOLD = (227, 181, 85)
PIGMENTS = {
    "surcoat": (175,131,90), "horseface": (165,120,85), "visage": (200,147,106), "chestnut": (149,83,49), "dun": (196,160,108), "creamhorse": (217,210,186),
    "camel": (196,151,102), "mane": (54,43,39), "flax": (161,129,85),
    "hoof": (61,55,51), "leather": (113,67,43), "gold": (216,160,64),
    "steel": (151,172,184), "darkmetal": (75,83,91), "black": (37,33,38),
    "white": (222,214,184), "ivory": (235,218,169), "red": (154,57,43),
    "wine": (103,46,83), "blue": (62,91,132), "skin": (206,151,99),
    "beard": (74,46,34), "fur": (205,179,138), "silk": (59,91,142),
    "scale": (195,147,65), "cloth": (187,158,92), "team": (91,147,180),
}

SADDLE = {"templar_paladin":(224,216,186), "steppe_mangudai":(143,54,41),
          "cataphract":(113,58,95), "cavalry_archer":(97,147,161), "imperial_camel":(49,81,133)}

def mix(rgb, mask, color):
    mask = np.clip(mask,0,1)[...,None]
    return rgb*(1-mask)+np.asarray(color)*mask

def design(rgb, kind):
    # The English crosses, nomadic lozenges, palmettes and sun-stars come
    # from different embroidery traditions and stay readable in silhouette.
    u=(X*2)%1-.5
    v=Y-.53
    if kind=="templar_paladin":
        # Cross pattée with flaring wedge ends.
        y=np.abs(v); x=np.abs(u)
        sign=((y<.285) & (x<.048+.135*(y/.285)**2)) | ((x<.235)&(y<.041+.072*(x/.235)**2))
        rgb=mix(rgb,sign,(154,48,40))
    else:
        if kind=="imperial_camel":
            u=(X*3)%1-.5
            diamond=np.abs(u)*1.45+np.abs(v)*1.65
            angle=np.arctan2(v,u)
            flower=np.hypot(u,v)-(.10+.038*np.cos(angle*8))
            rgb=mix(rgb,(np.abs(diamond-.56)<.033)|(np.abs(flower)<.021),GOLD)
            rgb=mix(rgb,diamond<.105,(222,170,69))
        elif kind=="cataphract":
            scroll=np.abs(np.abs(u)-(.175+.12*np.sin(v*12)))*.85
            rgb=mix(rgb,((scroll<.021)&(np.abs(v)<.30))|((np.abs(u)<.023)&(np.abs(v)<.29)),GOLD)
            rgb=mix(rgb,(np.abs(u)*.8+np.abs(v-.045)<.12),(223,172,82))
        else:
            d=np.abs(u)*.88+np.abs(v)*1.15
            rgb=mix(rgb,(np.abs(d-.27)<.036)|(d<.067),GOLD)
    line=(np.abs(Y-.092)<.024)|(np.abs(Y-.143)<.009)|(np.abs(Y-.91)<.024)
    braid=((.05+.04*np.sin(X*100)-Y)**2<.00009)
    return mix(rgb,line|braid,GOLD)

def concept_pixels(kind):
    # Remove the concept's lighting average. Retain real brush grain and short
    # highlights, then recolour those strokes into each costume's own pigment.
    name="siege_monks" if kind=="cavalry_archer" else "unique_units"
    image=imbuf.load(str(Path(__file__).resolve().parents[1]/"concepts"/(name+".png")))
    with image.with_buffer() as view:
        px=np.asarray(view)[::-1,:,:3].copy()
    image.free()
    return px


def brush_sample(kind,px):
    x,y,w,h={"templar_paladin":(82,303,23,33),"steppe_mangudai":(545,221,24,23),
               "cataphract":(649,753,29,34),"imperial_camel":(1326,271,28,26),
               "cavalry_archer":(1037,787,23,15)}[kind]
    # Mirror the small original pigment patch to avoid bright seams.
    xx=(X*1.9)%2; yy=(Y*1.9)%2
    sample=px[(y+np.minimum(yy,2-yy)*h).astype(int),(x+np.minimum(xx,2-xx)*w).astype(int)]
    grain=sample@np.array([.27,.55,.18])
    return np.clip((grain-grain.mean())/max(20,grain.std()),-1.7,1.7)

# Corner landmarks are painted nose, poll and cheek on our original concept sheet.
# They project onto a fully volumetric sculpt which remains intact from behind.
HEADS={
    "templar_paladin":((53,262),(105,232),(96,195),(51,240)),
    "steppe_mangudai":((710,298),(680,264),(693,230),(719,284)),
    "cavalry_archer":((1258,680),(1218,646),(1226,611),(1264,663)),
    "imperial_camel":((1507,166),(1451,161),(1458,134),(1513,152)),
    "cataphract":((719,700),(674,661),(686,626),(725,681)),
}
FACES={
    "steppe_mangudai":((550,117),(576,116),(573,96),(555,95)),
    "imperial_camel":((1341,85),(1369,84),(1365,64),(1344,66)),
    "cavalry_archer":((1041,532),(1057,529),(1057,503),(1040,508)),
}
def pigment_study(source,corners):
    bl,br,tr,tl=np.asarray(corners)
    u=X[...,None];v=Y[...,None]
    p=(bl*(1-u)+br*u)*(1-v)+(tl*(1-u)+tr*u)*v
    ix=p[...,0].astype(int); iy=p[...,1].astype(int)
    fx=(p[...,0]-ix)[...,None];fy=(p[...,1]-iy)[...,None]
    rgb=(source[iy,ix]*(1-fx)+source[iy,ix+1]*fx)*(1-fy)
    rgb+=(source[iy+1,ix]*(1-fx)+source[iy+1,ix+1]*fx)*fy
    return np.clip(rgb*.98+4,0,255)

def paint_cell(tag, kind, grain, index, source):
    if tag=="horseface":
        return pigment_study(source,HEADS[kind])
    if tag=="visage":
        return pigment_study(source,FACES[kind])
    base=SADDLE[kind] if tag=="cloth" else PIGMENTS[tag]
    if tag=="surcoat":
        base={"templar_paladin":(214,205,180),"steppe_mangudai":(149,55,42),
              "cavalry_archer":(216,190,142),"imperial_camel":(45,73,121),"cataphract":(175,138,78)}[kind]
    wash=1+.026*np.sin(15*X+Y*6)+.017*np.cos(28*Y-X*3)+.023*grain
    rng=np.random.default_rng(9401+index)
    wash+=rng.normal(0,.011,(N,N))
    rgb=np.asarray(base)[None,None,:]*wash[...,None]
    if tag=="cloth":
        rgb=design(rgb,kind)
    elif tag=="surcoat":
        # Atlas-painted damask on the sleeves and long coat. The contrasting
        # collar and cuffs remain visible when a shoulder occludes the torso.
        wave=((Y*3)%1-.5); across=((X*5+Y*.4)%1-.5)
        border=(np.abs(Y-.085)<.018)|(np.abs(Y-.125)<.012)|(np.abs(Y-.87)<.013)
        thread=(np.abs(across)*.72+np.abs(wave)*.94)
        if kind=="templar_paladin":
            x=X-.5; y=Y-.59
            marks=((abs(x)<.070+.22*abs(y)**1.2)&(abs(y)<.235))|((abs(y)<.047+.26*abs(x)**1.3)&(abs(x)<.24))
            rgb=mix(rgb,marks,(147,53,42))
        elif kind in ("imperial_camel","steppe_mangudai"):
            scroll=np.abs(np.hypot(across,wave)-(.17+.06*np.cos(np.arctan2(wave,across)*4)))
            rgb=mix(rgb,(scroll<.024)&(Y>.13)&(Y<.88),(195,151,70))
        if kind=="cavalry_archer":
            rgb=mix(rgb,(np.abs(thread-.32)<.07)&((Y<.19)|(Y>.77)),(153,82,54))
        rgb=mix(rgb,border,GOLD)
    elif tag=="scale":
        row=np.floor(Y*7)
        xx=((X*7+row*.5)%1-.5)*2
        yy=(Y*7)%1
        edge=.42-.35*np.sqrt(np.maximum(0,1-xx*xx))
        shadow=np.exp(-((yy-edge)/.083)**2)*.77
        gleam=np.exp(-((yy-edge-.12)/.082)**2)*.58
        rgb=mix(rgb,shadow,(92,64,40))
        rgb=mix(rgb,gleam,(255,219,132))
        rgb=mix(rgb,(abs(xx)>.93)&(yy>.41),(110,75,47))
        rgb=mix(rgb,((xx+.30)**2+(yy-.70)**2)<.018,(246,207,113))
    elif tag=="dun":
        # Irregular, tapered primitive stripes over the shoulders and croup.
        p=np.mod(X*5+.33*np.sin(Y*6)+.28*Y,1)
        rgb=mix(rgb,np.clip((p-.80)*12,0,1)*np.clip((Y-.29)*1.4,0,.67),(74,63,50))
    elif tag in ("fur","mane","beard","flax"):
        locks=np.sin(80*X+5*np.sin(Y*5+X*7))+np.cos(43*X+Y*11)
        rgb+=locks[...,None]*9
    elif tag in ("gold","steel","darkmetal"):
        rgb+=np.sin(9*X+11*Y)[...,None]*8
    return np.clip(rgb,0,255)

def apply_paint(model, tracer, kind):
    mesh=model.data
    tags=sorted(set(tracer.face_materials)-{"team"})
    cols=ceil(sqrt(len(tags))); rows=ceil(len(tags)/cols)
    pixels=np.ones((rows*CELL,cols*CELL,4),dtype=np.float32)
    source=concept_pixels(kind)
    grain=brush_sample(kind,source)
    for index,tag in enumerate(tags):
        rgb=paint_cell(tag,kind,grain,index,source).astype(np.float32)/255
        padded=np.pad(rgb,((PAD,PAD),(PAD,PAD),(0,0)),mode="edge")
        yy=(index//cols)*CELL; xx=(index%cols)*CELL
        pixels[yy:yy+CELL,xx:xx+CELL,:3]=padded
    image=bpy.data.images.new(kind+" · illuminated pigments",width=cols*CELL,height=rows*CELL,alpha=False)
    image.pixels.foreach_set(pixels.ravel())
    image.pack()
    matte=make_pbr_material("MAT_PAINTED_HIDE_AND_WEAVE",(1,1,1,1),.82)
    metal=make_pbr_material("MAT_CHASED_METAL",(1,1,1,1),.45,.36)
    for material in (matte,metal):
        tree=material.node_tree
        tex=tree.nodes.new("ShaderNodeTexImage"); tex.image=image
        attr=tree.nodes.new("ShaderNodeVertexColor"); attr.layer_name="Glaze"
        mixnode=tree.nodes.new("ShaderNodeMixRGB"); mixnode.blend_type="MULTIPLY"
        mixnode.inputs[0].default_value=1
        tree.links.new(tex.outputs["Color"],mixnode.inputs[1])
        tree.links.new(attr.outputs["Color"],mixnode.inputs[2])
        tree.links.new(mixnode.outputs[0],tree.nodes["Principled BSDF"].inputs["Base Color"])
    mesh.materials.clear()
    for mat in (matte,metal,make_team_color_material()):
        mesh.materials.append(mat)
    uv=mesh.uv_layers.new(name="Costume embroidery")
    glaze=mesh.color_attributes.new(name="Glaze",type="BYTE_COLOR",domain="CORNER")
    mesh.color_attributes.active_color=glaze
    vertices=np.asarray(tracer.vertices)
    for poly,tag,(lo,hi) in zip(mesh.polygons,tracer.face_materials,tracer.bounds):
        poly.material_index=2 if tag=="team" else 1 if tag in ("steel","gold","darkmetal","scale") else 0
        if tag=="team":
            for li in poly.loop_indices:
                glaze.data[li].color=(1,1,1,1)
            continue
        column=tags.index(tag)%cols; row=tags.index(tag)//cols
        normal=poly.normal
        axis=np.argmax(np.abs(normal))
        a,b=[(1,2),(0,2),(0,1)][axis]
        if tag in ("cloth","scale") and (hi[1]-lo[1])>(hi[0]-lo[0])*1.15:
            a,b=1,2
        # Soften the hide across the anatomical sections. Retain hard armor edges.
        if tag in ("chestnut","dun","creamhorse","camel","horseface","skin","visage","fur","ivory","blue","red","beard") and len(poly.vertices)<=4:
            poly.use_smooth=True
        for li in poly.loop_indices:
            vi=mesh.loops[li].vertex_index
            p=vertices[vi]
            coords=np.clip((p-lo)/np.maximum(hi-lo,.0001),0,1)
            u,v=tracer.fabric_uv.get(vi,(coords[a],coords[b]))
            uv.data[li].uv=((column*CELL+PAD+.5+u*(N-1))/(cols*CELL),
                            (row*CELL+PAD+.5+v*(N-1))/(rows*CELL))
            # Lower bellies and inward-facing surfaces carry a cool occlusion glaze.
            shade=.87+.09*normal.z+.065*coords[2]
            if tag in ("chestnut","dun","creamhorse","camel") and p[2]<.62:
                shade-=.07*(1-coords[2])
            glaze.data[li].color=(shade,shade*.998,min(1,shade*1.015),1)
