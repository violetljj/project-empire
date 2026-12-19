"""Solaris. Seven courses of a sacred mountain and a bird of beaten gold.

The great stair is cut into the courses. The flanking serpent rails and the
pierced feather comb above the sanctuary are part of the silhouette, not decals.
"""
from meso_sun_stone import taper, pier
from wonder_orbits import silk


LEVELS = (.027, .669, 1.294, 1.947, 2.596, 3.263, 3.919, 4.573)
RUN = 3.743
FIRST = -3.419


def _tier(k, i):
    """Each battered revetment returns onto the upper side of its own landing."""
    z, h = LEVELS[i], LEVELS[i+1]-LEVELS[i]
    w, front, back = 3.38-.231*i, -3.152+.482*i, 3.372-.171*i
    notch = FIRST+RUN*(i+1)/7-.039
    cut = .227-.016*i

    def contour(t, inset):
        a, b, c = w-inset, front+inset, back-inset
        path = [(-a+cut, b), (-1.089, b), (-1.089, notch), (1.089, notch),
                (1.089, b), (a-cut, b), (a, b+cut), (a, c-cut),
                (a-cut, c), (-a+cut, c), (-a, c-cut), (-a, b+cut)]
        return [(x, y, z+t*h) for x, y in path]

    lower = contour(0., .0)
    for t, inset, mat in [(.71, .158, 'lime' if i % 3 else 'stone'),
                           (.765, .132, 'sill'),
                           (.81, .035, 'chalk'),
                           (.93, .035, ('clay', 'lime', 'turquoise', 'chalk',
                                       'terra', 'lime', 'turquoise')[i]),
                           (1., .024, 'fossil')]:
        upper = contour(t, inset)
        k.join(lower, upper, mat)
        lower = upper
    k.panel(lower, 'chalk' if i % 2 else 'lime')

    # A limestone boss and inset mouth at each end of the exposed return.
    for s in (-1, 1):
        x = s*(w-.494)
        k.box((x, front+.048, z+.237), (.447, .236, .372), 'sand' if i%2 else 'quarry')
        k.box((x, front-.083, z+.256), (.287, .059, .226),
              'copper' if i%2 else 'clay')
        k.box((x, front-.129, z+.237), (.14, .051, .101), 'gold')
        # Recessed step frets on the long flanks. The ink follows the batter.
        if i in (1, 4, 6):
            pitch = .462
            for j in range(-2, 3):
                y = (front+back)*.5+j*pitch
                path = [(-.231, .092), (-.088, .092), (-.088, .243), (.087, .243),
                        (.087, .189), (.024, .189), (.024, .118), (.164, .118),
                        (.164, .328), (-.171, .328), (-.171, .181), (-.231, .181)]
                k.panel([(s*(w-.158*v/(h*.71)+.011), y+u, z+v)
                         for u, v in path][::s], 'clay' if j % 2 else 'turquoise')


def _snake(k, x):
    """Linked scale blocks descending to a square jaw and folded stone fang."""
    for j in range(14):
        a, b = j/14., (j+.899)/14.
        k.beam((x, FIRST+a*RUN, .289+4.529*a),
               (x, FIRST+b*RUN, .289+4.529*b), .249, .107,
               'turquoise' if j % 3 else 'sand')
    # Two lips, dark mouth, raised brow and the flattened gilded nostrils.
    taper(k, x, -3.049, .029, .767, .819, .282, 'quarry', .024)
    k.box((x, -3.061, .387), (.716, .743, .223), 'fossil')
    k.box((x, -3.058, .588), (.55, .523, .242), 'shade')
    k.box((x, -3.071, .728), (.754, .683, .197), 'lime')
    k.box((x, -2.924, .923), (.753, .46, .337), 'sand')
    k.box((x, -2.935, 1.113), (.803, .483, .087), 'turquoise')
    for s in (-1, 1):
        k.box((x+.183*s, -3.397, .813), (.143, .111, .114), 'gold')
        k.box((x+.241*s, -3.32, .568), (.089, .131, .269), 'plaster')
        k.box((x+.241*s, -3.157, .973), (.183, .105, .127), 'shade')
        k.box((x+.228*s, -3.214, .982), (.077, .041, .072), 'gold')
        k.beam((x+.29*s, -3.083, 1.067), (x+.331*s, -2.807, 1.29),
               .147, .114, 'jade')


def _stair(k):
    for i in range(7):
        z, h = LEVELS[i], LEVELS[i+1]-LEVELS[i]
        y = FIRST+RUN*i/7
        for j in range(5):
            top = z+h*(j+1)/5
            k.box((0., y+(j+.5)*RUN/35, (top+.026)/2), (1.795, RUN/35, top-.026),
                  ('lime', 'chalk', 'lime', 'chalk', 'fossil')[j])
    for s in (-1, 1):
        x = 1.017*s
        a = x-.168
        k.extrude([(a, FIRST+.012, .025), (a, FIRST+RUN, .025),
                   (a, FIRST+RUN, 4.715), (a, FIRST+.012, .223)],
                  (.336, .0, .0), 'lime')
        k.beam((x, FIRST+.104, .337), (x, FIRST+RUN, 4.749), .389, .133, 'fossil')
        _snake(k, x)
        k.box((x, .242, 4.622), (.456, .522, .376), 'chalk')
        k.box((x, .289, 4.839), (.384, .403, .107), 'turquoise')


def _wing(k, sign):
    """Long cut stones, interlocked at the root and gilded along a folded edge."""
    s = sign
    for j in range(6):
        start = (.278+j*.215, 6.683+.042*j)
        tip = (.734+j*.383, 8.104-.036*j-.024*j*j)
        vx, vz = tip[0]-start[0], tip[1]-start[1]
        length = (vx*vx+vz*vz)**.5
        y = .824+.054*j

        def p(t, a, out):
            return (s*(start[0]+vx*t-a*vz/length), y-out,
                    start[1]+vz*t+a*vx/length)
        # A kite-shaped section; its exposed ridge catches the yellow morning.
        def row(t, w, d):
            return [p(t, w, .0), p(t, .0, d), p(t, -w, .0), p(t, .0, -d)][::s]
        lower = row(0., .163, .161)
        k.panel(lower[::-1], 'oak')
        for t, w, d, m in [(.392, .195, .179, 'copper'), (.464, .18, .168, 'gold'),
                           (.868, .139, .147, 'turquoise' if j%2 else 'jade'),
                           (1., .033, .058, 'gold')]:
            upper = row(t, w, d)
            k.join(lower, upper, m)
            lower = upper
        k.panel(lower, 'spice')
        k.beam(p(.198, .0, .169), p(.877, .0, .138), .042, .037, 'gold')
    # The lower edge reads as masonry under the feather fan.
    for i in range(3):
        x = s*(.733+i*.394)
        k.box((x, 1.105, 6.648+i*.083), (.737, .485, .317), 'sand')
        k.box((x, 1.108, 6.807+i*.083), (.794, .516, .111), 'gold')


def _beak(k):
    """The face of the dawn eagle spans the two pierced-light chambers."""
    taper(k, 0., .833, 6.581, 1.214, .844, .356, 'copper', .047)
    taper(k, 0., .844, 6.908, 1.397, .779, .388, 'gold', -.088)
    taper(k, 0., .847, 7.293, 1.671, .993, .205, 'sand', .093)
    for s in (-1, 1):
        k.box((s*.456, .322, 7.113), (.39, .314, .243), 'shade')
        k.box((s*.457, .16, 7.116), (.192, .083, .146), 'amber')
        k.box((s*.422, .11, 7.119), (.084, .047, .121), 'shade')
        k.beam((s*.104, .147, 7.16), (s*.887, .25, 7.434), .223, .157, 'gold')
        k.beam((s*.297, .225, 6.916), (s*.727, .382, 7.032), .171, .147, 'copper')
        k.box((s*.688, .368, 7.108), (.185, .381, .294), 'gold')
        k.box((s*.682, .762, 7.392), (.242, .411, .311), 'clay')
        _wing(k, s)
    # Hooked upper bill: the keel stands proud of the nose on both sides.
    ridge = [(-.286, .392, 7.356), (-.336, .134, 7.068), (-.099, -.092, 6.69),
             (.099, -.092, 6.69), (.336, .134, 7.068), (.286, .392, 7.356)]
    peak = (0., -.163, 7.196)
    for i in range(6):
        k.panel([ridge[i-1], ridge[i], peak], 'gold' if i % 3 else 'amber')
    k.panel(ridge[::-1], 'spice')
    k.box((0., .826, 7.556), (.78, .679, .216), 'turquoise')
    k.box((0., .831, 7.695), (.614, .694, .124), 'gold')
    taper(k, 0., .828, 7.744, .518, .463, .461, 'gold', .156)
    # A second pierced stone cheek transmits the load into the rear lintel.
    k.box((0., 1.438, 7.053), (.782, .649, .882), 'clay')
    for s in (-1, 1):
        k.box((1.11*s, 1.56, 6.956), (.253, .344, .674), 'lime')
        k.box((1.119*s, 1.576, 7.277), (.552, .437, .151), 'turquoise')
    k.box((0., 1.407, 7.419), (2.266, .446, .196), 'sand')
    k.box((0., 1.789, 7.061), (.616, .115, .714), 'turquoise')
    k.box((0., 1.841, 7.067), (.53, .088, .131), 'gold')
    k.box((0., 1.857, 7.071), (.134, .072, .473), 'gold')


def _summit(k):
    # A real front-to-back slot below the gold crest, not a dark doorway decal.
    for s in (-1, 1):
        x = s*1.181
        taper(k, x, 1.429, 4.531, 1.021, 1.294, 1.408, 'lime', .093, .084)
        pier(k, x, .483, 4.567, 1.511, .372, 'copper')
        pier(k, .578*s, .641, 4.561, 1.503, .281, 'gold')
        k.box((.571*s, 1.596, 5.249), (.177, 1.222, 1.408), 'stone')
        k.box((.578*s, 1.513, 5.915), (.312, 1.514, .295), 'chalk')
        k.box((s*1.488, 1.438, 5.275), (.431, 1.09, .926), 'turquoise')
        for t in (-1, 0, 1):
            y = 1.426+.35*t
            k.box((1.715*s, y, 5.32), (.108, .241, .767), 'sand')
            k.box((1.762*s, y, 5.318), (.086, .153, .603), 'shade')
            k.box((1.794*s, y, 5.542), (.061, .14, .071), 'gold')
        k.box((1.688*s, 1.446, 5.771), (.382, 1.211, .137), 'fossil')
        k.box((1.663*s, 1.441, 4.877), (.389, 1.224, .162), 'fossil')
        k.box((1.112*s, 2.09, 5.291), (.557, .133, .843), 'copper')
        k.box((1.114*s, 2.177, 5.306), (.431, .124, .291), 'sand')
        k.box((1.104*s, 2.203, 5.338), (.129, .115, .696), 'gold')
    for z, w, d, h, m in [(6.095, 3.644, 2.129, .218, 'quarry'),
                            (6.295, 3.478, 2.072, .271, 'clay'),
                            (6.461, 3.631, 2.139, .104, 'turquoise'),
                            (6.596, 3.788, 2.191, .169, 'fossil')]:
        k.box((0., 1.217, z), (w, d, h), m)
    for j in range(-4, 5):
        x = j*.367
        k.box((x, .172, 6.295), (.228, .073, .156), 'gold')
        k.box((x, .131, 6.293), (.134, .052, .076), 'copper')
        k.box((x, 2.259, 6.295), (.244, .064, .157), 'amber' if j%2 else 'sand')
    _beak(k)


def _standard(k, s):
    # The carrying shafts are keyed into the retaining wall; the cloth
    # hangs outside the sunward stair. Two look forward and two sideways.
    x, y = 2.124*s, -1.882
    taper(k, x, y, .443, .811, .794, 2.161, 'lime', .092)
    k.box((x, y, 2.677), (.846, .804, .191), 'turquoise')
    k.box((x, y, 2.811), (.909, .847, .113), 'fossil')
    taper(k, x, y, 2.866, .621, .558, .681, 'sand', .073)
    k.box((x, y, 3.567), (.697, .644, .123), 'gold')
    k.box((x, y-.339, 3.438), (.894, .226, .139), 'quarry')
    silk(k, 'meso_sun', (x, y-.536, 3.44), .828, 1.473)
    k.box((x+s*.336, y, 3.409), (.263, .856, .137), 'quarry')
    silk(k, 'meso_sun', (x+s*.535, y, 3.409), .754, 1.291, (0., s))


def _return(k):
    """The sunset side carries an offering recess rather than a second grand stair."""
    taper(k, .0, 2.743, .507, 2.731, 1.106, 1.644, 'lime', .11)
    k.box((.0, 3.23, 1.342), (1.514, .218, 1.449), 'shade')
    k.box((.0, 3.334, 1.32), (1.338, .053, 1.283), 'oak')
    k.box((.0, 3.378, 1.311), (.857, .103, .871), 'tar')
    for i in range(3):
        span = .779-.198*i
        k.box((0., 3.411+.028*i, 1.314), (span, .047, span),
              ('copper', 'gold', 'clay')[i])
    for s in (-1, 1):
        pier(k, s*.917, 3.194, .589, 1.574, .258, 'clay')
        k.box((s*1.243, 3.169, 1.379), (.173, .222, 1.414), 'turquoise')
        k.box((s*.531, 3.376, 1.341), (.089, .101, 1.297), 'sand')
        for j in (-1, 0, 1):
            k.box((s*1.219, 3.276, 1.363+j*.314), (.104, .075, .158), 'gold')
    k.box((.0, 2.988, 2.131), (2.811, .827, .184), 'chalk')
    k.box((.0, 2.985, 2.291), (2.716, .786, .149), 'clay')
    k.box((.0, 2.984, 2.453), (2.907, .922, .186), 'fossil')
    for i in range(-3, 4):
        k.box((i*.361, 3.381, 2.287), (.174, .071, .123), 'turquoise')
    for i in range(-2, 3):
        k.box((i*.402, 2.999, 2.666), (.341, .465, .244), 'lime')
        k.box((i*.402, 2.998, 2.793), (.366, .472, .086), 'copper')
    # A stepped-key dado catches the low evening sun along the upper return.
    for i in range(-4, 5):
        a = .443*i
        k.box((a, 2.423, 3.564), (.323, .174, .211), 'turquoise')
        k.box((a, 2.535, 3.578), (.143, .065, .123), 'sand')


def _incense(k, s):
    """Sunrise braziers on the projecting cheek of the second level."""
    x, y = s*2.421, -2.689
    taper(k, x, y, .625, .77, .736, .407, 'lime', .061)
    k.box((x, y, 1.073), (.676, .683, .117), 'copper')
    taper(k, x, y, 1.128, .535, .517, .468, 'sand', .067)
    k.box((x, y, 1.615), (.606, .59, .078), 'fossil')
    k.drum((x, y, 1.646), .153, .376, .205, 10, 'copper')
    k.drum((x, y, 1.837), .385, .385, .071, 10, 'gold')
    k.drum((x, y, 1.899), .32, .306, .027, 10, 'iron')
    for i in (-1, 0, 1):
        k.beam((x+.086*i, y-.137, 1.914), (x+.117*i, y+.129, 1.994),
               .086, .076, 'tar' if i else 'oxblood')


def mountain(k):
    for i in range(7):
        _tier(k, i)
    _stair(k)
    _summit(k)
    _return(k)
    for sign in (-1, 1):
        _standard(k, sign)
        _incense(k, sign)
