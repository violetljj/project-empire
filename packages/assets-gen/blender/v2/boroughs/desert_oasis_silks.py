"""Street beneath the west tunnel: a shaded draper's stall in the thick wall."""
from math import cos, sin, pi


def bougainvillea(k, x, y, z, r):
    # A curtain of offset, low-sided leaves. Each small spray has a bright
    # outward-facing cup; the stems follow the wall rather than growing as cones.
    for i in range(7):
        a = i*2.4+.37
        u, v = x+cos(a)*r*.51, y+sin(a)*r*.51
        h = z+r*(.49+.1*(i%2)-.131*i)
        mat = ['leaf', 'sage', 'turf'][i%3]
        k.drum((u,v,h-.29*r),0,.396*r,.308*r,5,'leaf')
        k.drum((u,v,h+.018*r),.396*r,.206*r,.253*r,5,mat)
        if i!=3:
            hue = 'rose' if i not in (1,5) else 'herb'
            k.drum((u-.143*r,v-.109*r,h+.115*r),.169*r,.195*r,.161*r,5,hue)


def _jar(k, y, r, h, glaze):
    x, z = -1.271, .048
    k.pot(x,y,z,r,h,glaze)
    k.drum((x,y,z+.53*h),r*1.004,r*.999,h*.11,8,'honey')
    k.drum((x,y,z+.953*h),r*.581,r*.637,h*.044,8,'gold')


def _shawl(k,y,length,hue,edge):
    def at(i,t):
        u = i/4
        return (-1.183+.025*cos(i*pi)+.011*t-.042*t*t,
                y+.234*(u-.5)+.014*sin(t*pi), 1.019-length*t+.022*sin(i*2.9+t))
    for i in range(4):
        for a,b,colour in [(0,.37,hue),(.37,.83,hue),(.83,.909,edge),(.909,1,hue)]:
            k.sheet([at(i,a),at(i,b),at(i+1,b),at(i+1,a)],colour)


def silk_shop(k):
    # The original pier line still carries the vault. The short striped
    # valance ties the display to those piers, clear of the main passage.
    k.box((-1.093,.654,.572),(.045,1.065,1.056),'tar')
    k.box((-1.197,.666,1.051),(.052,1.169,.056),'cut')
    for i,mat in enumerate(['honey','indigo','madder','bluecloth']):
        _shawl(k,.291+i*.239,.689-.103*(i%3),mat,'linen' if i!=1 else 'honey')
    for i in range(7):
        a, b = .026+.17*i, .196+.17*i
        u,v = .996+.029*cos(i*.92),.996+.029*cos((i+1)*.92)
        k.sheet([(-1.129,a,1.19),(-1.128,b,1.19),(-1.473,b,v),(-1.473,a,u)],
                'reed' if i%2 else 'linen')
        k.sheet([(-1.473,a,u),(-1.473,b,v),(-1.473,b,v-.068),(-1.473,a,u-.068)],'wine')
    for y in [.074,1.169]:
        k.beam((-1.363,y,.825),(-1.473,y,1.033),.037,.043,'cut')
    k.box((-1.288,.642,.304),(.322,.765,.069),'cut')
    for y in [.327,.955]:
        k.box((-1.301,y,.172),(.254,.073,.258),'oak')
    for u,z,mat in [(.442,.421,'linen'),(.607,.421,'spice'),
                    (.772,.421,'bluecloth'),(.529,.567,'wine')]:
        k.beam((-1.433,u,z),(-1.201,u,z),.147,.148,mat,True)
        k.beam((-1.441,u,z),(-1.417,u,z),.091,.094,'honey',True)
        k.beam((-1.445,u,z),(-1.432,u,z),.044,.047,'tar',True)
    _jar(k,-.264,.164,.381,'jade')
    _jar(k,-.044,.096,.239,'clay')
    _jar(k,1.291,.136,.341,'turquoise')
