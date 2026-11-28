"""Build the seven infantry miniatures from their M15 orthographic design sheets."""
import sys
from math import cos, pi, sin, tau
from pathlib import Path
from unittest.mock import patch

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))

import bpy
from mathutils import Quaternion, Vector

import gen_m10_repeater as court
import gen_m9_civ_heroes as heroes
import gen_m9_core_military as army
import gen_m9_organic_core as organic
import m9_hero_helpers as wardrobe
from common_utils import export_glb, reset_scene
from generator_cli import generator_args, selected_assets
from hero_figures import drape
from m15_humanoid_craft import bead, finish, highcraft, piping
from m15_humanoid_motion import finish_motion, ground_export

IDS = ('villager', 'villager_female', 'militia', 'spearman', 'archer',
       'frost_berserker', 'repeater_crossbowman')
OPEN = (False, False)


def foot_armour(m,kind):
    b=m.brush('Chest')
    for sign,side in ((-1,'R'),(1,'L')):
        shoulder=m.brush('Arm.'+side)
        for layer in range(3):
            x=sign*(.104+.006*layer)
            z=.592-.014*layer
            rows=[]
            for dz,rx,ry in ((.020,.022,.025),(.012,.034,.043),(.002,.041,.046),(-.003,.039,.044)):
                rows.append((x,.002,z+dz,rx-.001*layer,ry-.001*layer))
            shoulder.loft(rows,'helmsteel',20,(True,False))
            shoulder.loft([(x,.002,z-.002,.040-.001*layer,.045-.001*layer),
                           (x,.002,z-.005,.039-.001*layer,.044-.001*layer)],
                          'pewter',20,OPEN)
        for j in range(2):
            bead(shoulder,(sign*(.120+.012*j),-.041,.577-.003*j),(.0031,.002,.0031),'gilt',8)
    if kind=='spearman':
        head=m.brush('Head')
        head.loft([(0,.001,.713,.060,.063),(0,.002,.720,.062,.066),
                   (0,.003,.743,.060,.065),(0,.005,.767,.050,.054),
                   (0,.005,.788,.035,.036),(0,.004,.807,.016,.018),
                   (0,.003,.821,.0025,.003)],'helmsteel',24,(False,True))
        head.loft([(0,.001,.712,.060,.064),(0,.002,.717,.063,.067),
                   (0,.002,.722,.062,.066)],'pewter',24,OPEN)
        head.plate([(-.009,-.064,.728),(0,-.070,.746),(.009,-.064,.728),
                    (.006,-.071,.685),(0,-.074,.678),(-.006,-.071,.685)],(0,.003,0),'helmsteel')
        for s in (-1,1):
            head.plate([(s*.056,-.018,.724),(s*.059,.019,.725),(s*.054,.027,.687),
                        (s*.048,-.003,.673),(s*.055,-.024,.692)],(s*.003,0,0),'helmsteel')
        mail=[]
        for w,d,z,dr in ((.040,.036,.652,.011),(.050,.046,.636,.015),(.085,.059,.617,.022),
                         (.105,.067,.610,.036),(.108,.068,.606,.042)):
            mail.append([(w*cos(a),.002+d*sin(a),z-dr*max(0,-sin(a))**1.7) for a in (i*tau/24 for i in range(24))])
        b.sections(mail,'ringmail',OPEN)
        # Hauberk belly peeks out between the dyed tabard and the pauldrons.
        b.loft([(0,.001,.423,.078,.056),(0,.006,.480,.089,.061),
                (0,.005,.540,.103,.065),(0,.003,.585,.112,.064),
                (0,.002,.605,.102,.056)],'ringmail',24,OPEN)
        for front in (-1,1):
            for s in (-1,1):
                rows=[[(s*(inner+(width-inner)*j/5),
                        front*(depth-.030*(j/5)**2)+.003,z+.005*(j/5)**2) for j in range(6)]
                      for z,inner,width,depth in ((.607,.001,.071,.057),(.548,.001,.080,.070),
                        (.426,.001,.066,.063),(.398,.002,.071,.066),(.321,.009,.097,.077),(.251,.016,.104,.086))]
                drape(b,rows,'team')
                piping(b,[row[-1] for row in rows],.0018,'ochre',6)
                piping(b,rows[-1],.0018,'ochre',6)
        return
    # Softly rolled brim under the raised central comb of the kettle helmet.
    helmet=m.brush('Head')
    helmet.loft([(0,.001,.722,.067,.071),(0,-.002,.717,.078,.077),
                 (0,-.002,.719,.080,.079),(0,.001,.728,.060,.065)],'helmsteel',24,OPEN)
    # Padded gambeson emerges below the short heraldic upper panels.
    b.loft([(0,.002,.421,.083,.058),(0,.003,.430,.083,.060),
            (0,.005,.463,.084,.060),(0,.007,.483,.087,.061)],'gambeson',24,OPEN)
    for i in range(4):
        bead(b,(-.026+.017*i,-.062,.415),(.0022,.002,.0022),'gilt',8)
    hand=Vector(army.GRIPS['militia'][0])
    axis=Vector((-.14,-.18,-.973)).normalized()
    across=Vector((1,-.20,-.105))
    across=(across-axis*across.dot(axis)).normalized()
    flat=axis.cross(across)
    guard=hand+axis*.035
    for s in (-1,1):
        # Dark inlaid channel flanked by polished lips follows the blade ridge.
        inner=[guard+axis*t+flat*(s*d)+across*x for t,d,x in
               ((.020,.0048,0),(.034,.0042,.0028),(.190,.0036,.0014),
                (.212,.0037,0),(.190,.0036,-.0014),(.034,.0042,-.0028))]
        m.brush('Fore.R').solid(inner,[(0,1,2,3,4,5)],'steelblue')


def fur_lock(brush, root, tip, width, outward, tag):
    """A swept teardrop with a raised spine; tips overlap the course below."""
    a, b, n = Vector(root), Vector(tip), Vector(outward).normalized()
    across = (b-a).cross(n).normalized()
    rings = []
    for t,w in ((0,.83),(.16,1),(.37,.87),(.64,.55),(.86,.26),(1,.012)):
        c = a.lerp(b,t) + n*(.004*sin(t*pi)) + across*(width*.38*t*t)
        rings.append([c + width*w*(across*cos(i*tau/8)+n*.16*sin(i*tau/8)) for i in range(8)])
    brush.sections(rings,tag,OPEN)
    # Forked guard hairs break each terminal contour. The fine light
    # ridges travel along the locks, in the same direction as the nap in the map.
    for strand in (-1,1):
        rows = []
        for t,w in ((.09,.065),(.38,.15),(.74,.11),(1.10,.008)):
            side = strand*(.50-.17*t)+.38*t*t+.08*sin(4*t+strand)
            p = a.lerp(b,t-.06*abs(strand))+across*(width*side)+n*(width*.16*(1-t)+.005*sin(pi*t)+.002)
            rows.append([p-across*w*width,p+n*(w*width*.44),p+across*w*width])
        brush.fabric(rows,tag,across.cross(b-a).dot(n)<0)


def pelt(mesh):
    mesh.bone('Cape',(0,.056,.638),'Chest')
    cape = mesh.brush('Cape')
    # The back view has six shingled courses. A bell-shaped lining holds the
    # silhouette together as the lower locks swing clear of the shins.
    def mantle(a,t):
        flare = sin(pi*min(1,t*1.8))
        w = .128+.019*flare+.019*t
        d = .078+.029*flare+.050*t
        fold = .007*cos(9*a+1.3*t)*t
        return Vector(((w+fold)*cos(a),.010+(d+fold)*sin(a),
                       .632-.478*t+.018*cos(4*a)*t*t+.022*t*abs(cos(a))))
    angles = [-.17+(pi+.34)*i/32 for i in range(33)]
    cape.fabric([[mantle(a,t) for a in angles] for t in (0,.18,.42,.70,.93,1)],'fur',True)
    for row in range(6):
        # Continuous underfur across each course, with a scalloped free edge.
        # Its contour overlaps the next course even at the deepest notch.
        band=[]
        for v in (0,.30,.63,.86,1):
            strip=[]
            for i in range(73):
                a=-.17+(pi+.34)*i/72
                wave=cos(11*a+row*2.6+.35*sin(4*a))
                t=row*.151+v*(.201+.034*wave)+.010*sin(4*a+row)
                normal=Vector((cos(a),sin(a),0))
                strip.append(mantle(a,t)+normal*(.001+.008*v+.002*wave*v))
            band.append(strip)
        cape.fabric(band,'fur' if row<2 or row%2 else 'smoke',True)
    chest = mesh.brush('Chest')
    for tier in range(2):
        for j in range(22):
            a=-1.24+(pi+2.48)*(j+.25*tier)/21.3
            n=Vector((cos(a),sin(a),0))
            root=((.061+.039*tier)*n.x,.005+(.042+.018*tier)*n.y,.660-.018*tier)
            tip=((.133+.018*tier)*n.x,.008+(.084+.013*tier)*n.y,.612-.028*tier-.011*cos(5*a))
            fur_lock(chest,root,tip,.019,n,'fur' if (j+tier)%4 else 'smoke')
    for s in (-1,1):
        # Parted ermine lapels taper to the belt, leaving the blue central
        # embroidery visible; the wolf faces sit just below the collarbones.
        for j in range(5):
            for k in (-1,0,1):
                x = s*(.090-.003*j+.011*k)
                y = -.063-.005*j-.0015*k
                z = .635-.036*j-.005*abs(k)
                fur_lock(chest,(x,y,z),(x-s*.009,y-.008,z-.064+.009*k),
                         .015-.0012*j,(s*.25,-1,0),'fur' if (j+k)%3 else 'smoke')
        x = s*.089
        bead(chest,(x,-.079,.614),(.031,.022,.033),'fur',14)
        bead(chest,(x,-.097,.599),(.021,.017,.020),'fur',14)
        bead(chest,(x,-.111,.591),(.009,.005,.006),'ebony',10)
        for k in (-1,1):
            chest.plate([(x+k*.009,-.077,.634),(x+k*.028,-.077,.628),
                         (x+k*.030,-.067,.654)],(0,.006,0),'smoke')
            bead(chest,(x+k*.018,-.097,.619),(.0035,.0025,.003),'ebony',8)


def mask_buckle(chest, wolf):
    """Sculpt a muzzle, cheek planes and brows out from a repoussé belt boss."""
    cx, cy, z = 0,-.077,.457
    tint = 'bronze' if wolf else 'gold'
    court.lobed_disk(chest,(cx,cy+.006,z),(0,-1,0),.027,
                     [(1,0,''),(.94,.003,'gilt'),(.82,.004,'pitch'),(.74,.006,tint)],24)
    bead(chest,(0,cy-.006,z+.001),(.016,.008,.018),tint)
    for s in (-1,1):
        chest.plate([(s*.004,cy-.007,z+.012),(s*.021,cy-.005,z+.022),
                     (s*.016,cy-.006,z+.001)],(0,.004,0),tint)
        piping(chest,[(s*.002,cy-.015,z+.006),(s*.009,cy-.015,z+.010),
                      (s*.016,cy-.012,z+.008)],.0018,'gilt',6)
        bead(chest,(s*.008,cy-.015,z+.004),(.003,.0015,.002),'pitch',8)
    bead(chest,(0,cy-.014,z-.005),(.008,.006,.010),tint,12)
    bead(chest,(0,cy-.019,z-.006),(.006,.003,.004),'pitch',12)


def flush_stud(brush, center, normal, radius):
    """Peened stud heads need just the exposed dome above the armour face."""
    n = Vector(normal).normalized()
    u = Vector((0,0,1))
    v = n.cross(u)
    points = [center+radius*(w*(cos(i*tau/8)*u+sin(i*tau/8)*v)+h*n)
              for w,h in ((1,0),(.78,.43)) for i in range(8)]
    points.append(center+n*(radius*.68))
    faces = [(i,(i+1)%8,8+(i+1)%8,8+i) for i in range(8)]
    faces += [(8+i,8+(i+1)%8,16) for i in range(8)]
    brush.solid(points,faces,'gold')


def nordic_regalia(mesh):
    pelt(mesh)
    head, chest = mesh.brush('Head'), mesh.brush('Chest')
    for i in range(13):
        a=-.23+(pi+.46)*i/12
        n=Vector((cos(a),sin(a),0))
        fur_lock(head,(.056*n.x,.004+.063*n.y,.753),
                 (.053*n.x,.009+.057*n.y,.677+.012*cos(3*a)),.014,n,'beard')
    # Pierced spectacle mask: a genuine aperture around each sculpted eye.
    for s in (-1,1):
        loops = []
        for w,h,recess in ((.026,.015,0),(.026,.015,-.002),(.021,.010,-.003),(.019,.009,0)):
            loops.append([(s*(.026+w*cos(a)), -.062+.013*cos(a)+recess,
                           .736+h*sin(a)+.001*cos(a)) for a in (tau*j/24 for j in range(24))])
        head.sections(loops,'steelblue',OPEN)
        for j in (2,7,11,17):
            a=tau*j/24
            bead(head,(s*(.026+.024*cos(a)),-.065+.013*cos(a),.736+.013*sin(a)),
                 (.0018,.0012,.0018),'bronze',8)
        # Woven three-strand beard, cinched with chased bronze rings.
        for k in range(3):
            path=[]
            for i in range(17):
                t=i/16
                a=t*2.5*tau+k*tau/3
                path.append((s*(.022+.004*cos(a)),-.068-.004*sin(a),.687-.090*t))
            piping(head,path,.0035,'beard' if k==1 else 'chestnut',6)
        for z in (.605,.625):
            head.loft([(s*.022,-.068,z,.008,.008),(s*.022,-.068,z+.005,.0085,.0085)],'bronze',12,OPEN)
    # The helmet's forged crossband reads from the rear as well as the face.
    for a in (-pi/2,0,pi/2,pi):
        line=[(w*cos(a),.005+d*sin(a),z) for z,w,d in
              ((.752,.064,.065),(.773,.060,.061),(.793,.041,.045),(.807,.014,.018),(.811,.003,.004))]
        piping(head,line,.0035,'steelblue',8)
        for p in line[:3]: bead(head,p,(.0026,.0026,.0026),'bronze',8)
    # Crossed leather baldrics and paired knotwork visible between the lapels.
    for s in (-1,1):
        row=[(s*(.063-.12*i/12),-.072-.009*sin(pi*i/12),.614-.130*i/12) for i in range(13)]
        chest.fabric([[(x-.006,y,z) for x,y,z in row],[(x+.006,y,z) for x,y,z in row]],'welt',True)
        for phase in (0,pi):
            braid=[(s*.020+.004*sin(tau*i/10+phase),-.089+.009*(i/32),.255+.175*i/32) for i in range(33)]
            piping(chest,braid,.0014,'gilt',5)
    mask_buckle(chest, True)
    for (s,side,grip) in zip((-1,1),('R','L'),wardrobe.FOOT_GRIPS['frost_berserker']):
        hand=mesh.brush('Fore.'+side)
        up=Vector((s*.25,-.17,1 if s<0 else -.97)).normalized()
        axis=Vector((s,0,0)); axis=(axis-up*axis.dot(up)).normalized()
        normal=axis.cross(up).normalized()
        root=Vector(grip)+up*(.168 if s<0 else .145)
        for face in (-1,1):
            for track in (-1,1):
                path=[]
                for j in range(21):
                    t=j/20
                    x=.020+.064*t
                    z=.006+.044*t*t+.005*sin(2*tau*t+track*pi/2)
                    path.append(root+axis*x+up*z+normal*(face*.0078))
                piping(hand,path,.0012,'gilt',5)
        for t in (-.043,-.031,.036,.047,.090):
            mid=Vector(grip)+up*t
            hand.rod(mid,mid+up*.003,.0115,.0115,'bronze',12,OPEN)


def imperial_regalia(mesh):
    chest = mesh.brush('Chest')
    # Silk shoulder cape with a cut centre opening, gilt double-binding and
    # phoenix-feather embroidery. The open front reveals both mirror roundels.
    def collar(a,t):
        fl = .003*cos(12*a)*t
        return Vector(((.046+.101*t+fl)*cos(a),.003+(.041+.046*t+fl)*sin(a),
                       .654-.047*t-.010*t*abs(cos(a))+.006*t*cos(2*a)))
    for s in (-1,1):
        angles=[-pi/2+s*(.09+(pi-.09)*i/28) for i in range(29)]
        rows=[[collar(a,t) for a in angles] for t in (0,.18,.51,.82,.88,.94,1)]
        for r,(lo,hi) in enumerate(zip(rows,rows[1:])):
            chest.fabric([lo,hi],('madder','red','madder','gilt','madder','gold')[r],s>0)
        for a in angles[3:24:6]:
            for k in range(3):
                cs=[collar(a+s*.10*t,.36+.18*k+.13*t)+Vector((0,0,.0017)) for t in (0,.33,.67,1)]
                piping(chest,cs,.0015,'gilt',5)
        # Articulated skirt panels are fixed to their own thigh, following its
        # stride. Domed copper studs sit on the raised edge of each steel lame.
        thigh=mesh.brush('Thigh.'+('L' if s>0 else 'R'))
        for row in range(4):
            t=row/3
            z=.421-.034*row
            def point(a,dz,relief):
                return Vector((s*(.009+(.087+.028*t+relief)*cos(a)),
                               .004+(.085+.021*t+relief)*sin(a),z+dz+.006*cos(a*2)))
            for j in range(11):
                a=-1.32+j*.244
                skirt=[point(a-.116,.026,0),point(a+.116,.026,0),point(a+.115,-.004,.003),
                       point(a+.06,-.008,.0045),point(a-.106,-.005,.0035)]
                thigh.plate(skirt,(s*.0015*cos(a),.0015*sin(a),0),
                            'steelblue' if (row+j)%4==0 else 'darkmetal')
                rivet=point(a,.015,.004)
                flush_stud(thigh,rivet,(s*cos(a),sin(a),0),.0025)
        # A strip of crimson brocade down the sides, bordered by the livery.
        ang=[-.93,-.55,-.18,.18,.55,.93]
        for r in range(3):
            rows=[]
            for z,w,d in ((.202+r*.026,.149-r*.005,.112-r*.004),(.228+r*.026,.144-r*.005,.108-r*.004)):
                rows.append([(s*(.009+w*cos(a)),.004+d*sin(a),z+.004*cos(a*4)) for a in ang])
            thigh.fabric(rows,'gilt' if r==0 else 'madder',s<0)
    mask_buckle(chest, False)
    # Raised magazine with vermilion cheeks and a chased brass lid. Keep the
    # original stock and both grip sockets in their precise animated locations.
    hand, front = map(Vector,wardrobe.FOOT_GRIPS[court.ID])
    along = (front-hand).normalized()
    lateral = along.cross(Vector((0,0,1))).normalized()
    vertical = lateral.cross(along).normalized()
    launcher = mesh.brush('Fore.R')
    def cover(t,y,z): return hand+along*t+lateral*y+vertical*z
    rings = [[cover(t,y,z) for t,y in ((.036,-w),(.082,-w),(.086,-w*.65),(.086,w*.65),
                                        (.082,w),(.036,w),(.032,w*.65),(.032,-w*.65))]
             for z,w in ((.054,.023),(.06,.026),(.091,.020),(.095,.023))]
    launcher.sections(rings,'madder')
    launcher.sections([rings[-1],[p+vertical*.003 for p in rings[-1]]],'gilt')
    # Separate flowing carmine hank. Dark inner fibres give the crest depth.
    crest = mesh.brush('Crest')
    for i in range(11):
        s=(i-5)/5
        stations=[(0,.008,.809,.005),(.002,.012,.844,.009),(.005,.036,.883,.011),
                  (.006,.064,.894,.013),(.003,.092,.872,.013),(.002,.107,.830,.012),
                  (0,.121,.782,.009),(.004,.135,.741+.012*cos(i),.0015)]
        rings=[(x+s*r*1.45,y+.007*sin(i*1.7),z-abs(s)*.006,r*.60,r*.87) for x,y,z,r in stations]
        crest.loft(rings,('madder','red','plume','red')[i%4],12,OPEN)


def imperial_guard():
    kind=court.ID
    mesh=heroes.hero_mesh(kind)
    mesh.bone('Root',(0,0,0))
    mesh.bone('Chest',(0,.004,.391),'Root')
    mesh.bone('Head',(0,0,.650),'Chest')
    army.foot_legs(mesh,'spearman')
    wardrobe.foot_arms(mesh,kind)
    wardrobe.foot_portrait(mesh,kind)
    court.court_coat(mesh)
    court.armour(mesh)
    court.headdress(mesh.brush('Head'))
    court.quiver(mesh.brush('Chest'))
    court.repeater(mesh)
    imperial_regalia(mesh)
    return mesh


def face_wrap(brush, rows, tags, start=-1.6, end=1.6):
    """Wrap continuous courses of armour or cloth around the cheekbones."""
    angles = [start+(end-start)*i/20 for i in range(21)]
    rings = [[(w*sin(a),-d*cos(a),z+lift*sin(a)**2) for a in angles] for z,w,d,lift in rows]
    base = len(brush.mesh.faces)
    vertex = len(brush.mesh.vertices)
    faces = [(j*21+i,j*21+i+1,(j+1)*21+i+1,(j+1)*21+i)
             for j in range(len(rows)-1) for i in range(20)]
    brush.solid([p for ring in rings for p in ring],faces,tags[0])
    for i,face in enumerate(faces):
        idx=base+i
        brush.mesh.face_materials[idx]=tags[i//20]
        brush.mesh.faces[idx]=tuple(vertex+j for j in face)


def dress_faces(mesh,kind):
    head=mesh.brush('Head')
    first=len(mesh.vertices)
    if kind.startswith('villager') or kind=='archer':
        # Delete the opaque sclera/iris polygons; keep original vertex indices for the kirtle skin.
        visible=[(f,m) for f,m in zip(mesh.faces,mesh.face_materials) if m not in ('eye','iris')]
        mesh.faces,mesh.face_materials=map(list,zip(*visible))
        if kind=='archer':
            face_wrap(head,[(.820,.047,.049,.018),(.851,.069,.080,.018),(.866,.072,.083,.011),
                            (.875,.069,.079,.008),(.889,.074,.096,-.001),(.906,.069,.093,-.018)],
                      ['fern','moss','fern','moss','fern'])
            face_wrap(head,[(.937,.073,.103,-.024),(.950,.079,.102,-.027),(.970,.072,.087,-.035)],
                      ['moleskin','fern'])
        else:
            for s in (-1,1):
                # A flesh-coloured upper lid and fine crease sit flush in the orbital hollow.
                path=[(s*x,-.070+.24*(x-.019),z) for x,z in
                      ((.014,.916),(.021,.919),(.030,.920),(.039,.919),(.047,.916))]
                piping(head,path,.0026,'warm_skin',10)
                piping(head,[(x,y-.0013,z-.0018) for x,y,z in path],.0008,'beard_brown',8)
        pivot=Vector((0,0,.813))
        lift=Quaternion((1,0,0),-pi/18)
        for i in range(first,len(mesh.vertices)):
            mesh.vertices[i]=organic.BODY_SCALE*(pivot+lift@(mesh.vertices[i]-pivot))
        return
    western=kind in ('militia','spearman')
    eye=.714 if western else .736
    face_wrap(head,[(eye-.005,.055,.065,0),(eye+.005,.057,.069,.002),
                    (eye+.010,.059,.072,.003)],['ink','iron'])
    if kind=='militia' or kind==court.ID:
        # A visor with a narrow vision slit and a swept cheek line. The imperial guard's jaw is lacquer and gold.
        tags=['steelblue','helmsteel','pewter'] if western else ['darkmetal','pitch','gilt']
        face_wrap(head,[(eye-.062,.035,.047,.026),(eye-.044,.053,.076,.017),
                        (eye-.010,.057,.079,.003),(eye-.008,.057,.078,.003)],tags)
    else:
        metal='helmsteel' if western else 'steelblue'
        for a,b in ((-1.64,-.50),(.50,1.64)):
            face_wrap(head,[(eye-.056,.043,.060,.012),(eye-.043,.056,.069,.014),
                            (eye-.008,.060,.073,.002)],['ringmail' if western else 'pitch',metal],a,b)


def cap_helmet(mesh,kind,chin,crown):
    if kind not in ('spearman',court.ID):
        return
    # Form the bowl over the fitted forehead, with enough depth at the occiput.
    # The crest, nasal bar and cheek plates already follow their own bind points.
    imperial=kind==court.ID
    height=crown.z-chin.z
    cy=mesh.bones['Head'][0].y+.005
    head=mesh.brush('Head')
    steel='steelblue' if imperial else 'helmsteel'
    rim='gilt' if imperial else 'pewter'
    courses=[(.55,.047,.052),(.57,.048,.053),(.60,.047,.052),(.74,.045,.049),
             (.85,.040,.044),(.94,.032,.035),(1.,.020,.021),(1.035,.005,.006)]
    rows=[(0,cy,chin.z+height*f,w,d) for f,w,d in courses]
    head.loft(rows,steel,28,(False,True))
    head.loft([(x,y,z,w+.0009,d+.0009) for x,y,z,w,d in rows[:2]],rim,28,OPEN)
    for a in (0,pi/2,pi,3*pi/2):
        path=[(w*cos(a),cy+d*sin(a),z) for _,_,z,w,d in rows[1:]]
        piping(head,path,.0011,rim,6)


def build(outdir, kind):
    reset_scene()
    with highcraft(kind,foot_armour,dress_faces,cap_helmet):
        if kind in ('villager','villager_female','archer'):
            organic.build_person(kind)
        elif kind in ('militia','spearman'):
            army.build_foot(kind)
        else:
            if kind == court.ID:
                mesh = imperial_guard()
            else:
                with patch.object(wardrobe,'wolf_mantle',lambda chest: None):
                    mesh = heroes.foot_sculpt(kind)
                for i,(face,tag) in enumerate(zip(mesh.faces,mesh.face_materials)):
                    if tag in ('welt','hide') and min(mesh.vertices[v].z for v in face)>.27:
                        mesh.face_materials[i]='indigo'
                nordic_regalia(mesh)
            rig = mesh.assemble()
            finish(rig.children[0],[heroes.PROFILES[tag] for tag in mesh.face_materials])
            heroes.animate_foot(rig,kind)
            if kind == court.ID:
                court.animate_trimmings(rig)
    rig = next(o for o in bpy.context.scene.objects if o.type=='ARMATURE')
    model = next(o for o in rig.children if o.type=='MESH')
    finish_motion(rig,kind)
    model.data.calc_loop_triangles()
    count = len(model.data.loop_triangles)
    low,high = (18000,30000) if kind in IDS[-2:] else (9000,13500 if kind.startswith('villager') else 13800)
    if not low <= count <= high:
        raise ValueError(f'{kind}: {count} triangles outside M15 design range {low}..{high}')
    folder = outdir if kind=='villager_female' else outdir/'units'
    path = folder/(kind+'.glb')
    export_glb(str(path),export_animation_mode='ACTIONS',export_skins=True,export_force_sampling=True,
               export_yup=True,export_tangents=True,export_vertex_color='ACTIVE')
    ground_export(path,kind)
    print(f'[M15] {kind}: {count} triangles, {len(rig.data.bones)} bones',flush=True)


if __name__=='__main__':
    destination,only=generator_args()
    for asset in selected_assets(IDS,only,key=str):
        build(destination,asset)
