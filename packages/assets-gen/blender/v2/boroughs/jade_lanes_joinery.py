"""Small-scale turned work, utility eaves and exposed rafters for the city wards."""
from math import cos, hypot, sin, tau

from beacon_jade_ceramic import barrel


def turned(k, at, profile, sides=10):
    """Successive cuts along a local axis (drum, target, kiln or post)."""
    last = None
    for t, radius, mat in profile:
        row = [at(radius*cos(i*tau/sides), radius*sin(i*tau/sides), t) for i in range(sides)]
        if last:
            k.join(last, row, mat)
        else:
            k.panel(row[::-1], mat)
        last = row
    k.panel(last, mat)


def upright(k, x, y, levels, sides=10):
    turned(k, lambda a, b, z: (x+a, y+b, z), levels, sides)


def _barge(k, path, w, h, mat):
    """Continuous bent fascia. Adjacent blocks would overlap at the knees."""
    x, y = path[0][:2]
    a, b = path[-1][0]-x, path[-1][1]-y
    l = hypot(a, b)
    prev = None
    for x, y, z in path:
        ring = [(x+.5*w*b*u/l, y-.5*w*a*u/l, z+.5*h*v) for u, v in
                ((-1., -1.), (-1., .44), (-.66, 1.), (.66, 1.), (1., .44), (1., -1.))]
        if prev:
            k.join(prev, ring, mat)
        else:
            k.panel(ring[::-1], mat)
        prev = ring
    k.panel(ring, mat)


def street_roof(k, centre, width, depth, rise, *, shed=False):
    """Plain single-pitch workshop or hard gable. No palace hips or gold ridge."""
    x, y, z = centre
    half, pitch = .5*width, depth if shed else .5*depth
    ends = (.0, .36, .711, 1.)
    counts = 9 if shed else 8
    cover = 'moss_tile' if shed else 'coal'
    runs = {}
    for side in ((1,) if shed else (1, -1)):
        def place(s, t, roll=.0):
            height = z+rise*t**1.52 + (.041 if shed else .077)*abs(s)**3*(1.-.31*t)
            return x+side*s*half, y+side*(t*pitch-depth*.5), height+roll

        ribs = [(-1., .0)]
        for j in range(1, counts):
            s = 2*j/counts-1
            ribs.extend([(s-.033, .0), (s, .024), (s+.033, .0)])
            barrel(k, place(s, .0, -.016), .0 if side > 0 else tau/2)
        ribs.append((1., .0))
        for (a, left), (b, right) in zip(ribs, ribs[1:]):
            for t, u in zip(ends, ends[1:]):
                k.panel([place(a, t, left), place(b, t, right),
                         place(b, u, right), place(a, u, left)], cover)
            p, q = place(a, .0, -.056), place(b, .0, -.056)
            k.panel([p, q, place(b, .0, right), place(a, .0, left)], 'tar')
            for t, u in zip(ends, ends[1:]):
                k.panel([place(a, t, -.056), place(a, u, -.056),
                         place(b, u, -.056), place(b, t, -.056)], 'oak')
            if shed:
                k.panel([place(a, 1., -.056), place(a, 1., left), place(b, 1., right),
                         place(b, 1., -.056)], 'tar')
        for s in (-1, 1):
            for r, dz, w, h, mat in ((1., -.027, .069, .122, 'tar'), (.914, -.094, .062, .061, 'oak')):
                path = runs.setdefault((side*s, r, w, h, mat), [])
                path.extend(place(r*s, t, dz) for t in (ends if side == 1 else ends[-2::-1]))
        # The knees spring from the transverse lintel to the underside.
        for s in (-.823, .0, .823):
            k.beam(place(s, .42, -.168), place(s, .037, -.048), .063, .069, 'cut')
    for (_, r, w, h, mat), path in runs.items():
        if r == 1.:
            # Let the outer bargeboard project past both roof edges. Its end
            # grain must not share a plane with the closing strip of the tiles.
            for i, lip in ((0, -.018), (-1, .018)):
                u, v, level = path[i]
                path[i] = u, v+lip, level
        _barge(k, path, w, h, mat)
    _barge(k, [place(s, 1., .025) for s in (-1., -.56, .0, .56, 1.)], .107, .073, 'slate')
