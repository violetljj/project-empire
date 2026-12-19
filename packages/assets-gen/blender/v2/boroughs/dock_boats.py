"""Carvel tender, skin boat, sewn reed canoe, junk, clinker hull and ribbed lighter.

These are boats on stocks, not active naval units. Tilt the sheer and draw
the keel up into the stems so that the shell sits between the two quays.
"""
# Half-beam, end breadth / beam, depth, sheer rise, skins, gunwale.
FORMS = {
    'west_europe':     (.36, .12, .37, .127, 'oak', 'tar', 'cut'),
    'steppe_nomad':    (.39, .26, .32, .115, 'oxblood', 'felt', 'tar'),
    'east_asia':       (.39, .57, .38, .112, 'tar', 'oxblood', 'gold'),
    'desert_oasis':    (.35, .052, .34, .21, 'cut', 'oak', 'turquoise'),
    'nordic_viking':   (.339, .033, .371, .226, 'tar', 'oak', 'cut'),
    'meso_sun':        (.291, .065, .281, .221, 'straw', 'reed', 'madder'),
    'byzantine_med':   (.342, .08, .344, .137, 'oak', 'bluecloth', 'gold'),
    'ironforge_guild': (.396, .32, .358, .131, 'tar', 'oak', 'iron'),
}


def slip(k, style):
    """Keel rollers and opposing bilge shores. Return two pairs of sling eyes."""
    w, stem, h, rise, plain, stripe, edge = FORMS[style]
    open_frames = style == 'ironforge_guild'
    north = style == 'nordic_viking'
    def point(t, s, i):
        breadth = w*(1.-(1.-stem)*t*t)
        level = (0., .177, .614, 1.)[i]
        # Forefoot and transom tuck under the overhanging sheer.
        return (s*breadth*(0., .632, .935, 1.)[i],
                -.581+t*(.769+.094*level), .729+h*level+rise*t*t*(.54+.46*level))

    # Short stone fingers end with a flight of steps. Bring the lifting
    # beam inboard there so neither end obstructs a tread.
    stone_steps = style in ('byzantine_med','desert_oasis','west_europe')
    for t in (-.022 if stone_steps else -.452, .442):
        _, y, z = point(t, 0, 0)
        k.box((0, y, z-.051), (1.32, .123, .123), 'tar')
        for s in (-1, 1):
            a = point(t, s, 1)
            k.beam((.515*s, y, z-.068), a, .111, .064, 'oak')
            k.beam(a, point(t, s, 2), .081, .036, 'cut')

    stations = [-1., -.801, -.452, 0., .442, .787, 1.]
    for t, u in zip(stations, stations[1:]):
        k.beam(point(t, 0, 0), point(u, 0, 0), .07, .057, 'iron' if open_frames else 'tar')
        for s in (-1, 1):
            for i in range(3):
                if open_frames and i > 0:
                    continue
                corners = [point(t,s,i), point(u,s,i), point(u,s,i+1), point(t,s,i+1)]
                k.panel(corners[::s], stripe if i == 2 else plain)
                k.panel(corners[::-s], 'oak' if i < 2 else 'cut')
            k.beam(point(t,s,3), point(u,s,3), .044, .043, edge)
    for j, t in enumerate(stations):
        if j in (0, 6):
            cap = [point(t, 0, 0)]+[point(t, 1, i) for i in (1, 2, 3)]
            k.sheet(cap+[point(t, -1, i) for i in (3, 2, 1)], stripe)
            _, y, z = point(t, 0, 3)
            if not open_frames and stem < .2:
                k.beam(point(t, 0, 0), (0., y+.011*t, z+.061), .063, .071, 'tar')
            continue
        # Bent ribs are heavier where the skin has yet to go on.
        if j % 2 == 1 or open_frames:
            for s in (-1, 1):
                for i in range(3):
                    k.beam(point(t,s,i), point(t,s,i+1), .034 if not open_frames else .057,
                           .043, 'oak' if not open_frames else 'iron')
        if j in (2, 4):
            k.box((0., -.581+.84*t, point(t,0,3)[2]-.053),
                  (w*2*(1.-(1.-stem)*t*t), .144, .048), 'cut')
    if north:
        # Curl one bronze-shod stem; cut the other as a plainer return.
        for side in (-1, 1):
            _, y, z = point(side, 0, 3)
            bend = [(0, 0), (.004, .157), (-.044, .249), (-.125, .278), (-.167, .223)]
            if side > 0:
                bend = bend[:3]
            for i, ((u, v), (a, b)) in enumerate(zip(bend, bend[1:])):
                k.beam((0., y+u*side, z+v), (0., y+a*side, z+b),
                       .069-.006*i, .076-.008*i, 'gold' if i==3 else 'oak')
    if style == 'east_asia':
        # High stern board and forward rubbing strake on the bluff bow.
        for t in (-1, 1):
            _, v, z = point(t, 0, 3)
            k.box((0., v, z+.028), (.506, .049, .078), 'oxblood')
            k.box((0., v, z+.067), (.537, .052, .031), 'cut')
        for s in (-1, 1):
            k.beam((.172*s,.252,1.246), (.186*s,.21,1.402), .052, .057, 'tar')
    if style == 'meso_sun':
        for j in (-.72, -.54, .51, .68):
            for s in (-1, 1):
                for i in range(2):
                    k.beam(point(j, s, i), point(j,s, i+1), .029, .042, 'gold')
    return [point(t,s,3) for t in (-.452,.442) for s in (-1,1)]


def paddle(k, a, b, hue='cut'):
    """Draw the grip, shoulder and broad blade along a sloping shaft."""
    u, v = b[0]-a[0], b[1]-a[1]
    n = (u*u+v*v)**.5

    def p(t, w):
        return (a[0]+u*t+v*w/n, a[1]+v*t-u*w/n, a[2]+(b[2]-a[2])*t)
    k.beam(a, p(.842,0.), .032, .03, 'oak')
    blade = [p(.727,0), p(.81,.069), p(.993,.051), p(1.,-.057), p(.81,-.067)]
    k.extrude(blade, (0., 0., .027), hue)
    k.beam(p(.019,-.042), p(.019,.042), .041, .041, 'cut')
