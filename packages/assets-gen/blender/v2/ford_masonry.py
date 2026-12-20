"""River limestone. Preserve spring lines & clear spans, not a uniform box.
The darker string at the foot is where the last flood reached.
"""
from math import cos, sin, pi


def pier(k, s, t, variant):
    x, y = s*.803, t*.731
    seed = 3.17*variant + 1.36*s - 2.73*t

    def ring(w, d, h, nick):
        # Sawn in beds, with an uneven spall on the exposed corner.
        cut = nick * (1. + .42*sin(h*17.+seed))
        pts = [(-w,-d), (w-cut,-d), (w,-d+nick), (w,d), (-w,d)]
        return [(x+i*s, y-j*t, h+.009*sin(6.*h+seed+8*i-4*j) if h else h)
                for i,j in pts][::-s*t]

    # The broad foot carries three courses. Bedding joints lie in the
    # plane of the wall instead of wrapping each block in a shiny chamfer.
    last = ring(.196, .265, 0., .064)

    def course(w, d, h, nick, mat):
        nonlocal last
        edge = ring(w,d,h,nick)
        for i in range(5):
            k.panel([last[i-1],last[i],edge[i],edge[i-1]],mat)
        last = edge

    course(.196,.265,.179,.033,'sill')
    course(.181,.247,.213,.044,'quarry')
    course(.173,.231,.354,.052,'quarry')
    course(.161,.219,.387,.035,'fossil')
    for i in range(3):
        d = .20 - i*.018 + .009*cos(seed+i)
        w = .155 - i*.018 + .007*sin(seed-i)
        h = .63+i*.252 + (.039*sin(7*i+seed) if i<2 else 0.)
        mat = ('quarry','fossil','quarry','quarry')[(variant+s+2*t+i)%4]
        course(w,d,h,.034+.015*sin(seed+i),mat)
        if i!=2:
            course(w-.004,d-.006,h+.017,.04,'sill')
    course(.152,.203,1.207,.048,'quarry')
    course(.174,.228,1.235,.039,'fossil')
    course(.174,.225,1.307,.023,'quarry')
    k.panel(last,'quarry')
    k.box((x,y,1.784),(.238,.316,.976),'stone')
    # At the shoulder, paired load blocks pick up the projecting balcony.
    k.box((x,y+t*.12,2.031),(.283,.209,.198),'lime')
    k.box((x,y+t*.134,2.146),(.342,.252,.1),'chalk')


def arch(k, radius, rise, spring, top, count, rear, through, seed):
    """One vault. No internal radial walls between consecutive wedges."""
    def p(t, d, y):
        return ((radius+d)*cos(t),y,spring+(rise+d)*sin(t))

    for i in range(count):
        a,b=i*pi/count,(i+1)*pi/count
        u,v=p(a,0,rear),p(b,0,rear)
        # Intrados and both wall planes. The cornice closes the top.
        k.panel([v,u,p(a,0,-.751),p(b,0,-.751)],'stone')
        for side in ((-1,1) if through else (-1,)):
            y=.751*side
            k.panel([p(b,0,y),p(a,0,y),(u[0],y,top),(v[0],y,top)][::-side],'stone')
            key=i==count//2
            d=.237 if key else .171 + .012*sin(i*5+seed)
            # A long central wedge is the only stone that breaks the arch line.
            inset=-.046 if key else -.006
            y=.739*side
            section=[p(a+.008,d,y),p(b-.008,d,y),p(b-.008,inset,y),p(a+.008,inset,y)]
            mat='fossil' if key else ('quarry','fossil','quarry','quarry','fossil')[(seed+i*3)%5]
            k.extrude(section[::-side],(0,side*(.232 if key else .169+.012*cos(i+seed)),0),mat)
