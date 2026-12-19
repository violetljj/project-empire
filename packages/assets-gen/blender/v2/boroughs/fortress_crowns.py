"""Four castle precincts; +Z up, the main approach from -Y.

The courtyard is interior to a single defensive plot, not a through gate.
Timber leaves sit *inside* the throat, behind the voussoirs.
"""
from math import cos, pi, sin, tau

from fortress_relief import horn, loopholes
from keep_stone import courses, oblong


def curtain(k, side, x, y, length, height, body, band, cap, n, *, tint='stone', depth=.44):
    """A length of walkable parapet. The inner walk and outer wall meet at the coping."""
    a, b = ((1, 0), (0, 1), (-1, 0), (0, -1))[side]
    half = length/2
    r = depth/2
    dx, dy = (half, r) if a else (r, half)
    shell = oblong(x, y, dx, dy, .027)
    courses(k, shell, [(.014, .103, None), (.17, .103, 'sill'), (.219, .081, tint),
                       (height*.392, .0, tint), (height*.43, .0, band)])
    counts = [0]*8
    counts[2*side] = n
    loopholes(k, shell, 0., height*.43, height-.12, counts, .117, .266, body, cap)
    courses(k, shell, [(height-.12, .0, None), (height-.069, .031, band),
                       (height, .031, cap)], top=True)

    def block(u, d, z, w, thick, h, m):
        k.box((x+u*a+d*b, y+u*b-d*a, height+z),
              (w, thick, h) if a else (thick, w, h), m)

    block(0., r-.054, .098, length, .167, .205, body)
    block(0., r-.054, .195, length+.009, .183, .051, cap)
    teeth=max(4,n-1)
    for i in range(teeth+1):
        u = (i-teeth*.5)*(length-.22)/teeth
        if body == 'sand':
            horn(k,x+u*a+(r-.051)*b,y+u*b-(r-.051)*a,height+.217,.118,.301)
        else:
            block(u, r-.051, .346, .231, .196, .262, body)
        if 0 < i < teeth:
            block(u, r+.053, -.163, .105, .132, .238, cap)


def gate(k, x, y, floor, height, width, depth, body, stone, key, arch, wood='oak'):
    """Pierced semicircular or pointed gate, strapped board doors and an outer arch.

    The backs of the wall blocks are complete. The same geometry also reads from
    inside the court if the gate is approached from another side.
    """
    r = .534
    rise = .64 if arch == 'ogive' else .463
    spring = floor+.824
    trim = .156
    fy = y-depth*.5
    recess = fy+depth*.42
    n = 10

    def arc(a, d=0., inset=0.):
        dx, dz = cos(pi*a), sin(pi*a)
        if arch == 'ogive':
            dz *= (1.-.393*abs(dx))
        return x+dx*(r+inset), fy+d, spring+dz*(rise+inset)

    for s in (-1, 1):
        w = width*.5-r
        k.box((x+s*(w*.5+r), y, height*.5), (w, depth, height), body)
        u = x+s*(r+.5*trim)
        for j in range(5):
            k.box((u, fy-.038, floor+(.5+j)*.164), (trim+.009, .175, .16),
                  stone if j % 2 else key)
        k.box((u, fy-.055, spring-.019), (.208,.196,.077), stone)
    for i in range(n):
        a, b = i/n, (i+1)/n
        u, v = arc(a, depth), arc(b, depth)
        # The arch itself sizes the hole; its upper wall continues to the lintel.
        p, q = arc(a),arc(b)
        k.panel([q,p,(p[0],fy,height),(q[0],fy,height)],body)
        k.panel([u,v,(v[0],v[1],height),(u[0],u[1],height)],body)
        k.panel([q,v,u,p],body)
        m = trim + (.043 if i in (4, 5) else 0.)
        k.extrude([arc(a, .009, -.007), arc(a, .009, m), arc(b, .009, m), arc(b, .009, -.007)],
                  (0, -.153, 0), key if i % 2 else stone)
    k.sheet([(x-r, recess, floor), (x+r, recess, floor)]+[arc(i/n, depth*.42) for i in range(n+1)], 'shade')
    for i in range(10):
        a, b = (i+.041)/10, (i+.959)/10
        p, q = arc(a, depth*.42-.018), arc(b, depth*.42-.018)
        k.panel([(q[0],q[1],floor), (p[0],p[1],floor), p, q], wood if i % 3 else 'tar')
    for s in (-1, 1):
        for lift in (.196, .673):
            k.box((x+s*r*.51, recess-.029, floor+lift), (.494, .042, .062), 'iron')
            for j in (1, 3, 5):
                k.panel([(x+s*(.031+.086*j)+a, recess-.059, floor+lift+b) for a,b in
                         ((-.021,-.021),(.021,-.021),(.021,.021),(-.021,.021))], 'gold')
        k.box((x+s*.109, recess-.054, floor+.444), (.102,.081,.161), 'iron')
        k.box((x+s*.109, recess-.114, floor+.442), (.076,.078,.076), 'gold')
        # Back of each leaf: the diagonal rises from the bottom hinge.
        k.beam((x+s*.494, recess+.028, floor+.164),
               (x+s*.047, recess+.028, floor+.765), .072, .069, 'oak')
    for h in (.135, .786):
        k.box((x, recess+.053, floor+h), (1.058,.068,.085), 'cut')
    k.box((x, y, floor*.5), (r*2+.02, depth+.041, floor), 'quarry')


def rondel(k, x, y, z, r, n, body, cap):
    """Radial merlons with a real outer edge, open sides and a crowned head."""
    k.drum((x,y,z-.072),r+.012,r+.019,.098,n*2,cap)
    # The curb is a single hollow ring. Separate straight chords would
    # overprint each other on the inside of every corner.
    def ring(radius, h):
        return [(x+radius*cos(i*tau/n), y+radius*sin(i*tau/n), h) for i in range(n)]

    scale=1/cos(pi/n)
    courses(k,ring,[(z+.021,r*scale,None), (z+.181,r*scale,body),
                    (z+.181,(r-.123)*scale,body), (z+.021,(r-.123)*scale,body)])
    for j in range(n):
        u = (j-.5)*tau/n
        def point(pre, out, h):
            return (x+out*cos(u)-pre*sin(u), y+out*sin(u)+pre*cos(u), z+h)
        p = 1.04*r*sin(pi/n)*.5
        k.extrude([point(-p,r-.144,.181),point(-p,r,.181),
                   point(p,r,.181),point(p,r-.144,.181)],(0,0,.267),body)


def build(k, style):
    if style == 'east_asia':
        from fortress_eaves import drum_court
        drum_court(k)
    elif style == 'meso_sun':
        from fortress_sun import solar_axis
        solar_axis(k)
    elif style == 'byzantine_med':
        from fortress_straits import sea_gates
        sea_gates(k)
    elif style == 'desert_oasis':
        from fortress_sands import wind_court
        wind_court(k)
    else:
        raise ValueError(style)
