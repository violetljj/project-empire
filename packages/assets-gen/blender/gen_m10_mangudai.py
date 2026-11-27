"""M10 silver-wolf Mangudai, after the four-view TASK-085 concept."""
from math import cos, pi, radians, sin, tau
from pathlib import Path
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))

import bpy
from mathutils import Matrix, Vector
from common_utils import export_glb, reset_scene
from gen_m9_civ_heroes import PROFILES, hero_mesh, reins, seated_anatomy, skin_mount
from gen_m9_core_military import finish_military_pbr
from gen_mounted_elites import mounted_attack
from generator_cli import generator_args, selected_assets
from infantry_costumes import feather
from m9_cavalry_helpers import BREEDS, NECK_LINE, cervical_point, face_point, warhorse
from m9_hero_helpers import draw_string
from unit_motion import animate_unit

ID = 'steppe_mangudai'
OPEN = (False, False)


def strand(brush, knots, pigment, sides=7):
    """A swept lock, horn or piping with a shared section at every bend."""
    points = [Vector(k[:3]) for k in knots]
    rings = []
    for i, (p, knot) in enumerate(zip(points, knots)):
        tangent = (points[min(len(points)-1, i+1)]-points[max(0, i-1)]).normalized()
        basis = Vector((1, 0, 0)) if abs(tangent.x)<.9 else Vector((0, 1, 0))
        b = tangent.cross(basis).normalized()
        a = b.cross(tangent)
        w, d = knot[3:]
        rings.append([p+a*(w*cos(j*tau/sides))+b*(d*sin(j*tau/sides)) for j in range(sides)])
    brush.sections(rings, pigment)


def steppe_saddle(mesh, back, width):
    b = mesh.brush('Withers')
    for s in (-1, 1):
        def cloth(t, u):
            y = -.120 + t*.396
            taper = .015*(2*t-1)**2
            x = width+.019+.004*sin(t*4*pi)
            return (s*(.012+(x-.012)*sin(min(1,u/.50)*pi/2)+.007*u), y,
                    back+.029-taper-.238*u+.012*cos(t*pi)*u)
        for u0,u1,dye in [(0,.44,'team'),(.44,.82,'team'),(.82,.86,'gilt'),
                            (.86,.95,'indigo'),(.95,1,'gilt')]:
            b.fabric([[cloth(i/12,u) for i in range(13)] for u in (u0,u1)], dye, s>0)
        # Foliate cloud cartouches on both exposed quarters of the saddle blanket.
        for t in (.11,.45,.75):
            v=Vector(cloth(t,.75))+Vector((s*.003,0,0))
            shape=[(0,0),(.024,.002),(.035,.018),(.028,.030),(.017,.026),
                   (.018,.017),(.009,.014),(.001,.021),(-.007,.017),(-.017,.004)]
            b.plate([v+Vector((0,y,z)) for y,z in shape],(s*.001,0,0),'gilt')
        leg=mesh.brush('Shin.'+('R' if s<0 else 'L'),back+.035)
        x=s*(width+.032)
        knots=[(x,-.048,-.220),(x,-.073,-.262),(x,-.065,-.280),
               (x,-.002,-.280),(x,.010,-.263),(x,-.048,-.220)]
        strand(leg,[(*p,.004,.004) for p in knots],'bronze',5)
        # Open, lightly worked breast harness follows the sides of the ribcage.
        course = [(s*.115,-.090,back+.020),(s*.151,-.184,.654),(s*.145,-.239,.595),
                  (s*.103,-.294,.560),(s*.055,-.319,.550),(0,-.320,.542)]
        strand(b,[(*p,.009,.007) for p in course],'hide',6)
    b.jewel((0,-.327,.546),(.019,.006,.022),'gilt')
    for y,h in ((-.095,.043),(.125,.039)):
        b.loft([(0,y,back-.006,.108,.028),(0,y,back+.021,.114,.025),
                (0,y+.005,back+h,.093,.020)],'hide',12)


def lamellar(mesh, seat):
    chest=mesh.brush('Chest',seat)
    # These courses follow the tapered ribcage. Each shingled plate has a raised
    # bronze stitch and bevelled lower edge catching the light in the side view.
    for row,(h,w,d) in enumerate(((.097,.081,.068),(.131,.089,.073),
                                  (.165,.097,.078),(.199,.101,.076))):
        for i in range(16):
            a=(i+.5*(row%2))*tau/16
            def shell(t,z,r):
                return ((w+r)*sin(t),-.003-(d+r)*cos(t),z)
            outline=[shell(a+du,h+dz,r) for du,dz,r in
                     ((-.196,.032,0),(.178,.032,0),(.188,.003,.003),
                      (.100,-.002,.004),(-.158,.000,.004))]
            chest.solid(outline,[(0,1,2,3,4)],'lacquer' if row in (1,3) else 'nomad_lamella')
            if (i+row)%2==0:
                chest.jewel(shell(a,h+.010,.0044),(.0039,.0037,.0040),'gilt')
    chest.loft([(0,.001,.071,.086,.069),(0,.001,.090,.085,.067)],'hide',16,OPEN)
    chest.jewel((0,-.068,.079),(.017,.005,.015),'gilt')
    for s,side in [(-1,'R'),(1,'L')]:
        # A long, parted riding coat shows below the shorter red cuirass.
        skirt=mesh.brush('Thigh.'+side,seat)
        for u,v,dye in [(0,.68,'team'),(.68,.72,'gold'),(.72,.94,'indigo'),(.94,1,'gold')]:
            def panel(t,h):
                return (s*(.069+.035*(1-t*t)+.082*h+.006*cos(t*2*pi)*h),
                        -.008+t*(.070+.043*h),.077-.243*h+.016*t*t*h)
            skirt.fabric([[panel((i-4)/4,j) for i in range(9)] for j in (u,v)],dye,s>0)
        arm=mesh.brush('Arm.'+side,seat)
        for j in range(3):
            z=.163+.017*j
            arm.loft([(s*(.123-.005*j),-.010,z,.040,.046),
                      (s*(.124-.005*j),-.009,z+.006,.043,.046),
                      (s*(.116-.005*j),-.005,z+.022,.039,.043)],
                     'lacquer' if j%2==0 else 'darkmetal',10,OPEN)


def wolf_mantle(mesh, seat):
    b=mesh.brush('Chest',seat)
    # Pelt sweeps from the right clavicle down the back, with a scalloped
    # lower edge. Directional tufts follow that sweep and keep the bow arm free.
    def mantle(t,v):
        a=-1.64+t*3.23
        breadth=.062+.074*sin(v*pi/2)
        return Vector((-.028+breadth*sin(a),.022+(.037+.101*v)*cos(a),
                       .253-.166*v*(.6+.4*cos(a))+.014*sin(5*a)*v))
    for j in range(5):
        b.fabric([[mantle(i/17,k/5) for i in range(18)] for k in (j,j+1)],
                 'smoke' if j<3 else 'fur')
    for j in range(3):
        for i in range(8):
            t=(i+.35+(j%2)*.27)/8.5
            h=.1+j*.27+.022*sin(i*2.4)
            p=mantle(t,h)
            mid=mantle(t+.015,h+.18)+Vector((-.003,.005,.004))
            tip=mantle(t+.024,h+.31)+Vector((-.003,.006,-.004))
            strand(b,[(*p,.009,.005),(*mid,.012,.005),(*tip,.0008,.001)],
                   ('fur','smoke','fur','smoke')[(i+j)%4],4)
    # Wolf mask is a single sloping snout, underjaw and two alert triangular ears.
    x=-.107
    rings=[]
    for y,z,w,d in ((.023,.226,.030,.031),(.002,.239,.041,.038),
                    (-.024,.245,.045,.038),(-.044,.244,.040,.033),
                    (-.062,.231,.026,.022),(-.084,.217,.018,.014),
                    (-.094,.217,.011,.009)):
        rings.append([(x+w*cos(tau*i/10),y,z+d*sin(tau*i/10)) for i in range(10)])
    b.sections(rings,'fur')
    b.jewel((x,-.093,.219),(.013,.007,.008),'black')
    for s in (-1,1):
        b.loft([(x+s*.026,-.014,.264,.014,.012),(x+s*.031,-.010,.278,.011,.009),
                (x+s*.039,.000,.299,.001,.001)],'smoke',7)
        b.jewel((x+s*.030,-.054,.248),(.006,.006,.004),'black')
        b.jewel((x+s*.031,-.058,.249),(.002,.0018,.0018),'gold')
        for j in range(3):
            p=(x+s*.032,-.038+j*.014,.246)
            strand(b,[(*p,.011,.007),(x+s*.044,p[1]+.011,.231,.012,.006),
                      (x+s*(.044+.004*j),p[1]+.018,.206,.001,.001)],'fur',5)


def helmet(mesh,seat):
    b=mesh.brush('Head',seat)
    b.loft([(0,.003,.338,.065,.061),(0,.005,.350,.067,.062),
            (0,.006,.373,.057,.052),(0,.009,.396,.042,.040),
            (0,.012,.426,.015,.015),(0,.010,.439,.006,.006)],'pewter',18)
    b.loft([(0,.003,.335,.067,.063),(0,.004,.343,.069,.065),
            (0,.004,.347,.066,.063)],'gilt',18,OPEN)
    for i in range(4):
        a=i*tau/4
        strand(b,[(sin(a)*w,y-cos(a)*d,z,r,r) for z,w,d,y,r in
                  ((.345,.065,.062,.004,.0022),(.372,.059,.054,.006,.0026),
                   (.399,.041,.039,.009,.002),(.429,.015,.015,.012,.0015))],'gilt',5)
    for j in range(4):
        rows=[]
        for u in (j/4,(j+1)/4):
            row=[]
            for i in range(15):
                a=(.27+i/14*1.46)*pi
                row.append((sin(a)*(.062+.024*u),.004-cos(a)*(.063+.012*u),
                            .340-.074*u+.010*cos(a)*u))
            rows.append(row)
        b.fabric(rows,'darkmetal' if j%2 else 'pewter')
    mesh.bone('HorsehairCrest',(0,.010,seat+.437),'Head')
    crest=mesh.brush('HorsehairCrest',seat)
    for j in range(3):
        f=j-1
        strand(crest,[(0,.010,.436,.004,.004),(.001,.016,.454,.012,.010),
                      (f*.010,.038,.468+f*.005,.014,.012),
                      (f*.011,.066,.458+f*.008,.011,.010),
                      (f*.008,.102,.430+f*.009,.010,.007),
                      (f*.012,.142+.010*f,.424+f*.010,.007,.005),
                      (f*.020,.179+.014*f,.414+f*.015,.001,.001)],
               ('madder','plume','lacquer','madder','plume')[j],6)
    b.jewel((0,-.061,.345),(.008,.006,.011),'gold')


def dun_markings(mesh):
    """A tapered ivory star and wind-combed black mane interrupt the broad dun neck."""
    head=mesh.brush('HorseHead')
    _,x,y,z=BREEDS['cavalry_archer']
    def fitted(v):
        return Vector((x*v[0],y*v[1],z*v[2]))
    face=[[fitted(face_point(i,pi/2+k*w,.003)) for k in (-1,0,1)]
          for i,w in ((2,.18),(3,.33),(4,.23),(5,.15),(6,.09),(7,.06))]
    head.fabric(face,'blaze_white')
    rings=[]
    for i,station in enumerate(NECK_LINE):
        p=fitted(cervical_point(station,pi/2,.002))
        w=min(1,.22+.43*i,.20+.50*(len(NECK_LINE)-i-1))
        rings.append([p+w*Vector(q) for q in ((-.023,0,-.013),(-.017,.005,.009),
                      (-.003,.015,.022+.003*sin(i)),(.014,.008,.017),
                      (.028,0,-.006),(.032,-.003,-.025))])
    head.sections(rings,'mane_root')
    for i in range(2,8):
        p=rings[i][3]
        end=rings[i-1][5]+Vector((.005,.005,-.006))
        strand(head,[(*p,.005,.004),(*p.lerp(end,.58),.008,.003),
                     (*end,.001,.001)],'mane_light',4)


def weapons(mesh, hands, seat):
    b=mesh.brush('Fore.L',seat)
    hand=hands['L']
    for s,joint in ((1,'UpperString'),(-1,'LowerString')):
        stations=[(0,0,0,.009),(.002,-.009,.047,.012),(.007,.001,.104,.013),
                  (.008,.035,.165,.012),(.009,.062,.198,.008),
                  (.011,.062,.214,.006),(.012,.047,.249,.004)]
        knots=[(*(hand+Vector((x,y,s*z))),r*.64,r) for x,y,z,r in stations]
        for start,end,dye in ((0,1,'hide'),(1,4,'ochre'),(4,6,'ivory')):
            strand(b,knots[start:end+1],dye,7)
        tip=Vector(knots[-1][:3])
        mesh.bone(joint,tip+Vector((0,0,seat)),'Fore.L')
        mesh.brush(joint,seat).rod(tip,hand+Vector((.012,.047,0)),.0017,.0017,'quill',4,OPEN)
    hip=mesh.brush('Thigh.R',seat)
    a=Vector((-.156,.005,-.139))
    e=Vector((-.181,.120,.073))
    for low,high,r0,r1,tag in ((0,.1,.014,.025,'gold'),(.1,.89,.025,.036,'hide'),
                              (.22,.27,.028,.030,'bronze'),(.89,1,.037,.039,'gilt')):
        hip.rod(a.lerp(e,low),a.lerp(e,high),r0,r1,tag,9)
    for j in range(5):
        p=e+Vector((-.002,.010*(j-2),0))
        tip=p+Vector((-.009,.032,.063+.010*cos(j*2)))
        hip.rod(p,tip,.0022,.002,'reed',5,OPEN)
        feather(hip,p.lerp(tip,.61),tip,.006,'ivory' if j%2 else 'madder')
    saber=mesh.brush('Thigh.L',seat)
    points=[(.149,-.056,.047,.008,.009),(.153,-.023,.005,.008,.009),
            (.159,-.001,-.024,.010,.012),(.166,.065,-.088,.011,.014),
            (.173,.130,-.133,.010,.013),(.176,.192,-.163,.008,.011),
            (.180,.226,-.172,.003,.004)]
    for l,h,dye in ((0,1,'hide'),(1,2,'gold'),(2,5,'welt'),(5,6,'gold')):
        strand(saber,points[l:h+1],dye,7)
    saber.rod((.155,-.043,.009),(.155,-.009,.029),.004,.005,'gilt',7)


def build(directory):
    reset_scene()
    mesh=hero_mesh(ID)
    mesh.bone('Root',(0,0,0))
    back,width=warhorse(mesh,'cavalry_archer')
    coat={v for f,tag in zip(mesh.faces,mesh.face_materials) if tag=='dun_coat' for v in f}
    seat=back+.035
    dun_markings(mesh)
    hands=seated_anatomy(mesh,ID,seat,width)
    steppe_saddle(mesh,back,width)
    lamellar(mesh,seat)
    wolf_mantle(mesh,seat)
    helmet(mesh,seat)
    weapons(mesh,hands,seat)
    bindings=reins(mesh,ID,back,seat,hands)
    rig=mesh.assemble()
    model=next(o for o in rig.children if o.type=='MESH')
    model.data.calc_loop_triangles()
    triangles=len(model.data.loop_triangles)
    if not 6000 <= triangles <= 8800:
        raise ValueError(f'Mangudai has {triangles} triangles, requested 6000..8800')
    skin_mount(mesh,model,ID,coat,bindings)
    finish_military_pbr(model,[PROFILES[tag] for tag in mesh.face_materials])
    animate_unit(rig,'cavalry_archer',True,clips={'idle','walk','death'})
    mounted_attack(rig,ID)
    draw_string(rig,hands,seat)
    crest=rig.pose.bones['HorsehairCrest']
    for clip,values in (('walk',[(1,2),(7,-14),(13,-4),(19,8),(25,2)]),
                        ('idle',[(1,0),(18,3),(37,-3),(49,0)]),
                        ('attack',[(1,0),(12,-4),(18,-6),(21,5),(33,0)])):
        rig.animation_data.action=bpy.data.actions[clip]
        for frame,angle in values:
            crest.rotation_euler=(radians(angle),0,radians(angle*.37))
            crest.keyframe_insert(data_path='rotation_euler',frame=frame,group=crest.name)
    rig.animation_data.action=None
    for bone in rig.pose.bones:
        bone.matrix_basis=Matrix.Identity(4)
    bpy.context.scene.frame_set(1)
    export_glb(str(directory/(ID+'.glb')),export_animation_mode='ACTIONS',
               export_skins=True,export_force_sampling=True,export_vertex_color='ACTIVE',export_tangents=True)
    print(f'[m10] {ID}: {triangles} triangles')


if __name__=='__main__':
    directory,ids=generator_args(default_directory=Path(__file__).resolve().parents[2]/
                                 'client/public/assets/models/units')
    for asset in selected_assets((ID,),ids,key=str):
        build(directory)
