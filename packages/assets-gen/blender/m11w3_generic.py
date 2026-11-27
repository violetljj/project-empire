"""M11 Wave 3. Four military figures from their turnaround sheets, in the M9 bind pose."""
from math import cos, pi, sin
from pathlib import Path

import bpy
from mathutils import Vector

from common_utils import export_glb, reset_scene
from gen_m9_civ_heroes import PROFILES, hero_mesh, reins, seated_anatomy, skin_mount
from gen_m9_core_military import (GRIPS, finish_military_pbr, foot_arms, foot_blade,
                                  foot_head, foot_legs)
from hero_figures import OPEN, braid
from m9_cavalry_helpers import saddle_fit, warhorse
from unit_motion import Pose, animate_unit


def mantle(mesh, height, width, length, back, short=False):
    """Folded shoulder mantle opens at the clasp, sweeping down the back."""
    brush = mesh.brush('Chest')
    rows = []
    for t in (0, .18, .51, .94, 1):
        row = []
        for j in range(17):
            a = -.42*pi + 1.84*pi*j/16
            side = abs(cos(a))
            drop = .18 + .82*max(0, sin(a))**.75
            flute = .010*t*cos(8*a+.5)
            x = (width*(.38+.65*min(1,t/.45)) + flute)*cos(a)
            y = .005 + back*(.46+.54*min(1,t/.4))*sin(a) + t*.042*max(0,sin(a))
            z = height - t*(length*drop+.014*side) + t*.006*cos(5*a)
            row.append((x,y,z))
        rows.append(row)
    for i in range(4):
        brush.fabric(rows[i:i+2], 'gold' if i==3 else 'team', True)
    brush.jewel((width*.43,-back*.54,height-.024),(.014,.008,.014),'gold')
    if short:
        brush.jewel((width*.43,-back*.54-.006,height-.024),(.007,.003,.007),'darkmetal')


def tabard(mesh, kind):
    b = mesh.brush('Chest')
    archer = kind == 'royal_longbowman'
    sword = kind == 'shield_swordsman'
    shell = 'ivory' if archer else 'ringmail' if sword else 'steelblue'
    b.loft([(0,.002,.397,.081,.057),(0,.002,.438,.077,.054),(0,.003,.470,.079,.060),
            (0,-.002,.538,.104,.072),(0,.002,.589,.111,.069),(0,.004,.605,.096,.051),
            (0,.003,.622,.051,.041)],shell,12)
    b.loft([(0,0,.616,.036,.031),(0,0,.643,.030,.029),(0,0,.661,.027,.028)],'tan',9)
    # The full skirt has a front walking slit; each fold opens below the cinched waist.
    rows = []
    for t in (0,.30,.92,1):
        row = []
        for j in range(17):
            a=-pi/2+.12*t+(2*pi-.24*t)*j/16
            r=.006*t*cos(8*a)
            row.append(((.080+.035*t+r)*cos(a),.002+(.056+.028*t+r)*sin(a),
                        .437-(.182 if archer or sword else .141)*t+t*.006*cos(5*a)))
        rows.append(row)
    for i in range(3):
        b.fabric(rows[i:i+2],'ivory' if archer else 'gold' if i==2 else 'team' if sword else 'hide', True)
    # A gold-bordered tapering heraldic panel follows the figure from sternum to hem.
    for lo,hi,w1,w2,y1,y2 in ((.59,.463,.059,.046,-.071,-.063),
                              (.439,.296,.046,.048,-.057,-.080),
                              (.296,.258,.048,.008,-.080,-.083)):
        if sword and lo>.5:
            continue
        d=.005
        b.fabric([[(-w1,y1,lo),(-w1+d,y1-.002,lo),(w1-d,y1-.002,lo),(w1,y1,lo)],
                  [(-w2,y2,hi),(-w2+d,y2-.002,hi),(w2-d,y2-.002,hi),(w2,y2,hi)]], 'team')
        for s in (-1,1):
            b.fabric([[(s*w1,y1-.003,lo),(s*(w1-d),y1-.003,lo)],
                      [(s*w2,y2-.003,hi),(s*(w2-d),y2-.003,hi)]],'gold')
    b.loft([(0,.001,.437,.082,.058),(0,.001,.453,.081,.059)],'hide',12,OPEN)
    b.plate([(-.013,-.058,.437),(.013,-.058,.437),(.013,-.058,.453),(-.013,-.058,.453)],
            (0,.006,0),'gold')
    mantle(mesh,.635,.122,.32 if archer else .145 if sword else .105,.080,not archer)
    if not archer:
        for s,side in ((-1,'R'),(1,'L')):
            paul=mesh.brush('Arm.'+side)
            for j in range(3):
                z=.555+.021*j
                paul.loft([(s*(.117-.004*j),.003,z,.049-.002*j,.054-.002*j),
                           (s*(.115-.004*j),.004,z+.009,.051-.002*j,.054-.002*j),
                           (s*(.110-.004*j),.006,z+.034,.034,.036)],'pewter',8,(False,j==2))
    if sword:
        # Overlapping scale rows brighten alternately across the breast above the belt.
        for row in range(3):
            for i in range(7):
                x=(i-3+(.22 if row%2 else 0))*.021
                z=.496+row*.033; y=-.070+.026*(abs(x)/.071)**2
                b.plate([(x-.012,y,z+.018),(x+.012,y,z+.018),(x+.011,y-.003,z),
                         (x,y-.005,z-.013),(x-.011,y-.003,z)],(0,.004,0),
                        'pewter' if (i+row)%3 else 'steelblue')


def crest(b, at, ink='ivory'):
    """Interwoven wyvern, laid down as small ribbon strokes on the convex shield face."""
    paths = [[(-.12,-.69),(-.43,-.40),(-.38,-.15),(.20,.21),(.32,.42),(.16,.60)],
             [(.05,-.71),(.37,-.40),(.31,-.21),(-.20,.08),(-.24,.28),(.13,.54)],
             [(-.43,.05),(-.56,.30),(-.34,.51),(-.03,.59),(.17,.73),(.47,.68),(.57,.55),(.31,.57)],
             [(-.35,.38),(-.49,.52),(-.38,.69),(-.13,.59)],
             [(.09,.64),(.03,.82),(.20,.73)]]
    for path in paths:
        rows = []
        for i,(x,z) in enumerate(path):
            a=path[max(0,i-1)]; c=path[min(len(path)-1,i+1)]
            dx,dz=c[0]-a[0],c[1]-a[1]
            width=.051 if 0<i<len(path)-1 else .014
            norm=(dx*dx+dz*dz)**.5
            rows.append([at(x+s*width*dz/norm,z-s*width*dx/norm) for s in (-1,1)])
        b.fabric(rows,ink)


def kite_shield(mesh, grip):
    b=mesh.brush('Fore.L')
    origin=Vector(grip)+Vector((.032,-.046,.052))
    right=Vector((.89,.456,0)); normal=Vector((.456,-.89,0)); up=Vector((0,0,1))
    outline=[(0,-1),(-.56,-.40),(-.90,.28),(-1,.66),(-.90,.80),(-.43,.96),
             (0,1),(.44,.96),(.91,.80),(1,.66),(.9,.28),(.55,-.40)]
    def point(u,v,depth=0):
        return origin+right*(u*.123)+up*(v*.260)+normal*(.024*(1-abs(u))+depth)
    b.sections([[point(u,v,-.010) for u,v in outline],[point(u,v) for u,v in outline]],
               'pewter')
    for s in (-1,1):
        bounds=[(.00,-.92),(.28,-.44),(.80,.26),(.92,.64),(.82,.76),(.40,.89),(0,.93)]
        part=[point(s*u,v,.0022) for u,v in bounds]
        b.solid(part,[(0,i,i+1) for i in range(1,len(part)-1)],'team')
        for u,v in ((.42,-.43),(.78,.06),(.945,.64),(.67,.857),(.16,.966)):
            b.jewel(point(s*u,v,.003),(.004,.004,.004),'gilt')
    crest(b,lambda u,v:point(u,v,.006))
    for z in (-.64,.775):
        b.plate([point(u,z+v,.007) for u,v in ((0,-.07),(-.055,-.012),(-.13,0),
                  (-.055,.012),(0,.07),(.055,.012),(.13,0),(.055,-.012))],normal*.002,'gold')


def poleaxe(mesh,grip):
    b=mesh.brush('Fore.R')
    x,y,_=grip
    def p(u,z,d=0):
        return Vector((x+u*.90+d*.43,y+u*.43-d*.90,z))
    b.rod(p(0,.018),p(0,.950),.008,.008,'wood',8)
    for z,h,c in ((.018,.064,'iron'),(.35,.065,'welt'),(.57,.075,'welt'),(.79,.092,'darkmetal'),
                  (.875,.065,'steelblue')):
        b.rod(p(0,z),p(0,z+h),.010,.011,c,8)
    b.sections([[p(u,z,d) for u,d in ((-w,0),(0,t),(w,0),(0,-t))]
                for z,w,t in ((.918,.011,.008),(.960,.022,.008),(1.081,.001,.001))],'silver')
    # A crescent edge and swept rear hook are separate silhouettes either side of the socket.
    edge=[(-.022,.912),(-.054,.934),(-.091,.983),(-.099,.960),(-.122,.932),
          (-.137,.893),(-.136,.867),(-.127,.833),(-.109,.796),(-.088,.771),
          (-.088,.808),(-.073,.849),(-.049,.866),(-.011,.870)]
    hub=p(-.083,.885,.010)
    for i,(u,z) in enumerate(edge):
        v,w=edge[(i+1)%len(edge)]
        b.solid([p(u,z),p(v,w),hub,p(-.083,.885,-.009)],[(0,1,2),(1,0,3)],
                'silver' if 2<=i<=9 else 'pewter')
    hook=[(.002,.917),(.048,.923),(.078,.914),(.105,.881),(.096,.886),
          (.063,.901),(.044,.902),(.013,.882)]
    b.plate([p(u,z) for u,z in hook],(.003,-.006,0),'pewter')
    for z in (.850,.917):
        b.rod(p(0,z),p(0,z+.009),.015,.015,'gold',8)
    b.fabric([[p(.006,.842),p(.024,.839)],[p(.010,.798),p(.030,.794)],
              [p(.002,.754),p(.025,.765)]],'team')


def longbow(mesh, grips):
    hand=Vector(grips[1]); b=mesh.brush('Fore.L')
    # The stave sits obliquely across the shoulder. Its brace gap remains visible
    # in the three-quarter game camera even when the string is at rest.
    mesh.bone('Nock',hand+Vector((-.126,.034,0)),'Fore.L')
    nock=mesh.bones['Nock'][0]
    for s in (-1,1):
        points=[hand+Vector((.12*s*z-1.26*d,.34*d,s*z)) for z,d in
                ((0,0),(.086,.003),(.190,.013),(.320,.041),(.407,.075),(.447,.100))]
        for i,(a,c) in enumerate(zip(points,points[1:])):
            w=.012-.0015*i
            b.rod(a,c,w,w-.0015,'wood' if i else 'hide',8,OPEN)
        b.rod(points[-2].lerp(points[-1],.89),points[-1],.0058,.0035,'gilt',6)
        start=len(mesh.vertices)
        b.rod(points[-1],nock,.0023,.0023,'ivory',5,OPEN)
        dynamic=list(range(start+5,start+10))
        del mesh.groups['Fore.L'][-5:]
        mesh.groups.setdefault('Nock',[]).extend(dynamic)
    # Hide the shaft tips in a leather quiver, then space the fletching to read in silhouette.
    chest=mesh.brush('Chest')
    a=Vector((-.090,.081,.327)); c=Vector((.099,.105,.591))
    chest.rod(a,c,.027,.035,'hide',9)
    chest.rod(a.lerp(c,.91),c,.038,.037,'gold',9)
    axis=(c-a).normalized()
    for i in range(5):
        ang=i*2*pi/5
        start=c+Vector((.021*cos(ang),.017*sin(ang),0))
        tip=start+axis*(.07+.016*(i%3))
        chest.rod(start,tip,.0024,.0024,'buff',4)
        for s in (-1,1):
            chest.plate([tip,tip+Vector((s*.008,0,-.002)),tip-axis*.027+Vector((s*.006,0,0)),
                         tip-axis*.030],(0,.002,0),'ivory')
    crest(chest,lambda u,v:(u*.063,-.074,.527+v*.056),'gold')


def bow_draw(rig, grip):
    rig.animation_data.action=bpy.data.actions['attack']
    bones=rig.pose.bones
    wrist=bones['Fore.R']; fore=bones['Fore.L']; nock=bones['Nock']
    d=Vector(grip)+bones['Root'].bone.head_local
    wrist_grip=wrist.bone.matrix_local.inverted() @ d
    rest=nock.bone.head_local
    for frame in range(1,28):
        bpy.context.scene.frame_set(frame)
        t=min(1,max(0,(frame-1)/9),max(0,(15-frame)/3))
        palm=fore.bone.matrix_local @ fore.matrix.inverted() @ (wrist.matrix @ wrist_grip)
        nock.location=(palm-rest)*(t*t*(3-2*t))
        nock.keyframe_insert(data_path='location',frame=frame,group='Nock')
    Pose(rig).clear()
    bpy.context.scene.frame_set(1)


def hussar(mesh):
    back,w=warhorse(mesh,'scout_cavalry')
    coat={v for face,tag in zip(mesh.faces,mesh.face_materials) if tag=='sienna_coat' for v in face}
    start=len(mesh.faces)
    saddle_fit(mesh,'scout_cavalry',back,w)
    for i in range(start,len(mesh.faces)):
        dye=mesh.face_materials[i]
        if dye in ('madder','ochre'):
            mesh.face_materials[i]='team' if dye=='madder' else 'gold'
    seat=back+.035
    hands=seated_anatomy(mesh,'hussar_raider',seat,w)
    head=mesh.brush('Head',seat)
    head.loft([(0,.008,.336,.065,.068),(0,.009,.351,.073,.071),(0,.010,.375,.065,.061),
               (0,.013,.399,.044,.044),(0,.015,.417,.010,.012)],'pewter',12)
    head.loft([(0,.007,.335,.073,.073),(0,.007,.344,.074,.074)],'gold',12,OPEN)
    head.rod((0,-.066,.350),(0,-.071,.300),.005,.004,'pewter',5)
    chest=mesh.brush('Chest',seat)
    mantle(mesh,seat+.242,.118,.265,.077)
    # Trapezoid feather vanes use a creased ivory face, dark primary tip and raised rachis.
    for s in (-1,1):
        def rail(t):
            return Vector((s*(.052+.106*t+.030*sin(pi*t)),.079+.121*t+.040*t*t,
                           .065+.489*t))
        braid(chest,[rail(i/7) for i in range(8)],.009,'wood')
        for j in range(11):
            t=j/11; root=rail(t); size=.068+.063*sin(pi*t*.9)
            tip=root+Vector((s*size,.018+size*.30,.052+.056*t))
            outer=Vector((s*.022,.001,-.012)); mid=root.lerp(tip,.48)
            ridge=mid+Vector((0,-.012,0)); last=root.lerp(tip,.76)
            chest.solid([root,mid-outer,ridge,mid+outer,last-outer*.7,last+outer*.7],
                        [(0,1,2),(0,2,3),(1,4,2),(2,5,3),(2,4,5)],'ivory')
            chest.solid([last-outer*.7,last+outer*.7,tip,ridge],
                        [(0,2,3),(3,2,1)],'darkmetal' if j%3!=1 else 'smoke')
            chest.rod(root.lerp(tip,.08),root.lerp(tip,.72),.0033,.0018,'gold',4,OPEN)
        braid(chest,[rail(.99),rail(1)+Vector((s*.009,.006,.008))],.009,'gold')
    sword=mesh.brush('Fore.R',seat); h=hands['R']
    axis=Vector((-.39,-.24,.89)).normalized(); width=Vector((.92,0,.38))
    n=axis.cross(width).normalized()
    sword.rod(h-axis*.029,h+axis*.029,.008,.008,'welt',7)
    sword.jewel(h-axis*.036,(.012,.010,.011),'gold')
    guard=h+axis*.028
    sword.rod(guard-width*.031,guard+width*.031,.006,.005,'gold',7)
    rings=[]
    for t,r in ((0,.013),(.26,.012),(.56,.014),(.78,.015),(.93,.009),(1,.0006)):
        c=guard+axis*(.287*t)-width*(.075*t*t)
        rings.append([c+off for off in (width*r,n*.0035,-width*r,-n*.0035)])
    sword.sections(rings,'silver')
    weights=reins(mesh,'hussar_raider',back,seat,hands)
    return coat,weights


def build_figure(kind, outdir):
    reset_scene()
    mesh=hero_mesh(kind)
    mesh.bone('Root',(0,0,0))
    mount=kind=='hussar_raider'
    surfaces=PROFILES | {'ringmail':'mail','gambeson':'quilt'}
    mesh.palette['ringmail']=mesh.palette['steelblue']
    mesh.palette['gambeson']=mesh.palette['ochre']
    if mount:
        coat,weights=hussar(mesh)
    else:
        archer=kind=='royal_longbowman'
        style='militia' if kind=='shield_swordsman' else 'spearman'
        mesh.bone('Chest',(0,0,.382),'Root')
        mesh.bone('Head',(0,0,.642),'Chest')
        grips=GRIPS[style] if not archer else ((-.13,-.11,.49),(.192,-.142,.46))
        foot_legs(mesh,style)
        foot_arms(mesh,'militia' if kind=='shield_swordsman' else 'skirmisher' if archer else style,grips)
        foot_head(mesh,style)
        tabard(mesh,kind)
        if kind=='shield_swordsman':
            kite_shield(mesh,grips[1])
            foot_blade(mesh.brush('Fore.R'),grips[0])
        elif archer:
            longbow(mesh,grips)
        else:
            poleaxe(mesh,grips[0])
    rig=mesh.assemble()
    model=next(o for o in rig.children if o.type=='MESH')
    if mount:
        skin_mount(mesh,model,kind,coat,weights)
    finish_military_pbr(model,[surfaces[t] for t in mesh.face_materials])
    motion={'shield_swordsman':'militia','halberdier':'spearman','hussar_raider':'knight',
            'royal_longbowman':'archer'}
    animate_unit(rig,motion[kind],mount)
    if kind=='royal_longbowman':
        bow_draw(rig,grips[0])
    model.data.calc_loop_triangles()
    tris=len(model.data.loop_triangles)
    if tris>(6800 if mount else 3600):
        raise ValueError(f'{kind} exceeds triangle budget: {tris}')
    export_glb(str(Path(outdir)/(kind+'.glb')),export_yup=True,export_skins=True,
               export_animation_mode='ACTIONS',export_force_sampling=True,export_tangents=True,
               export_vertex_color='ACTIVE')
    print(f'[wave3-figure] {kind} {tris} triangles',flush=True)
