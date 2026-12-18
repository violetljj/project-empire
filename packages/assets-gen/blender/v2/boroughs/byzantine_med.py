"""House of the straits. Pale stone on courses of brick, shaded walks,
drawn curtains and tiled shells over the reservoir city's crowded roofs.
"""
from math import cos, sin, pi, tau

from byzantine_med_water import apse, high_drum, residential_lane, shoulder


def _turn(k, start, s, x, y):
    """Fold a run of street frontage round a corner without mirroring it."""
    for i in range(start, len(k.verts)):
        a,b,h = k.verts[i]
        k.verts[i] = (x-s*b, y+s*a, h)


def _block(k, x, y, z, w, d, top, mat='snow', course='brick'):
    k.box((x,y,(z+top)*.5),(w,d,top-z),mat)
    k.box((x,y,z+.066),(w+.038,d+.038,.13),'chalk')
    k.box((x,y,top-.051),(w+.061,d+.061,.097),'lime')
    k.box((x,y,top-.157),(w+.021,d+.021,.056),course)
    if top-z>.95:
        k.box((x,y,z+.266),(w+.022,d+.022,.059),course)


def _cupola(k,x,y,z,r,h,metal='copper',flutes=12,trim='gold'):
    # An inset springing ring and a fine standing seam at each gore.
    n = flutes*2
    k.drum((x,y,z-.083*r),r*1.018,r*1.028,.088*r,n,'sill')
    k.drum((x,y,z-.035*r),r*1.045,r*1.045,.064*r,n,trim)
    k.dome((x,y,z),r,h,n,metal,5)
    for i in range(flutes):
        u = tau*i/flutes
        def p(j,side):
            t = .5*pi*j/5
            span = (1.012*r*cos(t)+.003*r)
            return (x+cos(u)*span-side*sin(u)*r, y+sin(u)*span+side*cos(u)*r,
                    z+h*sin(t)*1.014)
        for j in range(5):
            for s,mat in [(-1,'sill'),(1,trim)]:
                k.panel([p(j,-.019),p(j,0),p(j+1,0),p(j+1,-.019)] if s<0
                        else [p(j,0),p(j,.019),p(j+1,.019),p(j+1,0)],mat)
    crown = z+h
    k.drum((x,y,crown-.03*r),.157*r,.059*r,.103*r,10,trim)
    k.drum((x,y,crown+.073*r),.052*r,.091*r,.071*r,8,'gold')
    k.drum((x,y,crown+.144*r),.091*r,.026*r,.067*r,8,'gold')
    k.drum((x,y,crown+.211*r),.037*r,0,.136*r,7,'gold')


def _arch(k, x, y, z, r, t, rise, depth, top, n):
    # The voussoirs stand proud of the spandrels. Connect the intrados with
    # a continuous soffit: the camera can actually look into the courtyard.
    def arc(i,side,extra=0.,front=1.):
        a = pi*i/n
        return x+(r+extra)*cos(a), y+side*depth*front*.5, z+(rise+extra)*sin(a)
    for i in range(n):
        s = 'plaster' if i%3 else 'lime'
        for side in [-1,1]:
            a,b = arc(i,side),arc(i+1,side)
            c,d = arc(i+1,side,t),arc(i,side,t)
            k.panel([a,d,c,b] if side==-1 else [b,c,d,a],s)
            f,g = arc(i,side,t-.006,.85),arc(i+1,side,t-.006,.85)
            wall = [g,f,(*f[:2],top),(*g[:2],top)]
            k.panel(wall if side<0 else wall[::-1],'brick')
        k.panel([arc(i,-1),arc(i+1,-1),arc(i+1,1),arc(i,1)],'chalk')
        k.panel([arc(i,-1,t),arc(i,1,t),arc(i+1,1,t),arc(i+1,-1,t)],s)


def _walk(k,edges,y,z,spring,top,t,depth,small=False,columns=None):
    for a,b in zip(edges,edges[1:]):
        r = (b-a)/2-t
        rise = min(top-spring-t-.02, r*1.14)
        _arch(k,(a+b)/2,y,spring,r,t,rise,depth,top,6 if small else 8)
    for x in (edges if columns is None else columns):
        high = spring-z
        if small:
            k.box((x,y,z+high*.5),(t*1.24,depth*.73,high),'snow')
        else:
            k.box((x,y,z+.071),(t*2.28,depth+.055,.143),'chalk')
            k.drum((x,y,z+.13),.94*t,.71*t,high-.191,8,'snow')
            k.drum((x,y,spring-.119),.81*t,1.29*t,.083,8,'chalk')
        k.box((x,y,spring-.027),(t*2.39,depth+.017,.065),'plaster')
    k.box(((edges[0]+edges[-1])*.5,y,top+.022),(edges[-1]-edges[0]+depth,depth+.034,.052),'chalk')


def _curtains(k,x,y,z,r,rise):
    # Paired curtains tucked into each other under an arch. From the tied
    # waist they flare again before meeting the ground.
    for s in (-1,1):
        for a,b in [(0,.24),(.24,.47),(.47,.68),(.68,1)]:
            def rail(t,pleat):
                u = (.026+.918*t+.105*(1-t)*pleat)
                fall = .79*t**.53 if not pleat else .78*t*t
                return x+s*r*u,y-.024*sin(t*14),z+rise*(.96-fall)-r*.18*t
            k.sheet([rail(a,0),rail(b,0),rail(b,1),rail(a,1)],'wine')
            k.beam(rail(a,0),rail(b,0),.017,.021,'gold')
        for i in range(3):
            def edge(j,point):
                xx = [.17+.27*j,.89+.056*(j-1),.84+.118*(j-1)][point]
                h = [z+rise*(.891-.083*j*j),z*.59,z*.151+.017*j][point]
                return x+s*r*xx,y+.027*(-1)**j+.055*point,h
            for p in [0,1]:
                k.sheet([edge(i,p),edge(i+1,p),edge(i+1,p+1),edge(i,p+1)],'wine' if i!=1 else 'oxblood')
        k.box((x+s*r*.92,y+.059,z*.59),(.245*r,.083,.043),'gold')


def _hanging(k, x,y,z,w):
    k.box((x,y,z),(w*1.32,.057,.044),'gold')
    for s in (-1,1):
        k.sheet([(x,y-.04,z),(x+s*w/2,y,z),(x+s*w/2,y-.03,z-w*1.32),
                 (x,y-.075,z-w*1.5)],'team')


def _jewellers(k):
    # A ceramic mosaic under the west arches. The panel is set behind the
    # columns, its bright central stone repeated in the jeweller's open coffer.
    for y in [.299, .972]:
        k.box((-1.273,y,.696),(.043,.485,.641),'jade')
        for s in [-1,1]:
            k.box((-1.304,y+.224*s,.696),(.041,.041,.652),'gold')
            k.box((-1.304,y,.696+s*.292),(.043,.461,.039),'gold')
        for i,mat in enumerate(['porcelain','gold','turquoise','honey']):
            w,h = .214-.046*i,.293-.063*i
            x = -1.303-i*.006
            k.panel([(x,y,.696+h),(x,y+w,.696),(x,y,.696-h),(x,y-w,.696)],mat)
    for y in [-.985,-.202,.581]:
        k.box((-1.312,y,.846),(.236,.22,.094),'chalk')
        k.box((-1.312,y,.802),(.189,.188,.033),'gold')
    for x in (-.563,.563,1.318):
        k.box((x,-.985,.846),(.236,.22,.094),'chalk')
        k.box((x,-.985,.802),(.189,.188,.033),'gold')
    k.box((-1.316,.58,.447),(.178,.173,.827),'snow')
    for i in range(5):
        k.box((-1.319,-.827+.121*i,.253),(.053,.047,.352),'oak')
    k.box((-1.319,-.577,.431),(.086,.749,.053),'cut')
    k.shrub(-1.321,-.451,.421,.157,'herb')
    k.shrub(-1.278,.269,1.596,.201,'rose')
    k.shrub(-1.326,.321,1.415,.149,'herb')
    k.box((-.941,-1.222,.219),(.471,.335,.267),'oak')
    k.box((-.941,-1.222,.352),(.495,.341,.031),'gold')
    k.box((-.941,-1.222,.369),(.451,.303,.027),'wine')
    k.beam((-.941,-1.075,.357),(-.941,-.984,.632),.452,.042,'cut')
    for i,gem in enumerate(['jade','gold','turquoise','gold','amber','jade']):
        k.drum((-.953+.121*(i%3-1),-1.289+.116*(i//3),.38),.058,.039,.064,6,gem)


def _market(k):
    # A deep three-bay weighing hall with two open returns. A separate
    # narrow loggia goes in front of the drum; the roofline climbs inwards.
    _block(k,0,.719,.032,2.54,1.311,1.655)
    k.door(0,.065,.048,.683,1.039)
    k.arch((0,.014,1.066),.338,.085,.121,'chalk',8,.25)
    _walk(k,[-1.318,-.563,.563,1.318],-.985,.048,.92,1.482,.093,.205)
    _walk(k,[-1.288+i*.4293 for i in range(7)],-.927,1.531,1.751,1.987,.051,.148,True)
    for s in (-1,1):
        start = len(k.verts)
        _walk(k,[-.783,0,.783],0,.048,.92,1.482,.093,.205,columns=[0])
        _turn(k,start,s,1.318*s,-.202)
        k.window(s*.903,.06,.468,.392,.40,'oxblood')
        _curtains(k,s*.94,-1.09,.92,.286,.312)
        _block(k,s*1.06,.178,1.466,.515,1.878,1.934,'plaster')
        k.arch((s*1.058,.136,1.918),.036,.245,1.914,'terra',9,.022)
        for x in [.921,1.185]:
            k.box((s*x,-.772,1.712),(.131,.051,.248),'shade')
        k.box((s*.907,-.791,.057),(.612,1.331,.024),'wine')
        k.box((s*.907,-.844,.074),(.511,1.108,.016),'honey')
        k.box((s*.907,-.844,.086),(.442,1.047,.017),'oxblood')
        k.box((s*1.055,.897,1.59),(.626,.916,.11),'brick')
    _curtains(k,0,-1.107,.92,.47,.438)
    _jewellers(k)
    k.drum((0,.117,1.627),.838,.828,.369,16,'chalk')
    _cupola(k,0,.117,1.976,.929,.589)
    _hanging(k,-1.318,-1.138,1.597,.252)
    for x,y,h,mat in [(-.971,-.591,.366,'clay'),(-.751,-.83,.304,'turquoise'),
                      (-1.235,-.75,.541,'clay'),(.586,-1.142,.299,'jade')]:
        k.pot(x,y,.095,h*.39,h,mat)
    k.crate(.947,-.748,.091,.572,.379,.348)
    for i,mat in enumerate(['clay','gold','jade']):
        k.pot(.742+i*.192,-.791,.438,.101,.204+.093*(i%2),mat)
    k.shrub(-1.166,-.86,1.578,.31,'herb')
    k.shrub(-1.311,-.522,1.298,.186,'herb')
    k.shrub(1.12,-.588,1.433,.27,'rose')


def _hip(k,x,y,z,w,d,h,axis='x'):
    # Group the tiles with a row of raised cover tiles on the two main pitches.
    a,b = (w,d) if axis=='x' else (d,w)
    hip = min(.29*b,.35*a)
    k.roof((x,y,z),w,d,h,'terra','oxblood',hip=hip,axis=axis)
    for j in range(-2,3):
        u = .224*(a-2*hip)*j
        for s in [-1,1]:
            p = (x+u,y,z+h) if axis=='x' else (x,y+u,z+h)
            q = (x+u,y+s*b/2,z) if axis=='x' else (x-s*b/2,y+u,z)
            k.beam(p,q,.034,.039,'clay')


def _lantern(k,x,y,z,r,h,windows=12):
    # Each opening is aligned with a drum face. Slim golden cornice, brick
    # sills and the weight of stone between the openings keep the dome high.
    k.drum((x,y,z-.039),1.046*r,r,.091,windows,'brick')
    k.drum((x,y,z),r,r,h,windows,'snow')
    for i in range(windows):
        a, off = tau*(i+.5)/windows, r*(cos(pi/windows)+.014)
        def point(t,d):
            return (x+off*cos(a)-t*r*sin(a)/windows, y+off*sin(a)+t*r*cos(a)/windows, z+h*d)
        k.panel([point(-1.14,.23),point(1.14,.23),point(1.14,.77),point(0,.909),
                 point(-1.14,.77)],'shade')
    k.drum((x,y,z+h-.063),r*1.02,r*1.045,.071,windows,'lime')


def _side(k,x,y,z,w=.267,h=.313):
    first = len(k.verts)
    k.window(0,0,z,w,h,'oxblood')
    _turn(k,first,-1,x,y)


def _vine(k,x,y,z,w,d):
    for s in [-1,1]:
        k.box((x+s*w*.455,y-.421*d,z*.51),(.059,.063,z-.049),'oak')
        k.box((x,y+s*d*.411,z-.021),(w,.067,.073),'cut')
    for i in range(5):
        k.box((x+w*.212*(i-2),y,z+.022),(.047,d,.053),'oak')
    for j in range(5):
        u = x+w*(.177*j-.352)
        k.shrub(u,y+.115*cos(3*j),z+.04,.143+.019*(j%3),'herb' if j%3 else 'blossom')
    k.beam((x-.45*w,y-.41*d,.057),(x-.422*w,y-.36*d,z+.065),.03,.031,'leaf')


def _olive(k,x,y,r=.155):
    k.pot(x,y,.048,r,.292,'jade')
    k.beam((x,y,.284),(x-.049,y,.751),.052,.041,'oak')
    for i in range(7):
        u,v = x+r*.64*cos(i*2.4),y+r*.597*sin(i*2.4)
        h = .573+.022*i
        k.drum((u,v,h-.101),.01,r*.604,.11,5,'leaf')
        k.drum((u,v,h+.009),r*.604,r*.297,.125,5,'sage' if i%2 else 'turf')
    k.drum((x-.039,y,.727),r*.71,.031,.163,7,'sage')


def _house(k,v):
    residential_lane(k,v)
    if v=='tier1':
        # The wine press shares one wall with a vine-covered family kitchen.
        _block(k,-.114,.205,.032,1.271,1.153,1.013)
        _hip(k,-.114,.206,1.013,1.479,1.316,.431)
        _block(k,.641,.062,.032,.448,1.076,.781,'plaster')
        k.arch((.656,.061,.773),.032,.238,1.271,'terra',8,.013)
        k.door(-.049,-.374,.048,.426,.692)
        k.window(-.528,-.386,.394,.244,.291)
        k.window(.659,-.485,.32,.196,.25)
        for y in [.021,.522]:
            _side(k,-.754,y,.437)
        _vine(k,-.176,-.622,.867,1.28,.55)
        _hanging(k,-.645,-.889,.882,.218)
        for x,y,r in [(.421,-.583,.124),(.671,-.753,.17),(-.557,-.654,.124)]:
            k.pot(x,y,.048,r,r*2.49)
    elif not v:
        # Two distinct entrances: direct to the workshop and by stair to the
        # upper residence over it. The stair follows the west edge of the plot.
        _block(k,-.162,.436,.032,1.269,.781,1.437)
        _hip(k,-.162,.423,1.431,1.479,.967,.364)
        _block(k,.593,.093,.032,.543,1.329,.913,'plaster')
        _hip(k,.592,.093,.912,.706,1.528,.324,'y')
        k.door(.02,.043,.048,.431,.806)
        k.door(-.546,.045,.714,.302,.501)
        k.window(.593,-.582,.316,.248,.325)
        k.window(.024,.045,1.017,.251,.214)
        _side(k,-.804,.439,.796)
        for i in range(7):
            k.box((-.581,-.803+i*.134,.094+.047*i),(.448,.143,.114+.094*i),'chalk')
        k.beam((-.792,-.874,.225),(-.792,.055,.893),.103,.139,'snow')
        k.cloth((.016,-.232,.962),.741,.612,.168,.049,'wine','honey')
        for s in [-1,1]:
            k.box((.016+s*.322,-.539,.43),(.041,.044,.76),'oak')
        _hanging(k,.221,-.572,.785,.213)
        _olive(k,.614,-.782)
        k.pot(-.28,-.712,.048,.095,.185,'clay')
    elif v=='v2':
        # Potters' row: low transverse gallery under a pair of terra-cotta shells.
        _block(k,.287,.314,.032,1.024,1.068,1.227)
        k.arch((.295,.317,1.219),.023,.562,1.249,'terra',10,.011)
        _block(k,-.484,.279,.032,.668,.813,1.029,'plaster')
        k.arch((-.525,.03,1.019),.029,.352,1.518,'terra',9,.036)
        k.door(.079,-.228,.048,.415,.812)
        k.window(.572,-.226,.481,.309,.429)
        k.window(-.529,-.129,.469,.248,.278)
        _side(k,-.816,.288,.437)
        _walk(k,[-.834,-.234],-.646,.044,.688,1.009,.071,.121)
        k.box((-.529,-.673,.196),(.438,.317,.282),'oak')
        k.box((-.529,-.687,.344),(.514,.363,.044),'cut')
        for i,m in enumerate(['jade','clay','amber']):
            k.pot(-.697+i*.162,-.715,.366,.087,.162+.062*(i%2),m)
        k.pot(.617,-.653,.048,.189,.457)
        k.pot(.373,-.733,.048,.096,.237,'copper')
        _hanging(k,.525,-.36,1.219,.286)
        for i in [-1,1]:
            k.box((.303+i*.418,-.31,1.189),(.058,.246,.076),'oak')
        k.shrub(-.206,-.218,1.119,.203,'rose')
    elif v=='v3':
        _block(k,-.538,.234,.032,.619,1.109,1.491,'plaster')
        _hip(k,-.538,.248,1.491,.798,1.334,.421,'y')
        _block(k,.347,.371,.032,1.036,.843,1.056)
        _hip(k,.348,.363,1.056,1.169,1.039,.325)
        _side(k,-.852,.026,.482,.216,.323)
        _side(k,-.852,.501,.92,.269,.339)
        k.door(.058,-.057,.048,.338,.715)
        k.window(-.547,-.326,.787,.315,.389)
        k.window(.656,-.056,.424,.257,.318)
        _vine(k,.369,-.398,.941,1.061,.764)
        _hanging(k,.732,-.765,.912,.22)
        k.drum((.541,-.434,.049),.235,.251,.221,9,'clay')
        k.drum((.541,-.434,.269),.218,.218,.012,9,'wine')
        _olive(k,-.684,-.71)
        k.crate(-.327,-.569,.048,.232,.208,.242)
    else:
        # A merchant's vestibule between the tiled side returns, and a raised
        # receiving room whose drum peers over the roofs.
        _block(k,-.015,.394,.032,1.515,.841,1.338)
        _lantern(k,-.061,.314,1.307,.495,.258,10)
        _cupola(k,-.061,.314,1.561,.538,.421,'terra',8)
        for s in [-1,1]:
            _block(k,s*.674,-.074,.032,.344,1.016,.985,'plaster')
            _hip(k,s*.674,-.077,.983,.508,1.252,.269,'y')
            k.window(s*.672,-.592,.373,.178,.277)
        k.door(0,-.038,.048,.447,.838)
        _side(k,-.855,-.056,.429)
        _walk(k,[-.471,.471],-.639,.048,.782,1.242,.087,.174)
        _curtains(k,0,-.669,.782,.384,.332)
        _hanging(k,.636,-.708,1.006,.235)
        _olive(k,-.686,-.802,.124)
        k.shrub(-.34,-.541,1.256,.212,'herb')
        k.box((0,-.311,1.229),(.976,.657,.118),'chalk')
        k.box((0,-.331,1.31),(.914,.637,.058),'terra')


def _bastion(k,s,rank):
    # Raised mouths of the two aqueducts. At the later stages the bastions
    # close in front of the upper water channel, leaving a stair in between.
    x,y = s*1.413,-1.214
    h = [1.033,1.271,1.674][rank]
    _block(k,x,y,.032,.743,.818,h)
    k.box((x,y,h-.032),(.825,.915,.106),'chalk')
    k.box((x,y-.423,h-.387),(.092,.048,.218),'shade')
    for j in [-1,1]:
        k.box((x+s*.379,y+j*.189,h-.437),(.041,.108,.337),'shade')
        k.box((x+j*.328,y-.421,.312),(.144,.116,.556),'lime')
    _hanging(k,x,y-.516,h+.012,.318)
    if not rank:
        _hip(k,x,y,h,.938,1.028,.311)
    else:
        for j in (-1,1):
            k.box((x+j*.343,y,h+.104),(.106,.866,.204),'snow')
            k.box((x,y+j*.391,h+.108),(.618,.098,.213),'snow')
            for a in (-1,0,1):
                k.box((x+a*.308,y+j*.383,h+.262),(.186,.136,.127),'chalk')


def _hall(k,v):
    rank = ['dark','feudal','castle'].index(v)
    h = [1.691,1.989,2.526][rank]
    r = [.823,.922,1.006][rank]
    base = [1.955,2.447,3.123][rank]
    _block(k,0,.677,.032,1.983,1.771,1.603 if rank else h)
    shoulder(k,h,rank)
    high_drum(k,0,.692,h-.012,r*.936,base-h+.013)
    _cupola(k,0,.692,base,r,[.628,.802,.906][rank],'terra',12)
    k.door(0,-.222,.293,.677,.953)
    k.arch((0,-.241,1.23),.342,.092,.109,'brick',8,.147)
    k.box((0,-.581,.167),(2.38,.803,.269),'chalk')
    for i in range(4):
        k.box((0,-1.548+i*.161,.069+i*.031),(1.529-i*.062,.169,.062+i*.062),'snow')
    _walk(k,[-1.129,-.503,.503,1.129],-.981,.267,1.067,1.542,.096,.226)
    k.box((0,-.641,1.56),(2.304,1.009,.087),'lime')
    _curtains(k,0,-1.076,1.067,.407,.356)
    for s in (-1,1):
        # Water crosses the two side passages in a high, stone-lined leat.
        ix = s*1.411
        wing = [1.316,1.391,1.506][rank]
        _block(k,ix,.914,.032,.867,1.566,wing,'snow')
        apse(k,ix,wing,rank)
        if not rank:
            _hip(k,ix,.889,wing,1.023,1.794,.431,'y')
        start = len(k.verts)
        _walk(k,[-.551,0,.551],0,.048,.831,1.178,.064,.302,True)
        _turn(k,start,s,ix,-.305)
        k.box((ix,-.299,1.209),(.406,1.173,.105),'lime')
        k.box((ix,-.307,1.264),(.244,1.166,.022),'copper')
        for t in [-1,1]:
            k.box((ix+.18*t,-.304,1.265),(.069,1.16,.133),'chalk')
        _bastion(k,s,rank)
        k.window(ix,.117,.424,.349,.416,'oxblood')
        k.pot(s*.883,-1.401,.048,.124,.295,'copper')
        k.shrub(ix+s*.213,.199,1.293,.178,'rose')
    if not rank:
        _hip(k,0,-.637,1.581,2.424,1.114,.338)
    elif rank==1:
        _walk(k,[-.96,-.486,0,.486,.96],-1.018,1.599,1.796,2.039,.052,.189,True)
        _hip(k,0,-.672,2.085,2.192,1.011,.281)
    else:
        _lantern(k,0,-.597,1.577,.586,.504,10)
        k.dome((0,-.597,2.074),.619,.467,12,'terra')
        for s in [-1,1]:
            k.dome((s*.964,-.557,1.579),.385,.376,10,'jade')
        k.dome((0,1.438,2.467),.509,.437,12,'terra')


def build(k,role,variant):
    if role=='market':
        _market(k)
    elif role=='house':
        _house(k,variant)
    else:
        _hall(k,variant)
