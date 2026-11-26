"""Five articulated foot miniatures: leather, lacquer, wolfskin, jaguar pelt and steel."""

import sys
from math import cos, pi, radians, sin, tau
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import bpy
from mathutils import Matrix, Vector

from common_utils import export_glb, make_pbr_material, reset_scene
from gen_elite_infantry import perform
from generator_cli import generator_args, selected_assets
from hero_figures import BASE_PROFILE, COLORS, OPEN, braid, drape, face, pigments, sculpt_hand
from infantry_costumes import BOW, CAT, GUARD, SKIRM, WOLF, feather
from infantry_regalia import ceremonial_axe, regalia
from pbr_craft import finish_pbr
from unit_mesh import UnitMesh
from unit_motion import ground_fall


GRIPS = {
    SKIRM: ((-.181,-.073,.568),(.159,-.123,.432)),
    BOW: ((-.113,-.181,.418),(.116,-.150,.450)),
    WOLF: ((-.177,-.128,.439),(.176,-.104,.414)),
    CAT: ((-.165,-.113,.382),(.158,-.117,.445)),
    GUARD: ((-.130,-.151,.518),(.110,-.118,.552)),
}
DYES = {
    'gold':('cb984e','bronze'), 'bronze':('a87646','bronze'), 'jade':('387d70','armour'),
    'indigo':('354c61','cloth'), 'plume':('b64945','cloth'), 'roundel':('997a48','wood'),
    'sun':('d09b42','gold'), 'obsidian':('343749','armour'), 'pitch':('282933','armour'),
    'leopard':('c48c4f','fur'), 'fur':('adaba3','fur'), 'smoke':('737773','fur'),
    'reed':('c09a69','rope'), 'wood':('875737','wood'), 'teal':('288472','cloth'),
}
SURFACES = BASE_PROFILE | {k:v[1] for k,v in COLORS.items()} | {k:v[1] for k,v in DYES.items()}
SURFACES.update(silver='armour',pewter='armour',steelblue='armour')


def limbs(mesh, kind):
    mesh.bone('Root',(0,0,0))
    mesh.bone('Chest',(0,0,.331),'Root')
    mesh.bone('Head',(0,0,.576),'Chest')
    bare = kind in (SKIRM,CAT)
    for j,(s,side) in enumerate(((-1,'R'),(1,'L'))):
        hip=Vector((s*.067,.005,.341))
        knee=Vector((s*.079,-.023+s*.012,.186))
        ankle=Vector((s*.080,s*.025,.060))
        mesh.bone('Thigh.'+side,hip,'Root')
        mesh.bone('Shin.'+side,knee,'Thigh.'+side)
        leg=mesh.brush('Thigh.'+side)
        boot=mesh.brush('Shin.'+side)
        leg.loft([(knee.x,knee.y,.181,.041,.045),(knee.x,knee.y,.211,.047,.050),
                  (s*.074,-.007,.277,.062,.060),(hip.x,hip.y,.345,.060,.062)],
                 'tan' if bare else 'indigo',8,OPEN)
        boot.loft([(ankle.x,ankle.y-.031,.002,.046,.074),(ankle.x,ankle.y-.032,.018,.050,.078),
                   (ankle.x,ankle.y-.027,.039,.049,.070),(ankle.x,ankle.y,.058,.037,.039)],
                  'hide',8,(True,False))
        boot.loft([(ankle.x,ankle.y,.049,.034,.039),(ankle.x,ankle.y,.091,.034,.040),
                   (knee.x,(ankle.y+knee.y)/2,.132,.048,.050),(knee.x,knee.y,.178,.042,.046),
                   (knee.x,knee.y,.190,.041,.044)],'tan' if bare else 'welt',8,OPEN)
        for zz,r in ((.075,.039),(.117,.048)):
            boot.loft([(ankle.x,ankle.y*.7,zz,r,r+.003),(ankle.x,ankle.y*.7,zz+.012,r+.002,r+.004)],
                      'reed' if bare else 'gilt' if kind==GUARD else 'hide',8,OPEN)
        shoulder=Vector((s*(.151 if kind==WOLF else .141),0,.518))
        elbow=Vector((s*.182,-.024,.422)) if not(kind==SKIRM and s<0) else Vector((-.219,.006,.49))
        hand=Vector(GRIPS[kind][j])
        mesh.bone('Arm.'+side,shoulder,'Chest')
        mesh.bone('Fore.'+side,elbow,'Arm.'+side)
        arm,fore=(mesh.brush(k+'.'+side) for k in ('Arm','Fore'))
        flesh=kind in (CAT,WOLF)
        sleeve='tan' if flesh else 'oat' if kind==SKIRM else 'madder'
        arm.rod(shoulder,elbow.lerp(shoulder,.48),.050,.057,sleeve,8,OPEN)
        arm.rod(elbow.lerp(shoulder,.48),elbow,.057,.037,sleeve,8,OPEN)
        fore.rod(elbow,elbow.lerp(hand,.38),.036,.043,'tan',8,OPEN)
        fore.rod(elbow.lerp(hand,.38),hand,.043,.022,'tan',8,OPEN)
        cuff='team' if kind==WOLF else 'jade' if kind==CAT else 'pewter' if kind==GUARD else 'hide'
        fore.rod(elbow.lerp(hand,.44),elbow.lerp(hand,.84),.043,.032,cuff,8,OPEN)
        fore.rod(elbow.lerp(hand,.78),elbow.lerp(hand,.86),.034,.032,'gilt',8,OPEN)
        sculpt_hand(fore,hand,s,False,True)


def habit(b,kind):
    material={SKIRM:'hide',BOW:'madder',WOLF:'steelblue',CAT:'tan',GUARD:'silver'}[kind]
    skirt={SKIRM:'oat',BOW:'steelblue',WOLF:'indigo',CAT:'leopard',GUARD:'madder'}[kind]
    b.loft([(0,0,.365,.105,.085),(0,.004,.400,.109,.084),(0,.003,.464,.143,.101),
            (0,.003,.514,.158,.108),(0,.008,.549,.141,.090),(0,.007,.573,.071,.062)],
           material,14,(False,True))
    b.loft([(0,.005,.546,.052,.050),(0,.003,.606,.048,.044)],'tan',9,OPEN)
    rings=[]
    for z,w,d,fold in ((.253,.142,.115,.010),(.270,.143,.113,.010),
                        (.325,.131,.102,.007),(.379,.111,.090,.003)):
        ring=[]
        for i in range(20):
            a=tau*i/20
            ripple=fold*cos(7*a+.4)
            ring.append(((w+ripple)*cos(a),.008+(d+ripple)*sin(a),z+.009*cos(5*a)*(fold/.010)))
        rings.append(ring)
    b.sections(rings[:2],'plume' if kind==CAT else 'welt',OPEN)
    b.sections(rings[1:],skirt,OPEN)
    b.loft([(0,.002,.366,.118,.093),(0,.002,.385,.118,.093)],'welt',14,OPEN)
    b.jewel((0,-.095,.376),(.024,.008,.014),'gilt')
    if kind in (BOW,GUARD):
        for s in (-1,1):
            b.loft([(s*.148,.005,.491,.053,.069),(s*.150,.005,.512,.068,.076),
                    (s*.142,.007,.533,.067,.073),(s*.132,.007,.552,.048,.053)],
                   'steelblue' if kind==BOW else 'pewter',8,OPEN)
            b.loft([(s*.15,.005,.509,.069,.076),(s*.15,.005,.517,.068,.077)],'gilt',8,OPEN)
    if kind in (GUARD,SKIRM,WOLF):
        for s in (-1,1):
            x=s*.068
            b.plate([(x-.021,-.092,.364),(x+.020,-.092,.364),(x+.029,-.112,.266),
                     (x,-.121,.239),(x-.026,-.112,.269)],(0,.005,0),'team')


def champion_face(mesh,kind):
    head=mesh.brush('Head')
    face(head,False)
    # Lift the gaze to the isometric camera; keep distinct broad and narrow jaw shapes.
    width={WOLF:1.08,BOW:.92,GUARD:.97,CAT:1.01,SKIRM:.94}[kind]
    for index in mesh.groups['Head']:
        p=mesh.vertices[index]
        y,z=p.y,p.z-.535
        p.x*=width
        p.y=.982*y+.17*z-.010
        p.z=.590-.17*y+.982*z
    if kind in (WOLF,BOW,GUARD):
        for s in (-1,1):
            head.loft([(s*.023,-.073,.557,.009,.014),(s*.034,-.070,.584,.025,.032),
                       (s*.049,-.063,.611,.029,.033),(s*.068,-.046,.638,.016,.024)],
                      'beard' if kind==WOLF else 'ebony',6,OPEN)
    return head


def shoulder_fur(b,kind):
    pelt='fur' if kind==WOLF else 'leopard'
    rows=[]
    for w,d,h in ((.078,.069,.584),(.140,.094,.560),(.181,.126,.509),(.157,.135,.338)):
        row=[]
        for i in range(17):
            a=-.78+(pi+1.56)*i/16
            l=max(0.,sin(a))
            delta=.008*cos(7*a)
            row.append(((w+delta)*cos(a),.009+(d+delta)*sin(a),h+(.140*(1-l) if h<.4 else 0)))
        rows.append(row)
    drape(b,rows,pelt)
    for i in range(14):
        a=-.59+(pi+1.18)*i/13
        tip=(.174*cos(a),.010+.148*sin(a),.378+.066*(1-max(0,sin(a)))+.02*cos(7*a))
        feather(b,(.15*cos(a),.010+.119*sin(a),.536),tip,.027,
                'smoke' if kind==WOLF and i%3==0 else pelt,(-sin(a),cos(a),0))


def beast(b,origin,scale,cat):
    """Sculpt the little animal mask on the helmet or the shoulder pelt."""
    ox,oy,oz=origin
    def p(x,y,z): return (ox+x*scale,oy+y*scale,oz+z*scale)
    def loft(levels,tag,sides):
        b.loft([(*p(x,y,z),rx*scale,ry*scale) for x,y,z,rx,ry in levels],tag,sides)
    coat='leopard' if cat else 'fur'
    loft([(0,.018,-.041,.090,.076),(0,.007,0,.110,.097),
          (0,.013,.049,.093,.086),(0,.018,.071,.055,.052)],coat,10)
    for s in (-1,1):
        loft([(s*.033,-.085,-.034,.030,.034),(s*.032,-.098,-.016,.041,.046),
              (s*.029,-.079,.008,.034,.033)],'oat' if cat else 'smoke',8)
        loft([(s*.063,.018,.043,.033,.028),(s*.076,.022,.068,.031,.023),
              (s*(.085 if cat else .108),.028,.085 if cat else .131,.009,.009)],coat,6)
        tri=[p(s*.058,.000,.069),p(s*.087,.002,.069),p(s*(.084 if cat else .103),.012,.081 if cat else .115)]
        b.plate(tri,(0,.003,0),'welt')
        for offset,r,tag in ((0,.015,'ebony'),(-.005,.007,'gilt')):
            b.jewel(p(s*.062,-.076+offset,.023),(r*scale,.009*scale,r*.72*scale),tag)
        b.rod(p(s*.043,-.120,-.026),p(s*.042,-.122,-.058),.008*scale,.001*scale,'oat',5)
        for j in range(3):
            b.jewel(p(s*(.082-.013*j),-.041-.018*j,.022+.007*(j%2)),
                    (.010*scale,.004*scale,.006*scale),'ebony' if cat else 'smoke')
    b.jewel(p(0,-.141,-.013),(.028*scale,.015*scale,.014*scale),'ebony')


def skirmisher(mesh,b,h):
    h.loft([(0,.013,.698,.090,.079),(0,.014,.727,.095,.083),
            (0,.024,.754,.082,.068),(0,.040,.774,.044,.041)],'beard',12)
    h.loft([(0,.003,.700,.092,.084),(0,.005,.721,.094,.084)],'team',12,OPEN)
    for j in range(8):
        a=pi*(1.1+.105*j)
        h.loft([(.081*cos(a),.015+.073*sin(a),.699,.011,.011),
                (.084*cos(a),.015+.075*sin(a),.718,.014,.014),
                (.080*cos(a),.015+.071*sin(a),.733+.006*cos(3*a),.009,.011)],
               'beard' if j%3 else 'ebony',5,OPEN)
    for i in range(6):
        a=i*tau/6+.22
        feather(h,(.066*cos(a),.016+.053*sin(a),.746),
                (.087*cos(a),.061+.081*sin(a),.675+.014*sin(2*a)),.026,'beard')
    for s in (-1,1):
        b.plate([(s*.078,-.061,.551),(s*.119,-.059,.531),(s*.063,-.104,.442),
                 (s*.006,-.103,.437)],(0,.006,0),'welt')
        for i in range(3):
            x=s*(.040+i*.022)
            b.jewel((x,-.105+i*.006,.484+i*.017),(.005,.004,.005),'gilt')
    for i in range(3):
        low=Vector((.068+.025*i,.110,.303))
        tip=Vector((-.095+.053*i,.145+.011*i,.738+.018*(i%2)))
        d=(tip-low).normalized()
        b.rod(low,tip,.007,.006,'wood',5)
        b.rod(tip,tip+.043*d,.010,.001,'pewter',4)
    shield=mesh.brush('Fore.L')
    x,y,z=Vector(GRIPS[SKIRM][1])+Vector((.031,-.034,-.002))
    # Raised concentric wicker courses follow the curvature of the painted buckler.
    for r in (.058,.080,.107):
        pts=[]
        for i in range(19):
            a=i*tau/18
            u,v=r*cos(a),r*sin(a)
            pts.append((x+u,y-.026+.28*u,z+v))
        braid(shield,pts,.0032,'reed')


def winged_cap(h,kind):
    morion=kind==GUARD
    rings=[]
    for rx,ry,z,lift in ((.128,.126,.689,.038),(.131,.128,.698,.038),
              (.094,.088,.713,.010),(.083,.076,.749,.008),(.054,.058,.780,.009),(.021,.032,.794,.009)):
        loop=[]
        for j in range(16):
            a=j*tau/16
            curve=(abs(sin(a))**3-.30)*lift if morion else .004*cos(4*a)+.009*sin(a)
            loop.append((rx*cos(a),.006+ry*sin(a),z+curve))
        rings.append(loop)
    h.sections(rings[:2],'gilt',OPEN)
    h.sections(rings[1:],'silver' if morion else 'steelblue',(False,True))
    if morion:
        contour=[(0,-.068,.726),(0,-.044,.789),(0,.039,.836),
                 (0,.062,.806),(0,.061,.765),(0,.080,.735)]
        h.plate(contour,(.018,0,0),'pewter')
    for j in range(7):
        t=(j-3)/3
        feather(h,(t*.013,.029,.785),(t*(.065 if morion else .040),
                .153+.034*cos(t*3),.833+.058*(1-abs(t)) if morion else .813+.036*cos(t*2)),
                .022 if morion else .016,'plume' if j%3 else 'madder')


def regimental(mesh,b,h,kind):
    winged_cap(h,kind)
    if kind==BOW:
        # Mingguang's twin polished mirrors sit proud of the red quilted coat.
        for s in (-1,1):
            for r,tag,depth in ((.059,'gilt',0),(.049,'silver',-.005)):
                x=s*.065
                pts=[(x+r*cos(a),-.098+.30*s*r*cos(a)+depth,.491+r*sin(a))
                     for a in (j*tau/14 for j in range(14))]
                b.solid(pts+[(x,-.125+depth,.499)],[(j,(j+1)%14,14) for j in range(14)],tag)
        for row in range(3):
            for i in range(9):
                a=pi*(1.045+.113*i)
                c=Vector((.136*cos(a),.004+.116*sin(a),.276+row*.027))
                v=Vector((-sin(a)*.015,cos(a)*.015,0))
                down=Vector((0,0,-.018))
                b.plate([c-v,c+v,c+v+down,c+down*1.48,c-v+down],(0,.002,0),'steelblue' if row%2 else 'pewter')
        for s in (-1,1):
            # A folded, split silk sash rides over the hip lames.
            b.loft([(s*.148,.005,.494,.064,.074),(s*.150,.005,.508,.069,.078)],
                   'team',10,OPEN)
            tab=[(s*.065,-.088,.382),(s*.094,-.082,.380),(s*.145,-.080,.290),
                 (s*.136,-.087,.262),(s*.118,-.099,.280)]
            b.plate(tab,(0,.005,0),'team')
        p=Vector(GRIPS[BOW][0])
        d=Vector((.96,.13,.13)).normalized()
        across=Vector((.13,-.96,0)).normalized()
        for s in (-1,1):
            stripe=[p+d*u+across*(s*.030)+Vector((0,0,z)) for u,z in
                    ((-.039,.040),(.128,.040),(.128,.054),(-.039,.054))]
            mesh.brush('Fore.R').plate(stripe,(0,.002,0),'madder')
    else:
        # Fluted breastplate ridges arc from the waist to a raised steel gorget.
        for i in range(-2,3):
            xx=i*.028
            braid(b,[(xx*.25,-.093,.389),(xx*.66,-.103,.435),
                     (xx,-.102+.12*abs(xx),.493),(xx*1.15,-.088,.530)],.004,'pewter')
        b.loft([(0,.004,.535,.127,.092),(0,.004,.548,.114,.082),(0,.007,.564,.087,.069)],
               'pewter',12,OPEN)
        for i in range(3):
            x=.074+i*.029
            b.loft([(x,-.075,.297,.010,.012),(x,-.072,.317,.022,.022),
                    (x,-.068,.346,.023,.020),(x,-.066,.358,.010,.009)],'hide',7)
            b.jewel((x,-.084,.352),(.013,.009,.008),'gilt')
        p=Vector(GRIPS[GUARD][0]); d=Vector((.96,.13,.14)).normalized()
        across=Vector((.13,-.96,0)).normalized()
        for j in range(6):
            a=j*tau/6
            n=across*cos(a)+Vector((0,0,sin(a)))
            v=across*-sin(a)+Vector((0,0,cos(a)))
            ends=[p+d*u+n*r+v*t for u,r,t in
                  ((.132,.039,0),(.200,.042,.011),(.252,.045,0),(.200,.042,-.011))]
            mesh.brush('Fore.R').solid(ends,[(0,1,2),(0,2,3)],'gilt')


def northman(mesh,b,h):
    shoulder_fur(b,WOLF)
    beast(b,(-.138,-.021,.538),.67,False)
    h.loft([(0,.003,.694,.100,.092),(0,.004,.714,.098,.090),
            (0,.010,.758,.078,.067),(0,.016,.779,.039,.035)],'steelblue',12)
    h.loft([(0,0,.690,.102,.094),(0,0,.707,.103,.094)],'pewter',12,OPEN)
    for s in (-1,1):
        path=[(s*.080,.017,.733,.031),(s*.117,.019,.736,.028),
              (s*.141,.024,.759,.022),(s*.151,.026,.794,.011),(s*.148,.027,.819,.001)]
        for j,(a,q) in enumerate(zip(path,path[1:])):
            h.rod(a[:3],q[:3],a[3],q[3],'gilt' if j==0 else 'oat',7,OPEN)
        pts=[(s*.018,-.113,.493),(s*.060,-.108,.470),(s*.105,-.087,.501)]
        braid(b,pts,.008,'teal')
        h.loft([(s*.030,-.080,.537,.006,.008),(s*.031,-.081,.556,.014,.013),
                (s*.037,-.078,.577,.016,.014),(s*.044,-.075,.596,.022,.023)],'beard',6)
        h.loft([(s*.031,-.082,.551,.015,.014),(s*.032,-.082,.558,.016,.015)],'gilt',6,OPEN)
    first_v,first_f=len(mesh.vertices),len(mesh.faces)
    hand=GRIPS[WOLF][1]
    ceremonial_axe(mesh.brush('Fore.L'),hand)
    for p in mesh.vertices[first_v:]:
        p.x=2*hand[0]-p.x
    for i in range(first_f,len(mesh.faces)):
        mesh.faces[i]=mesh.faces[i][::-1]


def sun_guard(mesh,b,h):
    shoulder_fur(b,CAT)
    beast(h,(0,.011,.740),1,True)
    # Dark horseshoe spots turn with the ochre hide over the crown and cheeks.
    for rings,radius,z in ((9,.081,.798),(12,.100,.775)):
        for j in range(rings):
            a=tau*j/rings+.23
            n=Vector((cos(a),sin(a),.62)).normalized()
            tangent=Vector((-sin(a),cos(a),0))
            up=n.cross(tangent)
            center=Vector((radius*cos(a),.020+.87*radius*sin(a),z))
            outer=[center+tangent*(.012*cos(t))+up*(.010*sin(t)) for t in (0,1.2,2.5,3.7,4.7)]
            inner=[center+(p-center)*.43+n*.001 for p in outer]
            drape(h,[outer,inner],'ebony')
    for i in range(11):
        s=(i-5)/5
        root=(s*.051,.067,.766)
        tip=(s*.163,.134+.044*(1-abs(s)),.834+.080*(1-abs(s)))
        feather(h,root,tip,.021,'teal' if i%3 else 'plume')
        feather(h,Vector(root).lerp(Vector(tip),.61),tip,.011,'quill' if i%2 else 'gilt')
    for j in range(3):
        for i in range(12):
            a=tau*(i+.33*j)/12
            r=.138-.006*j
            center=Vector(((r+.004)*cos(a),.008+(.124-.005*j)*sin(a),.275+j*.029))
            v=Vector((-sin(a)*.012,cos(a)*.012,0))
            z=Vector((0,0,.009))
            b.solid([center-v,center+z,center+v,center-z*.55,center+v*.28-z*.06],
                    [(0,1,4),(1,2,4),(2,3,4)],'welt')
    x,y,z=Vector(GRIPS[CAT][1])+Vector((.031,-.034,-.002))
    for i in range(10):
        a=i*tau/10
        pts=[(x+r*cos(a+t),y-.026+.28*r*cos(a+t),z+r*sin(a+t))
             for r,t in ((.050,0),(.080,-.115),(.108,0),(.080,.115))]
        mesh.brush('Fore.L').solid(pts,[(0,1,3),(1,2,3)],'jade' if i%2 else 'gilt')


def build(kind):
    reset_scene()
    mesh=UnitMesh(kind)
    pigments(mesh)
    colors=DYES.copy()
    if kind==CAT:
        colors.update(tan=('a87251','skin'),cheek=('c78a62','skin'))
    for tag,(code,_) in colors.items():
        rgb=[int(code[i:i+2],16)/255 for i in (0,2,4)]
        linear=[v/12.92 if v<=.04045 else ((v+.055)/1.055)**2.4 for v in rgb]
        mesh.palette[tag]=make_pbr_material('MAT_ELITE_'+tag.upper(),(*linear,1))
    limbs(mesh,kind)
    b=mesh.brush('Chest')
    habit(b,kind)
    h=champion_face(mesh,kind)
    regalia(mesh,kind,GRIPS[kind])
    if kind in (BOW,GUARD):
        regimental(mesh,b,h,kind)
    else:
        {SKIRM:skirmisher,WOLF:northman,CAT:sun_guard}[kind](mesh,b,h)
    rig=mesh.assemble()
    obj=next(c for c in rig.children if c.type=='MESH')
    finish_pbr(obj,[SURFACES[tag] for tag in mesh.face_materials])
    perform(rig,kind)
    if kind==WOLF:
        # Roll back onto the wolfskin with both axes spread clear of the floor.
        rig.animation_data.action=bpy.data.actions['death']
        root=rig.pose.bones['Root']
        for frame,t in ((1,0),(7,.12),(15,.56),(22,1),(28,.96),(34,.97)):
            root.rotation_euler=tuple(radians(t*v) for v in (-92,4,-8))
            root.keyframe_insert(data_path='rotation_euler',frame=frame,group='Root')
        ground_fall(rig,34)
        rig.animation_data.action=None
        for bone in rig.pose.bones:
            bone.matrix_basis=Matrix.Identity(4)
        bpy.context.scene.frame_set(1)
    return obj


if __name__=='__main__':
    output,only=generator_args()
    for kind in selected_assets(GRIPS,only,key=str):
        build(kind)
        export_glb(str(output/(kind+'.glb')),rigid_parts=True,export_animation_mode='ACTIONS',
                   export_skins=True,export_force_sampling=False,export_vertex_color='ACTIVE',export_tangents=True)
