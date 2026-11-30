"""Role-specific silhouettes, heraldry decals, and separate player-color surfaces."""

from math import cos, sin, sqrt, tau

from mathutils import Vector

from units_geometry import DECAL, OPEN, REGIONS


def sticker(brush, points, *, reverse=False):
    """Register an explicit UV quad in the same bone as its cloth or shield."""
    mesh = brush.mesh
    start = len(mesh.vertices)
    brush.solid(points, [(0, 1, 2, 3)], DECAL)
    uv = ((1, 0), (0, 0), (0, 1), (1, 1)) if reverse else ((0, 0), (1, 0), (1, 1), (0, 1))
    mesh.decal_uv.update({start + i: value for i, value in enumerate(uv)})


def tabard(chest, role, style):
    worker = role == "villager"
    steppe = style == "steppe_nomad"
    bottom = .251 if steppe or worker else .189 if role != "knight" else .247
    heavy = role in ("shield_swordsman", "knight", "steppe_mangudai")
    extra = .013 if heavy else 0
    profiles = ((bottom, .154, .118), (bottom + .022, .151, .117), (.298, .139, .105),
                (.329, .122, .096), (.346, .114, .093), (.380, .124 + extra, .102),
                (.413, .138 + extra, .111), (.457, .157 + extra, .116),
                (.485, .148 + extra, .108), (.510, .114 + extra, .083))

    def drape(x, z, side, rx, depth):
        arc = sqrt(max(.012, 1 - (x / rx) ** 2))
        swing = max(0., (.325 - z) / .136)
        ripple = swing * (.006 * cos(63 * x + 14 * z) + .004 * cos(112 * x - 33 * z))
        return .011 + side * (depth * arc + ripple) + .002 * cos(71 * x + 22 * z)

    def depth_at(x, z, side):
        for (z0, w0, d0), (z1, w1, d1) in zip(profiles[:-1], profiles[1:], strict=True):
            if z <= z1:
                t = (z - z0) / (z1 - z0)
                return drape(x, z, side, w0 + (w1 - w0) * t, d0 + (d1 - d0) * t)
        raise ValueError("A decal lies above the tabard")

    cols = 13
    faces = [(cols * row + i, cols * row + i + 1, cols * (row + 1) + i + 1, cols * (row + 1) + i)
             for row in range(len(profiles) - 1) for i in range(cols - 1)]
    for side in (-1, 1):
        front = []
        for row, (z, width, depth) in enumerate(profiles):
            for i in range(cols):
                angle = (i / (cols - 1) - .5) * (2.17 if row < len(profiles)-1 else 2.39)
                x = width * sin(angle)
                hem = .026 if steppe else .014
                cut = (hem * cos(2.3 * angle) ** 6 + .007 * sin(4*angle)) if row < 2 else 0
                front.append((x, drape(x, z, side, width, depth), z + cut))
        chest.solid(front, faces if side < 0 else [f[::-1] for f in faces], REGIONS[0])
        if side > 0 and worker:
            continue
        size = 6
        overlay, coords = [], []
        for j in range(size):
            z = .370 + .114 * j / (size - 1)
            for i in range(size):
                s = i / (size - 1)
                x = .162 * (s - .5)
                overlay.append((x, depth_at(x, z, side) + .0045 * side, z))
                coords.append((s if side < 0 else 1 - s, j / (size - 1)))
        decal_faces = [(size * j + i, size * j + i + 1, size * (j + 1) + i + 1, size * (j + 1) + i)
                       for j in range(size - 1) for i in range(size - 1)]
        offset = len(chest.mesh.vertices)
        chest.solid(overlay, decal_faces if side < 0 else [f[::-1] for f in decal_faces], DECAL)
        chest.mesh.decal_uv.update({offset + i: uv for i, uv in enumerate(coords)})
    for side in (-1, 1):
        chest.sections([[(side*x,y,z) for x,z in ends] for y,ends in (
            (-.069,((.066,.510),(.107,.508),(.106,.517),(.066,.521))),
            (-.022,((.064,.525),(.111,.522),(.109,.532),(.063,.534))),
            (.032,((.066,.532),(.105,.526),(.103,.537),(.065,.541))),
            (.080,((.071,.519),(.096,.515),(.094,.525),(.070,.528))),
        )], REGIONS[0], OPEN)
        if not worker:
            for z in (.359,.381):
                x=side*(.112+extra*.5)
                chest.rod((x,-.038,z),(x,.066,z+.010),.008,.007,"belt",6,OPEN)
    chest.loft([(0, .009, .334, .112, .093), (0, .010, .342, .117, .100),
                (0, .011, .357, .115, .096)], "hide" if steppe else "belt", 12, OPEN)
    chest.plate([(-.020, -.093, .335), (.021, -.093, .335), (.021, -.096, .358), (-.020, -.096, .358)],
                (0, .014, 0), "fitting")


def shield(arm, palm, style, role):
    x, hand_y, z = palm
    x += .027
    z += .002
    heavy = role == "shield_swordsman"
    radius = .145 if heavy else .112
    round_shield = style == "steppe_nomad"
    outline = [(radius*cos(tau*i/20),radius*sin(tau*i/20)) for i in range(20)] if round_shield else [
        (radius*a,radius*b) for a,b in ((-.92,.87),(-.55,.982),(0,1.018),(.53,.982),(.92,.87),
                                      (.915,.66),(.847,.20),(.707,-.36),(.472,-.79),(0,-1.24),
                                      (-.472,-.79),(-.707,-.36),(-.847,.20),(-.915,.66))]
    y = hand_y-.054

    def surface(u,v):
        r = (u/radius)**2 + (.66*(v/radius)**2 if round_shield else 0)
        return y+.22*u-.024*max(0,1-r)

    def contour(scale,depth):
        return [(x+u*scale,surface(u*scale,v*scale)-depth,z+v*scale) for u,v in outline]

    arm.sections([contour(.95,-.016),contour(1,-.006),contour(1,.007),contour(.955,.017)],"hide")
    arm.sections([contour(1,.001),contour(.978,.015),contour(.921,.019),contour(.887,.014)],"fitting",OPEN)
    arm.sections([contour(.90,.013),contour(.62,.014),contour(.33,.014),contour(.07,.014)],REGIONS[1],(False,True))

    # The emblem follows the curved wooden face while remaining an alpha-cut decal.
    d=radius*(.62 if round_shield else .65)
    count=6
    placement=len(arm.mesh.vertices)
    points,uv=[],[]
    for row in range(count):
        for column in range(count):
            s,t=column/(count-1),row/(count-1)
            u,v=d*(2*s-1),d*(2*t-1)
            points.append((x+u,surface(u,v)-.020,z+v))
            uv.append((s,t))
    arm.solid(points,[(r*count+c,r*count+c+1,(r+1)*count+c+1,(r+1)*count+c)
                      for r in range(count-1) for c in range(count-1)],DECAL)
    arm.mesh.decal_uv.update({placement+i:pair for i,pair in enumerate(uv)})
    if round_shield:
        center=Vector((x,surface(0,0)-.015,z))
        arm.rod(center,center+Vector((0,-.020,0)),.027,.018,"steel",10)
        arm.rod((x-.050, hand_y, z),(x+.055,hand_y,z),.012,.011,"hide",8)
    else:
        for offset,width in ((-.052,.035),(.049,.046)):
            path=[(x+offset,surface(offset,-.046)+.011,z-.046),(x+offset,hand_y+.023,z-.018),
                  (x+offset,hand_y+.027,z+.021),(x+offset,surface(offset,.053)+.012,z+.053)]
            edges=[(px+dx,py,pz) for dx in (-width/2,width/2) for px,py,pz in path]
            arm.solid(edges,[(i,i+1,i+5,i+4) for i in range(3)],"belt")
    for sign in (-1, 1):
        for u, v in ((.58, .62), (.77, .18), (.62, -.39)):
            ux,vz=sign*u*radius,v*radius
            arm.jewel((x+ux,surface(ux,vz)-.017,z+vz),
                      (.006, .004, .006), "fitting")


def banner(mesh, height, role, style):
    worker = role == "villager"
    x, y = (.104, .102) if role == "steppe_mangudai" else (-.104, .082)
    top = .629 if worker else .762
    mast_tip = .025 if role == "steppe_mangudai" else -.025
    shaft = mesh.brush("Chest", height)
    shaft.rod((x, y, .342), (x + mast_tip, y + .012, top + .022), .0085, .006, "ash", 6)
    shaft.jewel((x + mast_tip, y + .012, top + .024), (.013, .012, .018), "fitting")
    for z in (.379,.450):
        mast=x+mast_tip*(z-.342)/(top-.342)
        shaft.rod((mast,y-.003,z-.010),(mast,y-.003,z+.012),.014,.015,"belt",8,OPEN)
        shaft.rod((mast,y-.002,z),(.057 if role=="steppe_mangudai" else -.057,.083,z-.013),
                  .008,.010,"hide",6,OPEN)
    mesh.bone("Pennant", (x + mast_tip, y + .012, top + height), "Chest")
    cloth = mesh.brush("Pennant", height)
    width, high = (.108, .103) if worker else (.175, .158) if role == "steppe_mangudai" else (.155, .137)
    origin = Vector((x + mast_tip, y + .012, top))
    trail = .90 if style == "west_europe" else .78
    outward = Vector((trail if role == "steppe_mangudai" else -trail, sqrt(1 - trail ** 2), 0))
    normal = Vector((-outward.y, outward.x, 0))
    span = lambda u, v, far=0: origin + width * u * outward + Vector((0, 0, high * v)) + far * normal
    outline = [span(0, 0), span(.38, -.05, .007), span(1, -.06, .002), span(.77, -.42),
               span(.99, -.91, -.006), span(.42, -.93, .005), span(0, -1)]
    cloth.plate(outline, normal * .005, REGIONS[2])
    for v in (-.09,-.81):
        cloth.rod(span(-.014,v-.051),span(-.014,v+.048),.011,.010,"cuff",7,OPEN)
    for sign in (-1, 1):
        sticker(cloth, [span(.12, -.77, sign * .013), span(.70, -.77, sign * .013),
                        span(.70, -.16, sign * .013), span(.12, -.16, sign * .013)], reverse=sign == -1)


def spear(arm, palm, mounted, style):
    x, y, z = palm
    lower = (x + .014, y + .092, z - (.205 if mounted else .331))
    lead = .277 if mounted else .195 if style == "steppe_nomad" else .060
    reach = .297 if mounted else .384 if style == "steppe_nomad" else .511
    tip = (x - .018, y - lead, z + reach)
    arm.rod(lower, tip, .011, .0075, "ash", 6)
    arm.rod(palm + Vector((0, .018, -.058)), palm + Vector((0, -.019, .059)), .013, .012, "hide", 6)
    # A long ash shaft and a narrow metal head carry the unit's silhouette.
    point = Vector(tip)
    tangent = (point - Vector(lower)).normalized()
    if mounted and style == "west_europe":
        flank = Vector((.021, 0, 0))
    else:
        flank = Vector((.015 if style == "west_europe" else .026, 0, 0))
    arm.plate([point - tangent * .018, point + flank + tangent * .025,
               point + tangent * .083, point - flank + tangent * .025], (0, .012, 0), "steel")


def sword(arm, palm, style):
    x, y, z = palm
    arm.rod((x, y + .013, z - .045), (x, y - .012, z + .051), .015, .011, "belt", 6)
    arm.jewel((x, y + .014, z - .049), (.017, .019, .019), "fitting")
    arm.rod((x - .049, y - .018, z + .048), (x + .045, y - .018, z + .049), .010, .010, "fitting", 5)
    curve = .062 if style == "steppe_nomad" else 0
    rings=[]
    for u,width,ridge in ((0,.020,.006),(.16,.024,.007),(.49,.020,.006),(.78,.016,.004),(.94,.008,.003),(1,.001,.001)):
        mid=(x+curve*u*u,y-.021-.134*u,z+.054+.240*u)
        rings.append([(mid[0]+tx*width,mid[1]+ty*ridge,mid[2]+ty*ridge*.29)
                      for tx,ty in ((-1,0),(0,-1),(1,0),(0,1))])
    arm.sections(rings,"steel")


def sword_suspension(chest,style):
    start=Vector((.114,.028,.336))
    tip=Vector((.202,.123,.103 if style=="west_europe" else .158))
    mid=start.lerp(tip,.52)+Vector((.010 if style=="steppe_nomad" else 0,0,0))
    chest.rod(start,mid,.025,.022,"hide",8,OPEN)
    chest.rod(mid,tip,.022,.012,"hide",8)
    axis=(tip-start).normalized()
    chest.rod(start-axis*.006,start+axis*.026,.026,.025,"fitting",9,OPEN)
    chest.rod(tip-axis*.028,tip,.015,.013,"steel",8,OPEN)
    for a,b in (((.067,.031,.355),(.137,.044,.303)),((.080,.082,.347),(.156,.077,.264))):
        chest.rod(a,b,.009,.009,"belt",6,OPEN)


def axe(mesh, palm, style):
    x, y, z = palm
    start, end = (x, y + .074, z - .135), (x, y - .060, z + .170)
    mesh.bone("WorkTool", palm, "Fore.R")
    blade = mesh.brush("WorkTool")
    blade.rod(start, end, .012, .010, "ash", 6)
    blade.plate([(x, y - .059, z + .153), (x, y - .092, z + .167),
                 (x, y - .146, z + .190), (x, y - .155, z + .114),
                 (x, y - .106, z + .108), (x, y - .068, z + .127)], (.026, 0, 0), "steel")
    blade.plate([(x, y - .059, z + .148), (x, y - .024, z + .151),
                 (x, y - .014, z + .133), (x, y - .059, z + .128)], (.025, 0, 0),
                "steel" if style == "west_europe" else "fitting")


def bow(mesh, palm, draw_hand, height, style):
    mesh.bone("BowGrip", palm + Vector((0, 0, height)), "Fore.L")
    carrier = mesh.brush("BowGrip", height)
    x, y, z = palm
    scale = 1 if style == "west_europe" else .75
    # The steppe bow rolls back at the recurved tips; the western bow is longer and straighter.
    limb = ((.033, .250), (.055, .191), (.035, .112), (0, 0), (.035, -.112),
            (.055, -.191), (.033, -.250)) if style == "steppe_nomad" else (
            (.080, .337), (.057, .272), (.025, .146), (0, 0), (.025, -.146), (.057, -.272), (.080, -.337))
    points = [Vector((x, y + dy * scale, z + dz * scale)) for dy, dz in limb]
    radii = (.004, .008, .013, .016, .013, .008, .004)
    for start, end, first, last in zip(points[:-1], points[1:], radii[:-1], radii[1:], strict=True):
        carrier.rod(start, end, first, last, "ash", 6, OPEN)
    carrier.rod(palm + Vector((0, 0, -.033)), palm + Vector((0, 0, .034)), .018, .018, "hide", 7, OPEN)
    for name, tip in zip(("UpperString", "LowerString"), (points[0], points[-1]), strict=True):
        mesh.bone(name, tip + Vector((0, 0, height)), "BowGrip")
        mesh.brush(name, height).rod(tip, draw_hand, .003, .003, "oat", 4)
    quiver = mesh.brush("Chest", height)
    base, mouth = (-.055, .100, .287), (-.146, .122, .536)
    quiver.rod(base, mouth, .038, .045, "hide", 8)
    quiver.rod((-.140, .122, .520), mouth, .049, .050, "fitting", 8, OPEN)
    for i in range(3):
        x = mouth[0] + (i - 1) * .025
        z = .622 + (.021 if i == 1 else 0)
        quiver.rod((x + .035, .120, .473), (x, .137, z), .004, .004, "ash", 4)
        quiver.plate([(x, .137, z - .047), (x - .014, .140, z - .022),
                      (x - .013, .140, z + .001), (x, .137, z - .006)], (0, .004, 0), "oat")


def equipment(mesh, height, style, role, grips):
    chest = mesh.brush("Chest", height)
    tabard(chest, role, style)
    banner(mesh, height, role, style)
    weapon = mesh.brush("Fore.R", height)
    if role in ("archer", "steppe_mangudai"):
        bow(mesh, grips["L"], grips["R"], height, style)
    elif role == "villager":
        axe(mesh, grips["R"], style)
    elif role in ("knight", "spearman"):
        spear(weapon, grips["R"], height > 0, style)
    else:
        sword(weapon, grips["R"], style)
        sword_suspension(chest, style)
    if role in ("knight", "spearman", "shield_swordsman"):
        shield(mesh.brush("Fore.L", height), grips["L"], style, role)
