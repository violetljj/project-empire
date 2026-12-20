"""The school of wisdom. A ring of shaded book niches faces a raised
reading court; the brass instrument occupies its own west observing terrace.
It has no minaret, ceremonial stair or throne balcony.
"""
from math import pi, sin, cos, tau

from bastion_standards import standard
from caravan_craft import plane, rim
from desert_oasis_lanes import jar, oriel
from desert_oasis_masons import corners, wall
from desert_oasis_ornament import arcade, column
from keep_stone import courses, roundel


def _niche(k,x,y,a,j):
    """A narrow book press in the shade of each bay, except the two doors."""
    c,s = cos(a),sin(a)

    def point(t,d,h):
        return x+d*c-t*s,y+d*s+t*c,h

    lo = .293 if j in (0,4) else .476
    k.panel([point(t,.653,h) for t,h in ((-.238,lo),(.238,lo),(.238,1.273),(-.238,1.273))],'shade')
    for t in (-.229,.229):
        k.beam(point(t,.655,lo),point(t,.655,1.279),.041,.053,'oak')
    if j in (0,4):
        for i in (-1,1):
            k.panel([point(u,.667,h) for u,h in
                     ((i*.012,lo),(i*.203,lo),(i*.203,1.239),(i*.012,1.239))][::i],'oak')
        for z in (.469,.967):
            k.beam(point(-.211,.684,z),point(.211,.684,z),.032,.042,'iron')
        return
    levels = (.521,.752,.996,1.248)
    for z in levels:
        k.beam(point(-.246,.679,z),point(.246,.679,z),.142,.042,'cut')
    for level,z in enumerate(levels[:-1]):
        for i in range(6):
            t = -.201+.068*i
            h = z+.157+.025*((i+j+level)%3)
            outline = ((t,z+.019),(t+.058,z+.019),(t+.063,h),(t+.006,h))
            k.panel([point(u,.719,v) for u,v in outline],
                    ['madder','reed','linen','slate','oak','wine'][(i+j+level)%6])


def _reading_ring(k,x,y):
    base = roundel(x,y,8)
    courses(k,base,[(.026,1.117,None),(.138,1.086,'stone'),(.197,1.059,'fossil'),
                    (.244,1.019,'lime'),(.302,1.054,'plaster')],top=True)
    courses(k,base,[(.289,.704,None),(1.533,.689,'sand')],top=True)
    for i in range(8):
        a = i*tau/8-pi/2
        c,s = cos(a),sin(a)
        u,v = x+.928*cos(a+pi/8),y+.928*sin(a+pi/8)
        column(k,u,v,.294,1.149,.092)
        arcade(k,x+.915*c,y+.915*s,1.139,.299,.313,.083,1.561,.142,
               axes=(-s,c),bands=('fossil','plaster'),count=8)
        _niche(k,x,y,a,i)
    courses(k,base,[(1.54,1.014,None),(1.597,1.101,'fossil'),(1.656,1.077,'peacock'),
                    (1.679,1.008,'plaster')],bottom=True,top=True)
    for s in (-1,1):
        standard(k,'desert_oasis',(x+.355*s,y-.991,1.151),.252,.488)


def _melon(k,x,y):
    """Folded earthen shell. The ribs meet at a brass zenith sight."""
    z = 1.689
    n = 36

    def ring(r,h,rib):
        out = []
        for j in range(n):
            a = (j+.5)*tau/n
            d = r+rib*(.77 if j%3 else -.77)
            out.append((x+d*sin(a),y-d*cos(a),z+h))
        return out

    last = ring(.846,-.031,0.)
    for r,h,relief,material in (
            (.942,.051,0.,'peacock'),(.926,.086,.011,'copper'),(.868,.148,.039,'plaster'),
            (.81,.281,.063,'plaster'),(.70,.426,.071,'plaster'),(.532,.559,.057,'plaster'),
            (.325,.681,.036,'plaster'),(.146,.766,.019,'plaster'),(.052,.849,0.,'copper')):
        nxt = ring(r,h,relief)
        for j in range(n):
            m = 'fossil' if material=='plaster' and j%3 == 0 else material
            k.panel([last[j-1],last[j],nxt[j],nxt[j-1]],m)
        last = nxt
    k.panel(last,'gold')
    k.drum((x,y,2.49),.086,.069,.095,10,'copper')
    k.drum((x,y,2.569),.06,.033,.155,8,'gold')
    # A thin crown of brass, open at the centre, unlike the guild crescent.
    bezel = plane((x,y,2.791),(.872,-.49,0.),(0.,0.,1.))
    rim(k,bezel,.109,.081,.03,16,'gold')
    k.beam(bezel(-.032,-.047),bezel(.031,.119),.019,.023,'gold')


def _stairs(k):
    # Short, successive treads lead from the court up to the observing shelf.
    for j in range(9):
        y,h = -1.234+.135*j,.143+.116*j
        lo = corners(-.953,y,.619,.148,.024,.026)
        hi = corners(-.953,y,.608,.143,h,.032)
        k.join(lo,hi,'lime')
        k.panel(hi,'chalk' if j%3 else 'fossil')
    for i in range(3):
        u,v = -1.267+.461*i,.236+.386*i
        k.drum((-1.297,u,.034),.061,.042,v-.022,6,'lime')
    k.beam((-1.298,-1.286,.239),(-1.298,-.118,1.211),.073,.092,'cut',True)


def _astrolabe(k):
    """Inclined planispheric brass astrolabe. A moving rule spans two sights."""
    x,y = -1.005,.108
    wall(k,-.954,.388,.861,1.148,1.074,'sand')
    oriel(k,-1.365,.409,.344,.638,.431,axis=(0,-1),projection=.089)
    _stairs(k)
    k.drum((x,y,1.063),.342,.306,.083,12,'peacock')
    k.drum((x,y,1.133),.302,.226,.092,12,'fossil')
    p = plane((x-.013,y-.107,1.644),(.862,-.508,0.),(.259,.425,.864))
    for sign in (-1,1):
        u = x+.144*sign
        k.beam((u,y,1.194),p(.232*sign,-.129,-.013),.071,.084,'tar',True)
        k.beam((u,y-.067,1.167),p(.24*sign,-.272,.021),.057,.069,'gold')
    rim(k,p,.42,.347,.097,28,'gold')
    rim(k,p,.359,0.,.041,24,'slate')
    rim(k,p,.317,.297,.013,28,'gold',.024)
    rim(k,p,.187,.172,.017,24,'copper',.027)
    # Offset ring of the ecliptic, eccentric to the central pivot.
    ecliptic = plane(p(0,.093,.045),(.862,-.508,0.),(.259,.425,.864))
    rim(k,ecliptic,.214,.193,.019,24,'gold')
    for i in range(16):
        a = i*tau/16
        k.beam(p(.336*cos(a),.336*sin(a),.047),p(.402*cos(a),.402*sin(a),.047),
               .016,.016,'tar')
    for i in range(8):
        a = i*tau/8
        k.beam(p(0.,0.,.019),p(.291*cos(a),.291*sin(a),.028),.012,.014,'gold')
    k.beam(p(-.327,-.134,.059),p(.327,.134,.059),.036,.038,'gold')
    for s in (-1,1):
        k.beam(p(.302*s,.124*s,.036),p(.302*s,.124*s,.116),.041,.042,'oak')
    rim(k,p,.064,0.,.093,9,'gold',.063)
    eye = plane(p(0.,.452,0.),(.862,-.508,0.),(.259,.425,.864))
    rim(k,eye,.061,.038,.042,12,'gold')


def _lectern(k):
    x,y = .148,-.94
    for width,depth,z,h,m in ((1.472,.795,.026,.118,'quarry'),
                              (1.293,.657,.117,.219,'lime'),(1.24,.593,.215,.265,'fossil')):
        a = corners(x,y,width,depth,z,.131)
        b = corners(x,y,width-.011,depth-.016,h,.118)
        k.join(a,b,m)
        k.panel(b,'chalk')
    k.box((x,y,.271),(.991,.463,.019),'indigo')
    for s in (-1,1):
        k.box((x+.406*s,y,.283),(.043,.451,.017),'honey')
        k.beam((x-.203*s,y,.274),(x+.246*s,y,.679),.254,.058,'oak')
        k.beam((x+.229*s,y-.183,.633),(x+.229*s,y+.182,.714),.061,.057,'cut')

        def page(u,v,level):
            return x+s*u,y+v,.613+.382*u+.247*v+level

        cover = [page(u,v,0.) for u,v in ((.0,-.188),(.307,-.188),(.307,.181),(.0,.181))]
        k.extrude(cover[::s],(0,0,.036),'wine')
        paper = [page(u,v,.034) for u,v in ((.004,-.169),(.278,-.169),(.278,.165),(.004,.165))]
        k.extrude(paper[::s],(0,0,.032),'linen')
        for j in range(4):
            v = -.106+j*.066
            k.beam(page(.043,v,.067),page(.221-.021*(j%2),v,.067),.014,.011,'cut')
    k.beam((x,y+.142,.718),(x,y-.221,.632),.022,.018,'madder')
    for j,m in enumerate(('slate','terra','wine')):
        k.box((.567,-.923+j*.016,.33+.085*j),(.237,.298,.091),m)
        k.box((.567,-.932+j*.016,.332+.085*j),(.245,.299,.047),'linen')


def wisdom(k):
    _reading_ring(k,.243,.353)
    _melon(k,.243,.353)
    _astrolabe(k)
    _lectern(k)
    jar(k,1.014,-.717,.039,.145,.324,'jade')
    jar(k,1.228,-.573,.036,.083,.241,'clay')
