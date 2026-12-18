"""The maize terraces and the date garden. Water and footpaths break the rows."""
from math import cos, sin, tau


def _stone(k, x, y, width, depth, top, mat, turn=0.):
    """A worn bank stone with a broken corner and a tilted cap."""
    a, b = width/2, depth/2
    plan = [(-.96, -.54), (-.43, -.99), (1., -.91), (.86, .92), (-.95, .99)]
    low, high = [], []
    for i, (u, v) in enumerate(plan):
        dx = u*a*cos(turn)-v*b*sin(turn)
        dy = u*a*sin(turn)+v*b*cos(turn)
        low.append((x+dx, y+dy, .037))
        high.append((x+dx*.917+.009, y+dy*.904, top+.011*sin(2.1*i+x*4.)))
    k.join(low, high, mat)
    k.panel(high, mat)


def _bed(k, left, right, front, back, level, phase):
    """Low shoulders and two ridges of earth falling away into a shallow furrow."""
    rows = []
    for i, v in enumerate((0., .27, .696, 1.)):
        row = []
        for j, u in enumerate((0., .24, .49, .76, 1.)):
            x = left+(right-left)*u+.043*sin(phase+3.4*v)
            y = front+(back-front)*v+.052*sin(phase+3.72*u)
            if i in (0, 3):
                x += (.5-u)*(.138+.044*cos(phase*4.93))
            z = level+.023*(v-.45)+.018*(j % 2)-.011*cos(i*2.83+j+phase)
            row.append((x, y, z))
        rows.append(row)
        if i:
            for j in range(4):
                k.panel([rows[i-1][j], rows[i-1][j+1], row[j+1], row[j]],
                        'loam' if j != 2 or i % 3 else 'sill')
    rim = rows[0]+[a[-1] for a in rows[1:-1]]+rows[-1][::-1]+[a[0] for a in rows[-2:0:-1]]
    center = ((left+right)/2, (front+back)/2)
    base = [(x+.148*(x-center[0]), y+.224*(y-center[1]), .037) for x, y, _ in rim]
    k.join(base, rim, 'loam')


def _fruit(k, x, y, z, r, h, mat, lean=0., n=5):
    """Rounded shoulders, not cones. The cap tilts with the cob or ripening gourd."""
    def ring(t, w):
        return [(x+t*lean+r*w*cos(i*tau/n), y+r*w*sin(i*tau/n), z+h*t) for i in range(n)]
    root, brim, cap = ring(0., .64), ring(.58, 1.), ring(1., .52)
    k.join(root, brim, mat)
    k.join(brim, cap, mat)
    k.panel(cap, 'straw' if mat == 'honey' else mat)


def _basket(k, x, y, maize, lift=0.):
    """The little dye patch marks the picker's tally, not the crops."""
    start = len(k.verts)
    k.drum((x, y, .037), .132, .173, .156, 9, 'cut')
    for z, r in [(.069, .15), (.177, .181)]:
        k.drum((x, y, z), r, r+.004, .03, 9, 'reed')
    k.drum((x, y, .203), .147, .144, .01, 9, 'loam')
    for j in range(5):
        a = j*2.4
        u, v = x+.044*j**.5*cos(a), y+.044*j**.5*sin(a)
        if maize:
            _fruit(k, u, v, .185, .037, .163+.03*sin(5*j), 'honey', .06*cos(a), 4)
        else:
            _fruit(k, u, v, .194, .064, .111+.03*cos(j), 'spice' if j % 2 else 'straw')
    for side in (-1, 1):
        k.sheet([(x, y-.113, .217), (x+.089*side, y-.113, .217),
                 (x+.078*side, y-.192, .21), (x, y-.195, .217)], 'team')
        k.sheet([(x, y-.195, .217), (x+.078*side, y-.192, .21),
                 (x+.091*side, y-.186, .086), (x, y-.199, .069)], 'team')
    if lift:
        k.verts[start:] = [(a, b, h+lift) for a, b, h in k.verts[start:]]


def _verge(k, x, y, z, scale):
    """Tufts emerging through joints, gold at the dried tips."""
    for i in range(5):
        a = i*2.4+x*2.18
        u, v = cos(a), sin(a)
        d = scale*(.58+.187*sin(a*3.71))
        h = scale*(.734+.42*cos(i*2.78))
        left = x+.36*u*d+.026*v, y+.36*v*d-.026*u, z+.79*h
        right = x+.29*u*d-.019*v, y+.29*v*d+.019*u, z+h
        tint = ('turf', 'sage', 'leaf', 'reed', 'leaf')[i]
        k.sheet([(x, y, z), left, right], tint)
        k.sheet([right, left, (x+u*d, y+v*d, z+.643*h)], tint)


def _leaf(k, at, a, span, width, rise, droop, tint):
    """A ribbon unrolls from a narrow sheath, curls over and trails downwind."""
    x, y, z = at
    u, v = cos(a), sin(a)
    def edge(t, b, h):
        f = b*width+t*t*span*.126
        return (x+u*t*span-v*f, y+v*t*span+u*f, z+h)
    prev = [edge(.224, s*.391, rise*.746+s*width*.091) for s in (-1, 1)]
    k.sheet([edge(0., 0., 0.), *prev], 'leaf' if tint == 'turf' else tint)
    for t, w, h in [(.526, .491, rise), (.809, .372, rise-droop*.331)]:
        pair = [edge(t, s*w, h+s*.126*width) for s in (-1, 1)]
        k.sheet([prev[0], pair[0], pair[1], prev[1]], tint)
        prev = pair
    k.sheet([prev[0], edge(.969, -.143, rise-.749*droop), edge(1., .074, rise-droop),
             prev[1]], 'straw' if tint == 'reed' else tint)


def _stalk(k, x, y, z, h, seed, ripe):
    """Alternate ranks around a leaning cane. Ripe ears sit below the tassel."""
    def joint(t):
        return x+.076*t*t+.039*t*cos(seed), y+.052*t*sin(seed), z+h*t
    prev = None
    for t, r in ((0., .019), (.56, .014), (1., .008)):
        u, v, b = joint(t)
        ring = [(u+r*cos(i*tau/3), v+r*sin(i*tau/3), b) for i in range(3)]
        if prev:
            k.join(prev, ring, 'turf' if ripe else 'sage')
        prev = ring
    for j in range(5):
        a = seed+j*2.81+.27*sin(seed+j)
        length = .257+.073*cos(seed-j*1.39)+.024*(j == 2)
        tint = ('leaf', 'sage', 'turf', 'leaf', 'sage')[(j+int(seed*2.3)) % 5]
        if j == 0 and ripe and sin(seed) > -.2:
            tint = 'reed'
        _leaf(k, joint(.21+j*.149), a, length, .122+.023*sin(seed+j),
              h*(.224+.013*j), h*(.435-.04*j), tint)
    if ripe:
        u, v, b = joint(.52)
        s = 1 if cos(seed) > 0 else -1
        _fruit(k, u+s*.028, v-.016, b, .044, h*.281, 'honey', s*.052, 4)
        for j in (-1, 0, 1):
            u, v, b = joint(.949)
            dx, dy = cos(seed)*.059*j, sin(seed)*.064*j
            m = 'straw' if j else 'reed'
            peak = b+.109-.022*abs(j)
            k.sheet([(u, v, b), (u+dx-.014, v+dy-.009, peak),
                     (u+dx+.014, v+dy+.009, peak)], m)
            k.sheet([(u+dx-.014, v+dy-.009, peak), (u+dx+.014, v+dy+.009, peak),
                     (u+1.77*dx+.031, v+1.51*dy, peak+.043-.044*abs(j))], m)


def _beans(k, x, y, z, seed):
    """Low companion plants at the foot of the taller crop."""
    for i in range(6):
        a = i*2.4+seed
        u, v = cos(a), sin(a)
        d = .136+.069*sin(seed+i)
        def p(t, s, h):
            return x+d*t*u-s*v, y+d*t*v+s*u, z+h
        k.panel([p(0., 0., -.022), p(.58, -.049, .066), p(1., .018, .087),
                 p(.641, .05, .047)], ('turf', 'leaf', 'sage')[i % 3])


def _vine(k, x, y, z, seed):
    """A squash runner takes over the gap left by a cut stalk."""
    for i in range(8):
        a = 2.4*i+seed
        u, v = cos(a), sin(a)
        reach = .087+i*.023
        m = ('sage', 'leaf', 'turf', 'leaf')[i % 4]
        def p(t, s, h):
            return (x+t*u*reach-v*s, y+t*v*reach+u*s, z+h+.033*sin(a)*t)
        for side in (-1, 1):
            k.sheet([p(0., 0., 0.), p(.64, .074*side, .091), p(.682, 0., .108)], m)
            k.sheet([p(.682, 0., .108), p(.64, .074*side, .091), p(1., 0., .051)], m)
    _fruit(k, x-.026, y-.073, z+.021, .101, .137, 'honey' if seed > 1 else 'sage', .009, 7)
    k.drum((x-.017, y-.073, z+.157), .021, .012, .035, 5, 'leaf')


def _terraces(k):
    """A narrow uphill track cuts through three different stages of harvest."""
    rows = [(-1.212, -.517, .111, .234), (-.443, .354, .179, .032),
            (.447, 1.264, .286, -.162)]
    seed = 0
    for i, (front, back, h, gap) in enumerate(rows):
        for s in (-1, 1):
            left, right = (-1.243, gap-.223) if s < 0 else (gap+.212, 1.249)
            _bed(k, left, right, front, back, h, i*1.44+s)
            for j in range(4):
                t = (j+.5)/4
                u = left+(right-left)*t
                _stone(k, u, front-.016+.026*sin(t*5+s), (right-left)*.253, .151,
                       h+.041+.021*sin(3*j+i), ('stone', 'quarry', 'sill')[(i+j) % 3])
            for j in range(2):
                _stone(k, s*1.26, front+.196+.362*j, .342, .14, h+.049+.024*cos(i-j),
                       'quarry' if (i+j) % 2 else 'stone', 1.504+.047*sin(i+s))
            if i == 2:
                for j in range(3):
                    _stone(k, left+(right-left)*(j+.5)/3, back+.046*sin(j-s),
                           (right-left)*.336, .182, h+.037, 'stone' if j else 'quarry')
            _stone(k, gap+s*.106, front+.077*s, .193, .134, .068+.041*i+.013*s,
                   'sill' if s == 1 else 'quarry', .15*s)
            if not i and s > 0:
                continue
            for rank in range(2):
                count = 3 if right-left > 1. or rank else 2
                for j in range(count):
                    seed += 1
                    a = seed*2.408
                    x = left+(right-left)*((j+.41+.171*rank)/count)+.052*sin(a)
                    y = front+(.245+.305*rank)+.083*cos(a*1.14)
                    if not i and not rank and j == 2:
                        _vine(k, x, y, h, .8)
                        continue
                    height = .472+i*.086+.127*sin(a*.63)+.081*rank
                    edge = abs(x) < .43 and abs(y) < .3
                    if edge:
                        height *= .548
                    _stalk(k, x, y, h-.027, height, a, not edge and bool(i or rank))
                    if seed % 3:
                        _beans(k, x-.047, y-.053, h, a)
    for i in (0, 1, 3, 4):
        x, y = .589+.24*(i % 3), -.993+.258*(i//3)
        for j in (-1, 1):
            k.beam((x, y, .094), (x+.058*j, y+.037, .176+.04*cos(i+j)), .021, .024, 'reed')
    _vine(k, .968, -.894, .115, 1.59)
    _vine(k, -.558, .879, .286, 2.606)
    for i in range(13):
        x = .809+.236*cos(i*2.42)
        y = -.992+.109*sin(i*2.38)
        k.sheet([(x, y, .128), (x+.038, y-.034, .149),
                 (x+.137, y+.039, .175), (x+.122, y+.053, .167)], 'reed')
    _basket(k, .431, -1.206, True)
    for x, y, h in [(-1.287, -.559, .146), (-1.262, .32, .163),
                    (-.637, -1.237, .104), (.889, 1.297, .26), (1.222, .089, .193)]:
        _verge(k, x, y, h, .192)


def _palm(k, x, y, tall):
    """A bending trunk and a crown of jointed, split fronds. The dates hang below."""
    height, size, count = (1.012, .524, 10) if tall else (.682, .387, 8)
    def axis(t):
        return x-.115*t*t, y+.051*t, .186+height*t
    prev = None
    for i in range(7):
        u, v, z = axis(i/6)
        r = .083-.006*i+.012*(i % 2)
        ring = [(u+r*cos(j*tau/6+i*.207), v+r*sin(j*tau/6+i*.207), z) for j in range(6)]
        if prev:
            k.join(prev, ring, 'oak' if i % 2 else 'cut')
        prev = ring
    x0, y0, z0 = axis(1.)
    for j in range(2):
        _fruit(k, x0+.087*j-.043, y0-.043, z0-.131-.063*j, .068, .172, 'honey', .012, 4)
    for i in range(count):
        a = 2.4*i+(1.88 if tall else .416)
        u, v = cos(a), sin(a)
        length = size*(.89+.17*cos(2.7*i))
        arc = size*(.31+.148*cos(i*3.82))
        fall = size*(.688+.243*sin(i*1.68))
        m = ('leaf', 'turf', 'sage', 'leaf')[i % 4]
        def p(t, off, h):
            bend = off*size+.113*t*t*size
            return x0+t*u*length-v*bend, y0+t*v*length+u*bend, z0+h
        spine = [(0., .021, 0.), (.226, .119, .752*arc), (.511, .185, arc),
                 (.78, .127, arc-.288*fall), (.927, .072, arc-.656*fall)]
        for j, ((t, b, h), (r, c, q)) in enumerate(zip(spine, spine[1:])):
            start, end = p(t, 0., h), p(r, 0., q)
            for s in (-1, 1):
                side = p(t+.078, s*b, h-.018)
                tip = p(r+.061, s*c, q-.03)
                k.sheet([start, side, tip, end], m if s == 1 else 'leaf')
                if j in (1, 2):
                    k.sheet([end, tip, p(r+.182, s*c*1.16, q-.096)], m)
        for s in (-1, 1):
            k.sheet([p(.927, 0., arc-.656*fall), p(.988, .072*s, arc-.656*fall-.03),
                     p(1.043, .044*s, arc-.883*fall), p(1.031, 0., arc-fall)], m)


def _water(k):
    """A stone-lined runnel steps down to a pale shallow outfall."""
    beds = [(-1.437, -.098, .061, .154), (-1.342, -.079, .074, .128),
            (-1.274, -.071, .169, .112), (-.947, -.048, .174, .108),
            (-.613, .035, .185, .109), (-.249, .091, .201, .115),
            (.042, .047, .212, .171), (.306, -.034, .226, .132),
            (.598, -.109, .243, .119), (.784, -.105, .246, .103),
            (.856, -.079, .295, .128), (1.085, .038, .303, .105), (1.348, .079, .314, .119)]
    for i, ((y, x, z, w), (v, u, h, b)) in enumerate(zip(beds, beds[1:])):
        for j, mat in enumerate(('copper', 'turquoise', 'copper')):
            a, end = j*2/3-1, (j+1)*2/3-1
            k.panel([(x+a*w, y, z), (x+end*w, y, z), (u+end*b, v, h), (u+a*b, v, h)],
                    mat if i not in (1, 9) or j != 2 else 'porcelain')
        for s in (-1, 1):
            a, c = x+s*w, u+s*b
            if i < 2:
                k.panel([(a, y, .037), (c, v, .037), (c, v, h), (a, y, z)][::s], 'smoke')
                continue
            # Inside, stone touches the water. Outside, the edge breaks and wanders.
            width = .124+.023*sin(i*3.4+s)
            near = [(a, y), (a+width*s, y-.008), (c+width*s, v-.003), (c, v-.005)][::s]
            if i == 6 and s > 0:
                high = [z-.006, z-.048, h-.048, h-.006]
            else:
                high = [z+.036, z+.031+.011*cos(i), h+.038, h+.032][::s]
            top = [(p, q, t) for (p, q), t in zip(near, high)]
            k.join([(p, q, .037) for p, q in near], top, 'lime' if i % 3 else 'sand')
            k.panel(top, ('quarry', 'chalk', 'fossil')[i % 3])
        for j in range(2):
            dx = .046*(2*j-1)+.016*sin(i*1.53+j)
            def glint(f, t):
                return x+(u-x)*f+dx+t, y+(v-y)*f, z+(h-z)*f+.003
            k.panel([glint(.101, -.017), glint(.234, .013), glint(.89-.349*j, .022)],
                    'porcelain' if i % 3 == j or i == 1 else 'smoke')
    for y, x, z, w in (beds[0], beds[-1]):
        pts = [(x-w, y, .037), (x+w, y, .037), (x+w, y, z), (x-w, y, z)]
        k.panel(pts if y < 0 else pts[::-1], 'smoke')
    for s in (-1, 1):
        _stone(k, -.077+s*.226, -1.309, .16, .258, .178, 'lime', -.057*s)
        k.beam((-.074+s*.064, -1.279, .167), (-.084+s*.076, -1.358, .076),
               .034, .021, 'porcelain')
    # A low side lock lets the channel spill across the thirsty right-hand bed.
    branches = [(.151, .176, .226), (.302, .174, .215), (.429, .081, .154),
                (.632, .03, .129), (1.003, .021, .126)]
    for i, ((x, y, h), (u, v, z)) in enumerate(zip(branches, branches[1:])):
        k.panel([(x, y-.062, h), (u, v-.062, z), (u, v+.062, z), (x, y+.062, h)],
                'copper' if i % 2 else 'turquoise')
        for s in (-1, 1):
            k.beam((x, y+s*.077, h+.007), (u, v+s*.077, z+.008),
                   .047, .082, 'oak' if i < 2 else 'sand')
            k.panel([(x, y+s*.061, .037), (u, v+s*.061, .037),
                     (u, v+s*.061, z), (x, y+s*.061, h)][::-s], 'loam')
    for y in (.081, .27):
        k.box((.279, y, .261), (.046, .044, .284), 'tar')
    k.box((.299, .173, .348), (.029, .258, .086), 'cut')
    k.box((.294, .173, .406), (.054, .288, .043), 'oak')


def _head(k, x, y, z, seed):
    """Rounded leaves cup a pale, rolled centre."""
    r = .137+.019*sin(seed)
    for i in range(8):
        a = seed+i*2.4
        u, v = cos(a), sin(a)
        m = ('leaf', 'sage', 'turf', 'leaf', 'sage')[i % 5]
        spread = r*(1.14-.063*i)
        h = .073+.011*i
        def leaf(t, d, up):
            return (x+t*spread*u-v*d, y+t*spread*v+u*d, z+up)
        k.sheet([leaf(.24, 0., 0.), leaf(.85, -.064, h*.61), leaf(1., -.048, h*.974),
                 leaf(.863, .027, h*1.16), leaf(.729, .071, h*.713)], m)
    _fruit(k, x, y, z+.053, r*.563, .126, 'turf' if sin(seed) > 0 else 'sage')


def _trellis(k):
    for x in (.491, .807, 1.129):
        k.beam((x, .85, .182), (x-.041, .725, .814-.091*sin(x*7)), .046, .044, 'cut')
    for h in (.481, .694):
        k.beam((.356, .784, h), (1.234, .749, h+.045), .041, .039, 'oak')
    for i in range(6):
        x = .406+i*.138
        for j in range(3):
            _beans(k, x+.073*cos(j*3.18+i), .729+.057*sin(i), .389+j*.144, i*2.49+j)
        k.beam((x, .778, .219), (x+.075*cos(i), .736, .728), .021, .023, 'leaf')
        _fruit(k, x, .661, .511-.074*sin(i*4.01), .032, .103, 'spice' if i % 3 else 'honey')
        k.dome((x-.014, .694, .612+.139*sin(3.41*i)), .032, .032, 5, 'blossom', rings=2)


def _garden(k):
    """A low vegetable garden under two date palms, no tall foliage in the centre."""
    _water(k)
    _bed(k, -1.232, -.286, -1.208, -.221, .142, .61)
    _bed(k, -1.249, -.319, -.147, 1.209, .206, 2.412)
    _bed(k, .348, 1.243, -1.174, -.102, .146, 3.85)
    _bed(k, .274, 1.242, .122, 1.215, .204, 1.227)
    for s in (-1, 1):
        for j in range(7):
            v = -1.042+j*.345+.022*sin(j*4.1)
            _stone(k, s*(1.264+.031*sin(j*2.736)), v, .351, .136, .185+.023*j,
                   ('lime', 'sand', 'quarry')[j % 3], 1.545+.061*cos(j))
        for j in range(3):
            _stone(k, s*(.521+j*.324)-.041, -1.238+.014*sin(j*2.18),
                   .327, .156, .182+.034*cos(j+1.214), 'lime' if j % 2 else 'sand')
            _stone(k, s*(.51+j*.33), 1.224+.029*cos(j+s), .342, .176, .263+.028*sin(j),
                   'quarry' if j % 2 else 'lime', .162*s)
    _palm(k, -.868, .792, True)
    _palm(k, -.419, .931, False)
    for i in range(9):
        x = -1.086+.304*(i % 3)+.046*sin(i*2.17)
        y = -1.018+.313*(i//3)+.052*cos(i*1.769)
        if i != 5:
            _head(k, x, y, .141, i*2.48)
    for i in range(6):
        _beans(k, -1.057+i%3*.277, .015+.317*(i//3)+.053*cos(i*4.15), .211, i*2.729)
    for x, y, seed in [(.591, -.86, 1.78), (1.063, -.622, .63), (.769, -.426, 2.4),
                       (-.822, .439, .85), (.923, -.943, 1.29), (.537, -.318, .48)]:
        _vine(k, x, y, .15 if y < 0 else .205, seed)
    for i in range(6):
        _beans(k, .41+i%3*.316, .313+.254*(i//3)+.037*cos(i), .219, i*2.117)
        _beans(k, -.986+i%3*.284, .628+.437*(i//3)+.042*sin(i), .212, i*3.364)
    _trellis(k)
    _stone(k, 1.137, -.049, .362, .348, .192, 'quarry')
    _basket(k, 1.152, -.049, False, .147)
    k.pot(.902, -.187, .151, .103, .178, 'clay')
    for x, y, h in [(-1.263, -.77, .165), (-1.206, .529, .243), (-.375, .416, .232),
                    (.985, -1.249, .133), (.446, .988, .221), (-.938, 1.202, .258),
                    (-.517, -1.246, .167), (1.273, -.647, .207), (.163, -.939, .213)]:
        _verge(k, x, y, h, .208)


def build(k, style):
    {'meso_sun': _terraces, 'desert_oasis': _garden}[style](k)
