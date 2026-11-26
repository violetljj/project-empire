"""Dress six original tabletop figures on a common articulated 0.78 m human skeleton."""

from math import cos, pi, sin, tau

from mathutils import Vector
from mathutils.geometry import normal


OPEN = (False,False)
MONK = "monk"
SKIRM = "skirmisher"
BOW = "repeater_crossbowman"
WOLF = "frost_berserker"
CAT = "jaguar_warrior"
GUARD = "hand_cannoneer_guard"
UNITS = (MONK,SKIRM,BOW,WOLF,CAT,GUARD)


def facet(brush, outline, material):
    """Front-facing tabards must survive the client's single-sided player material."""
    brush.solid(outline, [tuple(range(len(outline)))], material)
    if material == "team":
        face=brush.mesh.faces[-1]
        if normal([brush.mesh.vertices[i] for i in face]).y>0:
            brush.mesh.faces[-1]=tuple(reversed(face))


def feather(brush, root, tip, width, material, side=(1,0,0)):
    a,b = Vector(root),Vector(tip)
    rib = Vector(side)
    rib = (rib - (b-a).normalized()*rib.dot((b-a).normalized())).normalized()*width
    mid = a.lerp(b,.53)
    keel = mid+Vector((0,-.009,.003))
    brush.solid([a,mid+rib,b,mid-rib,keel],[(0,1,4),(1,2,4),(2,3,4),(3,0,4)],material)


def band(brush,x,y,z,rx,ry,h,mat,sides=8):
    brush.loft([(x,y,z,rx,ry),(x,y,z+h,rx,ry)],mat,sides,OPEN)


def disk(brush,center,radius,slope,material,sides=14):
    x,y,z=center
    contour=[(x+radius*cos(i*tau/sides),y+slope*radius*cos(i*tau/sides),z+radius*sin(i*tau/sides)) for i in range(sides)]
    # Raised central boss and mildly convex shield face catch alternating light.
    rings = [[(xx,yy+.020,zz) for xx,yy,zz in contour],contour,
             [(x+(xx-x)*.78,y+slope*(xx-x)*.78-.018,z+(zz-z)*.78) for xx,yy,zz in contour]]
    brush.sections(rings,"gold",caps=(True,False))
    facet(brush,rings[-1],material)
    if material != "sun":
        brush.jewel((x,y-.025,z),(.025,.020,.025),"bronze")


def drape(brush,tag,length=.26,wide=.163):
    # Shoulder mantle opens in front, folds around the arms and terminates
    # asymmetrically; the inside is visible between moving elbows.
    rings=[]
    for row,(w,d,z) in enumerate([(.079,.069,.590),(wide,.106,.528),(wide*1.06,.133,length)]):
        ring=[]
        for i in range(11):
            a=-pi*.83+i*tau*.83/10
            k=cos(a)
            back=(1+k)/2
            fold=1+(0.042 if i%2 else -.042)*row
            ring.append((w*sin(a)*fold,.012+d*k*fold,z+(.155*(1-back)+.011*cos(3*a) if row==2 else 0)))
        rings.append(ring)
    for j in range(2):
        for i in range(10):
            quad=[rings[j][i],rings[j][i+1],rings[j+1][i+1],rings[j+1][i]]
            facet(brush,quad,tag)


def head(mesh,kind):
    h=mesh.brush("Head")
    h.loft([(0,-.015,.582,.042,.040),(0,-.016,.607,.068,.063),
            (0,-.012,.659,.080,.070),(0,-.002,.710,.079,.072),(0,.006,.733,.059,.056)],
           "face",8 if kind==CAT else 10,(True,False))
    h.jewel((0,-.082,.648),(.019,.025,.027),"skin")
    if kind in {SKIRM,WOLF,CAT}:
        for s in (-1,1):
            h.jewel((s*.075,-.007,.655),(.018,.018,.027),"skin")
    if kind in {MONK,WOLF,BOW,GUARD}:
        h.loft([(0,-.052,.558,.012,.018),(0,-.047,.585,.044,.035),
                (0,-.041,.612,.063,.046)],"beard" if kind==WOLF else "fur" if kind==MONK else "hair",6,OPEN)
    if kind == MONK:
        # Hollow bell-shaped hood: visible warm silk lining, golden piping,
        # broad fabric shell swept back into a folded point.
        shape=[(-.053,.594),(-.083,.630),(-.081,.686),(-.054,.726),(-.016,.752),
               (.016,.752),(.054,.726),(.081,.686),(.083,.630),(.053,.594),(0,.583)]
        inner=[(x*.91,-.061-.035*(z-.58)/.17,.660+(z-.660)*.88) for x,z in shape]
        edge=[(x*1.11,-.061-.037*(z-.58)/.17,.660+(z-.660)*1.08) for x,z in shape]
        h.sections([inner,edge],"gold",OPEN)
        h.sections([edge,[(x*1.16,.025,.664+(z-.66)*1.08) for x,z in shape],
                    [(x*.59,.092,.685+(z-.66)*.68) for x,z in shape],
                    [(x*.12,.148,.644+(z-.66)*.16) for x,z in shape]],"indigo",(False,True))
    elif kind == SKIRM:
        h.loft([(0,.010,.681,.085,.073),(0,.013,.721,.092,.080),
                (0,.018,.752,.072,.065),(0,.025,.764,.027,.033)],"hair",8)
        band(h,0,.004,.694,.089,.078,.023,"madder")
        for i in range(2):
            feather(h,(.02,.070,.711),(.032+i*.036,.182-i*.025,.656+i*.043),.021,"madder")
        for s in (-1,1):
            feather(h,(s*.066,-.018,.701),(s*.075,.001,.641),.018,"hair")
        h.loft([(0,-.046,.581,.020,.019),(0,-.042,.600,.043,.034),
                (0,-.037,.619,.058,.042)],"hair",6,OPEN)
    elif kind == BOW:
        h.loft([(0,.005,.690,.097,.081),(0,.005,.713,.097,.081),
                (0,.013,.733,.084,.074),(0,.013,.773,.075,.063)],"lamellar",8)
        band(h,0,.009,.722,.086,.075,.011,"gold")
        h.plate([(-.063,-.039,.763),(.063,-.039,.763),(.056,-.019,.808),(-.056,-.019,.808)],
                (0,.061,0),"ink")
        h.jewel((0,-.076,.720),(.020,.011,.021),"gold")
        for s in (-1,1):
            feather(h,(s*.066,.041,.718),(s*.117,.146,.658),.017,"madder")
    elif kind in {WOLF,CAT}:
        pelt="fur" if kind==WOLF else "leopard"
        h.loft([(0,.017,.666,.090,.073),(0,.006,.705,.107,.100),
                (0,.009,.749,.093,.085),(0,.017,.777,.052,.053)],pelt,8)
        h.loft([(0,-.078,.681,.058,.040),(0,-.087,.703,.077,.062),
                (0,-.068,.728,.068,.057)],pelt,7)
        h.jewel((0,-.142,.704),(.033,.025,.014),"pitch")
        for s in (-1,1):
            h.jewel((s*.066,-.069,.728),(.017,.011,.010),"ink")
            h.jewel((s*.069,-.076,.731),(.006,.005,.004),"gold")
            h.loft([(s*.045,-.113,.654,.002,.002),(s*.048,-.110,.686,.010,.009)],
                   "cream",4,(False,False))
            ear_tip=.815 if kind==WOLF else .787
            h.loft([(s*.058,.019,.745,.034,.026),(s*.071,.024,.772,.026,.022),
                    (s*.086,.029,ear_tip,.007,.008)],pelt,5,OPEN)
        if kind==CAT:
            for i in range(7):
                s=(i-3)/3
                feather(h,(s*.046,.053,.748),(s*.143,.126+.045*(1-abs(s)),.840+.058*(1-abs(s))),
                        .023,"quill" if i%3 else "plume")
    else:
        h.loft([(0,-.006,.674,.114,.100),(0,-.005,.685,.119,.105),
                (0,-.007,.702,.095,.084),(0,.001,.752,.082,.076),
                (0,.022,.780,.032,.040)],"iron",9)
        band(h,0,-.008,.699,.096,.086,.009,"gold")
        for i in range(6):
            s=(i-2.5)/2.5
            feather(h,(s*.013,.016,.767),(s*.079,.059+.091*(i%3)/2,.827+.055*sin((i+.5)*pi/6)),
                    .025,"plume" if i%3 else "madder")


def dress(mesh,kind):
    chest=mesh.brush("Chest")
    chest.loft([(0,.007,.546,.051,.048),(0,-.004,.609,.046,.044)],"skin",6,OPEN)
    torso={MONK:"indigo",SKIRM:"ochre",BOW:"lamellar",WOLF:"skin",CAT:"skin",GUARD:"iron"}[kind]
    skirt={MONK:"silk",SKIRM:"linen",BOW:"lamellar",WOLF:"indigo",CAT:"leopard",GUARD:"madder"}[kind]
    hem=.096 if kind==MONK else .250
    chest.loft([(0,.008,hem,.135 if kind==MONK else .146,.113), (0,.009,.324,.133,.099),
                (0,.006,.403,.108,.082)],skirt,9,(True,False))
    chest.loft([(0,.005,.367,.106,.084),(0,.006,.424,.123,.091),
                (0,.005,.510,.157,.110),(0,.010,.552,.137,.090),
                (0,.012,.574,.069,.065)],torso,8,OPEN)
    band(chest,0,.002,.368,.119,.098,.031,"hide")
    chest.jewel((.001,-.094,.384),(.024,.013,.017),"gold")
    if kind==MONK:
        drape(chest,"silk",.16,.157)
        chest.loft([(0,0,.506,.172,.115),(0,.001,.545,.152,.101),
                    (0,.005,.585,.084,.077)],"silk",9,OPEN)
        for s in (-1,1):
            chest.plate([(s*.034,-.091,.526),(s*.066,-.084,.523),(s*.064,-.109,.156),
                         (s*.037,-.116,.140)],(0,.004,0),"team")
    elif kind==SKIRM:
        drape(chest,"indigo",.237,.140)
        chest.loft([(0,.007,.489,.169,.124),(0,.005,.535,.164,.121),
                    (0,.007,.554,.149,.105),(0,.008,.580,.082,.078)],"team",8,OPEN)
        chest.jewel((.066,-.085,.521),(.020,.013,.020),"gold")
    elif kind in {WOLF,CAT}:
        pelt="fur" if kind==WOLF else "leopard"
        drape(chest,pelt,.224,.155)
        chest.loft([(0,.017,.494,.182,.110),(0,.009,.540,.169,.108),
                    (0,.007,.576,.089,.072)],pelt,9,OPEN)
        for s in (-1,1):
            for i in range(2 if kind==CAT else 3):
                feather(chest,(s*(.045+i*.037),-.080+i*.007,.535),
                        (s*(.067+i*.046),-.114+i*.016,.453-i*.008),.023,pelt)
        chest.jewel((0,-.112,.508),(.028,.014,.028),"jade" if kind==CAT else "gold")
        facet(chest,[(-.047,-.100,.380),(.044,-.102,.380),(.060,-.120,.229),
                     (.006,-.130,.209),(-.049,-.124,.237)],"team")
    else:
        for s in (-1,1):
            pauldron=[(s*.146,.003,.482,.061,.082),
                      (s*.145,.006,.517,.073,.087),(s*.127,.008,.551,.047,.063)]
            if kind==BOW:
                chest.loft(pauldron[:2],"lamellar",7,OPEN)
                chest.loft(pauldron[1:],"team",7,OPEN)
            else:
                chest.loft(pauldron,"iron",7,OPEN)
        if kind==BOW:
            for s in (-1,1):
                facet(chest,[(s*.019,-.102,.377),(s*.101,-.085,.374),(s*.135,-.101,.247),
                             (s*.034,-.116,.235)],"lamellar")
            band(chest,0,.005,.386,.121,.098,.026,"team")
        else:
            chest.loft([(0,.101,.350,.083,.061),(0,.126,.402,.104,.071),
                        (0,.135,.525,.105,.068),(0,.129,.548,.073,.053)],"linen",6)
            chest.loft([(0,.130,.444,.106,.073),(0,.132,.470,.107,.071)],"hide",6,OPEN)
            for s in (-1,1):
                chest.rod((s*.086,-.075,.533),(s*.100,-.080,.394),.009,.010,"hide",4,OPEN)
            facet(chest,[(.055,-.096,.385),(.118,-.072,.369),(.153,-.078,.265),
                         (.070,-.116,.240)],"team")


def add_anatomy(mesh,kind):
    mesh.bone("Root",(0,0,0))
    mesh.bone("Chest",(0,0,.331),"Root")
    mesh.bone("Head",(0,0,.576),"Chest")
    # Different neutral stances put the hands at the corresponding costume props.
    grips={
        MONK:((-.180,-.140,.474),(.169,-.158,.498)), SKIRM:((-.181,-.073,.568),(.159,-.123,.432)),
        BOW:((-.113,-.181,.418),(.116,-.150,.450)), WOLF:((-.161,-.143,.416),(.151,-.101,.427)),
        CAT:((-.165,-.113,.382),(.158,-.117,.445)), GUARD:((-.130,-.186,.416),(.110,-.151,.450)),
    }
    for i,(s,suffix) in enumerate([(-1,"R"),(1,"L")]):
        hand=Vector(grips[kind][i])
        hip=Vector((s*.067,.005,.341))
        knee=Vector((s*.084,-.019+s*.015,.189))
        ankle=Vector((s*(.094 if kind!=MONK else .077),s*.035,.058))
        mesh.bone("Thigh."+suffix,hip,"Root")
        mesh.bone("Shin."+suffix,knee,"Thigh."+suffix)
        thigh=mesh.brush("Thigh."+suffix)
        shin=mesh.brush("Shin."+suffix)
        bare=kind in {SKIRM,CAT}
        sides=5 if kind==CAT else 6
        thigh.rod(hip,knee,.069,.046,"skin" if bare else "hide" if kind==WOLF else "linen",sides,OPEN)
        legmat="skin" if bare else "lamellar" if kind==BOW else "hide"
        shin.loft([(ankle.x,ankle.y,.046,.043,.040),(ankle.x,ankle.y,.082,.041,.043),
                   (knee.x,knee.y,.143,.054,.055),(knee.x,knee.y,.194,.044,.045)],legmat,sides,OPEN)
        shin.loft([(ankle.x,ankle.y-.019,0,.052,.073),(ankle.x,ankle.y-.022,.026,.056,.079),
                   (ankle.x,ankle.y,.063,.045,.044)],"hide",sides+1,(True,False))
        band(shin,ankle.x,ankle.y,.065,.048,.048,.021,"gold" if kind==CAT else "madder" if bare else "hide",sides)
        shoulder=Vector((s*.141,.000,.518))
        elbow=Vector((s*.182,-.024,.422))
        if kind==SKIRM and s<0:
            elbow=Vector((-.219,.006,.490))
        mesh.bone("Arm."+suffix,shoulder,"Chest")
        mesh.bone("Fore."+suffix,elbow,"Arm."+suffix)
        upper=mesh.brush("Arm."+suffix)
        fore=mesh.brush("Fore."+suffix)
        sleeve={MONK:"silk",SKIRM:"ochre",BOW:"lamellar",WOLF:"skin",CAT:"skin",GUARD:"madder"}[kind]
        upper.rod(shoulder,elbow,.060,.053,sleeve,7,OPEN)
        mid=elbow.lerp(hand,.61)
        fore.rod(elbow,hand,.049,.030,"silk" if kind==MONK else "skin",6,OPEN)
        cuff="gold" if kind==CAT else "linen" if kind==MONK else "hide"
        if kind==WOLF or (kind==GUARD and s<0):
            cuff="team"
        fore.rod(mid,elbow.lerp(hand,.90),.043,.036,cuff,6,OPEN)
        x,y,z=hand
        n = 4 if kind in {CAT,WOLF} else 5
        points=[(x,y,z-.034)]
        for zz,rx,ry in [(-.011,.039,.035),(.016,.037,.032)]:
            for j in range(n):
                a=(j+.5)*tau/n
                points.append((x+rx*cos(a),y+ry*sin(a),z+zz))
        points.append((x,y+.003,z+.035))
        faces=[]
        for j in range(n):
            lo,hi=1+j,1+(j+1)%n
            faces.extend([(0,hi,lo),(lo,hi,hi+n,lo+n),(lo+n,hi+n,len(points)-1)])
        fore.solid(points,faces,"skin")
    dress(mesh,kind)
    head(mesh,kind)
    return grips[kind]
