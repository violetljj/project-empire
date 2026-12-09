"""Tileable guild surfaces exported as real albedo, relief and ORM image maps.

Patterns are measured in UV metres (with repeats below), not world-space shader
nodes: the single-primitive desktop atlas therefore retains seams and metal scale.
"""
from functools import lru_cache

import bpy
import imbuf
import numpy as np

from mesh import LIBRARY, plain
from material_library import channels, image_node, texture_coordinate


SIZE = 384
# Periods in scene tiles. The firebrick bond repeats four bricks by eight courses.
REPEATS = {"brick":(1.20, .88), "kiln":(1.20, .88), "slate":(1.32,1.04),
           "sheet":(1.42,1.18), "iron":(.68,.68), "ground":(3.22,2.96),
           "rust_sheet":(1.42,1.18), "verdigris":(.84,.84)}


@lru_cache(maxsize=None)
def scan_detail(name):
    source=imbuf.load(str(LIBRARY / "shared" / name / "basecolor.png"))
    try:
        source.resize((SIZE,SIZE),method="BILINEAR")
        with source.with_buffer() as view:
            image=np.asarray(view)[::-1,:,:3] @ np.array((.2126,.7152,.0722))
    finally:
        source.free()
    lo,hi=np.percentile(image,(4,96))
    return np.clip((image-np.median(image))/max(hi-lo,1),-.90,.90)


def course_grid(u,v,columns,rows):
    row=np.floor(v*rows).astype(int)
    uu=(u*columns+.5*(row%2))%columns
    col=np.floor(uu).astype(int)
    dx=.5-np.abs(uu-col-.5)
    dy=.5-np.abs((v*rows)%1-.5)
    return row%rows,col%columns,dx/columns*SIZE,dy/rows*SIZE


def firebrick(u,v,rng,deep):
    grain=scan_detail("stone_rough")
    row,col,dx,dy=course_grid(u+.0017*np.sin(v*4*np.pi),v+.0012*np.sin(u*8*np.pi),4,8)
    gap=np.minimum(dx,dy)+grain*.71
    body=np.clip((gap-.60)/1.65,0,1)
    kiln=rng.uniform(-1,1,(8,4))[row,col]
    variation=grain*26+kiln*13
    clay=np.array((128,53,37) if deep else (167,71,43))+variation[...,None]*np.array((1,.65,.48))
    mortar=np.array((92,77,66))+grain[...,None]*24
    color=mortar*(1-body[...,None])+clay*body[...,None]
    # Relative reduction of HSV saturation at constant luminance. The ratios
    # between red, yellow and grey fired batches still differ across the wall.
    muted=color*.85+color.max(axis=-1,keepdims=True)*.15
    luma=np.array((.2126,.7152,.0722))
    color=muted*((color@luma)/(muted@luma))[...,None]
    return color,body*.93+grain*.43, .84+grain*.093, np.zeros_like(u)


def slate(u,v,rng):
    grain=scan_detail("tile_slate")
    row,col,dx,dy=course_grid(u,v,5,7)
    shade=rng.uniform(-9,9,(7,5))[row,col]
    lip=np.clip(1-dy/2.5,0,1)
    joint=np.maximum(np.clip(1-dx/1.35,0,1),lip)
    relief=(v*7%1)*.45+grain*.56-joint*.83
    color=np.array((49,58,67))+(shade+grain*21-joint*17)[...,None]
    return color,relief,.69+grain*.13,np.full_like(u,.045)


def metal(u,v,roof):
    grain=scan_detail("metal_iron")
    if roof:
        panel=(u*4)%1
        seam=np.clip(1-np.minimum(panel,1-panel)*SIZE/4/2.7,0,1)
        # Hand-lapped sheet ends have narrow interrupted joints; they do not
        # read as a modern corrugated roof.
        end=(v*2+.5*(np.floor(u*4)%2))%1
        lap=np.clip(1-np.minimum(end,1-end)*SIZE/2/2.3,0,1)
        rib=np.maximum(seam,lap*.70)
        chips=grain*23+rib*14 + 3.5*np.sin((np.floor(u*4)+.45)*2.1)
        return np.array((52,54,55))+chips[...,None],grain*.31+rib*.87,.62+grain*.14,np.full_like(u,.54)
    oxidised=np.clip((-grain-.10)*2.4,0,1)
    color=np.array((40,43,45))+grain[...,None]*29+oxidised[...,None]*np.array((11,4,1))
    return color,grain*.48,.44+oxidised*.21,np.full_like(u,.79)-oxidised*.21


def cinder(u,v,rng):
    gravel=scan_detail("terrain_gravel")
    clinker=scan_detail("terrain_talus")
    base=np.array((62,54,48))+(gravel*28+clinker*17)[...,None]
    height=gravel*.73+clinker*.65
    metallic=np.full_like(u,.048)
    grit=np.zeros_like(u)
    # Unequal sweeps on a mostly matt ground. Make the repeat as wide as a
    # workshop plot so its forecourt does not display a row of identical heaps.
    deposits=((.12,.19,.152,.047,-.37,(91,87,82)),
              (.39,.62,.079,.057,1.27,(83,72,61)),
              (.67,.43,.147,.049,-.72,(93,81,68)),
              (.86,.78,.108,.067,.69,(85,86,87)),
              (.46,.92,.093,.049,-.36,(98,95,90)),
              (.24,.43,.051,.020,.72,(83,78,71)),
              (.70,.16,.068,.024,.92,(96,98,97)),
              (.03,.63,.096,.030,.27,(82,73,66)))
    for cx,cy,wx,wy,angle,tint in deposits:
        dx=(u-cx+.5)%1-.5
        dy=(v-cy+.5)%1-.5
        along=(dx*np.cos(angle)+dy*np.sin(angle))/wx
        cross=(-dx*np.sin(angle)+dy*np.cos(angle))/wy
        outline=np.hypot(along,cross+.22*np.sin(4*along))
        edge=1-outline+.16*np.sin(20*np.pi*u+3*np.sin(6*np.pi*v))+.45*clinker
        weight=np.clip(edge*2.65,0,1)*np.clip(.80+.36*gravel,0,1)
        crust=np.array(tint)+(clinker*37+gravel*22)[...,None]
        base=base*(1-weight[...,None])+crust*weight[...,None]
        height+=weight*(.73+clinker*.9)
    # Broken chips and a few brighter shavings lie in windrows, rather than
    # spreading glitter over the entire plot. The larger slivers have a
    # bevelled light side and a dark chipped edge in the embedded normal map.
    for i in range(135):
        cx,cy,wx,wy,heading,_=deposits[i%len(deposits)]
        t=rng.uniform(-.90,.90)*wx
        s=rng.normal(0,wy*.33)
        cx+=t*np.cos(heading)-s*np.sin(heading)
        cy+=t*np.sin(heading)+s*np.cos(heading)
        angle=rng.uniform(0,np.pi)
        dx=((u-cx+.5)%1-.5)*SIZE
        dy=((v-cy+.5)%1-.5)*SIZE
        across=dx*np.cos(angle)+dy*np.sin(angle)
        along=dy*np.cos(angle)-dx*np.sin(angle)
        radius=rng.uniform(2.5,6) if i%3 else rng.uniform(5,9)
        dist=np.abs(across)/radius+np.abs(along)/(radius*rng.uniform(.23,.66))
        coverage=np.clip((1.28-dist)*2.3,0,1)
        iron=(i%4==0)
        tint=(150,151,147) if iron else (65,62,61) if i%2 else (100,77,59)
        facets=np.array(tint)+np.sign(along)[...,None]*(14 if iron else 9)
        base=base*(1-coverage[...,None])+facets*coverage[...,None]
        height+=coverage*.64
        grit=np.maximum(grit,coverage)
        if iron:
            metallic=np.maximum(metallic,coverage*.74)
    return base,height,.89+gravel*.08-grit*.31,metallic


def write_image(filename,rgb):
    buf=imbuf.new((SIZE,SIZE),planes=24)
    try:
        with buf.with_buffer(write=True) as view:
            rgba=np.asarray(view)
            rgba[:,:,:3]=rgb[::-1]
            rgba[:,:,3]=255
        imbuf.write(buf,filepath=str(filename))
    finally:
        buf.free()


@lru_cache(maxsize=None)
def tile_images(kind):
    v,u=np.mgrid[0:SIZE,0:SIZE]/SIZE
    rng=np.random.default_rng(280)
    if kind in ("brick","kiln"):
        color,height,rough,metalness=firebrick(u,v,rng,kind=="kiln")
    elif kind=="slate":
        color,height,rough,metalness=slate(u,v,rng)
    elif kind in ("sheet","iron","rust_sheet","verdigris"):
        color,height,rough,metalness=metal(u,v,kind in ("sheet","rust_sheet"))
        if kind in ("rust_sheet","verdigris"):
            grain=scan_detail("metal_copper")
            pores=np.clip(.40+grain*.86+.16*np.sin(2*np.pi*(5*u+2*v)),0,.90)
            tint=np.array((123,69,46) if kind=="rust_sheet" else (81,126,111))
            base=np.array((60,56,52) if kind=="rust_sheet" else (86,70,53))
            color=base+grain[...,None]*27+(tint-base)*pores[...,None]+(color-color.mean())*.55
            rough=.56+pores*.29
            metalness=.64-pores*.48
    elif kind=="ground":
        color,height,rough,metalness=cinder(u,v,rng)
    else:
        raise KeyError(kind)
    # Neighbour differences wrap at tile boundaries. Image rows are top down;
    # green (+Y tangent) therefore has the opposite sign to red.
    nx=(np.roll(height,1,axis=1)-np.roll(height,-1,axis=1))*.71
    ny=(np.roll(height,-1,axis=0)-np.roll(height,1,axis=0))*.71
    normal=np.stack((nx,ny,np.ones_like(nx)),axis=-1)
    normal/=np.linalg.norm(normal,axis=-1,keepdims=True)
    orm=np.stack((np.ones_like(u),np.clip(rough,.05,1),metalness),axis=-1)
    return tuple(np.uint8(np.clip(p,0,255)) for p in (color,(normal*.5+.5)*255,orm*255))


def image_surface(kind,scale,images,work):
    key="Guild PBR/"+kind
    existing=bpy.data.materials.get(key)
    if existing:
        return existing
    surface=bpy.data.materials.new(key)
    surface.use_nodes=True
    surface["repeat_tiles"]=scale
    tree=surface.node_tree
    uv=texture_coordinate(tree,scale)
    shader=tree.nodes.get("Principled BSDF")
    colors=[]
    for label,space,pixels in zip(("basecolor","normal","orm"),("sRGB","Non-Color","Non-Color"),
                               images,strict=True):
        filename=work/("guild_"+kind+"_"+label+".png")
        write_image(filename,pixels)
        colors.append(image_node(tree,filename,uv,space,kind+" "+label))
    color,normal,orm=colors
    tree.links.new(color,shader.inputs["Base Color"])
    normalmap=tree.nodes.new("ShaderNodeNormalMap")
    tree.links.new(normal,normalmap.inputs["Color"])
    tree.links.new(normalmap.outputs["Normal"],shader.inputs["Normal"])
    _,rough,metalness=channels(tree,orm)
    tree.links.new(rough,shader.inputs["Roughness"])
    tree.links.new(metalness,shader.inputs["Metallic"])
    return surface


def guild_surface(kind,work):
    """Return a shared Blender material; only the exported GLB retains the scratch images."""
    if kind=="soot":
        return plain("Guild furnace lip · charred soot",(.016,.012,.010),.98)
    return image_surface(kind,REPEATS[kind],tile_images(kind),work)
