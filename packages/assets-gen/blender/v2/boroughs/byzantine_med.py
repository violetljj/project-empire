"""House of the straits. Pale stone on courses of brick, shaded walks,
drawn curtains and tiled shells over the reservoir city's crowded roofs.
"""
from math import cos, sin, pi, tau

from byzantine_med_water import apse, high_drum, shoulder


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


def _market(k):
    from byzantine_lane import bolt, fan
    from meso_sun_stone import taper
    from porphyry_courses import mosaic
    from vault_balance import balance, bullion

    # The covered money-changer's hall is offset from a low jeweller's
    # court. Its outer gallery turns the corner to meet the back rooms.
    taper(k,.018,.768,.032,2.446,1.151,1.397,'snow',.014,.198)
    taper(k,.018,.768,.032,2.491,1.196,.179,'chalk',.008,.197)
    taper(k,.018,.768,1.204,2.488,1.193,.093,'brick',.019,.205)
    taper(k,.018,.768,1.379,2.535,1.24,.098,'lime',-.021,.209)
    k.door(0,.191,.037,.586,.88)
    fan(k,0,.177,.923,.299,.197)
    for s in (-1,1):
        k.window(s*.798,.191,.488,.318,.353,'oxblood')
    start = len(k.verts)
    for x in [-.746,0,.746]:
        k.window(x,0,.537,.298,.411,'oxblood')
        fan(k,x,-.02,.963,.153,.122)
    for i in range(start,len(k.verts)):
        x,y,z = k.verts[i]
        k.verts[i] = -x,1.351-y,z
    # A tiled counting room and two shaded service windows face the alley.
    k.roof((-.845,.724,1.467),.889,1.257,.308,'terra','oxblood',hip=.194,axis='y')
    for x,y in [(-1.196,.736),(1.235,.837)]:
        start = len(k.verts)
        k.window(0,0,.449,.318,.412,'oxblood')
        _turn(k,start,-1 if x < 0 else 1,x,y)
    _walk(k,[-.483,.422,1.263],-.922,.037,.883,1.343,.081,.164)
    start = len(k.verts)
    _walk(k,[-.693,0,.693],0,.037,.883,1.343,.081,.164,columns=[0,.693])
    _turn(k,start,1,1.263,-.229)
    taper(k,.398,-.268,1.371,2.001,1.639,.108,'fossil',-.018,.104)
    _walk(k,[-.48,.083,.682,1.265],-.895,1.473,1.687,1.982,.053,.113,True)
    start = len(k.verts)
    _walk(k,[-.71,0,.71],0,1.473,1.687,1.982,.053,.113,True,columns=[0,.71])
    _turn(k,start,1,1.265,-.185)
    k.box((.391,-.888,2.041),(1.954,.266,.071),'terra')
    k.box((1.265,-.134,2.042),(.261,1.537,.074),'terra')
    k.box((-.489,-.262,2.028),(.164,1.372,.077),'terra')
    k.box((-.489,.346,1.737),(.113,.119,.542),'chalk')
    _lantern(k,.336,.139,1.451,.851,.555,12)
    _cupola(k,.336,.139,1.986,.952,.62,flutes=10)
    # Balance hung clear of the goods and of the entrance. Small tilted
    # scales and cast ingots, not a second row of closed stalls.
    k.beam((.477,-.868,1.361),(.477,-1.206,1.267),.073,.114,'tar')
    # The cloth seller stands beside, not behind, the pans at (.954, -1.145).
    balance(k,.477,-1.236,1.097,angle=0.,arm=.211,depth=.524,r=.085)
    k.box((.444,-1.237,.228),(.596,.346,.377),'oak')
    k.box((.444,-1.237,.418),(.649,.376,.062),'cut')
    for j in range(3):
        bullion(k,.258+j*.182,-1.342,.451,.133)
    k.box((.444,-1.421,.266),(.539,.035,.169),'porphyry')
    k.box((.954,-1.158,.061),(.365,.36,.068),'chalk')
    mosaic(k,-.017,-.59,.039,.342,petals=8)
    for x,y in [(1.104,-.244),(.779,-.338)]:
        k.pot(x,y,.037,.154,.457,'clay')
    # A lower vault over the jeweller's court. Its two returns are open to air;
    # the terrace above is used for drying silks from the eastern stalls.
    _walk(k,[-1.306,-.731],-.652,.037,.667,1.001,.073,.148)
    start = len(k.verts)
    _walk(k,[-.459,.459],0,.037,.667,1.001,.073,.148,columns=[-.459])
    _turn(k,start,-1,-1.306,-.193)
    taper(k,-.964,-.137,1.037,.969,1.293,.101,'chalk',-.016,.073)
    taper(k,-.964,-.137,1.127,.976,1.311,.061,'terra',.015,.07)
    for x in (-1.327,-.598):
        k.box((x,-.255,1.289),(.081,.816,.216),'fossil')
        k.box((x,-.668,1.289),(.126,.117,.267),'brick')
    k.box((-.94,-.696,1.389),(.806,.072,.058),'oak')
    bolt(k,-1.063,-.739,1.425,.231,.391,'purple')
    bolt(k,-.761,-.739,1.425,.184,.304,'linen')
    k.box((-.217,-1.102,1.473),(.439,.096,.066),'gold')
    bolt(k,-.217,-1.156,1.511,.315,.434,'team')
    k.shrub(-1.29,.011,1.351,.203,'herb')
    k.shrub(-1.239,-.322,1.351,.255,'rose')
    k.shrub(-1.273,-.469,1.257,.149,'leaf')
    k.box((-.932,-.864,.235),(.562,.45,.392),'oak')
    k.box((-.932,-.864,.411),(.611,.486,.058),'gold')
    k.box((-.932,-.864,.448),(.569,.436,.036),'wine')
    k.beam((-.932,-.657,.416),(-.932,-.512,.712),.554,.042,'cut')
    for i,gem in enumerate(['jade','gold','turquoise','gold','amber','jade']):
        k.drum((-.931+.144*(i%3-1),-.957+.164*(i//3),.466),.075,.046,.083,6,gem)
    k.pot(-1.276,-1.086,.037,.173,.438,'turquoise')
    k.pot(-1.129,-1.266,.037,.107,.316,'clay')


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


def _olive(k,x,y,r=.155):
    k.pot(x,y,.048,r,.292,'jade')
    k.beam((x,y,.284),(x-.049,y,.751),.052,.041,'oak')
    for i in range(7):
        u,v = x+r*.64*cos(i*2.4),y+r*.597*sin(i*2.4)
        h = .573+.022*i
        k.drum((u,v,h-.101),.01,r*.604,.11,5,'leaf')
        k.drum((u,v,h+.009),r*.604,r*.297,.125,5,'sage' if i%2 else 'turf')
    k.drum((x-.039,y,.727),r*.71,.031,.163,7,'sage')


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
        from byzantine_lane import house
        house(k,variant)
    else:
        _hall(k,variant)
