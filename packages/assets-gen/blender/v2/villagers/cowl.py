"""Loose linen and felt with a faced opening and a weighted, turned shoulder hem."""

from math import cos, pi, sin, tau


def hood(steppe):
    # Lower bands settle into the cowl. Higher bands pass behind each ear and
    # leave the forehead, eyes, and chin clear in three-quarter views.
    profiles = (
        (1.610, .118, .101, .116, .42),
        (1.636, .107, .114, .102, .82),
        (1.671, .105, .134, .088, .97),
        (1.723, .119, .148, .095, .98),
        (1.777, .129, .156, .112, .89),
        (1.827, .118, .154, .115, .74),
        (1.874, .099, .143, .107, .49),
        (1.908, .062, .102, .082, .25),
    )
    segments = 12
    count = segments + 1
    points = []
    for row, (z, width, front, back, opening) in enumerate(profiles):
        for column in range(count):
            angle = opening + (tau - 2 * opening) * column / segments
            s, c = sin(angle), cos(angle)
            back_bunching = .011 * max(0, -c) ** 3 * (.36 + .64 * sin(pi * row / len(profiles)))
            drape = .0051 * sin(3 * angle + .42 * row) + .0027 * cos(5 * angle - .26 * row) + back_bunching
            x = (width + drape) * s
            y = .017 - ((front if c >= 0 else back) + drape) * c
            rise = .006 * sin(angle + .76) * sin(pi * row / len(profiles))
            if steppe:
                x *= .98
                y += .019 * row / len(profiles) - .004 * s
                rise += .025 * (row / len(profiles)) ** 2
            points.append((x, y, z + rise))

    faces, tags, uvs = [], [], []

    def add(face, tag, uv):
        faces.append(face)
        tags.append(tag)
        uvs.append(uv)

    for row in range(len(profiles) - 1):
        v0, v1 = (.23 + .66 * r / (len(profiles) - 1) for r in (row, row + 1))
        for column in range(segments):
            a = row * count + column
            u0, u1 = (c / segments for c in (column, column + 1))
            add((a, a + 1, a + count + 1, a + count), 'felt' if steppe else 'hood',
                ((u0, v0), (u1, v0), (u1, v1), (u0, v1)))

    crown = len(points)
    points.append((.002, .054 if steppe else .043, 1.942 if steppe else 1.926))
    last = crown - count
    for column in range(segments):
        u0, u1 = (c / segments for c in (column, column + 1))
        add((last + column, last + column + 1, crown), 'felt' if steppe else 'hood',
            ((u0, .89), (u1, .89), ((u0 + u1) / 2, .96)))
    add((last + segments, last, crown), 'felt' if steppe else 'hood', ((.04, .96), (.09, .96), (.062, .995)))

    # A raised 13–17 mm bias binding and its inner return frame the face.
    opening = [r * count for r in range(len(profiles))]
    opening += [r * count + segments for r in reversed(range(len(profiles)))]
    rim = len(points)
    for index in opening:
        x, y, z = points[index]
        points.append((x * .950, y - .006, z - .005 * (z > 1.82)))
    facing = len(points)
    for index in opening:
        x, y, z = points[index]
        points.append((x * .890, y + .009, z - .011 * (z > 1.82)))
    for j, (a, b) in enumerate(zip(opening, opening[1:])):
        u0, u1 = (j / (len(opening) - 1), (j + 1) / (len(opening) - 1))
        add((a, b, rim + j + 1, rim + j), 'linen_edge', ((u0, .17), (u1, .17), (u1, .145), (u0, .145)))
        add((rim + j, rim + j + 1, facing + j + 1, facing + j), 'hood_lining',
            ((u0, .145), (u1, .145), (u1, .10), (u0, .10)))

    turn = len(points)
    points.extend((x * .953, .017 + (y - .017) * .945, z + .007) for x, y, z in points[:count])
    for column in range(segments):
        u0, u1 = (column / segments, (column + 1) / segments)
        add((column + 1, column, turn + column, turn + column + 1), 'linen_edge',
            ((u1, .071), (u0, .071), (u0, .035), (u1, .035)))
    return points, faces, tags, uvs


# Half-circumference values from sternum, across the shoulder, to the spine.
# The two folds have a rounded crest and a recess between them.
WRAP = (
    ((1.609, 1.608, 1.611, 1.615, 1.621, 1.625, 1.623, 1.620, 1.615, 1.613, 1.612),
     (.085, .086, .090, .093, .101, .112, .126, .131, .120, .106, .104)),
    ((1.575, 1.576, 1.581, 1.590, 1.602, 1.610, 1.608, 1.602, 1.596, 1.589, 1.585),
     (.122, .123, .128, .137, .147, .162, .176, .177, .156, .139, .131)),
    ((1.550, 1.554, 1.562, 1.576, 1.588, 1.594, 1.589, 1.578, 1.565, 1.558, 1.554),
     (.117, .123, .131, .143, .157, .181, .183, .182, .153, .136, .129)),
    ((1.517, 1.519, 1.531, 1.543, 1.559, 1.569, 1.557, 1.543, 1.534, 1.525, 1.519),
     (.150, .155, .168, .180, .206, .240, .234, .201, .171, .151, .147)),
    ((1.475, 1.482, 1.494, 1.511, 1.532, 1.548, 1.536, 1.510, 1.481, 1.466, 1.455),
     (.160, .163, .171, .185, .235, .258, .248, .210, .176, .150, .140)),
    ((1.447, 1.450, 1.459, 1.480, 1.500, 1.521, 1.514, 1.484, 1.455, 1.437, 1.426),
     (.178, .181, .186, .202, .246, .280, .267, .225, .184, .155, .147)),
    ((1.374, 1.381, 1.393, 1.422, 1.460, 1.488, 1.481, 1.440, 1.403, 1.375, 1.361),
     (.188, .190, .195, .212, .250, .295, .281, .229, .183, .156, .140)),
)


def shoulder_cloth(steppe):
    count = 18
    points = []
    for row, (heights, radii) in enumerate(WRAP):
        for column in range(count):
            sector = min(column, count - column) * 20 / count
            left = int(sector)
            fraction = sector - left
            right = min(left + 1, 10)
            angle = tau * column / count
            s, c = sin(angle), cos(angle)
            # The wool crosses the right clavicle, then settles into softer
            # vertical folds across both breasts and over the shoulder blades.
            shoulder = abs(s) ** 3
            skew = (.014, .016, .018, .015, .009, .005, .003)[row] * s * (1 - .71 * shoulder)
            clearance = (.003, .006, .015, .009, .013, .009, .011)[row] * shoulder
            fold = (.002, .005, .004, .006, .004, .006, .007)[row]
            ripple = fold * (.65 * cos(4 * angle + .53 * row) + .35 * cos(7 * angle - .39 * row))
            fabric_roll = max(c, 0) ** 2 + .42 * max(-c, 0) ** 3
            roll_depth = (0, .015, -.006, .017, -.004, 0, 0)[row] * fabric_roll
            roll_lift = (0, .001, .005, .003, .010, 0, 0)[row] * fabric_roll
            hanging_fold = (0, 0, 0, 0, .005, .007, .009)[row] * (.5 + .5 * cos(3 * angle + .73)) * (1 - shoulder)
            radius = radii[left] + (radii[right] - radii[left]) * fraction + ripple + roll_depth + hanging_fold
            fray = (.004 * cos(5 * angle + .8) + .005 * cos(9 * angle - .3)) if row == 6 else 0
            crossover = .032*s*(row/6)**2 if steppe else 0
            z = heights[left] + (heights[right] - heights[left]) * fraction + skew + clearance + roll_lift + fray + crossover
            x, y = radius * s, .015 - radius * c
            points.append((x, y, z))

    faces, tags, uvs = [], [], []

    def add(face, uv, tag):
        faces.append(face)
        tags.append(tag)
        uvs.append(uv)

    def ownership_edge(column):
        return abs(sin(tau * (column + .5) / count)) > (.27 if steppe else .34)

    chart = (.970, .856, .741, .611, .474, .303, .105)
    for row, (v0, v1) in enumerate(zip(chart, chart[1:])):
        for column in range(count):
            a, b = row * count + column, row * count + (column + 1) % count
            u0 = ((column + count // 2) % count) / count
            u1 = u0 + 1 / count
            shoulder_cap = abs(sin(tau * (column + .5) / count)) > .63
            dyed = (row == 5 and ownership_edge(column)) or (row == 4 and shoulder_cap)
            tag = 'team' if dyed else 'felt' if steppe else 'hood'
            add((a, a + count, b + count, b), ((u0, v0), (u0, v1), (u1, v1), (u1, v0)), tag)

    last = len(points) - count
    points.extend((x * .957, .015 + (y - .015) * .947, z + .010) for x, y, z in points[last:])
    for column in range(count):
        a, b = last + column, last + (column + 1) % count
        u0 = ((column + count // 2) % count) / count
        u1 = u0 + 1 / count
        tag = 'team' if ownership_edge(column) else 'linen_edge'
        add((a, a + count, b + count, b), ((u0, chart[-1]), (u0, .045), (u1, .045), (u1, chart[-1])), tag)

    collar = len(points)
    points.extend((x * .925, .015 + (y - .015) * .92, z - .006) for x, y, z in points[:count])
    for a in range(count):
        b = (a + 1) % count
        u0 = ((a + count // 2) % count) / count
        u1 = u0 + 1 / count
        add((a, b, collar + b, collar + a), ((u0, chart[0]), (u1, chart[0]), (u1, 1), (u0, 1)), 'linen_edge')

    return points, faces, tags, uvs
