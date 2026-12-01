"""Tailored work clothes, leather kit, and a visibly sharpened hand axe."""

from math import cos, sin, tau

from mathutils import Vector

from unit_mesh import UnitMesh

from villagers.body import GAME_SCALE, SCALE, fit, fit_lower_tunic, shell


GRIP = Vector((-.468, -.005, .942))
AXE_LENGTH = .35


def hem_cloth(profiles, steps, steppe, material, *, split):
    points, faces, tags = [], [], []
    for row, (z, rx, ry) in enumerate(profiles):
        for column in range(steps):
            theta = tau * column / steps
            flare = 1 - row / len(profiles)
            radial = (.013 * cos(theta * 7 - .22 * row) + .009 * sin(theta * 3 - .23 * row)) * flare
            rise = (.034 * abs(sin(theta)) ** 4 + .009 * cos(theta * 3)) * flare
            if steppe:
                rise += (.048 * abs(sin(theta)) - .021 * cos(theta)) * flare
            points.append(((rx + radial) * sin(theta), .018 - (ry + radial) * cos(theta), z + rise))
            if row == len(profiles) - 1 or (split and row == 0 and column in (3, 4, 11, 12)):
                continue
            a, b = row * steps + column, row * steps + (column + 1) % steps
            faces.append((a, b, b + steps, a + steps))
            tags.append("steppe_binding" if row == 0 and steppe and split else material)
    rim = len(points)
    points.extend((x * .965, .018 + (y - .018) * .957, z + .016) for x, y, z in points[:steps])
    for i in range(steps):
        j = (i + 1) % steps
        faces.append((i, rim + i, rim + j, j))
        tags.append("lining")
    return points, faces, tags


def tunic_panels(body, steppe, tunic):
    outer = ((.495,.290,.184),(.524,.295,.186),(.635,.283,.180),(.777,.266,.172),
             (.935,.236,.160),(1.025,.209,.155),(1.1,.186,.144))
    inner = ((.418,.270,.172),(.466,.278,.175),(.565,.274,.173))
    result = []
    for name, profiles, segments, tag, split in (
        ("Split outer work tunic", outer, 16, tunic, True),
        ("Longer woven lining", inner, 12, "lining", False),
    ):
        points, faces, tags = hem_cloth(profiles, segments, steppe, tag, split=split)
        posed = fit_lower_tunic(body, points)
        result.append((shell(name, posed, faces, body=body, lower=True), tags, "skirt", None))
    return result


def apron(body, steppe):
    columns = 8
    levels = ((.476,.167,-.200),(.507,.172,-.200),(.645,.166,-.188),
              (.802,.145,-.175),(.960,.121,-.162),(1.075,.107,-.152))
    if steppe:
        levels = tuple((z + .077*(1-i/5), w*.81, y) for i, (z,w,y) in enumerate(levels))
    points, faces, tags = [], [], []
    for row, (z, width, depth) in enumerate(levels):
        for i in range(columns):
            u = i / (columns - 1)
            s = 2*u - 1
            folds = (.009 + .013*(row/5)**2)*sin(tau*(3*u - row*.042)) + .005*cos(u*tau*5)
            offset = (.071+.019*(1-row/5)) if steppe else .008*(1-row/5)
            points.append((width*s+offset, depth + .033*s*s + folds, z + .013*sin(u*tau*.72)*(1-row*.09)))
            if row < len(levels) - 1 and i < columns - 1:
                a = row*columns+i
                faces.append((a,a+1,a+columns+1,a+columns))
                tags.append("linen_edge" if row == 0 else "apron")
    posed = fit_lower_tunic(body, points)
    for vertex in posed:
        vertex.y -= .013
    return shell("Gathered work apron",posed,faces,body=body,lower=True), tags, "apron", None


def tools_and_belt(steppe):
    base = UnitMesh("Villager work kit")
    belt = base.brush("Pelvis")
    belt.loft([(0,.017,1.041,.195,.158),(0,.017,1.060,.201,.162),
               (0,.017,1.108,.186,.157)], "belt", 16, (False,False))
    centre = -.050 if steppe else 0
    belt.plate([(centre-.033,-.154,1.043),(centre+.033,-.154,1.043),
                (centre+.033,-.154,1.102),(centre-.033,-.154,1.102)], (0,-.013,0), "fitting")
    belt.plate([(centre-.022,-.168,1.056),(centre+.023,-.168,1.056),
                (centre+.023,-.168,1.088),(centre-.022,-.168,1.088)], (0,-.003,0), "hide")

    move = .027 if steppe else 0
    belt.loft([(.157+move,-.077,.823,.043,.037),(.164+move,-.079,.847,.069,.049),
               (.168+move,-.078,.936,.069,.048),(.161+move,-.069,.980,.053,.039)],"hide",9)
    belt.plate([(.108+move,-.119,.978),(.211+move,-.116,.973),(.222+move,-.123,.941),
                (.169+move,-.134,.917),(.117+move,-.129,.945)],(0,-.012,0),"belt")
    for x in (.139,.190):
        belt.rod((x+move,-.100,1.095),(x+move,-.109,.969),.011,.010,"belt",5)
    belt.jewel((.166+move,-.143,.937),(.011,.005,.011),"fitting")

    hand = base.brush("WorkTool")
    direction = Vector((-.18,-.23,.957)).normalized()
    span = AXE_LENGTH / (SCALE * GAME_SCALE)
    heel, crown = GRIP - .54*span*direction, GRIP + .46*span*direction
    hand.rod(heel, GRIP + direction*.043, .020, .016, "ash", 8, (True,False))
    hand.rod(GRIP + direction*.043, crown, .016, .0125, "ash", 8, (False,True))
    hand.rod(GRIP-direction*.063, GRIP+direction*.074, .024, .023, "hide", 7)

    throw = Vector((-.74,-.67,.011)).normalized()
    across = direction.cross(throw).normalized()
    bit = ((-.070,.016),(-.013,.038),(.104,.063),(.147,.042),
           (.176,-.027),(.160,-.078),(.102,-.084),(-.048,-.034))
    silhouette = [crown + throw*reach+direction*rise for reach,rise in bit]
    hand.plate(silhouette,across*.031,"steel")
    # The bright bevel turns off the thick cheek and into the narrow cutting edge.
    blade = silhouette[2:7]
    inner = [point-throw*(.042 if 0<i<4 else .022) for i,point in enumerate(blade)]
    for sign in (-1,1):
        edge = [point+across*sign*.008 for point in blade]
        shoulder = [point+across*sign*.018 for point in inner]
        hand.solid(edge+shoulder,[(i,i+1,i+6,i+5) for i in range(4)],"edge")
    return base


def fitted_kit(steppe):
    kit = tools_and_belt(steppe)
    obj = shell("Leather belt, working purse and steel axe", [fit(p) for p in kit.vertices], kit.faces)
    for name, ids in kit.groups.items():
        obj.vertex_groups.new(name=name).add(ids, 1., "REPLACE")
    return obj, kit.face_materials, "gear", None
