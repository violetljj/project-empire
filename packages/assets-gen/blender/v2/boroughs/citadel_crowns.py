"""Four five-tile strongholds. Front -Y; grade +.037 from publish.footing."""
from math import cos, sin, pi, tau, sqrt


def ironwork(k, x, y, z, radius, spring, rise, width, depth, outer, key,
             pointed=False, raised=.26):
    """Gate tunnel with a ring of individually cut voussoirs and a portcullis.

    The tunnel goes right through the wall. Fill outside the arch to a common
    springer deck instead of faking daylight with a painted opening.
    """
    jamb = radius+width
    apex = z+spring+rise+width+.072
    foot = z+spring
    m = 10 if pointed else 12

    def curve(t, expansion=0.):
        a = pi*t
        h = sin(a)
        if pointed:
            h = .622*h+.378*(1-abs(cos(a)))
        return (x+(radius+expansion)*cos(a), foot+(rise+expansion)*h)

    def along(pt, d):
        return pt[0], y+d, pt[1]

    for i in range(m):
        a, b = i/m, (i+1)/m
        p, q = curve(a), curve(b)
        u, v = curve(a, width), curve(b, width)
        # Front and back spandrels; build in clockwise order round the void.
        k.extrude([along(w, depth) for w in (u, v, (v[0], apex), (u[0], apex))][::-1],
                  (0, -depth, 0), outer)
        voussoir = [along(w, depth) for w in (p, u, v, q)]
        k.extrude(voussoir, (0, -depth-(.094 if i in (m//2-1, m//2) else .056), 0),
                  key if i % 3 != 1 else outer)
    for s in (-1, 1):
        for i in range(4):
            k.box((x+s*(radius+width*.5), y+depth*.5-.026, z+spring*(i+.5)*.25),
                  (width+.003, depth+.062, spring*.25-.002), outer if i % 2 else key)
        k.box((x+s*(radius+width*.5), y+depth*.5-.034, foot-.016),
              (width+.059, depth+.143, .081), key)
    k.box((x, y+depth*.5, apex+.022), (2*jamb+.082, depth+.108, .079), key)

    # Taper the timber teeth; both faces see the raised gate.
    for j in range(-4, 5):
        a = j*.205
        top = foot+rise*sqrt(1-a*a)
        u = x+a*radius
        k.box((u, y+.098, (raised+top)*.5), (.041, .064, top-raised), 'tar')
        k.drum((u, y+.098, raised-.091), .002, .034, .104, 5, 'iron')
    for level in (raised+.152, foot-.077):
        k.box((x, y+.065, level), (2*radius+.009, .038, .054), 'iron')
        for s in (-1, 1):
            k.box((x+s*radius*.821, y+.041, level), (.033, .021, .032), 'gold')
    return apex+.0615


def pennant(k, base, width, height, fall, colour='team'):
    """Cloth drawn down at the bar, then gathered in a high fork in the wind."""
    x, y, z = base
    k.drum((x, y, z-.076), .032, .022, height+.136, 8, 'tar')
    k.drum((x, y, z+height), .055, .029, .061, 7, 'gold')
    k.drum((x, y, z+height+.059), .029, .003, .095, 7, 'gold')

    def pt(u, v):
        wing = u-.32*u**3*(1.-abs(v))
        return (x+width*wing, y-.26*width*wing+.085*sin(tau*wing),
                z+height+fall*(.5*(v-1)-.112*wing+.117*sin(7*wing)))

    for j in range(6):
        a, b = j/6, (j+1)/6
        for p, q in [(-1, 0), (0, 1)]:
            k.sheet([pt(a,p),pt(b,p),pt(b,q),pt(a,q)], 'honey' if not j else colour)


def way(k, x, y, w, length, z=.049, boards=9, mat='oak'):
    """Short bridged approach. Pull the chains up from the two outside boards."""
    for j in range(boards):
        k.box((x, y+length*(j+.5)/boards, z), (w, length/boards-.007, .058),
              mat if j%4 else 'cut')
    for s in (-1, 1):
        k.box((x+s*(w*.5-.023), y+length*.5, z+.028), (.059, length, .055), 'tar')
        k.box((x+s*(w*.5-.022), y+.056, z+.066), (.083, .118, .067), 'iron')


def build(k, style):
    if style == 'west_europe':
        from citadel_aegis import donjon
        donjon(k)
    elif style == 'nordic_viking':
        from citadel_fjell import fjell
        fjell(k)
    elif style == 'steppe_nomad':
        from citadel_ordu import ordu
        ordu(k)
    elif style == 'ironforge_guild':
        from citadel_iron import iron
        iron(k)
    else:
        raise ValueError(style)
