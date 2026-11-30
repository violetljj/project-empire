"""Light and heavy human figures for the Blackwood vertical slice."""

from math import cos, sin, tau

from mathutils import Vector

from hero_figures import face
from units_anatomy import grasp, leather_boot, ribcage, worker_face


OPEN = (False, False)
REGIONS = ("Surcoat", "ShieldFace", "SquadFlag")
DECAL = "HeraldryDecals"


def band(brush, path, width, material):
    """A leather or cloth band draped across a posed part."""
    rows = [(x - width / 2, y, z) for x, y, z in path]
    rows += [(x + width / 2, y, z) for x, y, z in path]
    n = len(path)
    brush.solid(rows, [(i, i + 1, n + i + 1, n + i) for i in range(n - 1)], material)


def joint_tube(brush, child, sections, material, *, sides=10):
    """Shape a continuous garment or leg and blend only the rings around the joint."""
    result = []
    mesh = brush.mesh
    offset = len(mesh.vertices)
    for i, (center, width, depth, weight) in enumerate(sections):
        before = sections[max(0, i - 1)][0]
        after = sections[min(len(sections) - 1, i + 1)][0]
        direction = (after - before).normalized()
        across = Vector((1, 0, 0))
        across = (across - direction * across.dot(direction)).normalized()
        front = direction.cross(across).normalized()
        angles = ((j + .5) * tau / sides for j in range(sides))
        result.append([center + across * cos(theta) * width + front * sin(theta) * depth for theta in angles])
        if weight:
            for j in range(sides):
                mesh.blended[offset + i * sides + j] = child, weight
    brush.sections(result, material, OPEN)


def torso(chest, style, role, heavy, mounted):
    fabric = "oat" if role == "villager" else "mail" if heavy and style == "west_europe" else "smoke"
    ribcage(chest, heavy, mounted, fabric)
    # The hem flares and gathers against the belt. Mounted panels clear the saddle.
    hem = .257 if mounted else .209 if role == "villager" else .236
    rows = []
    hems = ((hem, .147, .100, .012), (hem + .020, .145, .102, .009),
            (hem + .056, .125, .096, .006), (.344, .103, .081, .002))
    edge = 14 if mounted else 18
    for z, rx, ry, fold in hems:
        phase = .30 + 8 * (z - hem)
        rows.append([((rx + fold * cos(5 * a + phase)) * cos(a),
                      .013 + (ry + fold * cos(5 * a + phase)) * sin(a), z + fold * sin(7 * a))
                     for a in (tau * i / edge for i in range(edge))])
    chest.sections(rows, fabric, OPEN)
    chest.loft([(0, .012, .329, .108, .085), (0, .008, .341, .112, .088),
                (0, .011, .358, .109, .084)], "belt", 10, OPEN)
    chest.loft([(0, .014, .496, .079, .069), (0, .008, .523, .071, .065),
                (0, .005, .546, .056, .053), (0, .001, .569, .044, .047)],
               "mail" if heavy and style == "west_europe" else "wool", 12)
    chest.plate([(-.023, -.085, .330), (.022, -.085, .330),
                 (.022, -.085, .359), (-.023, -.085, .359)], (0, .014, 0), "fitting")
    if style == "steppe_nomad":
        # The padded crossover rides above the body fabric and remains visible above the tabard.
        band(chest, [(-.061, -.054, .558), (-.056, -.069, .533), (-.020, -.088, .495),
                     (.045, -.100, .436), (.095, -.070, .366)], .029, "oxide")
        band(chest, [( .049, -.062, .555), (.042, -.067, .533), (.017, -.093, .496)], .018, "cuff")
        if heavy:
            for sign in (-1, 1):
                for i in range(3):
                    z = .366 + i * .040
                    chest.plate([(sign * .11, -.075, z), (sign * .148, -.031, z + .006),
                                 (sign * .147, -.035, z + .039), (sign * .11, -.078, z + .034)],
                                (sign * .012, .005, 0), "lamella")
    if role == "villager":
        chest.loft([(0, .078, .304, .047, .037), (0, .105, .333, .081, .060),
                    (0, .100, .432, .079, .055), (0, .090, .468, .065, .047)], "hide", 8)
        chest.loft([(0, .105, .426, .082, .053), (0, .101, .448, .074, .053)], "cuff", 8, OPEN)
        for sign in (-1, 1):
            band(chest, [(sign * .050, -.048, .501), (sign * .075, -.076, .437),
                         (sign * .081, -.063, .371)], .013, "hide")
    else:
        band(chest, [(-.106, .047, .494), (-.055, .096, .456),
                     (.018, .106, .404), (.073, .074, .351)], .023, "belt")
    if style == "west_europe" and role in ("villager", "archer"):
        chest.loft([(0, .010, .489, .132, .093), (0, .012, .511, .108, .076),
                    (0, .010, .536, .075, .065), (0, .010, .554, .063, .058)],
                   "fern" if role == "archer" else "wool", 12, OPEN)


def wool_hood(head, role):
    # A shaped opening frames the brow and cheeks. The raised back covers the whole skull.
    opening = [(-.045, -.071, .541), (-.066, -.093, .563), (-.075, -.098, .604),
               (-.067, -.096, .638), (-.034, -.086, .656), (0, -.079, .662),
               (.034, -.086, .656), (.067, -.096, .638), (.075, -.098, .604),
               (.066, -.093, .563), (.045, -.071, .541), (0, -.065, .532)]
    rows = [opening]
    for y, z, w, h in ((-.074, .602, 1.19, 1.21), (-.027, .615, 1.33, 1.46),
                        (.047, .627, 1.25, 1.35), (.095, .631, .94, 1.10),
                        (.137 if role == "archer" else .122, .658, .38, .44)):
        rows.append([(x * w, y, z + (zz - .602) * h) for x, _, zz in opening])
    head.sections(rows, "fern" if role == "archer" else "wool", (False, True))
    head.sections([opening, [(x * 1.035, y + .004, .602 + (z - .602) * 1.05) for x, y, z in opening]],
                  "moss" if role == "archer" else "cuff", OPEN)


def headgear(head, style, role, heavy):
    west = style == "west_europe"
    closed = west and role in ("knight", "shield_swordsman")
    if not closed:
        first = len(head.mesh.vertices)
        if role == "villager":
            worker_face(head, style, older=not west)
        else:
            face(head, False)
        if style == "west_europe":
            for vertex in head.mesh.vertices[first:]:
                z = vertex.z - head.offset.z
                if z > .644:
                    vertex.z = head.offset.z + .644 + (z - .644) * .35
                    vertex.y = vertex.y * .84 + .012
    if west and role in ("villager", "archer"):
        wool_hood(head, role)
        if role == "archer":
            head.plate([(-.085, .043, .602), (-.098, .074, .489), (0, .132, .451),
                        (.098, .074, .489), (.085, .043, .602)], (0, .012, 0), "fern")
        return
    if closed:
        head.loft([(0, .003, .533, .060, .059), (0, .004, .554, .073, .069), (0, .001, .577, .090, .085),
                   (0, .001, .668, .097, .092), (0, .010, .709, .085, .079),
                   (0, .016, .722, .045, .044)], "steel", 12)
        head.plate([(-.066, -.071, .626), (-.032, -.093, .626), (.032, -.093, .626),
                    (.066, -.071, .626), (.066, -.071, .643), (.032, -.093, .643),
                    (-.032, -.093, .643), (-.066, -.071, .643)], (0, .004, 0), "ink")
        if role == "knight":
            head.loft([(0, .028, .706, .027, .026), (0, .034, .751, .031, .034),
                       (0, .073, .786, .024, .035), (0, .116, .757, .008, .015)], "oat", 7)
        return
    if west:
        head.loft([(0, .004, .620, .091, .084), (0, .004, .627, .142, .124),
                   (0, .004, .637, .145, .125), (0, .009, .653, .091, .086),
                   (0, .015, .700, .079, .076), (0, .020, .722, .048, .049)], "steel", 12)
        head.loft([(0, .005, .641, .095, .089), (0, .006, .653, .091, .087)], "fitting", 12, OPEN)
        return
    if role == "villager":
        head.loft([(0, .010, .627, .088, .082), (0, .011, .642, .114, .105),
                   (0, .014, .659, .117, .109), (0, .015, .673, .103, .097),
                   (0, .018, .691, .092, .083), (0, .028, .731, .072, .067),
                   (0, .037, .770, .043, .047), (0, .041, .786, .018, .022)], "wool", 14)
        head.loft([(0, .013, .638, .108, .099), (0, .016, .652, .119, .110),
                   (0, .016, .664, .118, .108), (0, .015, .678, .106, .098)], "hide", 14, OPEN)
        return
    cap = "steel"
    head.loft([(0, .007, .628, .091, .089), (0, .006, .650, .102, .090),
               (0, .016, .693, .090, .077), (0, .028, .733, .054, .057),
               (0, .037, .746, .028, .032)], cap, 12)
    head.loft([(0, .006, .627, .096, .092), (0, .008, .653, .104, .095)], "hide", 12, OPEN)
    for side in (-1, 1):
        head.plate([(side * .081, -.038, .654), (side * .106, .011, .653),
                    (side * .094, .052, .606), (side * .086, .011, .572),
                    (side * .082, -.031, .583)], (side * .015, 0, 0), "wool" if not heavy else "lamella")


def arms(mesh, height, role, style, heavy):
    bow = role in ("archer", "steppe_mangudai")
    mounted = height > 0
    grips = {}
    for sign, side in ((-1, "R"), (1, "L")):
        shoulder = Vector((sign * (.140 if heavy else .128), .012, .478))
        elbow = Vector((sign * (.173 if heavy else .164), -.030, .379))
        palm = Vector((sign * .181, -.119, .409))
        if role == "villager":
            palm = Vector((-.177, -.113, .319) if side == "R" else (.172, -.054, .291))
        if bow:
            palm = Vector((.183, -.212, .430) if side == "L" else (.067, -.148, .438))
            if side == "R":
                elbow = Vector((-.127, -.072, .413))
        grips[side] = palm
        mesh.bone(f"Arm.{side}", shoulder + Vector((0, 0, height)), "Chest")
        mesh.bone(f"Fore.{side}", elbow + Vector((0, 0, height)), f"Arm.{side}")
        upper, fore = (mesh.brush(f"{joint}.{side}", height) for joint in ("Arm", "Fore"))
        shell = "mail" if heavy and style == "west_europe" else "smoke" if heavy else "oat"
        sleeve = (
            (shoulder.lerp(elbow, -.12), .040, .038, 0),
            (shoulder.lerp(elbow, .090) + Vector((sign * .007, .002, 0)), .049, .044, 0),
            (shoulder.lerp(elbow, .25) + Vector((sign * .007, .002, 0)), .053 if heavy else .050, .044, 0),
            (shoulder.lerp(elbow, .48) + Vector((sign * .005, -.004, 0)), .048, .041, .02),
            (shoulder.lerp(elbow, .69), .040, .034, .11),
            (shoulder.lerp(elbow, .88), .035, .030, .32),
            (elbow, .035, .031, .57),
            (elbow.lerp(palm, .14), .034, .030, .72),
            (elbow.lerp(palm, .31), .035, .030, .96),
            (elbow.lerp(palm, .57), .029, .027, 1),
            (elbow.lerp(palm, .82), .023, .022, 1),
            (elbow.lerp(palm, .95), .019, .018, 1),
        )
        if mounted:
            sleeve = tuple(sleeve[i] for i in (0, 2, 4, 6, 8, 9, 11))
        joint_tube(upper, f"Fore.{side}", sleeve, shell, sides=9 if mounted else 14)
        glove = "hide" if heavy else "tan"
        grasp(fore, palm, sign, glove, role == "villager" and side == "L", not mounted)
        fore.rod(palm.lerp(elbow, .13), palm.lerp(elbow, .34), .025, .035,
                 "steel" if heavy and style == "west_europe" else "belt", 8, OPEN)
        if heavy:
            x = shoulder.x - sign * .009
            if style == "west_europe":
                upper.loft([(x + sign * .018, .005, .430, .035, .053),
                            (x + sign * .014, .004, .457, .046, .059),
                            (x - sign * .006, .009, .494, .052, .064),
                            (x - sign * .023, .011, .514, .038, .053)], "steel", 9)
                upper.loft([(x + sign * .019, .005, .441, .036, .054),
                            (x + sign * .014, .006, .451, .045, .061)], "fitting", 9, OPEN)
            else:
                for tier in range(3):
                    z0 = .440 + tier * .022
                    upper.plate([(x - sign * .030, -.052, z0 + .005), (x + sign * .056, -.033, z0),
                                 (x + sign * .063, .032, z0 + .011), (x - sign * .023, .060, z0 + .019),
                                 (x - sign * .035, .005, z0 + .029)], (0, 0, .012), "lamella")
    return grips


def legs(mesh, height, mounted, heavy, parent, style):
    for sign, side in ((-1, "R"), (1, "L")):
        x, k, f = (sign * n for n in ((.114, .181, .189) if mounted else (.069, .075, .079)))
        knee_y = -.088 if mounted else -.033 if side == "L" else -.018
        foot_y = -.004 if mounted else -.028 if side == "L" else .006
        mesh.bone(f"Thigh.{side}", (x, .018, .277 + height), parent)
        mesh.bone(f"Shin.{side}", (k, knee_y, .143 + height), f"Thigh.{side}")
        thigh, boot = (mesh.brush(f"{joint}.{side}", height) for joint in ("Thigh", "Shin"))
        femur = (
            (Vector((x, .018, .296)), .054, .054, 0),
            (Vector((.87 * x + .13 * k, .016, .278)), .063, .060, 0),
            (Vector((.72 * x + .28 * k, .007, .249)), .061, .056, 0),
            (Vector((.53 * x + .47 * k, -.004, .222)), .055, .049, .01),
            (Vector((.31 * x + .69 * k, -.013, .194)), .046, .043, .11),
            (Vector((.10 * x + .90 * k, knee_y, .171)), .044, .037, .26),
            (Vector((k, knee_y, .154)), .040, .033, .50),
            (Vector((k, knee_y, .143)), .040, .032, .66),
            (Vector((k, knee_y + .005, .132)), .037, .032, .89),
            (Vector((k, knee_y + .008, .121)), .036, .030, 1),
        )
        if mounted:
            femur = tuple(femur[i] for i in (0, 1, 3, 5, 7, 9))
        joint_tube(thigh, f"Shin.{side}", femur, "smoke", sides=10 if mounted else 14)
        leather_boot(boot, f, foot_y, k, knee_y, sign, mounted)
        boot.loft([(k, knee_y, .135, .042, .040), (k, knee_y, .147, .045, .045)], "belt", 10, OPEN)
        if heavy and style == "west_europe":
            rows = []
            for z, width, front in ((.064, .024, -.041), (.087, .031, -.049),
                                    (.113, .037, -.054), (.138, .035, -.055), (.149, .029, -.052)):
                rows.extend((k + width * u, knee_y + front * (1 - .22 * abs(u)), z) for u in (-1, -.50, 0, .50, 1))
            panels = [(i * 5 + j, i * 5 + j + 1, (i + 1) * 5 + j + 1, (i + 1) * 5 + j)
                      for i in range(4) for j in range(4)]
            boot.solid(rows, panels, "steel")
        elif heavy:
            boot.loft([(k, knee_y + .006, .092, .038, .041), (k, knee_y + .002, .104, .041, .043)], "oxide", 10, OPEN)


def worker_wrap(mesh, style):
    # Two weighted lower panels keep the knees free while giving the shop wear a long coat outline.
    chest = mesh.brush("Chest")
    west = style == "west_europe"
    low = .101 if west else .137
    profiles = ((low, .170, .108, .48), (low + .014, .169, .108, .49),
                (.202, .158, .102, .36), (.263, .128, .092, .17), (.339, .112, .088, 0))
    width = 12
    panels = [(width * i + j, width * i + j + 1, width * (i + 1) + j + 1, width * (i + 1) + j)
              for i in range(len(profiles) - 1) for j in range(width - 1)]
    for side, joint in ((1, "Thigh.L"), (-1, "Thigh.R")):
        vertices = []
        start = len(mesh.vertices)
        for row, (z, rx, ry, weight) in enumerate(profiles):
            for j in range(width):
                a = (j / (width - 1) - .5) * (3.03 if west else 2.74)
                crease = cos(7 * a + .45 * row) * .009 * (1 - row / len(profiles))
                hem = (cos(8 * a) * .006 + max(0, abs(a) - 1.1) * (.017 if west else .074)) if row < 2 else 0
                vertices.append((side * (rx + crease) * cos(a), .012 + (ry + crease) * sin(a), z + hem))
                if weight:
                    mesh.blended[start + row * width + j] = joint, weight
        chest.solid(vertices, panels if side > 0 else [face[::-1] for face in panels], "oat" if west else "wool")
        first = len(mesh.vertices)
        trim = [(x * 1.012, (y - .012) * 1.016 + .012, z + .002) for x, y, z in vertices[:width * 2]]
        chest.solid(trim, panels[:width - 1], "cuff" if west else "hide")
        for i in range(len(trim)):
            mesh.blended[first + i] = joint, .48


def human(mesh, style, role, height):
    mounted = height > 0
    heavy = role in ("shield_swordsman", "knight", "steppe_mangudai")
    parent = "Withers" if mounted else "Root"
    mesh.bone("Chest", (0, .007, .302 + height), parent)
    mesh.bone("Head", (0, .004, .526 + height), "Chest")
    torso(mesh.brush("Chest", height), style, role, heavy, mounted)
    headgear(mesh.brush("Head", height), style, role, heavy)
    legs(mesh, height, mounted, heavy, parent, style)
    if role == "villager":
        worker_wrap(mesh, style)
    return arms(mesh, height, role, style, heavy)


def keep_human_proportions(mesh, first_vertex, bones_before, seat, grips):
    """Lengthen the standing legs and compress the head while preserving every rig contact."""
    mounted = seat > 0
    local_head = mesh.bones["Head"][0] - Vector((0, 0, seat))
    head_ids = set(mesh.groups["Head"])

    def fit(point, head=False):
        x, y, z = point
        z -= seat
        if head:
            x *= .83
            y = local_head.y + .87 * (y - local_head.y)
            z = local_head.z + .78 * (z - local_head.z)
        if mounted:
            z = .292 + (z - .292) * (1.07 if z <= .292 else 1.14)
        else:
            z = 1.20 * z if z <= .292 else 1.20 * .292 + 1.07 * (z - .292)
        return Vector((x, y, z + seat))

    for i in range(first_vertex, len(mesh.vertices)):
        mesh.vertices[i] = fit(mesh.vertices[i], i in head_ids)
    for name, (point, parent) in mesh.bones.items():
        if name not in bones_before:
            mesh.bones[name] = fit(point, name == "Head"), parent
    return {side: fit(palm + Vector((0, 0, seat))) - Vector((0, 0, seat)) for side, palm in grips.items()}
