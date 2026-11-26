"""Five mounted miniatures with individually dressed mounts and articulated riders."""
from math import cos, pi, sin, tau
from pathlib import Path
import sys
sys.dont_write_bytecode = True

from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common_utils import export_glb, make_pbr_material, reset_scene
from gen_mounted_elites import (BOWS, KINDS, LANCES, PaintedMount, mantle, mounted_attack,
                                rider_head, saddlecloth, weapons)
from generator_cli import generator_args, selected_assets
from hero_figures import BASE_PROFILE, COLORS, OPEN, braid, face, pigments, sculpt_hand
from hero_figures_mount import barrel, cheek_detail, horse_head, leg
from infantry_costumes import feather
from mounted_paint import PIGMENTS, SADDLE
from pbr_craft import finish_pbr
from unit_motion import animate_unit


SURFACES = {
    'cloth':'surcoat white ivory red wine blue silk cloth', 'fur':'dun creamhorse camel horseface fur',
    'armour':'steel darkmetal', 'gold':'gold', 'bronze':'scale', 'hair':'mane flax black beard',
    'leather':'hoof leather', 'skin':'skin visage',
}
PROFILE = BASE_PROFILE | {k:v[1] for k,v in COLORS.items()} | {
    k:surface for surface,names in SURFACES.items() for k in names.split()}


def paint(mesh, kind):
    pigments(mesh)
    dyes = dict(PIGMENTS, cloth=SADDLE[kind])
    dyes['surcoat'] = {'templar_paladin':(213,201,173), 'cavalry_archer':(81,110,104),
                       'steppe_mangudai':(118,69,50), 'imperial_camel':(53,96,104),
                       'cataphract':(94,51,84)}[kind]
    for k,rgb in dyes.items():
        if k=='team':
            continue
        linear = [((v/255+.055)/1.055)**2.4 if v>10 else v/3294.6 for v in rgb]
        mesh.palette[k] = make_pbr_material('MAT_RIDER_'+k.upper(),(*linear,1))


def horse(mesh, kind):
    # A narrow field horse, compact dun steppe pony, and two larger warhorses.
    sx,sy,sz,coat = {
        'cavalry_archer':(.94,1.02,.99,'chestnut'), 'steppe_mangudai':(1,.96,.91,'dun'),
        'templar_paladin':(1.065,1.03,1.045,'chestnut'),
        'cataphract':(1.055,1.015,1.035,'creamhorse'),
    }[kind]
    mesh.bone('Withers',(0,0,.474),'Root')
    mesh.bone('HorseHead',(0,-.218,.571),'Withers')
    mesh.bone('Tail',(0,.32,.502),'Withers')
    body = mesh.brush('Withers')
    barrel(body)
    horse_head(mesh.brush('HorseHead'))
    for s in (-1,1):
        for station in ('Front','Hind'):
            leg(mesh,s,station)
        braid(body,[(s*.115,-.320,.663),(s*.146,-.247,.670),(s*.099,-.085,.790)],.005,'leather')
    if kind in LANCES:
        # The chamfron rides above the nasal bridge, leaving the eyes and nostrils open.
        head=mesh.brush('HorseHead')
        rows=[]
        for y,z,w,fall in [(-.345,.878,.049,.014),(-.371,.873,.068,.023),
                (-.400,.857,.065,.023),(-.427,.827,.047,.015),(-.462,.795,.045,.017),
                (-.499,.757,.037,.012),(-.537,.720,.029,.010),(-.552,.705,.014,.005)]:
            rows.append([(t*w,y,z-fall*abs(t)**1.4) for t in (-1,-.5,0,.5,1)])
        head.fabric(rows,'steel' if kind=='templar_paladin' else 'scale',flip=True)
        braid(head,[r[2] for r in rows],.0045,'gold')
        for i in (0,-1):
            braid(head,[r[i] for r in rows],.003,'gold')
        if kind=='templar_paladin':
            head.jewel((0,-.390,.866),(.015,.013,.012),'red')
        else:
            for i in (1,3,5):
                head.fabric([rows[i],[(x,y+.006,z+.004) for x,y,z in rows[i]]],'gold')
    tail=mesh.brush('Tail')
    tail.loft([(0,.322,.545,.031,.034),(0,.345,.529,.046,.048),
               (.005,.388,.454,.047,.052),(.018,.42,.357,.065,.059),
               (.030,.459,.269,.051,.052),(.028,.489,.213,.029,.033),
               (.011,.506,.191,.008,.012)],'mane',10)
    if kind=='steppe_mangudai':
        tail.loft([(.015,.407,.381,.057,.051),(.018,.412,.397,.053,.054)],'red',9,OPEN)
    else:
        for s in (-1,1):
            feather(tail,(s*.028,.399,.391),(s*.036+.015,.494,.207),.017,'ebony')
    for v in mesh.vertices:
        v.x*=sx
        v.y*=sy
        v.z*=sz
    for pivot,_ in mesh.bones.values():
        pivot.x*=sx
        pivot.y*=sy
        pivot.z*=sz
    mesh.face_materials = [coat if k=='chestnut' else k for k in mesh.face_materials]
    return .505*sz, .177*sx


def camel(mesh):
    mesh.bone('Withers',(0,0,.575),'Root')
    mesh.bone('HorseHead',(0,-.210,.655),'Withers')
    mesh.bone('Tail',(0,.360,.637),'Withers')
    body,head,tail=[mesh.brush(k) for k in ('Withers','HorseHead','Tail')]
    # One continuous high wither, deep belly, tucked loin and asymmetric hump.
    rings=[]
    for y,w,top,side,belly in [(-.368,.060,.704,.623,.538),(-.31,.127,.735,.618,.452),
            (-.237,.164,.769,.605,.391),(-.119,.175,.774,.599,.377),(-.014,.182,.796,.609,.381),
            (.075,.182,.882,.629,.401),(.132,.168,.960,.638,.430),(.186,.157,.981,.642,.459),
            (.239,.149,.931,.644,.466),(.294,.153,.818,.639,.458),(.362,.123,.748,.632,.509),
            (.395,.053,.697,.627,.550)]:
        row=[]
        for j in range(16):
            a=tau*j/16
            t=sin(a)
            upper=t**1.6 if t>0 else t
            row.append((w*cos(a)*(1-.19*max(0,t)),y,side+upper*((top-side) if t>0 else side-belly)))
        rings.append(row)
    body.sections(rings,'camel')
    neck=[(.567,-.307,.105,.111),(.630,-.314,.113,.127),(.692,-.345,.104,.137),
          (.774,-.394,.081,.111),(.843,-.433,.068,.086),(.945,-.449,.055,.072),
          (1.050,-.460,.053,.066),(1.112,-.483,.055,.065),(1.139,-.490,.057,.065)]
    head.loft([(0,y,z,w,d) for z,y,w,d in neck],'camel',12,OPEN)
    face_rings=[]
    for y,w,top,low in [(-.696,.039,1.099,1.067),(-.681,.059,1.126,1.055),
            (-.652,.066,1.135,1.057),(-.618,.060,1.139,1.070),(-.577,.062,1.167,1.079),
            (-.541,.076,1.190,1.071),(-.505,.080,1.195,1.068),(-.467,.069,1.184,1.081),
            (-.434,.034,1.155,1.110)]:
        face_rings.append([(w*cos(a),y,(top+low)/2+.5*(top-low)*sin(a)) for a in
                           (j*tau/12 for j in range(12))])
    head.sections(face_rings,'camel')
    for s in (-1,1):
        head.loft([(s*.052,-.458,1.160,.021,.024),(s*.069,-.451,1.185,.027,.028),
                   (s*.076,-.449,1.208,.020,.021),(s*.078,-.452,1.215,.009,.009)],'camel',8)
        head.jewel((s*.076,-.468,1.192),(.012,.007,.016),'beard')
        cheek_detail(head,s,.072,-.548,1.148,.017,.010,'eye')
        cheek_detail(head,s,.060,-.659,1.109,.017,.011,'nostril')
        braid(head,[(s*.006,-.697,1.087),(s*.024,-.692,1.075),(s*.050,-.673,1.078),
                    (s*.057,-.646,1.082)],.0025,'beard')
        braid(head,[(s*.061,-.491,1.159),(s*.076,-.537,1.123),(s*.061,-.633,1.091)],.007,'leather')
        head.jewel((s*.062,-.633,1.091),(.006,.012,.012),'gold')
        braid(head,[(s*.062,-.633,1.091),(s*.092,-.487,.948),(s*.156,-.28,.820)],.004,'leather')
        body.rod((s*.156,-.28,.820),(s*.15,-.108,.887),.004,.004,'leather',4,OPEN)
        for j in range(5):
            y=-.355-j*.019
            z=.686+j*.045
            feather(head,(s*.070,y-.027,z+.060),(s*.049,y-.081,z-.012),.015,'flax')
        for fore in (True,False):
            name=('Front' if fore else 'Hind')+('.R' if s<0 else '.L')
            y=-.237 if fore else .225
            knee=y+(-.012 if fore else .102)
            x=s*.125
            mesh.bone(name,(x,y,.575),'Withers')
            mesh.bone(name+'.lower',(x,knee,.295),name)
            thigh,shin=mesh.brush(name),mesh.brush(name+'.lower')
            thigh.loft([(x,knee,.267,.026,.032),(x,knee,.300,.037,.043),
                        (x,knee+.004,.340,.034,.040),(x,y+.012,.420,.042,.055),
                        (x,y,.500,.057,.092),(x,y,.594,.063,.097),(x,y+.022,.660,.047,.066)],
                       'camel',8,OPEN)
            ankle=y+.017+(s*.017 if fore else -s*.019)
            shin.loft([(x,ankle,.043,.028,.040),(x,ankle+.018,.073,.030,.039),
                       (x,ankle+.019,.112,.025,.030),(x,knee,.261,.024,.026),
                       (x,knee,.298,.036,.043),(x,knee,.312,.030,.037)],'camel',8,OPEN)
            for toe in (-1,1):
                xx=x+toe*.019
                shin.loft([(xx,ankle-.028,0,.025,.056),(xx,ankle-.027,.014,.027,.057),
                           (xx,ankle-.020,.036,.025,.049),(x+toe*.010,ankle,.054,.020,.028)],
                          'hoof',7,(True,False))
    tail.rod((0,.353,.65),(0,.424,.39),.020,.012,'camel',8)
    tail.loft([(0,.403,.266,.010,.012),(.006,.420,.303,.027,.027),
               (.005,.427,.351,.026,.023),(0,.423,.395,.013,.012)],'beard',8)
    return .593,.177


def scale_tile(b,x,y,z,s,half,height,metal):
    pts=[(x,y-half,z),(x,y+half,z),(x+s*.001,y+half*.91,z-height*.52),
         (x+s*.002,y,z-height),(x+s*.001,y-half*.91,z-height*.52),
         (x+s*.009,y,z-height*.46)]
    b.solid(pts,[(j,(j+1)%5,5) for j in range(5)],metal)


def harness(mesh,kind,z,width):
    b=mesh.brush('Withers')
    saddlecloth(b,kind,z,width)
    b.loft([(0,.002,z+.119,.135,.142),(0,-.004,z+.159,.122,.138),
            (0,-.006,z+.169,.095,.101)],'leather',10)
    for s in (-1,1):
        # Leather billets and bronze half-rings keep the blankets distinct from the fur.
        braid(b,[(s*.103,-.102,z+.16),(s*width,-.09,z+.065),(s*(width+.014),-.072,z-.047),
                 (s*.139,-.046,z-.129)],.009,'leather')
        if kind=='cataphract':
            for row in range(3):
                for i in range(10):
                    t=(i+.40*(row%2))/9.5
                    yy=-.248+.532*t
                    zz=z-.015-.044*row+.040*(2*t-1)**2
                    scale_tile(b,s*(width+.038-.018*abs(2*t-1)),yy,zz,s,.029,.057,
                               'gold' if (row+i)%5==0 else 'scale')
        elif kind=='templar_paladin':
            for yy in (-.194,.189):
                x=s*(width+.035)
                zz=z-.04
                for w,h in ((.011,.047),(.031,.010)):
                    b.plate([(x,yy-w,zz-h),(x,yy+w,zz-h),(x,yy+w,zz+h),(x,yy-w,zz+h)],
                            (.003,0,0),'red')
        elif kind=='imperial_camel':
            for j in range(6):
                t=(j+.5)/6
                y=-.224+.49*t
                zz=z-.13+.041*(2*t-1)**2
                x=s*(width+.041)
                for size,mat in ((.039,'gold'),(.025,'wine'),(.012,'ivory')):
                    b.plate([(x,y-size,zz),(x,y,zz+.76*size),(x,y+size,zz),(x,y,zz-.76*size)],
                            (.0018*s,0,0),mat)
                    x+=.002*s
                b.rod((x,y,zz-.050),(x,y,zz-.081),.004,.004,'flax',4,OPEN)
                b.loft([(x,y,zz-.107,.016,.016),(x,y,zz-.098,.019,.018),
                        (x,y,zz-.080,.007,.008)],'gold',6)
        else:
            for i in range(5):
                x=s*(width+.027)
                y=-.114+.072*i
                zz=z-.068+.017*(i%2)
                b.plate([(x,y-.028,zz),(x,y,zz+.024),(x,y+.028,zz),(x,y,zz-.021)],
                        (s*.003,0,0),'ivory' if i%2 else 'madder')
        for yy in (-.116,.119):
            b.rod((s*.085,yy,z+.174),(s*.127,yy,z+.143),.010,.008,'gold',6)


def regalia(mesh,kind,seat):
    head=mesh.brush('Head',seat)
    if kind in LANCES:
        rider_head(mesh,kind,seat)
        if kind=='templar_paladin':
            for s in (-1,1):
                # Six quills overlap around the wing knuckle. The vane ridges catch the rim light.
                for j in range(6):
                    f=j/5
                    feather(head,(s*(.080+.031*f),-.018,.464+.031*f),
                            (s*(.151+.048*f),-.011+.019*f,.490+.132*f),
                            .013,'quill' if j%2 else 'silver',(1,0,-s*.3))
                for j in range(4):
                    head.jewel((s*(.025+.015*j),-.097+.006*j,.372+.005*j),
                               (.004,.002,.005),'darkmetal')
        else:
            for i in range(8):
                f=i/7
                feather(head,(0,-.032+.142*f,.523-.017*f),(.005,.005+.159*f,.571-.047*f),
                        .020,'red' if i%2 else 'madder',(0,1,0))
        return
    # Adapt the hero face to the original mounted head pivot and lengthen the jaw.
    face(mesh.brush('Head',seat-.201),kind!='cavalry_archer')
    if kind=='imperial_camel':
        for i in range(4):
            rings=[]
            for dz,r in ((0,.95),(.008,1.035),(.020,.99)):
                rings.append([(r*(.103-.006*i)*cos(a)-.003*i,
                    .005+r*(.090-.005*i)*sin(a),.427+.018*i+dz+.015*cos(a-.75*i)) for a in
                    (tau*j/16 for j in range(16))])
            head.sections(rings,'ivory' if i%2 else 'quill',(False,i==3))
        head.jewel((0,-.091,.456),(.020,.010,.022),'gold')
        head.jewel((0,-.098,.456),(.011,.007,.013),'blue')
        feather(head,(.056,.043,.465),(.126,.132,.343),.036,'silk')
    elif kind=='steppe_mangudai':
        head.loft([(0,0,.423,.092,.079),(0,.004,.442,.106,.097),
                   (0,.007,.459,.106,.098),(0,.009,.472,.094,.083)],'fur',14)
        head.loft([(0,.007,.461,.103,.091),(0,.008,.478,.091,.080),
                   (0,.012,.505,.068,.061),(0,.017,.538,.036,.032),
                   (0,.023,.563,.013,.014)],'gold',14)
        for s in (-1,1):
            feather(head,(s*.076,.007,.461),(s*.080,.047,.359),.037,'scale',(0,1,0))
        feather(head,(0,.021,.555),(.014,.153,.498),.026,'madder',(0,1,0))
    else:
        head.loft([(0,-.001,.429,.093,.084),(0,.006,.447,.096,.088),
                   (0,.012,.469,.080,.079),(0,.016,.490,.058,.061),
                   (0,.021,.504,.026,.030)],'welt',12)
        head.loft([(0,0,.432,.097,.088),(0,.002,.445,.097,.090)],'madder',13,OPEN)
        for s in (-1,1):
            feather(head,(s*.074,.005,.438),(s*.084,.069,.337),.029,'beard',(0,1,0))
        feather(head,(.077,.005,.441),(.138,.121,.425),.028,'red',(0,1,0))


def rider(mesh,kind,seat):
    armored=kind in LANCES
    mesh.bone('Chest',(0,0,seat+.027),'Withers')
    mesh.bone('Head',(0,-.014,seat+.322),'Chest')
    b=mesh.brush('Chest',seat)
    b.loft([(0,.005,-.004,.133,.104),(0,.002,.063,.122,.097),(0,0,.131,.101,.084),
            (0,-.005,.184,.110,.087),(0,-.005,.25,.132,.097),
            (0,0,.285,.134,.088),(0,0,.310,.084,.065),(0,.002,.335,.056,.055)],
           'steel' if armored else 'surcoat',12)
    b.loft([(0,0,.122,.110,.088),(0,-.001,.141,.109,.089)],'welt',12,OPEN)
    b.jewel((0,-.090,.132),(.019,.009,.014),'gold')
    mantle(mesh,kind,seat)
    if kind in ('cataphract','steppe_mangudai'):
        for row in range(4):
            for j in range(8):
                a=-pi+.15+j*(pi-.30)/7
                x,y=(.115+.004*row)*cos(a),(.092+.003*row)*sin(a)-.004
                zz=.156+.032*row
                right=Vector((-sin(a)*.020,cos(a)*.020,0))
                center=Vector((x,y,zz))
                normal=Vector((cos(a),sin(a),0))
                pts=[center-right,center+right,center+right*.9+Vector((0,0,-.021)),
                     center+Vector((0,0,-.038)),center-right*.9+Vector((0,0,-.021)),center+normal*.008-Vector((0,0,.013))]
                b.solid(pts,[(j,(j+1)%5,5) for j in range(5)],'gold' if row==3 else 'scale')
    for s,label in ((-1,'R'),(1,'L')):
        hip=(s*.092,.01,.049)
        knee=(s*.178,-.075,-.080)
        ankle=(s*.190,-.008,-.208)
        mesh.bone('Thigh.'+label,(hip[0],hip[1],seat+hip[2]),'Withers')
        mesh.bone('Shin.'+label,(knee[0],knee[1],seat+knee[2]),'Thigh.'+label)
        thigh=mesh.brush('Thigh.'+label,seat)
        shin=mesh.brush('Shin.'+label,seat)
        thigh.rod(hip,knee,.061,.049,'steel' if armored else 'surcoat',8,OPEN)
        shin.loft([(ankle[0],-.044,-.223,.042,.073),(ankle[0],-.050,-.209,.046,.075),
                   (ankle[0],-.023,-.190,.043,.058),(ankle[0],-.012,-.154,.040,.044),
                   (knee[0],knee[1],-.084,.047,.048)],'darkmetal' if armored else 'leather',8,(True,False))
        braid(shin,[(ankle[0]-s*.036,-.052,-.208),(ankle[0],-.049,-.230),
                    (ankle[0]+s*.047,-.054,-.210),(ankle[0]+s*.037,-.047,-.156),
                    (ankle[0]+s*.012,-.047,-.143)],.005,'gold')
        shoulder=(s*.122,0,.273)
        elbow=(s*.163,-.005,.193)
        hand=(s*.173,-.129,.221 if s<0 else .188)
        if kind in BOWS:
            elbow=(.170,-.083,.240) if s>0 else (-.182,.033,.223)
            hand=(.197,-.204,.253) if s>0 else (.060,-.125,.262)
        mesh.bone('Arm.'+label,(shoulder[0],shoulder[1],seat+shoulder[2]),'Chest')
        mesh.bone('Fore.'+label,(elbow[0],elbow[1],seat+elbow[2]),'Arm.'+label)
        arm,fore=[mesh.brush(k+'.'+label,seat) for k in ('Arm','Fore')]
        arm.rod(shoulder,elbow,.057,.041,'steel' if armored else 'surcoat',8,OPEN)
        for j in range(2 if armored else 1):
            zz=.247+.022*j
            arm.loft([(s*(.136-.008*j),0,zz,.059,.063),(s*(.129-.007*j),0,zz+.016,.065,.068),
                      (s*.123,.002,zz+.040,.044,.047)],'gold' if kind=='cataphract' else 'steel' if armored else 'surcoat',8,OPEN)
        start,end=Vector(elbow),Vector(hand)
        fore.rod(start,end,.034,.022,'steel' if armored else 'skin',7,OPEN)
        fore.rod(start.lerp(end,.30),start.lerp(end,.81),.038,.026,'darkmetal' if armored else 'leather',7,OPEN)
        sculpt_hand(fore,hand,s,armored,True)
    regalia(mesh,kind,seat)


def field_gear(mesh,kind,seat):
    chest=mesh.brush('Chest',seat)
    if kind=='templar_paladin':
        b=mesh.brush('Fore.L',seat)
        def point(x,z,depth):
            return (.190+x,-.163+.46*x+depth,.197+z)
        shape=[(-.093,.099),(0,.126),(.094,.096),(.096,.020),(.064,-.069),
               (.012,-.136),(-.012,-.145),(-.072,-.079),(-.096,-.01)]
        rings=[[point(x*t,z*t,d) for x,z in shape] for t,d in ((.84,-.024),(.96,-.014),(1,-.009),(1,.004))]
        b.sections(rings[:2],'gold',OPEN)
        b.sections(rings[1:],'steel',OPEN)
        center=point(0,.001,-.043)
        b.solid([center]+rings[0],[(0,j+1,(j+1)%len(shape)+1) for j in range(len(shape))],'team')
        for w,h,zz in ((.012,.094,0),(.060,.012,.031)):
            b.plate([point(-w,zz-h,-.044),point(w,zz-h,-.044),point(w,zz+h,-.044),point(-w,zz+h,-.044)],(0,.004,0),'ivory')
    if kind in BOWS:
        # A hip case and spare fletching silhouette sit clear of the moving knees.
        x=.120 if kind=='steppe_mangudai' else -.124
        hip=Vector((x,.063,.027))
        top=Vector((x*1.38,.172,.189))
        chest.rod(hip,top,.032,.043,'leather',9)
        for t in (.1,.80,.95):
            chest.rod(hip.lerp(top,t),hip.lerp(top,t+.047),.036+.007*t,.036+.007*t,'gold',8,OPEN)
        for j in range(4):
            root=top+Vector(((j-1.5)*.013,0,-.01))
            tip=root+Vector((x*.15,.046+.004*j,.084+.012*(j%2)))
            chest.rod(root,tip,.003,.003,'bark',4,OPEN)
            feather(chest,tip-Vector((0,.018,.036)),tip+Vector((.002,.01,.009)),
                    .008,'quill' if j%2 else 'red')


def build(kind):
    reset_scene()
    mesh=PaintedMount(kind)
    paint(mesh,kind)
    mesh.bone('Root',(0,0,0))
    z,width=camel(mesh) if kind=='imperial_camel' else horse(mesh,kind)
    harness(mesh,kind,z,width)
    seat=z+.155
    rider(mesh,kind,seat)
    weapons(mesh,kind,seat)
    field_gear(mesh,kind,seat)
    rig=mesh.assemble()
    model=next(obj for obj in rig.children if obj.type=='MESH')
    finish_pbr(model,[PROFILE[k] for k in mesh.face_materials])
    mode='archer' if kind in BOWS else 'scout_cavalry' if kind in LANCES else 'knight'
    animate_unit(rig,mode,True)
    mounted_attack(rig,kind)
    return model


if __name__=='__main__':
    directory,only=generator_args()
    for name in selected_assets(KINDS,only,key=str):
        build(name)
        export_glb(str(directory/(name+'.glb')),rigid_parts=True,export_animation_mode='ACTIONS',
                   export_skins=True,export_force_sampling=False,export_tangents=True,export_vertex_color='ACTIVE')
