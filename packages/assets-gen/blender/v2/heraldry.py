"""Original civilization decals and three independent player-color regions."""

import math

import bpy
import numpy as np

from mesh import UV_SURFACE, beam, mesh, plain

REGIONS = ("Surcoat", "ShieldFace", "SquadFlag")
TEAM_MATERIAL = "MAT_TEAM_COLOR"


def emblem_pixels(style):
    size = 128
    steps = (2*np.arange(size,dtype=np.float32)+1)/size-1
    x,y=np.meshgrid(steps,steps)
    if style == "west_europe":
        arm = .128+.205*np.abs(y)
        cross = ((np.abs(x)<arm)&(np.abs(y)<.77)) | ((np.abs(y)<arm.T)&(np.abs(x)<.77))
        mark = cross
    elif style == "east_asia":
        # Four long compass points alternate with four shorter diagonal rays.
        angle = np.arctan2(y, x)
        sector = (angle + math.pi / 8) % (math.pi / 4) - math.pi / 8
        long_ray = np.cos(4 * (angle - sector)) > 0
        tip = np.where(long_ray, .80, .58)
        radius = tip * .24 / (.24*np.cos(sector) + (tip-.24)*np.abs(np.sin(sector))/math.tan(math.pi/8))
        mark = np.hypot(x, y) <= radius
    elif style == "desert_oasis":
        outer = x*x + (y-.13)**2 <= .53**2
        cut = x*x + (y-.36)**2 < .47**2
        frame = np.maximum(np.abs(x), np.abs(y))
        mark = (outer & ~cut) | ((frame >= .71) & (frame <= .78))
    else:
        ridge = .48 - .79*np.abs(x)
        mark = (np.abs(x)<.73) & ((np.abs(y-ridge)<.128) | (np.abs(y-ridge+.42)<.128))
    outline = mark.copy()
    for dx in range(-6,7):
        for dy in range(-6,7):
            if dx*dx+dy*dy <= 36:
                outline |= np.roll(mark,(dy,dx),axis=(0,1))
    rgba=np.zeros((size,size,4),np.float32)
    rgba[..., :3] = (.013,.017,.021)
    rgba[mark, :3] = (.83,.63,.30) if style == "east_asia" else (.94,.90,.79)
    rgba[...,3]=outline
    return rgba


def make_decal(style, filename):
    rgba = emblem_pixels(style)
    size = rgba.shape[0]
    image = bpy.data.images.new("Civilization emblem "+style,width=size,height=size,alpha=True)
    image.alpha_mode = "STRAIGHT"
    image.colorspace_settings.name = "sRGB"
    image.pixels.foreach_set(rgba.ravel())
    image.filepath_raw = str(filename)
    image.file_format = "PNG"
    image.save()
    image.pack()
    surface = plain("MAT_HERALDRY_"+style.upper(), (1,1,1), .83)
    tree=surface.node_tree
    source=tree.nodes.new("ShaderNodeTexImage")
    source.image=image
    source.extension="CLIP"
    shader=tree.nodes.get("Principled BSDF")
    tree.links.new(source.outputs["Color"],shader.inputs["Base Color"])
    clip=tree.nodes.new("ShaderNodeMath")
    clip.operation="GREATER_THAN"
    clip.inputs[1].default_value=.5
    tree.links.new(source.outputs["Alpha"],clip.inputs[0])
    tree.links.new(clip.outputs[0],shader.inputs["Alpha"])
    return surface


def rigid_extrusion(name, outline, depth, surface):
    verts = [(x,y,z) for y in (-depth/2,depth/2) for x,z in outline]
    count=len(outline)
    faces=[tuple(range(count)),tuple(range(count,2*count))[::-1]]
    for i in range(count):
        j=(i+1)%count
        faces.append((i,j,j+count,i+count))
    return mesh(name,verts,faces,surface,bevel=.0105)


def place_sticker(name, center, width, height, surface, *, back=False):
    x,y,z=center
    points=[(x-width/2,y,z-height/2),(x+width/2,y,z-height/2),
            (x+width/2,y,z+height/2),(x-width/2,y,z+height/2)]
    uv_points=[(0,0),(1,0),(1,1),(0,1)]
    if back:
        points=points[::-1]
        uv_points=[(1-u,v) for u,v in uv_points[::-1]]
    obj=mesh(name,points,[(0,1,2,3)],surface,auto_uv=False)
    uv=obj.data.uv_layers.new(name=UV_SURFACE)
    for loop in obj.data.loops:
        uv.data[loop.index].uv=uv_points[loop.vertex_index]


def build_samples(style, decal_path):
    cloth=plain(TEAM_MATERIAL,(.78,.78,.78),.82)
    support=plain("Independent harness leather",(.144,.079,.031),.86)
    iron=plain("Dark hand-forged rim",(.135,.130,.115),.55,.75)
    heraldry=make_decal(style,decal_path)

    x=-.77
    chest=[(x-.25,1.02),(x-.16,1.20),(x-.082,1.22),(x-.060,1.14),(x+.06,1.14),
           (x+.082,1.22),(x+.16,1.20),(x+.25,1.02),(x+.19,.82),(x+.235,.325),
           (x+.045,.304),(x,.342),(x-.045,.304),(x-.235,.325),(x-.19,.82)]
    rigid_extrusion(REGIONS[0],chest,.082,cloth)
    beam("Leather belt", (x-.192,-.049,.675),(x+.192,-.049,.675),.064,.038,support,bevel=.008)
    place_sticker("SurcoatDecal",(x,-.044,.933),.35,.35,heraldry)

    if style == "west_europe":
        shield=[(-.242,1.088),(.242,1.088),(.225,.79),(.138,.548),
                (0,.444),(-.138,.548),(-.225,.79)]
    else:
        shield=[(.275*math.cos(math.tau*i/24),.788+.275*math.sin(math.tau*i/24)) for i in range(24)]
    rigid_extrusion("Shield backing and rim",shield,.106,iron)
    center_z=.795
    inset=[(x*.89,center_z+(z-center_z)*.89) for x,z in shield]
    face=rigid_extrusion(REGIONS[1],inset,.023,cloth)
    face.location.y=-.056
    place_sticker("ShieldDecal",(0,-.071,.811),.37,.37,heraldry)

    x=.77
    flag=[(x-.225,1.26),(x+.225,1.26),(x+.225,.55),(x,.662),(x-.225,.55)]
    rigid_extrusion(REGIONS[2],flag,.033,cloth)
    beam("Banner shaft", (x+.225,.025,0),(x+.225,.025,1.42),.058,.058,support,bevel=.010)
    beam("Pennant crossbar", (x-.25,.021,1.265),(x+.249,.021,1.265),.039,.041,iron,bevel=.006)
    place_sticker("FlagDecalFront",(x,-.020,.972),.366,.366,heraldry)
    place_sticker("FlagDecalBack",(x,.020,.972),.366,.366,heraldry,back=True)
    for x in (-.77,0):
        beam("Unstained mounting stand",(x,.052,0),(x,.052,.455),.071,.071,support,bevel=.01)


def check_samples(document, style):
    names={mat["name"]:i for i,mat in enumerate(document["materials"])}
    matte=names[TEAM_MATERIAL]
    actual=set()
    for node in document["nodes"]:
        if "mesh" not in node:
            continue
        materials={p.get("material") for p in document["meshes"][node["mesh"]]["primitives"]}
        if matte in materials:
            actual.add(node["name"])
    if actual != set(REGIONS):
        raise ValueError(f"Unexpected player-color regions {actual}")
    base=document["materials"][matte]["pbrMetallicRoughness"].get("baseColorFactor",[1,1,1,1])
    if len(set(base[:3])) != 1:
        raise ValueError("Player-color material contains a civilization tint")
    decal=document["materials"][names["MAT_HERALDRY_"+style.upper()]]
    if decal.get("alphaMode") != "MASK" or "baseColorTexture" not in decal["pbrMetallicRoughness"]:
        raise ValueError("Expected an independent alpha-masked heraldry decal")
    return {"teamRegions":list(REGIONS),"decal":decal["name"]}
