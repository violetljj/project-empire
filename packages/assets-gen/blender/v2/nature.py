"""Blackwood vegetation, adapted rock scans and readable resource deposits."""

from math import cos, sin, tau
from random import Random

import bmesh
import bpy
from mathutils import Matrix, Vector

from foliage import Crown, birch_bark
from mesh import activate, beam, material, mesh, plain, profile_z, tube

SCAN_IDS = {"rock":"boulder_01", "cliff_block":"rock_face_02"}
TREE_SPECIES = ("oak", "pine", "birch")
NATURE_KEYS = ("shrub", "berry_bush", "rock", "cliff_block", "gold_mine", "stone_mine")


def limb(label, centers, radii, bark, sides=8):
    points=[]
    faces=[]
    centers=[Vector(center) for center in centers]
    for i,(point,radius) in enumerate(zip(centers,radii,strict=True)):
        direction=(centers[min(i+1,len(centers)-1)]-centers[max(i-1,0)]).normalized()
        across=direction.cross(Vector((0,1,0)))
        if across.length < .02:
            across=direction.cross(Vector((1,0,0)))
        across.normalize()
        up=direction.cross(across)
        points.extend(point+radius*(across*cos(tau*j/sides)+up*sin(tau*j/sides)) for j in range(sides))
        if i:
            start=(i-1)*sides
            for j in range(sides):
                k=(j+1)%sides
                faces.append((start+j,start+k,start+k+sides,start+j+sides))
    faces.extend((tuple(range(sides))[::-1],tuple(range(len(points)-sides,len(points)))))
    return mesh(label,points,faces,bark,smooth=True)


def broadleaf(species, variant):
    rng=Random(370+variant*19+(300 if species=="birch" else 0))
    birch=species=="birch"
    bark=birch_bark() if birch else "wood_bark"
    height=(3.26 if birch else 2.79)*(1+.09*variant)
    root=.081 if birch else .173
    scale=.81 if birch else 1.27
    for i in range(5):
        a=i*tau/5+.6
        spread=.255 if birch else .37
        limb("Visible root flare",[(.06*cos(a),.06*sin(a),.251),(spread*.64*cos(a),spread*.64*sin(a),.082),
             (spread*cos(a),spread*sin(a),.021)],[root*.69,root*.45,.014],bark,sides=6)
    drift=rng.uniform(-.26,.27)
    limb("Swept tree trunk",[(0,0,0),(.02,.025,.36),(.05,-.07,height*.35),
             (drift,.037,height*.68),(drift*1.42,-.075,height)],
             [root*1.28,root,.75*root,.48*root,.013],bark,sides=12)
    crown=Crown()
    branches=(11 if birch else 8)+variant
    if birch and variant==2:
        limb("Secondary forked silver birch leader",[(.054,.024,.30),(-.28,-.21,1.22),
             (-.47,-.31,height*.72),(-.55,-.32,height*.94)],[.057,.062,.038,.010],bark)
        crown.cluster((-.55,-.32,height*.91),.91,rng,18,drop=.65)
    for i in range(branches):
        a=i*2.399963+rng.uniform(-.34,.32)
        t=i/branches
        reach=scale*(.56+.46*sin(tau*(t*.51+.043))+.14*rng.random())
        base=height*(.38+.40*t)
        outer=Vector((cos(a)*reach,sin(a)*reach,base+height*(.24-.1*t)))
        elbow=Vector((cos(a)*reach*.53,sin(a)*reach*.53,base+height*.094))
        limb("Curved lateral branch",[(drift*.25*t,0,base),elbow,outer],
             [root*(.60-.27*t),root*(.36-.12*t),.010],bark,sides=7)
        crown.cluster(outer, (1.18 if birch else 1.60)*(1+.035*variant-.22*t),rng,20,drop=.73 if birch else .50)
        crown.cluster(elbow.lerp(outer,.37),(.88 if birch else 1.19)*(1-.18*t),rng,13,drop=.60)
        for side in (-1,1):
            mid=elbow.lerp(outer,.43)
            off=Vector((cos(a+side*.64),sin(a+side*.64),rng.uniform(.24,.52)))*reach*.40
            beam("Smaller divergent twig",mid,mid+off,.023,.022,bark,bevel=0)
            crown.cluster(mid+off,(.72 if birch else .94)*(1-.18*t),rng,12)
    crown.cluster((drift,-.075,height*.99),.98 if birch else 1.28,rng,24)
    crown.finish(species)


def pine(variant):
    height=(3.38,3.94,3.64)[variant]
    rng=Random(1917+variant*661)
    bark="wood_bark"
    sway=(-.19,.065,.238)[variant]
    limb("Scots pine orange-grey stem",[(0,0,0),(.01,-.016,.42),(.027,.038,height*.51),
          (sway*.61,.04,height*.79),(sway,.03,height)], [.173,.113,.081,.048,.012],bark,sides=11)
    crown=Crown()
    for floor in range(8):
        f=floor/8
        base=height*(.33+.62*f)+(variant==2)*.21
        for j in range(5+(floor<3)):
            a=tau*j/(5+(floor<3))+floor*.38+rng.uniform(-.19,.19)
            length=(1.28 if variant==0 else 1.10)*(1-f)*rng.uniform(.76,1.23)+.12
            x,y=cos(a),sin(a)
            root=(sway*f,.021,base)
            elbow=(x*length*.48,y*length*.47,base-.085)
            tip=(x*length+sway*f,y*length,base+.035+.16*f)
            limb("Pine whorl branch",[root,elbow,tip],[.047*(1-f)+.009,.029*(1-f)+.006,.007],bark,sides=6)
            for k in range(5):
                s=.32+k*.13
                spot=Vector(root).lerp(Vector(tip),s)
                for side in (-1,1):
                    spread=a+side*(1.12-.46*s)
                    path=Vector((cos(spread),sin(spread),rng.uniform(-.11,.29)))*(length*.40+.16)
                    crown.blade(spot,path,length*.34+.105,rng.uniform(-.56,.78))
    crown.cluster((sway,.03,height-.095),.66,rng,15)
    crown.finish("pine")


def shrub(berries):
    rng=Random(87 if berries else 47)
    crown=Crown()
    for i in range(14):
        a=i*2.399963
        r=rng.uniform(.17,.57)
        h=rng.uniform(.27,.66)
        tip=(cos(a)*r,sin(a)*r,h)
        limb("Splayed shrub stems",[(0,0,.001),(tip[0]*.44,tip[1]*.44,h*.46),tip],
             [.027,.015,.005],"wood_bark",sides=5)
        crown.cluster(tip,.51 if berries else .60,rng,10,drop=.62)
    crown.finish("berry" if berries else "shrub")
    if berries:
        berry=plain("Burgundy ripe berries",(.43,.035,.023),.42)
        for i in range(17):
            a=tau*i/17
            r=rng.uniform(.42,.62)
            z=rng.uniform(.25,.68)
            profile_z("Berries at the exposed twigs",[(.012,z),(.050,z+.038),(.038,z+.068),(.010,z+.081)],
                      berry,center=(cos(a)*r,sin(a)*r),sides=6,cap=True)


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
    bpy.ops.import_scene.gltf(filepath=str(scan_root/scan/f"{scan}_1k.gltf"))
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
    for empty in [o for o in bpy.context.scene.objects if o.type=="EMPTY"]:
        bpy.data.objects.remove(empty,do_unlink=True)


def ore(gold):
    rng=Random(9812 if gold else 531)
    surface="stone_rough" if gold else "stone_limestone"
    gold_surface=plain("Patchy tarnished metallic ore",(.46,.292,.095),.53,.52)
    for i in range(9):
        a=i*2.399963
        r=0 if not i else rng.uniform(.17,.49)
        label="Angled gold-bearing host rock" if gold else "Quarried pale bedrock"
        z=rng.uniform(.35,.73)*(1-r*.77)
        radius=rng.uniform(.18,.42)*(1-r*.58)
        center=(cos(a)*r,sin(a)*r)
        shard=profile_z(label,[(radius*.82,0),(radius,.13),(radius*.72,z*.72),(radius*.36,z)],
                        surface,center=center,sides=7,cap=True)
        for index,vertex in enumerate(shard.data.vertices):
            step=index//7
            ox,oy=vertex.co.x-center[0],vertex.co.y-center[1]
            scrape=rng.uniform(.81,1.12)
            vertex.co.x=center[0]+ox*scrape+.018*step*cos(a)
            vertex.co.y=center[1]+oy*scrape+.025*step*sin(a)
            if step:
                vertex.co.z*=rng.uniform(.88,1.12)
        shard.data.update()
        if gold:
            for _ in range(4):
                u=rng.uniform(-radius*.44,radius*.44)
                v=rng.uniform(-radius*.44,radius*.44)
                profile_z("Small exposed gold boss",[(.049,z*.77),(.074,z*.87),(.047,z*.97)],
                          gold_surface,center=(center[0]+u,center[1]+v),sides=5,cap=True)


def build(key, variant, source):
    if key in ("oak_tree","birch_tree"):
        broadleaf(key.split("_")[0],variant)
    elif key=="pine_tree":
        pine(variant)
    elif key in SCAN_IDS:
        scanned_rock(key,source)
    elif key in ("shrub","berry_bush"):
        shrub(key=="berry_bush")
    elif key in ("gold_mine","stone_mine"):
        ore(key=="gold_mine")
