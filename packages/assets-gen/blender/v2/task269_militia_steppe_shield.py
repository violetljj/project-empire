"""Re-block a fitted plank shield without replacing its rim, facing or hand assembly."""
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector

from mesh import UV_SURFACE
from task269_skirmisher_livery import chevrons, team_face
from units_surface import atlas_surface, colored_texels
from villagers.soldier_garments import front_hit
from villagers.workwear_parts import surface_tree


FILE = Path(__file__).resolve().parent/"authoring/sources/aegis-shield/fitted.blend"


def shield(left,binding):
    with bpy.data.libraries.load(str(FILE),link=False) as (_,incoming):
        incoming.objects = ["Rodin Aegis shield","Aegis shield · continuous dyed canvas","Aegis shield armature fittings"]
    deck,canvas,handle = incoming.objects
    pivot = Vector(handle["grip_point"])
    points = np.array([v.co for v in canvas.data.vertices])
    # Recover the work plane from the original convex facing, not from a new profile.
    normal = Vector(np.linalg.svd(points-points.mean(0))[2][-1])
    if normal.y > 0:
        normal.negate()
    up = Vector((0,0,1))
    right = up.cross(normal).normalized()
    high = normal.cross(right).normalized()
    outward = Vector((.26,-.965,.025)).normalized()
    across = up.cross(outward).normalized()
    rise = outward.cross(across).normalized()
    for part in (deck,canvas,handle):
        bpy.context.scene.collection.objects.link(part)
        part.vertex_groups["Fore.L"].name = "Hand.L"
        for v in part.data.vertices:
            p = v.co-pivot
            u,z,d = p.dot(right),p.dot(high),p.dot(normal)
            v.co = left + across*(1.21*u+.23*z) + rise*(.76*z) + outward*(.60*d)
        part.data.update()
    canvas.data.materials[0] = binding.data.materials["MAT_TEAM_COLOR"]
    # The source facing has a standalone UV. Place those same continuous UVs
    # in the pale wool swatch rather than sampling other garments in the atlas.
    uv = canvas.data.uv_layers[UV_SURFACE].data
    coords = [v.uv.copy() for v in uv]
    limits = [(min(v[k] for v in coords),max(v[k] for v in coords)) for k in (0,1)]
    for f in canvas.data.polygons:
        local = [tuple(.08+.84*(coords[i][k]-a)/(b-a) for k,(a,b) in enumerate(limits)) for i in f.loop_indices]
        team_face(canvas,f,0,binding,local)
    center = sum((v.co for v in canvas.data.vertices),Vector())/len(canvas.data.vertices)
    return (deck,canvas,handle), (center,across,rise,outward)


def insignia(canvas,axes,vest):
    sheets = [np.ones((96,96,4),np.float32) for _ in range(3)]
    for sheet,channels in zip(sheets,colored_texels("cloth","fff2d7",96),strict=True):
        sheet[:,:,:3] = channels
    mat = atlas_surface("Levy · unbleached wool tamga",sheets,metal=False)
    center,across,up,normal = axes
    board = surface_tree(canvas)
    def on_shield(x,z):
        ray = center + .12*x*across + (.025+.117*z)*up + .4*normal
        hit,_,_,_ = board.ray_cast(ray,-normal,.55)
        if hit is None:
            raise ValueError("Shield marking extends beyond the fitted canvas")
        return hit + normal*.005
    tree = surface_tree(vest)
    def on_chest(x,z):
        return front_hit(tree,-.012+.102*x,1.283+.115*z,.013)
    return (chevrons("Levy shield · ivory double chevron",on_shield,mat,bone="Hand.L"),
            chevrons("Sleeveless deel · ivory double chevron",on_chest,mat,cloth=vest))
