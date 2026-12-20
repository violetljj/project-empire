"""Masonry seen from both the court and the field.

The return of a header is the end of the very same block seen on the run.
Carry the bed joints around this return instead of painting a stone pattern
on a rectangular end cap. The two survey cuts at x = ±.5 stay vertical.
"""
from math import hypot, sin


def block(k, x0, x1, z0, z1, d0, d1, tone, *, wear=.011, y=0., seed=0, bridge=False, seated=False):
    """A through stone, roughly tooled cheeks and unequal corner losses.

    Short courses keep a flat bearing and two raked edges. The bottom and
    top arrises are eased differently: a long horizontal bevel lit across
    the full width of every course looks like extruded plastic.
    """
    w, h = x1-x0, z1-z0
    amount = min(w*.13, h*.16, min(d0,d1)*.13, wear)
    join_left, join_right = bridge and x0==-.5, bridge and x1==.5
    angle = z0*113. + (0. if join_left or join_right else x0*38.1 + seed*7.99)
    corners = [amount*(1.17+.55*sin(angle+a*2.33)) for a in range(4)]
    l = amount*(.83+.47*sin(angle))
    r = amount*(.84+.49*sin(1.+angle))

    def perimeter(t, recede):
        depth = .5*(d0+(d1-d0)*t)
        z = z0+h*t
        a, b, c, d = corners
        # Survey cuts and adjoining beds seal right across the middle
        # even where an outside corner has broken away.
        u = x0 if x0 <= -.5 else x0+.56*recede*l
        v = x1 if x1 >= .5 else x1-.56*recede*r
        front = y-depth+recede*l
        rear = y+depth-recede*r
        q = (1+.24*recede)*(.61+.19*sin(angle+z*4.) if seated else 1.)
        # Alternate beds span the bay boundary. Leave the survey cut
        # square on these stones, not an unbroken vertical groove every metre.
        # On a deep jamb a central bearing meets the next bay at full
        # height while both cheeks recede towards the raked joints.
        deep = min(d0,d1)>.39 and not y
        inset = amount*(.13+.51*recede)
        du = inset if deep and u==-.5 and not join_left else 0.
        dv = inset if deep and v==.5 and not join_right else 0.
        ring = [(u,front,z)] if join_left else [(u+du,front+q*a,z), (u+q*a,front,z)]
        if join_right:
            ring += [(v,front,z), (v,rear,z)]
        else:
            ring += [(v-q*b,front,z), (v-dv,front+q*b,z)]
            if dv:
                ring += [(v,-.154,z),(v,.154,z)]
            ring += [(v-dv,rear-q*c,z), (v-q*c,rear,z)]
        ring += [(u,rear,z)] if join_left else [(u+q*d,rear,z), (u+du,rear-q*d,z)]
        if du:
            ring += [(u,.154,z),(u,-.154,z)]
        return ring

    base = perimeter(0., 0. if seated else .64)
    body, lip = perimeter(1.-amount/h, 0.), perimeter(1., 1.)
    k.panel(base[::-1], tone)
    if not seated:
        toe = perimeter(amount*.57/h, 0.)
        k.join(base, toe, tone)
        base = toe
    k.join(base, body, tone)
    k.join(body, lip, tone)
    k.panel(lip, tone)


def bed(k, order, low, high, d0, d1, cuts, *, left=-.5, right=.5, wear=.009, foot=False, bridge=False):
    """A staggered bond with continuous backing mortar behind the joints."""
    depth = min(d0, d1)
    offset = high*27
    width = right-left
    if cuts:
        # Stop in the two end stones: the end face remains a whole stone,
        # never a coplanar strip over another panel.
        k.box(((left+right)/2, 0, (high+low)/2),
              (width-.08, depth-max(.014, 2.2*wear), high-low-.005),
              'sill' if foot else order.wall)
    principal = order.foot if foot else order.wall
    split = {
        'stone':'sill', 'sill':'stone', 'snow':'fossil',
        'lime':'sand', 'brick':'clay', 'iron':'sill',
    }
    joints = (left, *cuts, right)
    for i,(a,b) in enumerate(zip(joints,joints[1:])):
        # Few isolated replacements. A whole wall of alternating colours
        # would read as a repeated checkerboard when the bays join.
        blot = sin(offset+3.82*(0 if bridge and b==.5 else i))
        tone = split.get(principal, principal) if b-a<.216 and blot>.879 else principal
        rough = .009*blot
        block(k, a,b, low,high, d0+rough, d1+rough, tone,
              wear=wear, seed=i, bridge=bridge, seated=True)


def voussoir(k, corners, thickness, material, edge=.009):
    """Wedge with a small relieved arris framing the opening on either side."""
    def shoulder(i):
        x, z = corners[i]
        for a,b in (corners[i-1], corners[(i+1) % len(corners)]):
            t = min(.24, edge/hypot(a-x,b-z))
            x += (a-corners[i][0])*t
            z += (b-corners[i][1])*t
        return x, z

    outline = [shoulder(i) for i in range(len(corners))]
    y = .5*thickness
    def ring(section, offset):
        return [(x, offset, z) for x,z in section]

    # XZ winding points towards the field (-Y).
    back, a = ring(outline, y), ring(corners, y-edge)
    b, front = ring(corners, edge-y), ring(outline, -y)
    k.panel(back[::-1], material)
    k.join(back, a, material)
    k.join(a, b, material)
    k.join(b, front, material)
    k.panel(front, material)


def loophole(k, order):
    """A narrow, open firing slot sheltered under a deeper inset head.

    The opening splays on both sides; from an oblique camera the shaded
    reveal, not a painted black rectangle, carries its silhouette.
    """
    key = order.parapet
    x = -.171
    span = .062 if key in ('tile','step','clamp') else .052
    low, high = .524, .784
    for s in (-1,1):
        u = x+s*span
        a, b = (-.5,u) if s<0 else (u,.5)
        if key=='schist':
            bed(k,order,low,.632,.487,.487,[],left=a,right=b,bridge=True)
            block(k,a,b,.632,.672,.495,.495,order.string, wear=.005)
            bed(k,order,.672,high,.487,.487,[],left=a,right=b,bridge=True)
        else:
            bed(k,order,low,.646,.487,.486,[] if s<0 else [.224],left=a,right=b,bridge=True)
            bed(k,order,.646,high,.487,.485,[] if s<0 else [.06,.313],left=a,right=b)
        # Tuck the narrow inner edge behind the outer stone on both jambs.
        p = x+s*.023
        points = [(x+s*(span+.008),-.228,low), (u,-.222,low),
                  (p,-.046,low), (p,.046,low), (u,.222,low),
                  (x+s*(span+.008),.228,low)]
        k.extrude(points[::-s], (0,0,high-low), 'shade')
    block(k, x-.115,x+.115,low-.037,low+.005,.549,.545,order.cap,wear=.006)
    if key in ('saw','schist','notch'):
        for s in (-1, 1):
            u, v = x+s*span, x+s*(span+.054)
            voussoir(k, [(u,high-.042),(x,high),(x,high+.052),(v,high-.019)][::-s],
                     .531,order.cap,.005)
    else:
        block(k, x-.116,x+.116,high-.021,high+.028,.54,.536,order.string,wear=.006)
