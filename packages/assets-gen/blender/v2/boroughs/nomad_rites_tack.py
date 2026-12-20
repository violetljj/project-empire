"""Light campaigning gear outside the khan's tent."""
from math import cos, sin, tau
from nomad_rites import pole, pennon


def wheel(k):
    """A tyre and bent-ash felloe at rest against the rider's lean-to."""
    def at(u, z, d):
        return 1.008+.83*u+.558*d-.091*z, -.788+.558*u-.83*d+.079*z, .376+z

    def pt(i, r, d):
        return at(r*cos(tau*i/20),r*sin(tau*i/20),d)

    for i in range(20):
        rim = [(.292,-.041),(.357,-.041),(.364,-.03),(.364,.03),
               (.353,.049),(.29,.049),(.282,.034),(.292,-.041)]
        for j,mat in enumerate(['oak','iron','iron','iron','cut','oak','tar']):
            k.panel([pt(i,*rim[j]), pt(i+1,*rim[j]),
                     pt(i+1,*rim[j+1]), pt(i,*rim[j+1])], mat)
    for i in range(10):
        k.beam(pt(2*i,.066,0.),pt(2*i,.31,0.),.026,.043,'oak')
    for r, d, e, mat in [(.088,-.121,.081,'tar'),(.092,.078,.103,'gold'),(.065,.097,.13,'oak')]:
        points = [pt(i,r,d) for i in range(0,20,2)]
        k.extrude(points, (.558*(e-d), -.83*(e-d), 0.), mat)


def bows(k):
    """Recurved tips and a string form a distinct negative space. No decal."""
    for s in (-1,1):
        k.beam((-1.013+.237*s,-.817,.012),(-1.012+.219*s,-.699,.801),.061,.055,'tar')
    for z in (.29,.604):
        k.beam((-1.294,-.811,z),(-.772,-.741,z),.047,.056,'cut')
    for n in range(2):
        def local(p, z):
            return -1.161+n*.214+p+.047*z, -.868+.092*z+.046*n, .536+.425*z-.064*n

        limbs = [(0.,.0),(.024,.29),(.068,.518),(.07,.773),(.012,.929),(.021,1.095)]
        for s in (-1, 1):
            for j in range(5):
                x,v = limbs[j]
                y,w = limbs[j+1]
                mat = ('tar','cut','cut','oak','gold')[j]
                k.beam(local(x,s*v),local(y,s*w),.026,.033-.003*j,mat)
            k.beam(local(.021,s*1.095), local(-.083,s*.713),.012,.013,'linen')
        k.beam(local(-.083,-.713),local(-.083,.713),.012,.013,'linen')
        k.beam(local(0.,0.),(-1.152+n*.214,-.751,.603),.047,.051,'wine')

    # A leather quiver turns back from the edge of the stand.
    x, y = -.788, -.974
    pole(k,[(x,y,.023,.091), (x-.039,y,.295,.11), (x-.074,y,.48,.088)],'oxblood',9)
    for z in (.124,.425):
        k.drum((x-.145*z,y,z),.109,.107,.056,9,'honey')
    for j in range(6):
        a = j*.88
        tip = (x-.147+.116*cos(a), y+.084*sin(a), .742+.05*sin(2.17*j))
        k.beam((x-.062+.061*cos(a), y+.057*sin(a),.363),tip,.015,.018,'cut')
        u,v,z = tip
        k.sheet([tip, (u+.027,v-.026,z-.017),(u+.052,v-.031,z-.121),(u+.01,v,z-.074)],
                'linen' if j%2 else 'madder')


def wolf(k):
    """A black tug, with a lance instead of the White Ordu's three flames."""
    x, y, z = .96, .749, 2.571
    pole(k,[(x+.074,y-.061,.022,.074), (x,y,1.209,.057), (x,y,z,.031)],'tar',8)
    k.drum((x+.067,y-.057,.016), .118,.076,.274,7,'oak')
    for h in (1.274,1.614,z-.216,z-.065):
        k.drum((x,y,h), .061,.057,.053,7,'gold')
    k.drum((x,y,z-.132),.076,.091,.082,7,'honey')
    k.drum((x,y,z-.061),.038,.077,.065,5,'gold')
    k.drum((x,y,z-.004),.077,0.,.261,5,'gold')
    k.drum((x,y,z-.319),.141,.066,.155,8,'cut')

    def section(a, h, d, r):
        return [(x+d*cos(a)+r*cos(j*tau/5)+.279*h*h, y+d*sin(a)+r*sin(j*tau/5)-.032*h,
                 z-.211-h) for j in range(5)]
    for i in range(8):
        a = i*tau/8
        h = .741+.111*sin(i*1.441)
        sections = [section(a,*v) for v in [(0.,.067,.026),(.167,.124,.062),
                                              (h*.61,.138,.04),(h,.187,.008)]]
        for j in range(3):
            k.join(sections[j+1],sections[j], 'chestnut' if i%4 == 1 else 'mane')
    pennon(k,(x,y,z-.088),(.533,-.085,-.248),.17,'team',1.6,'honey')
    pennon(k,(x,y,z-.131),(.47,-.137,-.369),.072,'wine',.82,'madder')
