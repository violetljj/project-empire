"""The local skyline, from a stone drum and slate lozenge to an iron signal cage."""
from math import cos, pi, sin, tau
from watch_frontier import (beam, block, cloth, corbel, course, gallery,
                            octant, pennon, shaft, side)


def spire(k, z, radius, rise, mat, ribs, n=8):
    def ring(r, h):
        return [(radius*r*cos(tau*(i+.5)/n), radius*r*sin(tau*(i+.5)/n), z+rise*h)
                for i in range(n)]
    base, flare, shoulder, cap = (ring(1., 0.), ring(.795, .107),
                                  ring(.538, .427), ring(.088, .967))
    k.panel(base[::-1], 'tar')
    for a,b in ((base, flare), (flare, shoulder), (shoulder, cap)):
        k.join(a, b, mat)
        for u,v in zip(a, b):
            k.beam(u, v, .025, .026, ribs)
    for u,v in zip(base, base[1:]+base[:1]):
        k.beam(u, v, .044, .048, 'cut')
    k.drum((0, 0, z+rise*.894), .076, .033, .113, 8, ribs)
    k.drum((0, 0, z+rise+.014), .042, .005, .137, 8, 'gold')


def hoard(k, z):
    # Octagonal, roofed, timber fighting gallery with a deep shadow ribbon.
    cut = .552
    course(k, .403, .403, z-.067, .083, 'tar', cut)
    course(k, .392, .392, z+.016, .184, 'oak', cut)
    course(k, .412, .412, z+.194, .046, 'cut', cut)
    course(k, .4, .409, z+.433, .067, 'oxblood', cut)
    for a,b in zip(octant(.261, cut, z-.263), octant(.38, cut, z-.062)):
        k.beam(a, b, .062, .064, 'tar')
    corners = octant(.368, cut, z+.02)
    for j, (x,y,_) in enumerate(corners):
        k.box((x, y, z+.268), (.065, .065, .514), 'cut')
        k.box((x, y, z+.42), (.084, .084, .065), 'oak')
        for i in (j-1, (j+1) % 8):
            u,v,_ = corners[i]
            k.beam((x, y, z+.312), (x*.694+u*.306, y*.694+v*.306, z+.45), .029, .036, 'oak')
    spire(k, z+.491, .493, .712, 'slate', 'copper')
    for i in (0, 3):
        cloth(k, i, z+.179, .432, .311, .606, 'shield', 'linen', crest='west_europe')


def felt(k, z):
    from steppe_nomad import _fly
    k.drum((0,0,z-.088), .427, .46, .096, 12, 'tar')
    k.drum((0,0,z), .412, .419, .213, 12, 'oak')
    k.drum((0,0,z+.118), .426, .426, .076, 12, 'indigo')
    k.drum((0,0,z+.202), .449, .449, .034, 12, 'cut')
    hem = []
    for j in range(8):
        a = tau*j/8+pi/8
        c,s = cos(a),sin(a)
        k.beam((.246*c, .246*s, z-.371), (.428*c, .428*s, z-.044), .063, .051, 'oak')
        k.beam((.383*c, .383*s, z-.049), (.355*c, .355*s, z+.574), .047, .047, 'cut')
        hem.append((.491*c, .491*s,z+.541))
    _fly(k,(.031, 0.,z+.963), hem, braid='indigo',simple=True)
    k.drum((.03, 0, z+.98), .024, .015, .252, 6, 'tar')
    for j in range(4):
        a = j*tau/4
        x,y = .075*cos(a), .075*sin(a)
        k.beam((.03, 0, z+1.193), (x+.03, y, z+1.167), .021, .024, 'gold')
        k.drum((x+.03, y, z+1.003), .027, .014, .166, 6, 'linen')
    for i in (0, 3):
        cloth(k, i, z+.153, .449, .278, .549, 'fork', 'straw', crest='steppe_nomad')


def eastern(k, z):
    gallery(k, z, 'oxblood', 'cut')
    for i in range(4):
        block(k, i, 0, .294, z+.525, .56, .059, .081, 'jade')
        for x in (-.296, 0., .296):
            for j in range(2):
                block(k, i, x, .331+.044*j, z+.517+.055*j,
                      .103+.079*j, .126, .047, 'gold' if j else 'oxblood')
    k.roof((0,0,z+.579), .895, .895, .234, 'jade', 'cut', hip=.398, sweep=.114)
    k.box((0,0,z+.839), (.614,.61,.282), 'oxblood')
    k.roof((0,0,z+.881), .82, .763, .30, 'jade', 'oxblood', hip=.238, sweep=.119)
    for s in (-1,1):
        k.beam((s*.157,0,z+1.225), (s*.249,0,z+1.342), .042,.041,'gold')
        k.drum((s*.241,0,z+1.324),.036,.017,.081,6,'gold')
    cloth(k, 0, z+.216, .438, .334, .608, 'step', crest='east_asia')
    for x in (-.202,.202):
        cloth(k, 3, z+.215, .45, .143, .433, 'taper', x=x)


def stucco(k, z):
    # The mantlet windows step back below a parapet of forked merlons.
    course(k,.412,.389,z-.067,.514,'sand',.102)
    for i in range(4):
        for u in (-.27, -.137,0.,.137,.27):
            corbel(k, i, u, .374, z-.052, 'lime')
        for u in (-.17, .17):
            block(k, i, u, .408, z+.202, .131,.027,.284,'shade')
            for s in (-1,1):
                block(k, i, u+s*.081,.421,z+.191,.044,.068,.286,'fossil')
                beam(k, i, (u+s*.09,.421,z+.31), (u,.421,z+.397), .058,.044,'fossil')
            block(k,i,u,.42,z+.071,.237,.087,.039,'clay')
        for u in (-.33, 0., .33):
            block(k,i,u,.342,z+.61,.16,.119,.282,'lime')
            block(k,i,u,.342,z+.738,.188,.126,.04,'fossil')
            for s in (-1,1):
                block(k,i,u+s*.059,.342,z+.783,.058,.108,.075 if i%2 else .086,'lime')
    for h,tone in [(-.06,'turquoise'),(.44,'fossil'),(.493,'turquoise')]:
        course(k,.422,.422,z+h,.047,tone,.101)
    k.box((0,0,z+.539), (.7,.7,.011), 'loam')
    # Corner masts bear the weight of wet canvas, not just a decorative spike.
    k.cloth((.006, .015, z+1.039), .604, .612, .119, .104, 'linen', 'madder')
    for x in (-.297,.31):
        for y,h in ((-.291,.942), (.32,1.06)):
            k.drum((x,y,z+.532),.026,.017,h-.503,7,'tar')
            k.drum((x,y,z+h),.038,.008,.089,7,'gold')
    for i in (0, 3):
        cloth(k,i,z+.047,.447,.31,.677,'scallop','linen',crest='desert_oasis')


def norse(k, z):
    gallery(k, z, 'tar', 'oak')
    # Projecting carved rakes. The solid end gables occupy the upper triangle only.
    k.roof((0,0,z+.627),.889,.871,.517,'moss_tile','cut',axis='y')
    for sign in (-1,1):
        y = sign*.402
        k.sheet([(-.412,y,z+.626),(.412,y,z+.626),(0,y,z+1.141)], 'tar')
        for n in range(-2,3):
            k.box((n*.114,y,z+.637+.5*(.462-.131*abs(n))),(.043,.063,.462-.131*abs(n)),'oak')
        for s in (-1,1):
            rake = y+s*.005
            k.beam((s*.429, rake, z+.589),(-s*.097,rake,z+1.258),.068,.061,'cut')
            k.beam((-s*.097,rake,z+1.246),(-s*.147,rake,z+1.265),.057,.064,'honey')
        k.beam((0,y,z+1.1),(0,y*1.113,z+1.277),.063,.06,'tar')
        k.box((0,sign*.451,z+1.141),(.073,.052,.071),'honey')
    cloth(k, 3, z+.218, .437, .354, .603, 'fork', 'linen', crest='nordic_viking')
    # A round shield covers the end of the rail.
    for i, (r, tone) in enumerate(((.209,'iron'),(.184,'team'),(.069,'gold'))):
        k.extrude([(r*cos(a*tau/12),-.432-i*.018,z+.098+r*sin(a*tau/12))
                   for a in range(12)], (0.,-.021,0.), tone)


def palace(k, z):
    k.drum((0,0,z-.074),.402,.464,.138,12,'brick')
    k.drum((0,0,z+.064),.439,.436,.172,12,'snow')
    k.drum((0,0,z+.236),.45,.45,.04,12,'fossil')
    # A genuine hollow arched gallery, not an opaque drum painted black.
    def xy(a, z, radius=.38):
        return (radius*cos(a), radius*sin(a), z)
    for j in range(8):
        a=(j+.5)*pi/4
        k.drum(xy(a,z+.265),.045,.038,.291,7,'plaster')
        k.drum(xy(a,z+.512),.054,.065,.064,7,'fossil')
        k.beam(xy(a,z-.137,.299),xy(a,z+.094,.427),.062,.057,'brick')
        for s in (-1,1):
            b,c=a+pi*s/8,a+pi*s*.048
            k.beam(xy(a,z+.542),xy(c,z+.627),.084,.069,'brick')
            k.beam(xy(c,z+.627),xy(b,z+.667,.352),.087,.071,'brick')
    k.drum((0,0,z+.658), .434, .467, .082, 12, 'fossil')
    k.dome((0,0,z+.719), .467, .396, 12, 'terra')
    for j in range(8):
        a=tau*j/8
        prev=xy(a,z+.739,.47)
        for m in range(1,5):
            b=m*pi/8
            nxt=xy(a,z+.737+.391*sin(b),.47*cos(b))
            k.beam(prev,nxt,.021,.022,'gold')
            prev=nxt
    k.drum((0,0,z+1.092),.059,.012,.18,8,'gold')
    for i in (0,3):
        cloth(k,i,z+.218,.451,.299,.634,'taper',crest='byzantine_med')


def terrace(k):
    # Battered basalt shoulder, perforated stone comb and a jade lintel.
    for j in range(3):
        r=.454-.047*j
        z=.031+.426*j
        course(k,r,r-.087,z,.331,'stone' if j < 2 else 'lime',.159)
        course(k,r-.039,r-.039,z+.331,.077,'quarry',.14)
        course(k,r-.048,r-.048,z+.408,.028,'copper',.14)
        for i in range(4):
            if i==0 and j==0:
                continue
            for s in (-1,1):
                x=s*(r-.114)
                beam(k,i,(x,r-.014,z+.019),(x,r-.083,z+.321),.047,.047,'sill')
            block(k,i,0,r-.039,z+.38,.126,.047,.102,'gold')
    k.door(0,-.416,.046,.21,.311)
    course(k,.393,.393,1.309,.246,'oxblood',.07)
    course(k,.432,.432,1.539,.085,'lime',.07)
    for i in range(4):
        for u in (0, .307):
            block(k,i,u,.307,1.821,.117,.117,.427,'lime')
            block(k,i,u,.307,2.005,.152,.152,.079,'copper')
        for u in (-.242, 0, .242):
            block(k,i,u,.381,1.455,.169,.053,.158,'gold')
            block(k,i,u,.416,1.455,.087,.025,.106,'jade')
    for z,r,h,mat in [(2.013,.419,.117,'lime'),(2.13,.473,.057,'copper'),(2.187,.402,.094,'oxblood')]:
        course(k,r,r-.024,z,h,mat,.077)
    for u in range(-2,3):
        x=u*.158
        k.box((x,0,2.443),(.081,.206,.39-.045*abs(u)),'lime')
        k.box((x,0,2.631-.0225*abs(u)),(.116,.269,.063),'gold')
    for s in (-1,1):
        k.box((0,s*.133,2.511),(.701,.089,.071),'jade')
    k.box((0,0,2.687),(.317,.268,.101),'lime')
    for i in (0,3):
        cloth(k,i,1.591,.445,.321,.554,'step','honey',crest='meso_sun')


def foundry(k):
    shaft(k,.324,.173,1.612,'brick','stone','iron','ironforge_guild')
    for i in range(4):
        for s in (-1,1):
            block(k,i,s*.266,.319,1.036,.077,.083,1.259,'iron')
            for h in (.47,.77,1.19,1.549):
                block(k,i,s*.266,.365,h,.049,.039,.043,'gold')
    gallery(k,1.78,'iron','oak')
    for z, r, end, h, mat in ((2.39,.458,.466,.066,'gold'),(2.456,.466,.312,.182,'coal'),
                             (2.638,.321,.321,.064,'iron')):
        course(k,r,end,z,h,mat,.194)
    # A perforated metal crown with a central cowl and corner clamps.
    for i in range(4):
        for x in (-.229,.229):
            block(k,i,x,.246,2.798,.07,.073,.262,'iron')
            beam(k,i,(x*1.54,.386,2.411),(x,.246,2.682),.049,.047,'cut')
        block(k,i,0,.239,2.88,.534,.097,.066 if i%2 else .074,'gold')
        for h in (2.71,2.783):
            block(k,i,0,.253,h,.421,.037,.029,'cut')
    course(k,.309,.183,2.908,.132,'copper',.232)
    pennon(k,0,0,3.159)
    for i in (0,3):
        cloth(k,i,1.987,.439,.336,.539,'fork',crest='ironforge_guild')


def crown(k, style, z):
    {'west_europe':hoard, 'steppe_nomad':felt, 'east_asia':eastern,
     'desert_oasis':stucco, 'nordic_viking':norse, 'byzantine_med':palace}[style](k, z)
