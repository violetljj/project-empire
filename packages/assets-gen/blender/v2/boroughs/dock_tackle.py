"""Small tackle for the eight slips: winch, bottle pulley, coils and goods."""
from math import cos, sin, tau

from dock_ports import DECK
from works import spindle


def line(k, a, b, sag=.04, size=.016, mat='reed'):
    """A slack mooring line; loaded falls are straight beams instead."""
    prev = a
    for t in (.333, .667, 1.):
        u, v, z = (f+(g-f)*t for f, g in zip(a, b))
        pt = (u, v, z-4*t*(1-t)*sag)
        k.beam(prev, pt, size, size, mat)
        prev = pt


def post(k, x, y, top, *, base=DECK, trim='iron', mast='oak'):
    k.drum((x, y, base-.016), .136, .13, .157, 8, 'tar')
    k.drum((x, y, base+.09), .097, .063, top-base-.079, 8, mast)
    for z, w in ((base+.132, .145), (top-.073, .079)):
        k.drum((x, y, z), w, w, .061, 8, trim)
    for s in (-1, 1):
        k.beam((x+.273*s, y, base-.006), (x, y, base+.431), .062, .065, 'tar')


def windlass(k, x, y, z=DECK, *, metal='iron'):
    """Pinned between two cheek plates; square crank on the western end."""
    for s in (-1, 1):
        k.box((x+.204*s, y, z+.163), (.071, .123, .368), 'oak')
        spindle(k, (x+.151*s, y, z+.218), .136, .038, metal, 'x', n=8)
    spindle(k, (x, y, z+.218), .055, .556, 'tar', 'x', 'cut', 8)
    spindle(k, (x, y, z+.218), .11, .279, 'reed', 'x', n=8)
    k.beam((x-.261,y-.068,z+.105), (x-.261,y+.106,z+.398), .047, .044, 'iron')
    k.box((x-.328, y+.098, z+.386), (.164, .061, .055), 'cut')


def pulley(k, x, y, z):
    spindle(k, (x, y, z), .085, .087, 'iron', 'x', n=8)
    for s in (-1, 1):
        k.box((x+.054*s, y, z), (.033, .092, .21), 'cut')
    spindle(k, (x, y, z), .027, .164, 'gold', 'x', n=6)


def slings(k, eyes, head, height):
    """Four sling legs from gunwale eyes to the travelling block."""
    x, y, z = head
    pulley(k, x, y, height)
    for s in (-1, 1):
        k.beam((x, y+.066*s, z), (x, y+.062*s, height), .022, .018, 'reed')
    k.box((x, y, height-.082), (.127, .082, .054), 'iron')
    for eye in eyes:
        k.beam((x, y, height-.092), eye, .019, .022, 'cut')


def signal(k, x, y, z, size=.8):
    """A small dyed pilot's pennant, readable from the opposite bank."""
    def point(t, v):
        return (x+.489*size*t,y-.143*size*t+.041*sin(5.*t),
                z-(.031+.138*v*(1.-t)+.048*sin(t*2.9))*size)
    for i in range(3):
        a,b=i/3,(i+1)/3
        face=[point(a,0.),point(a,1.),point(b,1.)]
        if i!=2:
            face.append(point(b,0.))
        k.sheet(face,'team')
    k.drum((x,y,z-.172*size),.033,.04,.185*size,6,'gold')


def barrel(k, x, y, r=.154, z=DECK):
    """Coopered oak. A raised edge stands above the end-grain."""
    prev = None
    for h, w, tone in ((-.055,.847,'tar'), (.279,.929,'oak'), (.452,.963,'iron'),
                       (1.198,1.,'oak'), (1.748,.941,'oak'), (1.918,.913,'iron'),
                       (2.089,.873,'oak'), (2.092,.719,'tar'), (2.01,.718,'cut')):
        loop = [(x+w*r*cos(i*tau/8), y+w*r*sin(i*tau/8), z+r*h) for i in range(8)]
        if prev:
            k.join(prev, loop, tone)
        else:
            k.panel(loop[::-1], 'tar')
        prev = loop
    k.panel(prev, 'cut')


def bale(k, x, y, z=DECK, w=.461, d=.319, h=.223, skin='linen'):
    """Bundles of freight, edges drawn up under two crossed rope lashings."""
    k.box((x, y, z+h*.474), (w, d, h), skin)
    for s in (-1, 1):
        k.box((x+w*.306*s, y, z+h*.48), (.032, d+.018, h+.021), 'tar')
    k.box((x, y-.022, z+h*.48), (w+.018, .031, h+.015), 'oak')


def coil(k, x, y):
    """A flat Flemish coil with a short end left loose, not a solid yellow disk."""
    for j in range(2):
        def ring(r, height):
            return [(x+r*cos(i*tau/11), y+r*sin(i*tau/11), DECK+height) for i in range(11)]
        d = .051+j*.055
        first = ring(d, -.009)
        prev = first
        for r, z in ((d+.042,-.004), (d+.046,.028), (d+.016,.045), (d,.038)):
            nxt = ring(r, z)
            k.join(prev, nxt, 'reed')
            prev = nxt
        k.join(prev, first, 'tar')
    k.beam((x-.066, y-.099, DECK+.022), (x+.149, y-.171, DECK+.014), .028, .03, 'cut')
