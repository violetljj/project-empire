"""Horse and rider sculpting for the three M9 mounted units."""

# Horse anatomy
from math import cos, exp, pi, sin, sqrt, tau

from mathutils import Vector
from common_utils import make_pbr_material
from hero_figures import OPEN


HORSE_COLORS = {
    'sienna_coat': ('a15b34','fur'), 'seal_coat': ('61504b','fur'),
    'dun_coat': ('c89a59','fur'), 'muzzle_velvet': ('534641','fur'),
    'mane_root': ('3e322e','hair'), 'mane_light': ('625045','hair'),
    'hoof_horn': ('50483f','leather'), 'coronet': ('75695b','fur'),
    'blaze_white': ('e1cfaf','fur'), 'horse_lash': ('241f20','hair'),
    'horse_iris': ('4b372a','skin'), 'bridle_tan': ('865a35','leather'),
}
HORSE_PROFILES = {name: surface for name, (_, surface) in HORSE_COLORS.items()}
BREEDS = {
    'scout_cavalry': ('sienna_coat', 1,1,1),
    'knight': ('seal_coat', 1.107,1.035,1.040),
    'cavalry_archer': ('dun_coat', .968,.966,.955),
}


def horse_pigments(mesh):
    for tag,(hexcode,_) in HORSE_COLORS.items():
        srgb = [int(hexcode[i:i+2],16)/255 for i in (0,2,4)]
        rgb = [v/12.92 if v<=.04045 else ((v+.055)/1.055)**2.4 for v in srgb]
        mesh.palette[tag] = make_pbr_material('MAT_HORSE_'+tag.upper(), (*rgb,1))


# From shoulder to poll. Each section stores the sagittal coordinates at the
# crest, lateral neck muscle and lower throat. The section rotates as the neck arches.
NECK_LINE = [
    (-.170,.786,-.202,.565,-.211,.388,.161),(-.194,.808,-.255,.587,-.270,.422,.151),
    (-.215,.831,-.291,.623,-.330,.494,.139),(-.238,.857,-.306,.679,-.364,.594,.120),
    (-.266,.892,-.316,.747,-.367,.681,.102),(-.301,.933,-.328,.810,-.354,.751,.085),
    (-.340,.973,-.352,.876,-.353,.823,.073),(-.374,1.001,-.387,.928,-.397,.880,.064),
    (-.407,1.020,-.420,.968,-.438,.930,.047),(-.431,1.019,-.439,.984,-.445,.950,.030)]


def cervical_point(section,angle,offset=0):
    dy,dz,cy,cz,vy,vz,width=section
    t=sin(angle)
    if t>=0:
        y,z=cy+t*(dy-cy),cz+t*(dz-cz)
    else:
        y,z=cy-t*(vy-cy),cz-t*(vz-cz)
    return ((width*(1-.13*t)+offset)*cos(angle),y+offset*.52*t,z+offset*.78*t)


def sculpt_barrel(brush, coat):
    # Dorsal, lateral and ventral landmarks are independent along each transverse ring.
    # The shoulder's spiral continues toward the elbow; the flank tucks into the stifle.
    stations = [
        (-.148,.160,.765,.546,.376),(-.073,.158,.742,.544,.371),
        (.003,.157,.730,.546,.381),
        (.137,.146,.740,.569,.420),(.195,.150,.757,.584,.436),
        (.254,.159,.765,.586,.431),(.305,.158,.751,.579,.421),
        (.353,.137,.729,.572,.435),(.393,.090,.696,.574,.465),(.424,.032,.633,.568,.512)]
    rings=[]
    for y,w,back,rib,belly in stations:
        points=[]
        for i in range(16):
            a=tau*i/16
            t=sin(a)
            blade=exp(-((y+.205)/.079)**2)
            haunch=exp(-((y-.270)/.090)**2)
            # The scapular ridge and biceps femoris change the silhouette under side light.
            radius=w*(1-.15*max(t,0)**2+.085*blade*max(0,-t)+.09*haunch*max(0,.65-t))
            yy=y+.030*blade*t-.032*haunch*t
            points.append((radius*cos(a),yy,rib+t*((back-rib) if t>0 else (rib-belly))))
        rings.append(points)
    # One connected surface runs from the croup, past the chest, to the poll.
    # Its underside is concave: preserve the winding along the sweep explicitly.
    rings=rings[::-1]+[[cervical_point(station,i*tau/16) for i in range(16)] for station in NECK_LINE]
    mesh=brush.mesh
    start=len(mesh.vertices)
    face_start=len(mesh.faces)
    brush.sections(rings,coat)
    for row in range(len(rings)-1):
        for i in range(16):
            a=start+row*16
            j=(i+1)%16
            mesh.faces[face_start+1+row*16+i]=(a+i,a+j,a+j+16,a+i+16)


def sculpt_leg(mesh, side, fore, coat):
    name=('Front' if fore else 'Hind')+('.R' if side<0 else '.L')
    x=side*(.104 if fore else .111)
    root_y=-.220 if fore else .247
    knee_y=-.227 if fore else .317
    mesh.bone(name,(x,root_y,.566),'Withers')
    mesh.bone(name+'.lower',(x,knee_y,.282),name)
    upper,lower=mesh.brush(name),mesh.brush(name+'.lower')
    # Each list travels upward from the joint, giving the foreleg its posterior
    # elbow and the hind leg a low forward stifle followed by the projecting hock.
    if fore:
        thigh=[(.264,-.227,.028,.033),(.284,-.226,.036,.044),(.320,-.221,.033,.039),
               (.378,-.209,.042,.052),(.454,-.194,.052,.067),(.503,-.193,.059,.081),
               (.556,-.219,.056,.082),(.615,-.226,.048,.070),(.670,-.214,.019,.038)]
        shin=[(.042,-.238,.022,.031),(.070,-.221,.024,.031),(.098,-.211,.032,.038),
              (.126,-.216,.024,.028),(.213,-.222,.023,.026),(.266,-.226,.027,.032),
              (.283,-.227,.035,.040),(.305,-.224,.031,.035)]
        foot_y=-.247
    else:
        thigh=[(.266,.316,.028,.038),(.287,.316,.036,.049),(.319,.292,.036,.045),
               (.375,.246,.048,.054),(.422,.211,.057,.067),(.460,.197,.061,.065),
               (.507,.215,.063,.076),(.578,.250,.062,.083),(.633,.266,.050,.071),
               (.678,.253,.024,.045)]
        shin=[(.042,.271,.023,.031),(.074,.284,.025,.030),(.102,.290,.031,.034),
              (.127,.292,.022,.029),(.219,.308,.023,.027),(.267,.315,.028,.033),
              (.286,.321,.033,.046),(.307,.306,.031,.042)]
        foot_y=.262
    advance=(.032 if fore else -.042) if side<0 else (-.019 if fore else .026)
    def path(z,y):
        return y+advance*max(0,1-z/.42)
    def rings(sections):
        # Bury the proximal cap under the scapula and pelvis; the broader middle
        # of the muscle remains visible on the flank while the root blends inward.
        return [(x-side*.40*max(0,z-.567),path(z,y),z,w,d) for z,y,w,d in sections]
    upper.loft(rings(thigh),coat,7,(True,False))
    lower.loft(rings(shin),coat,7,(False,True))
    hoof=[]
    for z,dy,w,d in ((0,-.009,.039,.054),(.011,-.009,.040,.054),
                      (.043,.002,.032,.042),(.054,.007,.027,.032)):
        hoof.append([(x+w*cos(a)*(1-.14*sin(a)),path(z,foot_y+dy)+d*sin(a),z)
                     for a in (i*tau/8 for i in range(8))])
    lower.sections(hoof,'hoof_horn',(True,False))


# Each section is perpendicular to the nasal bridge, from the poll to the soft muzzle.
HEAD_RINGS = [
    (-.407,.982,.042,.049,.035),(-.429,.980,.064,.068,.055),
    (-.450,.972,.078,.071,.078),(-.477,.951,.082,.064,.098),
    (-.508,.915,.071,.056,.087),(-.539,.879,.055,.045,.057),
    (-.569,.845,.048,.040,.041),(-.593,.816,.045,.038,.033),
    (-.613,.797,.054,.042,.039),(-.635,.786,.048,.034,.033),
    (-.651,.788,.029,.020,.020)]


def face_point(station, angle, offset=0):
    y,z,width,rise,drop=HEAD_RINGS[station]
    t=sin(angle)
    d=t*((rise if t>0 else drop)+offset)
    return Vector(((width+offset)*cos(angle),y-.74*d,z+.673*d))


def face_patch(brush, rows, pigment):
    # These single-sided strips cross the bridge and always face away from the skull.
    brush.fabric(rows,pigment)


def sculpt_head(head, coat, kind):
    rings=[[face_point(i,j*tau/12) for j in range(12)] for i in range(len(HEAD_RINGS))]
    head.sections(rings[:9],coat,(True,False))
    head.sections(rings[8:],'muzzle_velvet',(False,True))
    for side in (-1,1):
        head.loft([(side*.043,-.422,1.010,.024,.030),(side*.049,-.415,1.033,.025,.029),
                   (side*.056,-.410,1.064,.020,.021),(side*.063,-.412,1.091,.012,.014),
                   (side*.068,-.416,1.109+.004*side,.002,.003)],coat,7,(False,True))
        ear=[(side*.035,-.437,1.042),(side*.065,-.427,1.095),(side*.065,-.432,1.061),
             (side*.053,-.44,1.036)]
        head.plate(ear,(0,.002,0),'mane_root')
        # Draw an almond around the eye and nostril in the lateral facial plane.
        for slot,y,z,width,length,shade in ((3,-.487,.962,.017,.012,'horse_iris'),
                                            (8,-.624,.802,.013,.008,'horse_lash')):
            origin=Vector((side*(HEAD_RINGS[slot][2]+.002),y,z))
            ring=[origin+Vector((0,u*width,(v+.17*u)*length)) for u,v in
                  ((-1,-.19),(-.48,.66),(.15,.89),(.85,.45),(1,-.13),(.18,-.63),(-.58,-.53))]
            inner=[origin+(p-origin)*.79+Vector((side*.003,0,0)) for p in ring]
            head.sections([ring,inner],'mane_light' if slot==3 else coat,OPEN)
            tip=origin+Vector((side*.004,0,0))
            head.solid([tip]+inner,[(0,i+1,(i+1)%len(inner)+1) for i in range(len(inner))],shade)
            if slot==3:
                head.jewel(tip+Vector((side*.001,-.003,.002)),(.002,.003,.0025),'quill')
        cheekstrap=[(side*.056,-.417,1.023),(side*.081,-.445,.988),
                    (side*.081,-.486,.926),(side*.060,-.554,.852),(side*.055,-.611,.797)]
        def strap(path,w):
            head.fabric([[(x+side*.002,y-.003,z+w) for x,y,z in path],
                         [(x+side*.002,y+.003,z-w) for x,y,z in path]],'bridle_tan',flip=side<0)
        strap(cheekstrap,.0055)
        strap([(side*.051,-.636,.776),(side*.052,-.626,.773),(side*.054,-.608,.777)],.0017)
        head.jewel((side*.057,-.611,.797),(.006,.012,.011),'gilt')
        head.jewel((side*.077,-.445,.987),(.005,.010,.010),'gilt')
    if kind=='knight':
        rows=[]
        for i,span in ((1,.66),(2,1.22),(3,.99),(4,.88),(5,.86),(6,.99),(7,.61),(8,.14)):
            row=[face_point(i,pi/2+k*span,.005) for k in (-1,-.54,0,.54,1)]
            row[2]+=(Vector((0,-.007,.006)))
            rows.append(row)
        face_patch(head,rows,'silver')
        for j in (0,4):
            face_patch(head,[[r[j],r[j].lerp(r[2],.075)+Vector((0,-.001,.001))] for r in rows],'gilt')
    elif kind=='scout_cavalry':
        rows=[[face_point(i,pi/2+k*span,.0022) for k in (-1,0,1)]
              for i,span in ((2,.16),(3,.37),(4,.27),(5,.14),(6,.10),(7,.068),(8,.12))]
        face_patch(head,rows,'blaze_white')
    face_patch(head,[[face_point(i,a,.003) for a in (j*pi/8 for j in range(9))]
                     for i in (6,7)],'bridle_tan')
    # Wrap the mane around the actual cervical profile. Its hem and the individual
    # locks share that surface, keeping the crest attached even in a steep headset.
    crest=NECK_LINE[:-1]
    def mane_point(i,a,extra=0):
        return cervical_point(crest[i],pi/2-a,.007+extra)
    across=(-.40,0,.42,.73,1.09)
    rows=[[mane_point(i,a+(.12*sin(i*2.7) if a>1 else 0))
           for a in across] for i in range(len(crest))]
    head.fabric(rows,'mane_root',flip=True)
    for i in range(1,len(crest)):
        head.fabric([[mane_point(i,.25,.002),mane_point(i,.39,.002)],
                     [mane_point(i-1,.86,.003),mane_point(i-1,1.01,.003)],
                     [mane_point(i-1,1.04,.005),mane_point(i-1,1.17,.005)]],
                    'mane_light')
    head.fabric([[(s*.036,-.450,1.025) for s in (-1,1)],
                 [(-.020,-.492,1.020),(.037,-.481,1.018)],
                 [(.007,-.522,.989),(.014,-.530,.982)]],'mane_root')


def sculpt_tail(tail, kind):
    for strand in range(3):
        sections=[]
        for t,x,y,z,r in ((0,0,.358,.696,.030),(.14,0,.409,.681,.044),
                (.27,.007,.445,.608,.050),(.44,.025,.452,.500,.049),
                (.61,.037,.464,.405,.057),(.77,.044,.490,.312,.054),
                (.86,.042,.518,.269,.038),(.92,.033,.542,.235,.023),
                (.96,.018,.560,.209,.012),(1,-.001,.563,.188,.0025)):
            w=(1 if strand==0 else .43)*r
            sway=(1 if kind=='scout_cavalry' else .68 if kind=='knight' else .83)
            dx=(0,-.022,.018)[strand]*t
            dy=(0,-.021,.017)[strand]*t
            zz=(0,-.015,.019)[strand]*t
            sides=8 if strand==0 else 4
            sections.append([(x*sway+dx+w*cos(a),y+dy+.80*w*sin(a),z+zz)
                             for a in (i*tau/sides for i in range(sides))])
        tail.sections(sections,'mane_root' if strand!=2 else 'mane_light',(False,True))


def warhorse(mesh,kind):
    coat,sx,sy,sz=BREEDS[kind]
    mesh.bone('Withers',(0,0,.56),'Root')
    mesh.bone('HorseHead',(0,-.245,.667),'Withers')
    mesh.bone('Tail',(0,.355,.682),'Withers')
    sculpt_barrel(mesh.brush('Withers'),coat)
    sculpt_head(mesh.brush('HorseHead'),coat,kind)
    sculpt_tail(mesh.brush('Tail'),kind)
    for side in (-1,1):
        for fore in (True,False):
            sculpt_leg(mesh,side,fore,coat)
    for p in [*mesh.vertices,*(pos for pos,_ in mesh.bones.values())]:
        p.x,p.y,p.z=p.x*sx,p.y*sy,p.z*sz
    return .730*sz,.157*sx


def paint_horse_coat(mesh,model,kind):
    """Grade the coat along its anatomy before the shared atlas replaces pigment slots."""
    from pbr_craft import bake_pigment
    bake_pigment(model.data)
    layer=model.data.color_attributes['Pigment']
    coat,sx,sy,sz=BREEDS[kind]
    for polygon,tag in zip(model.data.polygons,mesh.face_materials):
        if tag!=coat:
            continue
        for loop_id in polygon.loop_indices:
            p=mesh.vertices[model.data.loops[loop_id].vertex_index]
            x,y,z=p.x/sx,p.y/sy,p.z/sz
            fade=max(0,min(1,(z-.13)/.24))
            gain=.28+.72*fade*fade*(3-2*fade)
            if kind=='knight' and z>.38:
                gain*=1+.18*cos(y*74+sin(z*32))*cos(z*95+2*sin(y*41)+x*24)
            color=layer.data[loop_id].color
            color[:]=(*[min(1,color[c]*(gain+(1-gain)*(.0,.10,.20)[c])) for c in range(3)],1)


# Rider and tack

from math import cos, pi, sin, tau
from mathutils import Matrix, Vector
from hero_figures import OPEN, braid, face, sculpt_hand
from infantry_costumes import feather


def heraldic_trapper(mesh):
    """Cut the trapper against the outermost rib and upper leg at each station."""
    from mathutils.bvhtree import BVHTree
    coat,sx,sy,sz=BREEDS['knight']
    trunk=set(mesh.groups['Withers'])
    skin=[f for f,tag in zip(mesh.faces,mesh.face_materials) if tag==coat]
    body=BVHTree.FromPolygons(mesh.vertices,[f for f in skin if f[0] in trunk])
    silhouette=BVHTree.FromPolygons(mesh.vertices,skin)
    brush=mesh.brush('Withers')
    stations=(-.289,-.248,-.206,-.160,-.102,-.035,.035,.090,.142,.202,.246,.295,.344,.375)
    for side in (-1,1):
        rows=[[] for _ in range(10)]
        for y in stations:
            yy=y*sy
            top=body.ray_cast((0,yy,1.2),(0,0,-1))[0].z
            def side_at(z):
                hit=silhouette.ray_cast((side*.56,yy,z),(-side,0,0))[0]
                return abs(hit.x) if hit is not None else 0.
            widest=max(side_at(top-.014-i*.016) for i in range(18))
            hem=(.466+.049*max(0,(-y-.16)/.13)+.024*max(0,(y-.315)/.06))*sz
            wave=.008*cos(34*y+.28)+.004*cos(51*y)
            # The two ivory chevrons are actual woven-in bands sharing edges with
            # blue panels on either side. They cannot disappear beneath a fold.
            peak=max(0,1-abs((y-.242)/.152))*.076*sz
            levels=(top+.010,top-.015,top-.057,top-.100,hem+.115+peak,
                    hem+.095+peak,hem+.068+peak,hem+.048+peak,hem+.021,hem)
            for k,z in enumerate(levels):
                xx=(0 if k==0 else side_at(z)+.012 if k==1 else
                    side_at(z)+.015 if k==2 else max(side_at(z)+.016,widest-.005)
                    if k==3 else widest+.016+wave)
                rows[k].append((side*xx,yy,z))
        edge=stations.index(.090)
        for k in range(9):
            if k in (4,6):
                brush.fabric([row[:edge+1] for row in rows[k:k+2]],'team',side>0)
                brush.fabric([row[edge:] for row in rows[k:k+2]],'ivory',side>0)
            else:
                brush.fabric(rows[k:k+2],'ivory' if k==8 else 'team',side>0)


def saddle_fit(mesh, kind, back, width):
    b = mesh.brush('Withers')
    knight = kind == 'knight'
    if knight:
        heraldic_trapper(mesh)
    sections = [] if knight else [(-.144,.251,.167)]
    for side in (-1,1):
        for front,rear,drop in sections:
            rows = [[] for _ in range(6)]
            segments=8
            for j in range(segments+1):
                t=j/segments
                y=front+(rear-front)*t
                tip=back+.019+.044*(abs(y-.036)/.34)**1.4
                side_w=width*(1-.27*(abs(y-.035)/.39)**3)
                hem=back-drop+.015*cos(tau*t)+.008*sin(3*pi*t)
                pleat=.008*cos(3*pi*t+.3)
                for row,(xx,zz) in enumerate(((.008,tip),(.61*side_w,tip-.019),
                       (.90*side_w,tip-.056),(side_w+.006,back-.097),
                       (side_w+.012+pleat,hem+.015),(side_w+.012+pleat,hem))):
                    rows[row].append((side*xx,y,zz))
            for r in range(5):
                b.fabric(rows[r:r+2],'ochre' if r==4 else 'madder',side>0)
        # The stirrup leather emerges under a tooled, teardrop saddle flap.
        x=side*(width+.011)
        b.plate([(x,-.074,back-.004),(x,-.050,back+.030),(x,.105,back+.032),
                 (x,.092,back-.098),(x,.025,back-.152),(x,-.047,back-.118)],
                (side*.009,0,0),'hide')
        braid(b,[(x+side*.006,.021,back+.014),(side*(width+.034),-.059,back-.105),
                 (side*(width+.042),-.030,back-.209)],.006,'welt')
    for y,h in ((-.079,.047),(.129,.057)):
        b.loft([(0,y,back+.006,.104,.036),(0,y,back+.026,.115,.027),
                (0,y+.007,back+h,.090,.024)],'hide',10)
    b.loft([(0,.028,back+.004,.116,.123),(0,.028,back+.033,.096,.116)],'leather',12)


def rider_headgear(mesh, kind, seat):
    head=mesh.brush('Head',seat)
    knight=kind=='knight'
    if knight:
        from hero_figures import helmet
        first=len(mesh.vertices)
        start_faces=len(mesh.faces)
        helmet(head)
        for v in mesh.vertices[first:]:
            v.x*=.66
            v.y=v.y*.70+.007
            v.z=seat+.265+(v.z-seat-.538)*.70
        for i in range(start_faces,len(mesh.faces)):
            if mesh.face_materials[i]=='madder':
                mesh.face_materials[i]='team'
        # Full, backward-curled ostrich fan over the sallet, striped along each quill.
        for j in range(7):
            t=(j-3)/3
            pts=[(t*.012,.015,.397),(t*.028,.018,.442+.021*(1-t*t)),
                 (t*.042,.062,.473+.010*(1-t*t)),(t*.054,.101,.459),
                 (t*.062,.136,.420-.022*abs(t))]
            for a,b,w in zip(pts,pts[1:],(.012,.019,.021,.014)):
                feather(head,a,b,w,'blue' if j%3==0 else 'team')
        return
    first=len(mesh.vertices)
    face(head,True)
    for v in mesh.vertices[first:]:
        v.x*=.67
        v.y=v.y*.68+.004
        v.z=seat+.263+(v.z-seat-.528)*.73
    for s in (-1,1):
        head.loft([(s*.044,.010,.286,.013,.027),(s*.051,.015,.317,.016,.034),
                   (s*.042,.013,.348,.018,.025)],'beard',7,OPEN)
    head.loft([(0,-.014,.262,.029,.033),(0,-.012,.273,.041,.041),
               (0,.005,.287,.049,.041)],'beard',9,OPEN)
    if kind=='scout_cavalry':
        head.loft([(0,.006,.345,.061,.055),(0,.008,.355,.065,.059),(0,.010,.374,.061,.056),
                   (0,.013,.391,.044,.046),(.002,.016,.400,.018,.022)],'hide',12)
        head.loft([(0,.007,.346,.064,.058),(0,.008,.357,.066,.060)],'welt',12,OPEN)
        braid(head,[(0,-.048,.358),(0,-.041,.381),(0,-.005,.399),(0,.036,.394)],.0022,'ochre')
    else:
        head.loft([(0,.002,.346,.064,.059),(0,.002,.353,.074,.066),
                   (0,.005,.367,.076,.068),(0,.008,.381,.067,.057)],'fur',14)
        head.loft([(0,.008,.376,.065,.055),(0,.011,.392,.055,.048),
                   (.002,.017,.421,.029,.029),(.006,.025,.444,.005,.007)],'hide',12)
        for j in range(2):
            top=(.030+j*.014,.048,.349-j*.009)
            head.fabric([[top,(top[0]+.015,top[1],top[2])],
                         [(.04+j*.04,.092,.345),(.06+j*.04,.09,.345)],
                         [(.048+j*.05,.142,.335-j*.014),(.056+j*.05,.145,.330-j*.014)]],'team')


def rider_body(mesh, kind, seat, width):
    knight=kind=='knight'
    archer=kind=='cavalry_archer'
    mesh.bone('Chest',(0,0,seat+.035),'Withers')
    mesh.bone('Head',(0,.003,seat+.257),'Chest')
    b=mesh.brush('Chest',seat)
    b.loft([(0,.010,-.006,.091,.070),(0,.007,.042,.093,.072),(0,.003,.087,.078,.058),
            (0,-.003,.140,.082,.062),(0,-.007,.195,.103,.078),(0,-.002,.224,.107,.068),
            (0,.004,.244,.061,.051)],'pewter' if knight else ('lamella' if archer else 'hide'),14)
    b.loft([(0,.003,.229,.034,.034),(0,.002,.274,.031,.031)],'tan',9,OPEN)
    b.loft([(0,.002,.081,.082,.063),(0,.001,.096,.082,.064)],'team' if archer else 'welt',12,OPEN)
    b.jewel((0,-.063,.088),(.014,.005,.010),'brass')
    if knight or archer:
        for r in range(3 if knight else 4):
            z=(.096+.018*r) if knight else .110+.026*r
            rx=.082+r*(.001 if knight else .005);ry=.067+r*.003
            b.loft([(0,-.002,z,rx+.003,ry+.003),(0,-.002,z+.017,rx,ry)],
                   ('steelblue' if r%2 else 'silver') if knight else 'lamella',12,OPEN)
    if not archer:
        rows=[]
        cut=(((.038,.043,.256),(.078,.070,.249),(.141,.087,.226),
              (.146,.128,.169),(.143,.169,.110)) if not knight else
             ((.036,.038,.262),(.049,.050,.251),(.069,.063,.240),(.082,.071,.232)))
        for level,(rx,ry,base) in enumerate(cut):
            row=[]
            for j in range(15):
                angle=-1.47+(pi+2.94)*j/14
                back=max(0,sin(angle))
                fall=back*(.034 if not knight else .003)*level/(len(cut)-1)
                zz=base-fall+.008*cos(5*angle)*level/(len(cut)-1)
                row.append(((rx+.007*cos(5*angle))*cos(angle),ry*sin(angle),zz))
            rows.append(row)
        b.fabric(rows,'team',True)
        b.jewel((0,-.067,.242),(.012,.008,.012),'brass')
    else:
        for side in (-1,1):
            b.plate([(side*.075,-.052,.089),(side*.101,.011,.078),(side*.151,-.038,-.092),
                     (side*.157,-.077,-.132),(side*.115,-.111,-.092)],(0,.005,0),'team')
    hands={}
    for s,label in ((-1,'R'),(1,'L')):
        hip=(s*.080,.015,.020)
        knee=(s*(width+.024),-.078,-.110)
        ankle=(s*(width+.039),-.025,-.252)
        mesh.bone('Thigh.'+label,(hip[0],hip[1],seat+hip[2]),'Withers')
        mesh.bone('Shin.'+label,(knee[0],knee[1],seat+knee[2]),'Thigh.'+label)
        thigh,shin=[mesh.brush(n+'.'+label,seat) for n in ('Thigh','Shin')]
        for a,c,r0,r1 in ((hip,Vector(hip).lerp(Vector(knee),.37),.044,.050),
                           (Vector(hip).lerp(Vector(knee),.37),knee,.050,.031)):
            thigh.rod(a,c,r0,r1,'pewter' if knight else 'umber',8,OPEN)
        x,y,z=ankle
        shin.loft([(x,y-.026,z-.016,.032,.055),(x,y-.029,z-.003,.033,.060),
                   (x,y-.009,z+.014,.030,.045),(x,y,z+.026,.023,.029),
                   (x,y-.020,z+.083,.032,.038),(knee[0],knee[1],knee[2],.031,.034)],
                  'silver' if knight else 'welt',9,(True,False))
        shin.loft([(knee[0],knee[1],knee[2]-.013,.033,.039),
                   (knee[0],knee[1],knee[2]+.011,.035,.039)],'pewter' if knight else 'hide',8,OPEN)
        braid(shin,[(x-.031,y-.025,z+.014),(x-.034,y-.025,z-.019),(x+.034,y-.025,z-.019),
                    (x+.032,y-.025,z+.015),(x,y-.024,z+.053),(x-.031,y-.025,z+.014)],.004,'bronze' if 'bronze' in mesh.palette else 'brass')
        shoulder=(s*.102,.002,.212)
        elbow=(s*.137,.005,.134)
        hand=(s*.083,-.126,.135)
        if knight: hand=(s*.160,-.122,.196 if s<0 else .166)
        if archer:
            elbow=(.133,-.073,.198) if s>0 else (-.149,.020,.178)
            hand=(.197,-.204,.253) if s>0 else (.035,-.103,.219)
        hands[label]=Vector(hand)
        mesh.bone('Arm.'+label,(shoulder[0],shoulder[1],seat+shoulder[2]),'Chest')
        mesh.bone('Fore.'+label,(elbow[0],elbow[1],seat+elbow[2]),'Arm.'+label)
        arm,fore=[mesh.brush(n+'.'+label,seat) for n in ('Arm','Fore')]
        mid=Vector(shoulder).lerp(Vector(elbow),.50)
        sleeve='pewter' if knight else 'hide' if archer else 'quill'
        arm.rod(shoulder,mid,.042,.045,sleeve,9,OPEN)
        arm.rod(mid,elbow,.045,.029,sleeve,9,OPEN)
        if knight or archer:
            for j in range(3):
                zz=.184+.013*j
                arm.loft([(s*(.117-.003*j),0,zz,.044,.048),
                          (s*(.113-.003*j),0,zz+.017,.043,.050),
                          (s*(.108-.003*j),0,zz+.029,.033,.039)],'silver' if knight else 'lamella',8,(False,j==2))
        mid=Vector(elbow).lerp(Vector(hand),.45)
        fore.rod(elbow,mid,.029,.030,'steelblue' if knight else 'tan',8,OPEN)
        fore.rod(mid,hand,.031,.017,'silver' if knight else 'hide' if archer else 'tan',8,OPEN)
        first=len(mesh.vertices)
        sculpt_hand(fore,hand,s,knight,True)
        grip=Vector(hand)+Vector((0,0,seat))
        for v in mesh.vertices[first:]: v[:]=grip+(v-grip)*.74
    rider_headgear(mesh,kind,seat)
    return hands


def rider_equipment(mesh,kind,seat,hands):
    chest=mesh.brush('Chest',seat)
    if kind=='cavalry_archer':
        from gen_mounted_elites import weapons
        start=len(mesh.groups['Chest'])
        weapons(mesh,kind,seat)
        for i in mesh.groups['Chest'][start:]:
            v=mesh.vertices[i]
            v.x-=.067; v.y+=.064; v.z-=.110
        for j in range(4):
            x=-.206+j*.012
            bottom=Vector((x+.010,.179,.158))
            top=Vector((x-.007,.194,.265+.014*(j%2)))
            chest.rod(bottom,top,.003,.003,'bark',4,OPEN)
            feather(chest,top-Vector((0,.002,.031)),top+Vector((0,.002,.005)),.007,'ivory')
        return
    knight=kind=='knight'
    grip=hands['R'] if knight else Vector((-.186,-.036,.082))
    axis=Vector((-.040,-.055,1)).normalized() if knight else Vector((-.088,.43,-.90)).normalized()
    if not knight:
        mesh.bone('Sword',grip+Vector((0,0,seat)),'Chest')
        chest.rod(grip+axis*.046,grip+axis*.249,.015,.008,'welt',7)
        for t in (.046,.233):
            chest.rod(grip+axis*t,grip+axis*(t+.010),.016 if t<.1 else .009,
                      .016 if t<.1 else .008,'brass',7)
    hand=mesh.brush('Fore.R' if knight else 'Sword',seat)
    def sword(z): return grip+axis*z
    hand.rod(sword(-.031),sword(.032),.008,.008,'welt',7)
    hand.jewel(sword(-.039),(.012,.010,.014),'brass')
    guard=sword(.032)
    hand.rod(guard+Vector((-.042,0,.002)),guard+Vector((.042,0,.002)),.007,.006,'brass',5)
    tip=sword(.295 if knight else .240)
    base=sword(.039)
    for s,pigment in ((1,'silver'),(-1,'pewter')):
        rim=Vector((s*.0125,0,0))
        hand.solid([base+rim,base+Vector((0,-.004,0)),tip,base+Vector((0,.004,0))],
                   [(0,1,2),(0,2,3)],pigment)
    if not knight: return
    shield=mesh.brush('Fore.L',seat)
    def panel(x,z,d): return (.177+x,-.166+.43*x+.029*(x/.083)**2+d,.165+z)
    outline=[(-.080,.090),(0,.117),(.080,.088),(.077,-.019),(.046,-.085),(0,-.134),(-.056,-.071),(-.080,.004)]
    rings=[[panel(x*t,z*t,depth) for x,z in outline] for t,depth in ((1,.012),(1,.003),(.93,-.001))]
    shield.sections(rings,'gilt',(True,False))
    shield.solid([panel(0,0,-.002)]+rings[-1],[(0,i+1,(i+1)%len(outline)+1) for i in range(len(outline))],'team')
    strip=[[panel(x,z-.001,-.008) for x,z in ((-.071,-.013),(0,.049),(.071,-.013))],
           [panel(x,z,-.008) for x,z in ((-.071,-.041),(0,.020),(.071,-.041))]]
    shield.fabric(strip,'ivory',True)


def draw_scout_sword(rig,seat,hand):
    """Unseat the blade from its worn scabbard into the animated sword hand."""
    import bpy
    bones=rig.pose.bones
    sword,fore=bones['Sword'],bones['Fore.R']
    rest=Vector((-.088,.43,-.90)).normalized()
    wield=rest.rotation_difference(Vector((-.22,-.44,.88)).normalized())
    hand_local=fore.bone.matrix_local.inverted()@(bones['Root'].bone.head_local+hand+Vector((0,0,seat)))
    rig.animation_data.action=bpy.data.actions['attack']
    local=sword.bone.matrix_local.inverted()@sword.parent.bone.matrix_local
    for f in range(1,34):
        bpy.context.scene.frame_set(f)
        gain=min(1.,(f-1)/8,(33-f)/9)
        gain=gain*gain*(3-2*gain)
        rotation=fore.matrix.to_quaternion()@fore.bone.matrix_local.to_quaternion().inverted()@wield
        target=local@sword.parent.matrix.inverted()@Matrix.LocRotScale(fore.matrix@hand_local,rotation,None)
        sword.rotation_mode='QUATERNION'
        sword.rotation_quaternion=Matrix.Identity(4).to_quaternion().slerp(target.to_quaternion(),gain)
        sword.location=target.translation*gain
        for key in ('location','rotation_quaternion'): sword.keyframe_insert(data_path=key,frame=f,group='Sword')
    rig.animation_data.action=None
    for bone in bones: bone.matrix_basis=Matrix.Identity(4)
    bpy.context.scene.frame_set(1)


def build_mounted(kind,finish_materials):
    from gen_mounted_elites import PaintedMount,mounted_attack
    from gen_wave6_mounted_elites import paint,PROFILE
    from unit_motion import animate_unit
    mesh=PaintedMount(kind)
    dress={'knight':'templar_paladin','scout_cavalry':'cavalry_archer','cavalry_archer':'steppe_mangudai'}[kind]
    paint(mesh,dress)
    horse_pigments(mesh)
    mesh.palette['lamella']=mesh.palette['scale']
    mesh.bone('Root',(0,0,0))
    back,width=warhorse(mesh,kind)
    seat=back+.035
    saddle_fit(mesh,kind,back,width)
    hands=rider_body(mesh,kind,seat,width)
    rider_equipment(mesh,kind,seat,hands)
    # The outer endpoints follow the bit and the rider; the middle hangs off the crest.
    scales={'knight':(1.107,1.035,1.04),'scout_cavalry':(1,1,1),'cavalry_archer':(.968,.966,.955)}[kind]
    rein_weights=[]
    for side in (-1,1):
        bit=(side*.055*scales[0],-.611*scales[1],.797*scales[2])
        wrist=hands['L']
        end=(wrist.x+side*.008,wrist.y,seat+wrist.z)
        if kind=='cavalry_archer': end=(side*.076,-.089,back+.046)
        first=len(mesh.vertices)
        braid(mesh.brush('Withers'),[bit,(side*.087,-.49,bit[2]-.018),
              (side*.126,-.35,bit[2]-.025),(side*.123,-.225,(bit[2]+end[2])*.5-.020),end],.0038,'hide')
        for idx in range(first,len(mesh.vertices)):
            t=max(0,min(1,(mesh.vertices[idx].y-bit[1])/(end[1]-bit[1])))
            head,grip=max(0,1-1.5*t),max(0,1.6*t-.6) if kind!='cavalry_archer' else 0.
            rein_weights.append((idx,head,grip))
    rig=mesh.assemble()
    model=next(o for o in rig.children if o.type=='MESH')
    for idx,head,grip in rein_weights:
        for name,w in (('Withers',1-head-grip),('HorseHead',head),('Fore.L',grip)):
            model.vertex_groups[name].add([idx],w,'REPLACE')
    paint_horse_coat(mesh,model,kind)
    surfaces=PROFILE|HORSE_PROFILES|{'lamella':'lamellar','silver':'armour','pewter':'armour','steelblue':'armour'}
    finish_materials(model,[surfaces[tag] for tag in mesh.face_materials])
    animate_unit(rig,'knight',True)
    mounted_attack(rig,'cavalry_archer' if kind=='cavalry_archer' else 'imperial_camel')
    if kind=='scout_cavalry': draw_scout_sword(rig,seat,hands['R'])
