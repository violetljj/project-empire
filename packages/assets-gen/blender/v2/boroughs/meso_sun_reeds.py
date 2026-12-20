"""Palm thatch for the houses, council porches and reconnaissance shelter."""
from math import cos, pi, sin, tau

from meso_sun_stone import taper


def palapa(k, x, y, z, w, d, rise, ridge=.35, *, rows=3):
    """Hipped roof. The hips and lashings sit on top of the overlapping straw.

    Longitudinal splines droop, and the middle of each weighted course bows
    between the hip poles. The silhouette is the cut end of each bundle,
    not a rectangular support slab.
    """
    breadth = min(w,d)
    scale = min(1., breadth)
    ridge_d = min(d*.19, .091)
    brim = scale*.066
    def point(i, u, t, lip=0.):
        # i indexes the south, east, north and west pitches, in that order.
        a = .5*(w*(1-t)+ridge*t)+lip
        b = .5*(d*(1-t)+ridge_d*t)+lip
        xx, yy = ((a*u,-b), (a,b*u), (-a*u,b), (-a,-b*u))[i%4]
        weight = (1-u*u)*(1-t)
        droop = scale*(.044*weight+.047*sin(t*pi))
        return (x+xx+.032*t*scale, y+yy-.021*t*scale, z+rise*t-droop+.017*scale*t*u*u)

    def lift(p, a):
        return p[0], p[1], p[2]+scale*a

    bottom = [lift(point(i,-1,0),-.066) for i in range(4)]
    k.panel(bottom[::-1],'tar')
    k.panel([point(i,-1,1.) for i in range(4)],'cut')
    for i in range(4):
        span = d if i%2 else w
        for j in range(rows):
            t, top = j/rows, (j+1)/rows
            lip = brim*.43 if j else 0.
            n = max(3, round(span*(7.2-3.8*t)))
            for l in range(n):
                a,b = 2*l/n - 1., 2*(l+1)/n - 1.
                seed = 61*i+j*142+l*11
                bow = .013*sin(seed)
                l0 = point(i, a, t, lip)
                r0 = point(i, b, t, lip)
                l1 = point(i, a, top)
                r1 = point(i, b, top)
                left, right = lift(l0,-.003), lift(r0,-.003)
                ridge0 = lift(point(i,.5*(a+b),t,lip+.009*scale),.021+bow)
                ridge1 = lift(point(i,.5*(a+b),top),.013+.56*bow)
                m = ('reed','reed','cut','reed','straw','reed','reed')[seed%7]
                k.panel([left, ridge0, ridge1, l1], m)
                k.panel([ridge0, right, r1, ridge1], 'cut' if seed%4 == 0 else 'reed')
                base = lift(ridge0,-.096+.86*bow)
                k.panel([lift(left,-.052),base,ridge0,left],'cut')
                k.panel([base,lift(right,-.052),right,ridge0],'oak' if seed%5 == 1 else 'cut')
                if j == 0 or seed%4 == 0:
                    offset = (.25 if seed%2 else .68)
                    p = point(i,a+(b-a)*offset,t,lip+.014*scale)
                    k.panel([lift(p,-.131+bow), lift(r0,-.017), ridge0,lift(l0,-.013)],
                            'reed' if seed%3 else 'cut')
                if j == 0:
                    base0 = (x+.84*(l0[0]-x),y+.84*(l0[1]-y),z+.024)
                    base1 = (x+.84*(r0[0]-x),y+.84*(r0[1]-y),z+.024)
                    k.panel([base0,base1,lift(right,-.052),lift(left,-.052)],'tar')
            # Bent batten tied around the lowest course, with a second band
            # on the long face. It follows the sag, not the line of the eave.
            if j == 0 or (j==1 and not i%2):
                r = t+.144/rows
                path = [lift(point(i,u,r,lip+.012*scale),.024) for u in (-1.,-.5,0.,.5,1.)]
                for a,b in zip(path,path[1:]):
                    k.beam(a,b,.018*scale,.021*scale,'oak')
        for t0,t1 in [(0,.5),(.5,1.)]:
            k.beam(lift(point(i,-1.,t0),.014),lift(point(i,-1.,t1),.023),
                   .043*scale,.042*scale,'cut',bevel=True)
    k.beam((x-ridge*.512,y-.018*scale,z+rise+.038*scale),
           (x+ridge*.588,y-.018*scale,z+rise+.038*scale),
           .118*scale,.092*scale,'reed',bevel=True)
    for a in (-1,1):
        k.box((x+ridge*.32*a+.036*scale,y-.018*scale,z+rise+.038*scale),
              (.027*scale,.135*scale,.114*scale),'oak')


def grain_cap(k, x, y, z):
    """Three lashes of palm straw gathered into a bent rainproof topknot."""
    def tip(a, r, t):
        return x+r*cos(a)+.057*t, y+r*sin(a)+.028*t, z+t

    for level,(height, span, rise, top) in enumerate([
            (0.,.557,.27,.318), (.201,.435,.253,.16), (.389,.242,.215,.036)]):
        n = 20-level*4
        for i in range(n):
            a = tau*(i+level*.39)/n
            b = a+tau/n
            m = (a+b)*.5
            h = height+.016*cos(i+4*level)
            l, r = tip(a,span,height), tip(b,span,height)
            u, v = tip(a,top,height+rise), tip(b,top,height+rise)
            c = tip(m,span+.013,h+.019)
            j = tip(m,top+.007,height+rise+.019)
            low = tip(m+.053,span+.018,h-.084)
            k.panel([l,c,j,u],'reed' if i%4 else 'cut')
            k.panel([c,r,v,j],'straw' if i%5 == 2 else 'reed')
            k.panel([low,r,c,l],'cut' if i%3 else 'reed')
            k.panel([tip(m,span*.79,h),r,low,l],'oak')
            k.beam(tip(a,span-.035,height+.051),tip(b,span-.035,height+.051),
                   .022,.027,'oak' if level != 1 else 'cut')
        k.drum((x+.057*height,y+.028*height,z+height-.013),span*.988,top,rise,12,'cut')
    k.drum((x+.032, y+.015, z+.591), .052, .038, .046, 7, 'oak')
    for j in range(7):
        a = j*tau/7
        k.beam((x+.033,y+.016,z+.594),tip(a,.071,.694+.056*sin(j*31)),
               .023,.025,'reed' if j%3 else 'cut')


def canopy(k, x, y, z, w, d, fall, mat='madder', edge='linen', *, widths=5):
    """Dyed cotton pulled between four peg holes, mended at the outer seam."""
    n = widths*3

    def point(i,u):
        t = i/n
        crease = sin((t*widths+.04)*tau+.56*u)
        weight = (1.-(2*t-1.)**2)*.044 + sin(pi*u)*.058
        return (x+w*(t-.5)+.017*sin(pi*u),
                y+d*(.5-u)+.009*crease,
                z-u*fall-weight+.016*crease)

    def tail(i,drop):
        a,b,c = point(i,1.)
        skew = (1.-abs(i/n-.5))*sin(23*i+.67)
        knot = .61 if i%3 == 0 else 1.
        return (a+.017*skew*drop, b-(.027+.023*skew)*drop,
                c-drop*(.139+.031*skew)*knot)

    for j in range(n):
        u = 0.
        for v in (.11,.49,.86,.907,1.):
            tone = edge if v == .907 else mat
            k.sheet([point(j,u),point(j,v),point(j+1,v),point(j+1,u)],tone)
            u = v
        for a,b,m in [(0., .74, mat),(.74,1.,edge)]:
            k.sheet([tail(j,a),tail(j,b),tail(j+1,b),tail(j+1,a)],m)

    for j in range(widths):
        a,b = point(j*3+1,.86), point(j*3+2,.86)
        mid = point(j*3+1.5, .743-.02*cos(9*j))
        k.panel([(i,v,h+.012) for i,v,h in (a,b,mid)], edge)


def blind(k, x, y, z, w, h):
    """A splayed timber hood catches the sun; the recess beneath stays dark."""
    k.box((x,y,z+.5*h),(w,.045,h),'shade')
    for side in (-1,1):
        k.box((x+side*w*.52,y-.009,z+.5*h),(.052,.072,h+.049),'sill')
        k.beam((x+side*w*.43,y,z+.22*h),(x+side*w*.43,y-.121,z+.69*h),
               .024,.024,'oak')
    for j in range(5):
        a = x+w*(.256*j-.512)
        k.beam((a,y-.14,z+.65*h),(a,y-.012,z+.99*h),
               w*.231,.026,'cut' if j%2 else 'reed')
    k.box((x,y-.052,z+1.01*h),(w+.15,.142,.05),'oak')
    k.box((x,y-.027,z-.016),(w+.109,.125,.047),'quarry')


def hearth(k,x,y,z,r,h):
    """A smoke-dark bottle oven. A recessed throat, not nested solid cones."""
    def loop(size,height):
        ring=[]
        for i in range(22):
            a=i*tau/22
            irregularity=1.+.016*sin(a*4+3.*height)+.009*cos(7*a)
            ring.append((x+size*r*irregularity*cos(a)+r*.098*height**2,
                         y+size*r*irregularity*sin(a)-.028*height**3,
                         z+h*height+.013*sin(3*a+height*2)))
        return ring
    row=loop(.96,0.)
    for t,diam,mat in [(.14,.89,'stone'),(.189,1.,'clay'),(.377,.983,'brick'),
                       (.455,.969,'brick'),(.535,1.,'brick'),(.551,1.01,'potsherd'),
                       (.58,.975,'clay'),(.633,.872,'clay'),(.716,.566,'clay'),
                       (.754,.466,'clay'),(.797,.386,'potsherd'),(.88,.329,'sill'),
                       (.913,.33,'sill'),(.941,.397,'soot'),(.982,.431,'soot'),
                       (1.,.393,'sill'),(.998,.284,'soot'),(.809,.238,'soot')]:
        upper=loop(diam,t)
        k.join(row,upper,mat)
        row=upper
    k.panel(row,'shade')
    k.box((x,y-r*.871,z+h*.27),(.52*r,.47*r,h*.242),'shade')
    for j in range(8):
        l=j*pi/8+.007
        p=(j+1)*pi/8-.007
        def arch(a,rad):
            return x+r*rad*cos(a),y-r*.902,z+h*.339+r*rad*sin(a)
        k.extrude([arch(l,.291),arch(l,.497),arch(p,.497),arch(p,.291)],
                  (0,-r*.297,0),'terra' if j%3 else 'brick')
    for s in (-1,1):
        taper(k,x+s*r*.388,y-1.01*r,z+h*.136,.204*r,.389*r,h*.215,'brick',.007,.011)
    for j in range(3):
        k.beam((x+r*(j-1)*.15,y-1.086*r,z+h*.151),
               (x+r*(j-1)*.2,y-1.36*r,z+h*.147),.046,.043,'tar')
    k.box((x,y-r*1.281,z+h*.083),(.92*r,.736*r,h*.13),'stone')
