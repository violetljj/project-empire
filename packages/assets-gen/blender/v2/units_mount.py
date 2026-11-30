"""A long-shanked destrier and a low, compact steppe pony on the same hoof rig."""

from math import cos, sin, tau

from mathutils import Vector

from units_geometry import OPEN, band, joint_tube


def horse_head(brush, z, y, coat, west):
    long = 1.10 if west else .95
    head = []
    for dy, dz, width, depth in ((-.267, .084, .035, .028), (-.245, .101, .054, .039),
                                 (-.213, .124, .058, .045), (-.168, .156, .062, .057),
                                 (-.113, .185, .083, .072), (-.067, .191, .079, .079),
                                 (-.034, .192, .067, .065), (.005, .185, .040, .043)):
        loop = []
        for i in range(12):
            theta = tau * i / 12
            contour = sin(theta)
            loop.append((width * cos(theta), y + dy * long - .24 * depth * contour, z + dz + depth * contour))
        head.append(loop)
    brush.sections(head[2:], coat, (False, True))
    brush.sections(head[:3], "muzzle", (True, False))
    for sign in (-1, 1):
        x = sign * .055
        brush.loft([(x, y - .042, z + .249, .022, .025),
                    (x + sign * .010, y - .028, z + .289, .017, .020),
                    (x + sign * .014, y - .026, z + .318, .003, .007)], coat, 7)
        brush.jewel((sign * .078, y - .118 * long, z + .206), (.010, .012, .010), "ink")
        brush.jewel((sign * .040, y - .247 * long, z + .107), (.013, .009, .007), "ink")
        brush.rod((sign * .065, y - .050 * long, z + .251), (sign * .061, y - .220 * long, z + .113),
                  .007, .006, "belt", 5)
        brush.jewel((sign * .065, y - .214 * long, z + .113), (.008, .012, .012), "fitting")
    brush.sections([[(x * 1.04, yy, zz + .004) for x, yy, zz in section] for section in head[2:4]], "belt", OPEN)
    if west:
        brush.plate([(-.049, y - .080, z + .252), (0, y - .125, z + .266),
                     (.049, y - .080, z + .252), (.039, y - .164, z + .213),
                     (0, y - .219, z + .171), (-.039, y - .164, z + .213)], (0, .010, .011), "steel")


def shaped_neck(body, head, z, y, coat):
    joint_tube(body, "HorseHead", (
        (Vector((0, y + .183, z - .086)), .113, .102, 0),
        (Vector((0, y + .139, z - .035)), .122, .128, .05),
        (Vector((0, y + .109, z + .022)), .110, .119, .16),
        (Vector((0, y + .048, z + .103)), .084, .101, .51),
        (Vector((0, y - .010, z + .163)), .069, .080, .84),
        (Vector((0, y - .058, z + .196)), .057, .063, 1),
    ), coat, sides=12)
    joint_tube(body, "HorseHead", (
        (Vector((0, y + .163, z + .045)), .018, .023, .10),
        (Vector((0, y + .149, z + .110)), .034, .039, .19),
        (Vector((0, y + .099, z + .169)), .038, .039, .42),
        (Vector((0, y + .040, z + .221)), .034, .037, .69),
        (Vector((0, y - .026, z + .255)), .029, .030, .93),
        (Vector((0, y - .064, z + .260)), .016, .022, 1),
    ), "mane", sides=8)
    head.plate([(-.031, y - .048, z + .263), (0, y - .097, z + .253),
                (.033, y - .060, z + .260), (.018, y - .125, z + .222),
                (-.009, y - .144, z + .213), (-.024, y - .107, z + .233)], (0, .005, .009), "mane")


def hooves(mesh, height, length, coat, west):
    knee_z = height * .53
    for side, suffix in ((-1, "R"), (1, "L")):
        x = side * (.120 if west else .127)
        for fore, station in ((True, "Front"), (False, "Hind")):
            y = (-.190 if fore else .221) * length
            knee_y = y + (-.026 if fore else .089)
            fetlock_y = y + (.010 if fore else .041)
            joint = f"{station}.{suffix}"
            mesh.bone(joint, (x, y, height), "Withers")
            mesh.bone(f"{joint}.lower", (x, knee_y, knee_z), joint)
            upper, lower = mesh.brush(joint), mesh.brush(f"{joint}.lower")
            # Broad shoulder or gaskin, tight carpus/hock, slim cannon and then the slight fetlock bulge.
            joint_tube(upper, f"{joint}.lower", (
                (Vector((x - side * .016, y + (.014 if fore else .009), height + .052)), .075, .082 if fore else .094, 0),
                (Vector((x + side * .010, y + (.026 if fore else -.066), height * .85)), .060, .066, 0),
                (Vector((x, y + (.007 if fore else .026), height * .70)), .043, .047, .09),
                (Vector((x, knee_y, knee_z + .023)), .032, .034, .23),
                (Vector((x, knee_y, knee_z)), .031, .034, .56),
                (Vector((x, knee_y * .78 + fetlock_y * .22, knee_z - .041)), .025, .024, .95),
                (Vector((x, fetlock_y + .008, .105)), .024, .026, 1),
                (Vector((x, fetlock_y + .003, .072)), .033, .033, 1),
                (Vector((x, fetlock_y - .012, .048)), .032, .033, 1),
            ), coat)
            # The toe is forward of the short, narrow heel. The hoof wall tapers uphill to the coronet.
            toe = .047 if fore else .040
            hoof = [(-.033, -.046), (-.018, -.058), (.011, -.060), (.034, -.049), (.041, -.024),
                    (.036, .004), (.018, .022), (-.016, .023), (-.036, .008)]
            lower.sections([[(x + side * u * scale, fetlock_y - toe + v * scale + back,
                              z + (max(0, v) * .12 if z > .01 else 0))
                             for u, v in hoof] for z, scale, back in (
                                 (0, .93, 0), (.010, 1, .003), (.028, .88, .005), (.052, .71, .018),
                             )], "hooves")


def tack(body, z, west, head_y):
    top = z + .173
    body.loft([(0, .009, top - .049, .159, .176), (0, .013, top - .016, .163, .153),
               (0, .017, top + .026, .117, .125)], "belt", 9, (False, True))
    body.loft([(0, -.103, top + .016, .115, .031), (0, -.110, top + .056, .094, .021)], "hide", 8, OPEN)
    for sign in (-1, 1):
        x = sign * (.180 if west else .171)
        span = .230 if west else .190
        drape = [(x * .79, -span, z + .082), (x * .83, -.101, z + .152),
                 (x * .83, .086, z + .154), (x * .72, span, z + .075),
                 (x * .94, span - .026, z - .041), (x, .075, z - .080),
                 (x * .97, -.080, z - .075), (x * .94, -span + .032, z - .045)]
        body.plate(drape, (.014, 0, 0), "smoke" if west else "wool")
        body.plate([p for p in drape[4:]] + [(a, b, c - .018) for a, b, c in reversed(drape[4:])],
                   (.016, 0, 0), "fitting" if west else "oxide")
        body.rod((x * .8, .002, top), (x + sign * .014, -.016, z - .078), .015, .012, "hide", 5)
        body.plate([(x + sign * .015, -.013, z - .079), (x + sign * .069, -.013, z - .079),
                    (x + sign * .070, -.013, z - .122), (x + sign * .009, -.013, z - .125)],
                   (0, .022, 0), "steel")
        length = 1.10 if west else .95
        joint_tube(body, "HorseHead", (
            (Vector((sign * .084, -.094, z + .264)), .0075, .0060, 0),
            (Vector((sign * .135, -.159, z + .205)), .0075, .0051, .20),
            (Vector((sign * .111, -.231, z + .128)), .0075, .0050, .44),
            (Vector((sign * .093, head_y - .138 * length, z + .143)), .0066, .0050, .76),
            (Vector((sign * .066, head_y - .211 * length, z + .194)), .0065, .0053, 1),
        ), "hide", sides=6)
        if not west:
            body.loft([(x, .134, z - .087, .043, .054), (x, .139, z - .034, .056, .068),
                       (x, .145, z + .046, .052, .065), (x, .141, z + .067, .042, .054)], "hide", 8)
            body.plate([(x * .87, .074, z + .015), (x * 1.30, .075, z + .014),
                        (x * 1.27, .180, z + .060), (x * .83, .182, z + .061)], (0, 0, .010), "belt")
        else:
            # Overlapping breast collar and buckle follow the upper front leg.
            band(body, [(sign * .075, -.328, z + .084), (sign * .111, -.280, z + .061),
                        (sign * .151, -.212, z + .103), (sign * .144, -.146, z + .174)], .023, "hide")
            body.jewel((sign * .151, -.212, z + .101), (.009, .018, .016), "fitting")


def mount(mesh, style):
    west = style == "west_europe"
    z = .534 if west else .412
    scale = 1.07 if west else .96
    head_y = -.304 * scale
    coat = "dapple" if west else "bay"
    mesh.bone("Withers", (0, -.015, z), "Root")
    mesh.bone("HorseHead", (0, -.238 * scale, z + .148), "Withers")
    mesh.bone("Tail", (0, .319 * scale, z + .067), "Withers")
    body, head, tail = (mesh.brush(name) for name in ("Withers", "HorseHead", "Tail"))
    rings = []
    barrel = .98 if west else 1.08
    for y, rise, w, h in ((-.361, .016, .065, .084), (-.312, .018, .105, .120),
                          (-.219, .023, .137, .147), (-.091, .012, .155, .151),
                          (.022, .006, .160, .146), (.123, .025, .139, .116),
                          (.205, .017, .149, .137), (.286, .013, .134, .120),
                          (.339, .012, .090, .087), (.372, .010, .040, .042)):
        rings.append([(barrel * w * cos(a) * (1 + .07 * max(0, -sin(a))),
                       y * scale, z + rise + h * sin(a) + max(0, y - .02) * max(0, -sin(a)) * .117)
                      for a in (tau * i / 14 for i in range(14))])
    body.sections(rings, coat)
    shaped_neck(body, head, z + .081, head_y, coat)
    horse_head(head, z + .081, head_y, coat, west)
    tail.loft([(0, .470 * scale, z - .278, .014, .020), (0, .474 * scale, z - .191, .035, .044),
               (0, .425 * scale, z - .041, .041, .047), (0, .361 * scale, z + .043, .034, .043),
               (0, .311 * scale, z + .067, .029, .035)], "mane", 8)
    for sign in (-1, 1):
        band(body, [(sign * .075, -.392, z + .105), (sign * .142, -.250, z + .063),
                    (sign * .148, -.125, z + .188), (sign * .121, -.077, z + .229)], .013, "belt")
    hooves(mesh, z - .013, scale, coat, west)
    tack(body, z, west, head_y)
    return z - .083
