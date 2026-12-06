"""Aegis household knight: great helm, fitted arms and a knee-length heraldic caparison."""
import argparse
from math import cos, pi, radians, sin, tau
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import bmesh
import bpy
from mathutils import Matrix, Vector

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent), str(HERE.parents[1]/"vat")]
from finish import attach_geometry_ao, bake_scene_geometry, pack_png_textures, verify_glb
from heraldry import TEAM_MATERIAL
from mesh import activate, plain
from regiment_pose import RECOIL_SECONDS, charge, recoil
from regiment_rig import RegimentRig, append_action, retain_streams, skinned_points
from single_mesh import Glb
from task269_militia import strip_belt_lining
from task269_scout import seat_hock_weights
from task269_scout_motion import gait, shift_24hz_to_30hz
from task269_scout_west import badge
from task269_skirmisher import javelin, spear_skin
from unit_mesh import UnitMesh
from unit_motion import Pose, idle
from unit_mounted_motion import hoof_binds, mounted_attack, plant
from units_motion import collapse, ground_collapse
from villagers import mounted_workwear as mount
from villagers.body import merge
from villagers.mounted_workwear_tack import (
    fit_saddle, helmets, horse_tack, measure_boots, palm, pauldrons, solid_parts,
)
from villagers.textiles import make_atlas
from villagers.workwear_parts import surface_tree

ID = "v2_knight_west_europe"
SCRATCH = HERE.parents[3]/"tmp/task-269/core/knight"
SPEED = 2.70  # One unformed knight: 135 millitiles every 50 ms.
BOX_SPEED = 2.48  # Four heavy cavalry in Box: floor(135 * .92) per tick.
CARRY = Vector((-.095, -.57, .816)).normalized()
ATTACK = ((0,0,0), (6,.46,0), (10,1,0), (13,.65,.18), (17,0,1),
          (20,0,.91), (26,0,.26), (33,0,0))


def heavy_horse():
    horse, bind, point = mount.load_horse(True)
    # The chestnut and the shorter dun derive from the same weighted horse.
    # Repair the donor hock in the dun fitter's station coordinates without
    # changing the heavy horse's taller back, its joints or its coat.
    originals = [v.co.copy() for v in horse.data.vertices]
    for v,p in zip(horse.data.vertices, originals, strict=True):
        x,y,z = p/.538
        v.co = (.522*1.14*x, .522*.95*y, .522*(z-.10*min(z,.86)))
    seat_hock_weights(horse)
    for v,p in zip(horse.data.vertices, originals, strict=True):
        v.co = p
    horse.data.update()
    return horse,bind,point


def knights_livery(rider, caparison, dye, ivory):
    coat = next(p for p in rider if p.name.startswith("Surcoat · slit"))
    for garment in (coat,caparison):
        garment.data.materials.append(dye)
        slot = garment.data.materials.find(dye.name)
        for f in garment.data.polygons:
            # The old caparison's 24%-wide neutral border read as a white
            # horse at distance. Leave only the hem in undyed stitched wool.
            if garment == coat or f.center.z > .355:
                f.material_index = slot
    tree = surface_tree(caparison)
    patches = []
    for sign in (-1,1):
        outward = Vector((sign,0,0))
        def hit(p, normal=outward):
            pos,_,_,_ = tree.ray_cast(p+.6*normal,-normal,1)
            if pos is None:
                raise ValueError(f"Caparison badge lies outside the flank: {p}")
            return pos + .004*normal
        patches.append((Vector((0,.235,.433)), Vector((0,sign,0)), Vector((0,0,1)),
                        hit, .048, .063, .013))
    return badge("Household barding · paired ivory crosses",patches,ivory,caparison)


def fitted_shield(frames, dye, ivory):
    def wanted(n):
        return n.startswith(("Rodin Aegis shield","Aegis shield · continuous","Aegis shield armature fittings"))
    parts = mount.append_objects("sources/aegis-shield/fitted.blend",wanted)
    handle = next(o for o in parts if "grip_point" in o)
    canvas = next(o for o in parts if "continuous" in o.name)
    # Fit the entire captured shell, convex facing and two grips together.
    # It faces slightly out on the left; the helm and lance remain clear.
    rotation = Matrix.Rotation(radians(25),4,'Z')
    xform = (Matrix.Translation(palm(frames,"L")) @ rotation @ Matrix.Scale(.46,4)
             @ Matrix.Translation(-Vector(handle["grip_point"])))
    for piece in parts:
        mount.detach(piece)
        piece.data.transform(xform)
        piece.data.update()
        piece.vertex_groups["Fore.L"].name = "Hand.L"
    canvas.data.materials[0] = dye
    tree = surface_tree(canvas)
    normal = sum((p.normal*p.area for p in canvas.data.polygons),Vector()).normalized()
    center = sum((v.co for v in canvas.data.vertices),Vector())/len(canvas.data.vertices)
    horizontal = Vector((0,0,1)).cross(normal).normalized()
    vertical = normal.cross(horizontal)
    def hit(p):
        q,_,_,_ = tree.ray_cast(p+.22*normal,-normal,.46)
        if q is None:
            raise ValueError(f"Shield crest extends beyond the source facing: {p}")
        return q+.0028*normal
    parts.append(badge("Aegis · ivory cross in shield canvas",[
        (center+vertical*.009,horizontal,vertical,hit,.062,.078,.018)
    ],ivory,canvas))
    return parts


def arms(frames, bind, saddle, dye, ivory, scratch):
    harness = UnitMesh("Great helm, shoulder lames and sword case")
    helmets(harness,frames["Head"],True)
    pauldrons(harness,bind)
    sword, = mount.append_objects("sources/aegis-sword/fitted.blend",lambda n:n=="Rodin Aegis sword")
    mount.detach(sword)
    # The sidearm's authentic hilt and guard remain visible at the left hip.
    # Its blade is enclosed by a tapered leather scabbard, not used as a second lance.
    belt = harness.brush("Pelvis")
    grip = saddle + Vector((.145,.048,.086))
    along = Vector((.057,.898,-.437)).normalized()
    orient = Vector(sword["grip_axis"]).rotation_difference(along)
    sword.data.transform(Matrix.Translation(grip) @ orient.to_matrix().to_4x4()
                         @ Matrix.Scale(.39,4) @ Matrix.Translation(-Vector(sword["grip_point"])))
    sword.vertex_groups["Hand.R"].name = "Pelvis"
    root, end = grip+.033*along, grip+.267*along
    axes = (along.cross(Vector((1,0,0))).normalized(), Vector((1,0,0)))
    profiles = ((root,.017,.009), (root+.011*along,.017,.009),
                (end-.016*along,.011,.006), (end,.004,.004))
    rings = [[c+sx*w*axes[0]+sy*d*axes[1] for sx,sy in ((1,0),(.74,1),(-.74,1),(-1,0),(-.74,-1),(.74,-1))]
             for c,w,d in profiles]
    belt.sections(rings[:2],"fitting",(True,False))
    belt.sections(rings[1:3],"hide",(False,False))
    belt.sections(rings[2:],"fitting",(False,True))
    mount.trim_faces(sword,lambda p:(p-grip).dot(along)<.042)
    # Radius, point, socket, UVs and wood grain all come from the captured
    # spearman shaft. Length and reach adapt to the mounted grip.
    points,faces,uv,mat = spear_skin()
    points = points.copy()
    points[:,:2] *= .79
    points[:,2] *= .72
    lance = javelin((points,faces,uv,mat),"Knight · dappled ash lance",
                    palm(frames,"R"),CARRY,"Hand.R",.248)
    return [*solid_parts(harness,True,scratch), sword, lance, *fitted_shield(frames,dye,ivory)]


def measured_thrust(pose):
    for f,wind,hit in ATTACK:
        pose.turn("Chest",f,-7*wind+17*hit,3*wind-4*hit,12*wind-9*hit)
        pose.turn("Arm.R",f,-17*wind+13*hit,7*wind-4*hit,10*wind-18*hit)
        pose.turn("Fore.R",f,-15*wind+22*hit,7*wind-9*hit)
        pose.turn("Head",f,5*wind-9*hit,0,-3*wind+3*hit)
        pose.turn("Arm.L",f,-3*wind+4*hit)
    mounted_attack(pose,"knight",ATTACK)
    pose.ease()
    arm = pose.bones["Hand.R"]
    # Aim relative to the hand's posed parent. The ash shaft and gauntlet stay
    # in one socket throughout the thrust rather than sliding across the palm.
    for f,wind,hit in ATTACK:
        bpy.context.scene.frame_set(f)
        target = (CARRY + Vector((-.10,-.48,-.76))*hit + Vector((.03,.24,.18))*wind).normalized()
        moving = arm.parent.matrix.to_quaternion() @ arm.parent.bone.matrix_local.to_quaternion().inverted()
        aim = (moving.inverted() @ target).normalized()
        rest = arm.bone.matrix_local.to_quaternion()
        arm.rotation_euler = (rest.inverted() @ CARRY.rotation_difference(aim) @ rest).to_euler("XYZ")
        arm.keyframe_insert(data_path="rotation_euler",frame=f,group=arm.name)
    pose.ease()


def heavy_canter(pose,speed):
    frames = 12
    binds = hoof_binds(pose)
    beats = (("Hind.R",0),("Hind.L",.25),("Front.R",.25),("Front.L",.5))
    for f in range(frames+1):
        phase = (f%frames)/frames
        angle = tau*phase
        surge = -.012*sin(angle)
        pitch = -3.8*cos(angle-.48)
        heave = -.045 + .017*(1-cos(angle-.18))
        pose.move("Withers",f,y=surge,z=heave)
        pose.turn("Withers",f,pitch)
        pose.turn("HorseNeck",f,-.5*pitch)
        pose.turn("HorseHead",f,6.1*sin(angle-.65))
        pose.turn("Tail",f,-6-7*cos(angle),0,14*sin(angle-.41))
        pose.turn("Chest",f,5.8-.91*pitch,1.6*sin(angle),-2.2*sin(angle))
        pose.move("Chest",f,y=-.003*(1-cos(angle)),z=.005*(1-cos(angle-.4)))
        pose.turn("Head",f,-3+.39*pitch,0,1.7*sin(angle-.3))
        pose.turn("Arm.R",f,3.8*cos(angle-.7))
        pose.turn("Fore.R",f,-3.1*cos(angle-.85))
        for name,beat in beats:
            t = (phase-beat)%1
            swing = max(0.,(t-.25)/.75)
            release = swing-sin(tau*swing)/tau
            offset = speed*(frames/30)*(t-.125-release)
            lift = sin(pi*swing)**2
            fold = 3+34*lift if name.startswith("Front") else -4-31*lift
            plant(pose,name,f,binds[name],pitch,surge,heave,offset,.104*lift,fold)
    pose.ease()


def base_clips(rig):
    rig.animation_data_create()
    pose = Pose(rig)
    pose.begin("idle")
    idle(pose,"knight",True)
    pose.ease()
    shift_24hz_to_30hz(rig.animation_data.action)
    pose.begin("walk")
    gait(pose,False,SPEED)
    for name,speed in (("run",SPEED),("box_stride",BOX_SPEED)):
        pose.begin(name)
        heavy_canter(pose,speed)
    pose.begin("attack")
    measured_thrust(pose)
    pose.begin("death")
    last = collapse(pose,True)
    pose.ease()
    hand = pose.bones["Hand.R"]
    rest = hand.bone.matrix_local.to_quaternion()
    for f in range(1,last+1):
        bpy.context.scene.frame_set(f)
        moving = hand.parent.matrix.to_quaternion() @ hand.parent.bone.matrix_local.to_quaternion().inverted()
        carry = moving @ CARRY
        # The falling rider turns his wrist and lays the long lance alongside
        # the horse instead of driving its point through the neck into the ground.
        t = max(0.,min(1.,(f-10)/10))
        aim = carry.slerp(Vector((.37,-.92,.065)).normalized(),t*t*(3-2*t))
        local = CARRY.rotation_difference(moving.inverted() @ aim)
        hand.rotation_euler = (rest.inverted() @ local @ rest).to_euler("XYZ")
        hand.keyframe_insert(data_path="rotation_euler",frame=f,group=hand.name)
    pose.ease()
    # As the courser rolls left, the rider slides off that flank. Keep the
    # shield and stirrup from holding the whole dead horse above the ground.
    pelvis = pose.bones["Pelvis"]
    model, = [o for o in rig.children if o.type=="MESH"]
    groups = {g.index for g in model.vertex_groups if g.name.startswith(("Front.","Hind."))}
    hoof = [v.index for v in model.data.vertices if v.co.z<.10
            and any(g.group in groups and g.weight>.5 for g in v.groups)]
    for f in range(1,last+1):
        bpy.context.scene.frame_set(f)
        pelvis.location = Vector()
        bpy.context.view_layer.update()
        posed = model.evaluated_get(bpy.context.evaluated_depsgraph_get()).data.vertices
        gap = min(posed[i].co.z for i in hoof)-min(v.co.z for v in posed)
        t = max(0.,min(1.,(f-16)/9))
        world = Vector((.02*t,0,max(0.,gap)*t))
        basis = pelvis.parent.matrix @ pelvis.parent.bone.matrix_local.inverted() @ pelvis.bone.matrix_local
        pelvis.location = basis.to_3x3().inverted() @ world
        pelvis.keyframe_insert(data_path="location",frame=f,group=pelvis.name)
    pose.ease()
    ground_collapse(pose,last)
    pose.ease()
    shift_24hz_to_30hz(rig.animation_data.action)
    pose.clear()
    bpy.context.scene.frame_set(0)


def seated_recoil(rig,times):
    hooves = {}
    for name in ("Front.L.lower","Front.R.lower","Hind.L.lower","Hind.R.lower"):
        points = skinned_points(rig.glb,name)
        hooves[name] = [Vector(p) for p in points if p[2]<points[:,2].min()+.018]
    tuft = [Vector(p) for p in skinned_points(rig.glb,"TailTip")]
    for i,pose in enumerate(recoil(rig,times)):
        if i == 0 or i == len(times)-1:
            yield pose
            continue
        def lowest(name,points):
            space = rig.matrix(name) @ rig.bone_rest[name].inverted()
            return min((space @ p).z for p in points)
        # The old recoil was tuned for the longer run. As this shorter canter
        # meets the rear/landing envelope, keep the weighted sole on the terrain.
        floor = min(lowest(name,points) for name,points in hooves.items())
        if floor < 0:
            rig.shift("Root",Vector((0,0,-floor)))
        # The chestnut's longer brush folds up against the ground at full rear.
        # Move only its tuft, not its croup or the newly planted hind hooves.
        brush = lowest("TailTip",tuft)
        if brush < .003:
            rig.shift("TailTip",Vector((0,0,.003-brush)))
        yield rig.transforms()


class FormationRig(RegimentRig):
    def base(self,clip,seconds):
        # The charge/recoil author uses a real gallop as its lower-body donor;
        # this is the default regiment speed, not the unformed runner's speed.
        super().base("box_stride" if clip=="run" else clip,seconds)


def assemble(raw_dir,scratch,threads):
    bpy.ops.wm.open_mainfile(filepath=str(mount.AUTHORING/"human-base-male.blend"),load_ui=False)
    scene = bpy.context.scene
    scene.render.threads_mode,scene.render.threads,scene.render.fps = 'FIXED',threads,30
    human = bpy.data.objects["Human base surface"]
    donor = human.parent
    donor.animation_data_clear()
    for obj in list(scene.objects):
        if obj not in (human, donor):
            bpy.data.objects.remove(obj,do_unlink=True)
    rider = mount.wardrobe(donor,True) + [mount.visible_skin(human,True)]
    # The boot tops, hose and gambeson overlap in the seated heavy outfit.
    # Spend the silhouettes on the shield, gauntlets and metal shoulder instead.
    for obj in rider:
        if obj.name.startswith("Trousers"):
            mount.trim_faces(obj,lambda p:p.z<.877)
            mount.reduce(obj,123)
        elif obj.name.startswith("Boot"):
            mount.reduce(obj,135)
        elif obj.name.startswith("Gambeson"):
            mount.reduce(obj,82)
        elif "waist strap" in obj.name:
            strip_belt_lining(obj)
            mount.reduce(obj,45)
        elif "hauberk body" in obj.name:
            mount.reduce(obj,92)
        elif obj == rider[-1]:
            mount.reduce(obj,182)
        elif "slit dyed" in obj.name:
            mount.reduce(obj,420)
    bpy.data.objects.remove(human,do_unlink=True)
    horse,bind,horse_point = heavy_horse()
    for action in list(bpy.data.actions):
        bpy.data.actions.remove(action)
    mount.seat_rider(donor,True)
    saddle,width = fit_saddle(horse,bind)
    human_joints,frames = mount.bake_seat(donor,rider,saddle)
    bind.update(human_joints)
    tack = horse_tack(horse,horse_point,saddle,width,measure_boots(rider),bind,frames,True,scratch)
    mount.exposed_horse(horse,tack[0])
    dye,_ = make_atlas("Household livery dye",("team",),team=True)
    dye.name = "Household livery dye in assembly"
    ivory = plain("Household ivory wool",(.95,.90,.77),.86)
    cross = knights_livery(rider,tack[0],dye,ivory)
    parts = [*rider,*tack,*arms(frames,bind,saddle,dye,ivory,scratch),cross,horse]
    for old in bpy.data.materials:
        if old.name == TEAM_MATERIAL:
            old.name = "Original (unused) livery swatch"
    dye.name = TEAM_MATERIAL
    for part in parts:
        part.data.calc_loop_triangles()
        print(f"[knight] {part.name} {len(part.data.loop_triangles)}",flush=True)
    obj = merge(parts)
    obj.name = ID
    mount.normalize_skin(obj)
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.triangulate(bm,faces=[f for f in bm.faces if len(f.verts)>3])
    bm.to_mesh(obj.data)
    bm.free()
    if len(obj.data.polygons)>6000:
        raise ValueError(f"{ID}: {len(obj.data.polygons)} drawn triangles")
    for mat in obj.data.materials:
        mat.use_backface_culling = True
    rig = mount.mount_rig(ID,bind,obj)
    activate(obj)
    ao = scratch/"knight-geometry.png"
    bake_scene_geometry(obj,ao,resolution=512,ao_strength=.67)
    attach_geometry_ao(obj,ao)
    base_clips(rig)
    activate(obj,rig)
    pack_png_textures(1024)
    source = scratch/"source-poses.glb"
    bpy.ops.export_scene.gltf(filepath=str(source),export_format="GLB",use_selection=True,
                              export_vertex_color="NONE",export_tangents=True,export_yup=True,
                              export_skins=True,export_force_sampling=True,export_animation_mode="ACTIONS")
    # Reuse the original mounted regiment authoring: it measures this shaft,
    # plants the hind feet and springs the lance and reins back into idle.
    reg = FormationRig(source,Glb(source),scratch)
    reg.verify_import()
    retain_streams(reg.glb)
    for name,duration,fn in (("charge",reg.durations["run"],charge),("recoil",RECOIL_SECONDS,seated_recoil)):
        append_action(reg.glb,name,duration,lambda t:fn(reg,t))
    animations = reg.glb.document["animations"]
    animations.remove(next(a for a in animations if a["name"]=="box_stride"))
    output = raw_dir/(ID+".glb")
    reg.glb.write(output)
    doc,report = verify_glb(output,6000)
    if {a["name"] for a in doc["animations"]} != {"idle","walk","run","attack","charge","recoil","death"}:
        raise ValueError(f"{ID} has an incomplete mounted action set")
    print(f"[knight] {report}; seat={tuple(saddle)}; stride={SPEED*.4:.3f}",flush=True)
    return output


def build(raw_dir,threads=2):
    raw_dir = Path(raw_dir).resolve()
    raw_dir.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory(dir=raw_dir,prefix="household-") as folder:
        return assemble(raw_dir,Path(folder),threads)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output",type=Path,default=SCRATCH)
    p.add_argument("--threads",type=int,default=2)
    args = p.parse_args(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else [])
    build(args.output,args.threads)
