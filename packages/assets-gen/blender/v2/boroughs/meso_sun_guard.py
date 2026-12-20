"""Sanctuary guardians cut from stone, used on the two heavy fortifications."""
from math import sin

from meso_sun_stone import taper


def jaguar(k,x,y,z,size):
    """A carved jaguar lantern. The overhanging upper jaw shades a dark niche.

    The brow, fangs, lower jaw and inset eyes are separate, stepped planes.
    Ear tips and the outside edge of each cheek break the block silhouette.
    """
    def at(u,v,t):
        return x+size*u,y+size*v,z+size*t

    def beam(a,b,w,d,m):
        k.beam(at(*a),at(*b),w*size,d*size,m,bevel=True)

    def block(u,v,t,w,d,h,m,batter=.021):
        taper(k,*at(u,v,t),w*size,d*size,h*size,m,batter*size,
              min(.083,.21*w,.21*d)*size)

    def slab(points,depth,mat):
        k.extrude([at(*p) for p in points],(0,-size*depth,0),mat)

    block(0,.036,.016,.897,.747,.423,'sill',.053)
    block(0,.094,.38,.811,.654,.445,'stone',-.042)
    block(0,-.129,.032,.761,.688,.164,'quarry',.052)
    block(0,-.308,.116,.611,.252,.288,'shade',.026)
    block(0,.006,.78,.962,.711,.147,'stone',.087)
    for s in (-1,1):
        # In profile, a cheek projects in front of the upright ear.
        beam((s*.319,.061,.719),(s*.476,.132,1.043),.292,.201,'sill')
        beam((s*.338,-.133,.72),(s*.449,-.091,.995),.082,.144,'quarry')
        beam((s*.361,-.066,.221),(s*.417,-.172,.636),.206,.194,'stone')
        block(s*.223,-.278,.544,.267,.184,.2,'shade',.019)
        beam((s*.112,-.396,.632),(s*.336,-.369,.689),.041,.052,'gold')
        beam((s*.109,-.346,.693),(s*.419,-.307,.82),.211,.147,'quarry')
        block(s*.164,-.345,.378,.32,.491,.197,'lime',.024)
        # A tapered canine carved out of the same lip.
        p = s*.194
        slab([(p,-.486,.179),(p+.064,-.486,.419),(p-.056,-.486,.41)],
             .076,'chalk')
        for j in range(2):
            beam((s*.117,-.561,.381+.101*j),(s*.276,-.531,.389+.097*j),
                 .028,.022,'sill')
    block(0,-.469,.482,.214,.312,.129,'sill',-.029)
    block(0,-.264,.538,.132,.274,.286,'stone',.008)


def vane(k,origin,tip,width,patina=False):
    """A folded, beaten-metal blade. One rib faces the sun, one the shade."""
    x,y,z = origin
    u,v,h = tip
    dx,dy,dz = u-x,v-y,h-z
    length = (dx*dx+dz*dz)**.5

    def point(t,d,depth):
        return x+dx*t+width*dz*d/length,y+dy*t+depth*width,z+dz*t-width*dx*d/length

    low = [point(0,a,b) for a,b in ((-.37,0),(0,-.31),(.37,0),(0,.23))]
    k.panel(low[::-1],'sill')
    for t,r,colours in [(.36,.509,('stone','quarry','stone','sill')),
                        (.77,.373,('gold','copper' if patina else 'sand','quarry','sill'))]:
        high = [point(t,a,b) for a,b in ((-r,0),(0,-.31),(r,0),(0,.23))]
        for j,m in enumerate(colours):
            k.panel([low[j-1],low[j],high[j],high[j-1]],m)
        low=high
    for j in range(4):
        k.panel([low[j-1],low[j],tip],'gold' if j==1 else 'quarry')


def crest(k,x,y,z,w,h):
    """Raised fret, its stone edges cut away between tapered bronze blades."""
    taper(k,x,y,z,w,.38*h,.196*h,'sill',.052*h,.068*h)
    for j in range(-3,4):
        start = x+w*.096*j
        end = x+w*.144*j
        vane(k,(start,y,z+.152*h),(end,y+h*(.167+.018*sin(j)),z+h*(1-.048*j*j)),
             w*.127,j%2==0)
    k.beam((x-.442*w,y-.127*h,z+.23*h),(x+.442*w,y-.127*h,z+.23*h),
           h*.116,h*.119,'stone',bevel=True)
