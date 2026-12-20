"""A water-blast bloomery, built around the actual plume and the casting arch.

Both operating states share this entire mesh, including the firebed. It is
the light *between* the coke fragments, not a glowing stove or static flame.
"""
from math import cos, pi, sin, tau

from fortress_relief import standard
from furnace_yards_drive import drive
from furnace_yards_iron import barrel_x, billet, course, felloe, jambs
from ironforge_guild_works import hood


X,Y = -.399,.29
BORE = 1.38


def _jacket(k):
    # Low shoulders sweep back toward a rounder throat. The first edge
    # spans the arch: leave it out entirely in the ground-level masonry.
    def section(z,a,b,cut):
        c = cut*a
        return [(X+u,Y+v,z) for u,v in (
            (-a+c,-b),(a-c,-b),(a-.23*c,-b+.21*c),(a,-b+c),
            (a,b-c),(a-.29*c,b-.21*c),(a-c,b),(-a+c,b),
            (-a+.24*c,b-.24*c),(-a,b-c),(-a,-b+c),(-a+.18*c,-b+.32*c))]
    base = section(.028,.481,.446,.132)
    shoulder = section(.598,.409,.387,.134)
    for i in range(1,len(base)):
        j = (i+1)%len(base)
        k.panel([base[i],base[j],shoulder[j],shoulder[i]],'stone')
    rim = shoulder
    for z,a,b,c,m in [
            (.649,.398,.369,.161,'sill'),(.79,.322,.305,.253,'brick'),
            (.951,.245,.234,.34,'brick'),(1.072,.188,.184,.44,'brick'),
            (1.19,.158,.153,.50,'brick'),(1.298,.148,.144,.541,'brick'),
            (1.331,.168,.165,.532,'iron'),(1.37,.168,.165,.532,'iron'),
            (BORE,.16,.157,.532,'soot'),(BORE,.117,.113,.537,'soot'),
            (1.219,.108,.104,.534,'tar'),(.947,.109,.103,.534,'shade')]:
        row = section(z,a,b,c)
        k.join(rim,row,m)
        rim = row
    k.panel(rim,'shade')
    # A pair of heat-shrunk straps. The open throat above them aligns
    # with (-.399, 1.38, -.29) in Bevy; no awning crosses the smoke column.
    for z,a,b,c in ((.684,.395,.366,.184),(1.103,.192,.188,.453)):
        strip = section(z,a,b,c)
        k.join(section(z+.005,a-.055,b-.055,c),strip,'soot')
        k.join(strip,section(z+.047,a-.012,b-.012,c),'iron')
        k.join(section(z+.047,a-.012,b-.012,c),section(z+.044,a-.056,b-.058,c),'soot')
        k.box((X+.046,Y-b-.003,z+.023),(.085,.024,.064),'iron')

    # Forged stays follow the changing batter rather than piercing the neck.
    for s in (-1,1):
        points = [(X+s*a,Y-b,z) for z,a,b in
                  ((.703,.288,.361),(.79,.217,.31),(.951,.139,.239),
                   (1.071,.08,.188),(1.12,.068,.183))]
        for a,b in zip(points,points[1:]):
            k.beam(a,b,.029,.023,'iron')
        for u,v,h in points[1:4:2]:
            k.beam((u,v,h),(u,v-.021,h),.035,.036,'soot',True)
    # Side buttresses carry the arch thrust instead of more horizontal rings.
    for s in (-1,1):
        x = X+.404*s
        course(k,x,.025,.031,.173,.369,.269,'sill',.019)
        course(k,x,.025,.285,.149,.334,.226,'stone',.016)
        course(k,x,.025,.492,.172,.302,.082,'quarry',.008)
        course(k,X+.412*s,.54,.033,.197,.316,.341,'stone',.021)
        course(k,X+.412*s,.54,.356,.15,.292,.171,'sill',.013)


def _coke(k):
    """Dark fractured islands in a sloping, banked bed of embers.

    The light comes out of deep channels around the coke, not through the
    entire arch. A stopped furnace retains the same irregular heap of ash.
    """
    def seam(i,j):
        u = (i-3)/3
        t = j/6
        if 0<i<6:
            u += .084*sin(11*i+2*j)
        if 0<j<6:
            t += .033*cos(5*i+7*j)
        # Upper shoulders drop back into a throat of soot. Keep the light
        # low so even a steep camera looks down into the open firebox.
        r = .195*(1.-.096*t)
        h = .09+t*(.245-.068*u*u+.025*sin(11*u+3*t))
        return X+r*u,-.354+.241*t,h

    for j in range(6):
        for i,side in ((0,-1),(6,1)):
            a,b = seam(i,j),seam(i,j+1)
            wall = [(a[0],a[1],.082),(b[0],b[1],.082),b,a]
            k.panel(wall[::side],'soot')
        for i in range(6):
            cell = [seam(i,j),seam(i+1,j),seam(i+1,j+1),seam(i,j+1)]
            a = 7*i+16*j
            flank = i in (0,5) or j in (0,5)
            k.panel(cell,'banked_coal' if flank else 'live_coal')
            # Leave a crooked break down the heart of the bed.
            if i==(3 if j%3==0 else 2) and j not in (0,5):
                continue
            x,y,z = (sum(q)/4 for q in zip(*cell))
            rise = .014+.013*cos(a)**2
            spread = (.994 if flank else .783)+.086*sin(3*a)
            low,high = [],[]
            for n,(u,v,w) in enumerate(cell):
                b = spread+.069*cos(3*n+a)
                low.append((x+(u-x)*b,y+(v-y)*b+.003,z+(w-z)*b-.005))
                c = b*(.83+.13*sin(n*7+a))
                high.append((x+(u-x)*c,y+(v-y)*c-rise*.72,z+(w-z)*c+rise))
            k.join(low,high,'banked_coal' if a%5 else 'soot')
            tip = x+.007*cos(a),y-rise,z+rise*1.29
            for n in range(4):
                char = (n+a)%5<(3 if flank else 1)
                k.panel([high[n-1],high[n],tip],'soot' if char else 'banked_coal')


def _mouth(k):
    n = 11
    def vault(y,r,h):
        return [(X+r*cos(j*pi/n),y,.274+h*sin(j*pi/n)) for j in range(n+1)]
    def contour(y,r,h):
        return [(X+r,y,.091)]+vault(y,r,h)+[(X-r,y,.091)]

    # Recess the bed, with a dark, fire-scorched lining on the jambs.
    lip = contour(-.188,.217,.182)
    throat = contour(-.114,.212,.175)
    k.join(lip,throat,'soot')
    k.panel(throat,'shade')
    # Arched spandrel up to the shoulder, never a flat wall behind the fire.
    opening = vault(-.14,.221,.186)
    width = .409*(1.-.134)
    corners = [(.417,-.156,.028),(.388,-.141,.274),(width,-.097,.598)]
    for i in range(n):
        a,b = opening[i:i+2]
        k.panel([b,a,(a[0],-.097,.598),(b[0],-.097,.598)],'stone')
    for s in (-1,1):
        p,q,r = [(X+s*x,y,z) for x,y,z in corners]
        u,v,w = [(X+s*.221,y,z) for y,z in ((-.156,.028),(-.14,.274),(-.097,.598))]
        for f in ([u,p,q,v],[v,q,r,w]):
            k.panel(f[::s],'stone')
        for j in range(2):
            course(k,X+.267*s,-.173,.084+.095*j,.111,.161,.105,
                   'stone' if j else 'quarry',.004,.022)
        k.beam((X+s*.222,-.178,.084),(X+s*.222,-.152,.29),.031,.069,'iron')
    jambs(k,X,-.094,.274,.215,.18,.099,.153,n)

    # Extra dark shoulders, brighter fractures in the centre. Preserve
    # the low orange tongue seen from above at a small gameplay zoom.
    course(k,X,-.226,.031,.575,.331,.062,'soot',.012,.035)
    _coke(k)
    for j in range(11):
        billet(k,X+.246*cos(3.8*j),-.451-.114*sin(1.89*j),.034,
               .031+.014*cos(j),.038,.041,'soot' if j%3 else 'stone',.25*j)


def _rake(k):
    # Two rake handles and a split shovel stand against the side of the
    # jacket. The charcoal beside them came from the suspended charge tub.
    for j in range(2):
        x = -.943+.091*j
        y = .368-.163*j
        k.beam((-.934,y,.117),(x+.123,y+.115,.876+.116*j),.027,.026,'cut')
        k.beam((-.934,y,.131),(-.917,y-.018,.058),.032,.049,'iron')
        k.beam((-.929,y-.058,.057),(-.936,y+.048,.061),.047,.03,'iron')
    for s in (-1,1):
        x = -.692+.14*s
        k.beam((x,-.896,.116),(x,-.588,.089),.056,.151,'oak',True)
        k.beam((x,-.828,.171),(x,-.822,.036),.071,.028,'iron')
    k.beam((-.82,-.592,.101),(-.569,-.592,.081),.046,.111,'cut')
    for j in range(15):
        x = -.691+.094*sin(4.33*j)
        y = -.745+.123*cos(7.19*j)
        h = .155-.057*abs(cos(7.19*j))
        billet(k,x,y,.038,.065,.072,h,'soot' if j%3 else 'iron',j*.63)
    for i in range(4):
        billet(k,-.481+.05*i,-.878+.052*i,.032,.044,.031,.042,'iron',.7*i)


def _charging_floor(k):
    """The feed platform is to the side, not above the flue. The exposed
    hoist and the kick of the slate hood carry the high silhouette.
    """
    for x in (-.159,.273):
        for y in (.59,.829):
            course(k,x,y,.032,.177,.166,.173,'stone',.019)
            k.beam((x,y,.137),(x,y,1.519),.079,.083,'oak',True)
            k.beam((x,y,.651),(x+.187*(1 if x<0 else -1),y,.906),.055,.054,'cut')
        k.beam((x,.234,.933),(x,.911,.933),.079,.109,'tar')
        k.beam((x,.587,.476),(x,.271,.919),.066,.072,'oak')
        k.beam((x,.57,1.176),(x,.413,1.457),.052,.061,'cut')
    for i in range(6):
        start = (-.199,-.201,-.244,-.359,-.359,-.359)[i]
        k.beam((start,.297+i*.109,.998),(.383,.297+i*.109,.998),
               .104,.061,'oak' if i%3 else 'cut')
    for z in (.722,1.061):
        k.beam((-.211,.837,z),(.309,.837,z),.081,.052,'oak')
    for i in (-1,1):
        k.beam((-.156,.836,.189 if i<0 else .771),
               (.27,.836,.771 if i<0 else .189),.044,.043,'cut')
    # The rear weather wall is open below the feeding gallery.
    for i in range(8):
        x = -.149+.058*i
        k.beam((x,.846,1.048),(x,.846,1.483),.054,.045,'oak' if i%3 else 'tar')
    for y in (.536,.828):
        k.beam((-.239,y,1.477),(.352,y,1.477),.091,.097,'oak')
    hood(k,.061,.693,1.526,.828,.505,.468,tile='slate',lean=.047,patched=True)
    # A raking wooden ladder bridges the bare brickwork on the back.
    for x in (-.521,-.319):
        k.beam((x,.946,.032),(x,.79,1.023),.039,.047,'cut')
    for j in range(9):
        k.beam((-.534,.935-.018*j,.118+.106*j),
               (-.303,.935-.018*j,.118+.106*j),.046,.035,'oak')
    k.beam((-.54,.793,.967),(.318,.793,.967),.098,.076,'tar')


def _hoist(k):
    # A cord and an open pulley carry one actual iron-bound charge bucket.
    k.beam((.195,.932,1.481),(.195,-.061,1.481),.075,.076,'oak',True)
    k.beam((.266,.586,1.092),(.191,.181,1.482),.063,.049,'tar')
    felloe(k,.195,.006,1.415,.093,.029,.069,'iron','cut',12)
    barrel_x(k,.195,.006,1.415,.026,.137,'sand')
    k.beam((.195,.09,1.399),(.195,.538,1.177),.019,.024,'reed')
    barrel_x(k,.083,.579,1.195,.071,.489,'oak')
    barrel_x(k,.33,.579,1.195,.044,.106,'iron',8)
    k.beam((.371,.579,1.195),(.371,.492,1.116),.029,.045,'iron')
    barrel_x(k,.409,.492,1.116,.024,.119,'cut',7)
    k.beam((.195,-.066,1.411),(.195,-.066,1.291),.023,.023,'reed')
    for side in (-1,1):
        k.beam((.195,-.066,1.291),(.195+side*.115,-.066,1.185),.018,.018,'iron')
    k.drum((.195,-.066,.99),.091,.123,.195,9,'cut')
    for z,r in ((1.008,.101),(1.145,.122)):
        k.drum((.195,-.066,z),r,r,.022,9,'iron')
    for i in range(6):
        billet(k,.195+.06*cos(2.4*i),-.066+.06*sin(2.4*i),
               1.177,.049,.043,.046,'soot' if i%2 else 'iron',i)


def foundry(k):
    _jacket(k)
    _mouth(k)
    drive(k)
    _rake(k)
    _charging_floor(k)
    _hoist(k)
    course(k,-.852,-.49,.028,.163,.186,.151,'stone',.026)
    k.beam((-.852,-.49,.149),(-.852,-.49,.958),.066,.072,'oak',True)
    k.beam((-.851,-.49,.789),(-.723,-.55,.918),.049,.052,'cut')
    standard(k,'ironforge_guild',(-.754,-.557,.901),.324,.424)
