"""The road well is an early landmark. A large handwheel and a small shaded
drawing platform frame the water. A camel can drink at the lower trough
without stepping over the wellhead or fouling the household supply.
"""
from math import cos, sin, pi, tau

from bastion_standards import standard
from caravan_craft import awning, plane, rim, wheel
from desert_oasis_lanes import jar
from desert_oasis_masons import corners
from keep_stone import courses, roundel


def _stone_lining(k,x,y):
    ring = roundel(x,y,16)
    courses(k,ring,[(.028,.552,None),(.091,.549,'sill'),(.142,.508,'stone'),
                    (.278,.486,'lime'),(.339,.516,'fossil'),(.352,.497,'stone'),
                    (.352,.392,'quarry'),(.287,.384,'stone'),(.201,.388,'copper')])
    k.panel(ring(.389,.206),'pool')
    # Dressed voussoirs touch a continuous masonry throat below the rim.
    for i in range(16):
        top = .433+.015*sin(i*2.19)
        a,b = (i-.48)*tau/16,(i+.48)*tau/16

        def wedge(r,u,h):
            return [(x+w*cos(t),y+w*sin(t),h) for w,t in ((u,a),(r,a),(r,b),(u,b))]

        base = wedge(.506,.389,.344)
        lid = wedge(.51,.386,top)
        k.join(base,wedge(.531,.369,top-.033),'lime')
        k.join(wedge(.531,.369,top-.033),lid,'fossil')
        k.panel(lid,'chalk' if i%3 else 'plaster')


def _drinker(k):
    # Low, wet turquoise lining below an irregular warm stone lip.
    x,y = .621,-.558
    ring = corners(x,y,.484,.669,.026,.113)
    for w,d,z,m in ((.432,.638,.171,'stone'),(.474,.684,.209,'lime'),
                    (.468,.675,.251,'plaster'),(.331,.549,.251,'fossil'),
                    (.313,.534,.195,'quarry'),(.311,.531,.155,'copper')):
        nxt = corners(x,y,w,d,z,.104)
        k.join(ring,nxt,m)
        ring = nxt
    k.panel(ring,'pool')
    # Water is poured by hand from the wood shelf. There is no uphill stream.
    for x in (.259,.36):
        k.beam((x,-.343,.125),(x+.046,-.572,.429),.052,.061,'oak')
    for i in (-1,0,1):
        k.box((.314+.076*i,-.511,.441),(.074,.337,.047),'cut' if i else 'oak')


def _winch(k,x,y):
    h = 1.048
    for u in (x-.544,x+.566):
        k.drum((u,y,.026),.118,.102,.247,8,'stone')
        k.drum((u,y,.211),.121,.113,.085,8,'lime')
        k.beam((u,y,.23),(u,y,1.471),.116,.112,'oak',True)
        k.beam((u,y+.319,.056),(u,y,.826),.071,.074,'tar',True)
        k.box((u,y,h),(.154,.193,.188),'cut')
        for level in (.865,1.145):
            k.box((u,y,level),(.138,.149,.057),'iron')
    # A turned cedar axle and one continuous rope winding down to the bail.
    axle = plane((x,y,h),(0,1,0),(0,0,1))
    rim(k,axle,.062,0.,1.422,12,'oak')
    for offset in (-.193,.149):
        rim(k,axle,.095,0.,.044,12,'cut',offset)
    wheel(k,(-.839,y,h),-1,.337,18,7)
    k.beam((-.962,y-.186,h+.205),(-.817,y-.186,h+.205),.046,.053,'oak',True)
    k.beam((-.963,y-.186,h+.205),(-.917,y-.186,h+.205),.066,.073,'cut',True)
    r = .072
    for i in range(57):
        u = i/56
        a = pi+8*tau*u
        # The line runs off the near side of the shaft, not through its hub.
        ring = [(x+.102-.231*u+.014*cos(j*pi/2),y+(r+.014*sin(j*pi/2))*cos(a),
                 h+(r+.014*sin(j*pi/2))*sin(a)) for j in range(4)]
        if i:
            k.join(last,ring,'reed')
        last = ring
    x,y = x-.129,y-r
    k.beam((x,y,h),(x,y,.746),.023,.022,'reed')
    for s in (-1,1):
        k.beam((x,y,.747),(x+s*.125,y,.605),.017,.022,'iron')
    bucket = roundel(x,y,10)
    courses(k,bucket,[(.414,.091,None),(.428,.099,'iron'),(.551,.118,'oak'),
                      (.597,.123,'cut'),(.618,.132,'iron'),(.618,.097,'cut'),
                      (.524,.086,'tar')],bottom=True)
    k.panel(bucket(.091,.538),'pool')


def _shade(k):
    lf,rf = (-.681,-.079,1.418),(.429,-.079,1.444)
    lb,rb = (-.742,.708,1.187),(.39,.649,1.248)
    for front,back in ((lf,lb),(rf,rb)):
        x,y,z = back
        k.beam((x,y,.031),(x,y,z+.042),.078,.081,'oak',True)
        seat = tuple(.3*u+.7*v for u,v in zip(front,back))
        k.beam((x,y,z-.289),seat,.042,.046,'cut')
        k.beam(back,front,.043,.05,'tar')
    awning(k,lf,rf,lb,rb,.128,.047,'linen','madder')
    k.box((.431,-.094,1.222),(.396,.121,.054),'oak')
    standard(k,'desert_oasis',(.446,-.225,1.221),.293,.449)


def _date(k, x, y):
    """Short, leaning date palm. Low fronds turn to straw under the new spears."""
    def ring(t, w):
        u = x-.083*sin(t*3.12)
        v = y+.056*sin(2.12*t)
        return [(u+w*cos(i*tau/9+.67*t), v+w*sin(i*tau/9+.67*t), .027+1.335*t)
                for i in range(9)]

    old = ring(0., .124)
    for j in range(14):
        t = (j+1)/14.
        w = .054+.038*t**9+.041*(1.-t)**6+.006*cos(t*13.)
        for f, size, tone in ((t-.016, .91*w, 'oak'), (t, w, 'cut' if j%3 else 'tar')):
            new = ring(f, size)
            k.join(old, new, tone)
            old = new
    k.panel(old, 'oak')
    x, y, z = x-.002, y+.047, 1.354
    for j in range(14):
        a = j*2.399+.127
        level = j/13
        length = (.289+.031*cos(4.13*j))*(1.-.37*level**3)

        def pt(t, side=0., drop=0.):
            u = t*length
            v = side*length
            h = (.472+.395*level)*sin(2.465*t)+(.988*level-.804)*t*t
            return (x+u*cos(a)-v*sin(a), y+v*cos(a)+u*sin(a),
                    z+length*(h-drop-.31*abs(side)))

        colour = 'turf' if j < 3 else 'leaf' if j%3 else 'sage'
        # A central rachis and a herringbone of lanceolate leaflets. Broken
        # tips and the fine strips of sky between them survive the high view.
        for i in range(6):
            t = i/6.
            r = .172*sin(t*2.561+.413)+.027
            k.sheet([pt(t, -.037), pt(t, .037), pt(t+.168, .03), pt(t+.168, -.03)], colour)
            for s in (-1, 1):
                wing = s*r*(.89+.117*cos(j*7.43+4.13*i+s))
                k.sheet([pt(t, s*.015), pt(t+.086, wing*.844), pt(t+.236, wing, .023),
                         pt(t+.167, s*.012)], colour if (j+i)%3 else 'sage')
    for s in (-1, 1):
        k.beam((x, y, z), (x+s*.113, y-.084, z-.129), .012, .011, 'oak')
        for i in range(5):
            u, v = x+s*.113+.023*cos(2.4*i), y-.084+.024*sin(2.4*i)
            h = z-.128-.018*i
            k.drum((u, v, h), .014, .025, .045, 5, 'spice' if i % 2 else 'unglazed')


def road_well(k):
    x,y = -.137,-.079
    _stone_lining(k,x,y)
    _drinker(k)
    _winch(k,x,y)
    _shade(k)
    _date(k,.658,.522)
    jar(k,-.673,.374,.035,.132,.294,'clay')
    jar(k,-.421,.589,.035,.145,.364,'copper')
