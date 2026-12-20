"""The bird and the two plumed heads cut for the Solaris sacred mountain.

All three carvings have a load path into the masonry. Broad surfaces of chased
copper in shadow, a turned gilt edge catching the sun. The outer flights are
separate, creased pieces: the gaps remain open when seen around the profile.
"""
from math import cos, hypot, sin, tau


def carve(k, steps, n=10):
    """Loft the elliptical cuts of a carving; the centre shifts with the relief."""
    prior = None
    for x, y, z, w, d, matter in steps:
        loop = [(x+w*cos((i+.5)*tau/n), y+d*sin((i+.5)*tau/n), z) for i in range(n)]
        if prior is None:
            k.panel(loop[::-1], matter)
        else:
            k.join(prior, loop, matter)
        prior = loop
    k.panel(prior, matter)


def _inset(k, centre, axis, size, mat, jewel=False):
    """Rounded chased socket with a narrow iris. The shoulder bites into stone."""
    x, y, z = centre
    a, b = axis
    w, h, d = size
    def ring(offset, extent):
        def point(j):
            t = tau*(j+.5)/10
            u, v = extent*w*cos(t), extent*h*sin(t)
            return (x+a*u+b*d*offset, y+b*u-a*d*offset, z+v)
        return [point(j) for j in range(10)]
    low = ring(-1., .65)
    k.panel(low[::-1], mat)
    for t, r in ((.05, 1.), (.65, .81), (.87, .49)):
        high = ring(t, r)
        k.join(low, high, mat)
        low = high
    if jewel:
        high = ring(1., .36)
        k.join(low, high, 'gold')
        k.panel(high, 'amber')
    else:
        k.panel(low, mat)


def _quill(k, s, root, elbow, tip, w, d, metals):
    """A lenticular flight feather along a bent centreline, with a folded spine."""
    x, _, z = root
    vx, vz = tip[0]-x, tip[2]-z
    span = hypot(vx, vz)
    ax, az = -vz/span, vx/span

    def station(t, width, deep):
        u = 1.-t
        a, b, c = (u*u*i + 2*t*u*j + t*t*l for i, j, l in zip(root, elbow, tip))
        section = [(1., 0.), (.25, .75), (0., 1.16), (-1., 0.), (-.12, -.65)]
        return [(s*(a+ax*r*width), b-h*deep, c+az*r*width) for r, h in section][::s]

    lower = station(0., w*.59, d*.84)
    k.panel(lower[::-1], metals[0])
    for t, width, deep, shade in ((.42, 1., 1., metals[0]), (.766, .71, .79, metals[1]),
                                  (.943, .454, .46, metals[2]), (1., .162, .19, metals[2])):
        upper = station(t, w*width, d*deep)
        k.join(lower, upper, shade)
        lower = upper
    k.panel(lower, metals[2])


def _flight(k, s):
    # Tension in the leading edge gathers near the shoulder. The longest
    # outer feathers bow back, leaving real slots between their blades.
    k.beam((.18*s, 1.04, 6.47), (1.29*s, 1.29, 7.39), .31, .33, 'copper', bevel=True)
    k.beam((1.09*s, 1.25, 7.29), (2.07*s, 1.47, 7.16), .23, .28, 'gold', bevel=True)
    for j, (tx, ty, tz) in enumerate([
        (1.68, 2.17, 8.24), (2.22, 2.20, 8.49), (2.74, 2.147, 8.55), (3.12, 2.017, 8.36),
        (3.35, 1.73, 8.03), (3.38, 1.51, 7.63), (3.19, 1.32, 7.23), (2.83, 1.12, 6.91),
        (2.31, .946, 6.62), (1.75, .80, 6.44),
    ]):
        fold = sin(j*.406)
        x = .803+.58*fold
        y = 1.22+.165*fold
        z = 6.85+.43*fold
        feathers = ('copper', 'gold', 'amber') if j < 6 else ('peacock', 'turquoise', 'gold')
        _quill(k, s, (x, y, z), ((x+tx)*.57, y+.043, .49*(z+tz)-.16),
               (tx, ty, tz), .245, .143, feathers)
    for j in range(6):
        # A broad shouldered second row in front of the shafts.
        a = j/5.
        _quill(k, s, (.28+.40*a, .97, 6.66+.115*a),
               (.64+1.15*a, .741+.37*a, 7.64-.42*a),
               (1.03+1.13*a, 1.30-.32*a, 7.92-1.13*a),
               .249, .17, ('peacock', 'gold', 'turquoise'))
    for j in range(3):
        _quill(k, s, (.102, .82, 6.69), (.45+.17*j, .628, 7.54-.26*j),
               (.79+.31*j, .91, 7.52-.33*j), .186, .114, ('copper', 'turquoise', 'gold'))


def _wheel(k):
    """Hollow brass sun seen through and around the head, pierced at its rim."""
    y, z = 1.605, 7.624
    steps = 32

    def section(j):
        u, v = cos(j*tau/steps), sin(j*tau/steps)
        return [(u*r, y+d, z+v*r) for r, d in (
            (1.02, -.105), (1.07, -.047), (1.07, .06), (1., .105), (.84, .105), (.84, -.105))]

    for i in range(steps):
        # radial x thickness points along the ascending tangent
        low, high = section(i), section(i+1)
        for j, mat in enumerate(('gold', 'amber', 'gold', 'copper', 'gold', 'clay')):
            k.panel((low[j-1], low[j], high[j], high[j-1]), mat)
    # A turned crest rather than a rectangular sprue on top of the sun.
    carve(k, [(.0, y, z+1.022, .098, .078, 'gold'),
              (.0, y, z+1.106, .141, .103, 'gold'),
              (.0, y, z+1.226, .034, .064, 'gold')], 8)
    for j in range(-2, 3):
        a, b = sin(j*tau/13), cos(j*tau/13)
        _inset(k, (.956*a, y-.099, z+.956*b), (1., .0), (.058, .058, .047), 'copper')
    for s in (-1, 1):
        k.beam((s*.51, 1.645, 6.05), (s*.544, 1.603, 6.94), .195, .175, 'copper')


def _eagle(k):
    # Rounded breast, rising throat, then the head turned left from its perch.
    carve(k, [
        (.0, 1.15, 6.11, .241, .255, 'gold'), (.0, 1.12, 6.52, .423, .446, 'copper'),
        (.0, .973, 6.98, .531, .513, 'peacock'), (-.018, .893, 7.24, .467, .514, 'turquoise'),
        (-.075, .824, 7.36, .411, .472, 'gold'), (-.126, .781, 7.465, .377, .411, 'clay'),
        (-.161, .69, 7.681, .45, .489, 'gold'), (-.174, .674, 7.931, .424, .481, 'gold'),
        (-.151, .745, 8.067, .315, .393, 'gold'), (-.113, .765, 8.124, .114, .173, 'gold'),
    ], 12)
    # The point curls back under the beak rather than ending in a pyramid.
    carve(k, [
        (-.456, -.053, 7.362, .022, .029, 'tar'), (-.481, -.125, 7.516, .072, .087, 'iron'),
        (-.472, -.119, 7.631, .096, .159, 'gold'), (-.401, .038, 7.737, .172, .248, 'gold'),
        (-.295, .216, 7.852, .238, .239, 'amber'), (-.24, .37, 7.923, .158, .123, 'gold'),
    ], 8)
    for s in (-1, 1):
        x, y = -.237+s*.29, .39-s*.081
        _inset(k, (x, y, 7.739), (.798, .602*s), (.19, .125, .144), 'obsidian', True)
        k.beam((-.31+s*.104, .162, 7.814), (x+s*.18, y+.099, 7.952), .133, .103, 'gold', True)
        for j in range(3):
            _quill(k, s, (.106+j*.051, .715, 7.919-.081*j),
                   (.175+j*.113, 1.014, 8.192-.146*j),
                   (.328+j*.133, 1.425, 8.064-.153*j),
                   .143, .113, ('gold', 'gold', 'copper'))
        for j in range(3):
            _quill(k, s, (.104+j*.112, .715, 7.095),
                   (.262+j*.126, .318, 6.782), (.024+j*.21, .684, 6.28+j*.093),
                   .15, .091, ('gold', 'copper', 'gold'))
        k.beam((s*.209, .887, 6.571), (s*.348, .687, 6.042), .162, .198, 'gold', True)
        for j in range(3):
            k.beam((s*.348, .717, 6.178), (s*(.251+j*.128), .43, 6.052),
                   .107, .089, 'amber', True)
        for j in range(3):
            _quill(k, s, (.086+.124*j, 1.156, 6.573), (.09+j*.38, 2., 6.421),
                   (.168+j*.283, 2.318-.122*j, 5.89+.115*j),
                   .243, .084, ('peacock', 'turquoise', 'gold'))
        _flight(k, s)


def dawn(k):
    _wheel(k)
    _eagle(k)


def head(k, x):
    """A worn snake jaw receiving the inclined balustrade, not stacked blocks."""
    def cuts(rows):
        carve(k, [(x, *r) for r in rows], 10)
    cuts([(-2.982, .029, .476, .485, 'stone'), (-2.982, .208, .461, .492, 'quarry'),
          (-2.975, .372, .417, .488, 'fossil'), (-2.926, .473, .362, .432, 'lime'),
          (-2.894, .501, .314, .389, 'oxblood'), (-2.821, .672, .295, .353, 'shade'),
          (-2.852, .836, .342, .408, 'shade')])
    cuts([(-2.96, .704, .343, .508, 'oxblood'), (-2.989, .782, .398, .496, 'chalk'),
          (-2.982, .871, .441, .486, 'fossil'), (-2.881, 1.018, .383, .438, 'chalk'),
          (-2.779, 1.183, .336, .374, 'quarry'), (-2.722, 1.288, .228, .337, 'copper'),
          (-2.662, 1.349, .138, .238, 'fossil')])
    for s in (-1, 1):
        k.drum((x+s*.232, -3.223, .47), .018, .073, .324, 7, 'porcelain')
        _inset(k, (x+s*.174, -3.366, .941), (.908, s*.42), (.073, .044, .047), 'iron')
        _inset(k, (x+s*.263, -3.146, 1.04), (.676, s*.737), (.148, .104, .097), 'shade', True)
        carve(k, [(x+s*.181, -3.142, 1.051, .062, .097, 'lime'),
                  (x+s*.213, -3.103, 1.126, .132, .17, 'fossil'),
                  (x+s*.311, -2.901, 1.248, .117, .19, 'chalk'),
                  (x+s*.323, -2.842, 1.293, .072, .083, 'lime')], 8)
        for i in range(3):
            _quill(k, s, (x*s+.252, -3.054+.10*i, .835+.083*i),
                   (x*s+.511, -2.96+.098*i, .922+.173*i),
                   (x*s+.407, -2.588+.093*i, 1.062+.176*i),
                   .121, .118, ('copper', 'turquoise', 'fossil'))
