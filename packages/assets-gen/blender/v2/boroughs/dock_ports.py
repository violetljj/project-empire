"""Eight coastal lots. Blender Z up, the slip faces -Y.

A coastal plot need not face open water or even put its centre on land.
The game supplies the shore, water and winter ice. Expose all four edges,
stand the loft and both fingers on piles, and keep the central slip open.
The deck clears a deep channel's .29 - (-.42) water-to-bed difference.
"""
from math import sin


DECK = .887
# Width of the port finger, its end, width of the opposite pier, timber / toe.
BERTHS = {
    'west_europe':     (.759, -.749, .83, 'oak', 'stone'),
    'steppe_nomad':    (.71, -1.096, .76, 'cut', 'tar'),
    'east_asia':       (.794, -1.343, .83, 'oak', 'stone'),
    'desert_oasis':    (.772, -.788, .87, 'cut', 'sand'),
    'nordic_viking':   (.82, -1.468, .79, 'tar', 'oak'),
    'meso_sun':        (.779, -1.283, .809, 'cut', 'lime'),
    'byzantine_med':   (.84, -.717, .89, 'oak', 'brick'),
    'ironforge_guild': (.877, -1.431, .89, 'tar', 'brick'),
}


def pier(k, x, y, foot, exposed=False):
    """Splash-zone shoe and tapered upright. Mooring heads are through posts."""
    h = DECK+(.185 if exposed else -.059)
    if foot in ('oak', 'tar'):
        k.drum((x, y, 0.), .119, .098, .337, 6, 'tar')
    else:
        k.box((x, y, .186), (.216, .225, .372), foot)
        k.box((x, y, .389), (.242, .247, .076), 'sill' if foot != 'lime' else 'fossil')
    k.drum((x, y, .295), .092, .077, h-.295, 6, 'oak')
    if exposed:
        k.drum((x, y, h-.098), .096, .096, .044, 6, 'iron')
        k.drum((x, y, h-.027), .107, .099, .065, 6, 'cut')


def wharf(k, wood, shoe):
    """A cross-stage under the cargo shed. The deck edges own all four extrema."""
    for y in (.499, 1.364):
        for x in (-1.351, -.498, .397, 1.355):
            pier(k, x, y, shoe)
        k.box((0, y, .754), (2.944, .128, .141), 'tar')
    for x in (-1.35, -.498, .397, 1.355):
        k.box((x, .928, .742), (.104, 1.116, .157), 'oak')
    for s in (-1, 1):
        k.beam((s*1.35, .512, .397), (s*1.35, 1.271, .748), .083, .074, 'tar')
        k.beam((s*1.344, 1.357, .379), (s*.526, 1.36, .739), .079, .083, 'oak')
    for i in range(7):
        k.box((0., .366+.162*i+.081, .843),
              (3. if i in (0, 5) else 2.969, .162 if i==6 else .156, .088),
              wood if i not in (2, 5) else 'oak')


def finger(k, s, w, end, wood, shoe):
    """Cross-tied pontoon with individually scarfed boards and braced bents."""
    x = s*(.517+w/2)
    count = 10 if end < -1.3 else 6 if end > -1. else 8
    step = (.364-end)/count
    for i in range(count):
        k.box((x+s*.01*sin(i*3), end+step*(i+.5), .846),
              (w+.027*sin(i*7), step-(.004 if i else 0.), .082),
              'cut' if i in (2, 6) and wood=='oak' else 'oak' if i%3==1 else wood)
    for t in (-1, 1):
        u = x+t*s*(w/2-.102)
        # Seat both stringers back on the wharf's cross beam. The expansion
        # gap only separates the two courses of decking above this joint.
        k.box((u, (.527+end)/2, .755), (.105, .498-end, .142), 'tar')
        for i, v in enumerate((.222, end*.401, end+.138)):
            pier(k, u, v, shoe, exposed=(i==2 or t==1 and i==1 and s==1))
        for v, b in ((end+.133, end*.401), (.215, end*.401)):
            k.beam((u, v, .343), (u, b, .742), .081, .085, 'oak')
    k.box((x, end+.126, .713), (w-.015, .106, .114), 'tar')
    k.beam((x-.282, end+.114, .693), (x+.295, end+.114, .328), .075, .083, 'oak')
    # Strakes stand proud of the rough plank ends to take an alongside boat.
    k.box((x+s*(w/2+.01), (.345+end)/2, .746), (.065, .333-end, .089), 'oak')


def ladder(k, w):
    """A boarding ladder on the unobstructed outer face of the shorter pier."""
    x = -.517-w
    lean = min(.129, 1.46+x)
    for y in (-.636, -.254):
        k.beam((x-lean, y, .069), (x+.004, y, 1.096), .052, .047, 'cut')
        k.box((x+.023, y, .831), (.156, .074, .115), 'iron')
    for i in range(5):
        z = .181+i*.155
        k.box((x-lean+(lean+.004)*(z-.069)/1.027, -.444, z), (.062, .407, .054), 'oak')


def tide_steps(k, w, end, stone):
    """An exposed flight to the mudline. The tide decides which step is first."""
    x = -.517-w/2
    lay = (1.443+end)/6
    for i in range(6):
        h = .116+i*.129
        y = -1.443+(i+.5)*lay
        k.box((x,y,h*.5),(w-.043,lay-.003,h),stone)
        k.box((x,y-.003,h+.013),(w-.029,lay+.003,.042),'chalk' if i%3 else 'sill')
    for s in (-1,1):
        u = x+s*(w/2-.058)
        k.beam((u,-1.43,.155),(u,end+.019,.867),.079,.126,'quarry')
    k.box((x,end+.012,.719),(w-.061,.082,.204),'sill')


def build(k, style):
    left, end, right, wood, shoe = BERTHS[style]
    wharf(k, wood, shoe)
    # The rear pair of bents share a sill where the stone sheds bear down.
    # Neither sill spans the channel or closes the openings between piles.
    if shoe in ('stone', 'brick', 'sand'):
        for s in (-1,1):
            k.box((s*.897,1.363,.092),(1.139,.268,.184),shoe)
            k.box((s*.91,1.368,.203),(1.126,.259,.053),'sill')
    finger(k, -1, left, end, wood, shoe)
    finger(k, 1, right, -1.5, wood, shoe)
    if end > -1.:
        tide_steps(k, left, end, shoe)
    else:
        ladder(k, left)
    if style in ('west_europe', 'steppe_nomad', 'nordic_viking'):
        from dock_north import quay
    elif style in ('east_asia', 'byzantine_med', 'desert_oasis'):
        from dock_silk import quay
    else:
        from dock_freight import quay
    quay(k, style)
