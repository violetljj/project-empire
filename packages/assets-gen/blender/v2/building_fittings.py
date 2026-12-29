"""Player-color cloth and architectural fittings shared by the Blackwood buildings."""

from math import pi, sin
from pathlib import Path

import bpy

from heraldry import TEAM_MATERIAL, make_decal
from mesh import UV_SURFACE, beam, box, material, mesh, surface_uv


def team_cloth():
    surface = bpy.data.materials.get(TEAM_MATERIAL)
    if surface is None:
        surface = material("cloth_linen").copy()
        surface.name = TEAM_MATERIAL
        tree = surface.node_tree
        color = tree.nodes.get("Principled BSDF").inputs["Base Color"]
        for link in list(color.links):
            tree.links.remove(link)
        color.default_value = (.81, .81, .81, 1)
    return surface


def foundation(name, footprint, height, surface):
    width, depth = footprint
    # Break the perfect slab outline at the corners and keep the usable grid
    # extents exactly on the middle edges, where adjacent wall bays join.
    x,y=width/2,depth/2
    cut=min(x,y)*.075
    outline=((-x+cut,-y),(x-cut*1.4,-y),(x,-y+cut),(x,y-cut*.75),
             (x-cut,y),(-x+cut*1.63,y),(-x,y-cut),(-x,-y+cut*1.23))
    step=min(height*.18,.024)
    rings=((0,.99),(.37,1),(1,1-step/min(x,y)))
    vertices=[(px*radius,py*radius,height*z) for z,radius in rings for px,py in outline]
    count=len(outline)
    faces=[tuple(range(count))[::-1],tuple(range(2*count,3*count))]
    for level in range(2):
        a,b=count*level,count*(level+1)
        for i in range(count):
            j=(i+1)%count
            faces.append((a+i,a+j,b+j,b+i))
    return mesh(name,vertices,faces,surface)


def banner(style, decal_dir, center, width, height, *, support="wood_old_planks",
           floor=None, edging=None):
    """Give the team color and the two-sided crest their own materials and UVs."""
    x, y, top = center
    width *= 1.18
    height *= 1.22
    if floor is not None:
        beam("Standard pole", (x+width*.57,y,floor), (x+width*.57,y,top+.09),
             .042,.044,support,bevel=.006)
    beam("Banner crosspiece", (x-width*.56,y,top+.024), (x+width*.59,y,top+.024),
         .039,.039,support,bevel=.005)

    def cloth_point(u, v, offset=0):
        flutter = width*(.079*sin(pi*u) + .027*sin(3*pi*u))*(1.1-v)
        notch = (1-abs(2*u-1))*(1-v)*height*.16
        return (x+(u-.5)*width, y+flutter+offset, top-height*(1-v)+notch)

    # Keep the decal coupled to the same cloth folds on both faces.
    count = 9
    face = [(i,i+1,count+i+1,count+i) for i in range(count-1)]
    cloth = mesh("Player pennant", [cloth_point(i/(count-1),v) for v in (0,1) for i in range(count)],
                 face, team_cloth(), smooth=True, auto_uv=False)
    surface_uv(cloth)
    if edging is not None:
        # Stitch to the actual strips. Sampling an analytic wave again
        # between strips can leave the trim on the wrong side of the silk.
        edging(cloth_point, count-1, width, height)
    name = f"MAT_HERALDRY_{style.upper()}"
    decal = bpy.data.materials.get(name) or make_decal(style, Path(decal_dir)/f"emblem_{style}.png")
    clip_width = min(.72, height/width*.72)
    clip_height = min(.61, width/height*.65)
    for side in (-1,1):
        mark = mesh("Player pennant heraldry",
                    [cloth_point(.5+(i/(count-1)-.5)*clip_width,.56+(v-.5)*clip_height,.005*side)
                     for v in (0,1) for i in range(count)],
                    face if side == -1 else [quad[::-1] for quad in face], decal, smooth=True, auto_uv=False)
        uv = mark.data.uv_layers.new(name=UV_SURFACE)
        for loop in mark.data.loops:
            u = (loop.vertex_index % count)/(count-1)
            uv.data[loop.index].uv = (u if side == -1 else 1-u, loop.vertex_index//count)
    return (x+width*.57,y,top+.09)
