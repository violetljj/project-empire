"""Original, deterministic brushwork baked into miniature landscape GLBs.

Opaque PNG atlases keep the terrain art compatible with the stock glTF PBR
shader. Faces choose an atlas cell; baked vertex colours carry pigment and AO.
"""
from pathlib import Path
from functools import lru_cache
import bpy
import imbuf
import numpy as np

N = 128
PATTERNS = {
    "bark": "grain", "bark_lit": "grain", "bark_shade": "grain", "palm_bark":"palm_grain",
    "oak_green":"leaves","oak_shade":"leaves","oak_lime":"leaves","oak_sage":"leaves",
    "spruce":"needles","spruce_mid":"needles","spruce_deep":"needles","spruce_light":"needles",
    "slate":"strata","shale":"strata","rock_lit":"strata","quartz":"strata",
    "pelt":"pelt", "frond":"pinna", "frond_dark":"pinna","frond_light":"pinna",
    "indigo":"enamel", "enamel":"glass", "recess":"carving",
}


@lru_cache(maxsize=1)
def original_painting():
    # The production board is versioned together with these swatch coordinates.
    path = Path(__file__).resolve().parents[1] / "concepts" / "ecology.png"
    image = imbuf.load(str(path))
    with image.with_buffer() as view:
        pixels = np.asarray(view)[::-1, :, :3].copy()
    image.free()
    return pixels


def swatch(corners, width=N, height=N):
    """Bilinearly unwarp a painted surface on the concept board to a UV tile."""
    yy,xx = np.mgrid[:height,:width]
    u = xx[..., None] / (width - 1)
    v = yy[..., None] / (height - 1)
    bl,br,tr,tl = map(np.array,corners)
    position = (bl*(1-u)+br*u)*(1-v) + (tl*(1-u)+tr*u)*v
    ix,iy = np.floor(position).astype(int).transpose(2,0,1)
    dx = (position[:,:,0]-ix)[...,None]
    dy = (position[:,:,1]-iy)[...,None]
    source = original_painting()
    return (((source[iy,ix]*(1-dx)+source[iy,ix+1]*dx)*(1-dy))+
            ((source[iy+1,ix]*(1-dx)+source[iy+1,ix+1]*dx)*dy)).astype(np.uint8)


SURFACES = {
    "enamel": [(1258,423),(1448,413),(1422,377),(1231,380)],
    "glass": [(1269,498),(1450,488),(1451,438),(1268,446)],
    "carving": [(1258,600),(1458,581),(1455,541),(1256,556)],
    "strata": [(177,565),(275,537),(284,497),(177,517)],
    "pinna": [(1165,92),(1180,98),(1189,71),(1175,65)],
    "palm_grain": [(972,278),(995,280),(1061,161),(1033,165)],
    "pelt": [(1320,176),(1410,171),(1406,148),(1320,149)],
    "leaves": [(585,120),(633,110),(632,83),(581,94)],
    "needles": [(229,64),(274,55),(273,43),(228,48)],
    "grain": [(123,212),(141,204),(177,142),(165,149)],
}


def texture_image(name, pixels):
    h,w=pixels.shape[:2]
    image=bpy.data.images.new(name,width=w,height=h,alpha=pixels.shape[2]==4)
    rgba=np.ones((h,w,4),dtype=np.float32)
    # Blender's generated 8-bit sRGB image buffers expose display-encoded bytes.
    rgba[:,:,:pixels.shape[2]]=pixels.astype(np.float32)/255
    image.pixels.foreach_set(rgba.reshape(-1))
    image.pack()
    return image


def add_sprays(mesh, mat, brush_uv, kind):
    corners = ([(211,244),(366,244),(366,194),(211,194)] if kind=="pine"
               else [(713,250),(858,250),(858,164),(713,164)])
    rgb=swatch(corners,192,96)
    r,g,b=rgb.astype(float).transpose(2,0,1)
    # Preserve ochre sunlit leaves and dark twigs while keying out warm parchment.
    mask=np.clip(np.maximum((230-r)/26,(188-b)/35),0,1)
    h,w=mask.shape
    yy,xx=np.mgrid[:h,:w]
    # Re-key the actual paint to the canopy palette. Source paper/gold highlights
    # cannot bleed into mip levels, including the fully transparent outer texels.
    luma=.26*r+.60*g+.14*b
    bark_signal=np.clip((r-g-14)/38,0,1)*np.clip((161-luma)/70,0,1)
    base=np.array([111,139,94] if kind=="pine" else [138,153,81],dtype=float)
    light=np.clip((luma-110)/110,-.68,.73)
    foliage=base[None,None,:]+light[...,None]*np.array([40,37,24])
    twig=np.array([108,97,67]) + light[...,None]*np.array([17,16,12])
    rgb=np.clip(foliage*(1-.55*bark_signal[...,None])+twig*.55*bark_signal[...,None],0,255)
    # A feathered lobed outline removes the four straight crop edges.
    u=(xx/(w-1)-.5)*2
    v=(yy/(h-1)-.5)*2
    boundary=u*u+(v-.12*np.sin(u*5))**2*(1+.10*np.cos(u*11))
    mask*=np.clip((1.03-boundary)*12,0,1)
    # The captured branch is clipped at the panel edge; taper the root into its carrier mesh.
    distance=np.minimum.reduce([xx,w-1-xx,yy,h-1-yy])
    mask*=np.clip(distance/3,0,1)
    pixels=np.dstack([rgb,(mask*255).astype(np.uint8)])
    image=texture_image(kind+" branch sprays",pixels)
    tree=mat.node_tree
    bsdf=tree.nodes["Principled BSDF"]
    tex=tree.nodes.new("ShaderNodeTexImage")
    tex.image=image
    tex.extension="EXTEND"
    tree.links.new(tex.outputs["Color"],bsdf.inputs["Base Color"])
    cut=tree.nodes.new("ShaderNodeMath")
    cut.operation="GREATER_THAN"
    cut.inputs[1].default_value=.43
    tree.links.new(tex.outputs["Alpha"],cut.inputs[0])
    tree.links.new(cut.outputs[0],bsdf.inputs["Alpha"])
    for polygon in mesh.polygons:
        if mesh.materials[polygon.material_index]!=mat:
            continue
        for i in polygon.loop_indices:
            mesh.uv_layers.active.data[i].uv=brush_uv[mesh.loops[i].vertex_index]


def panel(pattern):
    im=np.full((N,N,3),250.,dtype=float)
    if pattern in SURFACES:
        painted=swatch(SURFACES[pattern]).astype(float)
        if pattern in ("grain","leaves","needles","strata","pinna","palm_grain"):
            # Preserve the model's palette and AO. The reference contributes strokes,
            # varied facets, lichen and leaf glints without baking its lighting twice.
            mean=painted.mean(axis=(0,1))
            painted=np.clip((painted/np.maximum(mean,1))*.72+.18,.34,1)*255
        if pattern in ("leaves","needles"):
            # Compact brush values keep the textured sprigs and their carrier
            # volumes in one colour family at the map's orthographic scale.
            lum=painted.mean(axis=-1)
            painted=np.clip(217+(lum[...,None]-lum.mean())*.55+
                            (painted-painted.mean(axis=-1,keepdims=True))*.30,175,250)
        if pattern in ("leaves","needles","strata","grain","pinna"):
            repeat=(3,3) if pattern in ("leaves","needles") else ((1,3) if pattern=="grain" else (2,2))
            a,b=repeat
            yy,xx=np.mgrid[:N,:N]
            # Mirrored tiling keeps seams out of the hand-painted brushwork.
            u=(xx*b/N)%2
            v=(yy*a/N)%2
            ix=(np.minimum(u,2-u)*(N-1)).astype(int)
            iy=(np.minimum(v,2-v)*(N-1)).astype(int)
            painted=painted[iy,ix]
        if pattern=="pelt":
            y,x=np.mgrid[:N,:N]
            spine=np.clip((y/(N-1)-.70)/.30,0,1)[...,None]
            painted=painted*(1-spine)+np.array([177,107,59])*spine
        if pattern in ("grain","palm_grain"):
            y,x=np.mgrid[:N,:N]
            wave=(x*2.2+3*np.sin(y*.073+x*.038)) if pattern=="grain" else (y*.78+np.sin(x*.10)*1.24)
            bright=np.clip(np.cos(wave)-.35,0,1)
            painted=np.clip(painted-bright[...,None]*np.array([24,27,29]),0,255)
        return painted.astype(np.uint8)
    return np.clip(im,0,255).astype(np.uint8)


def apply_atlas(obj, pigments, offset):
    mesh=obj.data
    patterns=["flat"] + sorted({PATTERNS[key] for key in pigments if key in PATTERNS})
    if len(patterns)==1:
        return
    atlas=np.concatenate([panel(key) for key in patterns],axis=1)
    width=N*len(patterns)
    image=texture_image(obj.name+" brushwork",atlas)
    uv=mesh.uv_layers.new(name="Brush projection")
    vertices=[v.co for v in mesh.vertices]
    span=np.ptp(np.array(vertices),axis=0)
    lower=np.min(np.array(vertices),axis=0)
    for poly, key in zip(mesh.polygons,pigments):
        pattern=PATTERNS.get(key,'flat')
        cell=patterns.index(pattern)
        norm=poly.normal
        for loop_index in poly.loop_indices:
            p=vertices[mesh.loops[loop_index].vertex_index]
            original=p-offset
            dim=np.maximum(span,.0001)
            xx,yy,zz=(np.array(p)-lower)/dim
            if pattern=="enamel":
                u=original.x/.53+.5
                v=1-min(1,abs(original.y)/.178)
            elif pattern=="pelt":
                u=(.282-original.y)/.49
                v=(original.z-.328)/.29
            elif pattern=="glass":
                u=(original.x/.40+.5) if abs(norm.y)>.6 else (original.y/.195+.5)
                v=(original.z-.396)/.18
            elif pattern=="carving":
                u=(original.x/.50+.5) if abs(norm.y)>.6 else (original.y/.4+.5)
                v=(original.z-.13)/.13
            elif pattern in ('grain','palm_grain','strata'):
                u=xx if abs(norm.y)>abs(norm.x) else yy
                v=zz if abs(norm.z)<.75 else (yy if abs(norm.y)>abs(norm.x) else xx)
            else:
                u=xx if abs(norm.y)>abs(norm.x) or abs(norm.z)>.6 else yy
                v=yy if abs(norm.z)>.66 else zz
            uv.data[loop_index].uv=((cell*N+1+max(0,min(1,u))*(N-2))/width,
                                   (1+max(0,min(1,v))*(N-2))/N)
    for mat in mesh.materials:
        if mat.name.startswith("MAT_FOLIAGE_SPRAYS"):
            continue
        tree=mat.node_tree
        base=tree.nodes["Principled BSDF"].inputs["Base Color"]
        vertex=base.links[0].from_socket
        tex=tree.nodes.new("ShaderNodeTexImage")
        tex.image=image
        tex.extension='EXTEND'
        mul=tree.nodes.new("ShaderNodeMixRGB")
        mul.blend_type='MULTIPLY'
        mul.inputs[0].default_value=1
        tree.links.new(tex.outputs["Color"],mul.inputs[1])
        tree.links.new(vertex,mul.inputs[2])
        tree.links.new(mul.outputs["Color"],base)
