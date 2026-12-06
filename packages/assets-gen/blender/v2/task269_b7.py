"""Fitted mounted regiments: national tack, captured equipment and calibrated clips."""
from math import sin, tau
from pathlib import Path
from tempfile import TemporaryDirectory

import bmesh
import bpy
from mathutils import Vector

import task269_b7_gear as gear
import task269_core_knight as knight
import task269_mangudai as archer
import task269_scout_west as west_scout
from finish import bake_scene_geometry, attach_geometry_ao, pack_png_textures, verify_glb
from heraldry import TEAM_MATERIAL
from mesh import activate, plain
from task269_scout import scout_seat, seat_hock_weights
from task269_scout_motion import motions
from task269_mangudai_motion import hide_arrow
from unit_mesh import UnitMesh
from unit_motion import Pose
from villagers import mounted_workwear as mount
from villagers.body import merge
from villagers.mounted_workwear_tack import fit_saddle, horse_tack, measure_boots, palm, pauldrons, solid_parts
from villagers.textiles import make_atlas

SPEEDS = {
    "v2_hussar_raider_west_europe": 3.24, "v2_hussar_raider_steppe_nomad": 3.56,
    "v2_knight_steppe_nomad": 2.98, "v2_templar_paladin_west_europe": 2.64,
    "v2_carbine_dragoon_steppe_nomad": 3.20,
}
HEAVY = {"knight", "templar_paladin"}


def open_human(threads):
    bpy.ops.wm.open_mainfile(filepath=str(mount.AUTHORING/"human-base-male.blend"),load_ui=False)
    scene=bpy.context.scene
    scene.render.threads_mode,scene.render.threads,scene.render.fps="FIXED",threads,30
    human=bpy.data.objects["Human base surface"]
    donor=human.parent
    donor.animation_data_clear()
    for o in list(scene.objects):
        if o not in (human,donor): bpy.data.objects.remove(o,do_unlink=True)
    return human,donor


def templar_robe(donor,human,white,dye):
    rider=mount.wardrobe(donor,True)+[mount.visible_skin(human,True)]
    for part in rider:
        if part.name.startswith("Trousers"):
            mount.trim_faces(part,lambda p:p.z<.877)
            mount.reduce(part,115)
        elif part.name.startswith("Boot"): mount.reduce(part,132)
        elif part.name.startswith("Gambeson"): mount.reduce(part,80)
        elif "waist strap" in part.name:
            knight.strip_belt_lining(part)
            mount.reduce(part,44)
        elif "hauberk body" in part.name: mount.reduce(part,92)
        elif part==rider[-1]: mount.reduce(part,175)
        elif "slit dyed" in part.name:
            mount.reduce(part,416)
            archer.set_dye(part,white,part.data.polygons)
    coat=next(obj for obj in rider if obj.name.startswith("Surcoat · slit"))
    return [*rider,west_scout.surcoat_cross(coat,dye)]


def merge_rig(identity,parts,bind,dye,scratch,tails):
    for mat in bpy.data.materials:
        if mat.name==TEAM_MATERIAL and mat!=dye: mat.name="Unused original riding dye"
    dye.name=TEAM_MATERIAL
    for obj in parts:
        obj.data.calc_loop_triangles()
        print("GEAR",obj.name,len(obj.data.loop_triangles),flush=True)
    model=merge(parts)
    model.name=identity
    mount.normalize_skin(model)
    edit=bmesh.new()
    edit.from_mesh(model.data)
    bmesh.ops.triangulate(edit,faces=[f for f in edit.faces if len(f.verts)>3])
    edit.to_mesh(model.data)
    edit.free()
    if len(model.data.polygons)>6000:
        raise ValueError(f"{identity}: {len(model.data.polygons)} drawn triangles")
    for mat in model.data.materials: mat.use_backface_culling=True
    rig=mount.mount_rig(identity,bind,model)
    if tails:
        activate(rig)
        bpy.ops.object.mode_set(mode="EDIT")
        for name,tail in tails.items(): rig.data.edit_bones[name].tail=tail
        bpy.ops.object.mode_set(mode="OBJECT")
    activate(model)
    ao=scratch/"mounted-ao.png"
    bake_scene_geometry(model,ao,resolution=512,ao_strength=.65)
    attach_geometry_ao(model,ao)
    return model,rig


def export(model,rig,out):
    activate(model,rig)
    pack_png_textures(1024)
    bpy.ops.export_scene.gltf(filepath=str(out),export_format="GLB",use_selection=True,
          export_vertex_color="NONE",export_tangents=True,export_yup=True,
          export_skins=True,export_force_sampling=True,export_animation_mode="ACTIONS")


def stride(rig,name,speed,bow=False):
    old=bpy.data.actions.get(name)
    if old: bpy.data.actions.remove(old)
    pose=Pose(rig)
    pose.begin(name)
    knight.heavy_canter(pose,speed)
    for f in range(13):
        phase=tau*(f%12)/12
        if name=="run": pose.turn("Spine",f,6+2*sin(phase))
        if bow:
            pose.turn("Pennant",f,-13+7*sin(phase-.6),0,8*sin(phase-.35))
    if bow: hide_arrow(pose,0,12)
    pose.ease()
    pose.clear()
    bpy.context.scene.frame_set(0)


def dragoon_clips(rig,speed):
    motions(rig,speed)
    bpy.data.actions.remove(bpy.data.actions["attack"])
    p=Pose(rig)
    p.begin("attack")
    for frame,aim,kick in ((0,0,0),(8,1,0),(15,1,0),(18,1,1),(23,.83,.19),(34,0,0)):
        p.turn("Chest",frame,-4*aim+5*kick,0,-7*aim)
        p.turn("Spine",frame,-3*aim+3*kick)
        p.turn("Head",frame,4*aim,0,6*aim)
        p.turn("HorseNeck",frame,3*kick)
    p.ease()
    p.clear()
    bpy.context.scene.frame_set(0)


def formation(source,out,scratch):
    reg=knight.FormationRig(source,knight.Glb(source),scratch)
    reg.verify_import()
    knight.retain_streams(reg.glb)
    for name,duration,fn in (("charge",reg.durations["run"],knight.charge),
                             ("recoil",knight.RECOIL_SECONDS,knight.seated_recoil)):
        knight.append_action(reg.glb,name,duration,lambda times:fn(reg,times))
    animations=reg.glb.document["animations"]
    animations.remove(next(a for a in animations if a["name"]=="box_stride"))
    reg.glb.write(out)


def mount_model(identity,key,speed,raw,scratch,threads,bow=False):
    human,donor=open_human(threads)
    west=identity.endswith("west_europe")
    heavy=key in HEAVY
    dye,_=make_atlas("Regimental riding dye",("team",))
    dye.name="Dye before join"
    ivory=plain("Warm ivory wool",(.92,.87,.73),.88)
    if key=="templar_paladin": rider=templar_robe(donor,human,ivory,dye)
    elif west: rider=west_scout.outfit(human,dye,ivory)
    else: rider=archer.uniform(donor,human,dye)
    bpy.data.objects.remove(human,do_unlink=True)
    if key=="templar_paladin": horse,bind,point=knight.heavy_horse()
    elif west: horse,bind,point=west_scout.chestnut()
    else:
        horse,bind,point=mount.load_horse(False)
        seat_hock_weights(horse)
    # Keep the fitted heavy mounts' topology: an extra reduction folds the
    # chestnut's cheek at death F35 and the dun's near foreleg at recoil F12.
    if not heavy:
        mount.reduce(horse,2340 if bow else 2460)
    for action in list(bpy.data.actions): bpy.data.actions.remove(action)
    if heavy: mount.seat_rider(donor,True)
    elif key=="carbine_dragoon":
        mount.seat_rider(donor,False)
        for side,hand,outward in (("R",(.105,-.255,1.340),-1),("L",(.145,-.580,1.326),1)):
            mount.reach(donor,("Arm."+side,"Fore."+side),Vector(hand),Vector((.50*outward,.09,-1)))
            mount.point_bone(donor.pose.bones["Hand."+side],Vector((.12*outward,-.68,-.64)))
    elif bow: mount.seat_rider(donor,False)
    else: scout_seat(donor)
    seat,width=fit_saddle(horse,bind)
    joints,frames=mount.bake_seat(donor,rider,seat)
    bind.update(joints)
    boots=measure_boots(rider)
    if west and not heavy:
        tack=west_scout.field_tack(horse,point,seat,width,boots,frames,dye,ivory)
    else:
        tack=horse_tack(horse,point,seat,width,boots,bind,frames,west,scratch)
        if west:
            mount.exposed_horse(horse,tack[0])
            cross=knight.knights_livery(rider,tack[0],ivory,dye)
            # Matching order crosses, not an all-blue blanket. The cross arms
            # continue into the rectangular side panels of the caparison.
            def cross_field(face):
                x,y,z=face.center
                return abs(x)>.084 and z>.354 and (abs(y-.20)<.105 or abs(z-.447)<.060
                                                    or (abs(y+.119)<.049 and z>.365))
            archer.set_dye(tack[0],dye,filter(cross_field,tack[0].data.polygons))
            tack.append(cross)
        else:
            old=tack[0]
            if key=="knight":
                tack[0]=gear.khanate_saddle_pad(horse,seat,dye,ivory)
            else:
                tack[0]=archer.horses_livery(horse,dye)
            bpy.data.objects.remove(old,do_unlink=True)
            for obj in tack[:]:
                if " · Decal" in obj.name or ("ManePennant" in obj.name and not bow):
                    tack.remove(obj); bpy.data.objects.remove(obj,do_unlink=True)
                elif "ManePennant" in obj.name: archer.set_dye(obj,dye,obj.data.polygons)
            if not bow:
                from task269_scout import remove_pennant
                for obj in tack:
                    if "Leather and fittings" in obj.name: remove_pennant(obj)
    palms={s:palm(frames,s) for s in ("R","L")}
    parts=[]; tails={}
    kit=UnitMesh("Rider's traveling kit")
    if bow:
        from task269_b8 import bow_kit
        parts,controls,tails=bow_kit(key,frames,bind,dye,scratch,palms,rider,seat,width)
    elif key=="templar_paladin":
        parts=knight.arms(frames,bind,seat,dye,ivory,scratch)
    elif key=="knight":
        armour=gear.helmet(frames,False,True)
        pauldrons(armour,bind)
        parts=[*solid_parts(armour,False,scratch),gear.source_lance(palms["R"]),
               *gear.steppe_buckler(palms["L"],dye,ivory,scratch)]
    elif key=="hussar_raider":
        gear.saddle_bags(kit,seat,width,key)
        plumed=gear.helmet(frames,west,False)
        parts=solid_parts(plumed,west,scratch)
        parts+=west_scout.equipment(frames) if west else [gear.sabre(palms["R"])]
    else:
        parts=solid_parts(gear.helmet(frames,False,True),False,scratch)
        gear.carbine(kit,palms,bind)
        gear.saddle_bags(kit,seat,width,key)
    if kit.faces: parts+=solid_parts(kit,west,scratch)
    model,rig=merge_rig(identity,[*rider,*tack,*parts,horse],bind,dye,scratch,tails)
    if bow: archer.animate(rig,*controls)
    elif heavy: knight.base_clips(rig)
    elif key=="carbine_dragoon": dragoon_clips(rig,speed)
    else: motions(rig,speed)
    for name in ("walk","run"): stride(rig,name,speed,bow)
    out=raw/(identity+".glb")
    if heavy:
        # Only the generic knight has a registered Box regiment. The order
        # paladin's special actions retain its unformed ground speed.
        stride(rig,"box_stride",2.74 if key=="knight" else speed)
        source=scratch/"riding.glb"
        export(model,rig,source)
        formation(source,out,scratch)
    else: export(model,rig,out)
    verify_glb(out,6000)
    return out


def build_unit(identity,raw_dir,threads=2):
    speed=SPEEDS[identity]
    key=identity[3:].removesuffix("_west_europe").removesuffix("_steppe_nomad")
    raw=Path(raw_dir).resolve()
    raw.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory(dir=raw,prefix=key+"-") as tmp:
        return mount_model(identity,key,speed,raw,Path(tmp),threads)
