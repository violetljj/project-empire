"""Cut the two Xuanyao ward boundaries into complete construction bays.

The game can lift a bay onto a bank or leave one out at a street. Nothing
spans a joint: a brace, its tie, and its stones all move with the same panel.
"""
from math import sin

from building_fittings import banner
from mesh import UV_SURFACE, mesh, plain, profile_z
from task271_east_forms import EARTH, STONE, WOOD, block, lacquer, stick
from task271_east_joinery import post
from task271_east_roofs import clay, cover, tile_surface


def _sweep(name, start, stop, surface, seated=False):
    """Keep both reveals at alley ends. Skip buried lengths of the sole."""
    n = len(start)
    faces = [tuple(reversed(range(n))), tuple(range(n, n*2))]
    faces.extend((i, (i+1) % n, n+(i+1) % n, n+i) for i in range(int(seated), n))
    return mesh(name, start + stop, faces, surface)


class _Bay:
    def __init__(self, x, y, span, along):
        self.x, self.y = x, y
        self.half = span * .5
        self.axial = along == "x"

    def at(self, u, v, z):
        if self.axial:
            return self.x + u, self.y + v, z
        return self.x - v, self.y + u, z

    def lift(self, left, right, base, depth, height, fall, surface, nick):
        # A chipped upper arris catches the sun along just one edge of a
        # lift. The sides retreat as the mould rises. The open end is
        # still dressed when the adjoining stretch is cut.
        fall = max(-.44*height, min(.44*height, fall))
        nick = min(nick, .38*height)
        outline = (
            (left, 0.), (right, 0.),
            (right-.004, height - nick - max(0., fall)),
            (right-1.36*nick, height - max(0., fall)),
            (left+nick, height + min(0., fall)),
            (left+.002, height - .72*nick + min(0., fall)),
        )

        def side(sign):
            return [self.at(u, sign*(depth*.5 - .045*h), base+h) for u, h in outline]

        _sweep("Battered wall lift" if surface == EARTH else "Split bedstone",
               side(-1), side(1), surface, seated=base == 0.)

    def sill(self, phase, courses):
        q = -self.half + .002
        for i in range(courses):
            p = q
            q = (self.half - .002 if i == courses-1 else
                 self.half * (2*(i+1)/courses-1) + .077*sin(phase+i))
            self.lift(p+.002, q-.002, 0., .355, .173, .012*sin(phase-2*i),
                      STONE, .026+.009*sin(i*5+phase))

    def coping(self, work, h):
        # A shedding roof, not a painted top face. The cap-and-pan normal
        # follows the fall on BOTH axes of the enclosure. Use the gate's
        # own fired tile stock and therefore no additional material slot.
        section = [(-.179, h-.034), (.179, h-.034), (.179, h+.004),
                   (.135, h+.008), (0., h+.091), (-.135, h+.008), (-.179, h+.004)]
        left, right = -self.half+.001, self.half-.001
        obj = _sweep("Pan tiles on lime bed", [self.at(left, v, z) for v, z in section],
                     [self.at(right, v, z) for v, z in section], tile_surface(work, lapped=True))
        uv = obj.data.uv_layers[UV_SURFACE]
        for face in obj.data.polygons:
            normal = face.normal.y if self.axial else -face.normal.x
            if abs(normal) < .15:
                continue
            for j in face.loop_indices:
                c = obj.data.vertices[obj.data.loops[j].vertex_index].co
                u, v = ((c.x, c.y - self.y) if self.axial else (c.y, self.x - c.x))
                uv.data[j].uv = (u/.61, (v*(1 if normal > 0 else -1) - .44*(c.z-h))/.81)
        # Half-round ridge with a dark lower lip, contained within the bay.
        crown = [(-.049, h+.061), (.049, h+.061), (.046, h+.103),
                 (.022, h+.127), (-.022, h+.127), (-.046, h+.103)]
        _sweep("Hogsback ridge", [self.at(left, v, z) for v, z in crown],
               [self.at(right, v, z) for v, z in crown], clay())

    def tie(self, u, z, width, depth):
        p = self.at(u, 0., z)
        size = (width, depth) if self.axial else (depth, width)
        block("Cut end of the shutter tie", p, (*size, width*.76), WOOD)


def finished(work, x, y, span, height, axis):
    wall = _Bay(x, y, span, axis)
    phase = x*.91 - y*1.34
    wall.sill(phase, 2 if sin(phase) < .32 else 3)
    # The stone and wall head are separate from the exposed earth. The
    # two shallow rebates in each bay are the ends of timber shutter ties.
    w = wall.half - .004
    wall.lift(-w, w, .158, .316, height-.173, .002, EARTH, .019)
    for u in (-.61*w, .61*w):
        # The finished wall trims the old timber flush. Keep just the two
        # ends, raked with the batter, not a solid beam lost in the earth.
        for side in (-1, 1):
            ring = []
            for du, dz in ((-.029, -.022), (.029, -.022), (.029, .022), (-.029, .022)):
                z = height-.243+dz
                ring.append(wall.at(u+du, side*(.162-.045*(z-.158)), z))
            mesh("Trimmed shutter tie", ring, [(0,1,2,3) if side < 0 else (3,2,1,0)], WOOD)
    wall.coping(work, height)


def unfinished(x, y, span, height, axis, i, count):
    wall = _Bay(x, y, span, axis)
    phase = x*2.403 + y*1.73
    wall.sill(phase, 2)
    # Never repeat a perfectly flat top over a series of unfinished bays.
    # The first lift is intact; the second retreats towards the broken end.
    w = wall.half - .006
    h = height * (.89 + .113*sin(phase))
    lower = .58 * h
    wall.lift(-w, w, .157, .307, lower, .013*sin(phase+.27), EARTH, .018)
    left = -w + (.147 if i == 0 else .009)
    right = w - (.20 if i == count-1 else .011)
    fall = .029*sin(phase) + (-.049 if i == 0 else .046 if i == count-1 else 0.)
    wall.lift(left, right, .147 + lower, .284, h - lower + .019, fall, EARTH, .039)
    if height > .21:
        wall.tie(w*.39*sin(phase+1.43), .141 + lower, .046, .329)
    if i in (0, count-1):
        # Survey stakes are beside the exposed step, not through the fill.
        stake(*wall.at(-w+.069 if i == 0 else w-.093, .022, .157+lower),
              .263 + .074*sin(phase))
    elif sin(phase) < -.24:
        # Crumbs struck from the top after removing the wooden form.
        for j in range(2):
            u = .144 * sin(phase) + j*.126
            wall.lift(u, u + .09 + .028*j, .132+h-abs(fall)*.41,
                      .106 - .031*j, .063-.017*j, .008, EARTH, .017)


def stake(x, y, z, h):
    # The old boundary is still legible before any combination is complete.
    # The binding and the red gauge on planed wood read at normal camera height.
    top = z + h
    block("Setting-out picket", (x, y, z+h*.5), (.077, .068, h), WOOD)
    block("Red height gauge", (x, y, top-.084), (.082, .073, .066), lacquer())
    block("Hemp tie at the gauge", (x, y, top-.109), (.089, .079, .015), STONE)


def trace(x, y, index):
    # Scattered wall indications used to look like one detached rectangular
    # beam. Seat a pegged shutter in the freshly split stone sole instead.
    b = _Bay(x, y, .84, "x")
    seam = -.074 + .112*index
    for a, c in [(-.413, seam-.004), (seam+.004, .411)]:
        b.lift(a, c, 0., .195, .129, .021*sin(a*5.8), STONE, .031)
    pivot = .225 if index != 1 else -.238
    stake(x+pivot, y+.031, .088, .417 + index*.045)
    stick("Timber raking prop", (x-.91*pivot, y-.052, .112),
          (x+pivot, y-.039, .349), .064, .042)
    block("Edge of the starter shutter", (x, y-.069, .171), (.766, .049, .099), WOOD)


def _cap(x, y, z, width, depth):
    """Projecting tile cap at the reveal of a wall or gate."""
    a, b = width/2, depth/2
    ring = [(x+u*a, y+v*b, z) for u, v in
            ((-.79, -1), (.79, -1), (1, -.75), (1, .75),
             (.79, 1), (-.79, 1), (-1, .75), (-1, -.75))]
    upper = [(x+(xx-x)*.75, y+(yy-y)*.73, h+.083) for xx, yy, h in ring]
    _sweep("Fired cornice on the pier", ring, upper, clay())


def pier(x, y, w, d, height):
    bed = _Bay(x, y, w, "x")
    bed.lift(-w/2, w/2, 0., d, .237, .003, STONE, .028)
    bed.lift(-.466*w, .466*w, .213, d-.024, height-.26, -.008, EARTH, .032)
    block("Lime bed below corner tile", (x, y, height-.065),
          (w-.046, d-.043, .082), STONE)
    _cap(x, y, height-.031, w, d)


def _lintel(x, y, sign):
    # The load path should remain readable under the turned-up eave.
    block("Dark seat of the brackets", (x, y, 1.732), (.249, .223, .095), WOOD)
    for side in (-1, 1):
        stick("Wing of the painted bracket", (x+.033*side, y, 1.713),
              (x+.265*side, y, 1.875), .073, .108, lacquer())
    block("Projected bearing below eave", (x, y+sign*.166, 1.87),
          (.142, .513, .104), WOOD)


def _braid(point, steps, w, h):
    """Two continuous U-shaped bindings, mitred across the cut tails."""
    ink = plain("Indigo lining of the silk", (.017, .036, .064), .88)
    floss = plain("Woven gilt thread", (.726, .436, .129), .75)

    def edge(inset, offset):
        u, v = inset/w, inset/h
        # Interpolate the end strips. The intermediate corners are the
        # actual cloth samples, shared by the turned bottom and both falls.
        def end(right, at):
            a, b = (1., 1.-1./steps) if right else (0., 1./steps)
            return tuple(p + (q-p)*u*steps for p, q in
                         zip(point(a, at, offset), point(b, at, offset)))
        return [end(False, .995), end(False, v),
                *(point(i/steps, v, offset) for i in range(1, steps)),
                end(True, v), end(True, .995)]

    for side in (-1, 1):
        for outer, inner, raise_by, dye in ((.001, .042, .003, ink),
                                            (.013, .031, .005, floss)):
            run = edge(outer, side*raise_by)
            n = len(run)
            run += edge(inner, side*raise_by)
            faces = [(i, i+1, i+1+n, i+n) for i in range(n-1)]
            if side > 0:
                faces = [f[::-1] for f in faces]
            mesh("Silk binding following both tails", run, faces, dye, smooth=True)


def _hanging(work, x, y, top, width, height):
    # Lash to the crossbar, never put an independent pole through the cloth.
    banner("east_asia", work, (x, y, top), width, height, support=WOOD, edging=_braid)
    for sign in (-1, 1):
        xx = x + sign*.537*width
        block("Wound end of silk hanging", (xx, y, top+.021),
              (.037, .046, .067), lacquer())


def gateway(work, y):
    # The gatehouse is one whole bay. A projecting tile at the reveal
    # conceals the cut of the first detachable wall panel on either side.
    inset = .427
    for sign in (-1, 1):
        x = sign*1.035
        for side in (-1, 1):
            yy = y + inset*side
            post(x, yy, 0, 1.825, .114, lacquer())
            _lintel(x, yy, side)
        pier(sign*1.397, y-.252, .54, .994, 1.245)
        # Keep the hanging IN FRONT of the cheeks, including its deepest
        # fold; the roof beam reaches its crossbar without a freestanding pole.
        block("Under-bracket for the pennant", (x, y-.802, 1.861),
              (.087, .173, .112), lacquer())
        _hanging(work, x, y-.864, 1.797, .391, .763)

    for side in (-1, 1):
        block("Tied gate beam", (0, y+side*inset, 1.848),
              (2.708, .171, .164), lacquer())
        block("Eaves on the projecting bearing", (0, y+side*.674, 1.94),
              (2.749, .117, .097), WOOD)
    block("Soffit over gate passage", (0, y, 1.976), (2.753, 1.367, .062), WOOD)
    cover("Gatehouse below the swallow tails", work, 0, y, 3.10, 1.72,
          1.97, .68, hip=.47, up=.25, crown=.245, lapped=True)

    # Shallow, worn crown instead of a floating stair. No paving outside
    # this bay: the settlement supplies the softer dust at either approach.
    for row, h in enumerate((.071, .097, .113, .094, .068)):
        stones = _Bay(0., y-.712+row*.352, 1.715, "x")
        joint = (-.209 if row % 2 else .172) + .118*sin(2.24*row)
        for lo, hi in ((-.855, joint-.005), (joint+.005, .855)):
            stones.lift(lo, hi, 0., .349, h, .007*sin(8*hi+row), STONE, .017)


def _earthen_steps(ox, y):
    """Strike the east end, leaving plant marks and lapped construction joints."""
    claybed = _Bay(ox, y, 3.38, "x")
    for i, courses in enumerate((3, 4, 2, 1)):
        a = (i-2)*.841
        cut = .387+.091*sin(i*3)
        for left, right in ((a, a+cut), (a+cut+.006, a+.835)):
            claybed.lift(left, right, 0., 1.541, .222, .011, STONE, .037)
        for j in range(courses):
            depth = 1.438-.107*j
            open_end = j == courses-1
            lo = a + (.023*j if i == 0 else .034*sin(4.41*j))
            hi = a+.841 - (.081 if open_end and i > 0 else -.027*sin(4.41*j))
            # On the work platform the rammer and its planks need a level
            # seat. Chip the exposed arris rather than stretching an unlit
            # block underneath the boards.
            fall = .009 if i == 2 else .072*sin(i+j) if open_end else .011
            nib = .077 if open_end and i in (1, 3) else .048 if open_end else .022
            claybed.lift(lo, hi, .206+.354*j, depth, .371, fall, EARTH, nib)
            if i > 1:
                claybed.tie((lo+hi)/2, .421+.354*j, .063, depth+.037)
    # A handful of spoils beside the ladder, not three squared-off
    # steps. Keep the upper work surface clear for the rammer.
    for i, (a, b, width, high) in enumerate((
            (.986, .151, .134, .079), (1.146, .178, .088, .055),
            (1.209, .079, .061, .037), (.884, -.143, .064, .052))):
        chip = _Bay(ox+a, y+b, width, "x")
        chip.lift(-width/2, width/2, .556, width*1.16, high, .024*sin(i*4.53),
                  EARTH, .027)


def _ladder(x, y):
    def rail(side, f):
        return (x+side*.205-.356*f, y-.954+.187*f, .024+1.12*f)
    for sign in (-1, 1):
        stick("Stile of the leaning ladder", rail(sign, 0.), rail(sign, 1.), .058, .061)
    for i in range(5):
        f = .135+.182*i
        stick("Mortised rung", rail(-1.046, f), rail(1.046, f), .054, .049)


def mould(work, ox, y):
    _earthen_steps(ox, y)
    twine = plain("Coir lashings", (.445, .298, .16), .97)
    for side in (-1, 1):
        for level in range(4):
            edge = .732 - .014*level
            block("Shutter plank", (ox-.84, y+side*edge, .347+.278*level),
                  (1.664-.021*(level % 3), .084, .267), WOOD)
        for i, dx in enumerate((-1.483, -.886, -.296)):
            x, yy = ox+dx, y+side*.812
            flies = side < 0 and i != 1
            h = 2.509 if flies else 1.489+.069*sin(3*i+side)
            block("Peg against the shutter boards", (x, yy, h/2), (.092, .104, h), WOOD)
            for z in (.513, 1.212):
                block("Square timber lashing", (x, yy, z), (.125, .133, .062), twine)
            if flies:
                block("Lacquered staff head", (x, yy, h-.069), (.11, .116, .073), lacquer())
        stick("Raking shore at end of mould", (ox+.167, y+side*.934, .057),
              (ox-.309, y+side*.856, 1.182), .079, .088)
    for dx in (-1.483, -.296):
        block("Tie rod through shutter", (ox+dx, y, 1.214), (.06, 1.794, .065), WOOD)
    _hanging(work, ox-.883, y-.873, 2.413, .907, .628)
    _ladder(ox+1.122, y)

    # Planks and a two-handled rammer waiting on the lower course.
    for i in range(3):
        block("Removable working planks", (ox+.441, y+.201*i-.169, .946+.003*i),
              (.806-.032*i, .187, .067), WOOD)
    x, yy = ox+.51, y+.095
    profile_z("Foot of the earth rammer",
              [(.092, .976), (.112, .996), (.103, 1.168), (.063, 1.206)],
              WOOD, center=(x, yy), sides=10, cap=True)
    profile_z("Bound head of the rammer",
              [(.116, 1.015), (.115, 1.046), (.103, 1.05)],
              twine, center=(x, yy), sides=10, cap=False)
    block("Handle of rammer", (x, yy, 1.416), (.052, .056, .461), WOOD)
    stick("Cross grip on rammer", (x-.174, yy-.061, 1.598),
          (x+.174, yy+.061, 1.598), .058, .054, lacquer())
