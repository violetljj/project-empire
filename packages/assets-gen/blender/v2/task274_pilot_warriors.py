"""Pilot infantry on the archived human silhouette and forearm/hand rig."""
import argparse
from math import cos, sin, tau
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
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
        "ruddy_beard":("563b2b","wool"), "black_iron":("838b8d","iron"), "dark_oboe":("46413d","iron"),
        "jaguar_ochre":("bd863f","leather"), "jaguar_belly":("d9bd82","wool"),
        "jaguar_spots":("211b15","wool"), "cotton_armor":("d4bd92","linen"),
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
        if self.nordic:
            rows=[[(x*(1.03 if z<1.11 else 1.22),y,z) for x,y,z in row] for row in rows]
        else:
            trims=("fur_dark",color,color,"fur_dark","fur_dark",color,
                   "jaguar_ochre","jaguar_ochre","jaguar_belly","felt_bone")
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
            patterned_chest(kit,bodice)
        national_badge(kit,self.rig,self.reference,self.fitting,role,False,
                       replace_shield=True,badge=wolf_mark if self.nordic else sun_mark,
                       shield_extent=.314 if self.nordic else .266)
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
    head.loft(((0,.030,1.719,.124,.142),(0,.037,1.744,.151,.153),
               (0,.042,1.793,.137,.139),(0,.049,1.849,.102,.110),
               (0,.053,1.887,.045,.052),(0,.053,1.897,.013,.018)),
              "black_iron",18)
    head.loft(((0,.030,1.720,.139,.148),(0,.033,1.744,.151,.153)),
               "dark_oboe",18,(False,False))
    head.plate([(-.026,-.124,1.745),(.026,-.124,1.745),(.026,-.145,1.662),
                (.014,-.150,1.623),(-.014,-.150,1.623),(-.026,-.145,1.662)],
               (0,.010,0),"black_iron")
    for sign in (-1,1):
        head.plate([(sign*x,y,z) for x,y,z in
                    ((.069,-.097,1.645),(.105,-.063,1.660),(.113,.009,1.622),
                     (.076,-.032,1.512),(.038,-.095,1.492),(.027,-.122,1.576))],
                   (0,.014,0),"ruddy_beard")
    head.plate([(-.061,-.133,1.588),(0,-.135,1.572),(.064,-.131,1.588),
                (.048,-.119,1.531),(0,-.117,1.493),(-.052,-.120,1.529)],
               (0,.012,0),"ruddy_beard")


def fur_yoke(kit):
    chest=kit.brush("Chest")
    count=24
    for i in range(count):
        def p(j,outer):
            a=tau*j/count
            r=.207+.129*abs(sin(a)) if outer else .115
            depth=.222 if outer else .094
            return (r*sin(a),.018-depth*cos(a),
                    1.382+.109*(not outer)+.021*sin(5*a)+.011*cos(9*a))
        a,b,c,d=p(i,False),p(i+1,False),p(i+1,True),p(i,True)
        chest.plate([a,b,c,d],(0,0,.014),"fur_base" if i%3 else "fur_dark")
        tip=Vector(c).lerp(Vector(d),.5)
        tip.z-=.103+.033*sin(i*3.7)
        chest.plate([c,d,tip],(0,0,.006),"fur_tip" if i%3==1 else "fur_base")


def plume(kit):
    head=kit.brush("Head")
    # A rounded spotted hood runs behind the cheeks. The muzzle is built above
    # the face: an open jaw, not an opaque painted mask over the wearer.
    head.loft(((0,.077,1.746,.127,.120),(0,.079,1.800,.161,.140),
               (0,.064,1.850,.137,.133),(0,.049,1.886,.081,.093)),"jaguar_ochre",18)
    for sign in (-1,1):
        head.jewel((sign*.130,.018,1.870),(.053,.039,.057),"jaguar_ochre")
        head.jewel((sign*.130,-.012,1.876),(.032,.016,.036),"jaguar_spots")
        cheek=[(sign*x,y,z) for x,y,z in ((.066,-.122,1.808),(.152,-.056,1.832),
              (.155,.055,1.792),(.135,.048,1.665),(.105,-.038,1.632),(.106,-.107,1.746))]
        head.plate(cheek,(0,.014,0),"jaguar_ochre")
        head.jewel((sign*.067,-.161,1.806),(.023,.013,.017),"jaguar_spots")
        head.rod((sign*.071,-.179,1.754),(sign*.068,-.173,1.705),.012,.003,"felt_bone",6)
        skull_dot=[(sign*x,y,z) for x,y,z in ((.123,-.071,1.844),(.141,-.070,1.859),
                    (.152,-.045,1.849),(.143,-.048,1.824))]
        head.plate(skull_dot,(0,.004,0),"jaguar_spots")
    muzzle=[(-.143,-.086,1.806),(-.095,-.186,1.790),(-.057,-.215,1.774),
            (.057,-.215,1.774),(.095,-.186,1.790),(.143,-.086,1.806)]
    head.plate(muzzle,(0,.015,.047),"jaguar_ochre")
    head.plate([(-.050,-.215,1.785),(.050,-.215,1.785),(.026,-.220,1.753),(-.027,-.220,1.753)],
               (0,.008,.010),"jaguar_spots")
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


def patterned_chest(kit,bodice):
    from villagers.workwear_parts import surface_tree
    tree=surface_tree(bodice)
    torso=kit.brush("Chest")
    for row,z in enumerate((1.17,1.245,1.32,1.395)):
        for col,x in enumerate((-.105,-.024,.060,.132)):
            x+=.013*sin(row*3+col*7)
            points=[]
            for i in range(8):
                a=i*tau/8
                px=x+.030*cos(a)*(1+.15*sin(3*a+row))
                pz=z+.025*sin(a)
                hit,_,_,_=tree.ray_cast(Vector((px,-.6,pz)),Vector((0,1,0)),1.0)
                if hit is not None:
                    points.append(hit+Vector((0,-.007,0)))
            if len(points)==8:
                fabric_face(torso,points,[tuple(range(8))],"jaguar_spots")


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
    pace_walk(rig,body,speed)
    clips={"walk"}
    if brace:
        brace_action(rig)
        clips.add("brace")
    select(body,rig)
    paced=stage/"motion.glb"
    bpy.ops.export_scene.gltf(filepath=str(paced),export_format="GLB",use_selection=True,
        export_animations=True,export_skins=True,export_animation_mode="NLA_TRACKS",
        export_force_sampling=True,export_anim_slide_to_zero=True)
    generated={a["name"] for a in Glb(paced).document["animations"]}
    if not clips <= generated:
        raise ValueError(f"Missing {clips-generated} from the new pilot tracks")
    copy_actions(raw,paced,clips)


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
    march(rig,body,speed,upright=True)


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
