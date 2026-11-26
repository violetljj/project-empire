"""Hand-sculpted western characters in the starter units' original bind poses."""

from math import cos, sin, tau
from mathutils import Vector

from common_utils import make_pbr_material

OPEN = (False, False)
ARCHER_GRIP = (.060, -.125, .419)
ARCHER_STRING_JOIN = (.169, -.115, .425)
COLORS = {
    'wool': ('9b986a', 'cloth'), 'fern': ('49664c','cloth'), 'moss': ('667f53','cloth'),
    'oat': ('dbc697','cloth'), 'ochre': ('b38b50','cloth'), 'madder': ('853c37','cloth'),
    'hide': ('875333','leather'), 'welt': ('51382b','leather'), 'ebony': ('2c2727','hair'),
    'tan': ('c48b67','skin'), 'blush': ('ad7255','skin'), 'beard': ('60442f','hair'),
    'cheek': ('d7a07b','skin'), 'lip': ('9e6352','skin'), 'eye': ('ddd2ad','skin'),
    'salt': ('867260','hair'), 'iris': ('4d4938','skin'),
    'steelblue': ('667988','steel'), 'silver': ('c6d2d6','steel'), 'pewter': ('919fa1','steel'),
    'gilt': ('d9b56b','bronze'), 'bark': ('9a6b3d','wood'), 'quill': ('e8d6b0','cloth'),
    'chestnut': ('976344','fur'), 'sorrel': ('ba8b5e','fur'), 'mane': ('49342b','hair'),
}
BASE_PROFILE = {'buff':'wood', 'linen':'cloth', 'umber':'leather', 'leather':'leather',
                'ink':'hair', 'iron':'steel', 'steel':'steel', 'brass':'bronze',
                'skin':'skin', 'hair':'hair', 'sage':'cloth', 'bay':'fur', 'dapple':'fur',
                'hooves':'leather', 'team':'team'}


def pigments(mesh):
    for tag,(code,_) in COLORS.items():
        srgb = [int(code[i:i+2],16)/255 for i in (0,2,4)]
        rgb = [(c/12.92 if c <= .04045 else ((c+.055)/1.055)**2.4) for c in srgb]
        mesh.palette[tag] = make_pbr_material('MAT_FIGURE_'+tag.upper(),(*rgb,1))


def finish(mesh, rig):
    from pbr_craft import finish_pbr
    profiles = BASE_PROFILE | {tag: entry[1] for tag,entry in COLORS.items()}
    if mesh.name == 'knight':
        profiles.update({tag: 'armour' for tag, surface in profiles.items() if surface == 'steel'})
    model = next(child for child in rig.children if child.type=='MESH')
    finish_pbr(model, [profiles[tag] for tag in mesh.face_materials])


def drape(b, anchors, material):
    """An open pleated cloth sheet, from the shoulders down to a cut hem."""
    rows, width = len(anchors), len(anchors[0])
    faces = [(j*width+i, j*width+i+1, (j+1)*width+i+1, (j+1)*width+i)
             for j in range(rows-1) for i in range(width-1)]
    b.solid([p for row in anchors for p in row],faces,material)


def braid(b, points, width, material):
    for a,c in zip(points,points[1:]):
        b.rod(a,c,width,width,material,4,OPEN)


def folded_skirt(b, mounted, material):
    count = 16
    sections = []
    for z,rx,ry in ((.252,.134,.111),(.287,.126,.106),(.326,.112,.091),(.348,.099,.081)):
        loop=[]
        for i in range(count):
            a=i*tau/count
            tuck=1+.08*cos(a*8)*(.35-z)/.10
            hem=.017*(cos(3*a+.24)+.55*cos(7*a)) if z<.26 else 0
            loop.append((rx*cos(a)*tuck,.004+ry*sin(a)*tuck,z+hem+(.022 if mounted else 0)))
        sections.append(loop)
    b.sections(sections,material,OPEN)


def face(b, villager):
    # Sculpt the skull around the eyes: temples recede, cheekbones emerge below the sockets.
    cheeks=[]
    for z,width,front,back,orbit in (
            (.528,.038,-.079,.026,0),(.542,.057,-.091,.039,0),
            (.560,.073,-.093,.056,0),(.582,.085,-.090,.069,-.009),
            (.604,.087,-.088,.075,.006),(.623,.089,-.094,.078,-.003),
            (.651,.085,-.087,.076,0),(.677,.072,-.066,.063,0),(.691,.044,-.036,.047,0)):
        left=[(0,front,z),(.42*width,front+.003+orbit,z),
              (.77*width,front+.014+orbit,z),(.96*width,front+.043,z),
              (width,.005,z),(.79*width,back-.007,z),(0,back,z)]
        ring=left+[(-x,y,z) for x,y,z in reversed(left[1:-1])]
        if not villager and z>.65:
            # Recess the covered scalp so it cannot poke through the swept crown.
            ring=[(x*.83,y+.012,.650+(zz-.650)*.42) for x,y,zz in ring]
        cheeks.append(ring)
    b.sections(cheeks,'tan',(True,False))
    tip=.127 if villager else .121
    b.solid([(-.012,-.095,.625),(.012,-.095,.625),(-.011,-.114,.599),
             (.011,-.114,.599),(-.022,-.102,.579),(.022,-.102,.579),
             (0,-tip,.583),(0,-.098,.576)],
            [(0,1,3,2),(0,2,4),(1,5,3),(2,3,6),(4,2,6),(6,3,5),(4,6,7),(7,6,5)],'cheek')
    for s in (-1,1):
        b.loft([(s*.078,.003,.570,.011,.017),(s*.086,-.003,.586,.015,.020),
                 (s*.080,.000,.609,.012,.017)],'blush',5,OPEN)
        # Sclera, iris and the overhanging brow share a sloping plane that faces the camera.
        def eye(x, z, depth=0):
            return (s*x,-.105+(x-.022)*.40+depth,z)
        b.solid([eye(.019,.603),eye(.030,.611),eye(.047,.612),eye(.063,.608),
                 eye(.049,.598),eye(.034,.597)],[(0,1,2,3,4,5)],'eye')
        b.solid([eye(.035,.609,-.002),eye(.045,.611,-.002),eye(.052,.606,-.002),
                 eye(.049,.598,-.002),eye(.039,.598,-.002),eye(.035,.602,-.002)],
                [(0,1,2,3,4,5)],'iris')
        b.jewel(eye(.042,.605,-.004),(.004,.002,.005),'ebony')
        b.solid([eye(.018,.618,-.002),eye(.032,.623,-.003),eye(.052,.624,-.002),
                 eye(.070,.618),eye(.061,.614),eye(.036,.616),eye(.019,.612)],
                [(0,1,5,6),(1,2,3,4,5)],'salt' if villager else 'beard')
        b.solid([eye(.019,.603,-.002),eye(.029,.611,-.002),eye(.048,.614,-.002),
                 eye(.063,.608,-.002),eye(.047,.610,-.003),eye(.031,.608,-.003)],
                [(0,1,5),(1,2,4,5),(2,3,4)],'beard')
        b.solid([eye(.020,.591,.002),eye(.048,.595,.001),eye(.070,.587,.002),
                 eye(.053,.580),eye(.032,.583)],[(0,1,4),(1,2,3,4)],'cheek')
    mouth=[(-.033,-.090,.561),(-.012,-.097,.565),(0,-.099,.563),(.012,-.097,.566),
           (.030,-.092,.565),(.018,-.096,.559),(0,-.099,.557),(-.013,-.097,.558)]
    b.solid(mouth,[(0,1,2,6,7),(2,3,4,5,6)],'lip')
    if villager:
        for s in (-1,1):
            b.solid([(s*.003,-.100,.574),(s*.016,-.107,.576),(s*.036,-.097,.569),
                     (s*.041,-.093,.557),(s*.023,-.103,.564),(s*.004,-.105,.565)],
                    [(0,1,4,5),(1,2,3,4)],'salt')


def broad_hat(b):
    rings=[]
    for rx,ry,z in ((.070,.073,.655),(.126,.120,.652),(.132,.123,.659),
                    (.089,.085,.677),(.082,.077,.704),(.061,.059,.723),(.041,.038,.728)):
        ring=[]
        for i in range(14):
            a=i*tau/14
            # The front edge is rolled back over the brow; the rear shields the nape.
            turn=max(0,-sin(a))**2*rx/.132
            ring.append((rx*cos(a),ry*sin(a)+.013+.022*turn,
                         z+.021*turn+.009*cos(2*a+.62)*rx/.132))
        rings.append(ring)
    b.sections(rings,'ochre',(False,True))
    b.loft([(0,.014,.681,.090,.085),(0,.015,.694,.086,.080)],'welt',12,OPEN)
    for s in (-1,1):
        b.loft([(s*.073,-.024,.560,.015,.021),(s*.077,-.014,.592,.019,.029),
                (s*.072,.007,.634,.024,.039),(s*.061,0,.663,.026,.037)],'salt',7,OPEN)
    b.loft([(0,-.041,.521,.032,.031),(0,-.050,.534,.047,.041),
            (0,-.044,.547,.057,.048)],'salt',8,OPEN)


def hood(b):
    # The opening runs from one jaw hinge, over the forehead, to the opposite hinge.
    opening=[(-.066,-.039,.543),(-.089,-.044,.570),(-.097,-.052,.611),(-.084,-.063,.649),
             (-.047,-.070,.675),(0,-.074,.681),(.047,-.070,.675),(.084,-.063,.649),
             (.097,-.052,.611),(.089,-.044,.570),(.066,-.039,.543)]
    rings=[opening]
    for y,z,sx,sz in ((-.018,.609,1.10,1.10),(.032,.620,1.03,1.26),(.069,.630,.81,1.30),
                      (.103,.654,.58,.78),(.134,.657,.29,.40),(.158,.632,.06,.09)):
        rings.append([(x*sx,y,z+(zz-.609)*sz) for x,_,zz in opening])
    b.sections(rings,'fern',(False,True))
    braid(b,opening,.005,'moss')


def helmet(b):
    b.loft([(0,-.005,.538,.071,.068),(0,-.007,.564,.089,.078),
            (0,-.004,.626,.097,.084),(0,.003,.674,.094,.082),
            (0,.009,.700,.078,.069),(0,.015,.717,.042,.047),(0,.016,.724,.012,.024)],'pewter',14)
    for s in (-1,1):
        cheek=[(s*.087,-.040,.645),(s*.059,-.084,.644),(s*.008,-.102,.637),
               (s*.009,-.108,.591),(s*.035,-.087,.565),(s*.074,-.062,.575),(s*.087,-.034,.598)]
        b.plate(cheek,(0,.008,.003),'silver')
        b.plate([(s*.009,-.105,.630),(s*.072,-.078,.638),(s*.077,-.073,.643),
                 (s*.008,-.104,.639)],(0,.002,0),'ebony')
        for i in range(3):
            b.jewel((s*(.025+i*.013),-.103+i*.005,.596+i*.002),(.004,.004,.009),'ebony')
        b.jewel((s*.091,-.033,.636),(.009,.009,.010),'gilt')
    b.loft([(0,.007,.702,.029,.033),(0,.005,.732,.027,.030)],'gilt',8)
    for i in range(3):
        x=(i-1)*.023
        b.loft([(x*.45,.009,.724,.016,.016),(x,.016,.774,.024,.029),
                (x*1.6,.065,.800+.009*cos(i),.023,.052),
                (x*1.75,.120,.775,.014,.038),(x*1.5,.150,.740,.005,.008)],
               'madder' if i==1 else 'team',7,(False,True))


def mantle(b, kind):
    knight=kind=='knight'
    rows=[]
    for row in range(4):
        points=[]
        for i in range(13):
            a=-.40 + (3.14+.80)*i/12
            radius=(.083,.15,.157,.14)[row]
            drop=(.524,.477,.405,.255 if knight else .349)[row]
            flare=(.002,.003,.010,.019)[row]*cos(6*a)
            points.append(((radius+flare)*cos(a),(.073,.099,.115,.143)[row]*sin(a)+.012,
                           drop+(.038*cos(2*a)+.011*cos(6*a) if row==3 else 0)))
        rows.append(points)
    drape(b,rows,'madder' if knight else 'fern')
    # Edge facing on an actual curved cloth panel.
    low=rows[-1]
    trim=[[(x*1.008,y*1.008,z+.007) for x,y,z in low],[(x*1.008,y*1.008,z+.014) for x,y,z in low]]
    drape(b,trim,'gilt' if knight else 'moss')


def clothes(b,kind):
    knight=kind=='knight'
    body='steelblue' if knight else 'fern' if kind=='archer' else 'oat'
    lean = -.018 if kind=='villager' else 0
    b.loft([(0,.005,.305,.101,.080),(0,.003,.352,.100,.074),
            (-lean*.3,.003,.386,.111,.082),(-lean*.6,-.006,.445,.134,.093),
            (-lean*.8,lean+.001,.473,.140,.087),(-lean*.8,lean+.002,.495,.107,.070),
            (-lean*.8,lean,.516,.063,.056)],body,12)
    folded_skirt(b,knight,'madder' if knight else 'moss' if kind=='archer' else 'oat')
    b.loft([(0,.004,.339,.111,.088),(0,.004,.365,.108,.085)],'welt',12,OPEN)
    b.plate([(-.023,-.082,.342),(.023,-.082,.342),(.023,-.082,.365),(-.023,-.082,.365)],(0,.007,0),'gilt')
    b.loft([(0,lean,.494,.080,.067),(0,lean,.513,.070,.057),(0,lean,.533,.050,.047)],'team',10,OPEN)
    if knight:
        b.loft([(0,-.018,.363,.100,.077),(0,-.022,.382,.119,.084),
                (0,-.018,.432,.137,.099),(0,-.011,.473,.132,.098),
                (0,-.002,.497,.083,.070)],'silver',12,OPEN)
        for i in range(3):
            z=.327+i*.019
            b.loft([(0,.003,z,.131-i*.004,.105-i*.004),
                    (0,.003,z+.023,.121-i*.004,.099-i*.004)],'pewter',10,OPEN)
        mantle(b,kind)
    else:
        # A broad sash and filled belt satchel break up the tunic at map scale.
        strap=[(-.091,-.057,.496),(-.038,-.100,.447),(.027,-.095,.402),(.090,-.067,.352)]
        drape(b,[[(x-.015,y-.003,z) for x,y,z in strap],[(x+.014,y-.003,z) for x,y,z in strap]],'hide')
        b.loft([(.092,-.046,.280,.032,.022),(.099,-.045,.292,.045,.031),
                (.098,-.044,.327,.049,.032),(.091,-.044,.345,.039,.023)],'hide',8)
        b.jewel((.097,-.078,.321),(.012,.005,.009),'gilt')
        if kind=='archer':
            mantle(b,kind)
        else:
            # Folded lapels, three darts and an uneven hem break up the linen smock.
            for s in (-1,1):
                b.solid([(s*.075,-.077,.502),(s*.028,-.086,.517),(0,-.104,.464),
                         (s*.043,-.096,.474)],[(0,1,3),(1,2,3)],'ochre')
            drape(b,[[(-.084,-.077,.345),(-.035,-.087,.342),(.014,-.095,.343),(.080,-.077,.342)],
                     [(-.096,-.096,.276),(-.031,-.117,.266),(.018,-.107,.256),(.079,-.100,.277)],
                     [(-.083,-.103,.218),(-.021,-.119,.209),(.022,-.109,.201),(.060,-.110,.224)]],'hide')
            b.solid([(-.052,-.106,.302),(.012,-.110,.292),(.009,-.116,.267),(-.018,-.119,.258),
                     (-.052,-.110,.268)],[(0,1,2,3,4)],'welt')
            b.loft([(0,.076,.299,.068,.042),(0,.097,.321,.093,.066),
                    (0,.097,.419,.089,.062),(0,.091,.439,.075,.054)],'wool',8)
            for x in (-.045,.045):
                braid(b,[(x,.144,.307),(x,.159,.355),(x,.155,.408),(x,.135,.437)],.008,'hide')


def sculpt_hand(b, center, side, glove, closed):
    x,y,z = center
    skin='steelblue' if glove else 'tan'
    # Palm rises behind the grip; the thumb crosses it from the opposite side.
    b.loft([(x,y+.011,z-.021,.020,.016),(x+side*.004,y+.006,z-.005,.028,.023),
            (x+side*.003,y+.004,z+.014,.027,.021),(x,y+.010,z+.025,.019,.014)],skin,7)
    for j in range(3):
        zz=z+.015-.014*j
        end=(x-side*.010,y-.016,zz-.005) if closed else (x+side*(.022-.006*j),y-.013,zz-.024)
        b.rod((x+side*.019,y-.005,zz),end,.010-.001*j,.007,
              'pewter' if glove else 'cheek',4,(False,True))
    b.rod((x-side*.018,y+.008,z+.011),(x-side*.029,y-.011,z+.005),
          .014,.011,skin,5,(False,False))
    b.rod((x-side*.029,y-.011,z+.005),(x-side*.014,y-.022,z-.001),
          .011,.008,'pewter' if glove else 'cheek',5,(False,True))


def limbs(mesh,kind,h):
    knight=kind=='knight'
    for s,suffix in ((-1,'R'),(1,'L')):
        x=s*.133
        shoulder=Vector((x,0,.470))
        elbow=Vector((s*.153,-.034,.397))
        if kind=='archer':
            elbow=Vector((-.061,-.071,.406) if s<0 else (.154,-.085,.407))
        mesh.bone('Arm.'+suffix,(x,0,h+.470),'Chest')
        mesh.bone('Fore.'+suffix,(elbow.x,elbow.y,h+elbow.z),'Arm.'+suffix)
        arm,fore=[mesh.brush(n+'.'+suffix,h) for n in ('Arm','Fore')]
        if kind=='archer':
            direction=(elbow-shoulder).normalized()
            across=direction.cross(Vector((0,0,1))).normalized()
            up=direction.cross(across).normalized()
            sleeve=[]
            for t,w,d in ((-.06,.040,.038),(.15,.049,.045),(.48,.040,.042),(.78,.033,.036),(1.05,.029,.030)):
                p=shoulder.lerp(elbow,t)
                sleeve.append([p+across*(w*cos(i*tau/8))+up*(d*sin(i*tau/8)) for i in range(8)])
            arm.sections(sleeve,'moss')
        else:
            arm.loft([(s*.152,-.031,.388,.029,.031),(s*.151,-.025,.407,.034,.036),
                      (s*.143,-.009,.439,.041,.044),(s*.135,-.001,.465,.050,.047),
                      (x,0,.480,.038,.040)],'steelblue' if knight else 'oat',9)
        if knight:
            for i in range(3):
                arm.loft([(s*(.147-.005*i),-.007,.423+.020*i,.061+.005*i,.065+.004*i),
                          (s*(.142-.004*i),0,.450+.020*i,.054+.005*i,.061+.004*i)],
                         'silver' if i==2 else 'pewter',9,OPEN)
        hand=(s*.169,-.105,.419)
        if kind=='archer':
            hand=(.169,-.195,.419) if s==1 else ARCHER_GRIP
        end=Vector(hand)
        wrist=elbow.lerp(end,.83)
        mid=elbow.lerp(end,.30)
        fore.rod(elbow,mid,.028,.035,'pewter' if knight else 'tan',6,OPEN)
        fore.rod(mid,wrist,.035,.020,'pewter' if knight else 'tan',6,OPEN)
        fore.rod(wrist,end,.020,.019,'pewter' if knight else 'tan',6,OPEN)
        if kind=='villager':
            arm.loft([(s*.152,-.030,.391,.032,.034),(s*.151,-.027,.401,.038,.039),
                      (s*.149,-.024,.409,.033,.037)],'ochre',8,OPEN)
        else:
            fore.rod(elbow.lerp(end,.32),elbow.lerp(end,.72),.036,.026,
                     'silver' if knight else 'hide',8,OPEN)
        fingers_closed=kind!='villager' or s<0
        sculpt_hand(fore,hand,s,knight,fingers_closed)
        hip=s*(.099 if knight else .063)
        knee=s*(.188 if knight else .070)
        foot=s*(.192 if knight else .073)
        par='Withers' if knight else 'Root'
        hip_y=.035 if knight else 0
        knee_y=-.097 if knight else -.022-.009*s
        ankle_y=.023 if knight else .009*s
        knee_z=.174 if knight else .151
        mesh.bone('Thigh.'+suffix,(hip,hip_y,h+.295),par)
        mesh.bone('Shin.'+suffix,(knee,knee_y,h+knee_z),'Thigh.'+suffix)
        thigh,shin=[mesh.brush(n+'.'+suffix,h) for n in ('Thigh','Shin')]
        thigh.loft([(knee,knee_y,knee_z-.008,.042,.047),
                    (knee*.85+hip*.15,knee_y*.84,knee_z+.019,.052,.056),
                    (hip*.70+knee*.30,knee_y*.30+hip_y*.70,.259,.066,.067),
                    (hip,hip_y,.306,.062,.060)],'steelblue' if knight else 'wool',8)
        calf_y=knee_y*.58+ankle_y*.42
        shin.loft([(foot,ankle_y-.051,.002,.044,.071),(foot,ankle_y-.048,.017,.049,.076),
                   (foot,ankle_y-.043,.040,.049,.072),(foot,ankle_y,.061,.036,.041),
                   (knee,calf_y,.113,.044,.045),(knee,knee_y,knee_z+.006,.044,.047)],
                  'pewter' if knight else 'hide',8)
        shin.loft([(knee,calf_y,.113,.046,.048),(knee,calf_y-.008,.127,.045,.048)],'welt',8,OPEN)
        if knight:
            shin.jewel((knee,knee_y-.038,knee_z),(.044,.021,.038),'silver')
            xx=foot+s*.043
            braid(shin,[(xx,ankle_y-.074,.012),(xx,ankle_y-.064,.041),
                        (xx,ankle_y-.043,.062),(xx,ankle_y-.021,.033),
                        (xx,ankle_y-.020,.012),(xx,ankle_y-.074,.012)],.006,'gilt')


def human(mesh,kind,h):
    parent='Withers' if kind=='knight' else 'Root'
    mesh.bone('Chest',(0,0,h+.295),parent)
    mesh.bone('Head',(0,0,h+.530),'Chest')
    clothes(mesh.brush('Chest',h),kind)
    b=mesh.brush('Head',h)
    if kind=='knight':
        helmet(b)
    else:
        face(b,kind=='villager')
        (hood if kind=='archer' else broad_hat)(b)
        # Lift the chin into the isometric light while keeping the neck pivot at the collar.
        for index in mesh.groups['Head']:
            v=mesh.vertices[index]
            y,z=v.y,v.z-h-.535
            v.y=y*.990+z*.139-.017
            v.z=h+.544-y*.139+z*.990
    limbs(mesh,kind,h)


def ranger_tackle(mesh):
    bow=mesh.brush('Fore.L')
    # Bone pivots at the original nocks preserve the keyed bowstring draw.
    beam=[(.141,-.115,.005),(.160,-.102,.007),(.196,-.124,.009),
          (.263,-.160,.011),(.344,-.198,.014),(.425,-.210,.015),
          (.505,-.198,.014),(.585,-.160,.011),(.657,-.124,.009),
          (.692,-.103,.007),(.710,-.115,.005)]
    bow.loft([(.169,y,z,r,r*1.15) for z,y,r in beam],'bark',7)
    for name,z in (('UpperString',.710),('LowerString',.141)):
        mesh.bone(name,(.169,-.115,z),'Fore.L')
        mesh.brush(name).rod((.169,-.115,z),ARCHER_STRING_JOIN,.0028,.0028,'quill',4)
    bow.rod((.169,-.210,.391),(.169,-.210,.456),.018,.018,'welt',7)
    b=mesh.brush('Chest')
    p,q=Vector((-.027,.105,.286)),Vector((-.143,.113,.587))
    b.rod(p,q,.042,.056,'hide',9)
    for t,r in ((.06,.046),(.71,.055),(.95,.058)):
        b.rod(p.lerp(q,t-.024),p.lerp(q,t+.024),r,r,'gilt',9,OPEN)
    b.rod(p.lerp(q,.98),q+Vector((-.001,.002,.004)),.049,.050,'welt',9)
    for i in range(6):
        a=i*tau/6
        shaft=q+Vector((.029*cos(a),.029*sin(a),-.010))
        tip=shaft+Vector((-.042+.019*cos(a),.027*sin(a)+.009,.098+.020*sin(a+.5)))
        b.rod(shaft,tip,.004,.004,'bark',4)
        for s in (-1,1):
            pts=[tip+Vector(v) for v in ((.011,0,-.047),(s*.017+.006,.004,-.031),
                                         (s*.016,.004,.003),(0,0,-.012))]
            b.solid(pts,[(0,1,2,3)],'quill' if i%3 else 'madder')


def work_axe(b):
    # A weathered, silver-edged tool head with a warm ash haft.
    x=-.170
    b.loft([(x,-.071,.331,.015,.014),(x,-.101,.384,.013,.014),
            (x,-.141,.466,.012,.013),(x,-.180,.554,.016,.015),
            (x,-.211,.630,.018,.017)],'bark',7)
    curve=[(-.192,.604),(-.205,.645),(-.245,.643),(-.275,.649),(-.311,.674),
           (-.325,.648),(-.326,.620),(-.313,.589),(-.299,.580),(-.268,.607),(-.241,.611)]
    b.plate([(x,y,z) for y,z in curve],(.031,0,0),'steelblue')
    for s in (-1,1):
        xx=x+s*.0165
        b.solid([(xx,y,z) for y,z in ((-.306,.670),(-.311,.674),(-.325,.648),(-.326,.620),
                  (-.313,.589),(-.299,.580),(-.293,.588),(-.302,.613),(-.310,.636))],
                [(0,1,2,8),(8,2,3,7),(7,3,4,5,6)],'silver')
        b.jewel((xx,-.218,.627),(.003,.009,.005),'gilt')
