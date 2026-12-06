"""Authored Khanate scout: dun pony, short riding deel, scout pouch and fitted sabre."""
import argparse
from math import cos, pi, radians, sin
from pathlib import Path
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE),str(HERE.parent)]

from finish import attach_geometry_ao, bake_scene_geometry, pack_png_textures, verify_glb
from heraldry import TEAM_MATERIAL
from mesh import UV_SURFACE, activate, plain, tube
from task269_scout_motion import motions
from unit_mesh import UnitMesh
from villagers import mounted_workwear as mount
from villagers.body import GAME_SCALE, merge, shell, transfer_weights
from villagers.mounted_workwear_tack import (
    fit_saddle, helmets, horse_tack, measure_boots, palm, solid_parts,
)
from villagers.steppe_infantry_kit import fitted_sabre
from villagers.textiles import make_atlas
from villagers.workwear_parts import surface_tree


ID = "v2_scout_cavalry_steppe_nomad"
CLIPS = {"idle","walk","run","attack","death"}
SCRATCH = HERE.parents[3]/"tmp/task-269/rework/scout"


def scout_seat(rig):
    mount.seat_rider(rig,False)
    # A single left rein hand in front of the pommel; right elbow and blade
    # are outside the pony's ear and the rider's face at rest.
    for side, target, outward in (("L",(.119,-.465,1.198),1),("R",(-.387,-.337,1.192),-1)):
        mount.reach(rig,("Arm."+side,"Fore."+side),Vector(target),Vector((.63*outward,.32,-1)))
        mount.point_bone(rig.pose.bones["Hand."+side],Vector((-.12*outward,-.83,-.48)))


def seat_hock_weights(horse):
    # A few vertices on the rear-facing points of the hocks carry the nearby
    # tail/Withers weights on the donor. They stay in space as the leg travels.
    # The anatomically separate tail starts beyond y=.40 at this height.
    for side,sign in (("L",1),("R",-1)):
        joints=[horse.vertex_groups["Hind."+side+suffix] for suffix in ("",".lower")]
        region=[v for v in horse.data.vertices if sign*v.co.x>0
                and .214<v.co.y<.363 and .095<v.co.z<.254]
        def leg_weights(vertex):
            return [sum(g.weight for g in vertex.groups if g.group==j.index) for j in joints]
        clean=[v for v in region if sum(leg_weights(v))>.95]
        for v in region:
            if sum(leg_weights(v))>.5:
                continue
            closest=sorted(clean,key=lambda c:(c.co-v.co).length_squared)[:5]
            factors=[1/max((c.co-v.co).length_squared,1e-7) for c in closest]
            upper=sum(f*leg_weights(c)[0] for c,f in zip(closest,factors))/sum(factors)
            for group_index in [g.group for g in v.groups]:
                horse.vertex_groups[group_index].remove([v.index])
            for group,weight in zip(joints,(upper,1-upper)):
                group.add([v.index],weight,"REPLACE")


def remove_pennant(obj):
    group=obj.vertex_groups.get("Pennant")
    if not group:
        return
    indices={v.index for v in obj.data.vertices if any(g.group==group.index for g in v.groups)}
    edit=bmesh.new()
    edit.from_mesh(obj.data)
    bmesh.ops.delete(edit,geom=[v for v in edit.verts if v.index in indices],context="VERTS")
    edit.to_mesh(obj.data)
    edit.free()


def rein_uv(obj):
    # The parent material is a single leather swatch (4 px gutter in 192 px).
    # Unwrap the four sides as a continuous strip along the full rein.
    data=obj.data
    uv=data.uv_layers.active.data
    for face in data.polygons:
        sides=[v%4 for v in face.vertices]
        cap=len({v//4 for v in face.vertices})==1
        for i,v,side in zip(face.loop_indices,face.vertices,sides):
            if cap:
                uv[i].uv=(.50+.10*cos(side*pi/2),.50+.10*sin(side*pi/2))
            else:
                u=4 if 0 in sides and 3 in sides and side==0 else side
                uv[i].uv=(.03+.94*u/4,.03+.94*(v//4)/2)


def scout_tack(horse,point,saddle,width,boots,bind,frames):
    supplied=horse_tack(horse,point,saddle,width,boots,bind,frames,False,SCRATCH)
    bind.pop("Pennant")
    pieces=[]
    grip=palm(frames,"L")
    for obj in supplied:
        if "ManePennant" in obj.name or " · Decal" in obj.name:
            bpy.data.objects.remove(obj,do_unlink=True)
            continue
        if obj.name.startswith("Leather rein"):
            vertices=obj.data.vertices
            bit=(vertices[0].co+vertices[1].co)*.5
            end=grip+Vector((.005 if bit.x>0 else -.005,0,-.002))
            bow=bit.lerp(end,.50)+Vector((.009 if bit.x>0 else -.009,0,-.031))
            new=tube("Split trail reins",(bit,bow,end),.0038,obj.data.materials[0],sides=4)
            rein_uv(new)
            head=new.vertex_groups.new(name="HorseHead")
            hand=new.vertex_groups.new(name="Hand.L")
            head.add(range(4),1,"REPLACE")
            head.add(range(4,8),.53,"REPLACE")
            hand.add(range(4,8),.47,"REPLACE")
            hand.add(range(8,12),1,"REPLACE")
            bpy.data.objects.remove(obj,do_unlink=True)
            pieces.append(new)
        else:
            remove_pennant(obj)
            pieces.append(obj)
    return pieces


def travelling_kit(frames,saddle,width):
    kit=UnitMesh("Scout's felt cap and road pouch")
    kit.decal_uv={}
    helmets(kit,frames["Head"],False)
    # Shorten the soft felt crown, leaving the fur band and ear pieces fitted
    # exactly as on the authored head; no helmet, horse armor, bow or quiver.
    crown=frames["Head"]@Vector((0,.027,1.714))
    for i in kit.groups["Head"]:
        p=kit.vertices[i]
        if p.z>crown.z:
            p.z=crown.z+.62*(p.z-crown.z)
    bag=kit.brush("Withers")
    for side in (-1,1):
        x=saddle.x+side*(width+.025)
        y=saddle.y+.167
        z=saddle.z-.054
        rows=[(x,y,z-.083,.035,.051),(x+.007*side,y,z-.068,.045,.070),
              (x+.008*side,y,z-.023,.042,.074),(x,y,z+.003,.032,.060)]
        bag.loft(rows,"hide",6)
        bag.loft([(x,y,z-.024,.045,.075),(x,y,z-.012,.046,.076),
                  (x-.004*side,y,z+.007,.035,.061)],"belt",6,(False,True))
        for dy in (-.044,.044):
            a=Vector((x+.037*side,y+dy,z-.055))
            b=Vector((x+.040*side,y+dy,z-.014))
            bag.rod(a,b,.0045,.0045,"fitting",5)
            bag.rod(Vector((x,y+dy,z+.006)),Vector((saddle.x+side*width*.54,y+dy-.031,saddle.z-.002)),
                    .0055,.0055,"belt",5)
    saber=fitted_sabre(Vector((0,0,0)))
    hand=palm(frames,"R")
    # Source prop origin is the center of the existing leather handle.
    mount_matrix=(Matrix.Translation(hand) @ Matrix.Rotation(radians(-17),4,"X")
                  @ Matrix.Rotation(radians(-7),4,"Y") @ Matrix.Scale(.56,4))
    saber.data.transform(mount_matrix)
    return [*solid_parts(kit,False,SCRATCH),saber]


def team_cloth(parts,blanket):
    dye,_=make_atlas("Scout riding colors",("team",),team=True)
    for obj in parts:
        for index,mat in enumerate(obj.data.materials):
            if mat.name.startswith(TEAM_MATERIAL):
                obj.data.materials[index]=dye
    # The cropped skirt leaves the pony's working shoulders bare. Only the
    # hanging border and alternate panels are dyed; the center stays natural felt.
    if dye.name not in blanket.data.materials:
        blanket.data.materials.append(dye)
    slot=blanket.data.materials.find(dye.name)
    for face in blanket.data.polygons:
        if abs(face.center.x)>.079 and face.center.z<.502:
            face.material_index=slot
    for mat in list(bpy.data.materials):
        if mat!=dye and mat.name==TEAM_MATERIAL:
            mat.name="Unused original dye"
    dye.name=TEAM_MATERIAL


def riding_jerkin(rider):
    """Turn the outer layer of the deel into a belted, sleeveless riding coat."""
    coat=next(obj for obj in rider if "riding skirts" in obj.name)
    facing=next(obj for obj in rider if "dyed cross-over placket" in obj.name)
    dyed=next(mat for mat in facing.data.materials if mat.name.startswith(TEAM_MATERIAL))
    rider.remove(facing)
    bpy.data.objects.remove(facing,do_unlink=True)
    if dyed.name not in coat.data.materials:
        coat.data.materials.append(dyed)
    slot=coat.data.materials.find(dyed.name)
    edit=bmesh.new()
    edit.from_mesh(coat.data)
    hem=.904
    cut=bmesh.ops.bisect_plane(edit,geom=[*edit.verts,*edit.edges,*edit.faces],
                               plane_co=(0,0,hem),plane_no=(0,0,1),dist=.00001)
    edges=[e for e in cut["geom_cut"] if isinstance(e,bmesh.types.BMEdge)]
    bmesh.ops.split_edges(edit,edges=edges)
    upper=[f for f in edit.faces if f.calc_center_median().z>hem]
    # Only the visible shell is kept above the hem. The wool lower skirt laps
    # underneath the new edge, while the undyed sleeve and belt remain separate.
    for f in upper:
        f.material_index=slot
    for v in {v for f in upper for v in f.verts}:
        radial=Vector((v.co.x,v.co.y-.025,0)).normalized()
        edge=max(0,1-abs(v.co.z-hem)/.09)
        v.co+=radial*(.005+.011*edge)
        v.co.z-=.020*edge
    edit.to_mesh(coat.data)
    edit.free()
    coat.data.update()

    # A quartered band puts one complete crest towards each shoulder. Front-only
    # embroidery gets hidden behind the rein hand at the 37-degree game camera.
    tree=surface_tree(coat)
    points,faces=[],[]
    for azimuth in (-135,-45,45,135):
        for peak in (1.480,1.393):
            start=len(points)
            for pos in (-1,-.5,0,.5,1):
                angle=radians(azimuth+36*pos)
                radial=Vector((sin(angle),-cos(angle),0))
                slope=.075*abs(pos)
                for z in (peak-slope-.039,peak-slope):
                    hit,normal,_,_=tree.ray_cast(Vector((0,.026,z))+.50*radial,-radial,1)
                    points.append(hit+.011*normal)
            for column in range(4):
                k=start+2*column
                faces.append((k,k+2,k+3,k+1))
    badge=shell("Scout · ivory double chevrons front and back",points,faces)
    badge.data.materials.append(plain("Warm ivory wool embroidery",(.94,.87,.70),.90))
    uv=badge.data.uv_layers.new(name=UV_SURFACE)
    for loop in badge.data.loops:
        i=loop.vertex_index%10
        uv.data[loop.index].uv=(.035+.93*(i//2)/4,.25+.50*(i%2))
    transfer_weights(coat,badge)
    rider.append(badge)


def build(raw_dir, threads=2):
    raw_dir=Path(raw_dir)
    raw_dir.mkdir(parents=True,exist_ok=True)
    SCRATCH.mkdir(parents=True,exist_ok=True)
    bpy.ops.wm.open_mainfile(filepath=str(mount.AUTHORING/"human-base-male.blend"),load_ui=False)
    scene=bpy.context.scene
    scene.render.threads_mode="FIXED"
    scene.render.threads=threads
    human=bpy.data.objects["Human base surface"]
    donor=human.parent
    donor.animation_data_clear()
    for obj in list(scene.objects):
        if obj not in (donor,human):
            bpy.data.objects.remove(obj,do_unlink=True)
    rider=mount.wardrobe(donor,False)+[mount.visible_skin(human,False)]
    riding_jerkin(rider)
    bpy.data.objects.remove(human,do_unlink=True)
    horse,bind,point=mount.load_horse(False)
    seat_hock_weights(horse)
    for act in list(bpy.data.actions):
        bpy.data.actions.remove(act)
    scout_seat(donor)
    saddle,width=fit_saddle(horse,bind)
    human_bind,frames=mount.bake_seat(donor,rider,saddle)
    bind.update(human_bind)
    boots=measure_boots(rider)
    tack=scout_tack(horse,point,saddle,width,boots,bind,frames)
    gear=travelling_kit(frames,saddle,width)
    parts=[*rider,*tack,*gear,horse]
    team_cloth(parts,tack[0])
    for part in parts:
        part.data.calc_loop_triangles()
        print(f"[scout] {part.name}: {len(part.data.loop_triangles)}",flush=True)
    obj=merge(parts)
    obj.name=ID
    mount.normalize_skin(obj)
    edit=bmesh.new()
    edit.from_mesh(obj.data)
    bmesh.ops.triangulate(edit,faces=[f for f in edit.faces if len(f.verts)>3])
    edit.to_mesh(obj.data)
    edit.free()
    if len(obj.data.polygons)>6000:
        raise ValueError(f"{ID}: {len(obj.data.polygons)} triangles")
    for mat in obj.data.materials:
        mat.use_backface_culling=True
    rig=mount.mount_rig(ID,bind,obj)
    activate(obj)
    mask=SCRATCH/"seated-geometry.png"
    bake_scene_geometry(obj,mask,resolution=512,ao_strength=.70)
    attach_geometry_ao(obj,mask)
    motions(rig)
    activate(obj,rig)
    pack_png_textures(1024)
    destination=raw_dir/(ID+".glb")
    bpy.ops.export_scene.gltf(filepath=str(destination),export_format="GLB",use_selection=True,
                              export_vertex_color="NONE",export_tangents=True,export_yup=True,
                              export_skins=True,export_force_sampling=True,export_animation_mode="ACTIONS")
    doc,report=verify_glb(destination,6000)
    if CLIPS!={a["name"] for a in doc["animations"]} or len(doc["meshes"])!=1:
        raise ValueError(f"{ID}: expected one authored skin and five clips")
    print(f"[scout] saddle={tuple(saddle)} pelvis={tuple(bind['Pelvis'][0])}, rider scale {GAME_SCALE}, "
          f"rendered {report['triangles']} triangles",flush=True)
    return destination


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--output",type=Path,default=SCRATCH)
    cli.add_argument("--threads",type=int,default=2)
    options=cli.parse_args(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else [])
    build(options.output,options.threads)
