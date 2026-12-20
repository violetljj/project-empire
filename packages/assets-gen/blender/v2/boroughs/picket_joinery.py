"""Split oak and forged iron shared by the open leaves of wood and stone gates."""
from math import cos, sin, tau

from book import cross, factor, plus, unit


def timber(k, a, b, w, d, mat, chip=.011):
    """A waney edge on a spar. Cut ends stay square to their bearings."""
    direction = unit(tuple(q-p for q,p in zip(b,a)))
    side = unit(cross(direction, (0,0,1) if abs(direction[2]) < .998 else (0,1,0)))
    up = cross(direction, side)
    r,t = w*.5,d*.5
    cut = min(chip,.29*r,.29*t)
    corners = [(-r,-t+cut),(-r+cut,-t),(r-.58*cut,-t),(r,-t+.82*cut),
               (r,t-cut),(r-cut,t),(-r+1.13*cut,t),(-r,t-1.37*cut)]
    end = [plus(a,plus(factor(side,i),factor(up,j))) for i,j in corners]
    k.extrude(end,tuple(q-p for q,p in zip(b,a)),mat)


def pin(k, at, side, r, reach, mat='iron', axis='y'):
    """A forged through-bolt with a battered head."""
    def ring(a, depth):
        def corner(t):
            x,z = r*a*cos(t), r*a*sin(t)
            p = (x,depth*side,z) if axis=='y' else (depth*side,x,z)
            return plus(at,p)
        return [corner(t*tau/6) for t in range(6)][::-side if axis=='y' else side]

    shank, cap = ring(1., -reach*.29), ring(.68, reach)
    k.join(shank, cap, mat)
    k.panel(cap, mat)


def leaf(k, side, near, far, bottom, height, centre, iron, rivet):
    """The door turns against the tunnel wall, not into the player's path.
    Planks, brace and pintles are mirrored in the direction of the hinge."""
    step = (far-near)/4.
    top = bottom+height
    for i in range(4):
        y = near+(i+.5)*step
        high = top-(.031,.003,.011,.035)[i]
        timber(k,(centre*side,y,bottom),(centre*side,y,high),
               .044,abs(step)-.002,'oak' if i!=2 else 'tar',.005)
    x = side*.361
    # Separate the brace and straps along the reveal to avoid z fighting.
    half = near+.5*(far-near)
    for z in (bottom+.128, top-.159):
        k.box((x,half,z), (.019,abs(near-far)+.006,.057),iron)
        pin(k,(side*.352,near+.79*(far-near),z),-side,.016,.005,rivet,'x')
        k.drum((side*.383,near,z-.064),.033,.033,.125,7,iron)
        k.drum((side*.383,near,z+.053),.035,.035,.025,7,rivet)
    k.beam((side*.364,near+.086*(far-near),bottom+.149),
           (side*.364,far-.073*(far-near),top-.187),.017,.043,'oak',bevel=True)
