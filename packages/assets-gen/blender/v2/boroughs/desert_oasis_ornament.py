"""Load-bearing arcades and tilework for the council house and the citadel."""
from math import cos, pi, sin, tau


def arcade(k, x, y, z, radius, rise, edge, top, depth, *, axes=(1,0),
           bands=('fossil','plaster'), body='lime', count=10):
    """A cusped arch under a solid lintel, with a bevel and recessed spandrels."""
    a,b = axes

    def point(u,v,h):
        return x+a*u-b*v, y+b*u+a*v, h

    def trace(i, offset, back, lintel=False):
        t = 2*i/count-1.
        u = (radius+offset)*t*(1.296-.296*t*t)
        v = (rise+offset*.921)*(1.-t*t)**.585*(1.-.129*abs(t))
        return point(u, back, top if lintel else z+v)

    for i in range(count):
        def pair(offset,back,lintel=False):
            return [trace(j,offset,back,lintel) for j in (i,i+1)]

        left,right = pair(0.,depth)
        u,v = pair(0.,0.)
        c,d = pair(edge*.24,-edge*.248)
        g,h = pair(edge,-edge*.248)
        m,n = pair(edge,edge*.085)
        e,f = pair(edge,edge*.085,True)
        r,s = pair(edge,depth,True)
        k.panel([v,u,left,right],body)
        k.panel([u,v,d,c],'fossil')
        k.panel([c,d,h,g],bands[i%len(bands)])
        k.panel([g,h,n,m],'chalk')
        k.panel([m,n,f,e],body)
        k.panel([right,left,r,s],body)
        k.panel([e,f,s,r],'chalk')
        if not i:
            k.panel([m,e,r,left,u,c,g],body)
        if i == count-1:
            k.panel([n,h,d,v,right,s,f],body)


def column(k,x,y,base,top,r):
    """A stone pier, swollen at the foot and splayed beneath the capitals."""
    def ring(h,d):
        return [(x+d*r*cos(i*pi/4),y+d*r*sin(i*pi/4),h) for i in range(8)]
    low = ring(base,1.253)
    for h,d,m in ((base+r,1.303,'fossil'),(base+1.447*r,1.026,'lime'),
                  (top-r*1.28,.877,'plaster'),(top-r*.755,1.178,'fossil'),
                  (top-.013,1.406,'lime'),(top+.004,1.424,'turquoise')):
        nxt = ring(h,d)
        k.join(low,nxt,m)
        low = nxt
    k.panel(low,'chalk')


def cupola(k,x,y,z,radius,rise,glaze):
    """Fluted tile shell, broken at the eaves by a dark drip and inlaid ribs."""
    n = 32
    body, seam = ('peacock','gold') if glaze else ('plaster','fossil')

    def contour(r,h,groove):
        points = []
        for i in range(n):
            a = i*tau/n
            q = radius*(r+groove*(.5-.5*cos(8*a)))
            points.append((x+q*cos(a),y+q*sin(a),z+h*rise))
        return points

    old = contour(.923,-.064,0.)
    for size,height,groove,mat in (
            (.981,.0,0.,'lime'),(1.036,.052,0.,'copper'),(1.011,.089,0.,'fossil'),
            (.986,.122,0.,'turquoise'),(.961,.188,.021,body),(.905,.366,.045,body),
            (.826,.517,.044,body),(.674,.676,.039,body),(.503,.799,.027,body),
            (.271,.904,.016,body),(.092,.996,0.,body)):
        nxt = contour(size,height,groove)
        k.join(old,nxt,mat)
        if mat == body:
            # These are slender, slightly proud strips between rounded gores,
            # not alternating blocks of colour.
            for j in range(0,n,4):
                a = j*tau/n

                def rib(ring,s):
                    u,v,h = ring[j]
                    if not s:
                        return u+.009*cos(a),v+.009*sin(a),h+.011
                    return tuple(c*.91+d*.09 for c,d in zip(ring[j],ring[j+s]))
                for p,q in ((-1,0),(0,1)):
                    k.panel([rib(old,p),rib(old,q),rib(nxt,q),rib(nxt,p)],seam)
        old = nxt
    k.panel(old,'gold')


def screen_wall(k,x,y,z,w,h):
    """A band of pierced wood lattice. Both edges of the rail hold the slats."""
    def at(u,d,t):
        return x+u,y-d,z+t

    for v in (.018,h-.016):
        k.beam(at(-w*.5,0,v),at(w*.5,0,v),.062,.032,'cut')
    n = max(2,int(w/.139))
    for i in range(n):
        u,v = w*(i/n-.5),w*((i+1)/n-.5)
        k.beam(at(u,.005,.028),at(v,.005,h-.023),.022,.021,'oak')
        k.beam(at(v,-.006,.028),at(u,-.006,h-.023),.019,.019,'oak')
