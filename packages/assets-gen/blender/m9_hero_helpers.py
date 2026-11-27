"""Anatomy, fitted equipment and motion helpers for the M9 civilization heroes."""
from math import cos, pi, sin, tau

from mathutils import Vector
from gen_m9_organic_core import garment_bands, limb_rings, portrait
from hero_figures import OPEN, drape
from infantry_costumes import BOW, CAT, GUARD, WOLF, disk, feather
from infantry_regalia import painted_club

# Centres of the closed hands. Two-handed weapons use the line between palms.
FOOT_GRIPS = {
    BOW: ((-.082,-.111,.478),(.092,-.104,.498)),
    CAT: ((-.149,-.072,.401),(.137,-.096,.486)),
    WOLF: ((-.151,-.094,.487),(.152,-.078,.423)),
    GUARD: ((-.085,-.123,.489),(.103,-.144,.552)),
}


def garment(brush, courses, pigments, sides=14, folds=0):
    """A connected shell with narrow piping, waist suppression and weighted pleats."""
    rings=[]
    for z,w,d,flute in courses:
        row=[]
        for i in range(sides):
            a=tau*i/sides
            f=flute*cos(folds*a+.33) if folds else 0
            row.append(((w+f)*cos(a),.003+(d+f)*sin(a), z+abs(flute)*.55*sin(3*a)))
        rings.append(row)
    garment_bands(brush,rings,pigments)


def belt(chest, color='welt'):
    garment(chest,[(.445,.083,.066,0),(.450,.084,.068,0),(.475,.082,.065,0),
                   (.480,.081,.064,0)],['gilt',color,'gilt'],10)
    for w,h,y,tag in ((.017,.012,-.069,'gilt'),(.011,.008,-.071,color)):
        chest.solid([(-w,y,.461-h),(w,y,.461-h),(w,y,.461+h),(-w,y,.461+h)],[(0,1,2,3)],tag)


def skirt(chest, hem, color, trim):
    garment(chest,[(hem,.104,.081,.005),(hem+.009,.103,.081,.005),
                   (.355,.095,.074,.003),(.405,.093,.071,.002),(.457,.081,.062,0)],
             [trim,color,color,color],12,5)


def apron(chest, half, hem, kind):
    # The flat embroidery follows the pleats and sits above the outer skirt.
    for s in (-1,1):
        def cloth(u,v):
            width=half*(1+.17*v)
            depth=.068+.019*v+.004*cos(2*pi*u)*v-.009*u*u
            return (u*width,s*depth+.003,.450+v*(hem-.450)+.007*u*u*v)
        columns=(-1,-.76,-.08,0,.08,.76,1) if kind==WOLF else (-1,-.87,-.43,0,.43,.87,1)
        rows=[[cloth(u,v) for u in columns] for v in (0,.30,.68,.96,1)]
        for j,(a,b) in enumerate(zip(rows,rows[1:])):
            for k in range(6):
                color='quill' if kind==WOLF and k in (0,5) else 'ochre' if k in (0,5) or j==3 else 'team'
                if kind==WOLF and k in (2,3):
                    color='welt'
                chest.fabric([a[k:k+2],b[k:k+2]],color,s<0)
        if kind==WOLF or s>0:
            continue
        if kind==CAT:
            motif=[(-.63,.65),(.57,.65),(.57,.73),(.08,.73),(.08,.80),(-.49,.80)]
        else:
            motif=[(-.62,.85),(-.22,.69),(-.08,.75),(.17,.57),(.60,.81),
                   (.15,.67),(-.05,.79),(-.24,.76)]
        seam=[Vector(cloth(u,v))+Vector((0,s*.002,0)) for u,v in motif]
        chest.solid(seam,[tuple(range(len(seam)))],'ochre')


def shoulder_plates(brush, origin, sign, count, plate, rim):
    """Overlapping lames centred on the deltoid, descending along the arm."""
    for j in range(count):
        t=j/max(count-1,1)
        x,y,z=origin+Vector((sign*(.001+.015*t),0,-.039*t))
        w,d=.042-.004*t,.051-.007*t
        def loop(f,h):
            return [(x+w*f*cos(a),y+d*f*sin(a),z+h-.010*sign*cos(a))
                    for a in (tau*i/8 for i in range(8))]
        garment_bands(brush,[loop(1.03,-.009),loop(1.03,-.003),loop(.52,.023)],
                      [rim,plate],cap=j==0)


def phoenix_helmet(head):
    head.loft([(0,.002,.747,.058,.061),(0,.003,.753,.064,.066),
               (0,.007,.771,.059,.060),(0,.008,.795,.041,.045),
               (0,.009,.805,.018,.023)],'pitch',14,(False,True))
    head.loft([(0,.002,.749,.064,.066),(0,.003,.753,.065,.067)],'gilt',14,OPEN)
    for s in (-1,1):
        cheek=[(s*.049,-.036,.748),(s*.060,.029,.749),(s*.058,.033,.692),
               (s*.049,.006,.685),(s*.047,-.028,.708)]
        head.plate(cheek,(s*.005,0,0),'pitch')
        for j in range(3):
            feather(head,(s*(.051+.003*j),-.026,.748),
                    (s*(.068+.010*j),.015+.012*j,.763+.021*j),
                    .009,'gilt',(.34,s*.94,0))
    tip=Vector((0,.009,.805))
    head.jewel(tip,(.013,.015,.014),'gold')
    for j in (-1,0,1):
        path=[(0,.010,.804,.006),(.003,.010,.827,.012),(.002,.042,.846,.016),
              (0,.078,.834,.015),(0,.107,.790,.012),(.003,.127,.762,.003)]
        points=[(x+j*r*.65,y,z-abs(j)*.004,r*.77,r) for x,y,z,r in path]
        head.loft(points,'plume' if j else 'madder',6,OPEN)


def repeating_bow(mesh):
    p,q=(Vector(v) for v in FOOT_GRIPS[BOW])
    along=(q-p).normalized()
    cross=along.cross(Vector((0,0,1))).normalized()
    up=cross.cross(along).normalized()
    h=mesh.brush('Fore.R')
    def point(t,w,z):
        return p+along*t+cross*w+up*z
    def box(a,b,w,lo,hi,tag):
        ring=[point(v,w*k,lo) for v,k in ((a,-1),(b,-1),(b,1),(a,1))]
        h.sections([ring,[pt+up*(hi-lo) for pt in ring]],tag)
    box(-.097,.266,.013,-.012,.009,'wood')
    box(-.027,.128,.021,.010,.055,'wood')
    for t in (-.028,.112):
        box(t,t+.009,.023,.008,.059,'bronze')
    box(-.028,.128,.023,.054,.059,'gilt')
    for s in (-1,1):
        limb=[point(.253,0,.009),point(.241,s*.072,.013),point(.194,s*.133,.020)]
        h.rod(limb[0],limb[1],.010,.008,'wood',6,OPEN)
        h.rod(limb[1],limb[2],.008,.004,'wood',6)
        h.rod(limb[2],point(.08,0,.021),.0016,.0016,'quill',4,OPEN)


def crossbowman(mesh,chest,head):
    skirt(chest,.286,'steelblue','gilt')
    apron(chest,.047,.234,BOW)
    # Articulated split skirt under the short waistbelt: the open centre reveals the cloth.
    for s in (-1,1):
        for tier in range(3):
            z=.329+tier*.037
            a=[(s*.049,-.063,z),(s*.088,-.044,z+.008),(s*.104,.007,z+.015),
               (s*.091,.045,z+.009)]
            b=[(x*.935,y*.92,h+.036) for x,y,h in a]
            chest.fabric([a,[(x,y,h+.003) for x,y,h in a]],'gilt',s<0)
            chest.fabric([[(x,y,h+.003) for x,y,h in a],b],'steelblue' if tier%2 else 'pewter',s<0)
    chest.loft([(0,.002,.616,.099,.073),(0,0,.633,.100,.070),
                (0,.001,.655,.052,.049)],'team',12,OPEN)
    for tier in range(3):
        for j in range(7):
            a=-pi+.24+(j+.30*(tier%2))*.435
            w,d,z=.090+.005*tier,.072+.003*tier,.506+.029*tier
            center=Vector((w*cos(a),d*sin(a)-.003,z))
            span=Vector((-sin(a),cos(a),0))*.013
            rise=Vector((0,0,.015))
            chest.solid([center-span,center,center+rise,center+span,center+rise*.32],
                        [(0,1,2),(1,2,3),(0,4,3)],'pewter')
    for s,side in ((-1,'R'),(1,'L')):
        shoulder_plates(mesh.brush('Arm.'+side),mesh.bones['Arm.'+side][0],s,3,'lacquer','gilt')
    belt(chest)
    phoenix_helmet(head)
    p,q=Vector((-.073,.064,.414)),Vector((.073,.078,.623))
    chest.rod(p,q,.023,.025,'wood',8)
    chest.rod(q-(q-p)*.09,q,.027,.027,'gilt',8,OPEN)
    for i in range(4):
        base=q+Vector(((i-1.5)*.011,0,-.009))
        chest.rod(base,base+Vector((.011,.008,.048+.003*(i%2))),.0025,.003,'reed',5)
    repeating_bow(mesh)

def paint_jaguar_pelt(model,profiles):
    # Print irregular rosettes into the existing embedded fur swatch. Interpolated
    # UVs hold the markings against the cheeks and shoulders even through a fall.
    import bpy
    import numpy as np
    from math import ceil, sqrt
    from pbr_craft import GUTTER

    kinds=sorted(set(profiles)-{'team','amber'})
    index=kinds.index('fur')
    image=bpy.data.images[model.name+' Albedo']
    size=image.size[0]
    cols=ceil(sqrt(len(kinds)))
    cell=size//cols
    d=cell-2*GUTTER
    rows,columns=np.indices((d,d))
    y,x=(rows+.5)/d,(columns+.5)/d
    rng=np.random.default_rng(577)
    dye=np.ones((d,d))
    for row in range(5):
        for col in range(7):
            cx=(col+.28+.42*(row%2)+rng.uniform(-.13,.13))/7
            cy=(row+.5+rng.uniform(-.18,.18))/5
            dx=((x-cx+.5)%1-.5)*7*rng.uniform(.91,1.1)
            dy=((y-cy+.5)%1-.5)*5*rng.uniform(.93,1.13)
            angle=np.arctan2(dy,dx)+rng.uniform(-3,3)
            r=np.hypot(dx,dy)+.032*np.sin(3*angle)+.016*np.sin(7*angle)
            rim=.26+.012*np.sin(4*angle)
            edge=np.clip((rim+.07-r)*17,0,1)*np.clip((r-.095)*13,0,1)
            breaks=np.clip((np.sin(angle*2+.7)+1)*1.95,0,1)
            pigment=np.clip((.27-r)*5,0,.61)
            dye=np.minimum(dye,1-.83*np.maximum(pigment,edge*(.27+.73*breaks)))
    pixels=np.empty(size*size*4,dtype=np.float32)
    image.pixels.foreach_get(pixels)
    tile=pixels.reshape(size,size,4)[index//cols*cell:(index//cols+1)*cell,
                                      index%cols*cell:(index%cols+1)*cell,:3]
    tile*=np.pad(dye,GUTTER,mode='wrap')[:,:,None]
    image.pixels.foreach_set(pixels)
    image.pack()

def jaguar_cowl(head):
    # Cat brow sits above the man's brow; the fangs frame his temples and leave his jaw exposed.
    head.loft([(0,.006,.739,.057,.054),(0,.006,.756,.065,.064),
               (0,.010,.776,.065,.065),(0,.012,.798,.055,.056),
               (0,.016,.815,.036,.042),(0,.020,.819,.013,.019)],'leopard',12,(False,True))
    for s in (-1,1):
        x=s*.049
        head.loft([(x,.027,.791,.012,.014),(x+s*.008,.029,.807,.019,.014),
                   (x+s*.010,.029,.820,.017,.012),(x+s*.011,.028,.825,.010,.007)],
                  'leopard',7,(False,True))
        head.jewel((x+s*.009,.016,.816),(.010,.006,.011),'welt')
        x=s*.023
        head.loft([(x,-.054,.749,.018,.020),(x,-.061,.755,.028,.024),
                   (x,-.060,.768,.025,.025),(x,-.052,.778,.017,.017)],'ochre',8,(False,True))
        head.rod((s*.039,-.072,.753),(s*.042,-.073,.723),.007,.0012,'quill',6)
        head.jewel((s*.043,-.048,.783),(.013,.008,.008),'ebony')
        head.jewel((s*.043,-.054,.783),(.006,.004,.004),'sun')
    head.jewel((0,-.079,.766),(.015,.011,.009),'ebony')
    head.loft([(0,.043,.658,.041,.025),(0,.048,.694,.049,.022),
               (0,.042,.754,.060,.035)],'leopard',9,OPEN)


def jaguar(mesh,chest,head):
    skirt(chest,.279,'leopard','ochre')
    apron(chest,.034,.234,CAT)
    rings=[]
    for r,(w,d,z) in enumerate(((.044,.040,.661),(.098,.068,.645),(.143,.080,.608))):
        ring=[]
        for i in range(22):
            a=tau*i/22
            hem=.016*(i%2)-.012*sin(a) if r==2 else 0
            ring.append((w*cos(a),.004+d*sin(a),z+hem))
        rings.append(ring)
    chest.sections(rings,'leopard',OPEN)
    for i in range(12):
        a=tau*(i+.35)/12
        feather(chest,(.112*cos(a),.005+.068*sin(a),.632),
                (.145*cos(a),.004+.083*sin(a),.588+.010*cos(3*a)),.014,'leopard',(-sin(a),cos(a),0))
    garment(chest,[(.436,.086,.065,.001),(.445,.086,.066,0),(.457,.083,.065,.001),
                   (.470,.082,.063,0),(.478,.080,.062,0)],['team','indigo','team','team'])
    for i in range(7):
        a=-pi+.30+i*.42
        chest.jewel((.087*cos(a),.004+.075*sin(a),.622+.016*(1+sin(a))),(.012,.007,.014),'gilt')
    chest.jewel((0,-.079,.600),(.025,.008,.030),'sun')
    first=len(mesh.vertices)
    jaguar_cowl(head)
    # The bent upper jaw sits clear of the human eye line at the steep RTS camera angle.
    for v in mesh.vertices[first:]:
        lift=min(1,max(0,(-v.y-.014)/.044))
        v.z+=.023*lift
        v.y+=.009*lift
    for s in (-1,1):
        head.jewel((s*.057,-.015,.691),(.011,.009,.013),'gold')
    left=mesh.brush('Fore.L')
    p=Vector(FOOT_GRIPS[CAT][1])+Vector((.016,-.022,-.006))
    disk(left,p,.108,.20,'plume',16)
    for j in range(-3,4):
        t=j/3
        root=p+Vector((t*.063,.012*t,-.057))
        feather(left,root,root+Vector((.023*t,-.006,-.113+.036*abs(t))),.016,'teal' if j%2 else 'jade')
    for i in range(15):
        a=tau*i/15
        radial=Vector((cos(a),.20*cos(a),sin(a)))
        c=p+Vector((0,-.022,0))
        feather(left,c+radial*.028,c+radial*.093,.017,'teal' if i%2 else 'jade',(-sin(a),0,cos(a)))
    disk(left,p+Vector((0,-.043,0)),.035,.20,'sun',10)
    painted_club(mesh.brush('Fore.R'),FOOT_GRIPS[CAT][0])


def axe(brush,grip,s,raised):
    up=Vector((s*.25,-.17,1 if raised else -.97)).normalized()
    side=Vector((s,0,0))
    side=(side-up*up.dot(side)).normalized()
    normal=side.cross(up).normalized()
    center=grip+up*(.168 if raised else .145)
    brush.rod(grip-up*.061,center+up*.019,.009,.010,'wood',6)
    brush.rod(grip-up*.042,grip+up*.042,.011,.011,'team',7,OPEN)
    brush.rod(center-up*.020,center+up*.016,.015,.014,'steelblue',7,OPEN)
    # A bright crescent bevel and three dark engraved strokes, visible in profile.
    contour=[(-.011,-.017),(.017,-.021),(.047,-.017),(.073,-.004),(.092,.020),
             (.101,.055),(.097,.082),(.083,.099),(.072,.066),(.056,.045),
             (.034,.029),(.015,.024),(-.011,.020)]
    outer=[center+side*x+up*z for x,z in contour]
    brush.plate(outer,normal*.012,'pewter')
    for face in (-1,1):
        def point(x,z):
            return center+side*x+up*z+normal*(face*.007)
        blade=[point(x,z) for x,z in contour[2:9]]+[point(x,z) for x,z in
                                                      ((.086,.072),(.091,.049),(.081,.020),(.063,.004))]
        brush.solid(blade,[tuple(range(len(blade)))],'silver')
        for j in range(3):
            x,z=.029+.018*j,.003+.007*j
            brush.solid([point(x-.008,z),point(x,z+.009),point(x+.008,z+.004),point(x,z+.003)],
                        [(0,1,3),(1,2,3)],'pitch')


def wolf_mantle(chest):
    # Mottled longer guard hairs break the outline at the deltoids; the throat stays open.
    rows=[]
    for w,d,z,drop in ((.044,.041,.663,.008),(.086,.061,.655,.007),
                       (.133,.077,.632,.017),(.151,.086,.592,.045)):
        row=[]
        for j in range(15):
            a=-1.28+(pi+2.56)*j/14
            row.append((w*cos(a),.005+d*sin(a),z-drop*max(0,sin(a))+.004*cos(7*a)))
        rows.append(row)
    chest.fabric(rows,'fur',True)
    for r in (0,1):
        for j in range(12):
            a=-1.12+(pi+2.24)*(j+.26*r)/11.5
            cc,ss=cos(a),sin(a)
            feather(chest,((.091+.029*r)*cc,.005+(.062+.012*r)*ss,.654-.013*r),
                    ((.141+.010*r)*cc,.006+(.085+.009*r)*ss,.608-.025*r-.034*max(0,ss)+.008*cos(5*a)),
                    .014+.002*r,('fur','smoke','oat','fur')[(j+2*r)%4],(-ss,cc,0))
    x=-.096
    chest.loft([(x,-.044,.605,.027,.037),(x,-.056,.628,.039,.047),
                (x,-.049,.652,.038,.040),(x,-.044,.666,.024,.023)],'fur',7)
    chest.loft([(x,-.094,.607,.017,.024),(x,-.089,.616,.023,.029),
                (x,-.073,.633,.027,.024)],'fur',6)
    chest.jewel((x,-.117,.613),(.014,.008,.009),'ebony')
    for s in (-1,1):
        p=[(x+s*.009,-.047,.656),(x+s*.033,-.048,.653),
           (x+s*.043,-.027,.684),(x+s*.020,-.024,.662)]
        chest.solid(p,[(0,1,2),(0,2,3),(1,3,2)],'smoke')
        chest.jewel((x+s*.026,-.087,.637),(.006,.004,.004),'ebony')


def berserker(mesh,chest,head):
    skirt(chest,.292,'hide','welt')
    apron(chest,.048,.230,WOLF)
    # Front surcoat remains visible inside the parted pelt.
    rows=[[(u*w,y+.012*u*u,z) for u in (-1,-.85,0,.85,1)] for z,w,y in
          ((.646,.056,-.049),(.594,.064,-.077),(.537,.047,-.071),(.465,.048,-.066))]
    for r,t in zip(rows,rows[1:]):
        for i in range(4):
            chest.fabric([r[i:i+2],t[i:i+2]],'quill' if i in (0,3) else 'team',True)
    belt(chest)
    wolf_mantle(chest)
    head.loft([(0,.003,.742,.061,.063),(0,.005,.759,.062,.064),
               (0,.006,.785,.050,.053),(0,.009,.800,.030,.035),
               (0,.008,.807,.009,.010)],'pewter',10,(False,True))
    head.loft([(0,.003,.741,.062,.064),(0,.004,.752,.064,.065)],'steelblue',10,OPEN)
    for s in (-1,1):
        head.plate([(s*.055,-.024,.752),(s*.060,.023,.750),(s*.057,.020,.705),
                    (s*.048,.008,.697),(s*.051,-.022,.715)],(s*.004,0,0),'pewter')
        locks=[(s*(.019+.003*sin(i*2)),-.063-.004*sin(i),z,r,.010) for i,(z,r) in enumerate(
               ((.601,.004),(.611,.010),(.630,.010),(.646,.014),(.663,.011),(.677,.017),(.686,.014)))]
        head.loft(locks,'chestnut',6)
        head.loft([(s*.019,-.063,.613,.010,.011),(s*.019,-.064,.620,.011,.013)],'ochre',6,OPEN)
    head.plate([(-.006,-.060,.751),(.006,-.060,.751),(.005,-.073,.726),
                (0,-.072,.718),(-.005,-.072,.726)],(0,.004,0),'pewter')
    for side,sign,grip in zip(('R','L'),(-1,1),FOOT_GRIPS[WOLF]):
        fore=mesh.brush('Fore.'+side)
        elbow=mesh.bones['Fore.'+side][0]
        hand=Vector(grip)
        fore.rod(elbow.lerp(hand,.41),elbow.lerp(hand,.76),.032,.022,'welt',6,OPEN)
        for t,r in ((.42,.033),(.70,.025)):
            fore.rod(elbow.lerp(hand,t),elbow.lerp(hand,t+.045),r,r-.001,'pewter',6,OPEN)
        axe(fore,hand,sign,sign<0)

def kettle_hat(head):
    rings=[]
    for w,d,z,lift in ((.095,.084,.747,.014),(.094,.084,.751,.014),
                        (.061,.059,.758,.004),(.059,.058,.770,.002),
                        (.046,.049,.790,0),(.025,.031,.803,0),(.007,.009,.805,0)):
        rings.append([(w*cos(a),.005+d*sin(a),z+lift*(.57*cos(a)-1.1*sin(a)))
                      for a in (j*tau/14 for j in range(14))])
    garment_bands(head,rings,['gilt','steelblue','pewter','steelblue','steelblue','steelblue'],True)
    # Thick quill and two flowing rows of vanes, viewed both above and below.
    centers=[Vector(p) for p in ((-.048,-.017,.765),(-.064,-.024,.807),
              (-.094,-.018,.834),(-.127,-.012,.836),(-.157,-.003,.821),
              (-.174,.004,.795),(-.178,.008,.773))]
    width=(.003,.023,.034,.040,.034,.019,.002)
    rows=[]
    for i,(p,w) in enumerate(zip(centers,width)):
        tangent=centers[min(i+1,6)]-centers[max(0,i-1)]
        span=tangent.cross(Vector((0,1,0))).normalized()*w
        rows.append([p-span,p+Vector((0,-.011,.002)),p+span,p+Vector((0,.010,0))])
    head.sections(rows,'team')
    for j in range(1,6):
        feather(head,rows[j-1][1],rows[j][2]+Vector((-.005,0,-.006)),.006,'indigo',(0,.7,1))
    head.jewel(centers[0],(.010,.008,.012),'gold')


def gun(brush,p,q):
    axis=(q-p).normalized()
    cross=Vector((0,-1,0))
    cross=(cross-axis*axis.dot(cross)).normalized()
    up=axis.cross(cross).normalized()
    if up.z<0:
        up.negate()
    stock=[]
    for t,w,top,base in ((-.149,.010,.009,-.027),(-.120,.013,.013,-.026),
                         (.018,.010,.008,-.012),(.049,.010,.012,-.008)):
        stock.append([p+axis*t+cross*(w*x)+up*z for x,z in
                      ((-.6,top),(.6,top),(1,top*.42),(.80,base),(-.8,base),(-1,top*.42))])
    brush.sections(stock,'wood')
    def courses(rows,tags,sides):
        for (a,ra),(b,rb),tag in zip(rows,rows[1:],tags):
            brush.rod(p+axis*a,p+axis*b,ra,rb,tag,sides,(a==rows[0][0],False))
    rows=[(.035,.013),(.042,.018),(.054,.018),(.055,.015),(.149,.017),(.151,.020),
          (.163,.020),(.165,.017),(.249,.018),(.251,.022),(.263,.023),(.266,.020),
          (.302,.021),(.330,.028),(.334,.028),(.334,.019)]
    materials=['gilt','bronze','bronze','pitch','bronze','gilt','bronze',
               'pitch','bronze','gilt','bronze','pitch','bronze','gilt','gold']
    courses(rows,materials,7)
    brush.rod(p+axis*.332,p+axis*.333,.019,.019,'pitch',7,(False,True))


def cannoneer(mesh,chest,head):
    skirt(chest,.304,'team','gilt')
    # Central ridge and fauld finish the breastplate just above the belt.
    garment(chest,[(.618,.101,.067,0),(.633,.084,.054,0),(.646,.047,.039,0)],
            ['silver','gilt'],12)
    for z,w,d in ((.481,.080,.059),(.496,.083,.062)):
        garment(chest,[(z,w+.003,d+.003,0),(z+.013,w,d,0)],['pewter'],10)
    # The forged plate curves around both flanks, climbing into the armholes.
    # Its raised medial ridge continues down to the overlapping fauld.
    rows=[]
    for z,w,d in ((.502,.082,.063),(.547,.094,.074),(.594,.104,.081),(.621,.100,.071)):
        rows.append([(w*sin(a),.002-d*cos(a)-.006*max(0,1-abs(2*a)),z+.005*(1-cos(a)))
                     for a in (-1.47,-1.0,-.53,0,.53,1.0,1.47)])
    chest.fabric(rows,'silver')
    for s in (-1,1):
        y=-.066
        tasset=[(s*.022,y,.446),(s*.077,y+.016,.442),(s*.094,-.057,.356),
                (s*.069,-.074,.338),(s*.030,-.078,.347)]
        chest.plate(tasset,(0,.006,0),'gilt')
        ctr=sum((Vector(p) for p in tasset),Vector())/len(tasset)
        inner=[ctr+(Vector(p)-ctr)*.85+Vector((0,-.004,0)) for p in tasset]
        chest.plate(inner,(0,.004,0),'pewter')
    belt(chest)
    for sign in (-1,1):
        anchors=[(-.077,.044,.640),(-.052,.070,.611),(-.006,.080,.564),
                 (.043,.067,.510),(.071,.044,.473)]
        drape(chest,[[(x-.008,sign*(y+.003),z-.008),(x+.008,sign*(y+.003),z+.008)]
                     for x,y,z in anchors],'welt')
    for i in range(4):
        p=Vector((-.060+.029*i,-.071-.007*sin(pi*i/3),.577-.025*i))
        d=Vector((.015,-.004,.036))
        chest.rod(p,p+d*.65,.008,.009,'hide',6,OPEN)
        chest.rod(p+d*.60,p+d,.010,.009,'gold',6,(False,True))
    for s,side,grip in zip((-1,1),('R','L'),FOOT_GRIPS[GUARD]):
        upper=mesh.brush('Arm.'+side)
        fore=mesh.brush('Fore.'+side)
        shoulder=mesh.bones['Arm.'+side][0]
        elbow=mesh.bones['Fore.'+side][0]
        wrist=Vector(grip)
        # Wide sleeves bunch at the elbow; read as cloth between the plate and wrist.
        rows=[]
        for t,w in ((.12,.034),(.37,.043),(.67,.042),(.92,.029)):
            center=shoulder.lerp(elbow,t)
            rows.append([center+Vector((w*cos(a),w*1.10*sin(a),.004*s*cos(a)))
                         for a in (j*tau/12 for j in range(12))])
        for j,(r,t) in enumerate(zip(rows,rows[1:])):
            for i in range(12):
                k=(i+1)%12
                upper.fabric([[r[i],r[k]],[t[i],t[k]]],'oat' if i%3==0 else 'team',True)
        shoulder_plates(upper,shoulder,s,2,'pewter','gilt')
        fore.rod(elbow.lerp(wrist,.50),elbow.lerp(wrist,.75),.030,.024,'oat',8,OPEN)
    kettle_hat(head)
    for s in (-1,1):
        head.rod((s*.008,-.058,.702),(s*.027,-.061,.698),.005,.006,'ebony',6)
        head.rod((s*.027,-.061,.698),(s*.042,-.058,.704),.006,.001,'ebony',5)
    gun(mesh.brush('Fore.R'),*(Vector(p) for p in FOOT_GRIPS[GUARD]))


def dress_foot(mesh, kind):
    recipes={BOW:crossbowman,CAT:jaguar,WOLF:berserker,GUARD:cannoneer}
    recipes[kind](mesh,mesh.brush('Chest'),mesh.brush('Head'))


def dress_person(mesh,kind):
    from gen_m9_core_military import foot_legs

    mesh.bone('Root',(0,0,0))
    mesh.bone('Chest',(0,.004,.391),'Root')
    mesh.bone('Head',(0,0,.650),'Chest')
    # M9 skirmisher sandals have exposed insteps and wrapped ankles.
    foot_legs(mesh,'skirmisher' if kind == 'jaguar_warrior' else 'spearman')
    for group in ('Thigh.R','Thigh.L','Shin.R','Shin.L'):
        mesh.bones[group][0].z *= 1.04
        for i in mesh.groups[group]:
            mesh.vertices[i].z *= 1.04
    chest = mesh.brush('Chest')
    tag = {'jaguar_warrior':'complexion','repeater_crossbowman':'steelblue',
           'frost_berserker':'welt','hand_cannoneer_guard':'pewter'}[kind]
    thickness = 1.04 if kind == 'frost_berserker' else 1.
    levels = [(.370,.076,.050,.007),(.406,.091,.063,.006),(.448,.083,.058,.003),
              (.473,.074,.055,.001),(.512,.080,.061,-.001),(.557,.097,.069,-.004),
              (.591,.102,.074,-.004),(.615,.102,.060,.002),(.634,.064,.047,.004),
              (.642,.034,.034,.005)]
    body_sides = 12
    if kind == 'hand_cannoneer_guard':
        # The closed cuirass and tassets enclose the doublet. Retain its neckline
        # and the silhouette at the armholes, with a light lining underneath.
        levels = [levels[i] for i in (0,3,7,9)]
        body_sides = 8
    rings = []
    for z,rx,depth,y in levels:
        # Flatten the sternum between the raised pectorals; let the lower ribs
        # converge into the obliques. The back stays round over the scapulae.
        pectoral = max(0,1-abs(z-.580)/.063)
        row = []
        for j in range(body_sides):
            a = tau*j/body_sides
            side,front = cos(a),max(0,-sin(a))
            pec = pectoral * front * (.002-.012*abs(side))
            row.append((rx*thickness*side,y+depth*sin(a)+pec,
                        z-.009*pectoral*front*(1-abs(side))))
        rings.append(row)
    chest.sections(rings,tag,(True,False))
    chest.loft([(0,.004,.620,.041,.035),(0,.005,.648,.034,.032),
                (0,.003,.675,.032,.031)],'complexion',10,OPEN)
    foot_arms(mesh,kind)
    foot_portrait(mesh,kind)
    dress_foot(mesh,kind)
    return mesh


def foot_portrait(mesh, kind):
    # The M9 portrait's canonical chin and scalp lie at .834 and 1.000.
    first = len(mesh.faces)
    portrait(mesh,'archer')
    if kind in ('jaguar_warrior','repeater_crossbowman'):
        kept = [i for i in range(first,len(mesh.faces))
                if mesh.face_materials[i] != 'beard_brown'
                or max(mesh.vertices[v].z for v in mesh.faces[i]) > .922]
        mesh.faces[first:] = [mesh.faces[i] for i in kept]
        mesh.face_materials[first:] = [mesh.face_materials[i] for i in kept]
    skull = mesh.brush('Head')
    skull.loft([(0,.004,.953,.070,.067),(0,.005,.978,.060,.053),
                (0,.006,.994,.036,.032),(0,.006,1.0,.015,.013)],'complexion',10,(False,True))
    width = {'jaguar_warrior':1.01,'repeater_crossbowman':.94,'frost_berserker':1.04,
             'hand_cannoneer_guard':.98}[kind]
    for i in mesh.groups['Head']:
        p = mesh.vertices[i]
        p *= .8
        p.x *= width


def foot_arms(mesh, kind):
    for i,(side,name) in enumerate(((-1,'R'),(1,'L'))):
        shoulder = Vector((side*.110,.002,.627))
        grip = Vector(FOOT_GRIPS[kind][i])
        direction = (grip-shoulder).normalized()
        reach = (grip-shoulder).length
        # Bend the elbow to meet the prop, keeping both long bones the same
        # length across all four poses.
        humerus, forearm = .134,.118
        along = (humerus**2-forearm**2+reach**2)/(2*reach)
        outward = Vector((side*.75,.85,-.20))
        outward = (outward-direction*outward.dot(direction)).normalized()
        elbow = shoulder + direction*along + outward*max(0,humerus**2-along**2)**.5
        mesh.bone('Arm.'+name,shoulder,'Chest')
        mesh.bone('Fore.'+name,elbow,'Arm.'+name)
        arm,fore = mesh.brush('Arm.'+name),mesh.brush('Fore.'+name)
        tag = {'jaguar_warrior':'complexion','repeater_crossbowman':'indigo',
               'frost_berserker':'welt','hand_cannoneer_guard':'team'}[kind]
        limb_rings(arm,shoulder,elbow,[(-.04,.025,.025),(.16,.034,.035),
                   (.46,.031,.034),(.76,.024,.027),(1.015,.020,.022)],tag,8,(True,False))
        limb_rings(fore,elbow,grip,[(-.030,.021,.022),(.18,.026,.027),(.43,.024,.025),
                   (.78,.016,.019),(1,.013,.016)],'complexion',8,(True,False))
        x,y,z=grip
        fore.loft([(x,y+.001,z-.018,.012,.012),(x,y,z-.010,.018,.015),
                   (x,y-.001,z+.006,.019,.016),(x,y+.005,z+.018,.013,.013)],
                  'complexion',7)
        fore.rod((x-side*.009,y-.004,z+.010),(x-side*.015,y-.014,z-.001),
                 .008,.005,'warm_skin',5)


def draw_string(rig, hands, seat):
    """Solve the two bowstring halves against the new archer's drawing fingers."""
    import bpy
    from mathutils import Matrix
    bones = rig.pose.bones
    bow,hand = bones['Fore.L'],bones['Fore.R']
    grip = rig.data.bones['Root'].head_local + Vector((0,0,seat))
    tips = [bones[n] for n in ('UpperString','LowerString')]
    middle = (tips[0].bone.head_local+tips[1].bone.head_local)*.5
    at_rest = bow.bone.matrix_local.inverted() @ middle
    fingers = hand.bone.matrix_local.inverted() @ (grip+hands['R'])
    rig.animation_data.action = bpy.data.actions['attack']
    for frame in range(1,34):
        bpy.context.scene.frame_set(frame)
        t = min(1,max(0,(frame-1)/11)) if frame<=18 else 0.
        target = (bow.matrix @ at_rest).lerp(hand.matrix @ fingers,t*t*(3-2*t))
        for tip in tips:
            rest = tip.bone.matrix_local.inverted() @ middle
            basis = bow.matrix @ bow.bone.matrix_local.inverted() @ tip.bone.matrix_local
            pull = basis.inverted() @ target
            tip.rotation_quaternion = rest.rotation_difference(pull)
            tip.scale = (1,1,pull.length/rest.length)
            tip.keyframe_insert(data_path='rotation_quaternion',frame=frame,group=tip.name)
            tip.keyframe_insert(data_path='scale',frame=frame,group=tip.name)
    rig.animation_data.action = None
    for bone in bones:
        bone.matrix_basis = Matrix.Identity(4)


def ground_steps(rig, model, mounted, kind):
    """Bake vertical support from the finished shoe soles or hooves for each step."""
    import bpy
    from mathutils import Matrix
    joints = ([name+side+'.lower' for name in ('Front','Hind') for side in ('.R','.L')]
              if mounted else ['Shin.R','Shin.L'])
    contacts = {model.vertex_groups[name].index for name in joints}
    soles = [v.index for v in model.data.vertices if v.co.z<.045 and
             any(g.group in contacts and g.weight>.5 for g in v.groups)]
    actions = ('walk','attack') if kind in (BOW,GUARD) else ('walk',)
    scene = bpy.context.scene
    root = rig.pose.bones['Root']
    for name in actions:
        action = bpy.data.actions[name]
        rig.animation_data.action = action
        first,last = map(int,action.frame_range)
        heights = []
        for frame in range(first,last+1):
            scene.frame_set(frame)
            posed = model.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
            heights.append(root.location.z-min(posed.vertices[i].co.z for i in soles))
        for frame,height in enumerate(heights,first):
            root.location.z = height
            root.keyframe_insert(data_path='location',index=2,frame=frame,group='Root')
        rig.animation_data.action = None
        for bone in rig.pose.bones:
            bone.matrix_basis = Matrix.Identity(4)
    scene.frame_set(1)
