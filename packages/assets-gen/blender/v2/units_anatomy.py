"""Sculpted human volumes shared by the light and heavy Blackwood rigs."""

from math import cos, sin, tau

from mathutils import Vector


OPEN = (False, False)


def ribcage(brush, heavy, mounted, pigment):
    # Pelvic crest, waist, bottom of rib cage, pectoral mass, clavicles and trapezius.
    rows = ((.230, .104, .068, .012), (.258, .116, .087, .018),
            (.288, .109, .086, .028), (.324, .094, .067, .021),
            (.352, .094, .070, .011), (.383, .107, .083, .007),
            (.416, .123, .089, .008), (.451, .137, .094, .013),
            (.470, .142, .087, .014), (.488, .131, .077, .013),
            (.510, .104, .067, .012), (.531, .061, .063, .010))
    if mounted:
        # The saddle and surcoat already establish these lower rider profiles.
        rows = tuple(rows[i] for i in (1, 2, 3, 4, 6, 7, 8, 10, 11))
    n = 12 if mounted else 18
    bulk = 1.075 if heavy else 1.0
    rings = []
    for z, width, depth, spine in rows:
        ring = []
        for i in range(n):
            a = tau * i / n
            x, y = cos(a), sin(a)
            # A rounder back and an upper side slope build the shoulder without a box edge.
            back = 1 + .11 * max(0, y)
            fall = .017 * x ** 2 if z >= .470 else -.009 * x ** 2 if z <= .288 else 0
            cushion = 1 + .048 * cos(2 * a + .14) * min(1, abs(z - .325) / .091)
            ring.append((width * x * bulk * cushion, spine + depth * y * back, z - fall))
        rings.append(ring)
    brush.sections(rings, pigment)


def worker_face(brush, style, older):
    # Cheek and mandible widen separately. The forehead and back taper into the cap.
    west = style == "west_europe"
    skin = "tan"
    shapes = ((.529, .034, -.058, .022), (.542, .049, -.075, .038),
              (.553, .065, -.078, .051), (.572, .073, -.082, .065),
              (.590, .083, -.084, .074), (.607, .084, -.078, .078),
              (.627, .085, -.083, .072), (.646, .081, -.078, .072),
              (.660, .074, -.059, .066), (.677, .058, -.041, .049),
              (.686, .031, -.023, .037))
    rings = []
    for z, width, front, rear in shapes:
        # Proxy plain low-poly eye-socket topology rather than a spherical face.
        half = [(0, front, z), (.27 * width, front - .002, z), (.51 * width, front + .002, z),
                (.74 * width, front + .011, z), (.92 * width, front + .028, z),
                (width, -.001, z), (.88 * width, rear * .57, z),
                (.56 * width, rear * .89, z), (0, rear, z)]
        if not west:
            half = [(x * (1.04 if .55 < z < .607 else 1), y + .005 * (x / width), zz) for x, y, zz in half]
        rings.append(half + [(-x, y, zz) for x, y, zz in reversed(half[1:-1])])
    brush.sections(rings, skin)
    # Nasal bridge and compressed nostril base are low-volume additions to the cheek.
    nose = [(-.011, -.079, .624), (.010, -.079, .624), (-.015, -.093, .604),
            (.015, -.094, .604), (-.023, -.085, .578), (.022, -.085, .578),
            (-.012, -.105, .580), (.013, -.106, .580), (0, -.118 if west else -.109, .587),
            (0, -.096, .574)]
    brush.solid(nose, [(0, 1, 3, 2), (0, 2, 4), (3, 1, 5), (2, 3, 8), (2, 8, 6),
                       (8, 3, 7), (2, 6, 4), (8, 7, 9, 6), (6, 9, 4), (7, 5, 9), (7, 3, 5)], "cheek")
    for sign in (-1, 1):
        def eye(x, depth, z):
            return (sign * x, -.087 + .29 * (x - .022) + depth, z)
        brush.solid([eye(.019, 0, .607), eye(.028, -.003, .614), eye(.045, -.004, .616),
                     eye(.063, .002, .611), eye(.049, 0, .602), eye(.031, -.001, .602)],
                    [(0, 1, 2, 3, 4, 5)], "ink")
        brush.solid([eye(.024, -.004, .606), eye(.036, -.004, .610), eye(.054, -.004, .607),
                     eye(.044, -.005, .603), eye(.032, -.004, .603)], [(0, 1, 2, 3, 4)], "eye")
        brush.jewel(eye(.042, -.007, .607), (.006, .0025, .006), "iris")
        brow = [eye(.016, 0, .617), eye(.029, -.004, .625), eye(.054, -.002, .625), eye(.068, .004, .617),
                eye(.048, -.004, .618), eye(.025, -.003, .616)]
        brush.plate(brow, (0, .003, .002), "salt" if older and west else "beard")
        x = sign * .073
        brush.loft([(x, .001, .558, .009, .012), (x, .000, .574, .014, .018),
                    (x, .002, .597, .008, .010)], "blush", 7, OPEN)
    lips = [(-.031, -.081, .559), (-.013, -.087, .563), (0, -.090, .561), (.015, -.088, .563),
            (.030, -.082, .559), (.014, -.089, .554), (0, -.091, .552), (-.018, -.086, .554)]
    brush.solid(lips, [(0, 1, 2, 7), (2, 3, 4, 5, 6, 7)], "lip")
    if older:
        for sign in (-1, 1):
            brush.solid([(sign * .004, -.095, .573), (sign * .015, -.094, .573),
                         (sign * .029, -.089, .566), (sign * .041, -.082, .559),
                         (sign * .022, -.089, .562), (sign * .006, -.096, .568)],
                        [(0, 1, 2, 5), (2, 3, 4, 5)], "salt" if west else "beard")


def contour_tube(brush, rings, pigment, sides, caps=(True, True)):
    """Place round cross sections normal to a small bent centerline."""
    points = []
    for i, (center, width) in enumerate(rings):
        line = (rings[min(len(rings) - 1, i + 1)][0] - rings[max(i - 1, 0)][0]).normalized()
        axis = line.cross(Vector((0, 0, 1))).normalized()
        cross = line.cross(axis)
        points.append([center + width * (cos(tau * j / sides) * axis + sin(tau * j / sides) * cross)
                       for j in range(sides)])
    brush.sections(points, pigment, caps)


def grasp(brush, center, sign, coat, open_hand, detailed):
    x, y, z = center
    sides = 10 if detailed else 8
    brush.loft([(x, y + .007, z - .023, .015, .014), (x + sign * .002, y + .006, z - .013, .021, .018),
                (x + sign * .003, y + .005, z, .025, .019), (x + sign * .003, y + .004, z + .012, .025, .017),
                (x + sign * .001, y + .002, z + .022, .018, .013)], coat, sides)
    fingers = 4 if detailed else 3
    for i in range(fingers):
        at = z + .015 - i * (.010 if detailed else .013)
        spacing = .0082 - .00055 * i
        bend = ((.018, .003, 0), (.027, -.009, -.006), (.022, -.020, -.013),
                (.009, -.017, -.016)) if not open_hand else (
                    (.017, .003, 0), (.024, -.004, -.011), (.026, -.013, -.021), (.021, -.018, -.024))
        contour_tube(brush, [(Vector((x + sign * dx, y + dy, at + dz)), spacing * amount)
                            for (dx, dy, dz), amount in zip(bend, (1, .92, .79, .62), strict=True)],
                     coat, 6 if detailed else 4, (False, True))
    thumb = [(-.013, .012, .012, .010), (-.022, .000, .007, .008),
             (-.017, -.013, -.004, .0065), (-.010, -.012, -.012, .005)]
    contour_tube(brush, [(Vector((x + sign * dx, y + dy, z + dz)), width) for dx, dy, dz, width in thumb],
                 coat, 7 if detailed else 5, (False, True))


def leather_boot(brush, toe_x, foot_y, knee_x, knee_y, sign, mounted):
    # Left/right sole shapes have a wider metatarsal line and a rounded heel.
    outline = ((-.028, -.051), (-.011, -.065), (.011, -.066), (.029, -.054), (.041, -.036),
               (.039, -.018), (.034, .004), (.030, .025), (.020, .037), (.005, .041),
               (-.014, .039), (-.029, .027), (-.033, .008), (-.035, -.015), (-.035, -.038))
    if mounted:
        outline = outline[::2]
    center = foot_y - .028

    def contour(z, sx, sy, toward_ankle=0):
        return [(toe_x + sign * x * sx + (knee_x - toe_x) * toward_ankle,
                 center + y * sy + toward_ankle * .027, z + .003 * max(0, -y / .065) * (z > 0))
                for x, y in outline]

    brush.sections([contour(0, .92, .95), contour(.008, 1, 1), contour(.013, 1.01, .99)], "belt")
    brush.sections([contour(.012, 1, 1), contour(.021, .98, .98),
                    contour(.031, .92, .89, .21), contour(.046, .83, .72, .67),
                    contour(.056, .75, .68, .94)], "hide", OPEN)
    cuff = [(.047, .99, .036, .033), (.059, .96, .035, .033), (.073, .88, .032, .032),
            (.091, .75, .033, .031), (.110, .52, .035, .034), (.128, .21, .040, .036),
            (.144, 0, .043, .042), (.151, 0, .045, .042)]
    if mounted:
        cuff = [cuff[i] for i in (0, 2, 4, 6, 7)]
    brush.loft([(knee_x + (toe_x - knee_x) * t, knee_y + (foot_y - knee_y) * t, z, w, d) for z, t, w, d in cuff],
               "hide", 9 if mounted else 14, (False, True))
