"""Concept-driven royal, trade, siege and field units for the M9B set."""

from math import cos, pi, radians, sin, sqrt, tau
from pathlib import Path
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))

import bpy
from mathutils import Matrix, Quaternion, Vector
from common_utils import export_glb, make_pbr_material, reset_scene
from generator_cli import generator_args, selected_assets
from gen_m9_organic_core import BODY_PIGMENTS, BODY_SCALE, cloth_rings, garment_bands, legs, limb_rings, portrait
from hero_figures import BASE_PROFILE, COLORS, OPEN, drape, pigments
from unit_mesh import UnitMesh
from unit_motion import animate_unit
from pbr_craft import finish_pbr


# Specialist equipment

def field_helm(head, sallet):
    levels = ((.938,.082,.096),(.948,.087,.098),(.961,.079,.084),(.983,.072,.071),
              (1.010,.057,.053),(1.033,.021,.032),(1.039,.005,.013)) if sallet else (
              (.925,.126,.131),(.931,.129,.133),(.951,.082,.089),(.960,.081,.082),
              (.968,.079,.080),(.992,.068,.065),(1.013,.045,.043),(1.020,.016,.019))
    rings=[]
    for j,(z,w,d) in enumerate(levels):
        rings.append([(w*cos(a),d*sin(a)+.003,z+(.021*(1-abs(cos(a)))*max(0,-sin(a))
                      -.040*max(0,sin(a))) * max(0,1-j/3)) for a in (k*tau/16 for k in range(16))])
    garment_bands(head,rings,(['pewter','steelblue','steelblue','pewter','pewter','pewter'] if sallet
                              else ['gilt','pewter','gilt','gilt','steelblue','pewter','pewter']),True)


def field_weapon(mesh, kind):
    b=mesh.brush('Weapon')
    right,left=(Vector(HANDS[kind][s]) for s in ('R','L'))
    axis=(left-right).normalized()
    side=Vector((-axis.y,axis.x,0)).normalized()
    up=axis.cross(side)
    def p(t,w=0,h=0): return right+t*axis+w*side+h*up
    gun=kind=='hand_cannoneer'
    stock=[(t,r,z) for t,r,z in ((-.130,.025,-.016),(-.116,.026,-.013),(-.015,.011,0),
                                  (.038,.016,.003),(.137,.014,.006),(.246,.011,.007))]
    b.sections([[p(t,r*cos(a)*.62,z+r*sin(a)) for a in (i*tau/8 for i in range(8))]
                for t,r,z in stock],'hide')
    if gun:
        rings=[[p(t,r*cos(a),.020+r*sin(a)) for a in (i*tau/10 for i in range(10))]
               for t,r in ((.006,.019),(.020,.021),(.034,.017),(.215,.013),(.273,.014),
                           (.282,.019),(.292,.018),(.292,.012),(.272,.012))]
        garment_bands(b,rings,['bronze','gilt','bronze','bronze','bronze','gilt','gilt','ebony'],True)
        b.rod(p(.001,-.020,.009),p(.026,-.022,.039),.005,.004,'gilt',5)
        b.rod(p(.026,-.022,.039),p(.051,-.021,.032),.004,.004,'gilt',5)
    else:
        for sign in (-1,1):
            curve=[p(.241),p(.236,sign*.075),p(.199,sign*.134),p(.154,sign*.159),p(.125,sign*.165)]
            widths=(.014,.013,.010,.007,.004)
            for j in range(4): b.rod(curve[j],curve[j+1],widths[j],widths[j+1],'steelblue',6,OPEN)
            b.rod(curve[-1],p(.030,0,.024),.0025,.0025,'oat',4,OPEN)
        b.rod(p(.046,0,.024),p(.293,0,.024),.004,.003,'bark',5)
        b.rod(p(.269,0,.024),p(.305,0,.024),.009,.001,'pewter',4)


def pavisier(mesh):
    chest=mesh.brush('Chest')
    field_helm(mesh.brush('Head'),True)
    rings=cloth_rings([(.567,.109,.087,0,0),(.588,.108,.096,0,0),(.656,.136,.113,0,0),
                       (.718,.150,.118,0,0),(.770,.142,.101,0,0),(.805,.073,.065,0,0)],14)
    garment_bands(chest,rings,['gilt','steelblue','pewter','pewter','steelblue'])
    chest.loft([(0,0,.788,.089,.076),(0,0,.806,.084,.072),(0,0,.827,.052,.049)],'cream',12,OPEN)
    def shield(x,z): return (x,.160-.047*(x/.122)**2,z)
    rows=[(.335,.086),(.356,.116),(.759,.128),(.858,.120),(.875,.103)]
    outline=[shield(-w,z) for z,w in rows]+[shield(w,z) for z,w in reversed(rows)]
    chest.plate(outline,(0,-.019,0),'gold')
    def stroke(z,w,wave=0): return [(x,.163-.047*(x/.122)**2,z+wave*(1-abs(x/w))) for x in (-w,-w*.50,0,w*.5,w)]
    panel=[stroke(z,w) for z,w in ((.345,.081),(.363,.108),(.526,.113))]
    panel += [stroke(.547,.115,.103),stroke(.615,.116,.103),stroke(.848,.111),stroke(.865,.095)]
    for i in range(len(panel)-1): drape(chest,panel[i:i+2],'cream' if i==3 else 'team')
    for s in (-1,1):
        drape(chest,[[(s*x-.010,y,z),(s*x+.010,y,z)] for x,y,z in
                    ((.071,-.101,.720),(.093,-.082,.778),(.093,-.019,.801),(.092,.090,.772))],'hide')


def quill_panel(b,root,tip,width,color,tangent=(1,0,0)):
    r,t,v=Vector(root),Vector(tip),Vector(tangent)*width
    m=r.lerp(t,.44); q=r.lerp(t,.80); keel=m+Vector((0,-.009,.006))
    b.solid([r,m-v,keel,m+v,q-v*.65,q+v*.65,t],
            [(0,1,2),(0,2,3),(1,4,2),(2,4,6),(2,6,5),(2,5,3)],color)


def eagle_regalia(mesh):
    h,c=mesh.brush('Head'),mesh.brush('Chest')
    h.loft([(0,.004,.929,.080,.081),(0,.007,.963,.084,.087),(0,.013,.989,.069,.075),
            (0,.017,1.002,.043,.053)],'gold',13)
    h.sections([[(w*cos(a),y,z+d*sin(a)) for a in (tau*i/8 for i in range(8))]
                for y,z,w,d in ((-.040,.961,.058,.027),(-.082,.968,.045,.024),
                                (-.110,.949,.029,.019),(-.123,.925,.007,.009))],'gold')
    for s in (-1,1): h.jewel((s*.059,-.060,.960),(.010,.006,.009),'ebony')
    for j in range(-5,6):
        a=j*.287
        quill_panel(h,(.050*sin(a),.013,.966),(.139*sin(a),.123+.063*cos(a),.990+.094*cos(a)),
                    .026,'teal' if j%3 else 'ochre',(cos(a),-.42*sin(a),0))
    for layer,(length,half,colour) in enumerate(((.224,.032,'ochre'),(.171,.030,'teal'),(.105,.026,'feather'))):
        for j in range(16):
            a=(j+.35*layer)*tau/16; reach=.28+.72*(.5+.5*sin(a))
            quill_panel(c,(.136*cos(a),.085*sin(a),.817),((.223+.019*reach)*cos(a),
                        (.131+.047*reach)*sin(a),.795-length*reach),half*1.22,colour,(-sin(a),cos(a),0))
    c.jewel((0,-.087,.775),(.035,.010,.031),'gold')
    apron=[[(w*t,-d+.013*t*t,z+.014*abs(t)) for t in (-1,0,1)] for z,w,d in
           ((.326,.046,.107),(.347,.057,.108),(.365,.057,.108),(.494,.049,.096),(.544,.052,.082))]
    for j,tag in enumerate(('ochre','indigo','team','ochre')): drape(c,apron[j:j+2],tag)
    left,right=(mesh.brush('Fore.'+s) for s in ('L','R'))
    hub=Vector(HANDS['eagle_scout']['L'])+Vector((.025,-.033,.006))
    def disk(r,y,a): return hub+Vector((r*cos(a),y+.16*r*cos(a),r*sin(a)))
    rings=[[disk(r,y,j*tau/20) for j in range(20)] for r,y in ((.117,.010),(.124,.005),(.124,-.007),
                                                            (.114,-.012),(.054,-.019),(.047,-.022),(.015,-.030))]
    garment_bands(left,rings,['hide','gold','gold','team','gold','gold'],True)
    for j in range(12):
        a=j*tau/12
        left.solid([disk(.056,-.020,a-.19),disk(.056,-.020,a+.19),disk(.102,-.016,a+.075)],[(0,1,2)],'gilt')
    anchor=Vector(HANDS['eagle_scout']['R'])
    def mace(z): return anchor+Vector((-.16*z,.40*z,-z))
    right.rod(mace(-.072),mace(.075),.012,.014,'hide',7)
    right.rod(mace(.064),mace(.286),.025,.026,'bark',7)
    for s in (-1,1):
        for j in range(5):
            p=mace(.087+.038*j)+Vector((s*.026,0,0))
            right.plate([p+Vector((0,.003,.019)),p+Vector((s*.010,0,.013)),p+Vector((s*.009,0,-.016)),
                         p+Vector((0,-.005,-.020))],(0,.008,0),'obsidian')


def specialist(mesh,kind):
    if kind=='eagle_scout':
        eagle_regalia(mesh)
        return
    if kind=='heavy_crossbowman': pavisier(mesh)
    else:
        field_helm(mesh.brush('Head'),False)
        c=mesh.brush('Chest')
        path=[(.099,-.063,.783),(.060,-.100,.739),(.005,-.104,.683),(-.061,-.100,.618),(-.096,-.081,.582)]
        drape(c,[[(x-.019,y,z-.007),(x+.019,y,z+.007)] for x,y,z in path],'hide')
        for j in range(7):
            t=j/6; x=.069-.157*t; y=-.100-.012*sin(pi*t); z=.739-.157*t
            c.loft([(x,y,z-.038,.007,.006),(x,y,z-.034,.011,.008),(x,y,z,.010,.008),
                    (x,y,z+.005,.011,.009)],'ochre' if j%3 else 'gilt',6)
    field_weapon(mesh,kind)

# End specialist equipment


# Mounted and trade units

def merchant_wheel(mesh, side, index, y, r):
    x=side*.324
    name=f'Wheel_{index}_{side}'
    mesh.bone(name,(x,y,r),'Root')
    b=mesh.brush(name)
    def ring(offset,radius):
        return [(x+side*offset,y+radius*cos(a),r+radius*sin(a)) for a in (j*tau/16 for j in range(16))]
    # Hollow felloe and iron tyre, with open air between the tapered spokes.
    rings=[ring(o,r*d) for o,d in ((-.021,.82),(-.021,1),(.022,1),(.022,.82))]
    garment_bands(b,rings+[rings[0]],['wood','iron','wood','wood'])
    for j in range(10):
        a=j*tau/10
        b.rod((x,y+.035*cos(a),r+.035*sin(a)),(x,y+.86*r*cos(a),r+.86*r*sin(a)),
              .013,.009,'bark',4,OPEN)
    b.rod((x-side*.039,y,r),(x+side*.037,y,r),.037,.036,'bark',9)
    b.rod((x+side*.037,y,r),(x+side*.049,y,r),.028,.024,'bronze',8)


def merchant_wagon(mesh):
    from hero_figures import braid
    mesh.bone('Wagon',(0,1.12,.38),'Root')
    b=mesh.brush('Wagon')
    def board(x,y,z,w,d,h,tag):
        # Clip large chest corners; small rails have a crisp carpenter's butt joint.
        a,c=w*.5,d*.5
        bevel=min(.012,a*.20,c*.20)
        shape=((-a+bevel,-c),(a-bevel,-c),(a,-c+bevel),(a,c-bevel),
               (a-bevel,c),(-a+bevel,c),(-a,c-bevel),(-a,-c+bevel))
        if min(w,d)<.065: shape=((-a,-c),(a,-c),(a,c),(-a,c))
        b.sections([[(x+i,y+j,z+v) for i,j in shape] for v in (0,h)],tag)
    for index,(y,r) in enumerate(((.77,.185),(1.53,.224))):
        b.rod((-.339,y,r),(.339,y,r),.028,.028,'iron',7)
        for side in (-1,1): merchant_wheel(mesh,side,index,y,r)
    board(0,1.15,.328,.54,1.12,.052,'wood')
    for s in (-1,1):
        for j in range(3):
            board(s*.259,1.15,.38+.043*j,.027,1.12,.041,('bark','wood','bark')[j])
        for y in (.61,.89,1.39,1.69):
            board(s*.272,y,.36,.025,.035,.187,'ochre')
            b.jewel((s*.287,y,.515),(.005,.010,.010),'gilt')
        b.rod((s*.230,.74,.345),(s*.182,-.17,.486),.020,.013,'bark',6)
        braid(b,[(s*.182,-.16,.484),(s*.171,-.228,.514),(s*.143,-.290,.573)],.009,'welt')
    for y in (.606,1.696):
        for j in range(3): board(0,y,.379+.043*j,.518,.026,.040,'bark')
    # Linen tilt hung from arched bows. The valance dips between each pair.
    rows=[]
    for i in range(9):
        y=.601+1.101*i/8; sag=.022*(i%2)
        rows.append([((.296-.006*(i%2))*cos(a),y,.698+(.350-sag)*sin(a)-sag*.31)
                     for a in (j*pi/12 for j in range(13))])
    b.fabric(rows,'oat',True)
    for s,j in ((-1,-1),(1,0)):
        line=[Vector(row[j]) for row in rows]
        bottom=[p+Vector((s*.004,0,-.019-.033*(i%2))) for i,p in enumerate(line)]
        b.fabric([line,bottom],'oat',s<0)
        b.fabric([bottom,[p+Vector((s*.001,0,-.015)) for p in bottom]],'team',s<0)
        for i in (0,2,4,6,8):
            p=line[i]; b.rod((s*.256,p.y,.490),p,.008,.009,'bark',5)
    for i in (0,8):
        a=[Vector(p) for p in rows[i]]
        edge=[p+Vector((0,-.004 if i==0 else .004,0)) for p in a]
        b.fabric([edge,[p+Vector((-.039*p.x,0,-.012)) for p in edge]],'team',i==8)
    # A sealed spice chest and exposed cut ends distinguish silk bales from barrels.
    for cy in (.705,1.577):
        board(0,cy,.483,.202,.169,.143,'wood')
        board(0,cy,.626,.210,.177,.022,'bark')
        for xx in (-.067,.067): board(xx,cy,.648,.013,.178,.007,'welt')
        b.jewel((0,cy+(.086 if cy>1 else -.086),.601),(.021,.005,.015),'gilt')
    for s in (-1,1):
        for j in range(2):
            x=s*(.160+.017*j); z=.553+.085*j
            y0=.605+.021*j; y1=1.695-.022*j
            r=.057-.008*j
            tag=('madder','ochre')[(j+(s>0))%2]
            b.rod((x,y0,z),(x,y1,z),r,r,tag,9)
            for y in (.80,1.44):
                b.rod((x,y,z),(x,y+.019,z),r+.004,r+.004,'reed',9,OPEN)
            for y in (y0-.001,y1+.001):
                b.rod((x,y,z),(x,y+(.002 if y>1 else -.002),z),r*.41,r*.4,'welt',8)
    b.rod((.240,1.66,.503),(.240,1.66,1.205),.011,.008,'bark',7)
    b.jewel((.240,1.66,1.216),(.018,.018,.026),'gilt')
    pennant=[[(.240,1.66,1.184),(.248,1.746,1.168),(.27,1.81,1.119),(.30,1.89,1.127)],
             [(.240,1.66,1.085),(.248,1.746,1.090),(.27,1.81,1.099),(.30,1.89,1.122)]]
    b.fabric(pennant,'team')
    collar=mesh.brush('Withers')
    rings=[]
    for i in range(17):
        a=i*tau/16
        rings.append([((.154+.017*cos(t))*cos(a),-.252-.066*sin(a)+.016*sin(t),
                       .578+(.133+.017*cos(t))*sin(a)) for t in (j*tau/6 for j in range(6))])
    collar.sections(rings,'welt',OPEN)
    for s in (-1,1):
        braid(collar,[(s*.11,-.272,.663),(s*.159,-.252,.593),(s*.143,-.222,.526),
                      (s*.109,-.182,.507)],.009,'gilt')
        collar.jewel((s*.161,-.252,.580),(.009,.021,.021),'bronze')
        curve=[(s*.023,-.076,.751),(s*.145,-.053,.681),(s*.174,-.046,.555),
               (s*.142,-.039,.431),(s*.065,-.035,.379)]
        collar.fabric([[(x,y+dy,z) for x,y,z in curve] for dy in (-.011,.011)],'welt',s>0)


def caravan_blanket(mesh,camel,back,width):
    from gen_m9_civ_heroes import eastern_saddle
    start=len(mesh.faces)
    eastern_saddle(mesh,camel,back,width)
    # Each vertical stripe follows the same vertices as its neighbours down the flank.
    # Keep the centre panel blue between the boot and the rear corner of the textile.
    palette=('ochre','madder','quill','hide','team','team','madder','ochre') if camel else (
             'madder','hide','madder','team','team','team','hide','madder')
    low,span=(-.197,.509) if camel else (-.116,.347)
    for j in range(start,len(mesh.faces)):
        if mesh.face_materials[j]=='team':
            y=sum(mesh.vertices[i].y for i in mesh.faces[j])/len(mesh.faces[j])
            mesh.face_materials[j]=palette[min(7,max(0,int(8*(y-low)/span)))]
    b=mesh.brush('Withers')
    for s in (-1,1):
        mid=low+span*(.64 if camel else .58)
        x=s*(width+.027); z=back-(.169 if camel else .122)
        for size,tag in ((.044,'ochre'),(.036,'team'),(.018,'ochre'),(.009,'madder')):
            x+=s*.0012
            b.solid([(x,mid+u*size,z+v*size) for u,v in ((0,1),(.74,0),(0,-1),(-.74,0))],
                    [(0,1,2,3)],tag)


def travelling_clothes(mesh,camel,seat,hands):
    from hero_figures import braid
    b,head=mesh.brush('Chest',seat),mesh.brush('Head',seat)
    # Split riding coat follows the sides of the saddle and hangs clear of the boots.
    for s in (-1,1):
        panel=[[(s*.048,-.030,.085),(s*.082,.037,.087),(s*.042,.079,.087)],
               [(s*.084,-.064,.009),(s*.131,.020,-.035),(s*.098,.091,-.023)],
               [(s*.144,-.110,-.125),(s*.177,-.003,-.139),(s*.147,.112,-.122)]]
        b.fabric(panel,'team',s>0)
        b.fabric([panel[-1],[(x,y,z-.008) for x,y,z in panel[-1]]],'ochre',s>0)
    b.loft([(0,.003,.065,.082,.065),(0,.002,.084,.079,.061)],'welt',13,OPEN)
    b.jewel((0,-.063,.077),(.014,.006,.012),'gilt')
    for s,k in ((-1,'R'),(1,'L')):
        arm=mesh.brush('Arm.'+k,seat)
        start=Vector((s*.100,.002,.214)); end=mesh.bones['Fore.'+k][0]-Vector((0,0,seat))
        limb_rings(arm,start,end,[(.07,.036,.037),(.21,.040,.039),(.57,.034,.033),
                                  (.72,.030,.030)],'team',8,OPEN)
        limb_rings(arm,start,end,[(.73,.032,.031),(.91,.028,.029),(1,.026,.027)],
                   'ivory' if camel else 'fur',8,OPEN)
    if camel:
        crown=[[(.069*cos(a),.004+.064*sin(a),.337+.010*cos(a+.47)) for a in (i*tau/16 for i in range(16))]]
        for j,(z,r) in enumerate(((.347,.074),(.354,.069),(.362,.074),(.373,.069),(.381,.059),(.391,.034))):
            crown.append([(r*cos(a),.004+r*.94*sin(a),z+.007*cos(a+.48*j)) for a in (i*tau/16 for i in range(16))])
        garment_bands(head,crown,['quill','ivory','oat','ivory','quill','ivory'],True)
        head.fabric([[(-.051,.031,.367),(-.012,.056,.367)], [(-.064,.067,.315),(-.031,.078,.309)],
                     [(-.061,.075,.256),(-.035,.081,.267)]],'ivory')
        b.loft([(0,0,.216,.088,.066),(0,.003,.232,.079,.063),(0,.002,.251,.048,.043)],'teal',13,OPEN)
        b.fabric([[(-.085,.018,.236),(-.036,.048,.244)], [(-.102,.108,.155),(-.040,.136,.153)],
                  [(-.128,.176,.075),(-.073,.209,.055)], [(-.13,.226,.054),(-.091,.239,.022)]],'teal')
        w=mesh.brush('Fore.R',seat); hand=hands['R']
        edge=[(-.012,.030),(.013,.036),(.019,.148),(.041,.250),(.072,.311),
              (.048,.299),(.016,.235),(-.004,.139)]
        w.plate([hand+Vector((-.08*h,-h,-v)) for v,h in edge],(.006,0,0),'silver')
        w.rod(hand+Vector((0,.036,0)),hand+Vector((0,-.043,0)),.008,.009,'welt',7)
        w.rod(hand+Vector((0,-.037,-.023)),hand+Vector((0,-.037,.025)),.006,.006,'gilt',6)
    else:
        head.loft([(0,.004,.342,.070,.068),(0,.004,.355,.077,.072),(0,.005,.371,.069,.067)],
                  'fur',16,OPEN)
        head.loft([(0,.005,.366,.068,.066),(.002,.008,.380,.059,.058),(.004,.013,.396,.040,.040),
                   (.008,.018,.408,.016,.016)],'hide',14)
        head.jewel((.010,.017,.415),(.014,.014,.018),'madder')
        for s in (-1,1):
            b.fabric([[(s*.073,-.041,.220),(s*.059,-.050,.227)],
                      [(s*.001,-.082,.157),(s*.010,-.083,.174)],
                      [(-s*.073,-.048,.088),(-s*.069,-.054,.103)]],'hide')
        from m9_cavalry_helpers import rider_equipment
        first=len(mesh.vertices)
        rider_equipment(mesh,'cavalry_archer',seat,hands)
        # Align the borrowed bow geometry with the slimmer M9 rider's bind-pose wrist.
        offset=hands['L']-Vector((.197,-.204,.253))
        for name in ('UpperString','LowerString'):
            mesh.bones[name][0][:]=mesh.bones[name][0]+offset
            for v in mesh.groups[name]: mesh.vertices[v]+=offset
        for v in mesh.groups['Fore.L']:
            if v>=first: mesh.vertices[v]+=offset


def cargo_motion(rig):
    from unit_motion import ground_fall
    scene=bpy.context.scene; scene.render.fps=24; rig.animation_data_create()
    def key(name,f,xyz):
        p=rig.pose.bones[name]; p.rotation_euler=tuple(radians(v) for v in xyz)
        p.keyframe_insert(data_path='rotation_euler',frame=f,group=name)
    for name in ('idle','walk','attack','death'):
        rig.animation_data.action=None
        for p in rig.pose.bones: p.rotation_mode='XYZ'; p.matrix_basis=Matrix.Identity(4)
        clip=bpy.data.actions.new(name); clip.use_fake_user=True; rig.animation_data.action=clip
        if name=='walk':
            for j in range(25):
                t=tau*j/8; f=1+j*3
                for side,phase in (('L',0),('R',pi)):
                    for limb,d in (('Front',0),('Hind',pi+.3)):
                        q=t+phase+d; part=limb+'.'+side
                        key(part,f,(23*sin(q),0,0)); key(part+'.lower',f,((25 if limb=='Front' else -29)*max(0,cos(q)),0,0))
                for index in (0,1):
                    for s in (-1,1): key(f'Wheel_{index}_{s}',f,(j*(18 if index==0 else 15),0,0))
                key('Wagon',f,(.65*sin(2*t),.55*sin(t),0)); key('HorseHead',f,(4*cos(2*t),0,0))
                key('Tail',f,(-5*cos(t),3*sin(t),0))
        elif name=='death':
            for f,t in ((1,0),(9,.1),(17,.62),(26,1),(36,.96)):
                key('Withers',f,(6*t,75*t,0)); key('Wagon',f,(-5*t,5*t,0))
                for s in ('L','R'):
                    for part,ang in (('Front.',-35),('Hind.',21)):
                        key(part+s,f,(ang*t,0,0));key(part+s+'.lower',f,(-1.6*ang*t,0,0))
            ground_fall(rig,36)
        else:
            for f,t in (((1,0),(13,.9),(25,-.4),(37,.5),(49,0)) if name=='idle' else ((1,0),(8,.3),(14,1),(19,.6),(29,0))):
                key('HorseHead',f,((-4 if name=='idle' else -18)*t,0,5*t))
                key('Tail',f,(-5*t,8*t,0))
                if name=='attack': key('Front.L',f,(-17*t,0,0));key('Front.L.lower',f,(27*t,0,0))
    rig.animation_data.action=None
    for p in rig.pose.bones: p.matrix_basis=Matrix.Identity(4)
    scene.frame_set(1)


def build_caravan_unit(kind):
    from gen_m9_civ_heroes import hero_mesh, build_camel, seated_anatomy, reins, PROFILES
    from m9_cavalry_helpers import warhorse, paint_horse_coat
    from gen_m9_core_military import finish_military_pbr
    from gen_mounted_elites import mounted_attack
    camel=kind=='camel_rider'; cart=kind=='trade_cart'
    mesh=hero_mesh(kind);mesh.bone('Root',(0,0,0))
    base='imperial_camel' if camel else 'steppe_mangudai'
    breed='scout_cavalry' if cart else 'cavalry_archer'
    back,width=build_camel(mesh) if camel else warhorse(mesh,breed)
    weights=[]
    if cart:
        for p in mesh.vertices: p.x*=1.14
        for pos,_ in mesh.bones.values(): pos.x*=1.14
        merchant_wagon(mesh)
    else:
        seat=back+.035
        hands=seated_anatomy(mesh,base,seat,width)
        if camel: mesh.face_materials[:]=['nomad_lamella' if t=='gilded_mail' else t for t in mesh.face_materials]
        caravan_blanket(mesh,camel,back,width)
        travelling_clothes(mesh,camel,seat,hands)
        weights=reins(mesh,base,back,seat,hands)
    rig=mesh.assemble(); obj=rig.children[0]
    for i,bit,hand in weights:
        for joint,value in (('Withers',1-bit-hand),('HorseHead',bit),('Fore.L',hand)):
            obj.vertex_groups[joint].add([i],value,'REPLACE')
    if not camel: paint_horse_coat(mesh,obj,breed)
    if cart:
        pigment=obj.data.color_attributes['Pigment']
        for poly,tag in zip(obj.data.polygons,mesh.face_materials):
            if tag!='sienna_coat': continue
            for loop in poly.loop_indices:
                p=mesh.vertices[obj.data.loops[loop].vertex_index]
                fringe=max(0,min(1,(.172-p.z+.019*sin(78*p.x+33*p.y))/.062))
                if fringe:
                    c=pigment.data[loop].color
                    c[:]=(*[v+(cream-v)*fringe for v,cream in zip(c[:3],(.70,.56,.42))],1)
    finish_military_pbr(obj,[PROFILES[tag] for tag in mesh.face_materials])
    if cart:
        # Manifest scale 1.85 restores the combined wagon and draught horse in-game.
        scale=Matrix.Scale(.34,4)
        obj.data.transform(scale)
        rig.data.transform(scale)
        bpy.context.view_layer.update()
        cargo_motion(rig)
    else:
        animate_unit(rig,'knight',True)
        mounted_attack(rig,base)

# End mounts


FOOT = ('king','heavy_crossbowman','hand_cannoneer','petard','eagle_scout')
CARAVAN = ('trade_cart','camel_rider','nomad_horse_archer')
SIEGE = ('battering_ram','mangonel','trebuchet','springald','bombard_cannon')

SHOT_GRIP = {'R':(-.092,-.147,.555),'L':(.130,-.180,.596)}
HANDS = {'king':{'R':(-.015,-.152,.548),'L':(.016,-.155,.590)},
         'petard':{'R':(-.068,-.242,.540),'L':(.071,-.242,.545)},
         'heavy_crossbowman':SHOT_GRIP,'hand_cannoneer':SHOT_GRIP,
         'eagle_scout':{'R':(-.192,-.058,.449),'L':(.177,-.090,.566)}}
DYES = BODY_PIGMENTS | {
    'indigo':('304575','cloth'),'crimson':('953945','cloth'),'teal':('228577','cloth'),
    'obsidian':('37333d','armour'),'feather':('399989','fur'),'gold':('d9aa57','bronze'),
    'cream':('efe2bd','fur'),'bronze':('aa7940','bronze'),'pine':('826040','wood'),
    'garnet':('812f38','armour'),'slate':('455466','armour'),'mail':('8e9192','mail'),
    'quilt':('b18a50','quilt'),'russet':('96543a','leather'),'stave':('655044','wood')}


def king_regalia(mesh):
    head,chest = mesh.brush('Head'),mesh.brush('Chest')
    head.loft([(0,.001,.962,.074,.074),(0,.001,.968,.076,.075),
               (0,.002,.987,.075,.073),(0,.002,.992,.078,.077)],'gold',18,OPEN)
    for j in range(8):
        a = tau*j/8
        def diadem(t,z,r):
            return (r*sin(a)+t*cos(a),.002-r*cos(a)+t*sin(a),z)
        fleur = [(-.023,.988),(-.021,1.009),(-.009,1.004),(-.008,1.016),(0,1.034),
                 (.008,1.016),(.009,1.004),(.021,1.009),(.023,.988)]
        # The stamped points have a raised central ridge at their gold face.
        face=[diadem(t,z,.074+.30*(z-.988)) for t,z in fleur]
        head.solid(face+[diadem(0,1.001,.080)],[(i,(i+1)%9,9) for i in range(9)],'gold')
        head.jewel(diadem(0,.978,.077),(.008,.006,.009),'garnet' if j%2 else 'indigo')

    def hem(w,d,z,a,ripple,offset=0):
        fold=ripple*(.77*cos(11*a+.4)+.23*sin(6*a))
        return Vector(((w+fold+offset)*sin(a),.016-(d+fold+offset)*cos(a),
                       z+.016*max(0,cos(a))+.009*ripple/.020*cos(5*a)))
    # A hanging mantle, open in front with gold facings. The pleats widen where
    # the velvet pools behind the ankles, then tighten under the shoulder cape.
    courses=[(.218,.165,.029,.018),(.211,.158,.063,.018),(.174,.140,.322,.011),
             (.156,.122,.538,.008),(.178,.112,.706,.004),(.172,.100,.775,.002),
             (.077,.067,.812,0)]
    angles=[.79+(tau-1.58)*i/20 for i in range(21)]
    rows=[[hem(w,d,z,a,f) for a in angles] for w,d,z,f in courses]
    drape(chest,rows[:2],'gold')
    drape(chest,rows[1:],'team')
    for edge in (0,-1):
        a=angles[edge]
        drape(chest,[[hem(w,d,z,a,f,.001),hem(w,d,z,a+(.055 if edge==0 else -.055),f,.001)]
                     for w,d,z,f in courses],'gold')
    for j,(w,d,z,f) in enumerate((courses[2],courses[3])):
        for a in (1.2+j*.20,2.22,3.14+j*.18,4.06,5.1-j*.20):
            def gold_leaf(t,h):
                return hem(w,d,z,a+t,f,.004)+Vector((0,0,h))
            points=[(0,-.021),(-.022,-.007),(-.071,.007),(-.073,.019),
                    (-.018,.009),(0,.034),(.018,.009),(.073,.019),(.071,.007),(.022,-.007)]
            chest.solid([gold_leaf(t*1.32,h) for t,h in points],[(0,1,2,3,4,5,6,7,8,9)],'ochre')
    collar=[]
    for w,d,z in ((.191,.119,.752),(.196,.116,.768),(.166,.098,.801),(.103,.070,.829),(.065,.058,.821)):
        collar.append([(w*sin(a),.004-d*cos(a),z+.015*sin(a)**2-.018*max(0,-cos(a)))
                       for a in [tau*i/20 for i in range(20)]])
    # A continuous fur tippet and dark ermine tips, hand-placed around the nap.
    garment_bands(chest,collar,['beard_brown','cream','cream','cream'])
    for j in range(16):
        a=tau*(j+.25)/16
        c=Vector((.184*sin(a),.004-.113*cos(a),.783+.012*sin(a)**2-.018*max(0,-cos(a))))
        t=Vector((cos(a),sin(a),0))*.008
        chest.solid([c-t,c+Vector((0,0,.008)),c+t,c+Vector((0,0,-.009))],[(0,1,2,3)],'ebony')
    for s in (-1,1):
        pts=[(s*.064,-.094,.787),(s*.048,-.105,.755),(s*.025,-.109,.739),(0,-.110,.736)]
        for p,q in zip(pts,pts[1:]):
            chest.rod(p,q,.004,.004,'gold',5,OPEN)
    chest.jewel((0,-.113,.733),(.012,.006,.014),'garnet')
    sword=mesh.brush('Weapon')
    sword.rod((0,-.153,.519),(0,-.153,.622),.011,.010,'welt',8)
    sword.jewel((0,-.153,.632),(.018,.016,.019),'gold')
    sword.sections([[(w*cos(a),-.153+d*sin(a),z) for a in (0,pi/2,pi,3*pi/2)]
                    for z,w,d in ((.018,.002,.002),(.071,.015,.005),(.496,.023,.007),(.523,.020,.006))],
                   'silver')
    for s in (-1,1):
        sword.rod((0,-.153,.524),(s*.063,-.153,.513),.012,.007,'gold',7)
        sword.jewel((s*.066,-.153,.513),(.009,.009,.011),'gold')


def sapper_gear(mesh):
    from gen_m9_organic_core import ranger_hood, shoulder_strap
    chest = mesh.brush('Chest')
    ranger_hood(mesh.brush('Head'))
    hood=cloth_rings([(.712,.190,.106,.007,.011),(.736,.186,.106,.006,.013),
                      (.791,.139,.095,.003,.008),(.822,.066,.060,0,0)],18)
    garment_bands(chest,hood,['indigo','team','indigo'])
    for s in (-1,1):
        shoulder_strap(chest,[(s*.110,-.068,.758),(s*.092,-.097,.713),
                              (s*.064,-.101,.631)],.009,'welt')
        chest.loft([(s*.106,-.038,.438,.030,.018),(s*.110,-.044,.449,.036,.024),
                    (s*.105,-.043,.503,.035,.024),(s*.105,-.042,.511,.030,.020)],'hide',7)
    keg=mesh.brush('Weapon')
    cy=-.178
    prof=[(.508,.070),(.518,.086),(.539,.095),(.584,.106),(.651,.108),(.703,.097),
          (.726,.091),(.740,.084),(.746,.077)]
    rings=[[(r*cos(a),cy+r*.92*sin(a),z) for a in [i*tau/18 for i in range(18)]]
           for z,r in prof]
    initial=len(mesh.faces)
    garment_bands(keg,rings,['stave','slate','stave','stave','stave','slate','stave','bronze'],True)
    mesh.face_materials[-1]='stave'
    for j in (0,2,3,4,6):
        for i in range(0,18,3):
            mesh.face_materials[initial+j*18+i]='pine'
    keg.loft([(0,cy,.741,.028,.027),(0,cy,.752,.021,.019)],'bronze',9)
    keg.rod((0,cy,.749),(.014,cy-.003,.793),.006,.004,'welt',6)
    keg.jewel((.014,cy-.003,.794),(.008,.008,.011),'ember')


def field_arms(mesh,kind):
    for side,s in (('R',-1),('L',1)):
        shoulder=Vector((s*.138,0,.784))
        grip=Vector(HANDS[kind][side])
        axis=(grip-shoulder).normalized()
        pole=Vector((s*.78,.42,-.40))
        pole=(pole-axis*pole.dot(axis)).normalized()
        length=(grip-shoulder).length
        upper_len,lower_len=.177,.164
        along=(length*length+upper_len**2-lower_len**2)/(2*length)
        elbow=shoulder+axis*along+pole*sqrt(max(0,upper_len**2-along**2))
        mesh.bone('Arm.'+side,shoulder,'Chest')
        mesh.bone('Fore.'+side,elbow,'Arm.'+side)
        arm,fore=mesh.brush('Arm.'+side),mesh.brush('Fore.'+side)
        sleeve={'king':'crimson','eagle_scout':'complexion','petard':'russet',
                'heavy_crossbowman':'crimson','hand_cannoneer':'quilt'}[kind]
        limb_rings(arm,shoulder,elbow,[(-.08,.037,.037),(.12,.049,.050),(.48,.046,.045),
                    (.82,.034,.035),(1.035,.030,.032)],sleeve,8,(True,False))
        if kind=='hand_cannoneer':
            # The blue cloth shows between the strips of the ochre slashed sleeve.
            dr=(elbow-shoulder).normalized()
            u=dr.cross(Vector((0,1,0))).normalized()
            v=dr.cross(u)
            for j in range(6):
                a=tau*j/6
                drape(arm,[[shoulder.lerp(elbow,t)+r*(u*cos(a+da)+v*sin(a+da))
                            for da in (-span,span)] for t,r,span in (
                                (.09,.047,.05),(.25,.051,.23),(.54,.045,.21),(.71,.040,.06))],'team')
        cuff='gilt' if kind in ('king','eagle_scout') else 'welt'
        limb_rings(fore,elbow,grip,[(-.04,.030,.033),(.19,.036,.038),(.53,.030,.033),
                    (.82,.020,.022),(.92,.018,.019)],sleeve if kind=='king' else 'warm_skin',8)
        limb_rings(fore,elbow,grip,[(.48,.032,.035),(.56,.031,.034),(.84,.024,.026)],
                   cuff,7)
        x,y,z=grip
        tag='boot' if kind=='petard' else 'complexion'
        fore.loft([(x,y,z-.022,.014,.017),(x+.002*s,y-.003,z-.011,.023,.021),
                   (x,y,z+.009,.023,.022),(x,y+.003,z+.022,.016,.016)],tag,8)
        fore.rod((x-s*.014,y,z+.011),(x-s*.021,y-.016,z-.004),.010,.007,tag,6)


def build_foot_unit(kind):
    mesh=UnitMesh(kind)
    pigments(mesh)
    for tag,(code,profile) in DYES.items():
        rgb=[int(code[i:i+2],16)/255 for i in (0,2,4)]
        linear=[c/12.92 if c<=.04045 else ((c+.055)/1.055)**2.4 for c in rgb]
        mesh.palette[tag]=make_pbr_material('M9B '+tag,(*linear,1))
    if kind=='eagle_scout':
        for tag in ('complexion','warm_skin'):
            mesh.palette[tag].node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value=(.48,.213,.098,1)
    mesh.bone('Root',(0,0,0))
    mesh.bone('Chest',(0,.005,.503),'Root')
    mesh.bone('Head',(0,0,.813),'Chest')
    if kind!='eagle_scout':
        mesh.bone('Weapon',HANDS[kind]['R'],'Chest')
    portrait(mesh,'monk' if kind=='king' else 'archer')
    for s,side in ((-1,'R'),(1,'L')):
        start=len(mesh.faces)
        legs(mesh,'villager',s,side)
        if kind=='eagle_scout':
            # Use the same leg proportions with an exposed calf and sandal straps.
            for i in range(start,len(mesh.faces)):
                if mesh.face_materials[i] in ('boot','moleskin'):
                    mesh.face_materials[i]='complexion'
            shin=mesh.brush('Shin.'+side)
            for y,z in ((-.045,.033),(.009,.066)):
                shin.rod((s*.079-.028,y+.010*s,z),(s*.079+.028,y-.010*s,z+.006),
                         .006,.006,'hide',5)
    chest=mesh.brush('Chest')
    chest.loft([(0,0,.783,.048,.045),(0,.003,.817,.047,.045),
                (0,.004,.852,.042,.042)],'warm_skin',9,OPEN)
    tag={'king':'crimson','eagle_scout':'complexion','petard':'russet',
         'heavy_crossbowman':'crimson','hand_cannoneer':'quilt'}[kind]
    bottom={'king':.226,'eagle_scout':.389}.get(kind,.402)
    torso=cloth_rings([(bottom,.148,.104,.004,.010),(bottom+.018,.146,.103,.003,.008),
                       (.505,.119,.085,.002,0),(.565,.098,.075,.002,0),
                       (.672,.122,.089,0,0),(.743,.144,.094,0,0),(.779,.140,.087,0,0),
                       (.809,.065,.049,0,0)],14)
    skirt='team' if kind=='eagle_scout' else tag
    garment_bands(chest,torso,['gilt' if kind in ('king','eagle_scout') else 'welt',skirt,skirt]+[tag]*4,True)
    chest.loft([(0,0,.554,.109,.083),(0,0,.579,.103,.079)],'welt',14,OPEN)
    chest.jewel((0,-.083,.566),(.018,.005,.014),'gold')
    field_arms(mesh,kind)
    emission={}
    if kind=='king':
        king_regalia(mesh)
    elif kind=='petard':
        emission['ember']=mesh.palette['ember']=make_pbr_material('MAT_FUSE_EMBER',(1,.23,.022,1),
            emission_color=(1,.14,.008,1),emission_strength=2.8)
        sapper_gear(mesh)
    else:
        specialist(mesh,kind)
    pivot=mesh.bones['Head'][0]
    lift=Quaternion((1,0,0),radians(-9))
    for idx in mesh.groups['Head']: mesh.vertices[idx]=pivot+lift@(mesh.vertices[idx]-pivot)
    scale=BODY_SCALE
    mesh.vertices=[v*scale for v in mesh.vertices]
    mesh.bones={key:(p*scale,parent) for key,(p,parent) in mesh.bones.items()}
    rig=mesh.assemble()
    obj=rig.children[0]
    surfaces=BASE_PROFILE|{k:v[1] for k,v in (COLORS|DYES).items()}|{'ember':'ember'}
    profiles=[surfaces[k] for k in mesh.face_materials]
    if emission:
        finish_pbr(obj,profiles,emissive_materials=emission)
    else:
        from gen_m9_core_military import finish_military_pbr
        finish_military_pbr(obj,profiles)
    from m9b_siege_helpers import satin_metal
    satin_metal(obj,profiles)
    mesh.palette['team'].node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value=(.032,.061,.204,1)
    tint=obj.data.color_attributes['Pigment']
    for loop in obj.data.loops:
        h=min(1.,max(0.,obj.data.vertices[loop.vertex_index].co.z/scale))
        r,g,b,a=tint.data[loop.index].color
        tint.data[loop.index].color=(r*(.76+.24*h),g*(.81+.19*h),b*(.86+.14*h),a)
    field_motion(rig,kind)


def field_motion(rig,kind):
    """Animate a shared prop and solve both elbows against its two moving grips."""
    animate_unit(rig,'field_unit',False)
    if kind=='eagle_scout':
        return
    bones=rig.pose.bones
    for name in ('idle','walk','death'):
        rig.animation_data.action=bpy.data.actions[name]
        # Sword, barrel and stocks are held against the torso during locomotion.
        # Delete the generic free arm swing from the shared gait.
        action=rig.animation_data.action
        bag=action.layers[0].strips[0].channelbag(rig.animation_data.action_slot)
        for curve in list(bag.fcurves):
            if any(f'["{joint}.' in curve.data_path for joint in ('Arm','Fore')):
                bag.fcurves.remove(curve)
    rig.animation_data.action=None
    for bone in bones:
        bone.matrix_basis=Matrix.Identity(4)
    bpy.data.actions.remove(bpy.data.actions['attack'])
    action=bpy.data.actions.new('attack')
    action.use_fake_user=True
    rig.animation_data.action=action
    prop=bones['Weapon']
    origin=bones['Root'].bone.head_local
    hands={s:origin+Vector(pos)*BODY_SCALE for s,pos in HANDS[kind].items()}
    if kind=='king':
        travel,angles=(.012,-.017,.083),(-54,9,7)
    elif kind=='petard':
        travel,angles=(0,-.022,.065),(-11,0,0)
    else:
        travel,angles=(.009,.029,.153),(0,-4,-44)
    for frame in range(1,32):
        # Gather, hold and release. The firearm adds a short separate recoil.
        phase=min(1,(frame-1)/12,max(0,(31-frame)/13))
        t=phase**2*(3-2*phase)
        kick=max(0,1-abs(frame-18)/3) if kind in ('heavy_crossbowman','hand_cannoneer') else 0
        rotation=(Quaternion((0,0,1),radians(angles[2]*t))@
                  Quaternion((0,1,0),radians(angles[1]*t))@
                  Quaternion((1,0,0),radians(angles[0]*t-5*kick)))
        offset=(Vector(travel)*t+Vector((0,.022*kick,.005*kick)))*BODY_SCALE
        prop.rotation_mode='QUATERNION'
        prop.rotation_quaternion=rotation
        prop.location=offset
        prop.keyframe_insert(data_path='rotation_quaternion',frame=frame,group='Weapon')
        prop.keyframe_insert(data_path='location',frame=frame,group='Weapon')
        for side in ('R','L'):
            arm,fore=bones['Arm.'+side],bones['Fore.'+side]
            shoulder,elbow=arm.bone.head_local,fore.bone.head_local
            upper,lower=elbow-shoulder,hands[side]-elbow
            target=hands['R']+offset+rotation@(hands[side]-hands['R'])
            aim=(target-shoulder).normalized()
            pole=(upper-aim*upper.dot(aim)).normalized()
            d=min((target-shoulder).length,upper.length+lower.length-.000001)
            along=(d*d+upper.length_squared-lower.length_squared)/(2*d)
            u=aim*along+pole*sqrt(max(0,upper.length_squared-along**2))
            q=upper.rotation_difference(u)
            for joint,rot in ((arm,q),(fore,q.inverted()@lower.rotation_difference(aim*d-u))):
                joint.rotation_mode='XYZ'
                joint.rotation_euler=rot.to_euler('XYZ',joint.rotation_euler)
                joint.keyframe_insert(data_path='rotation_euler',frame=frame,group=joint.name)
        for joint,angle in (('Head',-5*t),('Chest',(-5 if kind=='king' else 5)*t)):
            bones[joint].rotation_euler=(radians(angle),0,0)
            bones[joint].keyframe_insert(data_path='rotation_euler',frame=frame,group=joint)
    rig.animation_data.action=None
    for bone in bones:
        bone.matrix_basis=Matrix.Identity(4)
    bpy.context.scene.frame_set(1)


def export_asset(output, kind):
    reset_scene()
    if kind in SIEGE:
        from m9b_siege_helpers import build_siege
        build_siege(kind)
    elif kind in CARAVAN:
        build_caravan_unit(kind)
    else:
        build_foot_unit(kind)
    models = [o for o in bpy.context.scene.objects if o.type=='MESH']
    triangles = 0
    for obj in models:
        obj.data.calc_loop_triangles()
        triangles += len(obj.data.loop_triangles)
    if triangles > (3000 if kind in FOOT else 5800):
        raise ValueError(f'{kind}: {triangles} triangles exceeds the unit budget')
    export_glb(str(output/(kind+'.glb')),rigid_parts=kind not in CARAVAN,export_skins=True,
               export_animation_mode='ACTIONS',export_force_sampling=True,export_tangents=True,
               export_vertex_color='ACTIVE')


if __name__=='__main__':
    destination,only = generator_args()
    for name in selected_assets(FOOT+CARAVAN+SIEGE,only,key=str):
        export_asset(destination,name)
