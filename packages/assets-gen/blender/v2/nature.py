"""Blackwood vegetation, adapted rock scans and readable resource deposits."""

from math import cos, sin, tau
from random import Random

import bmesh
import bpy
from mathutils import Matrix, Vector

from berry_bush import build_thicket
from foliage import Crown
from heartwood import branch, interpolate, leader
from tree_bark import bark as stem_material
from artisan_nature import BIRCH_KEYS, PINE_KEYS, fit
from artisan_pine import pine
from artisan_rock import seat_boulder
from artisan_nature_oak import oak, oak_key
from gold_reef import gold_deposit
from stone_quarry import stone_deposit
from nature_tree import limb
from mesh import activate, beam, material

SCAN_IDS = {"rock":"boulder_01", "cliff_block":"rock_face_02"}
TREE_SPECIES = ("oak", "pine", "birch")
NATURE_KEYS = ("shrub", "berry_bush", "rock", "cliff_block", "gold_mine", "stone_mine")
DEPOSITS = {"gold_mine": gold_deposit, "stone_mine": stone_deposit}


def birch(variant, *, interior=False):
    rng = Random(670+variant*19)
    bark = stem_material("birch")
    height = 3.26*(1+.09*variant)
    root, scale = .084, .81
    drift = rng.uniform(-.26, .27)
    spine = [Vector(p) for p in [(0,0,0), (.02,.025,.36), (.05,-.07,height*.35),
                                 (drift,.037,height*.68), (drift*1.42,-.075,height)]]
    leader("birch", variant, interior, spine, root, bark)
    crown=Crown(interior=interior)
    branches=11+variant
    if variant==2:
        branch("Secondary forked silver birch leader",
               [interpolate(spine,.26),(-.046,-.036,.51),(-.20,-.16,.86),
                (-.28,-.21,1.22),(-.47,-.31,height*.72),(-.55,-.32,height*.94)],
               [.050,.073,.063,.060,.038,.010],bark,sides=5 if interior else 9)
        crown.cluster((-.55,-.32,height*.91),.91,rng,18,drop=.65)
    for i in range(branches):
        a=i*2.399963+rng.uniform(-.34,.32)
        t=i/branches
        reach=scale*(.56+.46*sin(tau*(t*.51+.043))+.14*rng.random())
        base=height*(.38+.40*t)
        outer=Vector((cos(a)*reach,sin(a)*reach,base+height*(.24-.1*t)))
        elbow=Vector((cos(a)*reach*.53,sin(a)*reach*.53,base+height*.094))
        limb("Curved lateral branch",[interpolate(spine,base),elbow,outer],
             [root*(.60-.27*t),root*(.36-.12*t),.010],bark,sides=3 if interior else 7)
        crown.cluster(outer,1.18*(1+.035*variant-.22*t),rng,20,drop=.73)
        crown.cluster(elbow.lerp(outer,.37),.88*(1-.18*t),rng,13,drop=.60)
        for side in (-1,1):
            mid=elbow.lerp(outer,.43)
            off=Vector((cos(a+side*.64),sin(a+side*.64),rng.uniform(.24,.52)))*reach*.40
            if not interior:
                beam("Smaller divergent twig",mid,mid+off,.023,.022,bark,bevel=0)
            crown.cluster(mid+off,.72*(1-.18*t),rng,12)
    crown.cluster((drift,-.075,height*.99),.98,rng,24)
    crown.finish("birch")



def back_cliff(obj):
    """Continue the scanned face into an enclosed piece for placement at an edge."""
    exterior=bmesh.new()
    exterior.from_mesh(obj.data)
    boundary=[edge for edge in exterior.edges if edge.is_boundary]
    if not boundary:
        exterior.free()
        return
    backing=material("terrain_cliff")
    obj.data.materials.append(backing)
    side_material=len(obj.data.materials)-1
    rear=max(v.co.y for v in exterior.verts)+.16
    shell=bmesh.ops.extrude_edge_only(exterior,edges=boundary)["geom"]
    raised=[item for item in shell if isinstance(item,bmesh.types.BMVert)]
    rim=[item for item in shell if isinstance(item,bmesh.types.BMEdge) and item.is_boundary]
    for vertex in raised:
        vertex.co.y=rear+.091*sin(vertex.co.x*8.7+vertex.co.z*5.1)
    caps=bmesh.ops.holes_fill(exterior,edges=rim,sides=0)["faces"]
    extension=[item for item in shell if isinstance(item,bmesh.types.BMFace)] + caps
    uv=exterior.loops.layers.uv.active
    for face in extension:
        face.material_index=side_material
        normal=face.normal
        for loop in face.loops:
            x,y,z=loop.vert.co
            loop[uv].uv=(x if abs(normal.y)>.3 else y,z)
    bmesh.ops.recalc_face_normals(exterior,faces=list(exterior.faces))
    exterior.to_mesh(obj.data)
    exterior.free()


def scanned_rock(key, scan_root):
    scan=SCAN_IDS[key]
    source=scan_root if key=="rock" and scan_root.is_file() else scan_root/scan/f"{scan}_1k.gltf"
    bpy.ops.import_scene.gltf(filepath=str(source.resolve()))
    cliff=key=="cliff_block"
    objects=[o for o in bpy.context.scene.objects if o.type=="MESH"]
    for obj in objects:
        matrix=obj.matrix_world.copy()
        obj.parent=None
        obj.data.transform(matrix)
        obj.matrix_world=Matrix.Identity(4)
    activate(*objects)
    bpy.ops.object.join()
    obj=bpy.context.object
    editable=bmesh.new()
    editable.from_mesh(obj.data)
    bmesh.ops.remove_doubles(editable,verts=list(editable.verts),dist=.000002)
    bmesh.ops.recalc_face_normals(editable,faces=list(editable.faces))
    editable.to_mesh(obj.data)
    editable.free()
    obj.data.calc_loop_triangles()
    target=2550 if cliff else 3350
    if source == scan_root and (len(obj.data.loop_triangles) != target or obj.data.materials[0].name != scan):
        raise ValueError("Use the original 3350-triangle boulder_01 scan, not a finished asset")
    decimate=obj.modifiers.new("RTS LOD preserving photographic UVs","DECIMATE")
    decimate.ratio=min(1.0,target/len(obj.data.loop_triangles))
    bpy.ops.object.modifier_apply(modifier=decimate.name)
    bpy.context.view_layer.update()
    desired=(2.5,1.56,1.63) if cliff else (1.18,1.02,.84)
    proportions=tuple(desired[axis]/obj.dimensions[axis] for axis in range(3))
    for vertex in obj.data.vertices:
        for axis in range(3):
            vertex.co[axis] *= proportions[axis]
    obj.data.update()
    if cliff:
        back_cliff(obj)
    else:
        seat_boulder(obj)
        fit(key)
    for empty in [o for o in bpy.context.scene.objects if o.type=="EMPTY"]:
        bpy.data.objects.remove(empty,do_unlink=True)


def build(key, variant, source):
    if key in ("oak_tree", "oak_tree_lod1"):
        stem_material("oak")
        oak(variant, interior=key.endswith("_lod1"))
        fit(oak_key(variant))
    elif key in ("birch_tree", "birch_tree_lod1"):
        birch(variant,interior=key.endswith("_lod1"))
        fit(BIRCH_KEYS[variant])
    elif key in ("pine_tree", "pine_tree_lod1"):
        stem_material("pine")
        pine(variant,interior=key.endswith("_lod1"))
        fit(PINE_KEYS[variant])
    elif key in SCAN_IDS:
        scanned_rock(key,source)
    elif key in ("shrub", "berry_bush"):
        build_thicket(berry=key=="berry_bush")
        fit(key)
    elif key.removeprefix("rich_") in DEPOSITS:
        DEPOSITS[key.removeprefix("rich_")](rich=key.startswith("rich_"))
        fit(key)
