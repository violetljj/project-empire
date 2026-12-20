"""Water guild. The petition stair and the twin channels are older than the palace.

They stay in place as the covered arcade, gilded clerestory and tile cupola
grow overhead. The other axis deliberately stays open over the basin.
"""
from math import cos, sin, pi, tau

from bastion_standards import standard
from desert_oasis_lanes import oriel, portal, trailing_vine
from desert_oasis_masons import corners, wall, wind_scoop
from desert_oasis_ornament import arcade, column, cupola, screen_wall


def _steps(k):
    """Worn treads between two scalloped, gravity-fed basins."""
    wall(k, 0, .022, 2.096, .793, .532)
    # The cheeks bind the flaring flight to the rills; the tips end just
    # under the first tread, clear of the pools.
    bed = [(-.612,-1.674,.034),(.612,-1.674,.034),(.686,-.311,.034),(-.686,-.311,.034)]
    slope = [(x,y,.061 if i<2 else .487) for i,(x,y,h) in enumerate(bed)]
    k.join(bed,slope,'stone')
    k.panel(slope,'lime')
    for i in range(6):
        y, z = -1.622+.227*i, .131+i*.082
        w = 1.114+.156*(1-i/5)**2
        lo = corners(0,y,w,.253,.028,.043)
        hi = corners(0,y,w-.01,.245,z,.047+i*.002)
        k.join(lo,hi,'lime')
        k.panel(hi, 'fossil' if i%3 else 'chalk')
    for s in (-1,1):
        _rill(k,.853*s)


def _rill(k,x):
    """One trough follows the rake of the stair and spills into a cool basin."""
    def rim(r,y,back,h):
        return [(x+cos(t*pi/8)*r,y-sin(t*pi/8)*r,h) for t in range(8,-1,-1)] + [
            (x+r,back-.071,h), (x+.62*r,back,h), (x-.62*r,back,h), (x-r,back-.071,h)]

    ring = rim(.246,-1.529,-1.006,.028)
    for r,y,back,h,m in (
            (.239,-1.529,-1.006,.147,'stone'), (.257,-1.529,-1.006,.198,'lime'),
            (.264,-1.529,-1.006,.241,'fossil'), (.251,-1.529,-1.006,.262,'plaster'),
            (.201,-1.521,-1.055,.262,'plaster'), (.191,-1.521,-1.055,.218,'fossil'),
            (.184,-1.521,-1.055,.183,'peacock')):
        nxt = rim(r,y,back,h)
        k.join(ring,nxt,m)
        ring = nxt
    k.panel(ring,'peacock')

    # Each sill is continuous down the flight. The water narrows at its
    # waist, opening into a little throat at the edge of the lower pool.
    sections = [(-.349,.214,.476),(-.661,.206,.476),(-.784,.163,.441),
                (-1.039,.136,.343),(-1.135,.144,.337)]

    def course(section,side):
        y,w,h = section
        if not side:
            return [(x+u,y,j) for u,j in (
                (-w,.032), (w,.032), (w-.012,h-.087), (-w+.012,h-.087))]
        ring = [(x+side*(w+d),y,h+v) for d,v in
                ((-.062,-.092),(-.006,-.092),(.006,-.036),(.006,.0),(-.062,.0))]
        return ring if side>0 else ring[::-1]

    for side in (0,-1,1):
        old = course(sections[0],side)
        k.panel(old[::-1],'lime')
        for station in sections[1:]:
            nxt = course(station,side)
            k.join(old,nxt,'lime' if not side else 'fossil')
            old = nxt
        k.panel(old,'lime' if not side else 'chalk')

    def edge(section,s):
        y,w,h = section
        return x+s*(w-.061),y,h-.043

    for a,b in zip(sections,sections[1:]):
        k.panel([edge(a,-1),edge(b,-1),edge(b,1),edge(a,1)],'peacock')

    def spill(s,t):
        return x+s*(.083-.023*t),-1.135-.135*t,.294-.119*t*t

    for a,b in ((0.,.39),(.39,.78),(.78,1.)):
        k.sheet([spill(-1,a),spill(-1,b),spill(1,b),spill(1,a)],'turquoise')
    # Flush to the stone head: a small bronze channel fed by the reservoir.
    wall(k,x,-.315,.304,.351,.687,'lime')
    k.box((x,-.524,.564),(.139,.183,.065),'gold')
    k.sheet([(x-.028,-.664,.428),(x+.028,-.664,.428),
             (x+.047,-.598,.564),(x-.047,-.598,.564)],'copper')


def _date_palm(k, x, y, base, radius, bend):
    """Palm leaves arch in two ranks, not a single flat star on a post."""
    k.drum((x,y,base-.018),.164,.215,.228,10,'clay')
    k.drum((x,y,base+.197),.218,.226,.071,10,'peacock')
    k.drum((x,y,base+.261),.175,.176,.013,10,'loam')
    tip = base+.378+radius*1.395

    def ring(t,r):
        u = x+bend*(t*1.8-.8*t*t)
        v = y+.038*sin(2.583*t)
        return [(u+cos(i*tau/7)*r,v+sin(i*tau/7)*r,base+.217+t*(tip-base-.217)) for i in range(7)]

    old = ring(0.,.074)
    for t,w,m in ((.183,.061,'tar'),(.226,.066,'cut'),(.457,.049,'oak'),
                  (.52,.056,'cut'),(.873,.044,'oak'),(.987,.064,'tar')):
        nxt = ring(t,w)
        k.join(old,nxt,m)
        old = nxt
    k.panel(old,'leaf')
    for i in range(12):
        a = i*2.399+.75
        r = radius*(.924+.113*sin(i*2.71))
        height = .507 if i%2 else .926

        def pt(t,w,droop):
            l = r*(t*cos(a)-w*sin(a))
            d = r*(t*sin(a)+w*cos(a))
            h = tip+r*(height*t*(2.-t)-droop*t*t-.184*abs(w))-.035
            return x+bend+l,y+.022+d,h

        droop = .379+.142*(i%4)
        for s in (-1,1):
            root, mid, end = pt(0,0,droop),pt(.58,0,droop),pt(1.,0,droop)
            wing = pt(.531,.19*s,droop)
            k.sheet([root,mid,wing],'leaf' if i%2 else 'turf')
            pinch = pt(.671,.045*s,droop)
            k.sheet([mid,pinch,wing],'leaf' if i%2 else 'sage')
            k.sheet([mid,end,pinch],'turf' if s>0 else 'leaf')
            k.sheet([pinch,end,pt(.718,.124*s,droop)],'sage' if s>0 else 'turf')


def _lantern(k,x,y,z,rank):
    """Treasury: the gilded cupola rests on a pierced octagonal lantern."""
    k.drum((x,y,z-.043),.481,.458,.102,12,'plaster')
    if rank:
        h = (.429,.575)[rank-1]
        r = .397
        top = z+.051+h
        k.drum((x,y,z+.033),.254,.217,h+.024,10,'tar')
        for i in range(8):
            a = i*tau/8
            c,s = cos(a),sin(a)
            t = a+pi/8
            k.drum((x+r*cos(t),y+r*sin(t),z+.036),.052,.038,h-.113,6,'fossil')
            arcade(k,x+r*c,y+r*s,top-.154,.119,.107,.045,top,.098,axes=(-s,c),count=4)
        z = top
    else:
        k.drum((x,y,z+.044),.419,.397,.157,12,'sand')
        z += .189
    k.drum((x,y,z-.018),.432,.483,.063,12,'peacock')
    k.dome((x,y,z+.036),.462,.381,16,'gold' if rank else 'snow',5)
    k.drum((x,y,z+.386),.059,.031,.176,8,'gold' if rank else 'fossil')


def _diwan(k,rank,top):
    """The elevated tribunal has no back wall until the main hall itself."""
    cap = (1.619,1.756,1.791)[rank]
    portal(k,0,.373,.704,.965,.127,plinth=.522,finish='lime')
    for s in (-1,1):
        x = .695*s
        wall(k,x,.082,.239,.728,1.135,'sand',.51)
        low = corners(x,.078,.277,.734,1.033,.045)
        lip = corners(x,.078,.329,.798,1.082,.054)
        high = corners(x,.078,.315,.756,1.126,.038)
        k.join(low,lip,'fossil')
        k.join(lip,high,'peacock')
        k.panel(high,'plaster')
        k.box((x,-.161,1.246),(.458,.238,.074),'tar')
        standard(k,'desert_oasis',(x,-.326,1.249),.388,.478)
    arcade(k,0,-.231,1.11,.579,cap-1.304,.167,cap-.017,.673,
           bands=('fossil','plaster','terra') if rank else ('fossil','plaster'),count=14)
    if not rank:
        # The first arch has only a thin, weathered coping. Its little
        # clay ledge is carried by the masonry, not a floating timber slab.
        low = corners(0,.097,1.584,.731,cap-.024,.077)
        high = corners(0,.097,1.644,.746,cap+.042,.103)
        k.join(low,high,'lime')
        k.panel(high,'plaster')
        return
    k.box((0,.068,cap+.014),(1.942,.813,.115),'tar')
    for i in range(4):
        x = (i-1.5)*.493
        k.beam((x,.16,cap-.294),(x,-.341,cap+.014),.069,.09,'oak')
    k.box((0,.068,cap+.066),(2.014,.869,.051),'fossil')
    for x in (-.579,0,.579):
        k.window(x,.384,cap+.109,.372,top-cap-.159,'oak')
    if rank == 1:
        # The first floor starts as a loggia with a travelling sun screen.
        for i in range(3):
            x = (i-1)*.909
            k.box((x,-.277,cap+.321),(.062,.062,.504),'tar')
        for s in (-1,1):
            k.box((s*.914,.445,cap+.254),(.058,.061,.319),'oak')
        screen_wall(k,0,-.279,cap+.088,1.814,.214)
        for i in range(12):
            def point(j,t):
                u = j/12
                return (-.942+1.884*u,-.361+.853*t,
                        cap+.542-.147*t-.289*t*(1.-t)-.049*sin(2*pi*u)**2)
            for a,b in ((0,.061),(.061,.53),(.53,1.)):
                k.sheet([point(i,a),point(i+1,a),point(i+1,b),point(i,b)],
                        'honey' if not a else ('madder' if i not in (0,11) else 'linen'))
        return
    # Each opening is recessed; the masonry above is continuous to the eaves.
    spring = top-.301
    for i in (-1,0,1):
        arcade(k,i*.59,-.298,spring,.234,.191,.061,top-.035,.199,count=6)
        screen_wall(k,i*.59,-.221,cap+.089,.487,.164)
    for i in range(4):
        column(k,(i-1.5)*.59,-.218,cap+.081,spring,.064)
    k.box((0,.084,top-.025),(1.997,.884,.096),'plaster')
    k.box((0,-.287,top+.012),(2.014,.211,.047),'peacock')


def _summer_house(k,rank):
    """Shade the side street with screened, west-facing bays and a deep arch."""
    x, spring = -1.395, .874+.142*rank
    top = 1.513+.218*rank
    wall(k,x,.971,.926,1.716,top,'lime')
    for j in range(2):
        y = .513+.746*j
        oriel(k,-1.834,y,.556+.062*j,.567,.493,axis=(0,-1),projection=.114)
    k.window(x,.121,.456,.515,.607,'oak')
    arcade(k,x,-.127,spring,.297,.317,.075,spring+.418,.316)
    for w in (-.335,.335):
        u = x+w
        column(k,u,-.054,.032,spring,.066)
        k.box((u,.104,spring*.5),(.094,.164,spring),'sand')
    k.box((x,.012,spring+.436),(.874,.379,.082),'cut')
    k.dome((x,.439,top-.022),.301,.364,12,'snow')
    wind_scoop(k,x,1.247,top,.781,[2.851,3.581,4.351][rank],True)
    if rank:
        k.pot(x+.058,-.033,spring+.474,.132,.171,'clay')
        trailing_vine(k,x+.066,-.106,spring+.601,.236)
        h = top+.202
        oriel(k,-1.781,1.254,h,.422,.25+.085*(rank-1),axis=(0,-1),projection=.111)
    if rank == 2:
        screen_wall(k,x,.826,top+.685,.707,.269)
        for t in (-1,1):
            k.box((x+.325*t,.851,top+.798),(.053,.101,.312),'cut')


def guild(k, rank, screen):
    h = [1.718,2.029,2.523][rank]
    wall(k,0.,1.09,2.026,1.445,h,'sand')
    _steps(k)
    _diwan(k,rank,h)
    _summer_house(k,rank)
    # East: a shorter treasury overlooking the water stair.
    top = 1.283+rank*.194
    wall(k,1.376,.893,.915,1.835,top,'plaster')
    _lantern(k,1.376,.512,top,rank)
    oriel(k,1.376,-.008,.466,.528,.448)
    for x in (.933,1.806):
        k.beam((x,-.084,.19),(x,.019,top-.108),.133,.155,'lime')
    for j in range(2):
        oriel(k,1.819,.577+.721*j,.502,.533,.41,axis=(0,1),projection=.103)
    for s in (-1,1):
        screen(k,s*1.385,1.797,top-.527,.439,.419)
        _date_palm(k,1.47*s,-1.182,.052,.456 if s<0 else .417,-s*.092)
    for j in (-1,0,1):
        screen(k,j*.571,1.803,h*.627,.331,.373)
    if rank:
        # Upper copper-and-tile drum, slightly broader than the vault.
        k.drum((0,1.069,h+.171),.809,.823,.076,20,'peacock')
        for i in range(20):
            a = (i+.5)*tau/20
            c,s = cos(a),sin(a)

            def vent(u,v,depth=0.):
                r = .846-(v+.027)*.277
                d = r*cos(pi/20)-depth
                return d*c-u*s,1.069+d*s+u*c,h+v
            lower,upper = .846*sin(pi/20),.786722*sin(pi/20)
            front = [vent(-lower,-.027),vent(lower,-.027),vent(upper,.187),
                     vent(0,.187),vent(-upper,.187)]
            def opening(d):
                return [vent(-.051,.036,d),vent(.051,.036,d),vent(.051,.122,d),
                        vent(0.,.159,d),vent(-.051,.122,d)]
            trim,back = opening(0.),opening(.051)
            k.join(front,trim,'fossil')
            k.join(trim,back,'lime')
            k.panel(back,'shade')
    z = h+(.224 if rank else -.016)
    rise = [.664,.868,1.037][rank]
    cupola(k,0,1.069,z,.844,rise,glaze=rank==2)
    k.drum((0,1.069,z+rise-.018),.087,.027,.19,8,'gold')
    if rank == 2:
        # A small pierced crescent is the only gold above the central eaves.
        a0 = z+rise+.261

        def horn(i,inside):
            # The inner semicircle spans the chord at x = R/2.
            a = (.5+i*.1)*pi if inside else (1/3+i*2/15)*pi
            r = .158*sin(pi/3) if inside else .158
            return r*cos(a)+(.079 if inside else 0.),1.069,a0+r*sin(a)

        for j in range(10):
            face = [horn(j,0),horn(j+1,0)]
            if j != 9:
                face.append(horn(j+1,1))
            if j:
                face.append(horn(j,1))
            k.sheet(face,'gold')
