"""M21 tactical figures, sculpted to the four orthographic m21_*_concept sheets."""
import sys
from pathlib import Path
from math import cos, sin, pi, tau
from tempfile import TemporaryDirectory
from unittest.mock import patch

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import bpy
from mathutils import Quaternion, Vector
import gen_m15_highcraft_infantry_w2 as foot
import gen_m15_highcraft_cavalry_w2 as mounted
import m15_cavalry_motion as horse_motion
import pbr_craft as pbr
from common_utils import export_glb, make_pbr_material, reset_scene
from generator_cli import generator_args, selected_assets
from hero_figures import drape, OPEN
from m15_humanoid_craft import bead, garment_uv, piping, refine, team_surface
from m15_humanoid_motion import ground_export as ground_infantry
from unit_mesh import UnitMesh


GRIPS = {
    'pavise_warden': ((-.166,-.066,.410),(.160,-.096,.507)),
    'field_pioneer': ((-.163,-.062,.415),(.161,-.072,.431)),
    'hospitaller_standard': ((-.157,-.049,.414),(.206,-.056,.581)),
}
RIDING = 'carbine_dragoon'
DYES = foot.PIGMENTS | {
    'madder': ('cloth', (.29,.046,.039)), 'russet': ('quilt', (.35,.109,.052)),
    'buckskin': ('leather', (.52,.32,.16)), 'cream': ('cloth', (.79,.68,.48)),
    'pewter': ('steel', (.25,.28,.30)), 'shade': ('cloth', (.010,.008,.008)),
}


def retint(mesh, start, colors):
    for i in range(start, len(mesh.faces)):
        pigment = mesh.face_materials[i]
        mesh.face_materials[i] = colors.get(pigment, pigment)


def block(b, center, width, depth, height, tag):
    x,y,z = center
    rim = [(-.43,-.50),(.43,-.50),(.50,-.39),(.50,.39),(.43,.50),
           (-.43,.50),(-.50,.39),(-.50,-.39)]
    b.sections([[(x+rx*width*k,y+ry*depth*k,z+h*height) for rx,ry in rim]
                for h,k in ((-.5,.94),(-.44,1),(.43,1),(.5,.94))],tag)


def strap(b, points, width, tag):
    drape(b,[[(x-width/2,y,z),(x+width/2,y,z)] for x,y,z in points],tag)


def pouch(b, x, y, z, width):
    block(b,(x,y,z),width,.039,.068,'leather')
    block(b,(x,y-.023,z+.012),width*.95,.010,.038,'darkleather')
    block(b,(x,y-.031,z+.002),.012,.006,.011,'brass')


def closed_sallet(m):
    h=m.brush('Head')
    # Stamped side halves meet in a high medial keel, leaving the temples unbrimmed.
    angles=foot.ring_angles(28)
    def skull(z,w,d,cy,keel,fall):
        return [(w*sin(a),cy-d*cos(a)-.006*max(0,cos(a))**8,
                 z+keel*(1-abs(sin(a)))-fall*max(0,-cos(a))**3) for a in angles]
    levels=((.918,.061,.072,.003,0,.043),(.927,.062,.074,.004,.002,.032),
            (.943,.057,.069,.004,.005,.019),(.956,.048,.063,.006,.012,.006),
            (.971,.035,.050,.008,.014,0),(.980,.017,.031,.009,.014,0),
            (.986,.002,.008,.007,.014,0))
    h.sections([skull(*r) for r in levels],'pewter',OPEN)
    piping(h,[(0,-.072,.922),(0,-.064,.948),(0,-.047,.971),
              (0,-.022,.989),(0,.008,.999),(0,.046,.978),(0,.065,.956)],.0026,'steel',6)
    # The visor edge shades its black ocular. The lower planes taper to a pointed chin.
    def visor(a,z,w,d,tip):
        ridge=max(0,cos(a))**7
        return (w*sin(a),-.001-d*cos(a)-ridge*tip,z-.005*abs(sin(a)))
    steps=[-1.74+3.48*j/24 for j in range(25)]
    def panel(bands,tag):
        drape(h,[[visor(a,*band) for a in steps] for band in bands],tag)
    panel([(.904,.058,.071,.010),(.928,.060,.071,.011)],'shade')
    panel([(.839,.022,.040,.006),(.852,.040,.058,.011),(.866,.053,.065,.017),
           (.890,.057,.067,.020),(.910,.058,.071,.012)],'pewter')
    panel([(.923,.061,.076,.014),(.931,.060,.074,.012),(.947,.056,.068,.010)],'pewter')
    piping(h,[visor(a,.923,.061,.076,.015) for a in steps],.0016,'steel',5)
    piping(h,[(0,-.046,.840),(0,-.068,.855),(0,-.087,.889),(0,-.083,.909)],.0018,'steel',5)
    for s in (-1,1):
        bead(h,(s*.059,-.011,.916),(.003,.004,.004),'brass',8)
    c=m.brush('Chest')
    for i in range(3):
        z=.784+.017*i
        w=.094-.014*i
        d=.074-.008*i
        c.sections([[(w*sin(a),.002-d*cos(a),z+t-.021*max(0,cos(a))**3)
                     for a in angles] for t in (0,.005,.022)],'pewter',OPEN)
        piping(c,[(w*sin(a),.002-d*cos(a),z-.021*max(0,cos(a))**3)
                  for a in steps],.0017,'steel',5)


def pavise(m, palms):
    k='halberdier'
    start=len(m.faces)
    foot.upper_armour(m,k,False,False)
    foot.waist_and_coat(m,k,False,False)
    retint(m,start,{'red':'team','steel':'pewter','silver':'steel','team':'leather'})
    closed_sallet(m)
    shield=m.brush('Hand.L')
    # A bowed, peaked plank shield in front of the wrist, turned out from the breast.
    def face(u,v,relief=0):
        half=.101+.019*v
        height=.263+v*(.510+.070*cos(pi*u/2))
        depth=-.025*(1-u*u)-relief
        return Vector((.191+half*u*.87-depth*.48,-.101+half*u*.48+depth*.87,height))
    for i in range(8):
        left=-1+i/4+.006
        right=left+.238
        outline=[face(left,0),face(right,0),face(right,1),face(left,1)]
        shield.plate(outline,(-.008,.016,0),'wood')
        drape(shield,[[face(x,v,.010) for x in (left,(left+right)/2,right)] for v in (0,.5,1)],'team')
    for u in (-.970,.970,0):
        drape(shield,[[face(u+d,v,.014+.006*(d==0)) for d in (-.030,0,.030)]
                      for v in (0,.24,.5,.75,1)],'brass')
    for v in (0,.974):
        drape(shield,[[face(i/12,y,.014) for i in range(-12,13)] for y in (v,v+.026)],'brass')
    for u in (-.97,.97):
        for j in range(10):
            bead(shield,face(u,.035+.104*j,.020),(.0032,.0032,.0032),'gold',7)
    badge=face(0,.60,.022)
    bead(shield,badge,(.035,.012,.035),'brass',20)
    for du,dv in ((-.54,0),(.54,0),(-.38,.068),(.38,.068),(0,.099)):
        piping(shield,[face(.57*du,.60+.57*dv,.027),face(du,.60+dv,.027)],.0027,'gold',5)
    weapon=m.brush('Hand.R')
    x,y,z=palms['R']
    weapon.rod((x,y,z+.042),(x,y,z-.193),.010,.008,'wood',12)
    for j in range(6):
        a=tau*j/6
        weapon.plate([(x+r*cos(a),y+r*sin(a),z+h) for r,h in
                      ((.007,-.149),(.020,-.166),(.030,-.191),(.016,-.214),(.005,-.218))],
                     (-.004*sin(a),.004*cos(a),0),'pewter')
    weapon.rod((x,y,z+.031),(x,y,z+.048),.013,.011,'brass',12)


def pioneer(m,palms):
    chest=m.brush('Chest')
    start=len(m.faces)
    foot.headwear(m,'heavy_crossbowman',False,False)
    foot.waist_and_coat(m,'heavy_crossbowman',False,False)
    retint(m,start,{'red':'russet','silver':'pewter'})
    arm=m.brush('Arm.L')
    for i in range(2):
        arm.loft([(.132+i*.006,0,.753-i*.018,.046,.051),(.132+i*.006,0,.765-i*.018,.050,.054),
                  (.129+i*.005,0,.784-i*.018,.041,.048),(.124,0,.803-i*.017,.021,.026)],'steel',20)
    strap(chest,[(-.074,-.047,.557),(-.056,-.063,.603),(-.030,-.071,.654),
                 (.014,-.074,.706),(.057,-.064,.755),(.090,-.040,.796)],.030,'team')
    for s,side in ((-1,'R'),(1,'L')):
        h=m.brush('Hem.'+side)
        drape(h,[[(s*(.004+j*.016)*(1+.30*v),-.066-.029*v+.020*(j/5)**2,
                   .553-.252*v+.007*(j/5)*v) for j in range(6)] for v in (0,.20,.52,.82,1)],'buckskin')
        pouch(chest,s*.079,-.051,.533,.043)
    block(chest,(0,.092,.647),.174,.088,.198,'darkleather')
    for j in range(5):
        block(chest,(0,.143,.565+.040*j),.182,.018,.037,'wood')
    for x in (-.042,.046):
        block(chest,(x,.155,.651),.014,.014,.202,'leather')
    for x in (-.054,-.030,-.006):
        block(chest,(x,.174,.751),.022,.023,.295,'wicker')
        chest.loft([(x,.174,.898,.015,.015),(x,.174,.926,.001,.001)],'wicker',4)
    for z in (.652,.852):
        block(chest,(-.030,.179,z),.077,.033,.013,'darkleather')
    block(chest,(.063,.159,.780),.022,.016,.341,'wicker')
    block(chest,(.029,.159,.951),.090,.016,.023,'wicker')
    for j in range(6):
        block(chest,(.059,.169,.800+.022*j),.009,.002,.002,'darkleather')
    chest.rod((-.088,.108,.772),(.094,.108,.772),.034,.034,'ochre',20)
    for x in (-.068,.065):
        chest.rod((x-.006,.108,.772),(x+.006,.108,.772),.035,.035,'leather',18)
    b=m.brush('Hand.R')
    x,y,z=palms['R']
    b.rod((x,y,z+.028),(x-.007,y-.011,z-.158),.010,.008,'wood',12)
    block(b,(x-.007,y-.011,z-.161),.101,.047,.061,'wood')
    for s in (-1,1):
        block(b,(x-.007+s*.042,y-.011,z-.161),.012,.049,.063,'brass')


def medic(m,palms):
    chest=m.brush('Chest')
    start=len(m.faces)
    foot.headwear(m,'skirmisher',False,False)
    retint(m,start,{'olive':'madder','ochre':'madder','linen':'shade','black':'shade'})
    # Cut the cream outer habit in two from hip to boot over an ochre lining.
    for s,side in ((-1,'R'),(1,'L')):
        hem=m.brush('Hem.'+side)
        for outer,tag in ((False,'ochre'),(True,'cream')):
            def skirt(a,v,outer=outer):
                fold=(.004+.003*outer)*cos(9*a+.7*v)*v
                return (s*(.084+.054*v+fold+.006*outer)*sin(a),
                        -(.067+.054*v+fold+.006*outer)*cos(a),
                        .580-v*(.438-.012*cos(5*a)) + (.038*(1+cos(a))*v if outer else 0))
            rows=[[skirt(.014+.29*v*outer+j*(pi-.040-.29*v*outer)/18,v) for j in range(19)]
                  for v in (0,.18,.34,.58,.78,1)]
            drape(hem,rows,tag)
            piping(hem,rows[-1],.002,'linen',5)
    for z,w,d in ((.565,.093,.070),(.574,.091,.068)):
        foot.armour_shell(chest,[(z-.006,w,d,0),(z+.006,w,d,0)],'darkleather')
    strap(chest,[(.112,-.078,.471),(.101,-.080,.520),(.078,-.075,.567),(.053,-.070,.618),(.013,-.080,.683),
                 (-.033,-.072,.744),(-.084,-.043,.793)],.019,'darkleather')
    # An unbuttoned saddle-leather valise rides outside the skirt; bandages project above its lip.
    block(chest,(.115,-.073,.434),.105,.064,.116,'leather')
    block(chest,(.115,-.109,.439),.111,.014,.077,'darkleather')
    block(chest,(.115,-.120,.436),.014,.007,.020,'brass')
    for x,y,r in ((.094,-.071,.021),(.133,-.073,.018)):
        chest.rod((x,y,.474),(x+.006,y-.009,.518),r,r,'cream',16)
        for j in range(3):
            chest.rod((x+.006,y-.009,.519+j*.001),(x+.006,y-.009,.520+j*.001),
                      r*(.85-.24*j),r*(.85-.24*j),'linen' if j%2==0 else 'cream',14)
    chest.loft([(-.083,-.050,.489,.013,.010),(-.083,-.050,.508,.015,.012),
                (-.083,-.050,.516,.008,.007),(-.083,-.050,.527,.007,.006)],'brass',12)
    rows=[]
    for v in (0,.16,.35,.56,.77,1):
        ring=[]
        for j in range(41):
            a=tau*j/40
            r=1+.028*cos(7*a+.6*v)*v
            ring.append(((.055+.125*v**.64)*sin(a)*r,-(.054+.058*v)*cos(a)*r,
                         .853-v*(.155-.056*sin(a)+.026*cos(3*a))))
        rows.append(ring)
    drape(chest,rows,'madder')
    piping(chest,rows[-1],.0025,'ochre',6)
    bead(chest,(-.037,-.077,.792),(.009,.004,.009),'brass',12)
    b=m.brush('Hand.L')
    x,y,_=palms['L']
    pole_start=len(m.vertices)
    b.rod((x,y,.038),(x,y,1.023),.006,.006,'wood',14)
    for z in (.046,.518,.640,1.010):
        b.rod((x,y,z-.008),(x,y,z+.008),.008,.008,'brass',14)
    b.rod((x-.061,y,.957),(x+.061,y,.957),.004,.004,'brass',12)
    loop=[(x+.019*cos(tau*j/28),y,1.024+.019*sin(tau*j/28)) for j in range(29)]
    piping(b,loop,.003,'brass',8)
    for s in (-1,1):
        def flag(u,v):
            return (x+s*(.008+.047*u+.004*v),y+.004*sin(2*pi*u+2*v)+.012*v,
                    .952-v*(.135+.015*abs(2*u-1)))
        drape(b,[[flag(u/8,v) for u in range(9)] for v in (0,.2,.45,.71,1)],'team')
        for u in (0,1):
            piping(b,[flag(u,v) for v in (0,.3,.65,1)],.0012,'cream',5)
        bead(b,flag(.5,.35),(.009,.003,.009),'brass',12)
    for v in m.vertices[pole_start:]:
        v.x+=.12*(v.z-palms['L'].z)


def march(rig,k,palms):
    if k!='hospitaller_standard':
        foot.animate_w2(rig,'shield_swordsman',palms)
        return
    # A lifted hand and gently raised pennons signal the medic's treatment.
    def bless(p,kind,rest):
        for frame,reach in ((1,0),(8,.35),(15,1),(21,.92),(28,.30),(33,0)):
            p.turn('Arm.R',frame,-62*reach,9*reach,-10*reach)
            p.turn('Fore.R',frame,-43*reach)
            p.turn('Arm.L',frame,-9*reach)
            p.turn('Head',frame,6*reach)
            p.turn('Chest',frame,4*reach)
    with patch.object(foot,'w2_attack',bless):
        foot.animate_w2(rig,'shield_swordsman',palms)


def infantry(k):
    m=UnitMesh(k)
    for tag,(profile,rgb) in DYES.items():
        m.palette[tag]=make_pbr_material('M21 '+tag,(*rgb,1),pbr.SURFACES[profile][2],pbr.SURFACES[profile][3])
    frame='shield_swordsman' if k=='pavise_warden' else 'skirmisher'
    palms={side:Vector(p) for side,p in zip(('R','L'),GRIPS[k])}
    with patch.dict(foot.GRIPS,{frame:palms}):
        foot.body(m,frame)
    if frame=='skirmisher':
        retint(m,0,{'quilt':'russet' if k=='field_pioneer' else 'cream','navy':'darkleather'})
    {'pavise_warden':pavise,'field_pioneer':pioneer,'hospitaller_standard':medic}[k](m,palms)
    rig=m.assemble()
    model=rig.children[0]
    profiles=refine(model,['team' if tag=='team' else DYES[tag][0] for tag in m.face_materials])
    with patch.object(pbr,'face_uv',garment_uv):
        pbr.finish_pbr(model,profiles,texture_size=1024)
    team_surface(model,profiles)
    root=rig.data.bones['Root'].head_local
    rig['m15_chin']=tuple(root+Vector((0,-.026,.840)))
    rig['m15_crown']=tuple(root+Vector((0,.004,.980)))
    march(rig,k,{side:p+root for side,p in palms.items()})
    return model


def riding_helmet(m,seat,width):
    hip,knee=(m.bones[x+'.L'][0] for x in ('Thigh','Shin'))
    ankle=Vector((width+.027,-.019,seat-.257))
    chin=seat+.258
    crown=chin+(chin-hip.z+(hip-knee).length+(knee-ankle).length+.028)/6.1
    # Helmet shelves frame a face of shadow. The crest is separate from skull height.
    head=m.brush('Head',chin)
    height=crown-chin
    for pigment,rows in (
        ('black',[(0,.25,.32),(.15,.35,.44),(.55,.39,.47),(.84,.31,.38),(.99,.02,.04)]),
        ('darkmetal',[(.015,.20,.34),(.10,.32,.45),(.28,.39,.51),(.54,.42,.53)]),
        ('pewter',[(.61,.43,.55),(.69,.45,.50),(.86,.37,.44),(.96,.21,.25),(1,.018,.023)])):
        head.loft([(0,.002,z*height,rx*height,ry*height) for z,rx,ry in rows],pigment,28)
    head.plate([(-.003,-.054,.67*height),(.003,-.054,.67*height),(.002,-.052,.22*height),
                (0,-.044,.07*height),(-.002,-.052,.22*height)],(0,.004,0),'gilt')
    m.bone('HorsehairCrest',(0,.002,crown),'Head')
    crest=m.brush('HorsehairCrest',crown)
    for j in range(11):
        dx=.0025*(j-5)
        profile=[(dx*.3,.002,0,.0028),(dx*.55,.012,.017,.0058),
                 (dx,.027,.029,.0064),(dx,.047,.033,.0062),
                 (dx*.8,.068,.018,.0048),(dx*.7,.075,-.008,.0009)]
        mounted.steppe.strand(crest,[(x,y,z,r,r*.81) for x,y,z,r in profile],
                              'ivory' if j%3 else 'flax',8)
    return (crown-hip.z+(hip-knee).length+(knee-ankle).length+.028)/height


def carbine(m,seat,hands):
    right,left=hands['R'],hands['L']
    center=(right+left)*.5
    m.bone('Weapon',center+Vector((0,0,seat)),'Chest')
    b=m.brush('Weapon',seat)
    axis=(left-right).normalized()
    for t0,t1,r0,r1,tag in ((-.108,-.045,.019,.015,'hide'),(-.045,.066,.015,.012,'wood'),
            (.066,.238,.012,.010,'wood'),(.235,.355,.010,.008,'pewter')):
        b.rod(right+axis*t0,right+axis*t1,r0,r1,tag,14)
    b.rod(right+axis*.041+Vector((0,0,.011)),right+axis*.353+Vector((0,0,.011)),
          .0075,.006,'darkmetal',12)
    for t in (-.097,.106,.215):
        b.rod(right+axis*t,right+axis*(t+.007),.017 if t<0 else .013,.017 if t<0 else .013,'gilt',12)
    for s,hand in hands.items():
        m.bone('Hand.'+s,hand+Vector((0,0,seat)),'Fore.'+s)


def mounted_volley(pose,palms):
    pivot=(palms['R']+palms['L'])*.5
    axis=(palms['L']-palms['R']).normalized()
    rotation=axis.rotation_difference(Vector((.30,-.94,.13)).normalized())
    for f,lift,kick in ((1,0,0),(7,.26,0),(14,.91,0),(18,1,0),(20,.98,1),(24,.90,.21),(32,0,0)):
        turn=Quaternion().slerp(rotation,lift*.74)
        turn=Quaternion((1,0,0),-.13*kick) @ turn
        delta=Vector((-.015*lift,.034*kick-.002*lift,.083*lift))
        pose.key('Weapon','rotation_euler',f,turn.to_euler())
        pose.key('Weapon','location',f,delta)
        for side,rest in palms.items():
            foot.w2_arm(pose,side,rest,pivot+delta+turn@(rest-pivot),turn,f)
        pose.turn('Chest',f,-5*lift-4*kick,0,-20*lift)
        pose.turn('Head',f,5*lift,0,15*lift)
        pose.turn('HorseHead',f,2*lift-4*kick,0,3*lift)


def cavalry():
    import gen_m9_civ_heroes as heroes
    from gen_m15_highcraft_cavalry import paint
    m=heroes.hero_mesh(RIDING)
    m.bone('Root',(0,0,0))
    seat,width,bit,seat_y=mounted.light_horse(m,'cavalry_archer')
    # Sculpt a cloth doublet over the saber-rider pose and a small enclosed visor.
    start=len(m.faces)
    with patch.object(heroes,'portrait',lambda *_:None):
        hands=heroes.seated_anatomy(m,RIDING,seat,width)
    retint(m,start,{'gilded_mail':'ochre','hide':'ochre','warm_skin':'hide'})
    for index in m.groups['Head']:
        point=m.vertices[index]
        point[:]=(point.x*.4,point.y*.4,seat+.290+(point.z-seat-.258)*.30)
    ratio=riding_helmet(m,seat,width)
    if not 6.8<=ratio<=7.4:
        raise ValueError(f'Rider anatomy out of range: {ratio:.3f} heads')
    print(f'[M21] rider straightened crown to sole = {ratio:.3f} heads',flush=True)
    mounted.riding_coat(m,RIDING,seat,width,'ochre','ochre')
    chest=m.brush('Chest',seat)
    strap(chest,[(-.063,-.048,.060),(-.041,-.065,.113),(-.001,-.074,.159),
                 (.052,-.058,.205),(.075,-.032,.226)],.020,'hide')
    for s in (-1,1):
        chest.plate([(0,-.043,.236),(s*.052,-.028,.224),(s*.029,-.064,.204)],(0,.003,0),'ivory')
        for i in range(3):
            bead(chest,(s*.013,-.073,.093+.027*i),(.0025,.002,.0025),'gilt',7)
        x=s*.143
        m.brush('Withers').fabric([[(x+s*.006*cos(t*pi),.20+u*.056,.714-.183*t+.011*abs(2*u-1)*t)
                                   for u in (0,.05,.5,.95,1)] for t in (0,.36,.72,1)],'team',s>0)
    carbine(m,seat,hands)
    weights=mounted.bridles(m,RIDING,bit,seat,seat_y,hands)
    rig=m.assemble()
    model=rig.children[0]
    root=rig.data.bones['Root'].head_local
    palms={side:p+root+Vector((0,0,seat)) for side,p in hands.items()}
    # The horse keeps its four distinct hoof contacts while the seated rider shoots and recovers.
    with patch.object(horse_motion,'strike',lambda pose,_:mounted_volley(pose,palms)):
        mounted.animate_w2(m,rig,model,RIDING,hands,seat,weights)
    paint(m,model,RIDING)
    return model


def build(directory,k):
    reset_scene()
    model=cavalry() if k==RIDING else infantry(k)
    model.data.calc_loop_triangles()
    count=len(model.data.loop_triangles)
    if not (16000 if k==RIDING else 9000)<=count<=(28000 if k==RIDING else 15000):
        raise ValueError(f'{k}: {count} tris outside model budget')
    path=directory/(k+'.glb')
    export_glb(str(path),export_animation_mode='ACTIONS',export_skins=True,export_force_sampling=True,
               export_tangents=True,export_vertex_color='ACTIVE',export_yup=True)
    (horse_motion.ground_export if k==RIDING else ground_infantry)(path,k)
    print(f'[M21] {k} {count:,} triangles',flush=True)
    if directory.name=='units' and directory.parent.name=='models':
        from gen_portraits import photograph_standalone
        icons=directory.parents[1]/'icons'
        icons.mkdir(exist_ok=True)
        with TemporaryDirectory() as temp:
            photograph_standalone(path,icons/(k+'.png'),Path(temp)/'exposure.png')


if __name__=='__main__':
    destination,only=generator_args()
    for unit in selected_assets((*GRIPS,RIDING),only,key=str):
        build(destination,unit)
