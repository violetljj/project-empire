"""Six original cloth crests, on separate alpha and player-color materials."""

import math

import bpy
import numpy as np

from building_fittings import team_cloth
from mesh import UV_SURFACE, beam, mesh, plain


def emblem(style, target):
    surface = bpy.data.materials.get(f"MAT_HERALDRY_{style.upper()}")
    if surface:
        return surface
    size = 128
    coordinates = (2*np.arange(size,dtype=np.float32)+1)/size-1
    x,y = np.meshgrid(coordinates,coordinates)
    ax, ay = np.abs(x), np.abs(y)
    r = np.hypot(x, y)
    angle = np.arctan2(y,x)
    if style == "east_asia":
        # The concept sheet's eight-point astronomical ward emblem.
        mark = r < .24 + .55*np.abs(np.cos(4*angle))**7
    elif style == "nordic_viking":
        # The long snout, ear and angled jaw read as three large shapes.
        skull = (y > -.30-.59*x)&(y < .51+.18*x)&(x>-.66)&(x<.37)
        ear = (y>.35)&(y < .76-.94*np.abs(x+.31))&(x<-.07)
        snout = (x>.06)&(x<.76)&(y>.08-.40*x)&(y<.49-.36*x)
        bite = (x>.21)&(np.abs(y-(.10-.41*x))<.059)
        mark = (skull | ear | snout) & ~bite
    elif style == "meso_sun":
        # Square stones occupy the four edges of the horizon disk.
        mark = (r < .354) | ((np.minimum(ax,ay)<.125)&(np.maximum(ax,ay)>.305)&(np.maximum(ax,ay)<.73))
    elif style == "desert_oasis":
        # A shallow upward crescent above a squared well stone.
        mark = (np.hypot(x,y-.115)<.63)&(np.hypot(x,y-.34)>.54)&(y<.49)
        mark |= (ax<.13)&(y>-.77)&(y<-.52)
    elif style == "byzantine_med":
        # Broad fan above a central stem, from the mosaic fan on the style sheet.
        turn=(y+.36)/.99
        stems=(np.abs(ax-.66*np.maximum(0,turn)**.82)<.098)|(np.abs(ax-.34*np.maximum(0,turn))<.076)
        mark=(stems&(y>-.38)&(y<.58)&(r<.84))|((ax<.095)&(y>-.66)&(y<.71))
    elif style == "ironforge_guild":
        # Eight short teeth around the trim sheet's square-bore gear.
        teeth = np.cos(8*angle) > .12
        mark = (np.maximum(ax,ay)>.225) & ((r<.583)|(teeth&(r<.764)))
    else:
        raise ValueError(style)
    edge = mark.copy()
    for dx in range(-5,6):
        for dy in range(-5,6):
            if dx*dx+dy*dy <= 25:
                edge |= np.roll(mark,(dy,dx),axis=(0,1))
    pixels = np.zeros((size,size,4),np.float32)
    pixels[...,:3] = (.012,.015,.017)
    pixels[mark,:3] = (.92,.86,.68)
    pixels[...,3] = edge
    img = bpy.data.images.new("Independent cloth crest " + style,width=size,height=size,alpha=True)
    img.alpha_mode = "STRAIGHT"
    img.colorspace_settings.name = "sRGB"
    img.pixels.foreach_set(pixels.ravel())
    target.parent.mkdir(parents=True,exist_ok=True)
    img.filepath_raw = str(target)
    img.file_format = "PNG"
    img.save()
    img.pack()
    surface = plain(f"MAT_HERALDRY_{style.upper()}",(1,1,1),.86)
    tree = surface.node_tree
    texture = tree.nodes.new("ShaderNodeTexImage")
    texture.image = img
    texture.extension = "CLIP"
    bsdf = tree.nodes.get("Principled BSDF")
    tree.links.new(texture.outputs["Color"],bsdf.inputs["Base Color"])
    cut = tree.nodes.new("ShaderNodeMath")
    cut.operation = "GREATER_THAN"
    cut.inputs[1].default_value = .5
    tree.links.new(texture.outputs["Alpha"],cut.inputs[0])
    tree.links.new(cut.outputs[0],bsdf.inputs["Alpha"])
    return surface


def cloth(work, center, size, support, *, side=False, pole=None, hint="Town standard"):
    x,y,top = center
    width,height = size
    def point(u,v,offset=0):
        wave = (.041*math.sin(math.pi*u)+.018*math.sin(math.tau*u))*(1.25-v)
        hem = height*.15*(1-abs(2*u-1))*(1-v)
        along = (u-.50)*width
        z = top-height*(1-v)+hem
        return (x-wave+offset,y+along,z) if side else (x+along,y+wave+offset,z)

    columns = 9
    faces = [(i,i+1,columns+i+1,columns+i) for i in range(columns-1)]
    mat = team_cloth() if work.detailed else plain("MAT_TEAM_COLOR",(.44,.43,.41),.86)
    mat.use_backface_culling = False
    mesh(hint,[point(i/(columns-1),v) for v in (0,1) for i in range(columns)],faces,mat,smooth=True)
    beam(hint+" lintel",point(-.06,1.028,-.005),point(1.06,1.028,-.005),.050,.044,support,bevel=.008)
    if pole is not None:
        a = point(1.05,1.025,.025)
        beam(hint+" post",(a[0],a[1],pole),(a[0],a[1],a[2]+.045),.052,.052,support,bevel=.009)
    if not work.detailed:
        return
    decal = emblem(work.style,work.review/f"emblem_{work.style}.png")
    mark_width,mark_height = min(.66,height/width*.48),min(.56,width/height*.55)
    for normal in (-1,1):
        verts = [point(.5+(i/(columns-1)-.5)*mark_width,.55+(v-.5)*mark_height,.006*normal)
                 for v in (0,1) for i in range(columns)]
        overlay = mesh(hint+" detached crest",verts,
                       faces if normal == -1 else [face[::-1] for face in faces],
                       decal,smooth=True,auto_uv=False)
        uv = overlay.data.uv_layers.new(name=UV_SURFACE)
        for loop in overlay.data.loops:
            u = (loop.vertex_index % columns)/(columns-1)
            uv.data[loop.index].uv = (u if normal == -1 else 1-u, loop.vertex_index//columns)
