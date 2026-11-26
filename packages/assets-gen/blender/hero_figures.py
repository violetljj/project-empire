"""Hand-sculpted western characters in the starter units' original bind poses."""

from math import cos, sin, tau
from mathutils import Vector

from common_utils import make_pbr_material

OPEN = (False, False)
COLORS = {
    'wool': ('9b986a', 'cloth'), 'fern': ('49664c','cloth'), 'moss': ('667f53','cloth'),
    'oat': ('dbc697','cloth'), 'ochre': ('b38b50','cloth'), 'madder': ('853c37','cloth'),
    'hide': ('875333','leather'), 'welt': ('51382b','leather'), 'ebony': ('2c2727','hair'),
    'tan': ('c48b67','skin'), 'blush': ('ad7255','skin'), 'beard': ('60442f','hair'),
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


def face(b):
    # Separate jaw and temples, with sloped nose, cheeks, brow and recessed eye paint.
    b.loft([(0,-.019,.531,.044,.048),(0,-.016,.549,.064,.061),
            (0,-.012,.575,.080,.074),(0,-.007,.602,.084,.078),
            (0,-.002,.636,.081,.073),(0,.004,.655,.069,.060)],'tan',10,OPEN)
    b.solid([(-.012,-.080,.618),(.012,-.080,.618),(-.018,-.082,.578),
             (.018,-.082,.578),(0,-.104,.582)],[(0,1,4),(0,4,2),(4,1,3),(2,4,3)],'tan')
    for s in (-1,1):
        b.loft([(s*.076,0,.565,.010,.018),(s*.081,-.001,.581,.014,.020),
                (s*.076,0,.602,.010,.017)],'blush',6,OPEN)
        b.plate([(s*.019,-.082,.611),(s*.055,-.070,.619),
                 (s*.061,-.067,.610),(s*.022,-.081,.603)],(0,.002,0),'beard')
        b.jewel((s*.039,-.078,.601),(.010,.006,.006),'ebony')
    b.plate([(-.030,-.072,.560),(0,-.082,.565),(.031,-.072,.560),
             (.014,-.078,.556),(-.013,-.078,.556)],(0,.002,0),'blush')


def broad_hat(b):
    rings=[]
    for rx,ry,z in ((.065,.069,.645),(.135,.127,.640),(.142,.133,.647),
                    (.088,.082,.662),(.080,.073,.689),(.061,.059,.710),(.041,.038,.715)):
        rings.append([(rx*cos(i*tau/14),ry*sin(i*tau/14)+.005,
                       z+.009*cos(i*tau/14*2+.52)*rx/.14+.009*sin(i*tau/14)) for i in range(14)])
    b.sections(rings,'ochre',(False,True))
    b.loft([(0,.005,.662,.090,.085),(0,.006,.678,.086,.080)],'welt',12,OPEN)
    for s in (-1,1):
        b.loft([(s*.065,.014,.557,.021,.030),(s*.071,.008,.607,.026,.036),
                (s*.060,0,.641,.030,.035)],'beard',6,OPEN)
    b.loft([(0,-.021,.527,.036,.034),(0,-.037,.544,.054,.046),
            (0,-.033,.557,.061,.050)],'beard',8,OPEN)


def hood(b):
    # The opening runs from one jaw hinge, over the forehead, to the opposite hinge.
    opening=[(-.062,-.053,.541),(-.084,-.056,.569),(-.093,-.066,.607),(-.083,-.077,.638),
             (-.045,-.086,.656),(0,-.094,.666),(.045,-.086,.656),(.083,-.077,.638),
             (.093,-.066,.607),(.084,-.056,.569),(.062,-.053,.541)]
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
    b.loft([(0,.005,.305,.101,.080),(0,.003,.352,.100,.074),
            (0,.003,.386,.113,.082),(0,-.006,.445,.143,.093),
            (0,.001,.478,.148,.088),(0,.002,.500,.116,.074),(0,0,.522,.070,.059)],body,12)
    folded_skirt(b,knight,'madder' if knight else 'moss' if kind=='archer' else 'oat')
    b.loft([(0,.004,.339,.111,.088),(0,.004,.365,.108,.085)],'welt',12,OPEN)
    b.plate([(-.023,-.082,.342),(.023,-.082,.342),(.023,-.082,.365),(-.023,-.082,.365)],(0,.007,0),'gilt')
    b.loft([(0,0,.495,.085,.071),(0,0,.520,.073,.061),(0,0,.541,.052,.050)],'team',10,OPEN)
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
            drape(b,[[(-.084,-.077,.342),(0,-.089,.342),(.082,-.077,.342)],
                     [(-.090,-.102,.269),(0,-.116,.257),(.078,-.102,.272)],
                     [(-.071,-.107,.211),(.008,-.115,.205),(.060,-.110,.218)]],'hide')
            b.loft([(0,.076,.299,.068,.042),(0,.097,.321,.093,.066),
                    (0,.097,.419,.089,.062),(0,.091,.439,.075,.054)],'wool',8)
            for x in (-.045,.045):
                braid(b,[(x,.144,.307),(x,.159,.355),(x,.155,.408),(x,.135,.437)],.008,'hide')


def limbs(mesh,kind,h):
    knight=kind=='knight'
    for s,suffix in ((-1,'R'),(1,'L')):
        x=s*.133
        mesh.bone('Arm.'+suffix,(x,0,h+.470),'Chest')
        mesh.bone('Fore.'+suffix,(s*.153,-.034,h+.397),'Arm.'+suffix)
        arm,fore=[mesh.brush(n+'.'+suffix,h) for n in ('Arm','Fore')]
        arm.loft([(s*.152,-.031,.382,.038,.040),(s*.148,-.023,.409,.051,.056),
                  (s*.137,-.006,.453,.066,.062),(x,0,.481,.057,.056)],
                 'steelblue' if knight else 'oat' if kind=='villager' else 'moss',9)
        if knight:
            for i in range(3):
                arm.loft([(s*(.147-.005*i),-.007,.423+.020*i,.061+.005*i,.065+.004*i),
                          (s*(.142-.004*i),0,.450+.020*i,.054+.005*i,.061+.004*i)],
                         'silver' if i==2 else 'pewter',9,OPEN)
        hand=(s*.169,-.105,.419)
        if kind=='archer':
            hand=(.169,-.195,.419) if s==1 else (.060,-.125,.419)
        elbow=Vector((s*.153,-.033,.395))
        end=Vector(hand)
        fore.rod(elbow,end,.045,.026,'pewter' if knight else 'tan',8,OPEN)
        fore.rod(elbow.lerp(end,.25),elbow.lerp(end,.78),.042,.033,
                 'silver' if knight else 'hide',8,OPEN)
        fore.loft([(hand[0],hand[1],.398,.030,.027),(hand[0],hand[1]-.008,.420,.039,.032),
                   (hand[0],hand[1],.440,.027,.024)],'steelblue' if knight else 'tan',7)
        hip=s*(.099 if knight else .063)
        knee=s*(.163 if knight else .070)
        foot=s*(.174 if knight else .073)
        par='Withers' if knight else 'Root'
        mesh.bone('Thigh.'+suffix,(hip,0,h+.295),par)
        mesh.bone('Shin.'+suffix,(knee,-.022,h+.151),'Thigh.'+suffix)
        thigh,shin=[mesh.brush(n+'.'+suffix,h) for n in ('Thigh','Shin')]
        thigh.loft([(knee,-.028,.141,.043,.046),(knee,-.021,.180,.054,.053),
                    (hip,.000,.253,.068,.065),(hip,.002,.306,.064,.060)],'steelblue' if knight else 'wool',8)
        shin.loft([(foot,-.050,.002,.045,.070),(foot,-.052,.017,.051,.080),
                   (foot,-.048,.043,.052,.076),(foot,-.008,.063,.040,.044),
                   (knee,-.012,.119,.045,.050),(knee,-.024,.157,.049,.046)],'hide' if not knight else 'pewter',8)
        shin.loft([(knee,-.012,.117,.047,.051),(knee,-.015,.132,.049,.055)],'welt',8,OPEN)
        if knight:
            shin.jewel((knee,-.061,.149),(.049,.021,.048),'silver')
            shin.rod((foot-.039,-.051,.012),(foot+.039,-.051,.012),.012,.012,'gilt',5)


def human(mesh,kind,h):
    parent='Withers' if kind=='knight' else 'Root'
    mesh.bone('Chest',(0,0,h+.295),parent)
    mesh.bone('Head',(0,0,h+.530),'Chest')
    clothes(mesh.brush('Chest',h),kind)
    b=mesh.brush('Head',h)
    if kind=='knight':
        helmet(b)
    else:
        face(b)
        (hood if kind=='archer' else broad_hat)(b)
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
        mesh.brush(name).rod((.169,-.115,z),(.169,-.115,.425),.0028,.0028,'quill',4)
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
