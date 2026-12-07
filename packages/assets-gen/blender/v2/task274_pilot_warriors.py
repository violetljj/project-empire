"""Pilot infantry on the archived human silhouette and forearm/hand rig."""
import argparse
from math import cos, sin, tau
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
sys.dont_write_bytecode=True
sys.path[:0]=[str(HERE),str(HERE.parents[1]/"vat")]

import bpy
from mathutils import Vector

from finish import attach_geometry_ao, bake_scene_geometry, pack_png_textures, verify_glb
from single_mesh import Glb, combine
from task264_land_output import publish
from task269_atlases import limit_material_atlases
from task269_line import finish_skin
from task271_foot import bind_fit
from task271_foot_clothes import build as dress
from task271_foot_fit import fit_deep_poses
from task271_foot_mesh import assemble, read_issued
from task271_foot_role import national_badge
from task271_foot_source import archived, copy_actions
from task271_official_clothes import panel
from task271_official_gear import fabric_face
from task274_foot_livery import dye_fittings
from vat_bake import run as bake
from villagers.aegis_infantry import use_team_material
from villagers.aegis_infantry_gear import palm
from villagers.body import select


PILOTS = {
    "v2_shield_swordsman_nordic_viking": {"nordic": True, "speed": 1.84},
    "v2_jaguar_warrior_meso_sun": {"nordic": False, "speed": 2.36},
}


class Wardrobe:
    PIGMENTS = {
        "tar_wool":("6e7366","wool"), "felt_bone":("c3ac86","wool"), "fur_base":("9f896c","wool"),
        "fur_dark":("594c3e","wool"), "fur_tip":("c0ad92","wool"), "hide":("775239","leather"),
        "black_iron":("596168","iron"), "dark_oboe":("46413d","iron"),
        "jaguar_ochre":("bd863f","leather"), "jaguar_belly":("d9bd82","wool"),
        "jaguar_spots":("3e3428","wool"), "cotton_armor":("d4bd92","linen"),
        "warm_feather":("ab5946","wool"), "reed_green":("52785d","wool"),
        "team":("e2e2e2","wool"),
    }
    custom_shield = True

    def __init__(self, rig, ref, fitting, nordic):
        self.rig=rig
        self.reference=ref
        self.fitting=fitting
        self.nordic=nordic
        self.dye_fittings=dye_fittings

    def tunic(self,rig,role,east,cloth,dye,rows,weights):
        color="tar_wool" if self.nordic else "cotton_armor"
        trims=("fur_dark",color,color,"fur_dark","fur_dark",color,color,color,color,"felt_bone")
        return panel("Long wool tunic" if self.nordic else "Padded banded cotton",
                     rows,trims,rig,cloth,weights)

    def sleeves(self,role,east):
        return (["tar_wool"]*4+["fur_dark"]*2+["brass","hide"] if self.nordic
                else ["cotton_armor"]*5+["jaguar_belly","brass","jaguar_spots"])

    def replace_fittings(self,kit,role,east,bodice):
        # The fit and human skin are unchanged; none of the temporary source
        # civilisation's cap, coat crest or shield is used on the pilot.
        kit.faces.clear()
        kit.face_materials.clear()
        if self.nordic:
            nordic_cap(kit)
            fur_yoke(kit)
        else:
            plume(kit)
            hunting_pelt(kit)
        national_badge(kit,self.rig,self.reference,self.fitting,role,False,
                       replace_shield=True,badge=wolf_mark if self.nordic else sun_mark)
        hand_gear(kit,self.nordic)


def shield_marks(brush,centre,normal,right,up,marks,tag):
    for side in (-1,1):
        for mark in marks:
            points=[centre+normal*side*.078+right*u+up*v for u,v in mark]
            fabric_face(brush,points,[tuple(range(len(points)))[::-side]],tag)


def wolf_mark(brush,centre,normal,right,up):
    jaw=((-.151,.026),(-.117,.101),(-.042,.12),(.020,.158),(.040,.101),(.117,.062),
         (.151,.04),(.105,.015),(.036,.025),(.102,-.026),(.046,-.060),(-.026,-.03),(-.055,-.117))
    shield_marks(brush,centre,normal,right,up,[jaw],"felt_bone")


def sun_mark(brush,centre,normal,right,up):
    rays=[]
    for i in range(8):
        a=tau*i/8
        rays.append(tuple((r*cos(a+d),r*sin(a+d)) for r,d in ((.056,-.12),(.142,-.15),(.164,.15),(.056,.12))))
    shield_marks(brush,centre,normal,right,up,rays,"brass")


def nordic_cap(kit):
    head=kit.brush("Head")
    head.loft(((0,.022,1.663,.121,.137),(0,.034,1.701,.151,.151),
               (0,.048,1.780,.107,.120),(0,.055,1.835,.041,.051)),
              "black_iron",20)
    head.loft(((0,.025,1.687,.152,.151),(0,.033,1.700,.153,.153),
               (0,.036,1.714,.144,.149)), "dark_oboe",20,(False,False))
    head.plate([(-.115,-.079,1.699),(-.075,-.127,1.704),(0,-.134,1.693),
                (.075,-.127,1.704),(.115,-.079,1.699),(.032,-.108,1.639),
                (0,-.143,1.599),(-.032,-.108,1.639)],(0,.011,0),"dark_oboe")


def fur_yoke(kit):
    chest=kit.brush("Chest")
    count=24
    for i in range(count):
        def p(j,outer):
            a=tau*j/count
            r=.195+.083*abs(sin(a)) if outer else .113
            depth=.178 if outer else .092
            return (r*sin(a),.018-depth*cos(a),
                    1.382+.109*(not outer)+.021*sin(5*a)+.011*cos(9*a))
        a,b,c,d=p(i,False),p(i+1,False),p(i+1,True),p(i,True)
        chest.plate([a,b,c,d],(0,0,.014),"fur_base" if i%3 else "fur_dark")
        tip=Vector(c).lerp(Vector(d),.5)
        tip.z-=.081+.032*sin(i*3.7)
        chest.plate([c,d,tip],(0,0,.006),"fur_tip" if i%3==1 else "fur_base")


def plume(kit):
    head=kit.brush("Head")
    head.loft(((0,.025,1.669,.123,.141),(0,.035,1.717,.146,.149),
               (0,.049,1.785,.103,.111),(0,.058,1.827,.052,.059)),"jaguar_ochre",20)
    for side in (-1,1):
        x=side*.114
        head.jewel((x,.021,1.78),(.061,.041,.059),"jaguar_ochre")
        head.jewel((x,-.012,1.783),(.037,.014,.036),"jaguar_spots")
    head.loft(((0,.027,1.686,.152,.151),(0,.029,1.709,.149,.148)),"brass",20,(False,False))
    for i in range(-4,5):
        top=2.199-.059*abs(i)**.8
        root=Vector((.021*i,.044,1.772))
        tip=Vector((i*.081,.127+.011*abs(i),top))
        bend=root.lerp(tip,.61)
        width=Vector((.031+.003*(4-abs(i)),0,-.004*i))
        shaft=tip.lerp(root,.12)
        head.plate([root,bend-width,shaft-width*.73,tip,shaft+width*.73,bend+width],
                   (0,.012,0),"team" if i not in (-4,-2,2,4) else "reed_green")
        head.rod(root,shaft,.006,.0034,"felt_bone",5,(False,False))
    head.jewel((0,-.104,1.746),(.051,.015,.049),"brass")


def hunting_pelt(kit):
    back=kit.brush("Chest")
    for side in (-1,1):
        def at(u,v):
            return Vector((side*(.090+.285*u-.04*v),.133+.061*v-.157*u,1.466-.315*v-.033*u))
        for j in range(5):
            for i in range(4):
                u,v=i/4,j/5
                face=[at(u,v),at(u+.25,v),at(u+.25,v+.20),at(u,v+.20)]
                back.plate(face,(0,-.012,0),"jaguar_ochre" if i<3 else "jaguar_belly")
                if (i+j)%4==2:
                    continue
                points=[at(u+.122+.063*cos(a),v+.103+.056*sin(a))+Vector((0,.012,0))
                        for a in (tau*k/7 for k in range(7))]
                fabric_face(back,points,[tuple(range(7))[::side]],"jaguar_spots")


def hand_gear(kit,nordic):
    grip=palm("R")
    shaft=Vector((.11,-.29,.951)).normalized()
    across=Vector((.91,.413,.02)).normalized()
    iron=kit.brush("Hand.R")
    if nordic:
        iron.rod(grip-shaft*.16,grip+shaft*.58,.024,.018,"ash",8)
        point=grip+shaft*.43
        edge=[point+x*across+z*shaft for x,z in ((-.084,-.071),(-.068,.077),
              (.025,.096),(.152,.157),(.189,.019),(.142,-.138),(.094,-.160),(.033,-.067))]
        iron.plate(edge,(0,.034,0),"black_iron")
        iron.plate(edge[3:7],(0,.040,0),"steel")
    else:
        iron.rod(grip-shaft*.12,grip+shaft*.24,.024,.026,"hide",8)
        low=grip+shaft*.144
        high=grip+shaft*.594
        iron.plate([low-.067*across,low+.067*across,high+.060*across,high-.060*across],
                   (0,.029,0),"ash")
        for side in (-1,1):
            for t in (.13,.32,.51,.70,.89):
                point=low.lerp(high,t)+side*.061*across
                iron.plate([point-.035*shaft,point+.033*shaft,point+.018*shaft+side*.027*across,
                            point-.027*shaft+side*.032*across],(0,.032,0),"dark_oboe")


def pose_asset(raw,speed,stage,*,brace=False):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene=bpy.context.scene
    scene.render.fps=30
    bpy.ops.import_scene.gltf(filepath=str(raw),merge_vertices=False)
    rig=next(o for o in scene.objects if o.type=="ARMATURE")
    body=next(o for o in scene.objects if o.type=="MESH")
    if brace:
        brace_action(rig)
        clip="brace"
    else:
        pace_walk(rig,body,speed)
        clip="walk"
    select(body,rig)
    paced=stage/"motion.glb"
    bpy.ops.export_scene.gltf(filepath=str(paced),export_format="GLB",use_selection=True,
        export_animations=True,export_skins=True,export_animation_mode="NLA_TRACKS",
        export_force_sampling=True,export_anim_slide_to_zero=True)
    copy_actions(raw,paced,{clip})
    if clip not in {a["name"] for a in Glb(raw).document["animations"]}:
        raise ValueError(f"Missing {clip} from the new pilot tracks")


def pace_walk(rig,body,speed):
    from task269_b4_motion import march
    strip=rig.animation_data.nla_tracks["walk"].strips[0]
    if strip.action_frame_start == 0:
        from bpy_extras.anim_utils import action_get_channelbag_for_slot
        bag=action_get_channelbag_for_slot(strip.action,strip.action_slot)
        for curve in bag.fcurves:
            for key in curve.keyframe_points:
                key.co.x += 1
                key.handle_left.x += 1
                key.handle_right.x += 1
            curve.update()
        strip.action_frame_end += 1
        strip.action_frame_start = 1
        strip.frame_start = 1
    march(rig,body,speed)


def brace_action(rig):
    from villagers.motion import _place_end
    anim=rig.animation_data
    idle=anim.nla_tracks["idle"].strips[0]
    anim.action,anim.action_slot=idle.action,idle.action_slot
    bpy.context.scene.frame_set(round(idle.action_frame_start))
    saved={b.name:b.matrix_basis.copy() for b in rig.pose.bones}
    action=bpy.data.actions.new("brace")
    action.use_fake_user=True
    anim.action=action
    for bone in rig.pose.bones:
        bone.matrix_basis=saved[bone.name]
    bpy.context.view_layer.update()
    shoulder,elbow,hand=[rig.pose.bones[n+".L"] for n in ("Arm","Fore","Hand")]
    _place_end((shoulder,elbow,hand),hand.head+Vector((-.049,-.102,.128)),
               pole=Vector((.84,.10,-.34)))
    bpy.context.view_layer.update()
    for frame in (1,31):
        for bone in rig.pose.bones:
            for prop in ("location","rotation_quaternion","scale"):
                bone.keyframe_insert(prop,frame=frame,group=bone.name)
    anim.action=None
    track=anim.nla_tracks.new()
    track.name="brace"
    track.strips.new("brace",1,action)
    track.mute=False


def build(key,out,stage):
    spec=PILOTS[key]
    ref_path=archived("v2_shield_swordsman_west_europe",stage)
    ref=Glb(ref_path)
    kept=read_issued(ref,"shield_swordsman",replace_shield=True,replace_weapon=True)
    original=read_issued(ref,"shield_swordsman")
    bpy.ops.wm.open_mainfile(filepath=str(HERE/"authoring/human-base-male.blend"),load_ui=False)
    scene=bpy.context.scene
    scene.render.threads_mode,scene.render.threads,scene.render.fps="FIXED",2,30
    base=bpy.data.objects["Human base surface"]
    rig=base.parent
    rig.animation_data_clear()
    rig.data.pose_position="REST"
    fitting=bind_fit(ref,rig)
    wardrobe=Wardrobe(rig,ref,fitting,spec["nordic"])
    model=dress(rig,base,"shield_swordsman",False,sum(len(t) for _,t,_ in original),ref,fitting,wardrobe)
    bpy.data.objects.remove(base,do_unlink=True)
    use_team_material(model)
    finish_skin(model,rig)
    for obj in (model,rig):
        obj.data.transform(fitting)
    ao=stage/"ao.png"
    bake_scene_geometry(model,ao,resolution=512,ao_strength=.65)
    attach_geometry_ao(model,ao)
    select(model,rig)
    pack_png_textures(768)
    wardrobe_path=stage/"wardrobe.glb"
    bpy.ops.export_scene.gltf(filepath=str(wardrobe_path),export_format="GLB",use_selection=True,
         export_vertex_color="NONE",export_tangents=True,export_yup=True,
         export_skins=True,export_animations=False)
    raw=stage/"raw.glb"
    assemble(ref_path,wardrobe_path,key,raw,kept)
    pose_asset(raw,spec["speed"],stage,brace=spec["nordic"])
    fit_deep_poses(raw,kept)
    packed=stage/(key+".glb")
    combine(raw,packed)
    limit_material_atlases(packed)
    _,counts=verify_glb(packed,6000)
    bake(packed,stage/"vat",30,False)
    publish(packed,stage/"vat",out)
    print("PILOT",key,counts,flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("ids",nargs="+",choices=PILOTS)
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args(sys.argv[sys.argv.index("--")+1:])
    a.output.mkdir(exist_ok=True,parents=True)
    for ident in a.ids:
        with TemporaryDirectory(dir=a.output,prefix=".pilot-warrior-") as work:
            build(ident,a.output,Path(work))
