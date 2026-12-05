"""Khanate field pioneer with a willow pack saddle, split larch stakes and ditching tools."""
import argparse
from math import cos, sin, tau
from pathlib import Path
import sys
from unittest.mock import patch

import bmesh
import bpy
from mathutils import Vector

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent), str(HERE.parents[1]/"vat")]
from mesh import UV_SURFACE
from task264_land_pioneer import CARRY_AXIS, HAND, MOVES, finish_pioneer, gear_chart, sling
from unit_mesh import UnitMesh
from villagers.body import head_proportions, merge, select, shell
from villagers.build import MOTION_SOURCES
from villagers.textiles import SWATCH, assign_atlas, make_atlas
from villagers.workwear import exposed_skin


ID = "v2_field_pioneer_steppe_nomad"
AUTHORING = HERE/"authoring"
SCRATCH = HERE.parents[3]/"tmp/task-264/steppe-pioneer"
SWATCHES = {"larch":("765441","wood"), "sapwood":("d1b487","wood"),
            "rawhide":("ab7c4c","leather"), "forged":("6d7773","iron")}


def strap(brush, points, width, thickness, material):
    rings = [[(x-width,y,z-thickness), (x+width,y,z-thickness),
              (x+width,y,z+thickness), (x-width,y,z+thickness)] for x,y,z in points]
    brush.sections(rings, material)


def stake(brush, bottom, tip, radius, twist):
    a,b = Vector(bottom),Vector(tip)
    rings = []
    for t,rad in ((0,.82),(.53,.96),(.87,1)):
        center = a.lerp(b,t)
        ring = [center+Vector((radius*rad*cos(phi),radius*rad*.84*sin(phi),
                              (.080*cos(phi+.53+2*twist)+.020*sin(2*phi))*t**3)) for phi in
                (twist+tau*j/7 for j in range(7))]
        rings.append(ring)
    brush.sections(rings,"larch",(True,False))
    crown=b+Vector((-.49*radius,.22*radius,0))
    brush.solid([*rings[-1],crown],[(j,(j+1)%7,7) for j in range(7)],"sapwood")
    # Flat axe-cut along one side leaves a ribbon of pale wood below the sharpened tip.
    mid = a.lerp(b,.67)
    brush.plate([mid+Vector((radius*.94,-.010,.045)),rings[-1][0],rings[-1][1],
                 mid+Vector((radius*.85,.012,-.078))],(.003,.002,0),"ash")


def timber_pack(brush):
    for root,tip,r,angle in (((-.154,.192,.716),(-.343,.408,1.975),.075,.04),
                             ((-.049,.191,.748),(-.191,.427,2.171),.079,.24),
                             ((.100,.198,.744),(.077,.426,2.069),.074,-.11)):
        stake(brush,root,tip,r,angle)
    # One continuous bent-willow pack frame wraps the base of the bundle.
    bends=[(-.242,.288,1.58),(-.246,.232,1.09),(-.235,.169,.765),
           (-.174,.158,.712),(.136,.171,.716),(.189,.197,.785),(.199,.257,1.49)]
    for a,b in zip(bends,bends[1:]):
        brush.rod(a,b,.025,.026,"sapwood",6)
    for z, shift in ((.95,-.018),(1.49,-.083)):
        y=.21+(z-.73)*.17
        brush.rod((shift-.229,y+.069,z),(shift+.209,y+.080,z+.008),.029,.033,"ash",6)
        for x in (shift-.152,shift+.109):
            strap(brush,[(x,y-.074,z+.026),(x+.004,y+.081,z+.038),
                         (x+.005,y+.106,z-.012),(x,y-.061,z-.035)],.025,.007,"rawhide")
    # A measuring cord travels wound around the outer side of the carrier.
    for layer in range(3):
        ring=[]
        for i in range(13):
            a=tau*i/12
            ring.append((.171+.018*layer+.047*cos(a),.270+.104*cos(a),1.159+.118*sin(a)))
        for a,b in zip(ring,ring[1:]):
            brush.rod(a,b,.011,.011,"rawhide",4,(False,False))


def shovel(brush):
    lower,top=Vector((.242,.174,.875)),Vector((.321,.303,1.749))
    brush.rod(lower,top,.018,.020,"sapwood",7)
    brush.rod(lower-Vector((0,0,.048)),lower.lerp(top,.10),.030,.018,"forged",6)
    # Bent-grip spade; its iron shoe follows the breadth of the wood blade.
    side=Vector((.88,-.475,0))
    zaxis=Vector((0,0,1))
    for s in (-1,1):
        brush.rod(top-.014*zaxis,top+s*.045*side+.061*zaxis,.012,.013,"sapwood",5)
    brush.rod(top-.045*side+.061*zaxis,top+.045*side+.061*zaxis,.015,.015,"hide",6)
    silhouette=[(-.067,.02),(-.107,-.005),(-.122,-.126),(-.064,-.202),
                (.008,-.224),(.097,-.172),(.115,-.040),(.070,.024)]
    rim=[lower+x*side+h*zaxis for x,h in silhouette]
    brush.plate(rim,(.010,.018,.001),"ash")
    edge=[rim[i]+Vector((.004,.008,.001)) for i in (2,3,4,5,6)]
    edge.extend([lower+.09*side-.081*zaxis,lower-.072*side-.128*zaxis])
    brush.plate(edge,(.008,.011,0),"forged")


def mattock(brush):
    axis=CARRY_AXIS
    blade=HAND+.880*axis
    brush.rod(HAND-.304*axis,blade+.027*axis,.023,.030,"ash",8)
    for distance in (-.253,-.222,.79):
        p=HAND+distance*axis
        brush.rod(p,p+.030*axis,.027,.028,"rawhide",7)
    side=Vector((1,.29,0)).normalized()
    flat=axis.cross(side).normalized()
    brush.rod(blade-.078*axis,blade+.041*axis,.038,.042,"forged",7)
    # Tapered downcurved pick opposite a broader, flared chopping blade.
    rings=[]
    for reach,drop,width,depth in ((-.345,-.143,.004,.003),(-.268,-.070,.018,.013),
                                   (-.152,-.012,.031,.025),(-.043,.014,.037,.030),
                                   (.066,.012,.044,.036),(.191,-.048,.069,.025),
                                   (.248,-.106,.088,.006)):
        c=blade+side*reach+Vector((0,0,drop))
        rings.append([c+axis*(u*width)+flat*(v*depth) for u,v in
                      ((-1,-.62),(-.77,1),(.77,1),(1,-.62),(0,-1))])
    brush.sections(rings[:-1],"forged",(True,False))
    brush.sections(rings[-2:],"edge",(False,True))


def gear():
    kit=UnitMesh("Larch and rawhide field gear")
    chest=kit.brush("Chest")
    timber_pack(chest)
    for side in (-1,1):sling(chest,side)
    shovel(chest)
    mattock(kit.brush("WorkTool"))
    obj=shell(kit.name,kit.vertices,kit.faces)
    for name,indices in kit.groups.items():
        obj.vertex_groups.new(name=name).add(indices,1,"REPLACE")
    with patch.dict(SWATCH,SWATCHES):
        mat,cells=make_atlas(kit.name,kit.face_materials)
    obj.data.materials.append(mat)
    assign_atlas(obj,kit.face_materials,[gear_chart(f,kit.vertices) for f in kit.faces],None,cells)
    obj.data.set_sharp_from_angle(angle=.81)
    return obj


def simplify(obj,ratio):
    select(obj)
    mod=obj.modifiers.new("Field scale folds","DECIMATE")
    mod.ratio=ratio
    bpy.ops.object.modifier_move_to_index(modifier=mod.name,index=0)
    bpy.ops.object.modifier_apply(modifier=mod.name)


def dress(rig,base):
    for vertex in base.data.vertices:vertex.co=head_proportions(vertex.co)
    base.data.update()
    skin=exposed_skin(base,steppe=True)
    for obj in tuple(bpy.context.scene.objects):
        if obj not in (rig,skin):bpy.data.objects.remove(obj,do_unlink=True)
    simplify(skin,.70)
    with bpy.data.libraries.load(str(AUTHORING/"desktop/steppe-villager-workwear.blend")) as (library,dst):
        dst.objects=[n for n in library.objects if n.startswith(("Cap ·","Mantle ·","Deel ·","Tunic ·",
                         "Boot ·","Belt · split leather strap","Belt · forged brass fittings"))]
    for obj in dst.objects:
        bpy.context.scene.collection.objects.link(obj)
        obj.hide_render=obj.hide_viewport=False
        obj.parent=rig
        for modifier in obj.modifiers:
            if modifier.type=="ARMATURE":modifier.object=rig
        if obj.name.startswith(("Boot ·","Belt · split","Cap ·")):simplify(obj,.74)
        if obj.name.startswith("Mantle ·"):
            team=bpy.data.materials["MAT_TEAM_COLOR"]
            if team.name not in obj.data.materials:obj.data.materials.append(team)
            slot=obj.data.materials.find(team.name)
            uv=obj.data.uv_layers[UV_SURFACE]
            for face in obj.data.polygons:
                if face.center.z>1.49 or face.normal.z<-.35:continue
                face.material_index=slot
                for i in face.loop_indices:
                    p=obj.data.vertices[obj.data.loops[i].vertex_index].co
                    uv.data[i].uv=(.49+.94*p.x,.3+.8*(p.z-1.28))
    body=merge([gear(),*dst.objects,skin])
    body.name=ID
    body.parent=rig
    if not any(m.type=="ARMATURE" for m in body.modifiers):
        body.modifiers.new("Shared male skin","ARMATURE").object=rig
    edit=bmesh.new()
    edit.from_mesh(body.data)
    bmesh.ops.triangulate(edit,faces=[f for f in edit.faces if len(f.verts)>3])
    edit.to_mesh(body.data)
    edit.free()
    body.data.update()
    return body


def build(output_dir: Path,*,threads=2):
    output_dir=Path(output_dir).resolve()
    output_dir.mkdir(parents=True,exist_ok=True)
    SCRATCH.mkdir(parents=True,exist_ok=True)
    bpy.ops.wm.open_mainfile(filepath=str(AUTHORING/"human-base-male.blend"),load_ui=False)
    scene=bpy.context.scene
    scene.render.threads_mode="FIXED"
    scene.render.threads=threads
    rig=bpy.data.objects["Human base rig"]
    rig.animation_data_clear()
    for action in list(bpy.data.actions):bpy.data.actions.remove(action)
    rig.data.pose_position="REST"
    rig["right_grip_point"]=tuple(HAND)
    body=dress(rig,bpy.data.objects["Human base surface"])
    finish_pioneer(body,rig,output_dir,ID,SCRATCH,MOTION_SOURCES/"v2_villager_steppe_nomad.glb",
                   ground_walk=True)


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--output",type=Path,default=AUTHORING/"desktop")
    cli.add_argument("--threads",type=int,default=2)
    args=cli.parse_args(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else [])
    build(args.output,threads=args.threads)
