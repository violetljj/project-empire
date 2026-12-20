"""Iron dogs, wet lashings and the shoes that keep the struts out of mud."""
from math import cos, sin, tau

from picket_joinery import pin, timber
from rampart_bond import block


def lash(k, a, b, radius, mat):
    """A short collar of seasoned rope. The ends sink into their windings."""
    from book import cross, factor, plus, unit
    vec = tuple(q-p for q,p in zip(b,a))
    x = unit(cross(vec,(0.,1.,0.)))
    y = unit(cross(vec,x))
    ring = [plus(a,plus(factor(x, radius*cos(t*tau/5)),factor(y,radius*sin(t*tau/5))))
            for t in range(5)]
    k.extrude(ring,vec,mat)


def binding(k, x, s, z, width, height, mat, cord=False):
    """The top and bottom returns disappear into the cut between the staves."""
    a,b = z-.5*height, z+.5*height
    if cord:
        # Three splayed loops and a single tight frapping turn. Four
        # mitred rings carry each rope uninterrupted around both corners.
        def loop(u,v):
            r = width*.147
            def ring(x,y,z,dy,dz):
                return [(x+i*r,y*s+j*r*dy,z+j*r*dz)
                        for i,j in ((-1,0),(0,-1),(1,0),(0,1))]
            root = ring(u,.021,a,0.,-s)
            low = ring(u,.148,a,1.,-s)
            high = ring(v,.148,b,1.,s)
            end = ring(v,.021,b,0.,s)
            k.join(root,low,mat)
            k.join(low,high,mat)
            k.join(high,end,mat)
        for i in (-1,0,1):
            u = x+width*.301*i
            loop(u,u+.017*s)
        lash(k,(x-width*.386,.153*s,z),(x+width*.478,.154*s,z+.018),width*.136,'oak')
    else:
        timber(k,(x,.14*s,a),(x,.14*s,b),width,.024,mat)
        for v in (a+.005,b-.005):
            k.box((x,.10*s,v),(width,.086,.019),mat)
        pin(k,(x,.151*s,z),s,.014,.011,'gold' if mat=='iron' else 'iron')


def brace(k, x, s, stock):
    """A splayed into-ground strut under a pegged cleat."""
    wood = 'tar' if stock.rails=='oak' else 'oak'
    a, b = (x,s*.313,.048),(x,s*.133,.779)
    timber(k, a,b,.083,.079,wood)
    # Chiselled heelstone and a small iron shoe.
    block(k,x-.076,x+.072,.02,.107,.181,.137,stock.shoe,y=s*.316)
    k.box((x,s*.298,.118),(.095,.103,.036),stock.clasp)
    for sign in (-1,1):
        pin(k,(x+.046*sign,s*.297,.119),sign,.012,.011,'iron','x')
    timber(k,(x-.061,s*.151,.72),(x+.061,s*.151,.72),.062,.061,wood)
    pin(k,(x,s*.179,.72),s,.019,.013,'iron')


def footing(k, span, s):
    """Packed spoil against the stake line; clay recedes into the dirt sill."""
    def mound(x, h, d):
        return [(x,y*s,z) for y,z in ((.058,.006),(.058,h),(.139,h*.74),(d,.019))]
    at = [(-.5,.102,.212),(-.328,.133,.246),(-.169,.098,.234),(-.021,.139,.219),
          (.104,.119,.254),(.28,.104,.219),(.398,.145,.239),(.50,.102,.212)]
    a = None
    for x,h,d in at:
        b = mound(x,h+.013*sin(x*span+s*1.3)*(1.-4.*x*x),d)
        if a:
            for i in range(1,3):
                k.panel([a[i],b[i],b[i+1],a[i+1]][::s], 'loam')
        else:
            k.panel(b[::s], 'loam')
        a=b
    k.panel(a[::-s],'loam')
