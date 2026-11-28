"""Woodland march miniature joinery: peeled logs, laid rope and overlapping shakes."""
from math import ceil, cos, floor, sin, tau
from mathutils import Vector
from royal_masonry import clipped, spun


FINISHES = {
    'burr': ('80634e', 'bark'), 'deep_bark': ('665143', 'bark'),
    'sapwood': ('c79563', 'wood'), 'endwood': ('d5b27b', 'endgrain'),
    'timber': ('966e4e', 'wood'), 'oldwood': ('786457', 'wood'),
    'goldwood': ('b08457', 'wood'), 'pewter': ('777571', 'steel'),
    'forge': ('474747', 'cast_iron'), 'twine': ('bd9b6a', 'rope'),
    'reed': ('a69867', 'thatch'), 'earthbed': ('786957','earth'),
    'lichen': ('899074','granite'), 'pebble': ('aaa393','granite'),
    'shake': ('95755e','shingle'), 'shake_grey': ('867766','shingle'),
    'shake_gold': ('a48b68','shingle'), 'russet': ('9e6548','shingle'),
    'russet_red': ('af7652','shingle'), 'russet_dark': ('87634e','shingle'),
}
BOARDS = ('timber', 'goldwood', 'oldwood', 'timber', 'sapwood')


def axes(direction):
    axis = direction.normalized()
    ref = Vector((0, 0, 1)) if abs(axis.z) < .85 else Vector((0, 1, 0))
    side = axis.cross(ref).normalized()
    return side, axis.cross(side)


def trunk(g, a, b, radius, phase, pointed=False, sides=14):
    """Alternating irregular bark ridges, with a separate axe-hewn crown and root flare."""
    start, end = Vector(a), Vector(b)
    delta = end-start
    side, face = axes(delta)
    shoulder = 1-min(.27, 1.85*radius/delta.length) if pointed else 1.
    heights = [0, .07*shoulder, .27*shoulder, .51*shoulder, .78*shoulder, shoulder]
    widths = [1.11, 1.03, .98, 1, .94, .89]
    if pointed:
        heights += [shoulder+.42*(1-shoulder), shoulder+.77*(1-shoulder), 1]
        widths += [.69, .32, .025]
    rings, paint = [], ['endwood']
    for level, (t, w) in enumerate(zip(heights, widths)):
        loop = []
        center = start+delta*t + side*(.10*radius*sin(4*t+phase)*sin(t*tau*.5))
        for j in range(sides):
            angle = tau*j/sides+phase*.17+.018*sin(phase+j*2+level)
            r = radius*w*(1+.066*cos(j*5+phase)+.045*sin(3*angle+2*t))
            p = center+r*(side*cos(angle)+face*sin(angle))
            if pointed and level == 5:
                p += delta.normalized()*(.16*radius*sin(2*angle+phase))
            loop.append(p)
            if level:
                if pointed and level > 5:
                    tone = ('endwood','sapwood','endwood','goldwood')[j % 4]
                else:
                    tone = ('deep_bark','burr','burr','oldwood','burr','deep_bark')[j % 6]
                paint.append(tone)
        rings.append(loop)
    g.rings(rings, paint+['endwood'])


def laid_rope(g, x, y, z, radius, cord, turns=2.35, phase=0, pitch_samples=24):
    """A single laid line around the timber, with a twisted three-ridge profile."""
    loops = []
    steps = ceil(turns*pitch_samples)
    for row in range(steps+1):
        t = row / steps
        ang = t*tau*turns+phase
        center = Vector((x+radius*cos(ang), y+radius*sin(ang), z+t*turns*cord*1.85))
        ring = []
        for j in range(8):
            cross = j*tau/8
            size = cord*(1+.19*cos(3*cross-2*t*tau*turns*11))
            ring.append(center+size*Vector((cos(ang)*cos(cross), sin(ang)*cos(cross), sin(cross))))
        loops.append(ring)
    # Side winding is local to each bend. A global convex-hull normal would
    # invert the shaded underside of the strands around the post.
    base = len(g.verts)
    g.verts.extend(p for ring in loops for p in ring)
    g.faces.append(tuple(base+i for i in range(8)))
    g.materials.append('twine')
    for row in range(steps):
        for j in range(8):
            a = base+8*row
            k = (j+1)%8
            g.faces.append((a+j,a+8+j,a+8+k,a+k))
            g.materials.append('twine')
    g.faces.append(tuple(base+steps*8+i for i in reversed(range(8))))
    g.materials.append('twine')


def ring_front(g, x, y, z, radius, cord, tag='forge'):
    rings = []
    for k in range(20):
        t = tau*k/20
        rings.append([(x+(radius+cord*cos(a))*cos(t), y+cord*sin(a),
                       z+(radius+cord*cos(a))*sin(t)) for a in (j*tau/7 for j in range(7))])
    # The two ends coincide; an uncapped sweep leaves a continuous ring.
    offset = len(g.verts)
    g.verts.extend(Vector(p) for row in rings for p in row)
    for i in range(20):
        for j in range(7):
            g.faces.append(tuple(offset+7*(p%20)+q%7 for p,q in
                                 ((i,j),(i,j+1),(i+1,j+1),(i+1,j))))
            g.materials.append(tag)


def nail(g, x, y, z, radius=.009):
    g.stick((x,y+.004,z),(x,y-.002,z),radius*2,'forge',n=8)
    g.stick((x,y-.002,z),(x,y-.006,z),radius*1.8,'pewter',end_width=radius*1.15,n=8)


def boulder(g, x, y, z, r, seed, tag):
    rings = []
    for h, spread in ((0,.77),(.18,1),(.53,.84),(.76,.39)):
        rings.append([(x+r*spread*(1+.17*sin(3*j+seed))*cos(tau*j/9+seed),
                       y+r*spread*(.84+.12*cos(j+seed))*sin(tau*j/9+seed),
                       z+r*(h+.055*min(1,h*7)*sin(j+seed))) for j in range(9)])
    g.rings(rings,tag)


def ladder(g, foot, head, width, steps):
    a,b = Vector(foot),Vector(head)
    for sign in (-1,1):
        shift = Vector((sign*width/2,0,0))
        trunk(g,a+shift,b+shift,.014,sign+.6,sides=8)
    for i in range(steps):
        p = a.lerp(b, (i+.65)/(steps+.2))
        g.stick((p.x-width*.58,p.y,p.z),(p.x+width*.58,p.y,p.z),.022,BOARDS[i%5],n=8)


def pennon(g,x,y,z,w,h,vertical=False):
    """Double-sided linen with an actual notched hem and tapering rolling folds."""
    def corner(u,v):
        notch = .24*(1-abs(2*u-1)) if vertical else 0.
        if vertical:
            return (x+(u-.5)*w, y-h*.08*sin(u*10+v*2), z-v*h*(1-notch))
        return (x+u*w*(1-.22*(1-abs(2*v-1))*u**4),
                y+.075*w*u*sin(u*9+v*2), z-v*h-.12*h*u)
    for i in range(10):
        for j in range(4):
            ring = [corner((i+a)/10,(j+b)/4) for a,b in ((0,0),(1,0),(1,1),(0,1))]
            g.rings([ring,[(vx,vy+.0015,vz) for vx,vy,vz in ring]],'team')


def shake_courses(g, point, rows, width, tones):
    """Staggered individual shakes; point(u,v) describes the roof from eave to ridge."""
    for row in range(rows):
        low, high = row/rows, min(1,(row+1.25)/rows)
        n = max(1, round(width*(Vector(point(1,low))-Vector(point(0,low))).length))
        shift = .5 if row%2 and n>1 else 0
        for col in range(floor(-shift), n):
            a, b = max(0,(col+shift)/n), min(1,(col+1+shift)/n)
            if b-a < .0001:
                continue
            inset = min(.008,(b-a)*.08)
            a,b = a+inset*.18,b-inset*.18
            contour = ((a+inset,low),(b-inset*1.3,low),(b,low+.008),
                       (b,high),(a,high),(a,low+.01))
            points = [Vector(point(u,v)) for u,v in contour]
            # The lower exposed lip is proud of the shingle in the course below.
            top = [p+Vector((0,0,.003+.009*(1-(v-low)/(high-low))))
                   for p,(_,v) in zip(points,contour)]
            if high == 1 and (points[3]-points[4]).length < .0001:
                del points[4],top[4]
            g.rings([points,top],tones[(7*row+3*col+col//3)%len(tones)])


def lamp(g,x,y,z,r):
    """Cage and folded cap frame a warm core; z is the chain fixing."""
    g.stick((x,y,z),(x,y,z-r*.68),r*.16,'forge',n=7)
    spun(g,x,y,[(z-3*r,.79*r),(z-2.85*r,r),(z-2.70*r,.90*r),(z-1.32*r,.90*r),
                (z-1.22*r,1.13*r),(z-.78*r,.38*r),(z-.68*r,.24*r)],
         8,['forge','pewter','heart','forge','forge','pewter'])
    for a in range(8):
        px,py = x+.92*r*cos(a*tau/8),y+.92*r*sin(a*tau/8)
        g.stick((px,py,z-2.80*r),(px,py,z-1.20*r),.13*r,'forge',n=5)
    spun(g,x,y,[(z-2.17*r,.92*r),(z-2.05*r,.94*r)],8,['forge'])
