"""Oath hall on the slipway and bonded weigh house. South (-Y) is the street front.

Keep the two central tiles open up to 2.23 m, including on the diagonals.
Paving is supplied by the street kit, not the buildings.
"""
from math import cos, sin, tau

from nordic_viking_keel import fish, shield
from works import spindle


def stitch(k, a, b, w=.015, mat='linen'):
    """Narrow flat inlay / raised edge on an upright face."""
    dx, dy, dz = (v-u for u, v in zip(a, b))
    d = .5*w/(dx*dx+dy*dy+dz*dz)**.5
    du, dv, dh = ((dz*d, 0., -dx*d) if abs(dx) >= abs(dy) else (0., dz*d, -dy*d))
    k.sheet([(p[0]+du*s, p[1]+dv*s, p[2]+dh*s) for p, s in ((a, -1), (b, -1), (b, 1), (a, 1))], mat)


def sail(k, x, y, z, cloth, side=0):
    """Four scalloped widths of awning. 'side' turns a rack outboard."""
    def p(u, v):
        t, d = .479*u, .51*v
        h = z-.33*v-.27*v*(1-v)-.033*(1-u*u)
        return (x+side*d, y+t, h) if side else (x+t, y-d, h)

    for i in range(4):
        a, b = i*.5-1, i*.5-.5
        for j in range(3):
            u, v = j/3, (j+1)/3
            k.sheet([p(a,u), p(a,v), p(b,v), p(b,u)], cloth if i != 1 else 'team')
        l, r = p(a,1), p(b,1)
        m = p(a+.25,1)
        k.sheet([l, (l[0], l[1], l[2]-.069), (m[0], m[1], m[2]-.098),
                 (r[0], r[1], r[2]-.069), r], cloth if i != 1 else 'team')
        k.beam(p(a,0), p(a,1), .023, .027, 'cut')
    k.beam(p(1,0), p(1,1), .023, .027, 'cut')
    k.beam(p(-1,1), p(1,1), .039, .036, 'oak')


def counter(k, x, salted):
    k.box((x,-1.243,.224), (.813,.361,.38), 'tar')
    k.box((x,-1.244,.43), (.882,.416,.094), 'cut')
    for s in [-1, 1]:
        k.box((x+s*.304,-1.414,.223), (.066,.081,.361), 'oak')
    if salted:
        # The oath shields hang over the benches. Smoked fish is stored out back.
        shield(k,x,-1.253,1.088,.31,'madder' if x < 0 else 'smoke')
        for i in range(3):
            a = x-.26+i*.26
            k.drum((a,-1.295,.47), .118, .125, .085, 7, 'oak')
            k.dome((a,-1.295,.55), .118, .054+.026*i, 7, ('straw','linen','madder')[i], 2)
    else:
        for i in range(3):
            for j in range(2+(i != 1)):
                k.box((x-.261+i*.26+.017*sin(i+j),-1.279,.505+j*.064),
                      (.224,.264,.066), ('iron','gold','copper')[(i+2*j)%3])

def klinker(k):
    """Planks lap over the ribs. The bent keel draws up into a curling stem."""
    def hull(i, t, h=0):
        a = i*.222
        return ((2.22-.255*t*t)*sin(a), (1.538-.12*abs(sin(a)))*t,
                2.018+1.403*cos(a)+.088*t*t+h)

    for side in (-1, 1):
        for j in range(6):
            a, b = side*j, side*(j+1)
            for q in range(4):
                u, v = (q-2)/2, (q-1)/2
                outer = [hull(a,u), hull(b,u), hull(b,v), hull(a,v)]
                k.panel(outer[::side], 'oak' if (q,j) in [(1,2),(2,4)] else 'tar')
                k.panel(outer[::-side], 'shade')
                # Shallow laps drive specular seams instead of alternating plank colours.
                k.beam(hull(b,u), hull(b,v), .041 if j < 5 else .089,
                       .046 if j < 5 else .114, 'oak' if j not in (1,5) else 'cut')
                if j == 0 and side == 1:
                    k.beam(hull(0,u), hull(0,v), .126, .155, 'oak')
            for u in (-1, 1):
                k.beam(hull(a,u), hull(b,u), .124,.154,'oak')
                k.beam(hull(a,u,.049), hull(b,u,.049), .14,.034,'cut')
            for t in [-.5,.5]:
                k.beam(hull(a,t,.037), hull(b,t,.037), .065,.057,'iron')
                if j in (1,3,4):
                    k.drum(hull(side*(j+.5),t,.053),.029,.024,.042,5,'cut')
        for y in [-1.19,.02,1.19]:
            k.box((side*1.116,y,2.558), (.13,.128,1.08),'oak')
            k.beam((side*1.12,y,2.297), (side*.53,y,2.95), .157,.163,'cut')
            k.beam((side*1.12,y,2.314), (side*1.815,y,2.729), .13,.129,'oak')
        k.box((side*1.13,0,2.314), (.192,2.643,.142),'tar')
    for y in [-1.19,.02,1.19]:
        k.box((0,y,2.978), (3.029,.127,.142),'oak')
        k.box((0,y,3.15), (.136,.163,.46),'cut')


def serpent(k):
    """Twin woven strands on an old carved stem; separate open lower jaw."""
    path = [(-.06,2.797), (-.133,3.142), (-.092,3.516), (.067,3.889),
            (.158,4.205), (.117,4.409), (-.057,4.555), (-.238,4.575)]
    def pt(i, d=0, v=-1.586):
        x, z = path[i]
        a = path[max(0,i-1)]
        b = path[min(7,i+1)]
        dx, dz = b[0]-a[0], b[1]-a[1]
        n = d/(dx*dx+dz*dz)**.5
        return x+n*dz, v, z-n*dx

    for i in range(7):
        k.extrude([pt(i,-.12,-1.461), pt(i,.12,-1.461),
                   pt(i+1,.12,-1.461), pt(i+1,-.12,-1.461)], (0,-.217,0),'oak')
        for side in [-1,1]:
            s = side*(1 if i%2 else -1)
            stitch(k,pt(i,s*.062,-1.68),pt(i+1,-s*.062,-1.68),.033,'linen' if side==1 else 'gold')
            stitch(k,pt(i,s*.062,-1.456),pt(i+1,-s*.062,-1.456),.034,'gold')
    # Forehead, fangs, jaw and eye bosses break the profile against the sky.
    k.beam((-.187,-1.569,4.591),(-.488,-1.569,4.522),.236,.177,'cut',True)
    k.beam((-.081,-1.569,4.527),(-.373,-1.569,4.298),.173,.081,'oak')
    k.beam((-.373,-1.569,4.298),(-.504,-1.569,4.339),.171,.069,'cut')
    for a in [-.424,-.365]:
        k.drum((a,-1.607,4.387),0,.03,.088,5,'linen')
    for a in [-.254,-.081]:
        k.drum((a,-1.567,4.605),.061,0,.151,6,'cut')
    spindle(k,(-.161,-1.571,4.563),.078,.248,'tar','y','gold',8)
    spindle(k,(-.164,-1.571,4.565),.034,.26,'iron','y','shade',6)


def drape(k, a, b, front):
    """A sagging net; the two lower corners gathered in to the rail."""
    def knot(i, j):
        u, v = i/6, j/3
        sag = 4*u*(1-u)
        x, y, z = (l+(r-l)*(u+.095*v*(1-2*u)) for l,r in zip(a,b))
        wave = .103*sag*(1+.44*v)
        return x if front else x-wave, y-wave if front else y, z-.166*sag-v*(.301+.197*sag)
    for i in range(6):
        for j in range(3):
            stitch(k,knot(i,j),knot(i+1,j+1),.012)
            stitch(k,knot(i+1,j),knot(i,j+1),.012)
        stitch(k,knot(i,0),knot(i+1,0),.032,'reed')
        stitch(k,knot(i,3),knot(i+1,3),.022,'reed')
        if i%2:
            k.drum(knot(i,3),.044,.038,.072,5,'madder' if i == 3 else 'reed')


def drying_board(k, side):
    # The stockfish on the outer racks alternate with inner, shuttered stores.
    x = 1.895*side
    k.box((x,.054,1.08),(.041,1.35,1.179),'shade')
    for z in [.464,1.605]:
        k.box((x,.054,z),(.159,1.602,.079),'cut')
    for y in [-.29,.384]:
        k.beam((x,y-.313,1.643),(x,y+.312,1.896),.05,.074,'oak')
        k.box((1.884*side,y,.722),(.155,.638,.51),'oak')
        k.box((x,y,.963),(.17,.651,.072),'cut')
        k.beam((1.97*side,y-.302,.505),(1.97*side,y+.291,.939),.034,.071,'tar')
        for i in range(3):
            fish(k,1.93*side,y-.183+i*.19,1.587,.936+.106*cos(y+i),True)
    x = side*1.121
    for y in [-.23,.404]:
        k.box((x,y,1.084),(.054,.565,1.382),'oak')
        k.beam((x-side*.042,y-.26,.571),(x-side*.042,y+.259,1.565),.048,.084,'cut')


def strand(k):
    klinker(k)
    serpent(k)
    # Three deep bosses cast their own shadows. The rail and streamers
    # remain well above riders' weapons; the hall has no gate or portcullis.
    k.box((0,-1.312,2.904),(2.56,.134,.177),'cut')
    for x, z, r, mat in [(-.752,2.875,.318,'madder'),(0,2.845,.391,'team'),
                          (.752,2.875,.318,'smoke')]:
        shield(k,x,-1.416,z,r,mat)
    k.drum((.852,1.158,3.248),.031,.021,.866,6,'cut')
    k.drum((.852,1.158,4.098),.047,0,.081,7,'gold')
    k.beam((.81,1.155,4.026),(1.186,1.155,4.026),.028,.033,'oak')
    for i in range(2):
        a = .878+i*.144
        k.sheet([(a,1.155,4.036),(a+.144,1.155,4.036),(a+.136,1.118,3.74),
                 (a-.008,1.118,3.74)],'team')
        k.sheet([(a-.008,1.118,3.74),(a+.136,1.118,3.74),(a+.18,1.093,3.531-i*.081)],'team')
    stitch(k,(.977,1.135,3.965),(.976,1.094,3.681),.043,'gold')
    stitch(k,(.898,1.114,3.863),(1.128,1.115,3.863),.032,'gold')
    for side in [-1,1]:
        drying_board(k,side)
        x = side*1.5
        k.box((x,.184,.2),(.915,2.416,.334),'stone')
        # Expose 0.42 m of the plinth at the front for the cup-bearer's feet.
        k.box((x,.342,1.082),(.715,1.909,1.551),'tar')
        k.box((x,.147,1.923),(.922,2.441,.191),'oak')
        k.box((x,-1.279,1.267),(.906,.13,.087),'cut')
        for u in [-1,1]:
            p = x+.377*u
            for v in [-1,1]:
                y = v*1.289
                k.box((p,y,.223),(.211,.243,.38),'sill')
                k.box((p,y,1.335),(.133,.135,2.09),'oak')
                k.box((p,y,1.916),(.157,.168,.084),'cut')
                k.beam((p,y,2.027),(p-u*.29,y,2.315),.088,.08,'cut')
        counter(k,x,True)
        sail(k,x,-.927,1.804,'smoke')
        shield(k,x,-1.391,2.329,.241,'team')
        # Salt barrels and replacement weatherboards in the rear stores.
        for y in [.78,-.676]:
            k.box((x+.365*side,y,1.097),(.095,.089,1.601),'cut')
        k.box((x,1.28,1.647),(.793,.074,.061),'cut')
        k.box((x,1.251,.817),(.653,.044,1.067),'oak')
        k.beam((x-.282,1.278,.697),(x+.23,1.278,1.242),.054,.067,'cut')
        for i in range(2):
            p = x-.174+.331*i
            k.drum((p,1.303,.367),.146,.155,.35,8,'cut' if i else 'oak')
            k.drum((p,1.303,.605),.157,.154,.044,8,'iron')
        for i in range(2):
            fish(k,x-.161+i*.303,1.281,1.638,.82-.046*i)
    drape(k,(-1.916,-1.274,2.291),(-1.925,1.273,2.313),False)


def flywheel(k):
    """An eight-spoke brakewheel with brass wedge keys and a wrought iron tyre."""
    def pt(i, r, v):
        a = tau*i/16
        return (-1.501+r*cos(a),-1.288-v,1.336+r*sin(a))

    rings = [[pt(i,r,v) for i in range(16)] for r,v in
             ((.346,-.081),(.476,-.081),(.476,.071),(.462,.086),(.353,.086),(.346,.065))]
    for j, mat in enumerate(('tar','oak','iron','cut','oak','cut')):
        k.join(rings[j-1], rings[j], mat)
    for i in range(0,16,2):
        k.beam(pt(i,.046,.029),pt(i,.381,.029),.068,.061,'cut')
        k.beam(pt(i,.087,.04),pt(i,.351,.04),.058,.029,'oak')
        k.beam(pt(i-.26,.406,.087),pt(i+.26,.406,.087),.038,.099,'gold')
        spindle(k,pt(i,.403,.111),.019,.03,'iron','y',n=6)
    spindle(k,pt(0,0,-.036),.106,.364,'tar','y','iron')
    spindle(k,pt(0,0,.098),.117,.083,'iron','y','gold')
    spindle(k,pt(0,0,.147),.07,.077,'oak','y','gold',8)
    spindle(k,pt(0,0,.186),.032,.028,'iron','y',n=6)


def scales(k):
    """Bowsprit crane over the scale shop; the unequal load tips the balance."""
    tip = (1.716,-1.496,4.543)
    k.beam((1.026,-.679,3.741),tip,.113,.161,'cut',True)
    k.beam((1.13,-.713,3.182),(1.51,-1.257,4.299),.092,.102,'oak')
    k.beam((1.164,-.645,3.341),(.817,-.117,3.992),.094,.127,'tar')
    k.beam((.739,.08,4.083),tip,.023,.02,'iron')
    for j in [.24,.51,.815]:
        k.box((1.026+.69*j,-.679-.817*j,3.741+.802*j),(.099,.126,.183),'iron')
    spindle(k,tip,.097,.174,'iron','y','gold',9)
    k.beam(tip,(1.716,-1.496,3.918),.022,.022,'iron')
    spindle(k,(1.716,-1.496,4.194),.066,.093,'iron','y','gold',8)
    spindle(k,(1.716,-1.496,3.87),.072,.081,'tar','y','gold',8)
    k.beam((1.322,-1.496,3.937),(2.11,-1.496,3.802),.053,.042,'cut')
    for side in [-1,1]:
        x, y, z = 1.716+.347*side, -1.496, 3.87-.061*side
        k.beam((1.716,y,4.116),(x,y,z),.023,.022,'iron')
        spindle(k,(x,y,z),.045,.068,'iron','y','gold',7)
        for i in range(3):
            a = .334+i*tau/3
            k.beam((x,y,z),(x+.189*cos(a),y+.189*sin(a),z-.52),.015,.015,'tar')
        k.drum((x,y,z-.632),.091,.196,.119,10,'cut')
        k.drum((x,y,z-.533),.208,.208,.039,10,'gold')
        k.drum((x,y,z-.497),.176,.174,.014,10,'tar')
        if side > 0:
            for i in range(3):
                k.box((x-.083+i*.081,y,z-.456),(.078,.168,.056),'iron' if i!=1 else 'gold')


def counting_bridge(k):
    """A pinned two-bay truss; exposed dark joint plates with brass heads."""
    for s in [-1,1]:
        y = s*.721
        k.box((0,y,2.455),(2.707,.16,.192),'oak')
        k.box((0,y,3.324),(2.784,.204,.153),'cut')
        k.box((0,y+s*.075,2.395),(2.69,.026,.026),'cut')
        for i in [-1,1]:
            x = i*1.142
            k.box((x,y,2.889),(.167,.163,1.163),'oak')
            k.beam((i*1.315,y,2.193),(i*.711,y,2.479),.132,.119,'tar')
            k.beam((i*1.126,y-.053,2.514),(i*.016,y-.053,3.293),.089,.113,'cut')
            k.beam((i*.01,y+.055,2.516),(i*1.119,y+.055,3.288),.088,.117,'oak')
            k.beam((x,y,3.237),(x,s*.193,3.832),.127,.106,'tar')
        k.box((0,y,2.885),(.135,.155,.855),'oak')
        for x in [-1.142,0,1.142]:
            for z in [2.457,3.298]:
                k.box((x,y+s*.11,z),(.155,.05,.168),'iron')
                spindle(k,(x,y+s*.141,z),.045,.036,'cut','y','gold',6)
    k.box((0,0,2.459),(2.52,1.414,.117),'tar')
    k.roof((0,0,3.362),3.006,1.908,.721,'coal','tar')
    for s in [-1,1]:
        for i in range(9):
            x = (i-4)*.369
            k.beam((x,0,4.108),(x,s*.979,3.368),.039,.051,'iron')
            if i%2 == 0:
                k.box((x,s*.962,3.358),(.059,.065,.061),'cut')


def bond_tower(k):
    x = -1.501
    k.box((x,-.668,.257),(.959,1.014,.448),'stone')
    k.box((x,-.67,1.757),(.86,.974,2.642),'brick')
    for z in [.458,1.99,3.015]:
        k.box((x,-.668,z),(.924,1.058,.082),'sill' if z<2.4 else 'tar')
    # Stepped brick gable into a twin throat, not a separate chimney pot.
    for i in range(4):
        k.box((x,-.668,3.111+i*.132),(.841-.146*i,1.009,.141),'brick')
    for offset in [-.119,.121]:
        k.box((x+offset,-.852,3.829),(.193,.461,.843 if offset<0 else .661),'brick')
        k.box((x+offset,-.852,4.096 if offset<0 else 4.009),(.216,.515,.071),'clay')
        k.box((x+offset,-.852,4.212 if offset<0 else 4.117),(.229,.528,.098),'iron')
    k.arch((x,-1.181,1.336),.429,.055,.057,'cut',10,rise=.541)
    k.box((x,-1.426,.294),(.63,.056,.129),'iron')
    for u in [-1,0,1]:
        spindle(k,(x+.248*u,-1.455,.294),.044,.043,'cut','y','gold',6)
    k.window(x,-1.16,2.277,.442,.509,'cut')
    for u in [-1,1]:
        for h in [2.416,2.611]:
            k.box((x+.113*u,-1.189,h),(.19,.03,.025),'oak')
        k.box((x+u*.361,-1.156,1.214),(.113,.18,1.684),'brick')
        k.box((x+u*.372,-1.253,.423),(.185,.336,.768),'brick')
        k.box((x+u*.372,-1.253,.78),(.196,.35,.105),'lime')
    k.box((x,-1.284,.298),(.787,.258,.526),'brick')
    k.box((x,-1.278,.563),(.83,.29,.077),'stone')
    for side in [-1,1]:
        for i,z in enumerate([.715,1.143,1.688,2.197,2.702]):
            k.box((x+side*.403,-1.109,z),(.142,.187 if i%2 else .137,.077),'stone')
    flywheel(k)
    # An inspection slit and the furnace hatch are visible from the quay.
    for z,h in [(1.065,.922),(2.639,.452)]:
        k.box((-1.94,-.707,z),(.037,.366,h),'shade')
        for i in [-1,0,1]:
            k.box((-1.96,-.707+.103*i,z),(.034,.026,h),'iron')
        for i in [-1,1]:
            k.box((-1.96,-.707,z+i*h*.5),(.059,.462,.06),'sill')


def loading_bay(k,x,s):
    """Street-scale iron shutters, lower lading doors and guild-colour counterweight."""
    for y in [-.081,1.213]:
        k.box((x+s*.401,y,1.301),(.111,.117,1.912),'oak')
        k.box((x+s*.406,y,.392),(.154,.221,.132),'sill')
        k.beam((x+s*.429,y,1.726),(x+s*.429,.55,2.162),.077,.083,'oak')
    k.box((x+s*.427,.57,.82),(.056,.918,.905),'shade')
    for i in [-1,1]:
        y = .57+.197*i
        k.box((x+s*.453,y,.823),(.03,.37,.787),'oak')
        k.beam((x+s*.464,y-i*.166,.518),(x+s*.464,y+i*.152,1.131),.019,.066,'cut')
        for h in [.551,1.069]:
            k.box((x+s*.468,y+i*.018,h),(.029,.353,.053),'iron')
    k.box((x+s*.431,.56,1.71),(.059,.604,.621),'tar')
    k.box((x+s*.465,.56,1.71),(.023,.548,.566),'team')
    for t in range(4):
        a, b = tau*t/4,tau*(t+1)/4
        k.beam((x+s*.477,.56+.21*cos(a),1.71+.219*sin(a)),
               (x+s*.477,.56+.21*cos(b),1.71+.219*sin(b)),.017,.026,'gold')
    spindle(k,(x+s*.471,.56,1.71),.076,.036,'iron','x','gold',8)


def assay(k):
    counting_bridge(k)
    bond_tower(k)
    scales(k)
    counter(k,1.501,False)
    sail(k,1.501,-.941,1.888,'copper')
    for side in [-1,1]:
        x = side*1.501
        k.box((x,.575,.232),(.951,1.615,.399),'stone')
        k.box((x,.566,1.359),(.851,1.567,1.939),'brick' if side<0 else 'plaster')
        for u in [-1,1]:
            p = x+u*.369
            k.box((p,.591,1.295),(.129,1.662,.114),'tar')
            k.box((p,1.29,1.307),(.137,.144,1.977),'oak')
            k.box((p,1.291,.421),(.184,.222,.147),'lime')
        k.box((x,.556,2.192),(.93,1.693,.147),'cut')
        k.beam((x-.203,-.089,2.861),(x-.203,1.326,2.325),.115,.156,'oak')
        k.beam((x+.203,-.089,2.861),(x+.203,1.326,2.325),.115,.156,'oak')
        k.extrude([(x-.542,-.201,2.965),(x+.542,-.201,2.965),
                   (x+.542,1.525,2.319),(x-.542,1.525,2.319)],(0,0,.083),'coal')
        for dx in [-.513, -.19, .19, .513]:
            k.beam((x+dx,-.193,3.053),(x+dx,1.537,2.402),.041,.041,'iron')
        k.box((x,1.476,2.322),(1.098,.127,.107),'oak')
        k.box((x,1.362,1.168),(.566,.063,.849),'shade')
        for u in [-1,0,1]:
            k.box((x+.243*u,1.404,1.168),(.044,.054,.864),'cut')
            k.box((x,1.403,1.168+.431*u),(.621,.057,.042),'cut')
        loading_bay(k,x,side)
        for y in [.024,1.118]:
            k.box((x-side*.411,y,1.212),(.092,.118,2.055),'oak')
            k.beam((x-side*.428,y,1.557),(x-side*.428,.57,2.17),.055,.103,'oak')
        k.box((x-side*.443,.578,1.145),(.054,.688,.941),'tar')
        for j in [-1,0,1]:
            k.box((x-side*.464,.578+.191*j,1.145),(.026,.045,.94),'cut')
    # The assayer stands on this step, between the bullion and the scale weights.
    k.box((1.501,-.664,.2),(.883,.934,.334),'brick')
    k.box((1.501,-.264,1.291),(.85,.148,1.947),'brick')
    for x in [1.093,1.909]:
        k.box((x,-.555,1.28),(.075,.685,1.952),'brick')
    k.extrude([(1.078,-.204,2.201),(1.922,-.204,2.201),(1.922,-.204,2.533),
               (1.195,-.204,3.132),(1.078,-.204,3.132)],(0,-.711,0),'plaster')
    for x in [1.126,1.88]:
        k.box((x,-1.314,.254),(.184,.209,.439),'stone')
        k.box((x,-1.314,1.311),(.093,.114,1.816),'oak')
        k.beam((x,-1.311,2.029),(x,-.651,2.415),.073,.091,'cut')
        k.box((x,-.887,2.371),(.093,.13,.353),'oak')
        k.beam((x,-1.315,1.668),(x,-.887,1.92),.087,.075,'cut')
    k.box((1.501,-.928,2.185),(.903,.136,.144),'tar')
    k.box((1.501,-1.245,1.36),(.92,.191,.085),'cut')
    for y in [-1.093,-.741,-.346,.083]:
        k.beam((1.195,y,3.234),(2.127,y,2.461),.049,.055,'iron')
    k.beam((1.195,-1.129,3.163),(2.141,-1.129,2.376),.093,.101,'cut')
    k.box((2.098,-.427,2.393),(.064,1.471,.092),'oak')
    k.box((1.501,-.355,1.018),(.692,.067,.564),'shade')
    for z in [1.289,.775]:
        k.box((1.501,-.458,z),(.698,.265,.061),'cut')
    for i in range(5):
        x = 1.247+.124*i
        k.drum((x,-.429,.8),.058,.043,.225+.076*cos(i),6,'gold' if i%2 else 'iron')
        k.drum((x,-.429,1.006+.076*cos(i)),.043,.022,.04,6,'cut')
    k.box((1.225,-1.166,2.583),(.35,.05,.487),'team')
    spindle(k,(1.225,-1.199,2.57),.106,.047,'iron','y','gold',8)
    spindle(k,(1.225,-1.232,2.57),.058,.027,'oak','y','team',8)
    for x in [1.088,1.356]:
        k.beam((x,-1.186,2.76),(x,-.865,2.867),.032,.04,'iron')
    k.beam((1.22,-.904,2.716),(1.846,-.904,2.229),.069,.081,'oak')
    k.extrude([(1.195,-1.119,3.15),(2.127,-1.119,2.377),
               (2.127,.293,2.377),(1.195,.293,3.15)],(0,0,.087),'coal')
    # Evening weighing light, hung below the brass pans and clear of the scales.
    k.beam((1.898,-1.122,2.511),(2.181,-1.364,2.496),.062,.054,'iron')
    k.beam((2.152,-1.348,2.497),(2.152,-1.348,2.286),.025,.026,'tar')
    for z,r,t,h,m in [(1.91,0,.107,.111,'iron'),(2.006,.085,.109,.231,'honey'),
                      (2.218,.124,.038,.103,'iron')]:
        k.drum((2.152,-1.348,z),r,t,h,6,m)
    for i in range(4):
        a = tau*i/4
        k.beam((2.152+.085*cos(a),-1.348+.085*sin(a),1.997),
               (2.152+.107*cos(a),-1.348+.107*sin(a),2.235),.016,.019,'iron')


def build(k, style):
    if style == 'nordic_viking':
        strand(k)
    elif style == 'ironforge_guild':
        assay(k)
    else:
        raise ValueError(style)
