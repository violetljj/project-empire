"""Aegis orders, colleges, guilds and roadside structures for the castle-age town."""

from math import cos, pi, sin, tau

from building_fittings import banner, foundation
from mesh import beam, box, mesh, plain, profile_z, tube
from task263_eco import arched_panel, archivolt, prism
from west_europe import SLATE, STONE, WALL, WOOD


LIME = "stone_limestone"
IRON = "metal_iron"
BRONZE = "metal_copper"
STYLE = "west_europe"


def block(name, center, size, surface):
    return box(name, center, size, surface, bevel=0)


def timber(name, a, b, width, surface=WOOD):
    return beam(name, a, b, width, width, surface, bevel=0)


def roof_shell(x, y, eave, width, depth, rise, cover):
    half = width/2
    profile = [(-half, eave), (0, eave+rise), (half, eave), (half, eave+.054),
               (0, eave+rise+.072), (-half, eave+.054)]
    prism("Continuous pitched roof with exposed verge", profile, (x, y), (1, 0), depth, cover)
    for sign in (-1, 1):
        block("Overhanging oak wall plate", (x+sign*(half-.045), y, eave-.012),
              (.074, depth, .075), WOOD)
    block("Ridge covering", (x, y, eave+rise+.064), (.095, depth+.045, .081), cover)


def house(x, y, w, d, eave, rise, *, cover=SLATE, wall=WALL, bottom=.08):
    front = y-d/2
    box("Squared stone footing", (x, y, bottom+.125), (w+.106, d+.105, .25), STONE, bevel=.014)
    prism("Gabled building body", [(-w/2, bottom+.22), (w/2, bottom+.22), (w/2, eave+.04),
          (0, eave+rise+.022), (-w/2, eave+.04)], (x, y), (1, 0), d, wall)
    roof_shell(x, y, eave-.028, w+.20, d+.17, rise+.068, cover)
    return front


def paired_light(x, y, sill, height, width, *, side=False):
    dx, dy = (0, 1) if side else (1, 0)
    for sign in (-1, 1):
        origin = (x+sign*dx*width*.261, y+sign*dy*width*.261)
        spring = sill+height-width*.235
        arched_panel("Shuttered round-headed light", origin, (dx, dy), sill, spring, width*.20, WOOD)
        archivolt(origin, (dx, dy), spring, width*.212, .037, .076, LIME, stones=5)
    block("Projecting drip sill", (x, y, sill-.020),
          (.106 if side else width+.12, width+.12 if side else .106, .057), LIME)


def entry(x, y, width, top, floor=.21):
    radius = width*.46
    spring = top-radius
    arched_panel("Two dark oak door leaves", (x, y-.025), (1, 0), floor, spring, radius, WOOD)
    archivolt((x, y-.052), (1, 0), spring, radius, .074, .116, LIME, stones=7)
    for s in (-1, 1):
        block("Entrance jamb", (x+s*(radius+.037), y-.050, (spring+floor)/2),
              (.074, .11, spring-floor), STONE)
        for z in (floor+.14, spring-.07):
            block("Forged hinge strap", (x+s*radius*.53, y-.055, z), (radius*.88, .023, .030), IRON)
    box("Dressed threshold", (x, y-.113, floor-.047), (width+.20, .237, .096), LIME, bevel=.010)


def bell(x, y, top, radius):
    bronze = [(radius*r, top+radius*h) for r, h in
              ((.17, 0), (.43, -.20), (.54, -.65), (.73, -1.02), (1, -1.18),
               (.99, -1.32), (.85, -1.31), (.58, -.91))]
    profile_z("Open-mouthed infirmary bell", bronze, BRONZE, center=(x, y), sides=14)


def monastery(footprint, review):
    foundation("Hospital court of old stone", footprint, .083, "stone_rough")
    x = -.48
    y = house(x, .11, 1.31, 2.125, 1.71, .62)
    entry(x, y, .56, 1.13)
    paired_light(x, y-.024, 1.27, .38, .47)
    # A pierced, three-bell wall has sky between its piers from the game camera.
    wall_y = -.536
    prism("Raised masonry bell gable", [(-.64, 1.54), (.64, 1.54), (.64, 2.36),
          (.51, 2.48), (-.51, 2.48), (-.64, 2.36)], (x, wall_y), (1, 0), .29, STONE)
    for px in (-.505, 0, .505):
        block("Lower bell gable pier", (x+px, wall_y, 2.658), (.146, .294, .374), STONE)
    for px in (-.253, .253):
        archivolt((x+px, wall_y), (1, 0), 2.81, .177, .097, .292, LIME, stones=7)
        timber("Axle above bell", (x+px-.181, wall_y, 2.86), (x+px+.181, wall_y, 2.86), .053)
        bell(x+px, wall_y, 2.83, .122)
    block("Upper bell chamber sill", (x, wall_y, 3.087), (.986, .30, .112), STONE)
    for s in (-1, 1):
        block("Upper bell gable pier", (x+s*.185, wall_y, 3.246), (.11, .218, .253), STONE)
    archivolt((x, wall_y), (1, 0), 3.35, .135, .088, .22, LIME, stones=7)
    timber("Top bell axle", (x-.15, wall_y, 3.397), (x+.15, wall_y, 3.397), .044)
    bell(x, wall_y, 3.39, .086)
    roof_shell(x, wall_y, 3.517, .566, .396, .167, SLATE)
    wing_y = house(.788, .41, .839, 1.54, .957, .376, cover="wood_shingles")
    paired_light(.788, wing_y-.018, .40, .41, .462)
    for wy in (-.502, .06, .672):
        paired_light(x+.669, wy, .99, .505, .354, side=True)
    for px in (.56, .98):
        block("Herb patch edging", (px, -.873, .118), (.32, .647, .08), STONE)
        for k in range(3):
            profile_z("Medicinal herb rosette", [(.100, .158), (.116, .208), (.047, .265)],
                      plain("Hospital rosemary", (.102, .166, .070)), center=(px, -1.081+.204*k),
                      sides=7, cap=True)
    banner(STYLE, review, (x-.451, y-.102, 1.54), .256, .574)


def instrument(x, y):
    center_z, radius = 3.257, .384
    for tilt in (0, pi/2, pi*.29):
        path = [(x+radius*cos(a), y+radius*sin(a)*cos(tilt), center_z+radius*sin(a)*sin(tilt))
                for a in [tau*i/24 for i in range(25)]]
        tube("Hammered bronze ring of the armillary", path, .023, BRONZE, sides=5)
    timber("Inclined polar axis", (x, y-.18, 2.935), (x, y+.246, 3.739), .046, IRON)
    profile_z("Central instrument globe", [(.025, 3.15), (.098, 3.19), (.119, 3.254),
              (.096, 3.315), (.036, 3.36)], BRONZE, center=(x, y), sides=12, cap=True)


def university(footprint, review):
    foundation("Paving of the quadrivium court", footprint, .09, "stone_rough")
    x = -.526
    front = house(x, .041, 1.45, 2.26, 1.60, .647)
    entry(x, front, .625, 1.071)
    paired_light(x, front-.023, 1.296, .462, .708)
    for s in (-1, 1):
        for z in (.545, 1.128):
            block("Dressed lateral window course", (x+s*.654, front, z), (.15, .158, .306), LIME)
    center = (.725, .564)
    profile_z("Faceted college stair and observing platform", [(.526, .08), (.567, .235), (.497, .298),
              (.497, 1.55), (.538, 1.585), (.537, 1.66), (.43, 1.71), (.43, 2.59),
              (.505, 2.635), (.545, 2.71), (.544, 2.783)], STONE, center=center, sides=10, cap=True)
    for a in (0, tau*.20, tau*.40, tau*.60, tau*.80):
        dx, dy = cos(a), sin(a)
        origin = (center[0]+.414*dx, center[1]+.414*dy)
        arched_panel("Casement of the chart room", origin, (-dy, dx), 1.995, 2.303, .089, WOOD)
        archivolt(origin, (-dy, dx), 2.304, .096, .048, .068, LIME, stones=5)
    profile_z("Calibrated instrument pedestal", [(.278, 2.78), (.30, 2.83), (.22, 2.87),
              (.128, 2.904), (.132, 2.952)], LIME, center=center, sides=12, cap=True)
    instrument(*center)
    lean = house(.763, -.679, .719, .794, .91, .267, cover="wood_shingles")
    paired_light(.763, lean-.022, .403, .37, .402)
    for yy in (-.61, -.052, .599):
        paired_light(x-.739, yy, .72, .593, .33, side=True)
    banner(STYLE, review, (x+.480, front-.195, 1.447), .310, .637)


def treadwheel(x, y, z):
    radius = .414
    for cy in (y-.095, y+.095):
        for i in range(12):
            a, b = tau*i/12, tau*(i+1)/12
            timber("Treadwheel's joined outer felloe", (x+radius*cos(a), cy, z+radius*sin(a)),
                   (x+radius*cos(b), cy, z+radius*sin(b)), .063)
            if i % 3 == 0:
                timber("Through-going wheel spoke", (x, cy, z),
                       (x+radius*cos(a), cy, z+radius*sin(a)), .060, "wood_planed")
        for i in range(12):
            a = tau*i/12
            px, pz = x+.395*cos(a), z+.395*sin(a)
            if cy < y:
                timber("Oak wheel tread", (px, y-.129, pz), (px, y+.13, pz), .064)
    timber("Wooden axle", (x, y-.204, z), (x, y+.771, z), .121)


def guild_hall(footprint, review):
    foundation("Guild stonecutters' yard", footprint, .083, "stone_rough")
    main_x = -.572
    front = house(main_x, .33, 1.245, 1.76, 1.71, .616, cover="wood_shingles")
    gable_y = front-.054
    for sign in (-1, 1):
        end = main_x+sign*.572
        timber("Guild's carved gable bargeboard", (end, gable_y, 1.704),
               (main_x, gable_y, 2.281), .082)
        timber("Splayed braces in the jettied assembly room", (end, gable_y, 1.01),
               (main_x+sign*.311, gable_y, 1.61), .094)
    block("Oak jetty floor between storeys", (main_x, front, .988), (1.33, .232, .148), WOOD)
    block("Carpenter's king post", (main_x, gable_y, 1.992), (.082, .083, .61), WOOD)
    paired_light(main_x, front-.022, 1.183, .388, .492)
    front_annex = house(.674, .49, .971, 1.52, 1.223, .419, cover="wood_shingles")
    entry(.674, front_annex, .51, 1.016)
    for yy in (-.048, .442, .958):
        block("Guild workshop corner post", (1.178, yy, .731), (.069, .079, .92), WOOD)
    # Stone being raised out of the open loading porch identifies the builders' guild.
    hoist_y = -1.017
    for px in (-1.118, .009):
        block("Masonry shoe beneath great hoist", (px, hoist_y, .165), (.222, .210, .163), STONE)
        timber("Loading frame upright", (px, hoist_y, .232), (px, hoist_y, 1.321), .114)
        timber("Mortised knee beside the hoist", (px, hoist_y, .930),
               (px+(.209 if px < -.5 else -.209), hoist_y, 1.274), .081)
    timber("Transverse header over guild porch", (-1.21, hoist_y, 1.312), (.109, hoist_y, 1.312), .119)
    treadwheel(-.702, hoist_y, .753)
    for px, py in ((.57, -.98), (.90, -.99), (.73, -.716)):
        box("Dressed block ready for the mason", (px, py, .208), (.312, .25, .207), LIME, bevel=.012)
    block("Work bench top", (.74, -.73, .648), (.806, .283, .084), "wood_planed")
    for px in (.423, 1.057):
        block("Bench trestle", (px, -.73, .410), (.084, .220, .441), WOOD)
    banner(STYLE, review, (.968, front_annex-.117, 1.362), .270, .512)


def vault_profile(radius, spring, rise, n=12):
    return [(radius*cos(pi*i/n), spring+rise*sin(pi*i/n)) for i in range(n+1)]


def treasury_vault(footprint, review):
    foundation("Cash court of broad setts", footprint, .096, "stone_rough")
    x, y = -.117, .163
    front, back = y-.963, y+.963
    spring, radius, rise = 1.125, .948, .996
    box("Heavy vault plinth", (x, y, .213), (2.117, 2.103, .277), "stone_rough", bevel=.028)
    section = [(-radius, .297), (radius, .297), *vault_profile(radius, spring, rise)]
    prism("Barrel-vaulted treasury", section, (x, y), (1, 0), back-front, STONE)
    shoulder = vault_profile(radius+.054, spring+.021, rise+.027)
    soffit = list(reversed(vault_profile(radius-.010, spring+.012, rise-.019)))
    prism("Weathered metal cladding of the vault", shoulder+soffit,
          (x, y), (1, 0), back-front+.138, IRON)
    for cy in (front-.043, -.282, .279, .811, back+.044):
        outer = vault_profile(radius+.090, spring+.038, rise+.053)
        prism("Raised hoop across the metallic roof", outer+list(reversed(shoulder)),
              (x, cy), (1, 0), .090, LIME)
        for s in (-1, 1):
            block("Ashlar pier receiving a roof hoop", (x+s*.966, cy, .677), (.165, .160, .831), STONE)
            block("Outward foot of the buttress", (x+s*1.014, cy, .387), (.236, .222, .363), LIME)
    entry(x, front-.051, .792, 1.312, floor=.27)
    for z in (.493, .735, 1.00):
        block("Treasury's iron binding", (x, front-.113, z), (.635, .041, .057), IRON)
    block("Lock case at the center seam", (x+.069, front-.144, .760), (.119, .042, .141), BRONZE)
    for xx in (-.593, .593):
        arched_panel("Narrow barred cash-room light", (x+xx, front-.017), (1, 0), .674, 1.087, .092, WOOD)
        for dx in (-.038, .038):
            block("Forged window bar", (x+xx+dx, front-.048, .908), (.022, .028, .428), IRON)
    for i in range(3):
        box("Broad receiving step", (x, -1.251+i*.16, .114+i*.042),
            (1.071-i*.05, .189, .084+i*.049), LIME, bevel=.008)
    # A bullion scale sits under the porter's eye, beside the guarded threshold.
    scale_x, scale_y = .977, -1.011
    block("Stone banker's table", (scale_x, scale_y, .420), (.505, .239, .601), LIME)
    block("Oak weighing board", (scale_x, scale_y, .740), (.557, .272, .066), WOOD)
    timber("Bronze balance upright", (scale_x, scale_y, .77), (scale_x, scale_y, 1.079), .038, BRONZE)
    timber("Bullion scale beam", (scale_x-.197, scale_y, 1.038), (scale_x+.197, scale_y, 1.038), .032, BRONZE)
    for s in (-1, 1):
        px = scale_x+s*.169
        for dx in (-.061, .061):
            timber("Weighing pan chains", (px, scale_y, 1.03), (px+dx, scale_y, .841), .012, IRON)
        profile_z("Shallow brass bullion pan", [(.033, .817), (.087, .842), (.094, .853)],
                  BRONZE, center=(px, scale_y), sides=10, cap=True)
    banner(STYLE, review, (x, front-.151, 1.957), .409, .399)


def trade_waystation(footprint, review):
    foundation("Worn cobbles of the old road halt", footprint, .070, "stone_river")
    # An open roadside shelter keeps the caravan way through the front of the lot.
    x, y = -.208, .25
    for px in (-.725, .329):
        for py in (-.184, .697):
            block("Stone foot of posting shelter", (px, py, .118), (.141, .146, .135), STONE)
            block("Hewed roof post", (px, py, .586), (.089, .090, .826), WOOD)
            timber("Crooked eave knee", (px, py, .743), (px, py+(.154 if py < 0 else -.154), .991), .059)
    roof_shell(x, y, .99, 1.301, 1.130, .319, "wood_shingles")
    block("Hitch rail across the cattle bay", (x, .714, .415), (1.054, .075, .102), WOOD)
    for px in (-.53, -.15):
        profile_z("Coopering of a road barrel", [(.118, .083), (.139, .112), (.154, .285),
                  (.145, .448), (.124, .496)], "wood_planed", center=(px, .302), sides=12, cap=True)
        for z, rad in ((.143, .144), (.403, .150)):
            profile_z("Cask iron", [(rad, z), (rad, z+.029)], IRON, center=(px, .302), sides=12)
    block("Trough in the open horse bay", (.561, .004, .225), (.243, .691, .224), "wood_planed")
    block("Shaded water inside the trough", (.561, .004, .34), (.184, .567, .016),
          plain("Horse trough water", (.080, .095, .083), .38))
    sx, sy = .683, -.58
    profile_z("Hewn plinth of the old milepost", [(.150, .069), (.154, .125), (.104, .196)],
              STONE, center=(sx, sy), sides=7, cap=True)
    block("Wayfinding mast", (sx, sy, .918), (.091, .091, 1.501), WOOD)
    prism("Fingerboard towards the river", [(-.37, 1.384), (.182, 1.384), (.255, 1.45),
          (.186, 1.51), (-.37, 1.51)], (sx, sy), (1, 0), .047, "wood_planed")
    prism("Fingerboard towards the hill road", [(-.205, 1.222), (-.135, 1.161), (.275, 1.161),
          (.275, 1.28), (-.134, 1.28)], (sx, sy), (.76, .65), .050, "wood_planed")
    banner(STYLE, review, (sx-.162, sy-.063, 1.10), .254, .335)


def field_stakes(footprint, review):
    foundation("Trodden strip beneath the field obstacle", footprint, .039, "earth_rammed")
    # Variable rake and broken bark edges break up the silhouette at miniature scale.
    for idx, px in enumerate((-.325, -.114, .112, .327)):
        for sign in (-1, 1):
            py = -.012 if idx % 2 else .049
            tip = (.536, .583, .539, .576)[idx]-.052*(sign+1)/2
            shift = (.035, -.026, .021, -.040)[idx]
            rings = ((.058, px, py-sign*.245, .057), (.066, px+shift*.4, py, tip*.50),
                     (.052, px+shift, py+sign*.197, tip*.83), (.036, px+shift, py+sign*.243, tip*.91))
            n = 7
            verts = [(cx+r*cos(tau*j/n), cy+r*sin(tau*j/n), z)
                     for r, cx, cy, z in rings for j in range(n)]
            faces = [tuple(reversed(range(n)))]
            for level in range(len(rings)-1):
                for j in range(n):
                    a, b = level*n+j, level*n+(j+1)%n
                    faces.append((a, b, b+n, a+n))
            mesh("Barked obstacle timber", verts, faces, "wood_bark")
            cap = [*verts[-n:], (px+shift-.013, py+sign*.279, tip)]
            mesh("Pale hewn end", cap, [(j, (j+1)%n, n) for j in range(n)], "wood_planed")
    beam("Dark transverse rail", (-.467, .015, .289), (.464, .015, .289), .068, .075, WOOD, bevel=0)
    banner(STYLE, review, (.040, -.221, .395), .170, .156)
