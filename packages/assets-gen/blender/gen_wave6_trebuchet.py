"""The imperial eagle carriage, with hammered iron, painted oak and chased sunbursts."""

from math import cos, pi, sin, tau
from pathlib import Path
import sys

import bpy
from mathutils import Matrix, Vector

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from common_utils import export_glb, make_pbr_material, reset_scene
from gen_siege_art import beam, thread
from generator_cli import generator_args, selected_assets
from gen_wave5_engines import PIGMENTS, wheel_ring
from imperial_siege import arm_and_sling, chassis, scaffold
from imperial_siege_motion import animate_trebuchet
from pbr_craft import finish_pbr
from unit_mesh import UnitMesh
from unit_motion import ground_fall


PAINT = PIGMENTS | {
    'trim': ('803e36', 'wood'), 'honey': ('b98956', 'wood'),
    'endgrain': ('b49d81', 'granite'), 'plum': ('716e77', 'granite'),
    'gold_edge': ('eac888', 'gold'), 'blue_iron': ('465968', 'armour'),
    'lacquer': ('426564', 'leather'), 'parchment': ('d6c09a', 'cloth'),
}
OPEN = (False, False)


def sun_wheels(mesh):
    for station, y in (('Front', -.476), ('Rear', .476)):
        for suffix, side in (('L', -1), ('R', 1)):
            b = mesh.brush('Wheel'+station+suffix)
            x, z = side*.327, .184
            # A stepped timber felloe shows between the dark tyre and the seven spokes.
            rim = [[(x+side*offset,y+radius*cos(tau*j/14),z+radius*sin(tau*j/14))
                    for j in range(14)] for offset,radius in
                   ((.014,.148),(.038,.148),(.041,.160),(.035,.168))]
            b.sections(rim,'oak',OPEN)
            b.rod((x+side*.048,y,z),(x+side*.063,y,z),.043,.037,'blue_iron',10)
            for j in range(7):
                a = tau*j/7+.13
                c, s = cos(a),sin(a)
                b.jewel((x+side*.042,y+.158*c,z+.158*s),(.005,.008,.008),'gold_edge')
                # A painted flash runs out each spoke and stops before the rim.
                blade = [(x+side*.018,y+c*u-s*v,z+s*u+c*v) for u,v in
                         ((.058,-.006),(.125,-.008),(.143,0),(.121,.004))]
                b.solid(blade,[(0,1,2,3)],'trim')
            b.jewel((x+side*.068,y,z),(.011,.024,.024),'gilt')


def imperial_shoes(mesh):
    base = mesh.brush('Chassis')
    # The four iron-bound feet are shaped as crouching paws with a broad stone-grey sole.
    for side in (-1,1):
        for end in (-1,1):
            x, y = side*.372, end*.267
            beam(base,(side*.232,end*.221,.209),(x,y,.092),.092,.076,'darkwood')
            beam(base,(side*.328,end*.251,.126),(side*.352,end*.260,.114),.099,.083,'wrought')
            rings = []
            for height, width, depth in ((.038,.062,.059),(.050,.067,.065),
                                         (.082,.065,.063),(.099,.049,.048)):
                rings.append([(x+u*width,y+v*depth,height) for u,v in
                              ((-.7,-1),(.7,-1),(1,-.65),(1,.7),(.6,1),(-.7,1),(-1,.6),(-1,-.6))])
            base.sections(rings[:2],'blue_iron')
            base.sections(rings[1:],'oak',(False,True))
            for k in (-1,0,1):
                toe = (x+side*.045,y+k*.031,.065)
                base.jewel(toe,(.027,.013,.013),'gilt')
    # Raised end boards have a hazel heart between two dark end-grain cheeks.
    for sign in (-1,1):
        for x in (-.126,0,.126):
            beam(base,(x,sign*.394,.267),(x,sign*.530,.267),.118,.025,
                 'oak' if x else 'honey')


def bronze_roundels(mesh):
    # Twin bronze rosettes are part of the outer painted drum. The centre is dark
    # and recessed, keeping each petal legible at isometric camera distance.
    b = mesh.brush('Drum')
    for s in (-1,1):
        center = (s*.217,.150,.369)
        wheel_ring(b,center,s,[(-.012,.073),(-.006,.099),(.006,.103),(.012,.098),
                               (.014,.080),(.008,.074)],'gilt',16)
        b.rod((s*.196,.15,.369),(s*.218,.15,.369),.085,.082,'blue_iron',14)
        for j in range(8):
            a=tau*j/8
            points=[(s*.224,.15+u*cos(a)-v*sin(a),.369+u*sin(a)+v*cos(a)) for u,v in
                    ((.026,0),(.055,-.011),(.078,0),(.055,.011))]
            ridge = (s*.229,.15+.054*cos(a),.369+.054*sin(a))
            b.solid(points+[ridge],[(0,1,4),(1,2,4),(2,3,4),(3,0,4)],
                    'gold_edge' if j%2==0 else 'honey')
        b.jewel((s*.230,.15,.369),(.016,.031,.031),'lacquer')


def coffer_front(mesh):
    b=mesh.brush('Counterweight')
    # The original coffer flares towards the top. Iron scrollwork and a small
    # heraldic sun occupy the broad face below the exposed crown of rough stones.
    y=-.802
    for x in (-.14,-.07,0,.07,.14):
        b.plate([(x-.030,y,.591),(x+.030,y,.591),(x+.030,y,.713),(x-.030,y,.713)],
                (0,.005,0),'oak' if abs(x)>.08 else 'honey')
    disk=[(.069*cos(tau*j/16),y-.005,.654+.068*sin(tau*j/16)) for j in range(16)]
    b.plate(disk,(0,.009,0),'blue_iron')
    for j in range(8):
        a=tau*j/8
        field=[(cos(a)*u-sin(a)*v,y-.014,.654+sin(a)*u+cos(a)*v)
               for u,v in ((.012,-.007),(.045,-.010),(.062,0),(.036,.009),(.012,.007))]
        b.solid(field,[(0,1,2,3,4)],'gold_edge')
    b.jewel((0,y-.018,.654),(.021,.012,.021),'enamel')
    for s in (-1,1):
        for h in (.605,.704):
            b.jewel((s*.156,y-.004,h),(.012,.006,.012),'chased')
        thread(b,[(s*.162,y-.003,.618),(s*.146,y-.008,.627),(s*.113,y-.011,.659),
                  (s*.098,y-.010,.682),(s*.085,y-.005,.684)], [.006,.008,.009,.006,.002],'gilt')


def carved_heraldry(mesh):
    crown=mesh.brush('Crown')
    for side in (-1,1):
        # Gothic pierced crests sit against the outside of the tapered oak legs.
        for end in (-1,1):
            bottom=Vector((side*.278,end*.440,.311))
            top=Vector((side*.234,end*.077,1.179))
            trans=Vector((0,.042,-end*.018))
            for a,b in ((.10,.33),(.36,.62),(.65,.85)):
                mid=(a+b)*.5
                border=[bottom.lerp(top,a), bottom.lerp(top,mid)-trans,
                        bottom.lerp(top,b),bottom.lerp(top,mid)+trans]
                crown.plate(border,(side*.006,0,0),'gilt')
                center=bottom.lerp(top,mid)
                inner=[center.lerp(p,.71)+Vector((side*.005,0,0)) for p in border]
                crown.plate(inner,(side*.003,0,0),'lacquer')
        # Separately faceted settings give the big sun-wheel boss a dark bezel.
        for j in range(8):
            a=tau*j/8+pi/8
            crown.jewel((side*.268,-.015+.125*cos(a),1.3+.125*sin(a)),
                        (.007,.010,.010),'blue_iron')
        crown.jewel((side*.310,-.015,1.3),(.010,.022,.022),'enamel')
        flag=mesh.brush('Banner'+('L' if side<0 else 'R'))
        for y,z in ((.210,.532),(.442,.507)):
            thread(flag,[(side*.305,y,z),(side*.314,y+.006,z-.017),
                         (side*.308,y+.012,z-.049)], [.010,.010,.003],'parchment')


def eagle_feathers(mesh):
    arm=mesh.brush('Arm')
    for s in (-1,1):
        # Convex primaries are individually edged in brass. The eagle remains open
        # in silhouette even when the player views the model from the far side.
        for j in range(5):
            root = Vector((s*(.024+.004*j),.844-.011*j,1.774-.003*j))
            tip = Vector((s*(.060+.014*j),.742-.012*j,1.838-.007*j))
            mid=root.lerp(tip,.50)
            w=Vector((s*.010,.007,-.005))
            contour=[root,mid-w,tip,mid+w]
            arm.solid(contour+[mid+Vector((s*.007,0,.008))],
                      [(0,1,4),(1,2,4),(2,3,4),(3,0,4)],'gold_edge' if j%2==0 else 'gilt')
        arm.jewel((s*.025,.899,1.823),(.006,.006,.005),'lacquer')
    cup=mesh.brush('Sling')
    for s in (-1,1):
        for i in range(5):
            y=.816+.024*i
            thread(cup,[(s*.047,y,1.255),(s*.052,y+.006,1.268),
                        (s*.048,y+.015,1.260)],[.0025,.003,.002],'parchment',4)


def settle_carriage(rig):
    # The wider decorated frame folds sideways on impact. Re-seat the carriage
    # on its lowest visible part so a banner cannot hold the wheels in the air.
    rig.animation_data.action=bpy.data.actions['death']
    crown=rig.pose.bones['Crown']
    for frame,width in ((1,1),(15,1),(21,.96),(24,.77),(31,.81),(40,.80),(46,.80)):
        crown.scale=(width,1,1)
        crown.keyframe_insert(data_path='scale',frame=frame,group='Crown')
    ground_fall(rig,46)
    rig.animation_data.action=None
    for bone in rig.pose.bones:
        bone.matrix_basis=Matrix.Identity(4)
    bpy.context.scene.frame_set(1)


def build():
    reset_scene()
    mesh=UnitMesh('trebuchet')
    for tag,(color,_) in PAINT.items():
        srgb=[int(color[i:i+2],16)/255 for i in (0,2,4)]
        rgb=[c/12.92 if c<=.04045 else ((c+.055)/1.055)**2.4 for c in srgb]
        mesh.palette[tag]=make_pbr_material('MAT_IMPERIAL_'+tag.upper(),(*rgb,1))
    chassis(mesh)
    scaffold(mesh)
    arm_and_sling(mesh)
    sun_wheels(mesh)
    imperial_shoes(mesh)
    bronze_roundels(mesh)
    coffer_front(mesh)
    carved_heraldry(mesh)
    eagle_feathers(mesh)
    scale=1.48/(max(v.y for v in mesh.vertices)-min(v.y for v in mesh.vertices))
    for point in (*mesh.vertices, *(pivot for pivot,_ in mesh.bones.values())):
        point.x *= 1.10
        point *= scale
    rig=mesh.assemble()
    obj=next(child for child in rig.children if child.type=='MESH')
    profiles={k:surface for k,(_,surface) in PAINT.items()} | {'team':'team'}
    finish_pbr(obj,[profiles[k] for k in mesh.face_materials])
    animate_trebuchet(rig)
    settle_carriage(rig)
    return obj


if __name__=='__main__':
    directory,only=generator_args()
    for name in selected_assets(('trebuchet',),only,key=str):
        build()
        export_glb(str(directory/(name+'.glb')),rigid_parts=True,export_skins=True,
                   export_animation_mode='ACTIONS',export_force_sampling=False,
                   export_tangents=True,export_vertex_color='ACTIVE')
