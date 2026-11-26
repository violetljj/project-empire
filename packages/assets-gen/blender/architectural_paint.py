"""Hand-painted material atlas for the architectural dioramas.

Albedo texture supplies brushwork; the original Pigment corner colors retain the
local hue and baked contact shadows. The one PNG is embedded in each GLB.
"""

from functools import lru_cache
from math import cos, pi, sin, tau

import bpy
import numpy as np
from mathutils import Vector


CELL = 128
PAD = 4
SIZE = CELL * 4
UV_NAME = "Architectural brushwork"
MATTE = "MAT_PAINTED_MASONRY_AND_TIMBER"
CELLS = ("wood", "endgrain", "stone", "masonry",
         "plaster", "tile", "straw", "linen",
         "earth", "grass", "glaze", "plain",
         "paving", "adobe", "felt", "sand")
# Physical extent (Blender metres) of one brush swatch before fitting an oversize face.
SCALE = dict(zip(CELLS, ((1.28,.34),(.40,.40),(.84,.68),(1.40,1.10),
                         (1.0,.84),(.70,.53),(.95,.58),(.85,.73),
                         (1.45,1.45),(1.55,1.55),(.90,.72),(1,1),
                         (1.65,1.65),(1.30,1.05),(1,.90),(1.50,1.50))))
TAGS = {
    "wood": "wood oak sap dark pinewood mahogany coffee lacquer cinnabar",
    "stone": "stone lightstone slate ashlar creamstone limestone basalt mossstone mortar smoke",
    "plaster": "plaster ivory",
    "tile": "tile red ember roof_blue blue_lip slateblue shale tile_blue tile_lit tile_edge tile_deep lead",
    "straw": "straw strawshade wheat rush",
    "linen": "linen madder oxblood wine saffron rope hide",
    "earth": "soil path earth",
    "grass": "grass grass_dark lichen leaf leaf_lit",
    "glaze": "glaze enamel cyan jade celadon ocean cobalt",
    "paving": "paving",
    "adobe": "adobe sand_light terrace ochre",
    "felt": "felt fleck wool seam",
    "sand": "sand",
}
TYPE = {t:material for material,tags in TAGS.items() for t in tags.split()}
N = CELL - 2*PAD
Y, X = np.mgrid[0:N, 0:N]


def soft_noise(rng, pitch):
    """Bilinearly eased washes, with different brush sizes layered below."""
    grid=rng.normal(0,1,(N//pitch+3,N//pitch+3))
    iy,ix=Y//pitch,X//pitch
    u,v=(X%pitch)/pitch,(Y%pitch)/pitch
    u=u*u*(3-2*u); v=v*v*(3-2*v)
    return ((1-u)*((1-v)*grid[iy,ix]+v*grid[iy+1,ix])
            + u*((1-v)*grid[iy,ix+1]+v*grid[iy+1,ix+1]))


def stroke(rgb, points, width, tone, tint=(1,1,1)):
    """Anti-aliased tapered brush dragged along a short polyline in swatch pixels."""
    for a,b in zip(points,points[1:]):
        lo=np.maximum(np.floor(np.minimum(a,b)-width-1).astype(int),0)
        hi=np.minimum(np.ceil(np.maximum(a,b)+width+2).astype(int),N)
        if np.any(hi<=lo):
            continue
        y,x=np.mgrid[lo[1]:hi[1],lo[0]:hi[0]]
        dx,dy=b[0]-a[0],b[1]-a[1]
        t=np.clip(((x-a[0])*dx+(y-a[1])*dy)/max(.001,dx*dx+dy*dy),0,1)
        dist=np.hypot(x-a[0]-t*dx,y-a[1]-t*dy)
        coverage=np.clip(width+.55-dist,0,1)
        rgb[lo[1]:hi[1],lo[0]:hi[0]] += coverage[:,:,None]*tone*np.array(tint)


def grain(rgb, rng, end):
    warp=2.8*np.sin(X*.067)+1.2*np.sin(X*.139+.1*Y)+soft_noise(rng,23)*2
    if end:
        ring=np.hypot((X-64)*.88,(Y-55)*1.07)+soft_noise(rng,15)*1.3
        lines=np.exp(-((np.mod(ring+1,9)-1.1)/1.18)**2)
        rgb-=lines[:,:,None]*.27
        rgb+=np.exp(-((np.mod(ring+3.0,9)-1.2)/1.0)**2)[:,:,None]*.08
        for angle in (.73,2.89,4.75):
            stroke(rgb,[(64+cos(angle)*t,55+sin(angle)*(t+3*sin(t/11))) for t in (27,40,54,67)],.6,-.28)
        return
    # Swirl the long grain around one growth knot. Thin, broken summerwood lines
    # sit on broad honey-colored bands and follow the beam's axis in UV space.
    knot=np.exp(-((X-73)/20)**2-((Y-53)/12)**2)
    f=Y+warp+7*knot*np.sign(Y-53)
    grainline=np.exp(-((np.mod(f,10)-2.1)/1.15)**2)
    rgb-=grainline[:,:,None]*(.11+.10*(.5+.5*np.sin(.06*X)))[:,:,None]
    rgb+=.041*np.sin(f*.31)[:,:,None]
    ellipse=np.hypot((X-73)*.55,(Y-53)*1.6)
    for radius in (3.2,7.0):
        rgb-=np.exp(-((ellipse-radius)/.9)**2)[:,:,None]*.24
    for _ in range(19):
        xx,yy=rng.uniform(0,N,2)
        length=rng.uniform(7,28)
        stroke(rgb,[(xx,yy),(xx+length*.55,yy-.7),(xx+length,yy+.2)],.35,-.095)


def stone(rgb, rng, blocks=False):
    rgb+=soft_noise(rng,4)[:,:,None]*.014
    for _ in range(62):
        x,y=rng.uniform(0,N,2)
        width=rng.uniform(.3,1.0)
        stroke(rgb,[(x,y),(x+rng.uniform(1,4),y+rng.uniform(-2,1))],width,rng.choice((-.11,.075)))
    if blocks:
        # Vary both the bond and the height of the courses. A warm lower lip
        # follows one side of each mortar cut, as in the engraved concept art.
        levels=[-2,19,45,65,89,113,140]
        for j,(lo,hi) in enumerate(zip(levels,levels[1:])):
            path=[(x,lo+1.3*sin(.09*x+j)+.58*sin(.22*x+.6*j)) for x in range(-3,N+5,6)]
            stroke(rgb,[(x,y+1.6) for x,y in path],.7,.08)
            stroke(rgb,path,1.0,-.28)
            for x in range(-11+int(j%2)*17,N+33,34):
                off=rng.uniform(-4,4)
                line=[(x+off,lo),(x+off+1.2,lo+(hi-lo)*.52),(x+off-.9,hi)]
                stroke(rgb,[(a+1.4,b) for a,b in line],.5,.06)
                stroke(rgb,line,.78,-.22)
    for x,y in [(23,36),(72,87)]:
        dx=rng.uniform(12,24)
        crack=[(x,y),(x+dx*.36,y-3),(x+dx*.5,y-1.5),(x+dx,y-9.1)]
        stroke(rgb,crack,.47,-.18)
        stroke(rgb,[(x+dx*.36,y-3),(x+dx*.28,y-7),(x+dx*.33,y-9)],.42,-.12)


def soil(rgb,rng,grassy,sandy=False):
    rgb+=soft_noise(rng,16)[:,:,None]*.03
    count=72 if grassy else 48
    for _ in range(count):
        x,y=rng.uniform(2,N-3,2)
        if grassy:
            h=rng.uniform(2.5,6.5)
            for dx,dy in [(-.68,.68),(-.22,1),(.4,.71)]:
                stroke(rgb,[(x,y),(x+dx*h*.36,y+dy*h*.54),(x+dx*h,y+dy*h)],.49,-.20,(1,.60,1))
            stroke(rgb,[(x+1,y),(x+1.7,y+h*.75)],.47,.07)
        else:
            w=rng.uniform(.7,2.9 if not sandy else 1.65)
            stroke(rgb,[(x-w,y),(x,y+w*.22),(x+w*.6,y+.4)],.62,-.17)
            stroke(rgb,[(x-w*.65,y+.8),(x+.25*w,y+1.1)],.49,.075)


def make_swatch(which, index):
    rng=np.random.default_rng(5619+41*index)
    wash=.928 + .024*soft_noise(rng,19) + .011*soft_noise(rng,6)
    rgb=np.repeat(wash[:,:,None],3,axis=2)
    if which in ("wood","endgrain"):
        grain(rgb,rng,which=="endgrain")
    elif which in ("masonry","stone","paving"):
        stone(rgb,rng,which!="stone")
    elif which in ("earth","grass","sand"):
        soil(rgb,rng,which=="grass",which=="sand")
    elif which in ("plaster","adobe"):
        rgb+=soft_noise(rng,11)[:,:,None]*.021
        for _ in range(25):
            xx,yy=rng.uniform(0,N,2)
            stroke(rgb,[(xx,yy),(xx+rng.uniform(3,10),yy+.7)],.54,-.075)
        if which=="adobe":
            stone(rgb,rng)
    elif which in ("linen","felt"):
        warp=.022*np.sin(X*1.5)*np.sin(Y*1.6)+.02*np.sin(Y*.13+soft_noise(rng,16)*.25)
        rgb+=warp[:,:,None]
        for _ in range(105):
            xx,yy=rng.uniform(0,N,2)
            stroke(rgb,[(xx,yy),(xx+rng.uniform(2,5),yy+rng.uniform(-1,1))],.37,-.065)
    elif which=="straw":
        grain(rgb,rng,False)
        for _ in range(100):
            xx,yy=rng.uniform(0,N,2)
            size=rng.uniform(5,18)
            stroke(rgb,[(xx,yy),(xx+size,yy+rng.uniform(-3,2))],.67,rng.choice((-.20,.08)))
    elif which=="tile":
        rgb+=(.036*np.sin(Y*.24+.8*np.sin(X*.048)))[:,:,None]
        for _ in range(33):
            x,y=rng.uniform(0,N,2)
            stroke(rgb,[(x,y),(x+rng.uniform(.8,5),y+.9)],.45,-.11)
    elif which=="glaze":
        rgb=.62+rgb*.39
        rgb+=.018*np.cos(Y*.19)[:,:,None]
    else:
        rgb[:]=1
    # The PNG is a multicolor modulation, so vertex pigments continue to set hue.
    if which not in ("plain","glaze"):
        shade=np.clip(.93-rgb.mean(axis=2),0,.5)
        rgb[:,:,0]+=shade*.065
        rgb[:,:,2]-=shade*.075
    rgb=np.clip(rgb,.45,1)
    return np.pad(rgb,((PAD,PAD),(PAD,PAD),(0,0)),mode="edge")


@lru_cache(maxsize=1)
def atlas_pixels():
    """One deterministic plate reused across scene resets within a Blender process."""
    pixels=np.ones((SIZE,SIZE,4),dtype=np.float32)
    for index,which in enumerate(CELLS):
        x,y=(index%4)*CELL,(index//4)*CELL
        pixels[y:y+CELL,x:x+CELL,:3]=make_swatch(which,index)
    return pixels


def atlas_image():
    name="Architects' pigments"
    img=bpy.data.images.get(name)
    if img is None:
        img=bpy.data.images.new(name,width=SIZE,height=SIZE,alpha=False)
        img.pixels.foreach_set(atlas_pixels().ravel())
        img.pack()
    return img


def swatch_uv(poly, points, tag):
    kind=TYPE.get(tag,"plain")
    n=poly.normal
    axis=Vector((0,0,1))
    # Keep grain along sawn faces and along the fall of a tiled or thatched roof.
    if kind=="wood":
        edges=[b-a for a,b in zip(points,points[1:]+points[:1])]
        axis=max(edges,key=lambda v:v.length_squared)
    elif kind in ("tile","straw") and .18<abs(n.z)<.96:
        axis=Vector((0,0,1))-n*n.z
    elif abs(n.z)>.72:
        axis=Vector((1,0,0))
    else:
        axis=Vector((0,0,1)).cross(n)
    axis=axis-n*n.dot(axis)
    if axis.length_squared<1e-10:
        axis=n.orthogonal()
    axis.normalize()
    # Canonical orientation keeps adjacent masonry courses and vertical posts upright.
    if axis[max(range(3),key=lambda k:abs(axis[k]))]<0:
        axis.negate()
    second=n.cross(axis).normalized()
    if second.z<-.01:
        second.negate()
    p=np.asarray([(v.dot(axis),v.dot(second)) for v in points])
    low,high=p.min(axis=0),p.max(axis=0)
    span=high-low
    if kind=="wood" and len(points)>4 and max(span)<min(span)*1.48:
        kind="endgrain"
    if kind=="stone" and abs(n.z)<.55 and min(span)>.45 and max(span)>.74:
        kind="masonry"
    if kind in ("adobe","sand") and n.z>.8 and max(span)>1.9:
        kind="earth" if kind=="adobe" else "sand"
    scale=np.maximum(np.asarray(SCALE[kind]),span/.95)
    used=span/scale
    # Place the island at a repeatable different part of its cell without crossing the gutter.
    c=poly.center
    shift=np.mod([c.x*2.79+c.y*.91+c.z*1.21,c.y*1.47+c.x*.89+c.z*2.52],1)
    island=(p-low)/scale+shift*(1-used)
    cell=CELLS.index(kind)
    return (np.array([(cell%4)*CELL,(cell//4)*CELL])+PAD+.5+island*(N-1))/SIZE


def apply_architectural_paint(obj, tags):
    """Apply to a Joinery mesh after object(..., ao=True), keeping authored wool UVs."""
    mesh=obj.data
    matte=mesh.materials.get(MATTE)
    if matte is None:
        return
    old_active=mesh.uv_layers.active
    render_uv=next((layer.name for layer in mesh.uv_layers if layer.active_render),None)
    uv=mesh.uv_layers.new(name=UV_NAME)
    for poly,tag in zip(mesh.polygons,tags,strict=True):
        if mesh.materials[poly.material_index]!=matte:
            continue
        points=[mesh.vertices[i].co for i in poly.vertices]
        for li,coords in zip(poly.loop_indices,swatch_uv(poly,points,tag)):
            uv.data[li].uv=coords
    if old_active:
        mesh.uv_layers.active=old_active
    if render_uv:
        mesh.uv_layers[render_uv].active_render=True
    tree=matte.node_tree
    tex=tree.nodes.new("ShaderNodeTexImage")
    tex.image=atlas_image()
    mapping=tree.nodes.new("ShaderNodeUVMap")
    mapping.uv_map=uv.name
    tree.links.new(mapping.outputs["UV"],tex.inputs["Vector"])
    mix=tree.nodes.new("ShaderNodeMixRGB")
    mix.blend_type="MULTIPLY"
    mix.inputs[0].default_value=1
    base=tree.nodes["Principled BSDF"].inputs["Base Color"]
    vertex=base.links[0].from_socket
    tree.links.new(tex.outputs["Color"],mix.inputs[1])
    tree.links.new(vertex,mix.inputs[2])
    tree.links.new(mix.outputs["Color"],base)
