"""Occupied arcades on the new-moon street. X runs along the shop fronts."""
from math import cos, pi, sin, tau

from desert_oasis_masons import corners, wall


def pier(k, x, y, spring, w, z=.036):
    old = corners(x, y, w*1.4, w*1.54, z, .034)
    for scale, level, paint in ((1.31,z+.106,'sill'), (1.,z+.152,'lime'),
                                (.87,spring-.106,'sand'), (1.24,spring-.066,'lime'),
                                (1.3,spring+.025,'plaster')):
        ring = corners(x, y, w*scale, w*scale*1.12, level, .028)
        k.join(old, ring, paint)
        old = ring
    k.panel(old, 'lime')


def booth(k, x, front, back, spring, w, *, bakery=False, paint='plaster', open_side=False, souk=False):
    """A barrel shell carried on the back room and two free corner columns.

    The side arch is open to the street. Never fill it with the back room;
    the seller works in the space behind the counter.
    """
    r = w*.5
    h = r*.926
    jamb = min(.134, w*.158)
    recess = min((back-front)*.53, .67) if not bakery else .289
    if open_side or souk:
        recess = back-front-(.337 if souk else .18)
    inset = front+recess
    def pt(j, y, off=0):
        a = j*pi/12
        return x+(r+off)*cos(a), y, spring+(h+off)*sin(a)
    # Intrados up to the carved screen; rounded rolled edges at the street.
    layers = [(inset,-jamb),(front-.073,-jamb),(front-.097,-jamb+.029),
              (front-.094,.002),(front-.051,.022),(front+.045,.016),
              (front+.069,0.),(back-.156,0.),(back-.125,.019),
              (back-.074,.017),(back-.043,0.),(back,0.)]
    colours = ['loam','lime','plaster','fossil','lime','lime',paint,
               'lime','fossil','lime',paint]
    for i, ((ya,a),(yb,b)) in enumerate(zip(layers,layers[1:])):
        for j in range(12):
            k.panel([pt(j,ya,a),pt(j,yb,b),pt(j+1,yb,b),pt(j+1,ya,a)],colours[i])
    k.panel([pt(j,back) for j in reversed(range(13))],paint)
    k.panel([pt(j,inset,-jamb+.001) for j in range(13)],'shade')
    for j in range(2,12,2):
        k.beam((x,inset-.014,spring),pt(j,inset-.014,-jamb),.021,.023,'cut')
    wall(k,x,(inset+back)/2,w,back-inset,spring,'sand')
    for sign in (-1,1):
        u = x+sign*(r-(.042 if souk else .5*jamb))
        pier(k,u,front,spring,.098 if souk else jamb)
        if souk:
            pier(k,u,.038,spring,.115)
        k.beam((u,front-.088,spring-.014),(u,back,spring-.014),
               jamb+.041,.067,'oak')
        k.beam((u,front,spring-.262),(u,front+recess*.45,spring-.041),
               .047,.059,'cut')
    k.beam((x-r,front,spring-.006),(x+r,front,spring-.006),.115,.058,'cut')
    if bakery:
        k.door(x,inset-.005,.053,.46,.81)
        return
    k.box((x,inset-.006,spring*.504),(w*.844,.044,spring*.977),'tar')
    if souk:
        k.box((.942,.476,.319),(.686,.88,.516),'oak')
        for j,paint in enumerate(('madder','spice','honey')):
            y = .2+j*.264
            k.drum((1.191,y,.567),.081,.128,.158,9,'reed')
            k.dome((1.191,y,.723),.117,.118,9,paint,2)
    if open_side or souk:
        return
    for j in range(2):
        z = .385+j*.284
        k.box((x,inset-.094,z),(.82*w,.205,.034),'cut')
        for s in (-1,1):
            k.pot(x+s*.193*w,inset-.097,z+.015,.074,.187,'celadon' if s+j>0 else 'clay')


def flatbreads(k):
    """The oven feeds two ends of the counter. The long peel leans against the bin."""
    for x in (-.793,-.53):
        k.beam((x,-.655,.051),(x,-.667,.411),.062,.195,'oak')
    k.box((-.658,-.648,.423),(.448,.381,.048),'cut')
    for i in range(4):
        x = -.753+.195*(i%2)
        y = -.731+.163*(i//2)
        for j in range(1+(i%3)):
            k.drum((x+.005*j,y,.446+.031*j),.086,.088,.029,9,'straw')
        k.dome((x,y,.473+.031*(i%3)),.089,.028,9,'linen',2)
    k.beam((.252,-.59,.063),(.148,-.399,.754),.024,.032,'cut')
    k.beam((.17,-.459,.602),(.133,-.399,.811),.146,.029,'reed',True)
    # Low curved basket, against the hot wall of the oven room.
    k.drum((.602,-.019,.054),.123,.158,.222,9,'reed')
    for j in range(7):
        u,v = cos(j*2.399),sin(j*2.399)
        k.beam((.602+.067*u,-.02+.067*v,.22),
               (.602+.137*u,-.038+.074*v,.404+.057*sin(j)),.044,.058,'cut')


def carpet(k, x, y, width, path, paint, stripe, *, side=False):
    """Drape a rug over its rail. Path is the profile in depth/height pairs."""
    def pt(i,j):
        u = i*.125
        d,z = path[j]
        wave = sin(u*4.7*pi+j*.309)
        d += .016*wave
        z += .019*wave-.013*sin(u*pi)
        v = (u-.5)*width
        return (x+d,y+v,z) if side else (x+v,y+d,z)
    for i in range(8):
        for j in range(len(path)-1):
            border = j==len(path)-3 or i in (0,7)
            k.sheet([pt(i,j),pt(i+1,j),pt(i+1,j+1),pt(i,j+1)],stripe if border else paint)
        x0,y0,z0 = pt(i,-1)
        k.beam((x0,y0,z0),(x0+.012,y0-.013,z0-.049),.013,.015,'linen')


def dyebaths(k):
    # A wet bolt follows the vault, touching the indigo bath around the corner.
    carpet(k,.566,.322,.32,[(.004,1.314),(.15,1.289),(.271,1.193),(.351,1.036),
                              (.393,.887),(.376,.529),(.338,.379),(.253,.253)],
           'indigo','honey',side=True)
    for n,(x,y,r,h,dye) in enumerate(((.75,.322,.206,.287,'indigo'),(.68,-.167,.174,.261,'wine'))):
        def ring(t,z):
            return [(x+r*t*cos(i*tau/12), y+r*t*sin(i*tau/12), .048+h*z) for i in range(12)]
        loop = ring(.681,0)
        for t,z,m in [(1,.55,'unglazed'),(.94,.88,'clay'),(1.,1.,'honey'),
                      (.809,1.,'clay'),(.789,.737,'shade')]:
            lip = ring(t,z)
            k.join(loop,lip,m)
            loop = lip
        k.panel(loop,dye)
        if n:
            k.beam((x-.055,y+.098,.236),(x+.122,y+.041,.629),.032,.037,'cut')


def loggia(k):
    """Roof garden in place of the guesthouse's formerly solid upstairs."""
    for x in (-.044,.811):
        pier(k,x,.085,1.326,.129)
        k.beam((x,.053,1.306),(x,.767,1.306),.147,.087,'oak')
    k.beam((-.142,.08,1.328),(.912,.08,1.328),.15,.106,'cut')
    k.beam((-.098,.079,.31),(.842,.079,.31),.059,.062,'oak')
    k.beam((.813,.072,.34),(.813,.572,.34),.064,.071,'cut')
    # Open side for tied-up bedding. Seat is low enough to tuck in the shade.
    k.box((.673,.34,.183),(.36,.414,.231),'reed')
    for j,colour in enumerate(('wine','straw','bluecloth')):
        x = (.562,.734,.648)[j]
        z = .389+.144*(j//2)
        k.beam((x,.161,z),(x,.479,z),.161,.167,colour,True)
        for y in (.155,.416):
            k.beam((x,y,z),(x,y+.038,z),.172,.175,'linen',True)
        k.beam((x,.145,z),(x,.173,z),.074,.071,'tar',True)
    carpet(k,.662,.813,.389,[(-.24,1.376),(-.639,1.382),(-.755,1.351),
                              (-.83,1.311),(-.854,.946),(-.872,.792),(-.89,.751),(-.871,.654)],
           'wine','honey')


def water_room(k):
    """Water is kept cool below a hollow, many-sided drum.

    The arcade wraps around the exposed flank to meet the stair landing.
    The recessed drum has one flat face for the door at the foot of the steps.
    """
    x,y = .273,.329

    def loop(r,z):
        return [(x+r*cos(i*pi/8),max(-.176,y+r*sin(i*pi/8)),z) for i in range(16)]

    old = loop(.593,.033)
    for r,z,m in [(.584,.111,'sill'),(.547,.353,'lime'),(.446,.424,'sand'),
                  (.433,1.024,'loam'),(.532,1.102,'sand'),(.559,1.17,'plaster')]:
        new = loop(r,z)
        k.join(old,new,m)
        old = new
    k.panel(old,'lime')
    wall(k,.055,-.045,.674,.399,1.162,'lime')
    # Piers carry the dome ring. Half-round openings, set above the cope.
    for j in range(-3,5):
        a = j*pi/7
        u,v = cos(a),sin(a)
        def pt(t,r,z):
            return x+u*r-v*t, y+v*r+u*t, z
        k.drum(pt(-.129,.521,.381),.053,.039,.518,7,'plaster')
        for i in range(6):
            def crown(n,r):
                theta = n*pi/6
                return pt(-.121*cos(theta),r,.869+.15*sin(theta))
            a0,b0 = crown(i,.561),crown(i+1,.561)
            k.panel([a0,b0,(*b0[:2],1.116),(*a0[:2],1.116)],'lime')
            k.panel([b0,a0,crown(i,.417),crown(i+1,.417)],'plaster')
        if j%2==0:
            k.panel([pt(-.076,.451,.537),pt(.076,.451,.537),pt(.076,.451,.91),
                     pt(0.,.451,.969),pt(-.076,.451,.91)],'shade')
            k.beam(pt(0.,.477,.507),pt(0.,.477,.954),.022,.026,'cut')
    # Spill channel through the side wall, just behind the well.
    k.beam((.791,-.099,.582),(.713,-.367,.575),.066,.071,'turquoise')
    k.drum((.707,-.37,.491),.044,.042,.103,8,'bronze')


def pavilion(k):
    """A high textile roof, drawn to a ridge between the two covered souks."""
    for x in (-.413,.379):
        pier(k,x,.034,1.478,.102)
        k.beam((x,.048,1.437),(x,1.366,1.437),.089,.106,'oak')
    wall(k,-.018,1.24,.978,.336,1.464,'loam')
    for y in (.066,1.266):
        k.beam((-.48,y,1.482),(.473,y,1.482),.098,.106,'cut')
    for y in (.35,1.052):
        k.beam((-.025,y,.045),(-.025,y,2.306),.085,.101,'tar')
        k.drum((-.025,y,2.271),.073,.015,.163,8,'gold')
    k.beam((-.025,.329,2.261),(-.025,1.114,2.261),.096,.085,'oak')
    def pt(i,t):
        angle = i*tau/20
        u,v = cos(angle),sin(angle)
        bulge = t*(2-t)
        return (-.025+(.057+.681*bulge)*u, .701+(.33+.419*bulge)*v,
                2.253-.701*(t**.91)+(.043*cos(angle*5)-.097)*t+.017*cos(i*pi))

    for a,b in ((0.,.056),(.056,.52),(.52,.88),(.88,1.)):
        for i in range(20):
            paint = 'honey' if a in (0.,.88) else ('madder' if i%5 else 'linen')
            k.sheet([pt(i,a),pt(i,b),pt(i+1,b),pt(i+1,a)],paint)
    k.panel([pt(i,0.) for i in range(20)],'honey')
    # Rolled stock on the back rail of the stall, away from both actors.
    k.box((-.018,.929,.414),(.829,.296,.049),'cut')
    for s in (-1,1):
        k.box((s*.302,.951,.219),(.069,.231,.382),'oak')
    for i,paint in enumerate(('bluecloth','straw','wine','jade')):
        u = i*.169-.262
        k.beam((u,.806,.497),(u,1.076,.497),.14,.141,paint,True)


def pepper(k):
    """A timber scale board and three basketfuls of saffron, sumac and ochre."""
    for i,(x,mat) in enumerate(((.63,'honey'),(.913,'madder'),(1.209,'spice'))):
        k.drum((x,-1.24,.478),.098,.143,.104,10,'reed')
        k.drum((x,-1.24,.562),.143,.139,.031,10,'cut')
        k.dome((x,-1.24,.589),.124,.116-.014*i,10,mat,3)
    k.box((.928,-1.236,.456),(.924,.32,.055),'cut')
    for x in [.58,1.284]:
        k.box((x,-1.236,.246),(.107,.246,.401),'oak')


def brass_stall(k):
    """A sheltered corner under the cooling tower, open on two sides."""
    wall(k,-.587,.013,.651,.467,1.238,'sand')
    wall(k,-.602,-.18,.654,.836,1.25,'lime',bottom=1.038)
    for x in (-.848,-.343):
        pier(k,x,-.533,1.081,.115)
    for x in (-.817,-.394):
        k.beam((x,-.41,.047),(x,-.41,.405),.124,.218,'oak')
    k.box((-.602,-.426,.418),(.643,.327,.052),'cut')
    for j,x in enumerate((-.795,-.592,-.389)):
        top = 1.016-.097*(j%2)
        k.beam((x,-.53,1.091),(x,-.53,top-.153),.014,.018,'bronze')
        k.drum((x,-.53,top-.207),.086,.025,.067,6,'bronze')
        k.drum((x,-.53,top-.324),.057,.086,.117,6,'amber')
        k.drum((x,-.53,top-.352),.044,.072,.034,6,'bronze')
        k.drum((x,-.426,.442),.052,.097,.069,8,'turquoise' if j else 'clay')
        k.drum((x,-.426,.51),.084,.067,.029,8,'honey')
